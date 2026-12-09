from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...db.session import get_db
from ...models import Subject, User
from ...schemas.domain import SubjectCreate, SubjectOut
from ..deps import get_current_user

router = APIRouter(prefix="/subjects", tags=["科目"])


@router.get("", response_model=list[SubjectOut])
def list_subjects(
    _: User = Depends(get_current_user), db: Session = Depends(get_db)
) -> list[SubjectOut]:
    subjects = db.scalars(select(Subject).order_by(Subject.id)).all()
    return [SubjectOut(id=item.id, name=item.name, code=item.code) for item in subjects]


@router.post("", response_model=SubjectOut, status_code=status.HTTP_201_CREATED)
def create_subject(
    payload: SubjectCreate,
    _: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> SubjectOut:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=400, detail="科目名称不能为空")
    exists = db.scalar(select(Subject).where(Subject.name == name))
    if exists is not None:
        raise HTTPException(status_code=409, detail="该科目已存在")
    subject = Subject(name=name, code=payload.code.strip())
    db.add(subject)
    db.commit()
    db.refresh(subject)
    return SubjectOut(id=subject.id, name=subject.name, code=subject.code)
