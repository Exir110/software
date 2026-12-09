r"""Create a rich, repeatable defense-demo account.

Run from the repository root:
    .\.venv\Scripts\python.exe scripts\seed_defense_demo.py

The script rebuilds only the `defense` account's data, so it is safe to run
again before a presentation. Other accounts are untouched.
"""

from __future__ import annotations

import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from sqlalchemy import delete, select  # noqa: E402

from app.core.clock import now_local, today_local  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.seed import next_exam_date  # noqa: E402
from app.db.session import SessionLocal  # noqa: E402
from app.models import (  # noqa: E402
    AIRecommendation,
    ExamGoal,
    FocusSession,
    KnowledgePoint,
    PlanSeed,
    StudyRecord,
    StudyTask,
    Subject,
    User,
    UserKnowledge,
    WeeklyGoal,
    WrongQuestion,
)

USERNAME = "defense"
PASSWORD = "defense1234"
DISPLAY_NAME = "答辩演示"
RNG = random.Random(20261209)

SUBJECT_SPECS = (
    ("数学", "MATH"),
    ("英语", "ENG"),
    ("政治", "POL"),
    ("408", "408"),
)

# subject, chapter, name, importance, difficulty, mastery, practice_count, correct_count
KNOWLEDGE_SPECS = (
    ("数学", "高等数学", "定积分", 5, 4, 58, 14, 8),
    ("数学", "线性代数", "矩阵秩", 5, 4, 46, 11, 5),
    ("数学", "线性代数", "线性方程组", 4, 3, 68, 16, 11),
    ("数学", "概率论", "概率论基础", 4, 3, 88, 22, 19),
    ("英语", "阅读理解", "长难句分析", 4, 3, 64, 18, 11),
    ("英语", "阅读理解", "阅读理解", 5, 3, 84, 31, 26),
    ("英语", "翻译", "翻译技巧", 3, 3, 73, 12, 9),
    ("政治", "马原", "唯物辩证法", 3, 2, 91, 26, 24),
    ("政治", "史纲", "史纲时间线", 4, 2, 79, 17, 13),
    ("408", "操作系统", "进程同步", 5, 4, 55, 15, 8),
    ("408", "操作系统", "内存管理", 5, 4, 76, 19, 14),
    ("408", "计算机网络", "TCP 拥塞控制", 4, 3, 82, 20, 16),
)

TODAY_TASK_SPECS = (
    ("定积分强化训练", "数学", "定积分", "08:30", 50, "已完成", "高", "完成 20 道定积分计算题并整理错题", time(9, 20)),
    ("英语阅读真题精读", "英语", "阅读理解", "10:00", 45, "已完成", "中", "精读 2019 Text 2，拆解 3 个长难句", time(10, 45)),
    ("408 进程同步专项", "408", "进程同步", "14:00", 60, "进行中", "高", "信号量与管程对比，完成 15 道选择题", None),
    ("矩阵秩与线性方程组", "数学", "矩阵秩", "16:00", 45, "待开始", "高", "回顾秩与线性方程组解的判定", None),
    ("唯物辩证法选择题", "政治", "唯物辩证法", "19:30", 35, "待开始", "低", "肖 1000 第 4 章选择题", None),
)

WRONG_SPECS = (
    ("二重积分换元后的积分区域判断", "数学", "定积分", "2019 真题", "区域边界识别错误", "待复习", -1),
    ("矩阵秩与方程组解的关系判断", "数学", "矩阵秩", "660 题", "概念混淆", "待复习", -2),
    ("英语阅读 Text 3 第 27 题", "英语", "长难句分析", "2018 真题", "定位句与干扰项混淆", "待复习", -1),
    ("PV 操作信号量取值计算", "408", "进程同步", "王道习题", "同步关系理解不完整", "待复习", 0),
    ("TCP 慢开始与拥塞避免曲线", "408", "TCP 拥塞控制", "408 真题", "阶段切换点计算错误", "待复习", 3),
    ("史纲时间线事件排序", "政治", "史纲时间线", "肖 1000", "时间节点记忆混淆", "待复习", 4),
    ("定积分换元忘记改上下限", "数学", "定积分", "错题本", "计算失误", "已掌握", 9),
    ("阅读理解例证题定位偏差", "英语", "阅读理解", "2017 真题", "论点和论据混淆", "已掌握", 12),
    ("进程同步 PV 大题步骤缺失", "408", "进程同步", "王道大题", "步骤书写不完整", "已掌握", 8),
)


