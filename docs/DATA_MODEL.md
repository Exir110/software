# 数据模型与数据字典

## 1. 实体关系

```text
User 1--1 ExamGoal
User 1--N StudyTask 1--N StudyRecord
User 1--N UserKnowledge N--1 KnowledgePoint N--1 Subject
User 1--N WrongQuestion
User 1--N WeeklyGoal
User 1--N PlanSeed
User 1--N AIRecommendation
```

## 2. 表结构

### users

| 字段 | 类型 | 约束 | 说明 |
|---|---|---|---|
| id | int | PK | 用户 ID |
| username | varchar(32) | unique, index | 登录名 |
| display_name | varchar(64) | not null | 显示名 |
| password_hash | varchar(255) | not null | PBKDF2 |
| created_at | datetime | not null | 创建时间 |

### exam_goals

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK users, unique |
| exam_date | date | not null |
| target_school | varchar(128) | default '' |
| target_major | varchar(128) | default '' |
| target_score | int | default 380 |
| daily_minutes | int | default 180 |
| created_at / updated_at | datetime | not null |

### subjects

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| name | varchar(32) | unique |
| code | varchar(16) | default '' |

### knowledge_points

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| subject_id | int | FK subjects, index |
| name | varchar(64) | not null |
| chapter | varchar(64) | default '' |
| importance | int | default 3 |
| difficulty | int | default 3 |

唯一约束：`(subject_id, name)`。

### user_knowledge

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK users, index |
| knowledge_point_id | int | FK knowledge_points, index |
| mastery | float | default 0 |
| previous_mastery | float | default 0 |
| practice_count | int | default 0 |
| correct_count | int | default 0 |
| last_practiced_at | datetime | nullable |
| updated_at | datetime | not null |

唯一约束：`(user_id, knowledge_point_id)`。

### study_tasks

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK users, index |
| subject_id | int | FK subjects, index |
| knowledge_point_id | int | FK, nullable |
| title | varchar(128) | not null |
| scheduled_date | date | index |
| start_time | varchar(5) | HH:MM |
| duration_minutes | int | default 45 |
| status | varchar(16) | index |
| priority | varchar(8) | default 中 |
| note | text | default '' |
| created_at | datetime | not null |
| completed_at | datetime | nullable |

建议索引：`(user_id, scheduled_date, start_time)`。

### study_records

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK, index |
| task_id | int | FK study_tasks, nullable |
| knowledge_point_id | int | FK, nullable |
| minutes | int | default 0 |
| correct_count | int | default 0 |
| total_count | int | default 0 |
| self_rating | int | default 3 |
| mastery_delta | float | nullable |
| note | text | default '' |
| created_at | datetime | index |

`mastery_delta` 用于删除记录时回滚掌握度。

### wrong_questions

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK, index |
| subject_id | int | FK |
| knowledge_point_id | int | FK, nullable |
| title | varchar(256) | not null |
| source | varchar(64) | default '' |
| error_type | varchar(64) | default '' |
| analysis | text | default '' |
| status | varchar(16) | default 待复习 |
| review_count | int | default 0 |
| next_review_at | datetime | nullable |
| created_at | datetime | index |

### weekly_goals

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK, index |
| week_start | date | index |
| title | varchar(128) | not null |
| target_minutes | int | default 60 |
| status | varchar(16) | default 待开始 |
| created_at | datetime | not null |

### plan_seeds

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK, index |
| week_start | date | index |
| created_at | datetime | not null |

唯一约束：`(user_id, week_start)`。用于防止删除周目标后自动重建。

### ai_recommendations

| 字段 | 类型 | 约束 |
|---|---|---|
| id | int | PK |
| user_id | int | FK, index |
| kind | varchar(32) | daily_plan / daily_summary |
| payload | text | JSON |
| created_at | datetime | not null |

## 3. 状态机

### 任务

```text
待开始 → 进行中 → 已完成
  ↑         ↓
  └─暂停────┘
已完成 --reset--> 待开始
```

### 错题

```text
待复习 --review--> 待复习（间隔递增）
待复习 --master--> 已掌握
已掌握 --reopen--> 待复习
```

### 周目标

```text
待开始 → 进行中 → 已完成
（auto 目标由进度驱动；manual 目标由用户勾选）
```

## 4. 数据保留与隐私

- 学习记录默认保留全部，支持用户删除。
- 注销账号时删除个人数据。
- 备份文件加密存储，访问最小权限。
- 日志不记录密码、token、完整题目内容。
