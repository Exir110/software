# 研途智学

![CI](https://github.com/Exir110/software/actions/workflows/ci.yml/badge.svg)

面向考研群体的个性化学习规划与知识追踪系统。前后端分离：Vue 3 前端 + FastAPI / SQLAlchemy / SQLite 后端。

## 当前进度

- **M1 工程整理**：目录规范、`.gitignore`、README、TypeScript 编译产物修正
- **M2 后端基础**：用户认证、考试目标、科目与知识点、学习任务、学习记录、错题、掌握度追踪、AI 计划与错题分析
- **M3 前后端联调（已完成）**：
  - 登录 / 注册页，JWT 持久化与自动恢复会话
  - 统一 API 客户端（`src/api`），Vite `/api` 代理
  - 总览、任务、知识追踪、错题本、备考计划五个页面全部接入真实接口
  - 任务增删改查、开始 / 暂停 / 完成（写入学习记录并更新掌握度）
  - 知识点练习录入、错题录入 / 筛选 / 状态流转 / AI 分析
  - 备考目标表单、阶段时间轴、本周目标（可增删勾选）、执行洞察
  - 移除 localStorage 演示数据与所有“只弹提示”的假按钮
- **M3.1 质量修复（已完成）**：
  - 考试日期 / 任务日期 / 时间段校验，禁止过去日期、跨天任务和时间冲突
  - AI 计划改为“预览 → 应用”：从当前时间开始排程，尊重每日学习时长，超出任务进入 deferred
  - 掌握度改为题量加权，自评只能小幅修正；低于 60% 正确率不允许上涨
  - 周目标自动联动练习 / 任务完成；删除后不再自动重建
  - 逾期任务列表与“一键顺延到今天”，逾期任务也会进入 AI 排程
  - 错题“分析”和“复习”分离，复习间隔按 1/3/7/15/30 天递增，新增今日到期筛选
  - 学习记录列表与删除回滚掌握度；知识点可新增
  - 目标院校 / 专业 / 分数展示到计划页，保存后当前页立即刷新
  - 时区配置、登录限流、SQLite 轻量迁移、AI provider 明示
- **M4 工程化与核心闭环（已完成）**：
  - `docs/` 文档体系：PRD、SRS、架构、数据模型、API、测试计划、Runbook、ADR
  - GitHub Actions CI：后端 lint/pytest + 前端 typecheck/build
  - Docker Compose：Postgres + FastAPI + Nginx 前端
  - Alembic 基线迁移；SQLite 仅保留为快速演示
  - request_id、统一错误结构、健康检查、基础指标
  - 任务计时（开始/暂停/完成实际时长）
  - 错题编辑科目/知识点/来源
  - 新用户三步引导
  - 账户设置（昵称/密码）与个人数据导出
  - 批量顺延/完成/删除
  - 浏览器提醒开关
  - 任务/错题表单内联创建科目与知识点
  - 新账号空白知识库 + 每用户独立知识点（可一键导入默认模板，改名/删除/掌握度完全隔离）
  - 后端测试覆盖率约 89%（门禁 85%）
- **M4.1 学习节奏与复盘（已完成）**：
  - 番茄钟：25/45 分钟专注、5/10 分钟休息、关联任务、暂停/继续/提前结束、刷新恢复、按账号隔离
  - 学习日历：右上角日期打开月历，区分已学习/未学习，标记 2h、4h 与番茄，点击日期跳转对应任务
  - 学习周报：本周/历史周切换、每日时长、任务完成率、番茄数、薄弱知识点与到期错题
  - 复习队列：错题到期、薄弱知识点、逾期任务统一排队并一键跳转
  - 学习热力图与成就：365 天活跃度热力图，10/50/100/300/500 小时成就徽章
  - 番茄记录写入学习时长，并与任务完成去重；休息时间不计入学习时长
  - 后端测试 43 passed，覆盖率 89.26%
- **M5（待做）**：BKT、真实大模型结构化输出校验、试点与生产部署

## 技术栈

```text
前端：Vue 3 + TypeScript + Vite
后端：FastAPI + SQLAlchemy 2 + SQLite
认证：JWT + PBKDF2 密码哈希
测试：pytest + FastAPI TestClient
AI：千问/OpenAI 兼容接口，默认使用本地规则降级
```

## 目录结构

```text
.
├── src/
│   ├── api/                # 请求客户端与类型定义
│   ├── stores/             # 会话、提示、科目/知识点缓存
│   ├── components/         # 弹窗与表单组件
│   ├── pages/              # 登录、总览、任务、知识、错题、计划
│   ├── App.vue             # 应用外壳、导航与登录守卫
│   └── style.css
├── backend/
│   ├── app/
│   │   ├── api/routes/     # HTTP 路由
│   │   ├── core/           # 配置与安全
│   │   ├── db/             # 数据库会话与演示数据
│   │   ├── models/         # SQLAlchemy 数据模型
│   │   ├── schemas/        # Pydantic 请求/响应模型
│   │   └── services/       # 掌握度、调度、AI 服务
│   └── tests/              # 接口与核心流程测试
└── README.md
```

## 启动方式

需要**两个终端**：一个常驻后端，一个常驻前端。不要在前端 `npm run dev` 的同一个终端里再敲后端命令，否则命令不会执行。

### 终端 1：后端（前端所有页面都依赖 API）

```powershell
cd E:\software
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

接口文档：http://localhost:8000/docs

### 终端 2：前端

```powershell
cd E:\software
npm run dev
```

默认地址：http://localhost:5173

也可以使用 Docker Compose（Postgres + API + Web）：

```powershell
docker compose up --build
# web: http://localhost:8080
# api: http://localhost:8000
```

> 前端默认通过 Vite 代理把 `/api` 转发到 `http://127.0.0.1:8000`，无需额外配置 CORS。
> 如需直连其它后端，可设置 `VITE_API_BASE=http://host:port/api`。
> 若终端里没有 `npm`，可使用 `node node_modules\vite\bin\vite.js --port 5173`。

## 答辩演示账号

- 用户名：`defense`
- 密码：`defense1234`
- 显示名称：答辩演示
- 登录页已提供“答辩演示账号”一键填充按钮

演示数据包含 12 个知识点、9 道错题、60+ 个任务、365 天番茄与学习记录、周目标、复习队列和成就徽章。热力图覆盖约 300 个活跃学习日、累计约 470 小时，适合直接用于答辩展示。

答辩前如需把“今日任务 / 本周周报 / 热力图”刷新到当天，重新运行：

```powershell
cd E:\software
.\.venv\Scripts\python.exe scripts\seed_defense_demo.py
```

脚本只重建 `defense` 账号的数据，不会影响 `demo` 或其他账号。

首次安装依赖：

```powershell
npm install
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

## 演示账号

```text
用户名：demo
密码：demo1234
```

后端启动时会自动建表；空库时写入演示数据。演示账号跨天启动时会自动补齐当天的 5 条任务，避免“今日任务”为空。

## 功能说明

| 模块 | 能力 |
|---|---|
| 登录 / 注册 | 注册即创建考试目标与知识点基础状态；登录状态保存在本地 token，刷新不掉线 |
| 学习总览 | 今日时长、完成率、平均掌握度、连续学习、逾期提醒、今日任务、薄弱点推荐、周学习节奏、今日总结 |
| 今日任务 | 按日期 / 状态 / 科目筛选；新建、编辑、删除、开始 / 暂停、完成（记录正确率、自评、备注）；逾期任务一键顺延 |
| 知识追踪 | 掌握度排序、趋势、练习次数；新增知识点；记录练习；学习记录查看/删除并回滚掌握度 |
| 错题本 | 录入、按状态 / 科目 / 今日到期筛选、标记掌握、删除；AI 分析与复习分离；复习间隔递增 |
| 备考计划 | 阶段时间轴；本周目标自动进度；执行洞察；AI 计划预览/应用（尊重每日时长与当前时间） |
| 备考目标 | 考试日期、院校、专业、目标分数、每日学习时长 |

## 核心业务链路

```text
登录
→ 读取考试目标与今日任务
→ 开始 / 完成任务并写入学习记录
→ 按正确率和自评更新知识点掌握度
→ 重新计算薄弱知识点与任务优先级
→ AI 生成计划说明、错题分析或每日总结
```

任务优先级采用可解释规则：知识点重要度、掌握度、逾期天数和距离考试时间共同决定。AI 负责解释与建议，调度规则负责保证结果可校验。

## 文档

- [文档索引](docs/README.md)
- [PRD](docs/PRD.md)
- [SRS](docs/SRS.md)
- [架构](docs/ARCHITECTURE.md)
- [数据模型](docs/DATA_MODEL.md)
- [API](docs/API.md)
- [测试计划](docs/TEST_PLAN.md)
- [运行手册](docs/RUNBOOK.md)
- [需求追踪矩阵](docs/TRACEABILITY_MATRIX.md)
- [UML/系统图](docs/DIAGRAMS.md)
- [质量报告](docs/QUALITY_REPORT.md)
- [演示脚本](docs/DEMO_SCRIPT.md)
- [安全策略](SECURITY.md)
- [隐私说明](PRIVACY.md)

## 主要接口

```text
POST   /api/auth/register | /api/auth/login       认证
GET    /api/auth/me
GET    /api/goals/current | PUT /api/goals/current 备考目标
GET    /api/subjects | POST /api/subjects         科目 / 自定义科目
GET    /api/tasks?date=YYYY-MM-DD                 当日任务
POST   /api/tasks | PATCH/DELETE /api/tasks/{id}  任务管理（日期/时间冲突校验）
GET    /api/tasks/overdue | POST /api/tasks/carry-over 逾期任务 / 顺延
POST   /api/tasks/{id}/start | /complete          开始 / 完成
GET    /api/knowledge | POST /api/knowledge       知识点掌握度 / 新增知识点
POST   /api/knowledge/{id}/practice               练习记录
GET    /api/records | DELETE /api/records/{id}    学习记录 / 删除并回滚
GET    /api/wrong-questions                       错题列表（含 due 标记）
POST   /api/wrong-questions | PATCH/DELETE ...    错题管理
POST   /api/wrong-questions/{id}/analyze          AI 错题分析（不计入复习次数）
POST   /api/wrong-questions/{id}/review           完成一次复习（间隔递增）
GET    /api/dashboard                             总览聚合（含逾期数与 AI 模式）
GET    /api/plan                                  计划、阶段、周目标与洞察
POST   /api/plan/goals | PATCH/DELETE ...         周目标管理（自动进度）
POST   /api/ai/plan?apply=false|true              AI 计划预览 / 应用
POST   /api/ai/summary                            每日总结
GET    /api/export                                导出个人数据（JSON）
```

## 数据库迁移

```powershell
cd backend
..\.venv\Scripts\alembic.exe upgrade head
```

SQLite 开发库会在启动时自动补列；生产环境请使用 Alembic + PostgreSQL。

## 运行测试

```powershell
cd backend
..\.venv\Scripts\python.exe -m pytest
```

当前覆盖 43 个用例：登录注册、目标与知识点初始化、仪表盘、任务完成与掌握度更新、任务计时、批量操作、练习记录、AI 计划预览/应用、每日时长上限、错题分析与复习间隔、错题编辑、计划阶段与周目标、周目标自动进度、逾期顺延、学习记录回滚、自定义科目/知识点、账户设置、数据导出、日期/时间冲突校验。覆盖率门禁 85%，当前约 89%。

## 环境变量

复制 `backend/.env.example` 为 `backend/.env`，至少修改 `SECRET_KEY`（建议 32 个字符以上）。

```text
APP_TIMEZONE=Asia/Shanghai      # 服务器“今天”与每日边界按该时区计算
AI_PROVIDER=local              # local 使用可解释规则，openai 调用兼容接口
OPENAI_API_KEY=                # 不要提交到 Git
OPENAI_BASE_URL=https://api.openai.com/v1
OPENAI_MODEL=gpt-4o-mini
# 千问兼容模式示例：
# OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
# OPENAI_MODEL=qwen3.8-max-0902
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173
SEED_DEMO=true
```

默认数据库位置为 `backend/data/app.db`，不需要额外配置。

生产环境请务必设置随机 `SECRET_KEY` 并把 `SEED_DEMO` 改为 `false`，否则会保留公开的演示账号。

如果 AI 接口调用失败，后端会自动回退到本地规则，不影响任务规划和学习记录。