def ensure_subjects(db) -> dict[str, Subject]:
    subjects = {item.name: item for item in db.scalars(select(Subject)).all()}
    for name, code in SUBJECT_SPECS:
        if name not in subjects:
            subject = Subject(name=name, code=code)
            db.add(subject)
            db.flush()
            subjects[name] = subject
    return subjects


def ensure_user(db) -> User:
    user = db.scalar(select(User).where(User.username == USERNAME))
    if user is None:
        user = User(
            username=USERNAME,
            display_name=DISPLAY_NAME,
            password_hash=hash_password(PASSWORD),
        )
        db.add(user)
        db.flush()
    else:
        user.display_name = DISPLAY_NAME
        user.password_hash = hash_password(PASSWORD)
        db.flush()
    return user


def clear_user_data(db, user: User) -> None:
    for model in (
        StudyRecord,
        FocusSession,
        WrongQuestion,
        StudyTask,
        UserKnowledge,
        WeeklyGoal,
        PlanSeed,
        ExamGoal,
        AIRecommendation,
    ):
        db.execute(delete(model).where(model.user_id == user.id))
    db.execute(delete(KnowledgePoint).where(KnowledgePoint.owner_id == user.id))
    db.commit()


def add_task(
    db,
    user: User,
    subject: Subject,
    point: KnowledgePoint,
    day: date,
    title: str,
    start_time: str,
    minutes: int,
    status: str,
    priority: str,
    note: str,
    *,
    completed_at: datetime | None = None,
    started_at: datetime | None = None,
    accumulated_minutes: int = 0,
) -> StudyTask:
    task = StudyTask(
        user_id=user.id,
        subject_id=subject.id,
        knowledge_point_id=point.id,
        title=title,
        scheduled_date=day,
        start_time=start_time,
        duration_minutes=minutes,
        status=status,
        priority=priority,
        note=note,
        completed_at=completed_at,
        started_at=started_at,
        accumulated_minutes=accumulated_minutes,
    )
    db.add(task)
    db.flush()
    return task


def add_focus(
    db,
    user: User,
    point: KnowledgePoint,
    task: StudyTask | None,
    started: datetime,
    note: str,
) -> None:
    ended = started + timedelta(minutes=25)
    db.add(
        FocusSession(
            user_id=user.id,
            task_id=task.id if task else None,
            planned_minutes=25,
            actual_minutes=25,
            started_at=started,
            ended_at=ended,
            note=note,
            created_at=ended,
        )
    )
    db.add(
        StudyRecord(
            user_id=user.id,
            task_id=task.id if task else None,
            knowledge_point_id=point.id,
            minutes=25,
            correct_count=0,
            total_count=0,
            self_rating=4,
            source="pomodoro",
            note=note,
            created_at=ended,
        )
    )


def add_record(
    db,
    user: User,
    point: KnowledgePoint,
    when: datetime,
    minutes: int,
    note: str,
    *,
    task: StudyTask | None = None,
) -> None:
    total = 10
    correct = min(total, max(1, round(total * RNG.uniform(0.65, 0.95))))
    db.add(
        StudyRecord(
            user_id=user.id,
            task_id=task.id if task else None,
            knowledge_point_id=point.id,
            minutes=minutes,
            correct_count=correct,
            total_count=total,
            self_rating=RNG.randint(3, 5),
            source="manual",
            note=note,
            created_at=when,
        )
    )


