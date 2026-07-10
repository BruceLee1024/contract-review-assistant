# RAG 召回评测与参数实验系统实施方案

> **实施说明：** 本文是设计与实施计划，不包含业务代码。进入开发阶段后，应使用 `superpowers:test-driven-development`，按任务逐项实现并在每个里程碑验收。

**目标：** 为合同审查助手建立可审计、可复现、能定位问题层级的 RAG 离线评测系统，并形成可以持续扩充的专家金标集和参数实验闭环。

**架构：** 评测系统分为语料快照、Golden Set、双人标注、检索运行、指标计算、参数实验、回归门禁七个边界。评测真源使用项目内结构化金标与确定性指标；Ragas/Phoenix 仅作为后续生成质量与链路观测补充，不作为召回率真源。

**技术栈：** FastAPI、Pydantic、SQLite（MVP）/ PostgreSQL（产品化）、React + TypeScript、`ir-measures`、JSONL/TREC qrels、pytest；生产检索阶段接 OpenSearch Rank Eval 与 Hybrid Search。

---

## 1. 现状结论

当前 `HybridKnowledgeIndex` 是词项重叠评分的本地替代实现，并非真实 BM25、向量检索和重排。当前知识源仅 7 条，现有测试只覆盖单条正向命中，数据库也只有一个演示合同。因此第一阶段不能直接调 Top-K 或向量权重，必须先建立评测基础设施和金标数据。

当前链路包含五类不同问题，必须分别测量：

1. 文档解析是否保留了正确文本、页码、表格和条款结构。
2. 切块是否生成了可检索、可引用的稳定知识单元。
3. 检索器是否召回了正确依据并完成合理排序。
4. 字段抽取和规则引擎是否识别了正确风险事实。
5. 最终 finding 是否绑定了正确合同证据与知识依据。

若只统计最终 finding 的命中率，无法区分解析漏失、检索漏召回和规则漏判。

## 2. 技术路线调研与决策

### 2.1 方案比较

| 方案 | 优点 | 局限 | 决策 |
|---|---|---|---|
| 项目内 Golden Set + `ir-measures` | 指标确定、可审计、支持分级相关性和逐查询诊断，不依赖 LLM | 需要自行建设数据模型、标注流程和页面 | 作为第一阶段主方案 |
| OpenSearch Rank Eval | 与未来生产索引和真实查询 DSL 一致，可直接使用 relevance ratings | 当前还未接 OpenSearch，不能用于现有本地索引 | 生产混合检索落地时接入 |
| Ragas | 适合评估回答正确性、上下文相关性、实验管理 | 许多指标依赖 LLM，存在成本、波动和解释性问题 | 第二阶段评估生成质量，不作为检索召回真源 |
| Phoenix | 数据集、实验、trace 和失败样本分析能力完整 | 引入额外服务和观测体系，当前 MVP 偏重 | 第三阶段用于生产观测和实验可视化 |
| Label Studio | 快速搭建通用文本标注任务，支持结构化导入导出 | 合同页码、条款、规则、知识版本和争议裁决仍需大量定制 | 可用于一次性冷启动；长期采用项目内标注台 |
| 只用 pytest 样例 | 接入快，适合固定回归 | 无法支持专家标注、数据切片、实验比较和统计报告 | 只承担发布门禁，不承担数据管理 |

### 2.2 最终选择

采用“领域金标为核心、标准 IR 指标为计算层、现有工作台为标注入口、OpenSearch 为后续生产检索”的渐进路线：

- 真源：不可变的语料快照、评测集版本和人工裁决标签。
- 指标：Recall@K、Hit@K、Precision@K、MRR、nDCG、无答案误召回率及领域指标。
- 实验：每次运行保存 Git commit、数据集版本、语料快照、配置哈希和逐案例结果。
- 展示：先在现有 React 工作台增加“评测中心”，不额外部署重型平台。
- 扩展：接入真实 OpenSearch 后，将同一份 qrels 同步到 Rank Eval；引入 LLM 生成后再接 Ragas/Phoenix。

## 3. 目标架构

