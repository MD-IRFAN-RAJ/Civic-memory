from __future__ import annotations

from functools import lru_cache

from app.core.bootstrap import get_google_clients
from app.core.settings import AppSettings, get_settings

# Interfaces
from app.services.auth.provider import AuthProvider, LocalAuthProvider
from app.services.storage_provider import StorageProvider, LocalStorageProvider
from app.services.ai_provider import AIProvider, LocalAIProvider
from app.services.document_processor import DocumentProcessor, LocalDocumentProcessor
from app.services.vision import VisionService, LocalVisionService
from app.services.speech import SpeechToTextService, LocalSpeechToTextService
from app.services.translation import TranslationService, LocalTranslationService
from app.services.messaging import MessagingService, LocalMessagingService
from app.services.analytics import AnalyticsService, LocalAnalyticsService
from app.services.monitoring import MonitoringService, LocalMonitoringService
from app.services.google.monitoring import GoogleCloudMonitoringService

# Google Cloud Implementations
from app.services.google.firebase_auth import FirebaseAuthProvider
from app.services.google.storage import GoogleCloudStorageProvider
from app.services.google.vertex_ai import GoogleVertexAIProvider
from app.services.google.document_ai import GoogleDocumentAIProcessor
from app.services.google.vision import GoogleVisionService
from app.services.google.speech_to_text import GoogleSpeechToTextService
from app.services.google.translation import GoogleTranslationService
from app.services.google.pubsub import GooglePubSubService
from app.services.google.bigquery import BigQueryAnalyticsService


@lru_cache(maxsize=1)
def settings_dependency() -> AppSettings:
    return get_settings()


@lru_cache(maxsize=1)
def auth_provider_dependency() -> AuthProvider:
    settings = settings_dependency()
    if settings.use_google_services:
        return FirebaseAuthProvider(settings)
    return LocalAuthProvider()


def storage_provider_dependency() -> StorageProvider:
    settings = settings_dependency()
    if settings.storage_provider == "gcs" or settings.use_google_services:
        clients = get_google_clients()
        return GoogleCloudStorageProvider(settings=settings, storage_client=clients.storage_client)
    return LocalStorageProvider()


def ai_provider_dependency() -> AIProvider:
    settings = settings_dependency()
    if settings.ai_provider == "vertex" or settings.use_google_services:
        return GoogleVertexAIProvider(settings=settings)
    return LocalAIProvider()


def document_processor_dependency() -> DocumentProcessor:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return GoogleDocumentAIProcessor(settings=settings, client=clients.document_ai_client)
    return LocalDocumentProcessor()


def vision_service_dependency() -> VisionService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return GoogleVisionService(client=clients.vision_client)
    return LocalVisionService()


def speech_to_text_dependency() -> SpeechToTextService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return GoogleSpeechToTextService(client=clients.speech_client)
    return LocalSpeechToTextService()


def translation_dependency() -> TranslationService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return GoogleTranslationService(client=clients.translation_client)
    return LocalTranslationService()


def messaging_dependency() -> MessagingService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        topic_path = f"projects/{settings.google_cloud_project}/topics/{settings.pubsub_topic_ingestion}"
        return GooglePubSubService(publisher_client=clients.pubsub_publisher, topic_path=topic_path)
    return LocalMessagingService()


def analytics_service_dependency() -> AnalyticsService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return BigQueryAnalyticsService(settings=settings, client=clients.bigquery_client)
    return LocalAnalyticsService()


def monitoring_service_dependency() -> MonitoringService:
    settings = settings_dependency()
    if settings.use_google_services:
        clients = get_google_clients()
        return GoogleCloudMonitoringService(settings=settings, client=clients.monitoring_client)
    return LocalMonitoringService()


from app.services.ingestion.router import InputRouter
from app.services.ingestion.classifier import MediaType
from app.services.ingestion.processors.implementations import (
    PDFProcessor, ImageProcessor, AudioProcessor, VideoProcessor, SpreadsheetProcessor, TextProcessor
)

def input_router_dependency() -> InputRouter:
    doc_proc = document_processor_dependency()
    vision_svc = vision_service_dependency()
    speech_svc = speech_to_text_dependency()
    
    processors = {
        MediaType.PDF: PDFProcessor(doc_proc),
        MediaType.DOCUMENT: PDFProcessor(doc_proc),
        MediaType.IMAGE: ImageProcessor(vision_svc),
        MediaType.AUDIO: AudioProcessor(speech_svc),
        MediaType.VIDEO: VideoProcessor(),
        MediaType.SPREADSHEET: SpreadsheetProcessor(),
        MediaType.TEXT: TextProcessor(),
    }
    return InputRouter(processors=processors)


from app.agents import (
    RouterAgent,
    KnowledgeExtractionAgent,
    KnowledgeFusionAgent,
    InsightAgent,
    MemoryAgent,
    TimelineAgent
)

def router_agent_dependency() -> RouterAgent:
    return RouterAgent(ai_provider=ai_provider_dependency())

def knowledge_extraction_agent_dependency() -> KnowledgeExtractionAgent:
    return KnowledgeExtractionAgent(ai_provider=ai_provider_dependency())

def knowledge_fusion_agent_dependency() -> KnowledgeFusionAgent:
    return KnowledgeFusionAgent(ai_provider=ai_provider_dependency())

def insight_agent_dependency() -> InsightAgent:
    return InsightAgent(ai_provider=ai_provider_dependency())

def memory_agent_dependency() -> MemoryAgent:
    return MemoryAgent(ai_provider=ai_provider_dependency())

def timeline_agent_dependency() -> TimelineAgent:
    return TimelineAgent(ai_provider=ai_provider_dependency())
