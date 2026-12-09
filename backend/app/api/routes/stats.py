from collections import defaultdict
from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from ...core.clock import now_local, today_local
from ...db.session import get_db
from ...models import FocusSession, KnowledgePoint, StudyRecord, StudyTask, User, UserKnowledge, WrongQuestion
from ...schemas.domain import (
    AchievementOut,
    AchievementsOut,
    CalendarDayOut,
    CalendarOut,
    HeatmapDayOut,
    HeatmapOut,
    KnowledgeOut,
    WeeklyDayOut,
    WeeklyReportOut,
)
from ...services.goals import week_bounds
from ...services.tracking import state_map
from ..deps import get_current_user
from ..serializers import knowledge_dict

router = APIRouter(prefix="/stats", tags=["学习统计"])


def _record_minutes_by_day(
    db: Session, user_id: int, start: datetime, end: datetime
) -> dict[date, int]:
    records = db.scalars(
        select(StudyRecord).where(
            StudyRecord.user_id == user_id,
            StudyRecord.created_at >= start,
            StudyRecord.created_at < end,
        )
    ).all()
    result: dict[date, int] = defaultdict(int)
    for record in records:
        result[record.created_at.date()] += record.minutes
    return result


def _focus_by_day(db: Session, user_id: int, start: datetime, end: datetime) -> dict[date, int]:
    # 番茄按完成时间归档，跨午夜时与 StudyRecord.created_at 保持一致。
    sessions = db.scalars(
        select(FocusSession).where(
            FocusSession.user_id == user_id,
            FocusSession.ended_at >= start,
            FocusSession.ended_at < end,
        )
    ).all()
    result: dict[date, int] = defaultdict(int)
    for session in sessions:
        result[session.ended_at.date()] += 1
    return result


def _tasks_by_day(db: Session, user_id: int, start: date, end: date) -> dict[date, int]:
    tasks = db.scalars(
        select(StudyTask).where(
            StudyTask.user_id == user_id,
            StudyTask.scheduled_date >= start,
            StudyTask.scheduled_date <= end,
            StudyTask.status == "已完成",
        )
    ).all()
    result: dict[date, int] = defaultdict(int)
    for task in tasks:
        result[task.scheduled_date] += 1
    return result


def _level(minutes: int) -> int:
    if minutes <= 0:
        return 0
    if minutes < 30:
        return 1
    if minutes < 60:
        return 2
    if minutes < 120:
        return 3
    return 4


def _month_bounds(month: str) -> tuple[date, date]:
    try:
        first = datetime.strptime(month, "%Y-%m").date().replace(day=1)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="month 必须使用 YYYY-MM") from exc
    if first.month == 12:
        nxt = date(first.year + 1, 1, 1)
    else:
        nxt = date(first.year, first.month + 1, 1)
    return first, nxt - timedelta(days=1)


