class GraphNodeModel {
  final String id;
  final String nodeType;
  final String label;
  final String? subtitle;
  final int layer;
  final String confidenceLevel;
  final Map<String, dynamic> metadata;

  const GraphNodeModel({
    required this.id,
    required this.nodeType,
    required this.label,
    this.subtitle,
    required this.layer,
    required this.confidenceLevel,
    required this.metadata,
  });

  factory GraphNodeModel.fromJson(Map<String, dynamic> json) {
    return GraphNodeModel(
      id: json['id'] as String,
      nodeType: json['node_type'] as String? ?? 'table',
      label: json['label'] as String? ?? '',
      subtitle: json['subtitle'] as String?,
      layer: json['layer'] as int? ?? 2,
      confidenceLevel: json['confidence_level'] as String? ?? 'confirmed',
      metadata: Map<String, dynamic>.from(json['metadata'] as Map? ?? {}),
    );
  }
}

class GraphEdgeModel {
  final String id;
  final String source;
  final String target;
  final String relationshipType;
  final String confidenceLevel;

  const GraphEdgeModel({
    required this.id,
    required this.source,
    required this.target,
    required this.relationshipType,
    required this.confidenceLevel,
  });

  factory GraphEdgeModel.fromJson(Map<String, dynamic> json) {
    return GraphEdgeModel(
      id: json['id'] as String,
      source: json['source'] as String,
      target: json['target'] as String,
      relationshipType: json['relationship_type'] as String? ?? 'DEPENDS_ON',
      confidenceLevel: json['confidence_level'] as String? ?? 'confirmed',
    );
  }
}

class GraphStatsModel {
  final int totalNodes;
  final int totalEdges;
  final int files;
  final int functions;
  final int queries;
  final int tables;
  final int columns;
  final int confirmedEdges;
  final int inferredEdges;
  final int uncertainEdges;

  const GraphStatsModel({
    required this.totalNodes,
    required this.totalEdges,
    required this.files,
    required this.functions,
    required this.queries,
    required this.tables,
    required this.columns,
    required this.confirmedEdges,
    required this.inferredEdges,
    required this.uncertainEdges,
  });

  factory GraphStatsModel.fromJson(Map<String, dynamic> json) {
    return GraphStatsModel(
      totalNodes: json['total_nodes'] as int? ?? 0,
      totalEdges: json['total_edges'] as int? ?? 0,
      files: json['files'] as int? ?? 0,
      functions: json['functions'] as int? ?? 0,
      queries: json['queries'] as int? ?? 0,
      tables: json['tables'] as int? ?? 0,
      columns: json['columns'] as int? ?? 0,
      confirmedEdges: json['confirmed_edges'] as int? ?? 0,
      inferredEdges: json['inferred_edges'] as int? ?? 0,
      uncertainEdges: json['uncertain_edges'] as int? ?? 0,
    );
  }
}

class DependencyGraphModel {
  final String projectId;
  final GraphStatsModel stats;
  final List<GraphNodeModel> nodes;
  final List<GraphEdgeModel> edges;

  const DependencyGraphModel({
    required this.projectId,
    required this.stats,
    required this.nodes,
    required this.edges,
  });

  factory DependencyGraphModel.fromJson(Map<String, dynamic> json) {
    return DependencyGraphModel(
      projectId: json['project_id'] as String,
      stats: GraphStatsModel.fromJson(Map<String, dynamic>.from(json['stats'] as Map? ?? {})),
      nodes: (json['nodes'] as List? ?? [])
          .map((e) => GraphNodeModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      edges: (json['edges'] as List? ?? [])
          .map((e) => GraphEdgeModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
    );
  }
}

class TraceDependentModel {
  final String nodeId;
  final String nodeType;
  final String label;
  final int depth;
  final String confidenceLevel;
  final List<String> path;

  const TraceDependentModel({
    required this.nodeId,
    required this.nodeType,
    required this.label,
    required this.depth,
    required this.confidenceLevel,
    required this.path,
  });

  factory TraceDependentModel.fromJson(Map<String, dynamic> json) {
    return TraceDependentModel(
      nodeId: json['node_id'] as String,
      nodeType: json['node_type'] as String? ?? 'unknown',
      label: json['label'] as String? ?? '',
      depth: json['depth'] as int? ?? 1,
      confidenceLevel: json['confidence_level'] as String? ?? 'confirmed',
      path: (json['path'] as List? ?? []).map((e) => e.toString()).toList(),
    );
  }
}

class DependencyTraceModel {
  final String targetNodeId;
  final String algorithm;
  final List<TraceDependentModel> directDependents;
  final List<TraceDependentModel> indirectDependents;
  final Set<String> impactedNodeIds;
  final Set<String> impactedEdgeIds;
  final List<List<String>> paths;

  const DependencyTraceModel({
    required this.targetNodeId,
    required this.algorithm,
    required this.directDependents,
    required this.indirectDependents,
    required this.impactedNodeIds,
    required this.impactedEdgeIds,
    required this.paths,
  });

  factory DependencyTraceModel.fromJson(Map<String, dynamic> json) {
    return DependencyTraceModel(
      targetNodeId: json['target_node_id'] as String,
      algorithm: json['algorithm'] as String? ?? 'bfs',
      directDependents: (json['direct_dependents'] as List? ?? [])
          .map((e) => TraceDependentModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      indirectDependents: (json['indirect_dependents'] as List? ?? [])
          .map((e) => TraceDependentModel.fromJson(Map<String, dynamic>.from(e as Map)))
          .toList(),
      impactedNodeIds: (json['impacted_node_ids'] as List? ?? []).map((e) => e.toString()).toSet(),
      impactedEdgeIds: (json['impacted_edge_ids'] as List? ?? []).map((e) => e.toString()).toSet(),
      paths: (json['paths'] as List? ?? [])
          .map((p) => (p as List).map((e) => e.toString()).toList())
          .toList(),
    );
  }
}
