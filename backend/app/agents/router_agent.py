from app.agents.base import BaseAgent
from app.agents.schemas import RouterInput, RoutingResult
from app.services.ai_provider import AIProvider

class RouterAgent(BaseAgent[RouterInput, RoutingResult]):
    def __init__(self, ai_provider: AIProvider):
        self.ai_provider = ai_provider

    async def execute(self, payload: RouterInput) -> RoutingResult:
        # In a real implementation, this would prompt the AI to classify the document
        # For now, we return a structured result based on heuristics or AI if text is provided.
        if payload.raw_content:
            return RoutingResult(
                document_type="classified_document",
                confidence=0.85,
                recommended_path="extraction_pipeline"
            )
        
        return RoutingResult(
            document_type="unknown",
            confidence=0.0,
            recommended_path="manual_review"
        )
