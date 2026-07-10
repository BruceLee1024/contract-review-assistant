# 人工复核与裁决政策 v0.1

状态：candidate，待三名专家完成校准后冻结

## 1. 角色

- 标注员 A：工程商务或合同审查人员。
- 标注员 B：法务、合规或另一名资深合同审查人员。
- 裁决员 C：不参与该案例首轮标注，对 A/B 分歧作最终裁决。
- 数据管理员：负责脱敏、分配、版本和校验值，不修改专业结论。

仓库只记录 `annotator_a、annotator_b、adjudicator_c` 等角色 ID，不保存真实姓名。

## 2. 强制人工条件

以下任一条件成立时，系统不得自动形成正式结论：

- high 风险。
- 没有原文证据或依据来源。
- 原文、附件、法规或制度之间存在冲突。
- 关键材料缺失、解析失败或证据位置不完整。
- 适用法域、版本、效力或审查日期无法确认。
- 结论依赖跨条款推理或多个前提。
- 修改建议由模型生成且没有已批准范本来源。
- 专业 Agent 或规则结论不一致。

## 3. 标注流程

1. 三名专家共同讨论 20 条独立校准案例，不计入正式 200 条。
2. 修订指南直至术语、等级、no-answer 和证据范围无悬而未决项。
3. A/B 分别接收不同排序的 200 条案例，独立盲标。
4. A/B 不得查看对方答案、草拟金标、split 或当前系统排名。
5. 系统比较等级、适用性、no-answer、证据范围和 finding 触发判断。
6. 一致案例进入待冻结；不一致案例进入 C 的裁决表。
7. C 必须选择 A、B 或新结论，并填写裁决理由。
8. 原始标注只追加，不得被裁决结果覆盖。

## 4. 标注字段

- relevance_grade：0、1、2、3。
- applicable：yes、no、uncertain。
- no_answer：true、false。
- evidence_page、evidence_clause、evidence_start、evidence_end。
- expected_trigger：true、false、uncertain。
- risk_category、severity。
- requires_human_review：true、false。
- reason：简短、可审计，不记录隐藏思维链。

## 5. 一致性门槛

- 二值 Cohen's kappa 不低于 0.75。
- 分级 weighted kappa 不低于 0.75。
- 证据跨度 token IoU 中位数不低于 0.80。
- 200 条正式案例 A/B 完成率为 100%。
- 所有分歧均已裁决。
- high、no-answer、适用性争议无未决项。

未达门槛时数据集保持 candidate。指南升级为 `v0.1-rc2`，使用 20 个新的分层案例重新校准，并重新标注受影响规则案例。

## 6. 人工决策

- confirmed：接受当前事实、等级和建议。
- edited：修改结论，必须保留前后值和理由。
- rejected：认为不构成风险或依据不足，必须填写原因。
- needs_materials：明确缺少的材料及其用途。
- escalated：指定升级对象和问题。

已驳回发现不得进入正式报告。AI 生成条款未经人工确认不得写入正式合同。

## 7. 数据冻结

冻结前必须生成数据集 manifest、合同家族 split、来源快照、标注一致性报告和文件 SHA-256。冻结版本只读，任何修订创建新版本，不覆盖 `golden-v0.1`。