def main() -> None:
    today = today_local()
    week_start = today - timedelta(days=today.weekday())
    week_end = week_start + timedelta(days=6)

    with SessionLocal() as db:
        subjects = ensure_subjects(db)
        user = ensure_user(db)
        clear_user_data(db, user)

        db.add(
            ExamGoal(
                user_id=user.id,
                exam_date=next_exam_date(today),
                target_school="浙江大学",
                target_major="计算机科学与技术",
                target_score=400,
                daily_minutes=240,
            )
        )

        points: dict[str, KnowledgePoint] = {}
        for subject_name, chapter, name, importance, difficulty, mastery, practice, correct in KNOWLEDGE_SPECS:
            point = KnowledgePoint(
                owner_id=user.id,
                subject_id=subjects[subject_name].id,
                name=name,
                chapter=chapter,
                importance=importance,
                difficulty=difficulty,
            )
            db.add(point)
            db.flush()
            points[name] = point
            db.add(
                UserKnowledge(
                    user_id=user.id,
                    knowledge_point_id=point.id,
                    mastery=mastery,
                    previous_mastery=max(0, mastery - RNG.randint(2, 6)),
                    practice_count=practice,
                    correct_count=correct,
                    last_practiced_at=datetime.combine(
                        today - timedelta(days=RNG.randint(0, 5)), time(20, 0)
                    ),
                )
            )
        db.flush()

        # Today's five tasks: two completed, one in progress, two pending.
        today_tasks: dict[str, StudyTask] = {}
        for title, subject_name, point_name, start_time, minutes, status, priority, note, completed in TODAY_TASK_SPECS:
            started_at = None
            accumulated = 0
            if status == "进行中":
                started_at = now_local() - timedelta(minutes=15)
                accumulated = 35
            task = add_task(
                db,
                user,
                subjects[subject_name],
                points[point_name],
                today,
                title,
                start_time,
                minutes,
                status,
                priority,
                note,
                completed_at=datetime.combine(today, completed) if completed else None,
                started_at=started_at,
                accumulated_minutes=accumulated,
            )
            today_tasks[title] = task

        # Today's learning records: two completed tasks + reflection + two pomodoros = 175 minutes.
        add_record(
            db, user, points["定积分"], datetime.combine(today, time(9, 20)), 50,
            "定积分强化训练", task=today_tasks["定积分强化训练"],
        )
        add_record(
            db, user, points["阅读理解"], datetime.combine(today, time(10, 45)), 45,
            "英语阅读真题精读", task=today_tasks["英语阅读真题精读"],
        )
        add_record(
            db, user, points["矩阵秩"], datetime.combine(today, time(12, 30)), 30,
            "错题整理与复盘",
        )
        add_record(
            db, user, points["长难句分析"], datetime.combine(today, time(11, 30)), 30,
            "长难句拆解专项",
        )
        add_focus(
            db, user, points["进程同步"], today_tasks["408 进程同步专项"],
            datetime.combine(today, time(13, 30)), "番茄专注 · 进程同步",
        )
        add_focus(
            db, user, points["进程同步"], today_tasks["408 进程同步专项"],
            datetime.combine(today, time(14, 10)), "番茄专注 · 进程同步",
        )

        # One overdue task for the review queue and task-page overdue banner.
        add_task(
            db, user, subjects["数学"], points["概率论基础"],
            today - timedelta(days=1), "复盘概率论错题", "21:00", 30,
            "待开始", "中", "整理概率论条件概率错题",
        )

        # Current-week plan tasks on the other six days.
        point_cycle = ["定积分", "阅读理解", "进程同步", "唯物辩证法", "矩阵秩", "TCP 拥塞控制", "史纲时间线"]
        subject_of = {spec[2]: spec[0] for spec in KNOWLEDGE_SPECS}
        for offset in range(7):
            day = week_start + timedelta(days=offset)
            if day == today:
                continue
            status = "已完成" if day < today else "待开始"
            completed_at = datetime.combine(day, time(21, 0)) if status == "已完成" else None
            for index, start_time in enumerate(("08:30", "19:30")):
                point_name = point_cycle[(offset * 2 + index) % len(point_cycle)]
                add_task(
                    db,
                    user,
                    subjects[subject_of[point_name]],
                    points[point_name],
                    day,
                    f"{point_name}专项训练" if index == 0 else f"{point_name}错题回炉",
                    start_time,
                    45 if index == 0 else 30,
                    status,
                    "高" if index == 0 else "中",
                    "本周计划任务",
                    completed_at=completed_at,
                )

        # Historical records for the 365-day heatmap.
        active_days: set[date] = set()
        for offset in range(364, 0, -1):
            day = today - timedelta(days=offset)
            weekday = day.weekday()
            active = offset <= 11 or RNG.random() < (0.88 if weekday < 5 else 0.72)
            if not active:
                continue
            active_days.add(day)

            if offset <= 11:
                total_minutes = RNG.randint(100, 160)
            elif offset % 20 == 0:
                total_minutes = RNG.randint(200, 240)
            elif offset % 6 == 0:
                total_minutes = RNG.randint(130, 170)
            else:
                total_minutes = RNG.randint(45, 105)

            point_name = RNG.choice(list(points.keys()))
            point = points[point_name]
            pomodoro_count = min(4, total_minutes // 25) if total_minutes >= 75 and offset % 3 != 0 else 0
            for index in range(pomodoro_count):
                slot = 9 * 60 + index * 35
                started = datetime.combine(day, time(slot // 60, slot % 60))
                add_focus(
                    db, user, point, None, started,
                    f"番茄专注 · {point_name}",
                )
            remaining = total_minutes - pomodoro_count * 25
            if remaining > 0:
                add_record(
                    db, user, point, datetime.combine(day, time(20, 30)), remaining,
                    f"{point_name}学习与练习",
                )

        # Historical completed tasks for the calendar task count (last 60 days, outside current week).
        historical_titles = [
            ("数学真题回顾", "数学", "定积分"),
            ("英语阅读训练", "英语", "阅读理解"),
            ("408 专项练习", "408", "进程同步"),
            ("政治选择题", "政治", "唯物辩证法"),
            ("线代错题回炉", "数学", "矩阵秩"),
        ]
        for offset in range(60, 0, -1):
            day = today - timedelta(days=offset)
            if day not in active_days or week_start <= day <= week_end:
                continue
            title, subject_name, point_name = historical_titles[offset % len(historical_titles)]
            add_task(
                db,
                user,
                subjects[subject_name],
                points[point_name],
                day,
                title,
                "20:00",
                RNG.randint(30, 60),
                "已完成",
                "中",
                "历史学习任务",
                completed_at=datetime.combine(day, time(21, 0)),
            )

        # A few completed tasks in the first plan phase, so the roadmap shows progress.
        for offset in (150, 140, 130, 120):
            day = today - timedelta(days=offset)
            point_name = point_cycle[offset % len(point_cycle)]
            add_task(
                db,
                user,
                subjects[subject_of[point_name]],
                points[point_name],
                day,
                "基础阶段章节练习",
                "20:00",
                45,
                "已完成",
                "中",
                "基础阶段历史任务",
                completed_at=datetime.combine(day, time(21, 0)),
            )

        # Wrong questions: four due now, two due soon, three mastered.
        for index, (title, subject_name, point_name, source, error_type, status, due_offset) in enumerate(WRONG_SPECS):
            due_at = datetime.combine(today + timedelta(days=due_offset), time(8, 0))
            db.add(
                WrongQuestion(
                    user_id=user.id,
                    subject_id=subjects[subject_name].id,
                    knowledge_point_id=points[point_name].id,
                    title=title,
                    source=source,
                    error_type=error_type,
                    analysis="已记录错误原因，建议按解析重新推导一遍并加入本周复习队列。",
                    status=status,
                    review_count=2 if status == "已掌握" else 0,
                    next_review_at=due_at,
                    created_at=datetime.combine(today - timedelta(days=5 + index), time(19, 0)),
                )
            )

        # Current-week goals + PlanSeed so the plan page is stable and populated.
        for title, target, status in (
            ("完成「定积分」专项练习", 180, "进行中"),
            ("完成本周计划任务", 300, "进行中"),
            ("复盘 3 道待复习错题", 60, "进行中"),
            ("完成「长难句分析」专项练习", 60, "进行中"),
        ):
            db.add(
                WeeklyGoal(
                    user_id=user.id,
                    week_start=week_start,
                    title=title,
                    target_minutes=target,
                    status=status,
                )
            )
        db.add(PlanSeed(user_id=user.id, week_start=week_start))

        db.commit()

        total_minutes = sum(
            record.minutes
            for record in db.scalars(select(StudyRecord).where(StudyRecord.user_id == user.id)).all()
        )
        focus_count = len(
            db.scalars(select(FocusSession).where(FocusSession.user_id == user.id)).all()
        )
        task_count = len(
            db.scalars(select(StudyTask).where(StudyTask.user_id == user.id)).all()
        )
        wrong_count = len(
            db.scalars(select(WrongQuestion).where(WrongQuestion.user_id == user.id)).all()
        )

        print("Defense demo account ready.")
        print(f"  username: {USERNAME}")
        print(f"  password: {PASSWORD}")
        print("  display : Defense Demo")
        print(f"  records : 365-day window, {len(active_days) + 1} active days")
        print(f"  minutes : {total_minutes} ({total_minutes / 60:.1f} hours)")
        print(f"  pomodoro: {focus_count} sessions")
        print(f"  tasks   : {task_count}")
        print(f"  wrong   : {wrong_count}")
        print("Re-run this script any time before the presentation to refresh dates.")


if __name__ == "__main__":
    main()
