from collections import deque
from typing import Any, Literal

import networkx as nx
from fastapi import HTTPException, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import (
    Dependency,
    Project,
    ProjectFile,
    SchemaColumn,
    SchemaTable,
    SchemaVersion,
    SourceComponent,
    SqlQuery,
    User,
)
from app.schemas.dependency import (
    DependencyGraphResponse,
    DependencyTraceResponse,
    GraphEdgeResponse,
    GraphNodeResponse,
    GraphStatsResponse,
    TraceDependentItem,
)
from app.services.project_service import get_owned_project_or_404

LAYER_BY_TYPE = {
    "file": 0,
    "function": 1,
    "query": 2,
    "table": 3,
    "column": 4,
}


def _add_node(
    graph: nx.DiGraph,
    node_id: str,
    node_type: str,
    label: str,
    subtitle: str | None = None,
    confidence: str = "confirmed",
    metadata: dict[str, Any] | None = None,
) -> None:
    if node_id not in graph:
        graph.add_node(
            node_id,
            node_type=node_type,
            label=label,
            subtitle=subtitle,
            layer=LAYER_BY_TYPE.get(node_type, 2),
            confidence_level=confidence,
            metadata=metadata or {},
        )


def _add_edge(
    graph: nx.DiGraph,
    source_id: str,
    target_id: str,
    source_type: str,
    target_type: str,
    relationship_type: str,
    confidence: str = "confirmed",
    metadata: dict[str, Any] | None = None,
) -> None:
    if source_id == target_id:
        return
    graph.add_edge(
        source_id,
        target_id,
        source_type=source_type,
        target_type=target_type,
        relationship_type=relationship_type,
        confidence_level=confidence,
        metadata=metadata or {},
    )