@router.get("/calendar", response_model=CalendarOut)
def calendar(
    month: str | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> CalendarOut:
    today = today_local()
    first, last = _month_bounds(month or today.strftime("%Y-%m"))
    start_dt = datetime.combine(first, time.min)
    end_dt = datetime.combine(last + timedelta(days=1), time.min)
    minutes_by_day = _record_minutes_by_day(db, user.id, start_dt, end_dt)
    focus_by_day = _focus_by_day(db, user.id, start_dt, end_dt)
    tasks_by_day = _tasks_by_day(db, user.id, first, last)

    days: list[CalendarDayOut] = []
    cursor = first
    while cursor <= last:
        minutes = int(minutes_by_day[cursor])
        pomodoros = int(focus_by_day[cursor])
        badges: list[str] = []
        if minutes >= 120:
            badges.append("2h")
        if minutes >= 240:
            badges.append("4h")
        if pomodoros:
            badges.append("pomodoro")
        days.append(
            CalendarDayOut(
                date=cursor,
                minutes=minutes,
                tasks_completed=int(tasks_by_day[cursor]),
                pomodoros=pomodoros,
                studied=minutes > 0 or pomodoros > 0,
                level=_level(minutes),
                badges=badges,
            )
        )
        cursor += timedelta(days=1)
    return CalendarOut(month=first.strftime("%Y-%m"), days=days)


def _week_days(
    db: Session, user_id: int, start: date, end: date
) -> tuple[list[WeeklyDayOut], int, int, int]:
    start_dt = datetime.combine(start, time.min)
    end_dt = datetime.combine(end + timedelta(days=1), time.min)
    minutes_by_day = _record_minutes_by_day(db, user_id, start_dt, end_dt)
    focus_by_day = _focus_by_day(db, user_id, start_dt, end_dt)
    tasks_by_day = _tasks_by_day(db, user_id, start, end)
    daily: list[WeeklyDayOut] = []
    total_minutes = 0
    pomodoros = 0
    study_days = 0
    cursor = start
    while cursor <= end:
        minutes = int(minutes_by_day[cursor])
        focus = int(focus_by_day[cursor])
        daily.append(
            WeeklyDayOut(
                date=cursor,
                day="一二三四五六日"[cursor.weekday()],
                minutes=minutes,
                tasks_completed=int(tasks_by_day[cursor]),
                pomodoros=focus,
            )
        )
        total_minutes += minutes
        pomodoros += focus
        if minutes > 0 or focus > 0:
            study_days += 1
        cursor += timedelta(days=1)
    return daily, total_minutes, pomodoros, study_days


@router.get("/weekly-report", response_model=WeeklyReportOut)
def weekly_report(
    week_start: date | None = Query(default=None),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> WeeklyReportOut:
    today = today_local()
    start, end = week_bounds(week_start or today)
    daily, total_minutes, pomodoros, study_days = _week_days(db, user.id, start, end)
    tasks = db.scalars(
        select(StudyTask).where(
            StudyTask.user_id == user.id,
            StudyTask.scheduled_date >= start,
            StudyTask.scheduled_date <= end,
        )
    ).all()
    completed = sum(1 for task in tasks if task.status == "已完成")
    rate = round(completed / len(tasks) * 100) if tasks else 0

    points = db.scalars(
        select(KnowledgePoint)
        .options(joinedload(KnowledgePoint.subject))
        .where(KnowledgePoint.owner_id == user.id)
        .order_by(KnowledgePoint.id)
    ).all()
    states = state_map(db, user.id)
    weak = sorted(
        (knowledge_dict(point, states.get(point.id)) for point in points),
        key=lambda item: item["mastery"],
    )[:3]
    due_wrong = db.scalar(
        select(func.count())
        .select_from(WrongQuestion)
        .where(
            WrongQuestion.user_id == user.id,
            WrongQuestion.status == "待复习",
            (WrongQuestion.next_review_at.is_(None)) | (WrongQuestion.next_review_at <= now_local()),
        )
    ) or 0

    weak_names = "、".join(item["name"] for item in weak[:2]) or "暂无薄弱知识点"
    summary = (
        f"本周学习 {total_minutes / 60:.1f} 小时，覆盖 {study_days} 个学习日；"
        f"完成 {completed}/{len(tasks)} 个任务，专注 {pomodoros} 个番茄。"
        f"重点薄弱：{weak_names}；待复习错题 {due_wrong} 道。"
    )
    return WeeklyReportOut(
        week_start=start,
        week_end=end,
        total_minutes=total_minutes,
        study_days=study_days,
        tasks_completed=completed,
        tasks_total=len(tasks),
        completion_rate=rate,
        pomodoros=pomodoros,
        daily=daily,
        weak_points=[KnowledgeOut(**item) for item in weak],
        due_wrong_count=int(due_wrong),
        summary=summary,
        provider="local",
    )


@router.get("/heatmap", response_model=HeatmapOut)
def heatmap(
    days: int = Query(default=365, ge=30, le=730),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> HeatmapOut:
    today = today_local()
    start = today - timedelta(days=days - 1)
    minutes_by_day = _record_minutes_by_day(
        db,
        user.id,
        datetime.combine(start, time.min),
        datetime.combine(today + timedelta(days=1), time.min),
    )
    items: list[HeatmapDayOut] = []
    total = 0
    peak = 0
    cursor = start
    while cursor <= today:
        minutes = int(minutes_by_day[cursor])
        total += minutes
        peak = max(peak, minutes)
        items.append(HeatmapDayOut(date=cursor, minutes=minutes, level=_level(minutes)))
        cursor += timedelta(days=1)
    return HeatmapOut(days=items, total_minutes=total, max_minutes=peak)


@router.get("/achievements", response_model=AchievementsOut)
def achievements(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> AchievementsOut:
    total_minutes = (
        db.scalar(
            select(func.coalesce(func.sum(StudyRecord.minutes), 0)).where(
                StudyRecord.user_id == user.id
            )
        )
        or 0
    )
    total_hours = round(float(total_minutes) / 60, 1)
    definitions = [
        ("10h", "起步者", 10),
        ("50h", "坚持者", 50),
        ("100h", "专注者", 100),
        ("300h", "冲刺者", 300),
        ("500h", "长期主义者", 500),
    ]
    badges = [
        AchievementOut(
            code=code,
            name=name,
            threshold_hours=hours,
            unlocked=total_minutes >= hours * 60,
            progress=min(100, round(total_minutes / (hours * 60) * 100)),
        )
        for code, name, hours in definitions
    ]
    return AchievementsOut(
        total_minutes=int(total_minutes), total_hours=total_hours, badges=badges
    )
