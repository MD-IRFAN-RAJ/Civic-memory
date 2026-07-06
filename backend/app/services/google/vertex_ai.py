from __future__ import annotations

import asyncio
import json
import logging
import re
from typing import AsyncGenerator

from tenacity import retry, stop_after_attempt, wait_exponential

import vertexai
from vertexai.language_models import TextEmbeddingModel
from vertexai.generative_models import GenerativeModel

from app.core.settings import AppSettings
from app.schemas import Citation, KnowledgeObject
from app.services.ai_provider import AIProvider, QueryAnswer, RetrievedChunk

logger = logging.getLogger(__name__)


class VertexPromptRegistry:
    def __init__(self) -> None:
        self.templates = {
            "extract_knowledge": (
                "Analyze this community document and extract ALL specific and granular institutional knowledge objects.\n"
                "Each distinct policy, rule, guideline, notice, task, project, or outcome must be extracted as an independent object.\n"
                "Do NOT create generic objects like 'Community Guidelines' or 'Notice Board'. Instead, extract specific rules as separate objects "
                "with highly precise titles (e.g. 'Registration of Domestic Help', 'Visitor Entry Rules', 'Parking Policy', 'Dress Code').\n\n"
                "For each object, extract:\n"
                "- 'type': One of 'Rule', 'Guideline', 'Notice', 'Project', 'Financial Record', 'Meeting Outcome', 'Decision', 'Policy', 'Complaint', 'Maintenance', 'Vendor', 'Task', 'Event', 'Announcement', 'Member Request'\n"
                "- 'title': A short, highly specific, descriptive title (e.g. 'Registration of Domestic Help', NOT 'Community Rules')\n"
                "- 'summary': A brief one-sentence summary of the rule/item.\n"
                "- 'description': A detailed description.\n"
                "- 'keywords': An array of 3-6 key search terms.\n"
                "- 'page_number': The page number (integer, extracted from '[Page X]' markers in the text)\n"
                "- 'section_heading': The section heading/title from the document.\n"
                "- 'evidence': The EXACT, unmodified paragraph or sentence from the text containing this object's factual rule.\n"
                "- 'status': One of 'approved', 'pending', 'rejected', 'completed', 'scheduled', 'cancelled', 'announced', 'unknown'\n"
                "- 'date': The date of the item in YYYY-MM-DD format (if any)\n"
                "- 'stakeholders': A list of key persons/roles/departments involved\n"
                "- 'question_examples': A list of exactly 5 natural-language questions that a user might ask about this specific object (e.g. ['Why register domestic help?', 'Domestic help entry', 'How to enter helpers', 'Security rules for maids', 'Delivery personnel verification'])\n"
                "- 'confidence': A float between 0.0 and 1.0\n\n"
                "Return ONLY a JSON array of these objects. Do not wrap in markdown or add explanations.\n\n"
                "Text:\n{text}"
            ),
            "answer_query": (
                "You are Civic Memory AI, a Community Knowledge Assistant.\n"
                "Answer the user's question using ONLY the provided structured Knowledge Objects.\n\n"
                "Knowledge Objects:\n{evidence}\n\n"
                "Question:\n{question}\n\n"
                "Rules:\n"
                "1. Answer the question directly and naturally. Do NOT use any preambles like 'Based on retrieved records...' or 'According to the document...'.\n"
                "2. Your answer must be fully grounded in the provided 'Evidence' text. Do not invent details.\n"
                "3. If the provided objects do not contain the answer, return EXACTLY this JSON:\n"
                "   {{\"answer\": \"I couldn't find information about this in the uploaded community records.\", \"why\": null, \"evidence\": null, \"source\": null, \"page_number\": null, \"related_policies\": [], \"related_decisions\": [], \"confidence\": 0.0}}\n"
                "4. Return ONLY a JSON object with keys:\n"
                "   - 'answer': The concise natural-language answer.\n"
                "   - 'why': A short 1-sentence explanation of the rationale.\n"
                "   - 'evidence': The exact sentence or paragraph from the evidence that contains the facts.\n"
                "   - 'source': The title of the source document.\n"
                "   - 'page_number': The page number containing the information (integer).\n"
                "   - 'related_policies': A list of related policy names (strings).\n"
                "   - 'related_decisions': A list of related decisions (strings).\n"
                "   - 'confidence': A float between 0.0 and 1.0.\n"
            ),
            "filter_relevance": (
                "You are a relevance filtering assistant. You will determine which candidate Knowledge Objects contain direct factual evidence to answer the user's question.\n\n"
                "Question:\n{question}\n\n"
                "Candidates:\n{candidates}\n\n"
                "Evaluate each candidate. Return ONLY a JSON list of the integer IDs (from 0 to N-1) of the candidates that are directly relevant and contain information to answer the question, e.g. [0, 3]. If none are relevant, return [].\n"
                "Do not return any other text or explanation."
            ),
            "generate_insights": (
                "Analyze the following civic text and generate insights.\n"
                "Return ONLY a JSON array of objects with keys: 'title' (string), 'summary' (string), "
                "and 'confidence' (float).\n\n"
                "Context:\n{context}"
            ),
            "summarize_document": (
                "Create a concise factual summary of the following document.\n"
                "Return ONLY a JSON object with a single key 'summary' containing the text.\n\n"
                "Document:\n{text}"
            ),
            "fuse_entities": (
                "Merge the following two civic entities into a single unified entity.\n"
                "Resolve any factual conflicts. Track provenance.\n"
                "Return ONLY a JSON object with keys: 'summary' (string), 'confidence' (float), "
                "and 'relationships' (array of objects with 'target_id' and 'type').\n\n"
                "Entity A:\n{entity_a}\n\n"
                "Entity B:\n{entity_b}"
            ),
        }

    def get(self, key: str) -> str:
        return self.templates[key]


