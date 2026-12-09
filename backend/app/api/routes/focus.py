from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from ...core.clock import now_local, today_local
from ...db.session import get_db
from ...models import FocusSession, StudyRecord, StudyTask, User
from ...schemas.domain import FocusSessionCreate, FocusSessionOut, FocusStatsOut
from ...services.goals import sync_weekly_goals, week_bounds
from ..deps import get_current_user

router = APIRouter(prefix="/focus", tags=["番茄钟"])


def _session_query():
    return select(FocusSession).options(selectinload(FocusSession.task))


def _session_out(session: FocusSession) -> FocusSessionOut:
    return FocusSessionOut(
        id=session.id,
        task_id=session.task_id,
        task_title=session.task.title if session.task else None,
        planned_minutes=session.planned_minutes,
        actual_minutes=session.actual_minutes,
        started_at=session.started_at,
        ended_at=session.ended_at,
        note=session.note,
        created_at=session.created_at,
    )


def _sum_for_range(db: Session, user_id: int, start: datetime, end: datetime) -> tuple[int, int]:
    # 以完成时间归属日期，避免跨午夜番茄落到前一天。
    rows = db.execute(
        select(func.count(), func.coalesce(func.sum(FocusSession.actual_minutes), 0)).where(
            FocusSession.user_id == user_id,
            FocusSession.ended_at >= start,
            FocusSession.ended_at < end,
        )
    ).one()
    return int(rows[0]), int(rows[1])


@router.post("/sessions", response_model=FocusSessionOut, status_code=status.HTTP_201_CREATED)
def create_session(
    payload: FocusSessionCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> FocusSessionOut:
    task: StudyTask | None = None
    if payload.task_id is not None:
        task = db.scalar(
            select(StudyTask).where(
                StudyTask.id == payload.task_id, StudyTask.user_id == user.id
            )
        )
        if task is None:
            raise HTTPException(status_code=404, detail="任务不存在")

    session = FocusSession(
        user_id=user.id,
        task_id=task.id if task else None,
        planned_minutes=payload.planned_minutes,
        actual_minutes=payload.actual_minutes,
        started_at=payload.started_at,
        ended_at=payload.ended_at,
        note=payload.note,
    )
    db.add(session)
    db.add(
        StudyRecord(
            user_id=user.id,
            task_id=task.id if task else None,
            knowledge_point_id=task.knowledge_point_id if task else None,
            minutes=payload.actual_minutes,
            correct_count=0,
            total_count=0,
            self_rating=3,
            source="pomodoro",
            note=payload.note or "番茄钟专注",
            created_at=payload.ended_at,
        )
    )
    db.commit()
    sync_weekly_goals(db, user.id)
    session = db.scalar(_session_query().where(FocusSession.id == session.id))
    return _session_out(session)


@router.get("/sessions", response_model=list[FocusSessionOut])
def list_sessions(
    day: date | None = Query(default=None, alias="date"),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[FocusSessionOut]:
    target = day or today_local()
    start = datetime.combine(target, time.min)
    end = start + timedelta(days=1)
    sessions = db.scalars(
        _session_query()
        .where(
            FocusSession.user_id == user.id,
            FocusSession.ended_at >= start,
            FocusSession.ended_at < end,
        )
        .order_by(FocusSession.ended_at.desc())
    ).all()
    return [_session_out(item) for item in sessions]


@router.get("/stats", response_model=FocusStatsOut)
def focus_stats(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> FocusStatsOut:
    today = today_local()
    day_start = datetime.combine(today, time.min)
    day_end = day_start + timedelta(days=1)
    week_start_date, _ = week_bounds(today)
    week_start = datetime.combine(week_start_date, time.min)
    today_count, today_minutes = _sum_for_range(db, user.id, day_start, day_end)
    week_count, week_minutes = _sum_for_range(db, user.id, week_start, day_end)
    total_count = db.scalar(
        select(func.count()).select_from(FocusSession).where(FocusSession.user_id == user.id)
    ) or 0
    total_minutes = db.scalar(
        select(func.coalesce(func.sum(FocusSession.actual_minutes), 0)).where(
            FocusSession.user_id == user.id
        )
    ) or 0
    return FocusStatsOut(
        today_sessions=today_count,
        today_minutes=today_minutes,
        week_sessions=week_count,
        week_minutes=week_minutes,
        total_sessions=int(total_count),
        total_minutes=int(total_minutes),
    )
