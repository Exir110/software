from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ...core.clock import now_local, today_local
from ...db.session import get_db
from ...models import StudyTask, User, UserKnowledge, WrongQuestion
from ...schemas.domain import ReviewItemOut, ReviewQueueOut
from ..deps import get_current_user

router = APIRouter(prefix="/review", tags=["复习队列"])


@router.get("/queue", response_model=ReviewQueueOut)
def review_queue(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> ReviewQueueOut:
    today = today_local()
    wrongs = db.scalars(
        select(WrongQuestion)
        .where(
            WrongQuestion.user_id == user.id,
            WrongQuestion.status == "待复习",
            (WrongQuestion.next_review_at.is_(None)) | (WrongQuestion.next_review_at <= now_local()),
        )
        .order_by(WrongQuestion.next_review_at, WrongQuestion.id)
        .limit(10)
    ).all()

    states = db.scalars(
        select(UserKnowledge)
        .options(joinedload(UserKnowledge.knowledge_point))
        .where(UserKnowledge.user_id == user.id, UserKnowledge.mastery < 70)
        .order_by(UserKnowledge.mastery)
        .limit(5)
    ).all()

    overdue = db.scalars(
        select(StudyTask)
        .where(
            StudyTask.user_id == user.id,
            StudyTask.scheduled_date < today,
            StudyTask.status != "已完成",
        )
        .order_by(StudyTask.scheduled_date, StudyTask.start_time)
        .limit(10)
    ).all()

    items: list[ReviewItemOut] = []
    items.extend(
        ReviewItemOut(
            kind="wrong",
            id=item.id,
            title=item.title,
            reason=f"错题到期复习 · {item.error_type or '未标注错误类型'}",
            action="wrong",
        )
        for item in wrongs
    )
    items.extend(
        ReviewItemOut(
            kind="task",
            id=item.id,
            title=item.title,
            reason=f"任务逾期 {(today - item.scheduled_date).days} 天",
            action="tasks",
        )
        for item in overdue
    )
    items.extend(
        ReviewItemOut(
            kind="knowledge",
            id=item.knowledge_point_id,
            title=item.knowledge_point.name,
            reason=f"掌握度 {item.mastery:.0f}%，建议安排专项练习",
            action="knowledge",
        )
        for item in states
        if item.knowledge_point is not None
    )
    return ReviewQueueOut(
        wrong_count=len(wrongs),
        knowledge_count=len(states),
        task_count=len(overdue),
        items=items,
    )
