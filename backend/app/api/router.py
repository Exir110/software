from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.orm import Session

from ..core.config import settings
from ..core.metrics import snapshot
from ..db.session import get_db
from .routes import (
    ai,
    auth,
    dashboard,
    export,
    focus,
    goals,
    knowledge,
    plan,
    records,
    review,
    stats,
    subjects,
    tasks,
    wrong_questions,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(goals.router)
api_router.include_router(subjects.router)
api_router.include_router(tasks.router)
api_router.include_router(knowledge.router)
api_router.include_router(wrong_questions.router)
api_router.include_router(dashboard.router)
api_router.include_router(ai.router)
api_router.include_router(plan.router)
api_router.include_router(records.router)
api_router.include_router(export.router)
api_router.include_router(focus.router)
api_router.include_router(stats.router)
api_router.include_router(review.router)


@api_router.get("/health", tags=["系统"])
def health(db: Session = Depends(get_db)) -> dict:
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:  # pragma: no cover - 仅在数据库不可用时触发
        raise HTTPException(status_code=503, detail="数据库不可用") from exc
    return {
        "status": "ok",
        "app": settings.app_name,
        "database": "ok",
        "ai_provider": settings.ai_provider,
        "version": "0.4.0",
    }


@api_router.get("/metrics", tags=["系统"])
def metrics() -> dict:
    return snapshot()
