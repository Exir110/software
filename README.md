# 研途智学 —— 面向备考群体的个性化学习规划与知识追踪系统

研途智学是一套面向考研等备考场景的个性化学习规划与知识追踪系统。系统围绕“今天学什么、学得怎么样、接下来复习什么”三个问题，把考试目标、学习任务、学习记录、知识掌握度、错题复习与学习复盘连成一条完整的数据链路，形成“任务 → 学习记录 → 知识掌握 → 错题复习 → 学习复盘”的学习闭环。

系统采用前后端分离架构：前端是 Vue 3 单页应用，后端是 FastAPI REST 服务，数据库同时支持 SQLite（开发 / 演示）与 PostgreSQL（部署）；AI 能力通过 OpenAI 兼容接口接入大模型（如通义千问 DashScope 兼容模式），未配置或调用失败时自动回退到可解释的本地规则。

## 一、技术栈

| 层次 | 技术 | 说明 |
|---|---|---|
| 前端 | Vue 3 + TypeScript + Vite | 组合式 API 单文件组件；`vue-tsc` 类型检查，`vite build` 生产构建 |
| 前端状态与通信 | 响应式 store + fetch 封装 | 轻量自研 store（会话 / 元数据 / 提示）；统一 `src/api` 客户端附带 JWT；开发环境由 Vite 把 `/api` 代理到后端 |
| 后端 | Python 3.12 + FastAPI + Pydantic v2 | RESTful API、依赖注入、请求/响应模型校验、自动生成 OpenAPI 文档 |
| 数据访问 | SQLAlchemy 2 ORM + Alembic | 声明式模型与事务；Alembic 管理增量迁移；SQLite 与 PostgreSQL 共用同一套模型与迁移 |
| 数据库 | SQLite / PostgreSQL 16 | 开发与测试使用 SQLite（测试用内存库），部署使用 PostgreSQL |
| 认证与安全 | JWT（HS256）+ PBKDF2-HMAC-SHA256 | 密码加 16 字节随机盐迭代 390000 轮哈希；Token 有效期 7 天；登录失败 1 分钟窗口限流（429） |
| AI 能力 | OpenAI 兼容 Chat Completions | 默认本地规则；配置 `AI_PROVIDER=openai` 后可接千问 DashScope `qwen3.8-max-0902` 等模型 |
| AI 解析 | JSON 模式 + 容错提取 | 错题分析请求 `response_format=json_object`，兼容代码块 / 前后说明文字，失败自动降级 |
| 测试与质量 | pytest + TestClient + pytest-cov + ruff | 43 个后端用例，覆盖率约 89%（门禁 85%）；ruff 静态检查 |
| 部署与运维 | Docker / Docker Compose / Nginx | `docker compose up --build` 启动 Postgres + API + Nginx 前端；提供健康检查、请求指标与 request_id |

## 二、系统架构

### 2.1 总体结构（六层）

```text
用户层      浏览器（考生 / 演示账号）
表现层      Vue 3 SPA：总览、任务、知识追踪、错题本、复习、备考计划 …
接口层      FastAPI REST：JWT 认证、Pydantic 校验、统一错误响应、OpenAPI 文档
领域服务层  任务调度、掌握度计算、周目标同步、复盘统计、AI 适配器
数据层      SQLAlchemy ORM + SQLite / PostgreSQL + Alembic 迁移
外部服务    可选的 OpenAI 兼容大模型 API、浏览器通知
```

设计上采用**模块化单体 + 分层**：后端依赖方向严格由外向内 `routes → schemas → services → models → db`。路由只负责参数校验与编排，业务规则集中在服务层，数据访问由 ORM 完成；换数据库或把本地规则换成大模型，都不影响页面与大部分业务代码。

一次请求的固定链路：

```text
中间件注入 request_id → JWT 依赖解析当前用户 → 路由校验参数 → 服务层计算业务规则 → 事务提交 → Schema 序列化响应
```

统一错误结构包含 `detail`、`code`、`request_id`；`/api/health` 与 `/api/metrics` 提供健康检查与请求指标。

### 2.2 前端子系统

- `src/pages`：登录、总览、任务、知识追踪、错题本、复习、备考计划等页面
- `src/components`：任务 / 目标 / 错题弹窗、番茄钟、学习日历、知识点与科目选择等
- `src/stores`：会话、提示、科目 / 知识点缓存；登录状态保存在 localStorage（ytx-token），刷新自动恢复
- `src/api`：类型化 API 客户端，统一附带 Token 并解析后端错误结构
- 登录守卫：未登录跳转登录页；`App.vue` 负责应用外壳、侧边导航与全局通知

