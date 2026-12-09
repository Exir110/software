from fastapi import APIRouter, Depends
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload, selectinload

from ...core.clock import today_local
from ...db.session import get_db
from ...models import (
    ExamGoal,
    KnowledgePoint,
    StudyRecord,
    StudyTask,
    User,
    WeeklyGoal,
    WrongQuestion,
)
from ...services.tracking import state_map
from ..deps import get_current_user
from ..serializers import knowledge_dict, record_dict, task_dict, wrong_dict

router = APIRouter(prefix="/export", tags=["数据导出"])


@router.get("")
def export_data(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> JSONResponse:
    goal = db.query(ExamGoal).filter(ExamGoal.user_id == user.id).first()
    tasks = db.scalars(
        select(StudyTask)
        .options(selectinload(StudyTask.subject), selectinload(StudyTask.knowledge_point))
        .where(StudyTask.user_id == user.id)
        .order_by(StudyTask.scheduled_date.desc(), StudyTask.id.desc())
        .limit(5000)
    ).all()
    records = db.scalars(
        select(StudyRecord)
        .options(
            selectinload(StudyRecord.task).selectinload(StudyTask.subject),
            selectinload(StudyRecord.knowledge_point).selectinload(KnowledgePoint.subject),
        )
        .where(StudyRecord.user_id == user.id)
        .order_by(StudyRecord.created_at.desc())
        .limit(5000)
    ).all()
    points = db.scalars(
        select(KnowledgePoint)
        .options(joinedload(KnowledgePoint.subject))
        .where(KnowledgePoint.owner_id == user.id)
        .order_by(KnowledgePoint.id)
    ).all()
    states = state_map(db, user.id)
    wrongs = db.scalars(
        select(WrongQuestion)
        .options(
            selectinload(WrongQuestion.subject),
            selectinload(WrongQuestion.knowledge_point),
        )
        .where(WrongQuestion.user_id == user.id)
        .order_by(WrongQuestion.created_at.desc())
    ).all()
    weekly_goals = db.scalars(
        select(WeeklyGoal)
        .where(WeeklyGoal.user_id == user.id)
        .order_by(WeeklyGoal.week_start.desc(), WeeklyGoal.id)
    ).all()

    payload = {
        "exported_at": today_local().isoformat(),
        "user": {
            "id": user.id,
            "username": user.username,
            "display_name": user.display_name,
        },
        "goal": (
            {
                "exam_date": goal.exam_date.isoformat(),
                "target_school": goal.target_school,
                "target_major": goal.target_major,
                "target_score": goal.target_score,
                "daily_minutes": goal.daily_minutes,
            }
            if goal
            else None
        ),
        "tasks": [task_dict(task, states.get(task.knowledge_point_id or -1)) for task in tasks],
        "records": [record_dict(record) for record in records],
        "knowledge": [knowledge_dict(point, states.get(point.id)) for point in points],
        "wrong_questions": [wrong_dict(question) for question in wrongs],
        "weekly_goals": [
            {
                "week_start": item.week_start.isoformat(),
                "title": item.title,
                "target_minutes": item.target_minutes,
                "status": item.status,
            }
            for item in weekly_goals
        ],
    }
    return JSONResponse(
        content=jsonable_encoder(payload),
        headers={
            "Content-Disposition": f'attachment; filename="yantu-{today_local().isoformat()}.json"'
        },
    )
