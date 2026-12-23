import re
from dataclasses import dataclass, field
from typing import Any

import sqlglot
from sqlglot import exp


@dataclass
class ParsedColumn:
    column_name: str
    data_type: str
    is_primary_key: bool = False
    is_nullable: bool = True
    is_unique: bool = False
    default_value: str | None = None
    foreign_key_ref: str | None = None


@dataclass
class ParsedIndex:
    index_name: str
    columns: list[str] = field(default_factory=list)
    is_unique: bool = False
    raw_sql: str | None = None


@dataclass
class ParsedTable:
    schema_name: str
    table_name: str
    columns: dict[str, ParsedColumn] = field(default_factory=dict)
    primary_keys: list[str] = field(default_factory=list)
    unique_constraints: list[list[str]] = field(default_factory=list)
    foreign_keys: list[dict[str, str | None]] = field(default_factory=list)
    check_constraints: list[str] = field(default_factory=list)
    indexes: list[ParsedIndex] = field(default_factory=list)
    raw_sql: str | None = None


@dataclass
class ParsedSchema:
    dialect: str = "postgresql"
    tables: list[ParsedTable] = field(default_factory=list)
    relationships: list[dict[str, str | None]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _clean_ident(name: str | None) -> str:
    if not name:
        return ""
    return name.strip().strip('"').strip("`").lower()


def _extract_table_parts(table_expr: exp.Table | None) -> tuple[str, str]:
    if table_expr is None:
        return "public", ""
    schema_name = _clean_ident(table_expr.db) or "public"
    table_name = _clean_ident(table_expr.name)
    return schema_name, table_name


def _format_ref(ref_expr: exp.Reference | None) -> tuple[str, str, str | None] | None:
    if ref_expr is None:
        return None
    target_schema = ref_expr.this
    target_table = ""
    target_cols: list[str] = []

    if isinstance(target_schema, exp.Schema):
        if isinstance(target_schema.this, exp.Table):
            _, target_table = _extract_table_parts(target_schema.this)
        target_cols = [_clean_ident(c.name) for c in target_schema.expressions if c.name]
    elif isinstance(target_schema, exp.Table):
        _, target_table = _extract_table_parts(target_schema)

    if not target_table:
        return None
    first_col = target_cols[0] if target_cols else None
    return target_table, first_col or "id", f"{target_table}.{first_col}" if first_col else target_table


def _apply_column_def(table: ParsedTable, col_def: exp.ColumnDef) -> None:
    col_name = _clean_ident(col_def.name)
    if not col_name:
        return

    kind_expr = col_def.args.get("kind")
    data_type = kind_expr.sql(dialect="postgres") if kind_expr is not None else "UNKNOWN"

    parsed = ParsedColumn(column_name=col_name, data_type=data_type)

    for constraint in col_def.constraints:
        c_kind = constraint.kind
        if isinstance(c_kind, exp.PrimaryKeyColumnConstraint):
            parsed.is_primary_key = True
            parsed.is_nullable = False
            if col_name not in table.primary_keys:
                table.primary_keys.append(col_name)
        elif isinstance(c_kind, exp.NotNullColumnConstraint):
            # In sqlglot, `negated=True` means `NULL` rather than `NOT NULL`
            parsed.is_nullable = bool(c_kind.args.get("negated", False))
        elif isinstance(c_kind, exp.UniqueColumnConstraint):
            parsed.is_unique = True
        elif isinstance(c_kind, exp.DefaultColumnConstraint):
            default_expr = c_kind.this
            parsed.default_value = default_expr.sql(dialect="postgres") if default_expr is not None else None
        elif isinstance(c_kind, exp.Reference):
            ref_info = _format_ref(c_kind)
            if ref_info:
                target_table, target_col, ref_label = ref_info
                parsed.foreign_key_ref = ref_label
                table.foreign_keys.append(
                    {
                        "constraint_name": None,
                        "source_table": table.table_name,
                        "source_column": col_name,
                        "target_table": target_table,
                        "target_column": target_col,
                    }
                )
        elif isinstance(c_kind, exp.CheckColumnConstraint):
            table.check_constraints.append(c_kind.sql(dialect="postgres"))

    table.columns[col_name] = parsed


def _apply_table_constraint(table: ParsedTable, expr: exp.Expression) -> None:
    if isinstance(expr, exp.PrimaryKey):
        cols = [_clean_ident(c.name) for c in expr.expressions if c.name]
        for col_name in cols:
            if col_name not in table.primary_keys:
                table.primary_keys.append(col_name)
            if col_name in table.columns:
                table.columns[col_name].is_primary_key = True
                table.columns[col_name].is_nullable = False
    elif isinstance(expr, exp.ForeignKey):
        src_cols = [_clean_ident(c.name) for c in expr.expressions if c.name]
        ref_info = _format_ref(expr.args.get("reference"))
        if ref_info:
            target_table, target_col, ref_label = ref_info
            for src_col in src_cols:
                if src_col in table.columns:
                    table.columns[src_col].foreign_key_ref = ref_label
                table.foreign_keys.append(
                    {
                        "constraint_name": None,
                        "source_table": table.table_name,
                        "source_column": src_col,
                        "target_table": target_table,
                        "target_column": target_col,
                    }
                )
    elif isinstance(expr, exp.UniqueColumnConstraint):
        this_expr = expr.this
        cols: list[str] = []
        if isinstance(this_expr, exp.Schema):
            cols = [_clean_ident(c.name) for c in this_expr.expressions if c.name]
        elif hasattr(expr, "expressions") and expr.expressions:
            cols = [_clean_ident(c.name) for c in expr.expressions if c.name]
        if cols:
            table.unique_constraints.append(cols)
            if len(cols) == 1 and cols[0] in table.columns:
                table.columns[cols[0]].is_unique = True
    elif isinstance(expr, exp.Constraint):
        constraint_name = _clean_ident(expr.name) or None
        for inner in expr.expressions:
            if isinstance(inner, exp.ForeignKey):
                src_cols = [_clean_ident(c.name) for c in inner.expressions if c.name]
                ref_info = _format_ref(inner.args.get("reference"))
                if ref_info:
                    target_table, target_col, ref_label = ref_info
                    for src_col in src_cols:
                        if src_col in table.columns:
                            table.columns[src_col].foreign_key_ref = ref_label
                        table.foreign_keys.append(
                            {
                                "constraint_name": constraint_name,
                                "source_table": table.table_name,
                                "source_column": src_col,
                                "target_table": target_table,
                                "target_column": target_col,
                            }
                        )
            else:
                _apply_table_constraint(table, inner)
    elif isinstance(expr, exp.CheckColumnConstraint):
        table.check_constraints.append(expr.sql(dialect="postgres"))


def _split_sql_statements(raw_sql: str) -> list[str]:
    """Fallback splitter preserving basic statements while ignoring empty segments."""
    statements: list[str] = []
    current: list[str] = []
    in_single = False
    in_double = False
    in_dollar = False
    i = 0
    length = len(raw_sql)

    while i < length:
        ch = raw_sql[i]
        nxt = raw_sql[i + 1] if i + 1 < length else ""

        if not in_single and not in_double and ch == "-" and nxt == "-":
            newline = raw_sql.find("\n", i)
            if newline == -1:
                break
            i = newline + 1
            continue
        if not in_single and not in_double and ch == "/" and nxt == "*":
            end = raw_sql.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
            continue
        if ch == "$" and nxt == "$" and not in_single and not in_double:
            in_dollar = not in_dollar
            current.append("$$")
            i += 2
            continue
        if ch == "'" and not in_double and not in_dollar:
            in_single = not in_single
        elif ch == '"' and not in_single and not in_dollar:
            in_double = not in_double
        elif ch == ";" and not in_single and not in_double and not in_dollar:
            stmt = "".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []
            i += 1
            continue

        current.append(ch)
        i += 1

    tail = "".join(current).strip()
    if tail:
        statements.append(tail)
    return statements


def parse_postgresql_schema(raw_sql: str) -> ParsedSchema:
    """Parse PostgreSQL DDL safely with SQLGlot without executing SQL."""
    result = ParsedSchema(dialect="postgresql")
    table_map: dict[str, ParsedTable] = {}

    statements = _split_sql_statements(raw_sql)
    for idx, stmt_sql in enumerate(statements, start=1):
        try:
            parsed_stmt = sqlglot.parse_one(stmt_sql, read="postgres")
        except Exception as exc:
            preview = re.sub(r"\s+", " ", stmt_sql)[:100]
            result.warnings.append(
                f"Statement {idx} could not be parsed cleanly ({type(exc).__name__}): {preview}"
            )
            continue

        if parsed_stmt is None:
            continue

        if isinstance(parsed_stmt, exp.Create):
            kind = str(parsed_stmt.args.get("kind") or "").upper()
            if kind == "TABLE" and isinstance(parsed_stmt.this, exp.Schema):
                table_expr = parsed_stmt.this.this if isinstance(parsed_stmt.this.this, exp.Table) else None
                schema_name, table_name = _extract_table_parts(table_expr)
                if not table_name:
                    result.warnings.append(f"Statement {idx}: CREATE TABLE missing table name.")
                    continue
                table = ParsedTable(
                    schema_name=schema_name,
                    table_name=table_name,
                    raw_sql=stmt_sql,
                )
                for item in parsed_stmt.this.expressions:
                    if isinstance(item, exp.ColumnDef):
                        _apply_column_def(table, item)
                    else:
                        _apply_table_constraint(table, item)
                table_map[table_name] = table

            elif "INDEX" in kind:
                index_expr = parsed_stmt.this
                is_unique = bool(parsed_stmt.args.get("unique")) or "UNIQUE" in kind
                if isinstance(index_expr, exp.Index):
                    index_name = _clean_ident(index_expr.name) or f"idx_{idx}"
                    target_tbl_expr = index_expr.args.get("table")
                    _, target_table = _extract_table_parts(
                        target_tbl_expr if isinstance(target_tbl_expr, exp.Table) else None
                    )
                    params = index_expr.args.get("params")
                    cols: list[str] = []
                    if params and getattr(params, "expressions", None):
                        for p in params.expressions:
                            col_text = p.sql(dialect="postgres").split()[0]
                            cols.append(_clean_ident(col_text))
                    if target_table and target_table in table_map:
                        table_map[target_table].indexes.append(
                            ParsedIndex(
                                index_name=index_name,
                                columns=cols,
                                is_unique=is_unique,
                                raw_sql=stmt_sql,
                            )
                        )
                    else:
                        result.warnings.append(
                            f"Statement {idx}: Index '{index_name}' references unknown table '{target_table}'."
                        )
                else:
                    # Handle basic regex fallback for CREATE INDEX if sqlglot wraps differently
                    match = re.search(
                        r"CREATE\s+(UNIQUE\s+)?INDEX\s+(?:IF\s+NOT\s+EXISTS\s+)?(\"?\w+\"?)\s+ON\s+(?:\"?\w+\"?\.)?(\"?\w+\"?)\s*\(([^)]+)\)",
                        stmt_sql,
                        flags=re.IGNORECASE,
                    )
                    if match:
                        is_uniq = bool(match.group(1))
                        idx_name = _clean_ident(match.group(2))
                        tbl_name = _clean_ident(match.group(3))
                        cols = [_clean_ident(c.split()[0]) for c in match.group(4).split(",") if c.strip()]
                        if tbl_name in table_map:
                            table_map[tbl_name].indexes.append(
                                ParsedIndex(
                                    index_name=idx_name,
                                    columns=cols,
                                    is_unique=is_uniq,
                                    raw_sql=stmt_sql,
                                )
                            )
                    else:
                        result.warnings.append(f"Statement {idx}: Unsupported CREATE INDEX syntax.")
            else:
                result.warnings.append(
                    f"Statement {idx}: Unsupported CREATE {kind or 'object'} statement skipped."
                )

        elif isinstance(parsed_stmt, exp.Alter):
            target_tbl_expr = parsed_stmt.this if isinstance(parsed_stmt.this, exp.Table) else None
            _, table_name = _extract_table_parts(target_tbl_expr)
            table = table_map.get(table_name)
            if not table:
                result.warnings.append(
                    f"Statement {idx}: ALTER TABLE references table '{table_name}' not defined in this schema file."
                )
                continue
            for action in parsed_stmt.args.get("actions", []):
                if isinstance(action, exp.AddConstraint):
                    for item in action.expressions:
                        _apply_table_constraint(table, item)
                elif isinstance(action, exp.ColumnDef):
                    _apply_column_def(table, action)
                else:
                    result.warnings.append(
                        f"Statement {idx}: Partial ALTER TABLE action noted on '{table_name}'."
                    )
        else:
            stmt_type = type(parsed_stmt).__name__
            preview = re.sub(r"\s+", " ", stmt_sql)[:80]
            result.warnings.append(
                f"Statement {idx}: Non-DDL or unsupported statement ({stmt_type}) skipped: {preview}"
            )

    result.tables = list(table_map.values())
    relationships: list[dict[str, str | None]] = []
    seen_rels: set[tuple[str, str, str, str]] = set()
    for table in result.tables:
        for fk in table.foreign_keys:
            key = (
                fk["source_table"] or "",
                fk["source_column"] or "",
                fk["target_table"] or "",
                fk["target_column"] or "",
            )
            if key not in seen_rels:
                seen_rels.add(key)
                relationships.append(fk)
    result.relationships = relationships
    return result
