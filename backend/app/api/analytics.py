from __future__ import annotations

import logging
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from datetime import date

from app.security import Principal, Role, require_role
from app.services.analytics import AnalyticsService
from app.dependencies import analytics_service_dependency

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/analytics", tags=["analytics"])


# Pydantic Schemas for response validation
class CommunityGrowthItem(BaseModel):
    day: str | date
    upload_count: int = Field(default=0)
    member_count: int = Field(default=0)


class DecisionBreakdownItem(BaseModel):
    object_type: str
    total: int
    average_confidence: float = Field(default=0.0)


class UsageMetricItem(BaseModel):
    day: str | date
    user_queries: int = Field(default=0)
    ai_usage: int = Field(default=0)
    tokens: int = Field(default=0)


@router.get("/community", response_model=list[CommunityGrowthItem])
async def get_community_growth(
    principal: Principal = Depends(require_role(Role.MEMBER)),
    service: AnalyticsService = Depends(analytics_service_dependency),
):
    """Retrieve community growth statistics over the past 30 days."""
    try:
        sql = service.community_growth_sql()
        results = await service.query(sql)
        # Parse output safely matching Schema
        parsed = []
        for r in results:
            day_val = r.get("day")
            if day_val is not None:
                parsed.append(
                    CommunityGrowthItem(
                        day=str(day_val),
                        upload_count=int(r.get("upload_count", r.get("uploads", 0))),
                        member_count=int(r.get("member_count", 0)),
                    )
                )
        return parsed
    except Exception as exc:
        logger.exception("Failed to query community growth analytics")
        raise HTTPException(status_code=500, detail="Analytics query failed") from exc


@router.get("/decisions", response_model=list[DecisionBreakdownItem])
async def get_decisions_breakdown(
    principal: Principal = Depends(require_role(Role.MEMBER)),
    service: AnalyticsService = Depends(analytics_service_dependency),
):
    """Retrieve decisions, complaints, policies, and donations breakdown metrics."""
    try:
        sql = service.decisions_sql()
        results = await service.query(sql)
        return [
            DecisionBreakdownItem(
                object_type=str(r.get("object_type", "unknown")),
                total=int(r.get("total", 0)),
                average_confidence=float(r.get("average_confidence", r.get("confidence", 0.0)) or 0.0),
            )
            for r in results
        ]
    except Exception as exc:
        logger.exception("Failed to query decisions breakdown analytics")
        raise HTTPException(status_code=500, detail="Analytics query failed") from exc


@router.get("/usage", response_model=list[UsageMetricItem])
async def get_usage_metrics(
    principal: Principal = Depends(require_role(Role.MEMBER)),
    service: AnalyticsService = Depends(analytics_service_dependency),
):
    """Retrieve user queries count and AI token usage aggregates."""
    try:
        sql = service.usage_sql()
        results = await service.query(sql)
        return [
            UsageMetricItem(
                day=str(r.get("day")),
                user_queries=int(r.get("user_queries", 0)),
                ai_usage=int(r.get("ai_usage", 0)),
                tokens=int(r.get("tokens", 0) or 0),
            )
            for r in results
        ]
    except Exception as exc:
        logger.exception("Failed to query usage metrics analytics")
        raise HTTPException(status_code=500, detail="Analytics query failed") from exc