### 2.3 后端子系统

- `app/api/routes`：按业务域划分的路由（auth、goals、subjects、tasks、knowledge、records、wrong_questions、plan、ai、dashboard、focus、stats、review、export）
- `app/schemas`：Pydantic 请求 / 响应模型
- `app/services`：掌握度、任务调度、周目标、学习跟踪、AI 适配等核心规则
- `app/models`：SQLAlchemy 2 数据模型（12 张表）
- `app/core`：配置、时区时钟、安全、错误、指标
- `app/db`：会话、默认知识库与演示数据

### 2.4 数据模型

`users`（账号）、`exam_goals`（考试目标）、`subjects`（科目）、`knowledge_points`（知识点，模板与私有共存）、`user_knowledge`（用户对知识点的掌握状态）、`study_tasks`（学习任务）、`study_records`（学习记录）、`wrong_questions`（错题）、`weekly_goals`（周目标）、`plan_seeds`（周计划种子）、`focus_sessions`（番茄会话）、`ai_recommendations`（AI 建议）。

数据隔离与事实来源：所有业务查询按 `user_id` 过滤；知识点用 `owner_id` 区分模板（为空）与用户私有，新账号默认空白知识库，可一键导入默认模板；学习记录是学习时长与掌握度变化的事实来源，任务、番茄、统计、成就都围绕它聚合。

### 2.5 关键设计决策

| 决策 | 选择理由 | 代价与应对 |
|---|---|---|
| 模块化单体（而非微服务） | 课程周期短、单人可维护，优先完成业务闭环 | 保留分层边界，日后可按接口契约拆分 |
| SQLite + PostgreSQL 双支持 | 演示零配置、测试可用内存库；部署并发能力更强 | 共用 ORM 与迁移脚本，切换只改连接配置 |
| 规则优先、AI 增强 | 离线可用、结果可校验、不依赖外部付费 API | AI 只做解释与建议，排程由规则引擎兜底 |
| 私有知识库 | 账号隔离彻底，数据互不污染 | 提供默认模板一键导入 |
| 无状态 JWT | 适配前后端分离，服务端无需会话存储 | Token 设 7 天有效期，密码修改后可重新登录 |

## 三、核心原理与关键算法

### 3.1 学习任务闭环与学习时长口径

1. 任务开始后累积计时，完成时按“累计分钟 + 当前段计时”计算本次时长；
2. 写入学习记录前先扣除该任务已由番茄钟记录的分钟，避免“先专注 25 分钟再完成任务”重复计时；休息时间不计入学习时长；
3. 学习记录中保存本次掌握度变化量，删除记录时按该值反向调整掌握度，回到删除前水平（可回滚设计）；
4. 跨午夜的番茄与记录按结束时间归属日期；按天统计统一使用配置时区（默认 `Asia/Shanghai`）；
5. 日期 / 时间校验：考试日期与任务日期不得早于今天，任务结束不得晚于 24:00，同一用户时间段冲突返回 409。

### 3.2 掌握度更新模型（题量加权）

知识点静态属性与用户掌握状态分表存储：`knowledge_points` 保存科目、名称、重要度等属性，`user_knowledge` 保存掌握度（0–100，初始 50）、练习次数、累计正确数等动态状态。练习录入时按以下公式更新（实现见 `backend/app/services/mastery.py`）：

```text
a = 正确数 / 总题数
c = min(max(总题数, 1), 10) / 10           # 题量置信度
r = 0.08 + 0.22 × c                        # 调整速率
Δ = (100a − m) × r + (自评 − 3) × 0.8 × c   # m 为旧掌握度
若 a < 0.6：Δ = min(Δ, −0.5)               # 低正确率不允许上涨
若 总题数 ≥ 5 且 a ≥ 0.8：Δ += 1           # 高正确率奖励
Δ 截断到 [−20, 20]，新掌握度 = clamp(m + Δ, 0, 100)
```

任务完成走更保守的规则：自评 ≤ 2 时 −1，否则 `clamp(0.5 + (自评 − 3) × 0.7, −1.5, 1.5)`。

设计原则：题量越大单次调整越大，避免一两道题造成大幅波动；自评只做小幅修正、不能抵消低正确率；掌握度变化可回滚，保证删除记录后的数据一致。

### 3.3 任务优先级评分

任务评分由知识点重要度、掌握度与紧迫度相乘得到：

