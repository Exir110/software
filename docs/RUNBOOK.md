# 运行手册（Runbook）

## 1. 本地开发

### 终端 1：后端

```powershell
cd E:\software
.\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --reload --port 8000
```

### 终端 2：前端

```powershell
cd E:\software
npm run dev
```

地址：

- 前端：http://localhost:5173
- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

演示账号：`demo / demo1234`

## 2. Docker Compose

```powershell
docker compose up --build
```

服务：

- web: http://localhost:8080
- api: http://localhost:8000
- db: localhost:5432

## 3. 环境变量

```text
SECRET_KEY=随机 32+ 字符
APP_TIMEZONE=Asia/Shanghai
DATABASE_URL=postgresql+psycopg://yantu:yantu@db:5432/yantu
CORS_ORIGINS=http://localhost:5173,http://127.0.0.1:5173
AI_PROVIDER=local|openai
OPENAI_API_KEY=
OPENAI_BASE_URL=
OPENAI_MODEL=
SEED_DEMO=true|false
```

生产要求：

- `SECRET_KEY` 随机且不入库
- `SEED_DEMO=false`
- 使用 Postgres
- HTTPS
- 每日备份

## 4. 数据库迁移

```powershell
cd backend
..\.venv\Scripts\alembic upgrade head
```

回滚：

```powershell
..\.venv\Scripts\alembic downgrade -1
```

## 5. 备份与恢复

### SQLite（开发）

```powershell
.\scripts\backup.ps1
```

### PostgreSQL（生产）

```bash
pg_dump -Fc "$DATABASE_URL" > backup.dump
pg_restore -d "$DATABASE_URL" --clean backup.dump
```

恢复演练每季度一次，记录 RTO/RPO。

## 6. 发布

1. CI 全绿
2. 迁移演练（staging）
3. 备份
4. 部署
5. 冒烟测试
6. 观察 30 分钟错误率/P95
7. 异常回滚

回滚：

```bash
docker compose down
git checkout <previous-tag>
docker compose up --build -d
```

## 7. 常见故障

| 现象 | 排查 |
|---|---|
| 前端登录 ECONNREFUSED 8000 | 后端未启动/端口占用 |
| 401 循环 | SECRET_KEY 变更导致旧 token 失效，重新登录 |
| 409 时间冲突 | 查看同日任务时间 |
| AI 一直本地规则 | `AI_PROVIDER`/`OPENAI_API_KEY` 未配置 |
| 页面空白 | 查看浏览器 console、`/api/health` |
| 数据库锁 | SQLite 并发写；切 Postgres |
| 迁移失败 | 备份后 `alembic current`，检查版本链 |

## 8. 压测

```powershell
.\scripts\loadtest.py --requests 100 --concurrency 10
# 或
.\scripts\loadtest.py --requests 100 --concurrency 10 --base-url http://127.0.0.1:8000
```

目标：非 AI API P95 < 300ms，错误率 < 0.5%。

## 9. 监控指标

- 请求量、5xx 比例、P95
- DB 连接数/慢查询
- AI 调用耗时/失败率
- 备份成功/失败
- 磁盘/内存


