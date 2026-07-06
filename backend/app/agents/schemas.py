from pydantic import BaseModel, Field
from typing import Any

class AgentInput(BaseModel):
    """Base input for all agents."""
    pass

class AgentOutput(BaseModel):
    """Base output for all agents."""
    pass

# Router Agent
class RouterInput(AgentInput):
    raw_content: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

class RoutingResult(AgentOutput):
    document_type: str
    confidence: float
    recommended_path: str

# Knowledge Extraction Agent
class ExtractionInput(AgentInput):
    raw_text: str
    routing_context: RoutingResult | None = None

import uuid

class CivicEntity(BaseModel):
    id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    entity_type: str # Decision, Policy, Complaint, Event
    summary: str
    key_entities: list[str] = Field(default_factory=list)
    confidence: float
    source_ids: list[str] = Field(default_factory=list)
    relationships: list[dict[str, Any]] = Field(default_factory=list)

class ExtractedKnowledge(AgentOutput):
    entities: list[CivicEntity] = Field(default_factory=list)

# Knowledge Fusion Agent
class FusionInput(AgentInput):
    new_knowledge: ExtractedKnowledge
    existing_knowledge: list[ExtractedKnowledge] = Field(default_factory=list)

class FusedKnowledge(AgentOutput):
    nodes: list[CivicEntity] = Field(default_factory=list)
    edges: list[dict[str, Any]] = Field(default_factory=list)
    conflicts_resolved: int = 0

# Insight Agent
class InsightInput(AgentInput):
    fused_knowledge: list[FusedKnowledge] = Field(default_factory=list)

class Insight(BaseModel):
    issue_cluster: str
    description: str
    frequency: int

class InsightResult(AgentOutput):
    insights: list[Insight] = Field(default_factory=list)

# Memory Agent
class MemoryQuery(AgentInput):
    query: str
    context_filters: dict[str, Any] = Field(default_factory=dict)

class MemoryResponse(AgentOutput):
    answer: str
    sources: list[str] = Field(default_factory=list)

# Timeline Agent
class TimelineInput(AgentInput):
    topic: str
    historical_context: list[CivicEntity] = Field(default_factory=list)

class TimelineEvent(BaseModel):
    date: str
    description: str

class TimelineResult(AgentOutput):
    topic: str
    events: list[TimelineEvent] = Field(default_factory=list)
