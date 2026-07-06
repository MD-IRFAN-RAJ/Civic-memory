import asyncio
from app.agents.base import BaseAgent
from app.agents.schemas import ExtractionInput, ExtractedKnowledge, CivicEntity
from app.services.ai_provider import AIProvider

class KnowledgeExtractionAgent(BaseAgent[ExtractionInput, ExtractedKnowledge]):
    def __init__(self, ai_provider: AIProvider):
        self.ai_provider = ai_provider

    async def execute(self, payload: ExtractionInput) -> ExtractedKnowledge:
        # Delegate to the AI provider for extraction
        # Since ai_provider.extract_knowledge is synchronous, we run it in a thread
        if not payload.raw_text:
            return ExtractedKnowledge(entities=[])
            
        knowledge_objects = await asyncio.to_thread(
            self.ai_provider.extract_knowledge,
            payload.raw_text
        )
        
        entities = []
        for ko in knowledge_objects:
            entities.append(CivicEntity(
                entity_type=ko.object_type,
                summary=ko.summary,
                key_entities=[ko.entities] if isinstance(ko.entities, str) else (ko.entities or []),
                confidence=ko.confidence or 1.0
            ))
            
        return ExtractedKnowledge(entities=entities)
