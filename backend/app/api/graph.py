from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import GraphNodeResponse, GraphPathResponse, GraphRelatedResponse
from app.security import get_current_principal
from app.services.knowledge_graph import KnowledgeGraphService

router = APIRouter(prefix="/graph", tags=["knowledge-graph"])


def _build_graph(db: Session):
    service = KnowledgeGraphService()
    graph = service.build_graph(db=db, public_only=False)
    return service, graph


@router.get("/node/{node_id}", response_model=GraphNodeResponse)
def get_graph_node(
    node_id: str,
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    service, graph = _build_graph(db)
    try:
        payload = service.get_node_payload(graph=graph, node_id=node_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail="Node not found") from exc
    return GraphNodeResponse(**payload)


@router.get("/path", response_model=GraphPathResponse)
def get_graph_path(
    source_id: str = Query(...),
    target_id: str = Query(...),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    service, graph = _build_graph(db)
    path = service.find_path(graph=graph, source_id=source_id, target_id=target_id)
    return GraphPathResponse(source_id=source_id, target_id=target_id, path=path)


@router.get("/related/{node_id}", response_model=GraphRelatedResponse)
def get_related_nodes(
    node_id: str,
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
    _principal=Depends(get_current_principal),
):
    service, graph = _build_graph(db)
    related = service.related_nodes(graph=graph, node_id=node_id, limit=limit)
    return GraphRelatedResponse(node_id=node_id, related=related)