def _build_networkx_graph(db: Session, project: Project) -> nx.DiGraph:
    graph = nx.DiGraph()

    # 1. Load current schema (tables, columns, foreign keys)
    current_version = db.scalar(
        select(SchemaVersion)
        .where(SchemaVersion.project_id == project.id, SchemaVersion.is_current.is_(True))
        .order_by(SchemaVersion.version_number.desc())
        .limit(1)
    )

    known_tables: set[str] = set()
    known_columns: dict[str, set[str]] = {}

    if current_version:
        tables = list(
            db.scalars(
                select(SchemaTable)
                .where(SchemaTable.schema_version_id == current_version.id)
                .order_by(SchemaTable.table_name.asc())
            ).all()
        )
        for tbl in tables:
            t_name = tbl.table_name.lower()
            known_tables.add(t_name)
            t_id = f"table:{t_name}"
            _add_node(
                graph,
                t_id,
                "table",
                t_name,
                subtitle=f"schema: {tbl.schema_name}",
                confidence="confirmed",
                metadata={"schema_name": tbl.schema_name, "table_name": t_name},
            )

            cols = list(
                db.scalars(
                    select(SchemaColumn)
                    .where(SchemaColumn.table_id == tbl.id)
                    .order_by(SchemaColumn.is_primary_key.desc(), SchemaColumn.column_name.asc())
                ).all()
            )
            known_columns[t_name] = set()
            for col in cols:
                c_name = col.column_name.lower()
                known_columns[t_name].add(c_name)
                c_id = f"col:{t_name}.{c_name}"
                tags = []
                if col.is_primary_key:
                    tags.append("PK")
                if col.foreign_key_ref:
                    tags.append("FK")
                if not col.is_nullable:
                    tags.append("NOT NULL")
                _add_node(
                    graph,
                    c_id,
                    "column",
                    f"{t_name}.{c_name}",
                    subtitle=f"{col.data_type}{' • ' + ', '.join(tags) if tags else ''}",
                    confidence="confirmed",
                    metadata={
                        "table_name": t_name,
                        "column_name": c_name,
                        "data_type": col.data_type,
                        "is_primary_key": col.is_primary_key,
                        "is_nullable": col.is_nullable,
                        "foreign_key_ref": col.foreign_key_ref,
                    },
                )
                _add_edge(
                    graph,
                    t_id,
                    c_id,
                    "table",
                    "column",
                    "HAS_COLUMN",
                    confidence="confirmed",
                )

        # Foreign key relationships (child table references parent table)
        for tbl in tables:
            constraints = tbl.constraints_json or {}
            for fk in constraints.get("foreign_keys", []) if isinstance(constraints, dict) else []:
                src_tbl = (fk.get("source_table") or tbl.table_name).lower()
                src_col = (fk.get("source_column") or "").lower()
                tgt_tbl = (fk.get("target_table") or "").lower()
                tgt_col = (fk.get("target_column") or "").lower()
                if tgt_tbl and tgt_tbl in known_tables:
                    _add_edge(
                        graph,
                        f"table:{src_tbl}",
                        f"table:{tgt_tbl}",
                        "table",
                        "table",
                        "FOREIGN_KEY_TO",
                        confidence="confirmed",
                        metadata={
                            "source_column": src_col,
                            "target_column": tgt_col,
                            "constraint_name": fk.get("constraint_name"),
                        },
                    )
                    if (
                        src_col
                        and tgt_col
                        and f"col:{src_tbl}.{src_col}" in graph
                        and f"col:{tgt_tbl}.{tgt_col}" in graph
                    ):
                        _add_edge(
                            graph,
                            f"col:{src_tbl}.{src_col}",
                            f"col:{tgt_tbl}.{tgt_col}",
                            "column",
                            "column",
                            "FOREIGN_KEY_REF",
                            confidence="confirmed",
                        )

    # 2. Source files & functions/methods
    source_files = list(
        db.scalars(
            select(ProjectFile)
            .where(ProjectFile.project_id == project.id, ProjectFile.file_category == "source")
            .order_by(ProjectFile.relative_path.asc())
        ).all()
    )
    for sf in source_files:
        f_id = f"file:{sf.relative_path}"
        _add_node(
            graph,
            f_id,
            "file",
            sf.original_filename,
            subtitle=sf.relative_path,
            confidence="confirmed",
            metadata={"relative_path": sf.relative_path, "extension": sf.file_extension},
        )

    components = list(
        db.scalars(
            select(SourceComponent)
            .where(SourceComponent.project_id == project.id)
            .order_by(SourceComponent.file_path.asc(), SourceComponent.start_line.asc())
        ).all()
    )
    comp_node_map: dict[str, str] = {}
    for comp in components:
        if comp.component_type not in ("function", "method"):
            continue
        fn_id = f"func:{comp.id}"
        comp_node_map[comp.id] = fn_id
        _add_node(
            graph,
            fn_id,
            "function",
            comp.name,
            subtitle=f"{comp.file_path}:{comp.start_line or '?'}",
            confidence="confirmed",
            metadata={
                "language": comp.language,
                "file_path": comp.file_path,
                "start_line": comp.start_line,
                "end_line": comp.end_line,
                "signature": comp.signature,
            },
        )
        f_id = f"file:{comp.file_path}"
        if f_id in graph:
            _add_edge(
                graph,
                f_id,
                fn_id,
                "file",
                "function",
                "CONTAINS_FUNCTION",
                confidence="confirmed",
            )

    # 3. Extracted SQL queries linked to functions/files and tables/columns
    queries = list(
        db.scalars(
            select(SqlQuery)
            .where(SqlQuery.project_id == project.id)
            .order_by(SqlQuery.file_path.asc(), SqlQuery.line_number.asc())
        ).all()
    )
    for q in queries:
        q_id = f"query:{q.id}"
        q_conf = "uncertain" if q.is_dynamic else (q.confidence_level or "confirmed")
        op = q.operation_type or "SQL"
        tables_label = ", ".join(q.referenced_tables or []) or "unresolved"
        _add_node(
            graph,
            q_id,
            "query",
            f"{op} ({tables_label})",
            subtitle=f"{q.file_path}:{q.line_number or '?'}",
            confidence=q_conf,
            metadata={
                "query_text": q.query_text,
                "operation_type": op,
                "file_path": q.file_path,
                "line_number": q.line_number,
                "is_dynamic": q.is_dynamic,
                "referenced_tables": q.referenced_tables or [],
                "referenced_columns": q.referenced_columns or [],
            },
        )

        fn_id = comp_node_map.get(q.source_component_id) if q.source_component_id else None
        if fn_id:
            _add_edge(
                graph,
                fn_id,
                q_id,
                "function",
                "query",
                "EXECUTES_QUERY",
                confidence=q_conf,
            )
        else:
            f_id = f"file:{q.file_path}"
            if f_id in graph:
                _add_edge(
                    graph,
                    f_id,
                    q_id,
                    "file",
                    "query",
                    "CONTAINS_QUERY",
                    confidence=q_conf,
                )

        # Link query → table
        for t_raw in q.referenced_tables or []:
            t_name = t_raw.lower()
            t_id = f"table:{t_name}"
            in_schema = t_name in known_tables
            if t_id not in graph:
                _add_node(
                    graph,
                    t_id,
                    "table",
                    t_name,
                    subtitle="not in uploaded schema" if current_version else "referenced table",
                    confidence="inferred" if not q.is_dynamic else "uncertain",
                    metadata={"table_name": t_name, "in_schema": False},
                )
            edge_conf = q_conf if in_schema or not current_version else "inferred"
            _add_edge(
                graph,
                q_id,
                t_id,
                "query",
                "table",
                "REFERENCES_TABLE",
                confidence=edge_conf,
                metadata={"in_schema": in_schema},
            )

        # Link query → column (only for qualified table.col references, never guess!)
        for c_raw in q.referenced_columns or []:
            c_lower = c_raw.lower()
            if "." in c_lower:
                t_name, c_name = c_lower.split(".", 1)
                c_id = f"col:{t_name}.{c_name}"
                in_schema = t_name in known_columns and c_name in known_columns[t_name]
                if c_id not in graph:
                    _add_node(
                        graph,
                        c_id,
                        "column",
                        f"{t_name}.{c_name}",
                        subtitle="referenced column",
                        confidence="inferred" if not q.is_dynamic else "uncertain",
                        metadata={"table_name": t_name, "column_name": c_name, "in_schema": in_schema},
                    )
                _add_edge(
                    graph,
                    q_id,
                    c_id,
                    "query",
                    "column",
                    "REFERENCES_COLUMN",
                    confidence=q_conf if in_schema or not current_version else "inferred",
                    metadata={"in_schema": in_schema},
                )

    return graph