```text
urgency = 1 + min(逾期天数, 14) × 0.12 + max(0, 21 − 距考试天数) × 0.02
score   = 知识点重要度(1–5) × (1 − 掌握度 / 100) × urgency × 10
score ≥ 20 高优先级；score ≥ 10 中优先级；其余为低优先级
```

掌握度越低、知识点越重要、逾期越久、越临近考试，排序越靠前；每条任务都会给出可解释原因（如“掌握度 42%，知识点重要度 5/5，已逾期 3 天”）。

### 3.4 错题与间隔复习

错题的“分析”与“复习”分离：AI 分析只给建议、不计入复习次数；每完成一次复习，按 `1 → 3 → 7 → 15 → 30` 天的间隔递增下一次复习日期，到期错题进入“今日到期”与复习队列。

### 3.5 备考计划与周目标

- 以考试日期为基准自动划分四个阶段：基础（考前 170–110 天）、强化（109–49 天）、冲刺（48–19 天）、模考（18–1 天），给出阶段状态与完成率；
- 每周最多自动生成 4 条周目标（最薄弱知识点专项、整卷模拟、错题复盘、完成本周计划任务），通过 `plan_seeds` 保证一周只生成一次，删除后不再自动补；
- 周目标进度自动计算：标题含知识点按该知识点本周学习分钟数、含“完成本周计划任务”按本周任务完成率、含“错题”按掌握数量，达到 100% 自动置为已完成；
- 逾期任务集中展示并支持一键顺延到今天：起点不早于当前时间 + 5 分钟且不早于 9:00，按 5 分钟取整，段间保留 10 分钟休息，最晚排到 23:30。

### 3.6 AI 适配器与降级

```text
业务请求 → ai.py 适配层 → 是否配置 OPENAI_API_KEY？
               ├─ 否 → 本地可解释规则（source = local）
               └─ 是 → POST {OPENAI_BASE_URL}/chat/completions
                        ├─ 千问 Qwen3 系列自动带 enable_thinking=false，节省 token
                        ├─ 错题分析使用 response_format=json_object，400 时去掉该字段重试一次
                        ├─ 返回文本经 _extract_json 容错解析（代码块 / 前后说明文字）
                        └─ 任意失败 → 记录日志并回退本地规则（source = local）
```

AI 负责“解释与建议”（计划说明、错题分析、每日总结），排程与容量约束由规则引擎保证可校验：AI 计划采用“预览 → 应用”两段式，预览不落库；应用时从当前时间开始，按每日学习时长与任务优先级排程，超出容量的任务进入 `deferred`。

## 四、功能模块

| 模块 | 主要功能 |
|---|---|
| 账号认证 | 注册（自动创建考试目标与基础数据）、登录、JWT 会话、登录限流、修改昵称 / 密码 |
| 备考目标 | 考试日期、目标院校、专业、目标分数、每日学习时长；过去日期校验 |
| 私有知识库 | 默认模板导入、自定义知识点、独立掌握度；被引用的知识点不可删除 |
| 知识追踪 | 掌握度排序与趋势、练习次数、累计正确数；录入练习并更新掌握度；学习记录查看 / 删除并回滚 |
| 任务管理 | 增删改查、按日期 / 状态 / 科目筛选、开始 / 暂停 / 完成 / 重置计时、优先级与可解释原因、逾期顺延、批量顺延 / 完成 / 删除 |
| 番茄钟 | 25 / 45 分钟专注 + 5 / 10 分钟休息、关联任务、暂停 / 继续 / 提前结束、刷新恢复、按账号隔离、写入学习记录并与任务完成去重 |
| 错题本 | 录入 / 编辑 / 筛选 / 状态流转、AI 分析、间隔复习（1 / 3 / 7 / 15 / 30 天）、今日到期筛选 |
| 备考计划 | 四阶段时间轴、本周目标自动进度、执行洞察、AI 计划预览 / 应用 |
| 学习复盘 | 学习日历（月视图，2h / 4h / 番茄徽章）、学习周报（本周 / 历史周）、复习队列（到期错题 + 薄弱知识点 + 逾期任务）、365 天热力图、成就徽章（10 / 50 / 100 / 300 / 500 小时） |
| 统计总览 | 今日时长、任务完成率、平均掌握度、连续学习天数、逾期提醒、薄弱点推荐、今日总结 |
| 数据与运维 | 个人数据导出（JSON）、`/api/health` 健康检查、`/api/metrics` 指标、`request_id` 链路、统一错误码 |

## 五、目录结构

