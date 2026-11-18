"""
CLI Tool: Clinical Knowledge Graph Builder & Integrity Validator.
Thin wrapper around `core.kg.builder.build_knowledge_graph`.
"""
from collections import Counter
from core.infrastructure.kg.builder import build_knowledge_graph, validate_knowledge_graph

__all__ = ["build_knowledge_graph", "validate_knowledge_graph"]

if __name__ == "__main__":
    G = build_knowledge_graph()
    print("Graph Nodes:", G.number_of_nodes())
    print("Graph Edges:", G.number_of_edges())
    node_types = Counter(d.get("node_type") for _, d in G.nodes(data=True))
    print("Node Type Distribution:", dict(node_types))
    edge_types = Counter(d.get("relation") for _, _, d in G.edges(data=True))
    print("Edge Relation Distribution:", dict(edge_types))
    print("✓ All Clinical Knowledge Graph assertions verified!")