```mermaid
flowchart LR
    A["知识文档与合同样本"] --> B["解析和稳定切块"]
    B --> C["语料快照 CorpusSnapshot"]
    C --> D["专家标注 Golden Set"]
    D --> E["冻结 DatasetVersion"]
    C --> F["Retriever Adapter"]
    E --> G["Evaluation Runner"]
    F --> G
    G --> H["确定性指标与切片分析"]
    H --> I["参数实验比较"]
    I --> J["验证集选型"]
    J --> K["锁定测试集发布门禁"]
    K --> L["生产反馈回流候选池"]
    L --> D
```

评测运行不得直接读取“当前最新知识库”，而必须读取指定 `corpus_snapshot_id`。同样的评测集和参数配置应得到相同排序结果；涉及 embedding 或 reranker 时还必须固定模型名称、版本、模型文件校验值和推理参数。

## 4. Golden Set 设计

### 4.1 三套互相独立的数据集

#### A. 知识依据检索集

验证规则查询是否召回正确法规、制度、范本、历史意见或创效依据。

评测单元是：`query_case -> relevant knowledge chunks`。

#### B. 合同证据定位集

验证解析、切块和合同原文检索是否能定位风险事实，包括页码、条款号、表格单元和跨页文本。

评测单元是：`evidence_case -> relevant contract chunks / source spans`。

#### C. 最终审查发现集

验证合同中应触发和不应触发的规则，以及 finding 是否绑定正确证据和依据。

评测单元是：`contract + rule + risk fact -> expected finding`。

三套数据不得混成一张问题答案表。A 负责知识召回，B 负责原文证据，C 负责业务结果。

### 4.2 相关性等级

采用四级标签：

- `3 必要依据`：缺少该条文会造成风险判断依据不完整或错误。
- `2 有效支持`：能够直接支持判断，但不是唯一或最高效力依据。
- `1 主题相关`：主题相近，但不足以支持当前结论。
- `0 不相关/不适用`：内容无关，或因合同类型、立场、地域、日期、效力状态不适用。

二值 Recall 以 `grade >= 2` 为相关；nDCG 使用完整 0～3 等级。`no_answer=true` 只有在冻结语料中不存在任何 `grade >= 2` 的依据时才能成立。

### 4.3 评测案例字段

每条案例至少包含：

- `case_id`：稳定且不可复用。
- `dataset_id`、`dataset_version`、`split`。
- `case_type`：knowledge、contract_evidence、finding。
- `query_text`、`query_variant_type`。
- `contract_type`、`review_stance`、`jurisdiction`、`as_of_date`。
- `rule_id`、`risk_type`、`severity_weight`。
- `difficulty`：easy、paraphrase、multi_condition、cross_document、table、no_answer。
- `expected_chunk_ids` 与 relevance grade。
- `forbidden_chunk_ids`：过期、冲突或明显误导的依据。
- `expected_source_span`：页码、条款号、字符范围或表格坐标。
- `annotation_status`、`adjudication_status`、`guideline_version`。
- `provenance`：真实项目、历史复核、专家构造或对抗样本。

### 4.4 首版样本规模

试点版本 `golden-v0.1`：

- 20 份公开范本结构衍生的原创构造合同：施工总承包 8 份、专业分包 6 份、材料设备采购 6 份。
- 合同覆盖 TXT/DOCX/PDF、表格条款、跨页条款、非标准编号和图像型 PDF。
- 知识依据检索案例 70 条。
- 合同证据定位案例 70 条。
- 最终 finding 案例 60 条，其中正例 40 条、明确不触发 20 条。
- 无答案案例占知识检索集的 15%～20%。
- 困难负样本覆盖过期法规、相似范本、错误合同类型、错误立场、同词异义和数值相近条款。

扩展版本 `golden-v0.2` 增加到 30 份合同、知识依据 180 条、合同证据 200 条、finding 150 条。`golden-v0.1` 冻结后保持只读，不通过原地扩容覆盖。

成熟版本 `golden-v1.0` 扩展到 80～120 份合同、600～1000 个评测案例。

### 4.5 数据划分

- `dev 60%`：允许查看逐案例结果，用于开发和问题诊断。
- `validation 20%`：用于选择参数，禁止直接针对单个案例修补查询。
- `test 20%`：锁定，仅在候选版本发布前执行。

划分按项目或合同家族进行，而不是按行随机拆分。同一范本、同一项目合同版本和人工改写样本必须位于同一 split，防止泄漏。

## 5. 标注与裁决流程

### 5.1 角色

