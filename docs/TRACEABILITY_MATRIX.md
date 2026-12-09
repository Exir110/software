# 需求追踪矩阵（Traceability Matrix）

说明：FR 编号对应 `SRS.md`；测试名可在 `backend/tests/` 中检索。

| 需求 | 实现位置 | 验证 |
|---|---|---|
| FR-AUTH-01 注册/登录/会话 | `api/routes/auth.py`, `src/stores/session.ts` | `test_demo_login_and_me`, `test_register_creates_goal_and_knowledge_state` |
| FR-AUTH-02 登录限流 | `auth.py` 登录尝试窗口 | `test_invalid_login` + 手工 429 验证 |
| FR-AUTH-03 修改密码 | `POST /api/auth/password` | `test_profile_and_password_change` |
| FR-AUTH-04 修改昵称 | `PATCH /api/auth/me` | `test_profile_and_password_change` |
| FR-GOAL-01 目标设置与日期校验 | `api/routes/goals.py` | `test_goal_rejects_past_date` |
| FR-GOAL-02 目标展示 | `src/pages/PlanPage.vue` | 计划页手工验收 |
| FR-GOAL-03 自定义科目 | `POST /api/subjects`, `SubjectSelect.vue` | `test_create_subject_and_point` |
| FR-TASK-01 任务 CRUD | `api/routes/tasks.py` | `test_task_patch_and_start`, `test_batch_task_actions` |
| FR-TASK-02 日期/时间冲突 | `tasks.py::_validate_schedule` | `test_task_schedule_validation` |
| FR-TASK-03 开始/暂停/完成 | `tasks.py` 状态机 | `test_task_timer_and_actual_minutes` |
| FR-TASK-04 筛选 | `src/pages/TasksPage.vue` | 手工验收 |
| FR-TASK-05 逾期顺延 | `tasks.py::carry_over`, `batch` | `test_overdue_list_and_carry_over` |
| FR-TASK-06 任务计时 | `StudyTask.started_at/accumulated_minutes` | `test_task_timer_and_actual_minutes` |
| FR-KNOW-01 知识列表/掌握度 | `knowledge.py`, `mastery.py` | `test_dashboard_shape` |
| FR-KNOW-02 记录练习 | `POST /api/knowledge/{id}/practice` | `test_practice_endpoint`, `test_mastery_rating_cannot_override_low_accuracy` |
| FR-KNOW-03 新增知识点 | `POST /api/knowledge` | `test_create_custom_knowledge_point` |
| FR-KNOW-04 学习记录回滚 | `api/routes/records.py` | `test_records_list_and_delete_rolls_back_mastery` |
| FR-KNOW-05 私有知识点隔离 | `KnowledgePoint.owner_id` + 可见性过滤 | `test_private_knowledge_isolation` |
| FR-WRONG-01 错题 CRUD/筛选 | `wrong_questions.py` | `test_wrong_question_create_and_delete`, `test_wrong_question_edit_fields` |
| FR-WRONG-02 AI 分析 | `POST /wrong-questions/{id}/analyze` | `test_ai_plan_and_wrong_analysis` |
| FR-WRONG-03 复习间隔 | `POST /wrong-questions/{id}/review` | `test_wrong_question_analyze_is_not_review` |
| FR-PLAN-01 阶段时间轴 | `plan.py::build_phases` | `test_plan_shape_and_phases` |
| FR-PLAN-02 周目标 CRUD | `plan.py` goals | `test_weekly_goal_crud` |
| FR-PLAN-03 自动进度 | `services/goals.py` | `test_weekly_goal_auto_progress_and_no_regeneration` |
| FR-PLAN-04 删除不重建 | `PlanSeed` | `test_weekly_goal_auto_progress_and_no_regeneration` |
| FR-AI-01 计划预览/应用 | `ai.py?apply=false/true` | `test_ai_plan_preview_and_apply` |
| FR-AI-02 每日总结 | `POST /ai/summary` | 手工验收 |
| FR-AI-04 provider 明示 | `DashboardOut.ai_provider`, `PlanOut.ai_provider` | 手工验收 |
| FR-AI-05 每日时长限制 | `services/scheduling.py::build_plan` | `test_ai_plan_respects_daily_limit` |
| FR-NOTIFY-01 站内提醒 | `src/App.vue` 通知面板 | 手工验收 |
| FR-NOTIFY-03 浏览器提醒 | `Notification API` | 手工验收 |
| 数据导出 | `api/routes/export.py` | `test_export_contains_user_data` |
| 批量任务 | `POST /api/tasks/batch` | `test_batch_task_actions` |
| API 契约 | OpenAPI | `test_openapi_contract` |

## 覆盖结论

- 所有 P0 功能均有自动化测试或明确手工验收路径。
- 私有知识库有跨用户隔离测试。
- 覆盖率门禁 85%，当前约 89%。