class GoogleVertexAIProvider(AIProvider):
    def __init__(self, settings: AppSettings) -> None:
        self.settings = settings
        self.prompts = VertexPromptRegistry()
        vertexai.init(project=settings.google_cloud_project, location=settings.google_cloud_location)
        self.embedding_model = TextEmbeddingModel.from_pretrained(self.settings.vertex_embedding_model)
        self.gen_model = GenerativeModel(self.settings.vertex_model_name)

    def _clean_json_output(self, text: str) -> str:
        # Strip markdown formatting for JSON if present
        text = text.strip()
        if text.startswith("```json"):
            text = text[7:]
        if text.startswith("```"):
            text = text[3:]
        if text.endswith("```"):
            text = text[:-3]
        return text.strip()

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def extract_knowledge(self, ocr_text: str, max_objects_per_type: int = 3) -> list[KnowledgeObject]:
        from app.schemas import KnowledgeObjectType
        prompt = self.prompts.get("extract_knowledge").format(max_objects=max_objects_per_type * 3, text=ocr_text)
        response = self.gen_model.generate_content(prompt)
        
        try:
            data = json.loads(self._clean_json_output(response.text))
            objs = []
            for item in data:
                # Map keys cleanly to fit Pydantic KnowledgeObject
                obj_type = item.get("type") or item.get("object_type") or "Policy"
                obj_type_capitalized = obj_type.title()
                if obj_type_capitalized not in [t.value for t in KnowledgeObjectType]:
                    obj_type_capitalized = "Policy"
                
                # Build metadata dict
                meta = {
                    "page": item.get("page_number") or item.get("page"),
                    "section": item.get("section_heading") or item.get("section"),
                    "heading": item.get("heading") or item.get("title"),
                    "question_examples": item.get("question_examples") or []
                }
                
                # Parse date string if any
                item_date = None
                date_str = item.get("date")
                if date_str:
                    try:
                        from datetime import datetime
                        item_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                    except ValueError:
                        pass
                
                objs.append(KnowledgeObject(
                    object_type=KnowledgeObjectType(obj_type_capitalized),
                    title=item.get("title") or "Extracted Item",
                    summary=item.get("summary") or item.get("description") or "",
                    status=item.get("status") or "unknown",
                    date=item_date,
                    stakeholders=item.get("stakeholders") or [],
                    confidence=item.get("confidence") or 1.0,
                    metadata=meta,
                    source_snippet=item.get("evidence") or item.get("source_snippet") or item.get("description") or item.get("summary") or "",
                    description=item.get("description") or item.get("summary") or "",
                    keywords=item.get("keywords") or [],
                    page_number=item.get("page_number") or item.get("page"),
                    source_document=item.get("source_document"),
                    section_heading=item.get("section_heading") or item.get("section"),
                    evidence=item.get("evidence") or item.get("source_snippet") or "",
                ))
            return objs
        except Exception as e:
            logger.error(f"Failed to parse extraction output: {e}")
            return []

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def generate_embeddings(self, chunks: list[str]) -> list[list[float]]:
        if not chunks:
            return []
        embeddings = self.embedding_model.get_embeddings(chunks)
        return [emb.values for emb in embeddings]

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def answer_query(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> QueryAnswer:
        if not retrieved_chunks:
            return QueryAnswer(
                answer="I couldn't find information about this in the uploaded community records.",
                confidence=0.0,
                citations=[]
            )

        evidence = "\n\n".join(
            f"Source Document: {chunk.source_title}\n"
            f"Page: {chunk.page or 1}\n"
            f"Section Heading: {chunk.section or 'General'}\n"
            f"Title: {chunk.heading or 'General'}\n"
            f"Excerpt / Evidence: {chunk.text}\n"
            for chunk in retrieved_chunks
        )
        prompt = self.prompts.get("answer_query").format(evidence=evidence, question=question)
        
        response = self.gen_model.generate_content(prompt)
        
        answer_text = "I couldn't find information about this in the uploaded community records."
        confidence = 0.0
        citations = []
        why = None
        evidence_val = None
        source_val = None
        page_val = None
        rel_pol = []
        rel_dec = []
        
        try:
            data = json.loads(self._clean_json_output(response.text))
            answer_text = data.get("answer", answer_text)
            confidence = data.get("confidence", confidence)
            why = data.get("why")
            evidence_val = data.get("evidence")
            source_val = data.get("source")
            page_val = data.get("page_number") or data.get("page")
            rel_pol = data.get("related_policies") or []
            rel_dec = data.get("related_decisions") or []
            
            gemini_citations = data.get("citations") or []
            if not gemini_citations and data.get("evidence"):
                # Synthesize a citation if missing from the output schema but evidence exists
                gemini_citations = [{
                    "source_title": source_val or "Record",
                    "snippet": evidence_val or "",
                    "page": page_val or 1
                }]

            for g_cit in gemini_citations:
                g_title = str(g_cit.get("source_title", "")).lower()
                matching_chunk = None
                
                for chunk in retrieved_chunks:
                    if chunk.source_title.lower() == g_title or g_title in chunk.source_title.lower():
                        matching_chunk = chunk
                        break
                        
                if not matching_chunk and retrieved_chunks:
                    matching_chunk = retrieved_chunks[0]
                    
                citations.append(
                    Citation(
                        embedding_id=matching_chunk.embedding_id if matching_chunk else -1,
                        community_record_id=matching_chunk.community_record_id if matching_chunk else None,
                        knowledge_object_id=matching_chunk.knowledge_object_id if matching_chunk else None,
                        source_title=g_cit.get("source_title") or (matching_chunk.source_title if matching_chunk else "Unknown Source"),
                        snippet=g_cit.get("snippet") or (matching_chunk.text[:260] if matching_chunk else ""),
                        score=matching_chunk.score if matching_chunk else 1.0,
                    )
                )
        except Exception as e:
            logger.error(f"Failed to parse query answer output: {e}")
            answer_text = response.text
            citations = [
                Citation(
                    embedding_id=chunk.embedding_id,
                    community_record_id=chunk.community_record_id,
                    knowledge_object_id=chunk.knowledge_object_id,
                    source_title=chunk.source_title,
                    snippet=chunk.text[:260],
                    score=chunk.score,
                )
                for chunk in retrieved_chunks[:3]
            ]
            
        return QueryAnswer(
            answer=answer_text,
            confidence=confidence,
            citations=citations,
            why=why,
            evidence=evidence_val,
            source=source_val,
            page=page_val,
            related_policies=rel_pol,
            related_decisions=rel_dec
        )

    async def answer_query_stream(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> AsyncGenerator[str, None]:
        if not retrieved_chunks:
            raise ValueError("Evidence is required before answering")
            
        evidence = "\n\n".join(f"Snippet {i+1}:\n{chunk.text}" for i, chunk in enumerate(retrieved_chunks))
        # For streaming, we ask for direct text instead of JSON
        prompt = f"Answer strictly using evidence.\n\nEvidence:\n{evidence}\n\nQuestion:\n{question}"
        
        response = self.gen_model.generate_content(prompt, stream=True)
        for chunk in response:
            if chunk.text:
                yield chunk.text
                await asyncio.sleep(0)

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def generate_insights(self, context: str, citations: list[Citation]) -> list[dict]:
        prompt = self.prompts.get("generate_insights").format(context=context)
        response = self.gen_model.generate_content(prompt)
        
        try:
            data = json.loads(self._clean_json_output(response.text))
            insights = []
            for item in data:
                item["citations"] = [citation.model_dump() for citation in citations[:5]]
                item["metadata"] = {"provider": "vertex", "model": self.settings.vertex_model_name}
                insights.append(item)
            return insights
        except Exception as e:
            logger.error(f"Failed to parse insights output: {e}")
            return []

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def summarize_document(self, text: str) -> dict:
        prompt = self.prompts.get("summarize_document").format(text=text)
        response = self.gen_model.generate_content(prompt)
        
        try:
            data = json.loads(self._clean_json_output(response.text))
            summary = data.get("summary", "")
        except Exception as e:
            logger.error(f"Failed to parse summary output: {e}")
            summary = response.text
            
        return {
            "summary": summary,
            "metadata": {
                "provider": "vertex",
                "model": self.settings.vertex_model_name,
                "prompt": self.prompts.get("summarize_document"),
            },
        }

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def fuse_entities(self, entity_a: dict, entity_b: dict) -> dict:
        prompt = self.prompts.get("fuse_entities").format(
            entity_a=json.dumps(entity_a), 
            entity_b=json.dumps(entity_b)
        )
        response = self.gen_model.generate_content(prompt)
        
        try:
            data = json.loads(self._clean_json_output(response.text))
            
            merged = {**entity_a, **entity_b}
            merged["summary"] = data.get("summary", f"{entity_a.get('summary')} | {entity_b.get('summary')}")
            merged["confidence"] = data.get("confidence", max(entity_a.get("confidence", 0.0), entity_b.get("confidence", 0.0)))
            
            # Add provenance tracking
            merged["source_ids"] = list(set(entity_a.get("source_ids", []) + entity_b.get("source_ids", [])))
            
            # Combine generated relationships with explicit link
            gen_rels = data.get("relationships", [])
            merged["relationships"] = entity_a.get("relationships", []) + gen_rels + [{"target_id": entity_b.get("id", ""), "type": "MERGED_FROM"}]
            
            return merged
        except Exception as e:
            logger.error(f"Failed to parse fuse_entities output: {e}")
            # Fallback
            merged = {**entity_a, **entity_b}
            merged["summary"] = f"Merged: {entity_a.get('summary')} | {entity_b.get('summary')}"
            merged["relationships"] = [{"target_id": entity_b.get("id", ""), "type": "MERGED_FROM"}]
            merged["source_ids"] = list(set(entity_a.get("source_ids", []) + entity_b.get("source_ids", [])))
            return merged

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=8), reraise=True)
    def filter_relevance(self, question: str, retrieved_chunks: list[RetrievedChunk]) -> list[RetrievedChunk]:
        if not retrieved_chunks:
            return []

        candidates_str = "\n\n".join(
            f"ID: {idx}\n"
            f"Title: {chunk.heading}\n"
            f"Section: {chunk.section}\n"
            f"Evidence: {chunk.text}\n"
            for idx, chunk in enumerate(retrieved_chunks)
        )
        
        prompt = self.prompts.get("filter_relevance").format(question=question, candidates=candidates_str)
        response = self.gen_model.generate_content(prompt)
        
        try:
            indices = json.loads(self._clean_json_output(response.text))
            if isinstance(indices, list):
                filtered = [retrieved_chunks[idx] for idx in indices if 0 <= idx < len(retrieved_chunks)]
                return filtered
        except Exception as e:
            logger.error(f"Failed to parse relevance filtering output: {e}")
            
        return retrieved_chunks