- 标注员 A：工程商务/合同审查人员。
- 标注员 B：法务、合规或另一名资深合同审查人员。
- 裁决员：对争议样本作最终决定，不参与该样本首轮标注。
- 数据管理员：只负责脱敏、版本冻结和权限，不修改专业结论。

### 5.2 流程

1. 数据管理员创建语料快照和未标注案例。
2. 两名标注员独立、盲标，不显示对方结果和当前检索排名。
3. 系统自动比较 grade、证据范围、适用日期和 no-answer 判断。
4. 一致案例进入待冻结状态。
5. 不一致案例进入裁决队列，保留两份原始意见和裁决理由。
6. 计算二值 Cohen's kappa、分级 weighted kappa 和证据跨度重叠度。
7. kappa 低于 0.75 时，不冻结数据集；先修订指南并抽样重标。
8. 冻结后生成只读 `DatasetVersion`、JSONL、qrels 和校验值。

### 5.3 标注界面要求

- 左侧显示查询、规则、合同类型、审查立场、适用日期。
- 中间显示候选知识条文或合同原文，可按页码/条款定位。
- 右侧选择 0～3 相关性、适用性、证据范围和理由。
- 支持主动搜索冻结语料，避免只标注系统当前返回的候选。
- 明确显示知识来源、版本、效力状态和发布日期。
- 支持“语料中无答案”，但提交前要求填写检索说明。
- 标注记录只追加，不允许覆盖历史版本。

## 6. 数据模型与持久化

### 6.1 新增实体

- `CorpusSnapshot`：一次不可变语料快照及校验值。
- `CorpusChunkSnapshot`：快照中的知识片段、来源元数据和内容哈希。
- `EvaluationDataset`：评测集名称、用途和所有者。
- `DatasetVersion`：冻结版本、split 策略、语料快照和指南版本。
- `EvaluationCase`：查询、业务维度、难度和预期类型。
- `RelevanceJudgment`：case、chunk、grade、适用性和裁决状态。
- `Annotation`：标注员原始提交，不被裁决结果覆盖。
- `RetrieverConfig`：检索参数、模型版本及配置哈希。
- `EvaluationRun`：代码版本、数据版本、语料版本、运行状态和耗时。
- `RetrievedItem`：逐案例排名、分数、检索通道和过滤原因。
- `MetricResult`：全局、按 slice 和按 case 的指标。
- `FindingGold`：规则是否触发、标准风险事实、证据和依据。

### 6.2 存储原则

- MVP 继续使用 SQLite，但评测表与业务表逻辑分离。
- 原始合同和知识文件不复制到评测表，只保存稳定引用和内容哈希。
- 冻结版本不可更新；修订必须创建新版本。
- 删除知识源不能破坏历史快照。
- 数据集导出采用 JSONL；排序评测同时导出 TREC qrels/run 格式。
- 每次运行保存 `git_commit + config_hash + dataset_version + corpus_hash`。

## 7. 指标体系

### 7.1 知识检索指标

- `Recall@5/10/20/50`。
- `Hit@1/3/5/10/20`。
- `Precision@5/10`。
- `MRR@10`。
- `nDCG@5/10/20`。
- `Judged@K`：候选中已有人工判定的覆盖率。
- `ForbiddenHit@K`：过期、冲突或不适用依据进入 Top-K 的比例。
- `NoAnswerFalsePositiveRate`。
- `P50/P95 latency`。

### 7.2 解析与证据指标

- 页文本提取成功率。
- 条款编号识别率。
- 金标证据字符覆盖率。
- 表格单元保留率。
- 跨页条款合并正确率。
- `Evidence Hit@K`。
- 页码、条款号完全匹配率及宽松匹配率。

### 7.3 最终审查指标

- Finding Precision、Recall、F1。
- 红色/橙色风险加权 Recall。
- 规则误触发率。
- 正确合同证据绑定率。
- 正确知识依据绑定率。
- 找对风险但引用错误的比例。
- 应拒答/应人工复核时的安全转交率。

### 7.4 必须提供的切片

所有核心指标按以下维度拆分，禁止只看总平均：

- 合同类型。
- 审查立场。
- 规则/风险类型。
- 知识类别。
- 文件格式和解析难度。
- easy/paraphrase/multi-condition/no-answer。
- 表格、跨页、非标准编号。
- 风险严重程度。

## 8. 参数实验设计

### 8.1 当前本地基线

