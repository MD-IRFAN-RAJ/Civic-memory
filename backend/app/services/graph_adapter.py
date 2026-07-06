from abc import ABC, abstractmethod
from typing import Any
import re
import networkx as nx

class GraphStorageAdapter(ABC):
    """Abstract Base Class for graph database storage operations."""

    @abstractmethod
    def add_node(self, node_id: str, node_type: str, attributes: dict[str, Any]) -> None:
        """Add or update a node in the graph."""
        pass

    @abstractmethod
    def add_edge(self, source_id: str, target_id: str, edge_type: str, attributes: dict[str, Any] = None) -> None:
        """Add an edge between two nodes."""
        pass

    @abstractmethod
    def remove_node(self, node_id: str) -> None:
        """Remove a node and all its connected edges."""
        pass

    @abstractmethod
    def get_node(self, node_id: str) -> dict[str, Any] | None:
        """Retrieve attributes of a node."""
        pass

    @abstractmethod
    def has_node(self, node_id: str) -> bool:
        """Check if a node exists in the graph."""
        pass

    @abstractmethod
    def find_path(self, source_id: str, target_id: str) -> list[str]:
        """Find the shortest path between two nodes."""
        pass

    @abstractmethod
    def get_related(self, node_id: str, limit: int = 10) -> list[dict[str, Any]]:
        """Get related nodes based on similarity and connectivity."""
        pass


class NetworkXGraphAdapter(GraphStorageAdapter):
    """In-memory GraphStorageAdapter implementation wrapping NetworkX."""

    def __init__(self, graph: nx.MultiDiGraph | None = None) -> None:
        self.graph = graph if graph is not None else nx.MultiDiGraph()

    def add_node(self, node_id: str, node_type: str, attributes: dict[str, Any]) -> None:
        self.graph.add_node(node_id, object_type=node_type, **attributes)

    def add_edge(self, source_id: str, target_id: str, edge_type: str, attributes: dict[str, Any] = None) -> None:
        self.graph.add_edge(source_id, target_id, relation=edge_type, **(attributes or {}))

    def remove_node(self, node_id: str) -> None:
        if self.graph.has_node(node_id):
            self.graph.remove_node(node_id)

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        if not self.graph.has_node(node_id):
            return None
        return dict(self.graph.nodes[node_id])

    def has_node(self, node_id: str) -> bool:
        return self.graph.has_node(node_id)

    def find_path(self, source_id: str, target_id: str) -> list[str]:
        if not self.graph.has_node(source_id) or not self.graph.has_node(target_id):
            return []
        undirected = self.graph.to_undirected()
        try:
            return nx.shortest_path(undirected, source=source_id, target=target_id)
        except nx.NetworkXNoPath:
            return []

    def get_related(self, node_id: str, limit: int = 10) -> list[dict[str, Any]]:
        if not self.graph.has_node(node_id):
            return []

        center = self.graph.nodes[node_id]
        center_tokens = self._tokens(f"{center.get('title', '')} {center.get('summary', '')}")

        candidates = []
        for other in self.graph.nodes:
            if other == node_id:
                continue
            attrs = self.graph.nodes[other]
            tokens = self._tokens(f"{attrs.get('title', '')} {attrs.get('summary', '')}")
            overlap = len(center_tokens.intersection(tokens))
            edge_bonus = 1 if self.graph.has_edge(node_id, other) or self.graph.has_edge(other, node_id) else 0
            score = overlap + edge_bonus
            if score > 0:
                candidates.append((score, other, attrs))

        candidates.sort(key=lambda item: item[0], reverse=True)
        payload: list[dict] = []
        for score, node, attrs in candidates[:limit]:
            payload.append(
                {
                    "node_id": node,
                    "node_type": attrs.get("object_type", "unknown"),
                    "attributes": {**dict(attrs), "semantic_score": score},
                    "neighbors": list(self.graph.neighbors(node)),
                }
            )
        return payload

    def _tokens(self, text: str) -> set[str]:
        return {token for token in re.findall(r"[a-z0-9]+", text.lower()) if len(token) > 2}


class Neo4jGraphAdapter(GraphStorageAdapter):
    """Stub/Draft implementation for future Neo4j production integration."""

    def __init__(self, uri: str = "bolt://localhost:7687", auth: tuple[str, str] = ("neo4j", "password")) -> None:
        self.uri = uri
        self.auth = auth
        # In a real environment, we would initialize the driver:
        # from neo4j import GraphDatabase
        # self.driver = GraphDatabase.driver(uri, auth=auth)
        self.driver = None

    def add_node(self, node_id: str, node_type: str, attributes: dict[str, Any]) -> None:
        # Example cypher query:
        # query = f"MERGE (n:{node_type} {{id: $node_id}}) SET n += $attributes"
        pass

    def add_edge(self, source_id: str, target_id: str, edge_type: str, attributes: dict[str, Any] = None) -> None:
        # Example cypher query:
        # query = f"MATCH (a), (b) WHERE a.id = $source_id AND b.id = $target_id MERGE (a)-[r:{edge_type}]->(b)"
        pass

    def remove_node(self, node_id: str) -> None:
        # Example cypher query:
        # query = "MATCH (n {id: $node_id}) DETACH DELETE n"
        pass

    def get_node(self, node_id: str) -> dict[str, Any] | None:
        # Example cypher query to fetch and format node attributes
        return None

    def has_node(self, node_id: str) -> bool:
        return False

    def find_path(self, source_id: str, target_id: str) -> list[str]:
        # Example cypher query finding shortestPath:
        # query = "MATCH p = shortestPath((a {id: $source_id})-[*]-(b {id: $target_id})) RETURN [n in nodes(p) | n.id] AS path"
        return []

    def get_related(self, node_id: str, limit: int = 10) -> list[dict[str, Any]]:
        # Example cypher query resolving 1-hop and 2-hop neighbors or using graph embeddings
        return []
