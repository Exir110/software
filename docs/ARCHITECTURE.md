# 架构设计

## 1. 目标架构

```text
Browser (Vue 3 SPA)
      |
   Nginx (static + /api reverse proxy)
      |
   FastAPI (modular monolith)
      |-- auth / goals / tasks / knowledge / wrong / plan / records / ai
      |-- services: scheduling / mastery / goals / ai
      |
   PostgreSQL
      |
   Redis (optional: rate limit/cache/queue)
      |
   Worker (optional: reminders/AI jobs)
      |
   AI Adapter (local rules / OpenAI-compatible)
```

## 2. 模块边界

```text
backend/app/
├── api/routes/        HTTP 适配层，不写业务算法
├── services/         领域服务：排程、掌握度、周目标、AI
├── models/           SQLAlchemy 实体
├── schemas/          Pydantic 契约
├── core/             配置、安全、时钟、日志、错误
└── db/               会话、迁移、种子数据
```

依赖方向：

```text
routes → services → models
routes → schemas
services → models
core/db 不依赖 routes
```

禁止：

- routes 中直接写复杂算法或长事务。
- services 依赖 FastAPI Request。
- 前端直接拼业务规则。

## 3. 请求链路

```text
Request
→ request_id middleware
→ auth dependency
→ route validation
→ service
→ transaction
→ serializer
→ response
```

- 所有写请求带事务边界。
- 错误统一由 exception handler 输出。
- 每个响应带 `X-Request-ID`。

## 4. 数据层

- 开发/生产：PostgreSQL。
- 测试：SQLite 内存或 PostgreSQL 容器。
- 迁移：Alembic；expand → migrate → contract。
- 备份：每日 pg_dump + WAL；季度恢复演练。

## 5. 前端结构

```text
src/
├── api/           请求客户端与类型
├── stores/        会话、提示、元数据
├── pages/         页面级组件
├── components/    可复用弹窗/表单
├── utils/         日期/格式化
└── App.vue        外壳、导航、登录守卫
```

原则：

- 页面只编排，业务规则在服务端。
- 所有异步请求有 loading/error/empty/success 四态。
- 统一 toast 与错误映射。
- 关键操作二次确认，危险操作可回滚。

## 6. 部署拓扑

```text
docker compose
├── db (postgres:16)
├── api (uvicorn)
└── web (nginx + dist)
```

环境：

- dev：本地 SQLite（快速启动）或 Docker Postgres
- staging：Docker Compose + Postgres
- production：同上 + HTTPS + 备份 + 监控

## 7. 可观测性

- 结构化日志：time、level、request_id、path、status、duration_ms、user_id。
- 指标：请求量、错误率、P95、DB 连接、AI 调用耗时/失败率。
- 告警：5xx 比例、AI 失败率、备份失败、磁盘。
- 追踪：后续接入 OpenTelemetry。

## 8. 非目标

- 微服务拆分
- Kubernetes
- 多租户权限模型