```text
.
├── src/                     # 前端源码（Vue 3 + TypeScript）
│   ├── api/                 # API 客户端与类型定义
│   ├── stores/              # 会话、提示、元数据缓存
│   ├── components/          # 弹窗、表单、番茄钟、学习日历等组件
│   ├── pages/               # 登录、总览、任务、知识、错题、复习、计划
│   ├── composables/         # 组合式函数
│   └── App.vue / main.ts / style.css
├── backend/
│   ├── app/
│   │   ├── api/routes/      # 各业务域路由
│   │   ├── core/            # 配置、时区时钟、安全、错误、指标
│   │   ├── db/              # 会话、默认知识库与演示数据
│   │   ├── models/          # SQLAlchemy 模型
│   │   ├── schemas/         # Pydantic 模型
│   │   └── services/        # 掌握度、调度、目标、跟踪、AI 适配
│   ├── alembic/             # 数据库迁移
│   ├── tests/               # pytest 用例
│   ├── requirements.txt
│   └── .env.example
├── scripts/                 # 开发 / 测试 / 演示数据脚本
├── Dockerfile.backend / Dockerfile.frontend / docker-compose.yml / nginx.conf
├── package.json / vite.config.ts / tsconfig*.json / index.html
└── README.md
```

## 六、快速开始

环境要求：Python 3.11+（开发使用 3.12）、Node.js 18+（开发使用 20）、npm。

### 1. 后端

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
Copy-Item backend\.env.example backend\.env    # 至少修改 SECRET_KEY
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

- 接口文档：http://localhost:8000/docs
- 默认 SQLite 数据库为 `backend/data/app.db`，启动自动建表；空库时自动写入演示数据。

### 2. 前端

```powershell
npm install
npm run dev          # http://localhost:5173
```

开发环境由 Vite 把 `/api` 代理到 `http://127.0.0.1:8000`，无需额外配置 CORS；如需直连其它后端可设置 `VITE_API_BASE`。

### 3. Docker Compose（Postgres + API + Nginx 前端）

```powershell
docker compose up --build
# Web: http://localhost:8080    API: http://localhost:8000
```

### 4. 运行测试与检查

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest          # 43 passed，覆盖率约 89%（门禁 85%）
..\.venv\Scripts\python.exe -m ruff check .    # All checks passed
cd ..
npm run build                                  # vue-tsc 类型检查 + vite build
```

### 5. 环境变量（`backend/.env`）

| 变量 | 默认 | 说明 |
|---|---|---|
| `SECRET_KEY` | 开发占位值 | JWT 签名密钥，部署前必须改为随机长串 |
| `DATABASE_URL` | `sqlite:///backend/data/app.db` | 可切换为 PostgreSQL 连接串 |
| `APP_TIMEZONE` | `Asia/Shanghai` | “今天”、每日边界与日期归属统一按该时区 |
| `AI_PROVIDER` | `local` | `local` 使用本地规则；`openai` 调用 OpenAI 兼容接口 |
| `OPENAI_API_KEY` / `OPENAI_BASE_URL` / `OPENAI_MODEL` | 空 / OpenAI 官方 / `gpt-4o-mini` | 千问示例：`https://dashscope.aliyuncs.com/compatible-mode/v1` + `qwen3.8-max-0902` |
| `CORS_ORIGINS` | 本地 5173 / 4173 | 允许的前端来源，逗号分隔 |
| `SEED_DEMO` | `true` | 是否写入演示账号，生产环境请改为 `false` |

### 6. 演示账号

| 账号 | 密码 | 说明 |
|---|---|---|
| `demo` | `demo1234` | 空库启动时自动创建，跨天启动自动补齐当天任务 |
| `defense` | `defense1234` | 答辩演示账号，登录页可一键填充；数据由脚本生成 |

```powershell
.\.venv\Scripts\python.exe scripts\seed_defense_demo.py   # 只重建 defense 账号的演示数据
```

## 七、测试与质量

- 后端 43 个 pytest 用例全部通过，覆盖率约 89%（门禁 85%），覆盖登录注册、目标与知识点初始化、仪表盘聚合、任务完成与掌握度更新、任务计时、批量操作、练习记录、AI 计划预览 / 应用、每日时长上限、错题分析与复习间隔、错题编辑、计划阶段与周目标、周目标自动进度、逾期顺延、学习记录回滚、自定义科目 / 知识点、账户设置、数据导出、日期 / 时间冲突校验等；
- `ruff check` 全部通过；前端 `vue-tsc` 类型检查与 `vite build` 生产构建通过；
- 本地压测（`scripts/loadtest.py`）中非 AI 接口 P95 低于 100 ms。
