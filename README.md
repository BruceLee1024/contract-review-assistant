# 国企工程合同 AI 审查工具 MVP

这是一个“可控 RAG 审查系统”的本地 MVP，面向国企工程合同审查场景。当前版本实现：

- FastAPI 后端审查流水线：创建任务、上传文件、解析、结构化抽取、规则审查、报告生成。
- React/Vite 前端工作台：任务创建、上传材料状态、合同原文、风险清单、创效机会、知识库、规则库、报告预览。
- 本地知识库与规则引擎：内置法规/制度/范本/创效规则片段，支持可替换的混合检索接口。
- 测试覆盖：后端核心管线、API 工作流、前端主界面区域。

## 启动

后端：

```bash
python3 -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

前端：

```bash
cd frontend
npm run dev
```

浏览器访问前端提示的 Vite 地址。默认前端会调用 `http://127.0.0.1:8000`。

## 验证

```bash
python3 -m pytest backend/tests
cd frontend && npm test && npm run build
```

后端测试会在系统临时目录中创建独立的 SQLite 数据库和上传目录，不会读取或清理开发数据。测试环境使用：

- `CONTRACT_REVIEW_ENV=test`
- `CONTRACT_REVIEW_DATA_DIR=<pytest 会话临时目录>`

测试环境缺少独立数据目录，或仍指向默认 `data/` 时，应用会立即报错并停止。`PersistentStore.reset()` 仅允许显式启用的非默认测试存储调用。

捕获当前规则行为与局部性能基线：

```bash
python3 backend/scripts/capture_rule_baseline.py --iterations 30
```

该脚本使用独立临时存储，不会修改默认开发数据。

## 数据存储

- 默认数据库：`data/review.db`。
- 默认上传目录：`data/uploads/`。
- 审查任务、文档元数据、分块、字段、发现、报告、规则和审计日志使用 SQLite 持久化。
- 开发环境可通过 `CONTRACT_REVIEW_DATA_DIR` 指定另一数据目录；未指定时保持上述默认路径。

## 当前边界

- 当前存储是 SQLite + 本地上传文件，适合单机 MVP；后续企业版需要迁移到支持并发、权限隔离和复杂统计的持久化方案。
- 当前文档支持 TXT/PDF/DOCX/XLSX，不支持扫描件 OCR。
- 当前字段抽取主要使用正则，知识检索使用词项重叠和元数据过滤，风险解释由规则模板生成；尚未接入真实 LLM、向量检索或 reranker。
- 当前报告下载为文本快照，后续可接 Word/PDF 导出。

更完整的能力、验证结果和已知缺口见 `docs/baseline/current-capabilities.md`。