def _serialize_graph(project_id: str, graph: nx.DiGraph) -> DependencyGraphResponse:
    nodes: list[GraphNodeResponse] = []
    edges: list[GraphEdgeResponse] = []
    type_counts = {"file": 0, "function": 0, "query": 0, "table": 0, "column": 0}
    conf_counts = {"confirmed": 0, "inferred": 0, "uncertain": 0}

    for node_id, attrs in graph.nodes(data=True):
        ntype = attrs.get("node_type", "table")
        if ntype in type_counts:
            type_counts[ntype] += 1
        nodes.append(
            GraphNodeResponse(
                id=node_id,
                node_type=ntype,
                label=attrs.get("label", node_id),
                subtitle=attrs.get("subtitle"),
                layer=attrs.get("layer", 2),
                confidence_level=attrs.get("confidence_level", "confirmed"),
                metadata=attrs.get("metadata", {}),
            )
        )

    for src, tgt, attrs in graph.edges(data=True):
        conf = attrs.get("confidence_level", "confirmed")
        if conf in conf_counts:
            conf_counts[conf] += 1
        rel_type = attrs.get("relationship_type", "DEPENDS_ON")
        edges.append(
            GraphEdgeResponse(
                id=f"{src}->{tgt}:{rel_type}",
                source=src,
                target=tgt,
                relationship_type=rel_type,
                confidence_level=conf,
                metadata=attrs.get("metadata", {}),
            )
        )

    nodes.sort(key=lambda n: (n.layer, n.label.lower()))
    edges.sort(key=lambda e: (e.source, e.target))

    return DependencyGraphResponse(
        project_id=project_id,
        stats=GraphStatsResponse(
            total_nodes=len(nodes),
            total_edges=len(edges),
            files=type_counts["file"],
            functions=type_counts["function"],
            queries=type_counts["query"],
            tables=type_counts["table"],
            columns=type_counts["column"],
            confirmed_edges=conf_counts["confirmed"],
            inferred_edges=conf_counts["inferred"],
            uncertain_edges=conf_counts["uncertain"],
        ),
        nodes=nodes,
        edges=edges,
    )


def build_and_persist_dependencies(
    db: Session,
    owner: User,
    project_id: str,
) -> DependencyGraphResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    graph = _build_networkx_graph(db, project)

    # Replace persisted dependency edges for this project atomically
    db.execute(delete(Dependency).where(Dependency.project_id == project.id))
    for src, tgt, attrs in graph.edges(data=True):
        db.add(
            Dependency(
                project_id=project.id,
                source_node_id=src,
                source_node_type=attrs.get("source_type", "unknown"),
                target_node_id=tgt,
                target_node_type=attrs.get("target_type", "unknown"),
                relationship_type=attrs.get("relationship_type", "DEPENDS_ON"),
                confidence_level=attrs.get("confidence_level", "confirmed"),
                metadata_json=attrs.get("metadata", {}),
            )
        )
    db.commit()
    return _serialize_graph(project.id, graph)


