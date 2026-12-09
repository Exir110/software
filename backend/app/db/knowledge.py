from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import KnowledgePoint, StudyRecord, StudyTask, User, UserKnowledge, WrongQuestion


def clone_templates_for_user(
    db: Session, user: User
) -> dict[tuple[int, str], KnowledgePoint]:
    """为某个用户复制全部模板知识点（owner_id IS NULL）。"""
    templates = list(
        db.scalars(
            select(KnowledgePoint)
            .where(KnowledgePoint.owner_id.is_(None))
            .order_by(KnowledgePoint.id)
        ).all()
    )
    existing = list(
        db.scalars(
            select(KnowledgePoint).where(KnowledgePoint.owner_id == user.id)
        ).all()
    )
    by_key = {(item.subject_id, item.name): item for item in existing}
    mapping: dict[tuple[int, str], KnowledgePoint] = {}
    for template in templates:
        key = (template.subject_id, template.name)
        clone = by_key.get(key)
        if clone is None:
            clone = KnowledgePoint(
                owner_id=user.id,
                subject_id=template.subject_id,
                name=template.name,
                chapter=template.chapter,
                importance=template.importance,
                difficulty=template.difficulty,
            )
            db.add(clone)
            db.flush()
            by_key[key] = clone
        mapping[key] = clone
    return mapping


def ensure_states_for_user(
    db: Session,
    user: User,
    mapping: dict[tuple[int, str], KnowledgePoint],
    default_mastery: float = 50.0,
) -> None:
    existing_ids = {
        item.knowledge_point_id
        for item in db.scalars(
            select(UserKnowledge).where(UserKnowledge.user_id == user.id)
        ).all()
    }
    for clone in mapping.values():
        if clone.id in existing_ids:
            continue
        db.add(
            UserKnowledge(
                user_id=user.id,
                knowledge_point_id=clone.id,
                mastery=default_mastery,
                previous_mastery=default_mastery,
            )
        )


def migrate_user_knowledge(db: Session) -> None:
    """把旧的全局知识点状态/引用迁移到每个用户自己的知识点副本。"""
    templates = list(
        db.scalars(
            select(KnowledgePoint).where(KnowledgePoint.owner_id.is_(None)).order_by(KnowledgePoint.id)
        ).all()
    )
    if not templates:
        return

    for user in db.scalars(select(User).order_by(User.id)).all():
        template_state_count = (
            db.scalar(
                select(func.count())
                .select_from(UserKnowledge)
                .join(KnowledgePoint, KnowledgePoint.id == UserKnowledge.knowledge_point_id)
                .where(
                    UserKnowledge.user_id == user.id,
                    KnowledgePoint.owner_id.is_(None),
                )
            )
            or 0
        )
        template_ref_count = 0
        for model in (StudyTask, StudyRecord, WrongQuestion):
            template_ref_count += (
                db.scalar(
                    select(func.count())
                    .select_from(model)
                    .join(KnowledgePoint, KnowledgePoint.id == model.knowledge_point_id)
                    .where(
                        model.user_id == user.id,
                        KnowledgePoint.owner_id.is_(None),
                    )
                )
                or 0
            )
        # 新账号 / 已迁移账号：不再自动补模板；只有遗留全局引用才迁移
        if not template_state_count and not template_ref_count:
            continue
        mapping = clone_templates_for_user(db, user)
        for template in templates:
            clone = mapping.get((template.subject_id, template.name))
            if clone is None:
                continue
            old_state = db.scalar(
                select(UserKnowledge).where(
                    UserKnowledge.user_id == user.id,
                    UserKnowledge.knowledge_point_id == template.id,
                )
            )
            if old_state is not None:
                new_state = db.scalar(
                    select(UserKnowledge).where(
                        UserKnowledge.user_id == user.id,
                        UserKnowledge.knowledge_point_id == clone.id,
                    )
                )
                if new_state is None:
                    old_state.knowledge_point_id = clone.id
                else:
                    db.delete(old_state)
            for model in (StudyTask, StudyRecord, WrongQuestion):
                db.query(model).filter(
                    model.user_id == user.id, model.knowledge_point_id == template.id
                ).update({model.knowledge_point_id: clone.id}, synchronize_session=False)
        db.flush()
        ensure_states_for_user(db, user, mapping)
    db.commit()
