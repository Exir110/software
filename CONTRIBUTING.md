# 贡献指南

## 分支

- `feat/<topic>`：新功能
- `fix/<topic>`：修复
- `docs/<topic>`：文档
- 分支生命周期尽量短，合并后删除

## 提交

使用 Conventional Commits：

```text
feat: add private knowledge base
fix: prevent task time conflict
docs: add traceability matrix
test: cover weekly goal progress
chore: update dependencies
```

## 开发流程

1. 在 Issue 中写清用户故事与验收标准
2. 先写/更新测试，再实现
3. 本地运行 `.\scripts\test.ps1`
4. 提交 PR，填写模板
5. CI 全绿 + 至少 1 次 review
6. 合并后更新 CHANGELOG

## 质量要求

- 后端测试覆盖率 ≥ 85%
- 前端 typecheck/build 通过
- 数据库变更必须带迁移
- 新页面必须有加载/空/错误/成功四态
- 不允许提交密钥、`.env`、数据库文件
