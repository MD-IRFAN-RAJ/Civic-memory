import mimetypes
from enum import Enum

class MediaType(str, Enum):
    PDF = "pdf"
    IMAGE = "image"
    AUDIO = "audio"
    VIDEO = "video"
    SPREADSHEET = "spreadsheet"
    TEXT = "text"
    DOCUMENT = "document"
    UNKNOWN = "unknown"

class MediaClassifier:
    @staticmethod
    def classify(filename: str, mime_type: str | None = None) -> MediaType:
        if not mime_type:
            mime_type, _ = mimetypes.guess_type(filename)
        
        if not mime_type:
            return MediaType.UNKNOWN

        mime_type = mime_type.lower()
        
        if mime_type == "application/pdf":
            return MediaType.PDF
        elif mime_type.startswith("image/"):
            return MediaType.IMAGE
        elif mime_type.startswith("audio/"):
            return MediaType.AUDIO
        elif mime_type.startswith("video/"):
            return MediaType.VIDEO
        elif mime_type in [
            "text/csv", 
            "application/vnd.ms-excel", 
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        ]:
            return MediaType.SPREADSHEET
        elif mime_type == "text/plain":
            # Heuristic for WhatsApp export or Email
            if filename.endswith(".txt") and "WhatsApp" in filename:
                return MediaType.TEXT
            return MediaType.TEXT
        elif mime_type == "message/rfc822" or filename.endswith(".eml"):
            return MediaType.TEXT
        elif mime_type in [
            "application/msword", 
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        ]:
            return MediaType.DOCUMENT
        
        return MediaType.UNKNOWN
