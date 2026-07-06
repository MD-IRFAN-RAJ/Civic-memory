from app.services.auth.provider import AuthProvider
from app.services.storage_provider import StorageProvider
from app.services.ai_provider import AIProvider
from app.services.document_processor import DocumentProcessor
from app.services.vision import VisionService
from app.services.speech import SpeechToTextService
from app.services.translation import TranslationService
from app.services.messaging import MessagingService
from app.services.analytics import AnalyticsService

from app.dependencies import (
    auth_provider_dependency,
    storage_provider_dependency,
    ai_provider_dependency,
    document_processor_dependency,
    vision_service_dependency,
    speech_to_text_dependency,
    translation_dependency,
    messaging_dependency,
    analytics_service_dependency,
)


def get_auth_provider() -> AuthProvider:
    return auth_provider_dependency()


def get_storage_provider() -> StorageProvider:
    return storage_provider_dependency()


def get_ai_provider() -> AIProvider:
    return ai_provider_dependency()


def get_document_processor() -> DocumentProcessor:
    return document_processor_dependency()


def get_vision_service() -> VisionService:
    return vision_service_dependency()


def get_speech_service() -> SpeechToTextService:
    return speech_to_text_dependency()


def get_translation_service() -> TranslationService:
    return translation_dependency()


def get_messaging_service() -> MessagingService:
    return messaging_dependency()


def get_analytics_service() -> AnalyticsService:
    return analytics_service_dependency()
