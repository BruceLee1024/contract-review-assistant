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

## 当前边界

- 当前存储是内存版，接口边界按后续 PostgreSQL/OpenSearch 替换设计。
- 当前文档支持 TXT/PDF/DOCX/XLSX，不支持扫描件 OCR。
- 当前 AI 解释由规则模板生成，已预留模型服务抽象入口，后续可接云端或私有化模型。
- 当前报告下载为文本快照，后续可接 Word/PDF 导出。