先把现有词项重叠检索注册为 `lexical-overlap-v1`，作为可复现基线。基线不以“通过验收”为目标，只用于证明评测框架能发现当前的零召回、噪声和过滤问题。

### 8.2 真实 Hybrid RAG 候选参数

进入 OpenSearch 阶段后评估：

- 知识切块：条款级、条款+父标题、条款+相邻片段。
- 词法候选数：20、50、100。
- 向量候选数：20、50、100。
- 融合：RRF；或 min-max/z-score 后加权。
- BM25/向量权重：0.3/0.7、0.5/0.5、0.7/0.3。
- RRF rank constant：10、20、60。
- rerank 输入深度：10、20、50。
- 最终 Top-K：5、10、20。
- score/min-score：只在 validation 上选择。
- 元数据过滤：合同类型、立场、知识类别、有效日期、地域和版本状态。
- 查询策略：原始规则查询、同义词扩展、简称展开、数值标准化。

### 8.3 实验顺序

禁止一次性做全参数笛卡尔积，按以下顺序隔离变量：

1. 固定切块，比较纯 BM25、纯向量、Hybrid。
2. 固定检索器，比较切块策略。
3. 固定候选生成，比较融合权重或 RRF 参数。
4. 固定融合，比较 reranker 和深度。
5. 最后选择 Top-K、阈值和无答案判定。
6. 在 validation 选出最多 2 个候选配置。
7. 只对候选配置运行 locked test。

每次实验必须输出总体差异、逐 slice 差异、退化案例清单和 95% bootstrap 置信区间。高风险 Recall 下降时，即使总 nDCG 提升也不得自动晋级。

## 9. API 设计

新增 `/evaluation` 管理域，避免继续扩张 `main.py`：

- `POST /evaluation/corpus-snapshots`：创建冻结语料快照。
- `GET /evaluation/corpus-snapshots/{id}`：查看快照及校验信息。
- `POST /evaluation/datasets`：创建评测集。
- `POST /evaluation/datasets/{id}/cases:import`：导入候选案例。
- `GET /evaluation/datasets/{id}/cases`：按 split、规则、状态筛选。
- `POST /evaluation/cases/{id}/annotations`：提交独立标注。
- `POST /evaluation/cases/{id}/adjudication`：提交裁决。
- `POST /evaluation/datasets/{id}/versions:freeze`：冻结版本。
- `POST /evaluation/runs`：创建基线或参数实验运行。
- `GET /evaluation/runs/{id}`：查看状态、配置和指标。
- `GET /evaluation/runs/{id}/failures`：查看漏召回、误召回和过滤错误。
- `GET /evaluation/runs:compare`：比较两个运行。
- `GET /evaluation/datasets/{version}/export`：导出 JSONL/qrels。

所有写接口记录操作者、时间、前后状态和原因。冻结、裁决和测试集运行需要单独权限。

## 10. 页面设计

在现有工作台新增“评测中心”，包含五个页面：

1. **数据集总览**：版本、语料快照、规模、split、标注进度和一致性。
2. **专家标注台**：查询、候选依据、主动搜索、相关性和适用性标注。
3. **争议裁决台**：并排显示 A/B 意见、证据和裁决记录。
4. **实验运行页**：选择数据版本和参数配置，查看运行状态。
5. **结果对比页**：指标变化、切片退化、失败案例和发布门禁。

结果页默认先显示高风险 Recall、ForbiddenHit 和 no-answer 误召回，再显示整体 nDCG，避免只追求平均排序分数。

## 11. 文件级实施边界

### 后端拟新增

- `backend/app/evaluation/models.py`：评测领域模型。
- `backend/app/evaluation/repository.py`：数据集、标注、运行持久化。
- `backend/app/evaluation/snapshots.py`：语料冻结与内容哈希。
- `backend/app/evaluation/annotation.py`：一致性检查与裁决状态机。
- `backend/app/evaluation/metrics.py`：标准 IR 和领域指标。
- `backend/app/evaluation/runner.py`：运行编排、失败恢复和结果保存。
- `backend/app/evaluation/slices.py`：合同类型、规则、难度切片。
- `backend/app/evaluation/exporters.py`：JSONL、qrels、run 导入导出。
- `backend/app/evaluation/api.py`：评测 API 路由。
- `backend/app/retrieval/protocol.py`：统一 Retriever 输入输出协议。
- `backend/app/retrieval/local_overlap.py`：封装当前本地基线。
- `backend/app/retrieval/opensearch.py`：后续生产检索适配器。

