# 系统图与 UML

> GitHub / 支持 Mermaid 的 Markdown 查看器可直接渲染。

## 1. 用例图

```mermaid
flowchart LR
    U[考研学生] --> A[注册/登录]
    U --> B[设置考试目标]
    U --> C[管理今日任务]
    U --> D[记录学习与掌握度]
    U --> E[录入与复习错题]
    U --> F[查看/调整备考计划]
    U --> G[查看 AI 建议/总结]
    U --> H[管理私有知识点]
    U --> I[导出个人数据]

    A --> S[系统]
    B --> S
    C --> S
    D --> S
    E --> S
    F --> S
    G --> S
    H --> S
    I --> S
```

## 2. 组件架构

```mermaid
flowchart TB
    Browser[Vue 3 SPA] --> Nginx[Nginx]
    Nginx --> API[FastAPI 模块化单体]
    API --> Services[领域服务: 排程/掌握度/周目标/AI]
    API --> DB[(PostgreSQL)]
    API --> Redis[(Redis 可选)]
    API --> Worker[Worker 可选]
    Services --> AI[AI Adapter: 本地规则/OpenAI]
```

## 3. 领域模型（ER）

```mermaid
erDiagram
    USER ||--o| EXAM_GOAL : has
    USER ||--o{ STUDY_TASK : owns
    USER ||--o{ STUDY_RECORD : owns
    USER ||--o{ WRONG_QUESTION : owns
    USER ||--o{ WEEKLY_GOAL : owns
    USER ||--o{ USER_KNOWLEDGE : tracks
    USER ||--o{ KNOWLEDGE_POINT : private
    SUBJECT ||--o{ KNOWLEDGE_POINT : contains
    KNOWLEDGE_POINT ||--o{ USER_KNOWLEDGE : state
    KNOWLEDGE_POINT ||--o{ STUDY_TASK : linked
    KNOWLEDGE_POINT ||--o{ STUDY_RECORD : linked
    KNOWLEDGE_POINT ||--o{ WRONG_QUESTION : linked
    STUDY_TASK ||--o{ STUDY_RECORD : produces
```

## 4. 完成任务时序图

```mermaid
sequenceDiagram
    participant U as 用户
    participant F as Vue 前端
    participant A as FastAPI
    participant S as 领域服务
    participant D as 数据库

    U->>F: 点击完成并填写正确率/自评
    F->>A: POST /api/tasks/{id}/complete
    A->>D: 查询任务与知识点
    A->>S: apply_practice / apply_task_completion
    S-->>A: delta
    A->>D: 写 StudyRecord / 更新 UserKnowledge / 任务状态
    A->>S: sync_weekly_goals
    A-->>F: 任务 + 记录 + 掌握度 + delta
    F-->>U: 展示结果并刷新总览
```

## 5. AI 计划时序图

```mermaid
sequenceDiagram
    participant F as 前端
    participant A as FastAPI
    participant P as 排程器
    participant AI as AI Adapter
    participant D as 数据库

    F->>A: POST /api/ai/plan?apply=false
    A->>D: 读取今日 + 逾期任务
    A->>P: build_plan(当前时间/每日上限/占用)
    P-->>A: recommendations + deferred + warnings
    A->>AI: explain_plan(薄弱点)
    AI-->>A: message + provider
    A-->>F: 预览结果
    F->>A: POST /api/ai/plan?apply=true
    A->>D: 写任务时间/优先级/逾期日期
    A-->>F: applied
```

## 6. 任务状态机

```mermaid
stateDiagram-v2
    [*] --> 待开始
    待开始 --> 进行中: start
    进行中 --> 待开始: pause
    进行中 --> 已完成: complete
    已完成 --> 待开始: reset
```

## 7. 错题复习状态机

```mermaid
stateDiagram-v2
    [*] --> 待复习
    待复习 --> 待复习: review (+1/3/7/15/30天)
    待复习 --> 已掌握: mark mastered
    已掌握 --> 待复习: reopen
```
