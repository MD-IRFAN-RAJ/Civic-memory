from __future__ import annotations

from collections import defaultdict
import re

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import KnowledgeObject
from app.services.graph_adapter import GraphStorageAdapter, NetworkXGraphAdapter


class KnowledgeGraphService:
    def __init__(self, adapter: GraphStorageAdapter | None = None) -> None:
        self.adapter = adapter or NetworkXGraphAdapter()

    def build_graph(self, db: Session, organization_id: int | None = None, public_only: bool = False) -> nx.MultiDiGraph:
        networkx_graph = nx.MultiDiGraph()
        self.adapter = NetworkXGraphAdapter(networkx_graph)

        stmt = select(KnowledgeObject)
        if organization_id is not None:
            stmt = stmt.where(KnowledgeObject.organization_id == organization_id)
        if public_only:
            stmt = stmt.where(KnowledgeObject.is_public.is_(True))

        objects = db.scalars(stmt).all()

        by_record: dict[int, list[KnowledgeObject]] = defaultdict(list)
        by_stakeholder: dict[str, list[KnowledgeObject]] = defaultdict(list)

        for row in objects:
            node_id = self._node_id(row.id)
            attrs = {
                "object_id": row.id,
                "title": row.title,
                "summary": row.summary,
                "status": row.status,
                "event_date": row.event_date.isoformat() if row.event_date else None,
                "confidence": row.confidence,
                "metadata": row.metadata_json,
            }
            self.adapter.add_node(node_id, row.object_type, attrs)

            by_record[row.community_record_id].append(row)
            for stakeholder in row.stakeholders or []:
                by_stakeholder[stakeholder.lower()].append(row)

        # Relationship edges from fused metadata.
        for row in objects:
            node_id = self._node_id(row.id)
            relationships = (row.metadata_json or {}).get("relationships", [])
            if not isinstance(relationships, list):
                continue

            for rel in relationships:
                if not isinstance(rel, dict):
                    continue
                target_id = rel.get("target_knowledge_object_id")
                edge_type = rel.get("type", "related_to")
                if isinstance(target_id, int):
                    target_node = self._node_id(target_id)
                    if self.adapter.has_node(target_node):
                        self.adapter.add_edge(node_id, target_node, edge_type)

        # Implicit graph edges by source and stakeholder co-occurrence.
        for rows in by_record.values():
            self._connect_group(self.adapter, rows, relation="references")

        for rows in by_stakeholder.values():
            self._connect_group(self.adapter, rows, relation="related_to")

        return networkx_graph

    def get_node_payload(self, graph: nx.MultiDiGraph | None, node_id: str) -> dict:
        adapter = self.adapter
        if graph is not None and (not isinstance(adapter, NetworkXGraphAdapter) or adapter.graph is not graph):
            adapter = NetworkXGraphAdapter(graph)

        attrs = adapter.get_node(node_id)
        if attrs is None:
            raise KeyError(node_id)

        neighbors = []
        if isinstance(adapter, NetworkXGraphAdapter):
            neighbors = sorted(set(adapter.graph.successors(node_id)).union(set(adapter.graph.predecessors(node_id))))

        return {
            "node_id": node_id,
            "node_type": attrs.get("object_type", "unknown"),
            "attributes": attrs,
            "neighbors": neighbors,
        }

    def find_path(self, graph: nx.MultiDiGraph | None, source_id: str, target_id: str) -> list[str]:
        adapter = self.adapter
        if graph is not None and (not isinstance(adapter, NetworkXGraphAdapter) or adapter.graph is not graph):
            adapter = NetworkXGraphAdapter(graph)
        return adapter.find_path(source_id, target_id)

    def related_nodes(self, graph: nx.MultiDiGraph | None, node_id: str, limit: int = 10) -> list[dict]:
        adapter = self.adapter
        if graph is not None and (not isinstance(adapter, NetworkXGraphAdapter) or adapter.graph is not graph):
            adapter = NetworkXGraphAdapter(graph)
        return adapter.get_related(node_id, limit)

    def connected_context(self, graph: nx.MultiDiGraph | None, node_ids: list[str], limit: int = 6) -> list[tuple[str, str]]:
        context: list[tuple[str, str]] = []
        seen: set[str] = set()

        for node_id in node_ids:
            related = self.related_nodes(graph, node_id=node_id, limit=limit)
            for item in related:
                rid = item["node_id"]
                if rid in seen:
                    continue
                seen.add(rid)
                attrs = item["attributes"]
                context.append((rid, f"{attrs.get('title', '')}: {attrs.get('summary', '')}".strip()))
                if len(context) >= limit:
                    return context

        return context

    def _connect_group(self, adapter: GraphStorageAdapter, rows: list[KnowledgeObject], relation: str) -> None:
        if len(rows) < 2:
            return
        for idx in range(len(rows) - 1):
            src = self._node_id(rows[idx].id)
            dst = self._node_id(rows[idx + 1].id)
            adapter.add_edge(src, dst, relation)

    def _node_id(self, object_id: int) -> str:
        return f"ko:{object_id}"