### 后端拟修改

- `backend/app/main.py`：仅注册 evaluation router，不放评测业务逻辑。
- `backend/app/models.py`：保持业务模型；不继续堆叠评测模型。
- `backend/app/services/knowledge.py`：逐步迁移为 Retriever adapter 调用方。
- `backend/app/store.py`：只做数据库迁移入口，知识源增加稳定版本/哈希。
- `pyproject.toml`：增加 `ir-measures` 和评测开发依赖。

### 前端拟新增

- `frontend/src/evaluation/types.ts`。
- `frontend/src/evaluation/api.ts`。
- `frontend/src/evaluation/DatasetOverview.tsx`。
- `frontend/src/evaluation/AnnotationWorkbench.tsx`。
- `frontend/src/evaluation/AdjudicationQueue.tsx`。
- `frontend/src/evaluation/ExperimentRun.tsx`。
- `frontend/src/evaluation/RunComparison.tsx`。

### 测试拟新增

- `backend/tests/evaluation/test_snapshots.py`。
- `backend/tests/evaluation/test_annotations.py`。
- `backend/tests/evaluation/test_metrics.py`。
- `backend/tests/evaluation/test_runner.py`。
- `backend/tests/evaluation/test_api.py`。
- `backend/tests/retrieval/test_local_baseline.py`。
- `backend/tests/retrieval/test_metadata_filters.py`。
- `frontend/src/evaluation/*.test.tsx`。

## 12. 分阶段实施任务

### 阶段 0：冻结定义与标注指南

- [ ] 确认三套评测集边界和 0～3 相关性定义。
- [ ] 确认首批规则 taxonomy、知识类别、合同类型和审查立场枚举。
- [ ] 完成脱敏、标注、争议裁决和数据使用规范。
- [ ] 选定 20 份 `golden-v0.1` 构造合同和第一版知识语料。
- [ ] 产出 20 条校准样本，由全体标注人员共同讨论。

**退出条件：** 20 条校准样本的标签定义无悬而未决项，指南版本定为 `guideline-v0.1`。

### 阶段 1：评测数据底座

- [ ] 建立语料快照、数据集、案例、标注、裁决和版本模型。
- [ ] 建立数据库迁移和不可变约束。
- [ ] 实现 JSONL/qrels 导入导出协议。
- [ ] 验证同一快照重复生成哈希一致。
- [ ] 验证冻结版本不能被修改。

**退出条件：** 能导入 20 条校准样本、双人标注、裁决并冻结 `golden-v0.0`。

### 阶段 2：基线检索与指标计算

- [ ] 定义统一 Retriever 协议和检索 trace 字段。
- [ ] 封装当前词项重叠检索为正式 baseline adapter。
- [ ] 实现标准指标、领域指标和逐 slice 结果。
- [ ] 保存逐查询排名、分数、过滤条件和耗时。
- [ ] 生成零召回、ForbiddenHit、无答案误召回失败清单。

**退出条件：** 同一配置重复运行结果一致，人工抽算的 10 个案例与系统指标完全一致。

### 阶段 3：专家标注和裁决工作台

- [ ] 实现数据集进度与分配页面。
- [ ] 实现盲标、主动搜索和证据范围标注。
- [ ] 实现争议队列和裁决记录。
- [ ] 实现 kappa、重叠度和指南版本报告。
- [ ] 完成权限和审计日志。

**退出条件：** 两名专家可以完成 50 条样本的独立标注，裁决后冻结版本，历史意见完整保留。

### 阶段 4：完成 `golden-v0.2`

- [ ] 在已冻结 `golden-v0.1` 基础上新增合同和案例，形成独立的 `golden-v0.2`。
- [ ] 扩充到 30 份合同和知识 180、证据 200、finding 150 的计划规模。
- [ ] 检查各合同类型、规则、难度和格式覆盖率。
- [ ] 补足无答案和困难负样本。
- [ ] 处理低一致性标签并修订指南。
- [ ] 按合同家族完成 dev/validation/test 划分。

**退出条件：** weighted kappa 不低于 0.75；每个核心规则都有正例、负例和困难样本；test split 锁定。

### 阶段 5：真实 Hybrid RAG 与参数实验

