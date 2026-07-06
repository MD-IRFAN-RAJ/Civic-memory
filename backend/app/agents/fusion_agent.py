import asyncio
import math
from typing import Any

from app.agents.base import BaseAgent
from app.agents.schemas import FusionInput, FusedKnowledge, CivicEntity
from app.services.ai_provider import AIProvider

def cosine_similarity(v1: list[float], v2: list[float]) -> float:
    dot_product = sum(a * b for a, b in zip(v1, v2))
    norm_a = math.sqrt(sum(a * a for a in v1))
    norm_b = math.sqrt(sum(b * b for b in v2))
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot_product / (norm_a * norm_b)

class KnowledgeFusionAgent(BaseAgent[FusionInput, FusedKnowledge]):
    def __init__(self, ai_provider: AIProvider):
        self.ai_provider = ai_provider

    async def execute(self, payload: FusionInput) -> FusedKnowledge:
        new_entities = payload.new_knowledge.entities
        
        all_existing = []
        for ek in payload.existing_knowledge:
            all_existing.extend(ek.entities)

        if not new_entities:
            return FusedKnowledge(nodes=all_existing, edges=[], conflicts_resolved=0)
        
        if not all_existing:
            return FusedKnowledge(nodes=new_entities, edges=[], conflicts_resolved=0)

        # Generate embeddings for existing
        existing_texts = [e.summary for e in all_existing]
        existing_embeddings = await asyncio.to_thread(self.ai_provider.generate_embeddings, existing_texts)
        
        # Generate embeddings for new
        new_texts = [e.summary for e in new_entities]
        new_embeddings = await asyncio.to_thread(self.ai_provider.generate_embeddings, new_texts)

        merged_nodes = []
        unmerged_existing = list(all_existing)
        conflicts_resolved = 0
        
        for new_idx, new_entity in enumerate(new_entities):
            new_emb = new_embeddings[new_idx]
            
            best_match_idx = -1
            best_score = -1.0
            
            for ex_idx, ex_emb in enumerate(existing_embeddings):
                # Skip if already merged/removed from consideration
                if unmerged_existing[ex_idx] is None:
                    continue
                    
                score = cosine_similarity(new_emb, ex_emb)
                if score > best_score:
                    best_score = score
                    best_match_idx = ex_idx
            
            if best_score > 0.85 and best_match_idx != -1:
                # Merge!
                existing_match = unmerged_existing[best_match_idx]
                
                # Call AIProvider to intelligently fuse
                fused_dict = await asyncio.to_thread(
                    self.ai_provider.fuse_entities,
                    new_entity.model_dump(),
                    existing_match.model_dump()
                )
                
                merged_nodes.append(CivicEntity(**fused_dict))
                # Mark as handled
                unmerged_existing[best_match_idx] = None
                conflicts_resolved += 1
            else:
                # Keep new entity independent
                merged_nodes.append(new_entity)

        # Add remaining unmerged existing entities
        for ex in unmerged_existing:
            if ex is not None:
                merged_nodes.append(ex)
                
        # Aggregate all relationships into edges
        edges = []
        for node in merged_nodes:
            for rel in node.relationships:
                edges.append({
                    "source_id": node.id,
                    "target_id": rel.get("target_id"),
                    "type": rel.get("type", "RELATED_TO")
                })

        return FusedKnowledge(
            nodes=merged_nodes,
            edges=edges,
            conflicts_resolved=conflicts_resolved
        )
