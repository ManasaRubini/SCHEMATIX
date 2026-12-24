from typing import Any, Literal

from pydantic import BaseModel


NodeType = Literal["file", "function", "query", "table", "column"]
ConfidenceLevel = Literal["confirmed", "inferred", "uncertain"]


class GraphNodeResponse(BaseModel):
    id: str
    node_type: str
    label: str
    subtitle: str | None = None
    layer: int = 0
    confidence_level: str = "confirmed"
    metadata: dict[str, Any] = {}


class GraphEdgeResponse(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    confidence_level: str = "confirmed"
    metadata: dict[str, Any] = {}


class GraphStatsResponse(BaseModel):
    total_nodes: int = 0
    total_edges: int = 0
    files: int = 0
    functions: int = 0
    queries: int = 0
    tables: int = 0
    columns: int = 0
    confirmed_edges: int = 0
    inferred_edges: int = 0
    uncertain_edges: int = 0


class DependencyGraphResponse(BaseModel):
    project_id: str
    stats: GraphStatsResponse
    nodes: list[GraphNodeResponse] = []
    edges: list[GraphEdgeResponse] = []


class TraceDependentItem(BaseModel):
    node_id: str
    node_type: str
    label: str
    depth: int
    confidence_level: str
    path: list[str] = []


class DependencyTraceResponse(BaseModel):
    project_id: str
    target_node_id: str
    algorithm: str
    direct_dependents: list[TraceDependentItem] = []
    indirect_dependents: list[TraceDependentItem] = []
    impacted_node_ids: list[str] = []
    impacted_edge_ids: list[str] = []
    paths: list[list[str]] = []