- [ ] 将冻结知识片段写入 OpenSearch 测试索引。
- [ ] 实现 BM25、向量、Hybrid 和 rerank 配置。
- [ ] 验证所有元数据过滤在候选生成前生效。
- [ ] 按既定顺序运行参数实验，不做无约束全排列。
- [ ] 使用 validation 选择最多两个候选。
- [ ] 将 qrels 同步到 OpenSearch Rank Eval 交叉验证。

**退出条件：** 候选配置在 validation 达标，且没有高风险切片退化。

### 阶段 6：发布门禁与生产反馈

- [ ] 运行 locked test 并生成签名报告。
- [ ] 把核心指标加入 CI 回归门禁。
- [ ] 高风险 Recall 或 ForbiddenHit 退化时阻止发布。
- [ ] 将人工驳回、修改依据和漏报记录进入候选池。
- [ ] 新反馈必须经过双标和裁决后才能进入下一版本 Golden Set。

**退出条件：** 每次检索、切块、embedding、reranker 或知识版本变更都能自动生成可比较评测报告。

## 13. 首版验收门槛

首版门槛作为产品目标，需在 `golden-v0.1` 冻结后由负责人最终确认：

- 红色/橙色核心依据 `Recall@20 >= 0.98`。
- 全部知识依据 `Recall@20 >= 0.95`。
- `nDCG@10 >= 0.85`。
- `Precision@5 >= 0.70`。
- `ForbiddenHit@10 <= 0.01`。
- 无答案误召回率 `<= 0.05`。
- 高风险 finding Recall `>= 0.95`。
- 合同证据定位正确率 `>= 0.95`。
- 知识依据绑定正确率 `>= 0.95`。
- P95 检索耗时在本地测试环境 `<= 800ms`，生产门槛另行按部署规格校准。

若 test 未达标，不允许通过修改 locked test 标签来适配结果；只能修改系统或在有明确专业证据时创建新的数据集版本并保留变更说明。

## 14. 风险与控制措施

| 风险 | 控制措施 |
|---|---|
| 评测集太小导致指标虚高 | 按合同家族切分，持续加入生产失败样本和困难负样本 |
| 只标系统返回结果导致漏标 | 标注台允许主动搜索；候选池由多路检索和专家搜索联合构成 |
| 法规版本冲突 | 每个 case 固定 as-of date；chunk 保留效力区间和版本 |
| LLM 自动生成样本污染金标 | 自动生成只能进入候选池，必须双人标注后才能进入 Golden Set |
| 标注尺度不一致 | 校准样本、书面指南、双盲标、weighted kappa 和裁决机制 |
| 为测试集定向调参 | test 锁定，参数只在 dev/validation 选择 |
| 平均指标掩盖重大漏报 | 设置高风险加权 Recall 和逐规则硬门禁 |
| 评测平台过重 | 第一阶段只实现确定性核心，Ragas/Phoenix 后置 |

## 15. 推荐排期与人员投入

在 1 名后端、1 名前端、2 名兼职领域专家条件下：

- 第 1 周：阶段 0，标注规范、样本选择和校准。
- 第 2～3 周：阶段 1～2，数据底座、baseline、指标与实验记录。
- 第 3～4 周：阶段 3，标注和裁决工作台。
- 第 4～6 周：阶段 4，完成 30 份合同的独立版本 `golden-v0.2`。
- 第 6～8 周：阶段 5，OpenSearch Hybrid RAG 和参数实验。
- 第 9 周：阶段 6，锁定测试、门禁和反馈闭环。

领域标注是关键路径。若两位专家每人每周只能投入半天，Golden Set 建设应单独延长，不应通过降低双标比例压缩周期。

## 16. 开发启动前需要业务确认的事项

1. `golden-v0.2` 新增的 10 份合同是否采用真实脱敏合同，以及能否授权用于内部评测。
2. 两名独立标注员和一名裁决员的人选。
3. 首批规则范围是否以当前 11 类查询为基础扩展。
4. 法规适用范围是否需要增加地域、项目资金性质和招采方式。
5. 红色/橙色风险门槛是否接受本方案建议值。
6. OpenSearch 是本地部署、企业内网部署还是云服务。

以上事项不影响先完成阶段 0 的标注指南草案，但会影响数据集冻结和阶段 5 的部署设计。
