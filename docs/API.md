# API 设计

## 1. 基础约定

- Base URL：`/api`（兼容），新版本目标 `/api/v1`
- 认证：`Authorization: Bearer <JWT>`
- 响应：JSON，UTF-8
- 时间：ISO 8601；日期 `YYYY-MM-DD`
- 时区：服务端 `APP_TIMEZONE`（默认 Asia/Shanghai）

## 2. 错误结构

```json
{
  "detail": "与任务「xxx」时间冲突",
  "code": "TASK_TIME_CONFLICT",
  "request_id": "b7c1..."
}
```

前端 `ApiError` 读取 `detail`；`request_id` 用于日志排查。

常见错误码：

| HTTP | code | 含义 |
|---|---|---|
| 400 | VALIDATION_ERROR | 参数/业务校验失败 |
| 401 | UNAUTHORIZED | 未登录/token 失效 |
| 403 | FORBIDDEN | 无权限 |
| 404 | NOT_FOUND | 资源不存在 |
| 409 | CONFLICT | 冲突（时间/同名） |
| 429 | RATE_LIMITED | 限流 |
| 500 | INTERNAL_ERROR | 服务端异常 |

## 3. 认证

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/auth/register` | 注册并返回 token |
| POST | `/api/auth/login` | 登录（10 次/分钟限流） |
| GET | `/api/auth/me` | 当前用户 |

## 4. 目标与科目

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/goals/current` | 当前目标 |
| PUT | `/api/goals/current` | 保存目标（exam_date ≥ 今天） |
| GET | `/api/subjects` | 科目列表 |
| POST | `/api/subjects` | 新增自定义科目 |

## 5. 任务

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/tasks?date=YYYY-MM-DD` | 当日任务 |
| GET | `/api/tasks/overdue` | 逾期任务 |
| POST | `/api/tasks` | 新建（日期/冲突校验） |
| POST | `/api/tasks/carry-over` | 顺延逾期到今天 |
| PATCH | `/api/tasks/{id}` | 编辑/暂停/重置 |
| DELETE | `/api/tasks/{id}` | 删除 |
| POST | `/api/tasks/{id}/start` | 开始 |
| POST | `/api/tasks/{id}/complete` | 完成并写记录 |

## 6. 知识

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/knowledge` | 当前用户独立知识点 |
| POST | `/api/knowledge` | 新建个人知识点 |
| POST | `/api/knowledge/import-templates` | 导入默认知识点模板 |
| PATCH | `/api/knowledge/{id}` | 编辑自己的私有知识点 |
| DELETE | `/api/knowledge/{id}` | 删除自己的私有知识点（未引用时） |
| POST | `/api/knowledge/{id}/practice` | 记录练习 |
| GET | `/api/records` | 学习记录 |
| DELETE | `/api/records/{id}` | 删除并回滚 |

## 7. 错题

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/wrong-questions` | 列表（含 due） |
| POST | `/api/wrong-questions` | 录入 |
| PATCH | `/api/wrong-questions/{id}` | 状态/错误类型 |
| POST | `/api/wrong-questions/{id}/analyze` | AI 分析（不计复习） |
| POST | `/api/wrong-questions/{id}/review` | 完成复习（间隔递增） |
| DELETE | `/api/wrong-questions/{id}` | 删除 |

## 8. 计划

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/plan` | 阶段、周目标、洞察 |
| POST | `/api/plan/goals` | 新建周目标 |
| PATCH | `/api/plan/goals/{id}` | 更新周目标 |
| DELETE | `/api/plan/goals/{id}` | 删除周目标 |

## 9. 学习节奏与复盘

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/focus/sessions` | 记录一次番茄专注（同时写学习记录，休息不计时长） |
| GET | `/api/focus/sessions?date=YYYY-MM-DD` | 某日番茄记录 |
| GET | `/api/focus/stats` | 今日/本周/累计番茄与专注分钟 |
| GET | `/api/stats/calendar?month=YYYY-MM` | 月历：学习分钟、完成任务、番茄、2h/4h 徽章 |
| GET | `/api/stats/weekly-report?week_start=YYYY-MM-DD` | 周报：每日时长、完成率、番茄、薄弱点、到期错题 |
| GET | `/api/stats/heatmap?days=365` | 学习热力图（30–730 天） |
| GET | `/api/stats/achievements` | 累计时长与 10/50/100/300/500h 成就 |
| GET | `/api/review/queue` | 复习队列：到期错题、薄弱知识点、逾期任务 |

## 10. AI

| 方法 | 路径 | 说明 |
|---|---|---|
| POST | `/api/ai/plan?apply=false` | 计划预览 |
| POST | `/api/ai/plan?apply=true` | 应用计划 |
| POST | `/api/ai/summary` | 每日总结 |

## 11. 系统

| 方法 | 路径 | 说明 |
|---|---|---|
| GET | `/api/health` | 健康检查（含 DB） |
| GET | `/api/metrics` | 基础指标（后续接 Prometheus） |
| GET | `/api/export` | 导出个人数据（JSON 附件） |

## 12. 分页与幂等

- 列表接口支持 `limit`，后续引入 cursor。
- 完成/复习等写接口建议支持 `Idempotency-Key`。
- 所有响应带 `X-Request-ID`。
