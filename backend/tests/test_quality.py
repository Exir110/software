from uuid import uuid4

from datetime import datetime, time, timedelta

from fastapi.testclient import TestClient
from sqlalchemy import select

from app.core.clock import now_local, today_local
from app.db.session import SessionLocal
from app.models import StudyRecord, StudyTask, User


def _goal_payload(exam_date: str | None = None, daily_minutes: int = 180) -> dict:
    return {
        "exam_date": exam_date or (today_local() + timedelta(days=30)).isoformat(),
        "target_school": "目标院校",
        "target_major": "计算机相关专业",
        "target_score": 390,
        "daily_minutes": daily_minutes,
    }


def test_goal_rejects_past_date(client: TestClient, demo_headers: dict[str, str]):
    response = client.put(
        "/api/goals/current",
        headers=demo_headers,
        json=_goal_payload("2020-01-01"),
    )
    assert response.status_code == 400, response.text


def test_task_schedule_validation(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")

    past = client.post(
        "/api/tasks",
        headers=demo_headers,
        json={
            "title": "过去日期任务",
            "subject_id": math["id"],
            "scheduled_date": "2020-01-01",
            "start_time": "09:00",
            "duration_minutes": 30,
        },
    )
    assert past.status_code == 400

    overlap = client.post(
        "/api/tasks",
        headers=demo_headers,
        json={
            "title": "冲突任务",
            "subject_id": math["id"],
            "start_time": "08:40",
            "duration_minutes": 10,
        },
    )
    assert overlap.status_code == 409

    midnight = client.post(
        "/api/tasks",
        headers=demo_headers,
        json={
            "title": "跨天任务",
            "subject_id": math["id"],
            "start_time": "23:50",
            "duration_minutes": 30,
        },
    )
    assert midnight.status_code == 400


def test_mastery_rating_cannot_override_low_accuracy(
    client: TestClient, demo_headers: dict[str, str]
):
    knowledge = client.get("/api/knowledge", headers=demo_headers).json()
    point = next(item for item in knowledge if item["name"] == "定积分")
    response = client.post(
        f"/api/knowledge/{point['id']}/practice",
        headers=demo_headers,
        json={
            "minutes": 10,
            "correct_count": 5,
            "total_count": 10,
            "self_rating": 5,
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["delta"] <= -0.4


def test_ai_plan_preview_and_apply(client: TestClient, demo_headers: dict[str, str]):
    tasks = client.get("/api/tasks", headers=demo_headers).json()
    pending = next(
        item
        for item in tasks
        if item["status"] != "已完成"
        and item["knowledge_point"] in {"矩阵秩", "进程同步"}
    )

    moved = client.patch(
        f"/api/tasks/{pending['id']}",
        headers=demo_headers,
        json={"priority": "低"},
    )
    assert moved.status_code == 200, moved.text

    preview = client.post("/api/ai/plan?apply=false", headers=demo_headers)
    assert preview.status_code == 200, preview.text
    assert preview.json()["applied"] is False

    after_preview = client.get("/api/tasks", headers=demo_headers).json()
    unchanged = next(item for item in after_preview if item["id"] == pending["id"])
    assert unchanged["priority"] == "低"

    applied = client.post("/api/ai/plan?apply=true", headers=demo_headers)
    assert applied.status_code == 200, applied.text
    assert applied.json()["applied"] is True

    after_apply = client.get("/api/tasks", headers=demo_headers).json()
    changed = next(item for item in after_apply if item["id"] == pending["id"])
    assert changed["priority"] != "低"


def test_ai_plan_respects_daily_limit(client: TestClient, demo_headers: dict[str, str]):
    goal = client.put(
        "/api/goals/current",
        headers=demo_headers,
        json=_goal_payload(daily_minutes=30),
    )
    assert goal.status_code == 200, goal.text
    try:
        plan = client.post("/api/ai/plan?apply=false", headers=demo_headers)
        assert plan.status_code == 200, plan.text
        data = plan.json()
        scheduled = sum(item["duration_minutes"] for item in data["recommendations"])
        assert scheduled <= 30
        assert data["deferred"]
    finally:
        client.put(
            "/api/goals/current",
            headers=demo_headers,
            json=_goal_payload(daily_minutes=180),
        )


def test_weekly_goal_auto_progress_and_no_regeneration(
    client: TestClient, demo_headers: dict[str, str]
):
    knowledge = client.get("/api/knowledge", headers=demo_headers).json()
    point = next(item for item in knowledge if item["name"] == "定积分")
    created = client.post(
        "/api/plan/goals",
        headers=demo_headers,
        json={"title": f"完成「{point['name']}」专项练习", "target_minutes": 10},
    )
    assert created.status_code == 201, created.text
    goal_id = created.json()["id"]

    practice = client.post(
        f"/api/knowledge/{point['id']}/practice",
        headers=demo_headers,
        json={
            "minutes": 10,
            "correct_count": 8,
            "total_count": 10,
            "self_rating": 4,
        },
    )
    assert practice.status_code == 200, practice.text

    plan = client.get("/api/plan", headers=demo_headers).json()
    goal = next(item for item in plan["week"]["goals"] if item["id"] == goal_id)
    assert goal["status"] == "已完成"
    assert goal["auto"] is True
    assert goal["progress"] >= 100

    for item in plan["week"]["goals"]:
        client.delete(f"/api/plan/goals/{item['id']}", headers=demo_headers)
    plan = client.get("/api/plan", headers=demo_headers).json()
    assert plan["week"]["goals"] == []


def test_overdue_list_and_carry_over(client: TestClient, demo_headers: dict[str, str]):
    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == "demo"))
        task = StudyTask(
            user_id=user.id,
            subject_id=1,
            title="逾期测试任务",
            scheduled_date=today_local() - timedelta(days=2),
            start_time="09:00",
            duration_minutes=20,
            status="待开始",
            priority="中",
        )
        db.add(task)
        db.commit()
        task_id = task.id

    overdue = client.get("/api/tasks/overdue", headers=demo_headers)
    assert overdue.status_code == 200, overdue.text
    assert any(item["id"] == task_id for item in overdue.json())

    moved = client.post("/api/tasks/carry-over", headers=demo_headers)
    assert moved.status_code == 200, moved.text
    assert any(item["id"] == task_id for item in moved.json())
    assert all(item["scheduled_date"] == today_local().isoformat() for item in moved.json())

    client.delete(f"/api/tasks/{task_id}", headers=demo_headers)


def test_wrong_question_analyze_is_not_review(
    client: TestClient, demo_headers: dict[str, str]
):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    created = client.post(
        "/api/wrong-questions",
        headers=demo_headers,
        json={"title": "复习流程测试题", "subject_id": math["id"], "error_type": "概念混淆"},
    )
    question_id = created.json()["id"]

    analyzed = client.post(
        f"/api/wrong-questions/{question_id}/analyze", headers=demo_headers
    )
    assert analyzed.status_code == 200
    question = next(
        item
        for item in client.get("/api/wrong-questions", headers=demo_headers).json()
        if item["id"] == question_id
    )
    assert question["review_count"] == 0

    first = client.post(
        f"/api/wrong-questions/{question_id}/review", headers=demo_headers
    )
    assert first.status_code == 200, first.text
    assert first.json()["review_count"] == 1
    first_due = first.json()["next_review_at"]

    second = client.post(
        f"/api/wrong-questions/{question_id}/review", headers=demo_headers
    )
    assert second.status_code == 200
    assert second.json()["review_count"] == 2
    assert second.json()["next_review_at"] > first_due

    client.delete(f"/api/wrong-questions/{question_id}", headers=demo_headers)


def test_records_list_and_delete_rolls_back_mastery(
    client: TestClient, demo_headers: dict[str, str]
):
    knowledge = client.get("/api/knowledge", headers=demo_headers).json()
    point = next(item for item in knowledge if item["name"] == "唯物辩证法")
    before = point["mastery"]

    practice = client.post(
        f"/api/knowledge/{point['id']}/practice",
        headers=demo_headers,
        json={
            "minutes": 15,
            "correct_count": 0,
            "total_count": 10,
            "self_rating": 3,
        },
    )
    assert practice.status_code == 200, practice.text

    records = client.get("/api/records?limit=20", headers=demo_headers)
    assert records.status_code == 200, records.text
    record = next(
        item
        for item in records.json()
        if item["knowledge_point"] == "唯物辩证法" and item["minutes"] == 15
    )
    assert record["mastery_delta"] is not None

    deleted = client.delete(f"/api/records/{record['id']}", headers=demo_headers)
    assert deleted.status_code == 204

    after = next(
        item
        for item in client.get("/api/knowledge", headers=demo_headers).json()
        if item["name"] == "唯物辩证法"
    )
    assert abs(after["mastery"] - before) <= 0.2


def test_create_custom_knowledge_point(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    created = client.post(
        "/api/knowledge",
        headers=demo_headers,
        json={
            "subject_id": math["id"],
            "name": "自定义知识点测试",
            "chapter": "测试章节",
            "importance": 4,
        },
    )
    assert created.status_code == 201, created.text
    assert created.json()["mastery"] == 50.0
    names = [item["name"] for item in client.get("/api/knowledge", headers=demo_headers).json()]
    assert "自定义知识点测试" in names


def test_task_timer_and_actual_minutes(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    created = client.post(
        "/api/tasks",
        headers=demo_headers,
        json={
            "title": "计时测试任务",
            "subject_id": math["id"],
            "scheduled_date": (today_local() + timedelta(days=1)).isoformat(),
            "start_time": "21:30",
            "duration_minutes": 30,
        },
    )
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]

    started = client.post(f"/api/tasks/{task_id}/start", headers=demo_headers)
    assert started.status_code == 200, started.text
    assert started.json()["started_at"] is not None
    assert started.json()["status"] == "进行中"

    with SessionLocal() as db:
        task = db.get(StudyTask, task_id)
        task.started_at = now_local() - timedelta(minutes=7)
        db.commit()

    paused = client.patch(
        f"/api/tasks/{task_id}", headers=demo_headers, json={"status": "待开始"}
    )
    assert paused.status_code == 200, paused.text
    assert paused.json()["accumulated_minutes"] >= 7
    assert paused.json()["started_at"] is None

    client.post(f"/api/tasks/{task_id}/start", headers=demo_headers)
    with SessionLocal() as db:
        task = db.get(StudyTask, task_id)
        task.started_at = now_local() - timedelta(minutes=3)
        db.commit()

    completed = client.post(
        f"/api/tasks/{task_id}/complete", headers=demo_headers, json={}
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["task"]["elapsed_minutes"] >= 9

    with SessionLocal() as db:
        record = db.scalar(
            select(StudyRecord)
            .where(StudyRecord.task_id == task_id)
            .order_by(StudyRecord.id.desc())
        )
        assert record is not None
        assert record.minutes >= 9

    client.delete(f"/api/tasks/{task_id}", headers=demo_headers)


def test_wrong_question_edit_fields(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    english = next(item for item in subjects if item["name"] == "英语")
    knowledge = client.get("/api/knowledge", headers=demo_headers).json()
    english_point = next(item for item in knowledge if item["subject"] == "英语")

    created = client.post(
        "/api/wrong-questions",
        headers=demo_headers,
        json={"title": "编辑测试题", "subject_id": math["id"], "source": "旧来源"},
    )
    question_id = created.json()["id"]

    updated = client.patch(
        f"/api/wrong-questions/{question_id}",
        headers=demo_headers,
        json={
            "title": "编辑后的错题",
            "subject_id": english["id"],
            "knowledge_point_id": english_point["id"],
            "source": "2020 真题",
            "error_type": "定位错误",
        },
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["title"] == "编辑后的错题"
    assert body["subject"] == "英语"
    assert body["knowledge_point"] == english_point["name"]
    assert body["source"] == "2020 真题"

    client.delete(f"/api/wrong-questions/{question_id}", headers=demo_headers)


def test_export_contains_user_data(client: TestClient, demo_headers: dict[str, str]):
    response = client.get("/api/export", headers=demo_headers)
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["user"]["username"] == "demo"
    assert "tasks" in data and "records" in data
    assert "knowledge" in data and "wrong_questions" in data
    assert response.headers.get("content-disposition", "").startswith("attachment;")


def test_profile_and_password_change(client: TestClient):
    username = f"profile_{uuid4().hex[:8]}"
    registered = client.post(
        "/api/auth/register",
        json={"username": username, "password": "pass1234", "display_name": "旧昵称"},
    )
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    profile = client.patch(
        "/api/auth/me", headers=headers, json={"display_name": "新昵称"}
    )
    assert profile.status_code == 200, profile.text
    assert profile.json()["display_name"] == "新昵称"

    changed = client.post(
        "/api/auth/password",
        headers=headers,
        json={"old_password": "pass1234", "new_password": "newpass1234"},
    )
    assert changed.status_code == 200, changed.text

    old_login = client.post(
        "/api/auth/login", json={"username": username, "password": "pass1234"}
    )
    assert old_login.status_code == 401
    new_login = client.post(
        "/api/auth/login", json={"username": username, "password": "newpass1234"}
    )
    assert new_login.status_code == 200, new_login.text

    from app.models import AIRecommendation, ExamGoal, User, UserKnowledge, WeeklyGoal

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            uid = user.id
            for model in (UserKnowledge, WeeklyGoal, AIRecommendation, ExamGoal):
                db.query(model).filter(model.user_id == uid).delete(synchronize_session=False)
            db.delete(user)
            db.commit()


def test_batch_task_actions(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    day = (today_local() + timedelta(days=1)).isoformat()
    ids = []
    for index, start in enumerate(["20:00", "20:20"]):
        created = client.post(
            "/api/tasks",
            headers=demo_headers,
            json={
                "title": f"批量测试任务{index}",
                "subject_id": math["id"],
                "scheduled_date": day,
                "start_time": start,
                "duration_minutes": 10,
            },
        )
        assert created.status_code == 201, created.text
        ids.append(created.json()["id"])

    completed = client.post(
        "/api/tasks/batch",
        headers=demo_headers,
        json={"action": "complete", "ids": ids},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["affected"] == 2
    assert all(item["status"] == "已完成" for item in completed.json()["tasks"])

    deleted = client.post(
        "/api/tasks/batch",
        headers=demo_headers,
        json={"action": "delete", "ids": ids},
    )
    assert deleted.status_code == 200, deleted.text
    assert deleted.json()["affected"] == 2


def test_create_subject_and_point(client: TestClient, demo_headers: dict[str, str]):
    subject = client.post(
        "/api/subjects",
        headers=demo_headers,
        json={"name": "自定义科目测试", "code": "CUSTOM"},
    )
    assert subject.status_code == 201, subject.text
    subject_id = subject.json()["id"]

    duplicate = client.post(
        "/api/subjects",
        headers=demo_headers,
        json={"name": "自定义科目测试"},
    )
    assert duplicate.status_code == 409

    point = client.post(
        "/api/knowledge",
        headers=demo_headers,
        json={
            "subject_id": subject_id,
            "name": "自定义知识点测试2",
            "chapter": "自定义章节",
            "importance": 4,
        },
    )
    assert point.status_code == 201, point.text
    assert point.json()["subject"] == "自定义科目测试"
    assert point.json()["mastery"] == 50.0


def test_private_knowledge_isolation(client: TestClient, demo_headers: dict[str, str]):
    suffix = uuid4().hex[:6]
    point_name = f"私有知识点{suffix}"
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")

    created_a = client.post(
        "/api/knowledge",
        headers=demo_headers,
        json={"subject_id": math["id"], "name": point_name, "chapter": "私有章节"},
    )
    assert created_a.status_code == 201, created_a.text
    point_a = created_a.json()
    assert point_a["is_custom"] is True
    assert point_a["owner_id"] is not None

    username = f"private_{suffix}"
    registered = client.post(
        "/api/auth/register",
        json={"username": username, "password": "pass1234", "display_name": "私有测试"},
    )
    assert registered.status_code == 201, registered.text
    b_headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    names_b = [item["name"] for item in client.get("/api/knowledge", headers=b_headers).json()]
    assert point_name not in names_b

    # 不同用户可以创建同名私有知识点
    created_b = client.post(
        "/api/knowledge",
        headers=b_headers,
        json={"subject_id": math["id"], "name": point_name, "chapter": "另一个人的同名知识点"},
    )
    assert created_b.status_code == 201, created_b.text
    point_b = created_b.json()

    # 不能把别人的私有知识点用于任务
    task = client.post(
        "/api/tasks",
        headers=b_headers,
        json={
            "title": "越权任务",
            "subject_id": math["id"],
            "knowledge_point_id": point_a["id"],
            "start_time": "20:00",
            "duration_minutes": 10,
        },
    )
    assert task.status_code == 400

    # 不能练习别人的私有知识点
    practice = client.post(
        f"/api/knowledge/{point_a['id']}/practice",
        headers=b_headers,
        json={"minutes": 10, "correct_count": 8, "total_count": 10, "self_rating": 3},
    )
    assert practice.status_code == 404

    # 自己的可以编辑、删除
    renamed = client.patch(
        f"/api/knowledge/{point_a['id']}",
        headers=demo_headers,
        json={"name": point_name + "改"},
    )
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["name"] == point_name + "改"
    assert client.delete(f"/api/knowledge/{point_a['id']}", headers=demo_headers).status_code == 204
    assert client.delete(f"/api/knowledge/{point_b['id']}", headers=b_headers).status_code == 204

    from app.models import AIRecommendation, ExamGoal, User, UserKnowledge, WeeklyGoal

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            uid = user.id
            for model in (UserKnowledge, WeeklyGoal, AIRecommendation, ExamGoal):
                db.query(model).filter(model.user_id == uid).delete(synchronize_session=False)
            db.delete(user)
            db.commit()


def test_openapi_contract(client: TestClient):
    response = client.get("/openapi.json")
    assert response.status_code == 200, response.text
    paths = response.json()["paths"]
    for path in ["/api/tasks", "/api/knowledge", "/api/plan", "/api/export", "/api/v1/tasks"]:
        assert path in paths, path
    assert response.json()["info"]["version"] == "0.4.0"


def test_new_user_starts_with_empty_knowledge_base(
    client: TestClient, demo_headers: dict[str, str]
):
    demo_ids = {item["id"] for item in client.get("/api/knowledge", headers=demo_headers).json()}
    username = f"copy_{uuid4().hex[:8]}"
    registered = client.post(
        "/api/auth/register",
        json={"username": username, "password": "pass1234", "display_name": "空白知识库测试"},
    )
    assert registered.status_code == 201, registered.text
    user_id = registered.json()["user"]["id"]
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}

    assert client.get("/api/knowledge", headers=headers).json() == []

    imported = client.post("/api/knowledge/import-templates", headers=headers)
    assert imported.status_code == 200, imported.text
    assert len(imported.json()) >= 6
    assert all(item["owner_id"] == user_id for item in imported.json())

    subjects = client.get("/api/subjects", headers=headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    created = client.post(
        "/api/knowledge",
        headers=headers,
        json={"subject_id": math["id"], "name": "我的第一个知识点", "chapter": "个人章节"},
    )
    assert created.status_code == 201, created.text
    point = created.json()
    assert point["owner_id"] == user_id
    assert point["is_custom"] is True
    assert point["id"] not in demo_ids

    from app.models import (
        AIRecommendation,
        ExamGoal,
        KnowledgePoint,
        StudyRecord,
        StudyTask,
        User,
        UserKnowledge,
        WeeklyGoal,
        WrongQuestion,
    )

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            uid = user.id
            point_ids = [
                item.id
                for item in db.scalars(
                    select(KnowledgePoint).where(KnowledgePoint.owner_id == uid)
                ).all()
            ]
            for model in (StudyRecord, StudyTask, WrongQuestion, UserKnowledge, WeeklyGoal, AIRecommendation, ExamGoal):
                db.query(model).filter(model.user_id == uid).delete(synchronize_session=False)
            if point_ids:
                db.query(KnowledgePoint).filter(KnowledgePoint.id.in_(point_ids)).delete(
                    synchronize_session=False
                )
            db.delete(user)
            db.commit()


def test_new_user_has_no_shared_week_goals(client: TestClient):
    username = f"goals_{uuid4().hex[:8]}"
    registered = client.post(
        "/api/auth/register",
        json={"username": username, "password": "pass1234", "display_name": "目标测试"},
    )
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    user_id = registered.json()["user"]["id"]

    plan = client.get("/api/plan", headers=headers)
    assert plan.status_code == 200, plan.text
    assert plan.json()["week"]["goals"] == []

    suggested = client.post("/api/plan/goals/suggest", headers=headers)
    assert suggested.status_code == 200, suggested.text
    assert len(suggested.json()) >= 1
    assert all(goal["week_start"] for goal in suggested.json())

    from app.models import (
        AIRecommendation,
        ExamGoal,
        KnowledgePoint,
        PlanSeed,
        StudyRecord,
        StudyTask,
        User,
        UserKnowledge,
        WeeklyGoal,
        WrongQuestion,
    )

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            uid = user.id
            point_ids = [
                item.id
                for item in db.scalars(
                    select(KnowledgePoint).where(KnowledgePoint.owner_id == uid)
                ).all()
            ]
            for model in (StudyRecord, StudyTask, WrongQuestion, UserKnowledge, WeeklyGoal, PlanSeed, AIRecommendation, ExamGoal):
                db.query(model).filter(model.user_id == uid).delete(synchronize_session=False)
            if point_ids:
                db.query(KnowledgePoint).filter(KnowledgePoint.id.in_(point_ids)).delete(
                    synchronize_session=False
                )
            db.delete(user)
            db.commit()


def test_private_points_keep_user_edits_after_migration(client: TestClient):
    username = f"keep_{uuid4().hex[:8]}"
    registered = client.post(
        "/api/auth/register",
        json={"username": username, "password": "pass1234", "display_name": "保留测试"},
    )
    assert registered.status_code == 201, registered.text
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    user_id = registered.json()["user"]["id"]

    subjects = client.get("/api/subjects", headers=headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    for index in (1, 2):
        created = client.post(
            "/api/knowledge",
            headers=headers,
            json={
                "subject_id": math["id"],
                "name": f"保留测试点{index}-{uuid4().hex[:4]}",
                "chapter": "迁移测试",
            },
        )
        assert created.status_code == 201, created.text

    points = client.get("/api/knowledge", headers=headers).json()
    first, second = points[0], points[1]
    renamed = client.patch(
        f"/api/knowledge/{first['id']}", headers=headers, json={"name": "用户改名后的知识点"}
    )
    assert renamed.status_code == 200, renamed.text
    assert client.delete(f"/api/knowledge/{second['id']}", headers=headers).status_code == 204

    from app.db.knowledge import migrate_user_knowledge

    with SessionLocal() as db:
        migrate_user_knowledge(db)

    after = client.get("/api/knowledge", headers=headers).json()
    names = {item["name"] for item in after}
    assert "用户改名后的知识点" in names
    assert second["name"] not in names
    assert len(after) == len(points) - 1

    from app.models import (
        AIRecommendation,
        ExamGoal,
        KnowledgePoint,
        PlanSeed,
        StudyRecord,
        StudyTask,
        User,
        UserKnowledge,
        WeeklyGoal,
        WrongQuestion,
    )

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.username == username))
        if user:
            uid = user.id
            point_ids = [
                item.id
                for item in db.scalars(
                    select(KnowledgePoint).where(KnowledgePoint.owner_id == uid)
                ).all()
            ]
            for model in (StudyRecord, StudyTask, WrongQuestion, UserKnowledge, WeeklyGoal, PlanSeed, AIRecommendation, ExamGoal):
                db.query(model).filter(model.user_id == uid).delete(synchronize_session=False)
            if point_ids:
                db.query(KnowledgePoint).filter(KnowledgePoint.id.in_(point_ids)).delete(
                    synchronize_session=False
                )
            db.delete(user)
            db.commit()


def test_focus_session_and_stats(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    day = (today_local() + timedelta(days=1)).isoformat()
    created = client.post(
        "/api/tasks",
        headers=demo_headers,
        json={
            "title": "番茄钟测试任务",
            "subject_id": math["id"],
            "scheduled_date": day,
            "start_time": "22:00",
            "duration_minutes": 30,
        },
    )
    assert created.status_code == 201, created.text
    task_id = created.json()["id"]

    started = now_local() - timedelta(minutes=25)
    ended = now_local()
    session = client.post(
        "/api/focus/sessions",
        headers=demo_headers,
        json={
            "task_id": task_id,
            "planned_minutes": 25,
            "actual_minutes": 25,
            "started_at": started.isoformat(),
            "ended_at": ended.isoformat(),
        },
    )
    assert session.status_code == 201, session.text
    assert session.json()["task_title"] == "番茄钟测试任务"

    stats = client.get("/api/focus/stats", headers=demo_headers)
    assert stats.status_code == 200
    assert stats.json()["today_sessions"] >= 1
    assert stats.json()["today_minutes"] >= 25

    before = client.get("/api/dashboard", headers=demo_headers).json()["today_minutes"]
    completed = client.post(
        f"/api/tasks/{task_id}/complete",
        headers=demo_headers,
        json={"minutes": 25},
    )
    assert completed.status_code == 200, completed.text
    after = client.get("/api/dashboard", headers=demo_headers).json()["today_minutes"]
    assert after == before  # 番茄记录已计入，完成任务不能重复计时

    client.delete(f"/api/tasks/{task_id}", headers=demo_headers)


def test_calendar_report_heatmap_achievements(client: TestClient, demo_headers: dict[str, str]):
    today = today_local()
    calendar = client.get(
        f"/api/stats/calendar?month={today.strftime('%Y-%m')}", headers=demo_headers
    )
    assert calendar.status_code == 200, calendar.text
    assert len(calendar.json()["days"]) >= 28

    report = client.get("/api/stats/weekly-report", headers=demo_headers)
    assert report.status_code == 200, report.text
    data = report.json()
    assert len(data["daily"]) == 7
    assert "summary" in data

    heatmap = client.get("/api/stats/heatmap?days=30", headers=demo_headers)
    assert heatmap.status_code == 200, heatmap.text
    assert len(heatmap.json()["days"]) == 30

    achievements = client.get("/api/stats/achievements", headers=demo_headers)
    assert achievements.status_code == 200, achievements.text
    assert achievements.json()["badges"]


def test_review_queue(client: TestClient, demo_headers: dict[str, str]):
    subjects = client.get("/api/subjects", headers=demo_headers).json()
    math = next(item for item in subjects if item["name"] == "数学")
    question = client.post(
        "/api/wrong-questions",
        headers=demo_headers,
        json={"title": "复习队列测试错题", "subject_id": math["id"], "error_type": "概念混淆"},
    )
    assert question.status_code == 201
    question_id = question.json()["id"]

    from app.models import WrongQuestion

    with SessionLocal() as db:
        item = db.get(WrongQuestion, question_id)
        item.next_review_at = now_local() - timedelta(days=1)
        db.commit()

    queue = client.get("/api/review/queue", headers=demo_headers)
    assert queue.status_code == 200, queue.text
    assert queue.json()["wrong_count"] >= 1
    assert any(item["kind"] == "wrong" for item in queue.json()["items"])

    client.delete(f"/api/wrong-questions/{question_id}", headers=demo_headers)


def test_learning_rhythm_is_isolated_between_users(client: TestClient):
    def register(prefix: str) -> tuple[dict[str, str], int]:
        username = f"{prefix}{uuid4().hex[:8]}"
        response = client.post(
            "/api/auth/register",
            json={"username": username, "password": "pass1234", "display_name": prefix},
        )
        assert response.status_code == 201, response.text
        payload = response.json()
        return {"Authorization": f"Bearer {payload['access_token']}"}, payload["user"]["id"]

    headers_a, _ = register("节奏甲")
    headers_b, _ = register("节奏乙")
    today = today_local()
    started = now_local() - timedelta(minutes=10)
    ended = now_local()

    created = client.post(
        "/api/focus/sessions",
        headers=headers_a,
        json={
            "planned_minutes": 25,
            "actual_minutes": 10,
            "started_at": started.isoformat(),
            "ended_at": ended.isoformat(),
            "note": "隔离测试番茄",
        },
    )
    assert created.status_code == 201, created.text

    stats_a = client.get("/api/focus/stats", headers=headers_a).json()
    stats_b = client.get("/api/focus/stats", headers=headers_b).json()
    assert stats_a["today_sessions"] >= 1
    assert stats_b["today_sessions"] == 0
    assert stats_b["total_minutes"] == 0

    calendar_b = client.get(
        f"/api/stats/calendar?month={today.strftime('%Y-%m')}", headers=headers_b
    ).json()
    assert all(day["minutes"] == 0 for day in calendar_b["days"])

    heatmap_b = client.get("/api/stats/heatmap?days=30", headers=headers_b).json()
    assert heatmap_b["total_minutes"] == 0

    achievements_b = client.get("/api/stats/achievements", headers=headers_b).json()
    assert achievements_b["total_minutes"] == 0

    queue_b = client.get("/api/review/queue", headers=headers_b).json()
    assert queue_b["wrong_count"] == 0
    assert queue_b["task_count"] == 0
    assert queue_b["knowledge_count"] == 0


def test_focus_session_cross_midnight_counts_by_end_date(
    client: TestClient, demo_headers: dict[str, str]
):
    today = today_local()
    started = datetime.combine(today - timedelta(days=1), time(23, 50))
    ended = datetime.combine(today, time(0, 10))
    created = client.post(
        "/api/focus/sessions",
        headers=demo_headers,
        json={
            "planned_minutes": 25,
            "actual_minutes": 20,
            "started_at": started.isoformat(),
            "ended_at": ended.isoformat(),
            "note": "跨午夜番茄",
        },
    )
    assert created.status_code == 201, created.text

    stats = client.get("/api/focus/stats", headers=demo_headers).json()
    assert stats["today_sessions"] >= 1

    calendar = client.get(
        f"/api/stats/calendar?month={today.strftime('%Y-%m')}", headers=demo_headers
    ).json()
    today_cell = next(day for day in calendar["days"] if day["date"] == today.isoformat())
    assert today_cell["minutes"] >= 20
    assert today_cell["pomodoros"] >= 1