def get_project_dependencies(
    db: Session,
    owner: User,
    project_id: str,
) -> DependencyGraphResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    graph = _build_networkx_graph(db, project)
    return _serialize_graph(project.id, graph)


def trace_node_dependencies(
    db: Session,
    owner: User,
    project_id: str,
    node_id: str,
    algorithm: Literal["bfs", "dfs"] = "bfs",
    max_depth: int = 5,
) -> DependencyTraceResponse:
    project = get_owned_project_or_404(db, project_id, owner)
    graph = _build_networkx_graph(db, project)

    if node_id not in graph:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Dependency node '{node_id}' not found in project graph.",
        )

    # Traverse reverse edges (who depends on this node?)
    rev = graph.reverse(copy=False)
    visited_depth: dict[str, int] = {node_id: 0}
    parent_map: dict[str, str] = {}
    all_paths: list[list[str]] = []

    if algorithm == "bfs":
        queue: deque[tuple[str, int]] = deque([(node_id, 0)])
        while queue:
            current, depth = queue.popleft()
            if depth >= max_depth:
                continue
            for nxt in sorted(rev.successors(current)):
                if nxt not in visited_depth:
                    visited_depth[nxt] = depth + 1
                    parent_map[nxt] = current
                    queue.append((nxt, depth + 1))

        # Reconstruct shortest paths back to target
        for nid in visited_depth:
            if nid == node_id:
                continue
            path = [nid]
            cur = nid
            while cur in parent_map:
                cur = parent_map[cur]
                path.append(cur)
            all_paths.append(path)
    else:
        # DFS traversal collecting explicit impact paths (depth-bounded, cycle-safe)
        def dfs(current: str, depth: int, stack: list[str]) -> None:
            if depth >= max_depth:
                return
            for nxt in sorted(rev.successors(current)):
                if nxt in stack:
                    continue
                next_depth = depth + 1
                if nxt not in visited_depth or next_depth < visited_depth[nxt]:
                    visited_depth[nxt] = next_depth
                    parent_map[nxt] = current
                new_stack = [*stack, nxt]
                # Store path from dependent → target
                all_paths.append(list(reversed(new_stack)))
                dfs(nxt, next_depth, new_stack)

        dfs(node_id, 0, [node_id])

    direct: list[TraceDependentItem] = []
    indirect: list[TraceDependentItem] = []
    impacted_nodes: set[str] = {node_id}
    impacted_edges: set[str] = set()

    for path in all_paths:
        for i in range(len(path) - 1):
            u, v = path[i], path[i + 1]
            impacted_nodes.add(u)
            impacted_nodes.add(v)
            if graph.has_edge(u, v):
                rel_type = graph.edges[u, v].get("relationship_type", "DEPENDS_ON")
                impacted_edges.add(f"{u}->{v}:{rel_type}")

    for nid, depth in sorted(visited_depth.items(), key=lambda item: (item[1], item[0])):
        if nid == node_id:
            continue
        attrs = graph.nodes[nid]
        # Compute confidence along the shortest path to target
        path = [nid]
        cur = nid
        edge_confs: list[str] = []
        while cur in parent_map:
            nxt = parent_map[cur]
            if graph.has_edge(cur, nxt):
                edge_confs.append(graph.edges[cur, nxt].get("confidence_level", "confirmed"))
            path.append(nxt)
            cur = nxt
        if "uncertain" in edge_confs:
            path_conf = "uncertain"
        elif "inferred" in edge_confs:
            path_conf = "inferred"
        else:
            path_conf = "confirmed"

        item = TraceDependentItem(
            node_id=nid,
            node_type=attrs.get("node_type", "unknown"),
            label=attrs.get("label", nid),
            depth=depth,
            confidence_level=path_conf,
            path=path,
        )
        if depth == 1:
            direct.append(item)
        else:
            indirect.append(item)

    return DependencyTraceResponse(
        project_id=project.id,
        target_node_id=node_id,
        algorithm=algorithm,
        direct_dependents=direct,
        indirect_dependents=indirect,
        impacted_node_ids=sorted(impacted_nodes),
        impacted_edge_ids=sorted(impacted_edges),
        paths=all_paths[:50],
    )
