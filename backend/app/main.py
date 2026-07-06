import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.dashboard import router as dashboard_router
from app.api.graph import router as graph_router
from app.api.ingestion import router as ingestion_router
from app.api.insights import router as insights_router
from app.api.knowledge import router as knowledge_router
from app.api.process import router as process_router
from app.api.public_portal import router as public_portal_router
from app.api.query import router as query_router
from app.api.records import router as records_router
from app.api.analytics import router as analytics_router
from app.core.bootstrap import initialize_google_clients
from app.core.logging import configure_logging
from app.dependencies import auth_provider_dependency, settings_dependency
from app.database import Base, engine
from app.middleware.auth import AuthenticationMiddleware
from app.middleware.observability import ObservabilityMiddleware
from app.models import AuditLog, CommunityRecord, Embedding, Insight, KnowledgeObject, KnowledgeRelationship, Organization, User

configure_logging()
settings = settings_dependency()

app = FastAPI(title=settings.app_name)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(ObservabilityMiddleware)
app.add_middleware(AuthenticationMiddleware, auth_provider=auth_provider_dependency())


@app.on_event("startup")
def startup_event() -> None:
    initialize_google_clients()
    if settings.auto_create_schema:
        Base.metadata.create_all(bind=engine)
    
    # Run dynamic column migrations for existing knowledge_objects table
    try:
        from sqlalchemy import text
        with engine.begin() as conn:
            columns_to_add = [
                ("description", "TEXT"),
                ("keywords", "JSON"),
                ("page_number", "INTEGER"),
                ("source_document", "VARCHAR(512)"),
                ("section_heading", "VARCHAR(255)"),
                ("evidence", "TEXT")
            ]
            for col_name, col_type in columns_to_add:
                try:
                    conn.execute(text(f"ALTER TABLE knowledge_objects ADD COLUMN {col_name} {col_type}"))
                except Exception:
                    pass
    except Exception as e:
        import logging
        logging.getLogger(__name__).warning(f"Startup table ALTER failed (expected if columns exist): {e}")


@app.get("/")
def root():
    return {"status": "running"}


app.include_router(records_router)
app.include_router(process_router)
app.include_router(ingestion_router)
app.include_router(query_router)
app.include_router(knowledge_router)
app.include_router(insights_router)
app.include_router(dashboard_router)
app.include_router(public_portal_router)
app.include_router(graph_router)
app.include_router(analytics_router)
