from typing import Dict, List, Optional

from app.models import DocumentChunk, ExtractedClause, ExtractedField, KnowledgeCitation, ReviewFinding
from app.services.extraction import best_chunk_for_keywords
from app.services.knowledge import HybridKnowledgeIndex


def _field_map(fields: List[ExtractedField]) -> Dict[str, ExtractedField]:
    return {field.name: field for field in fields}


def _location(chunk: Optional[DocumentChunk]) -> str:
    if not chunk:
        return "未定位"
    parts = []
    if chunk.page is not None:
        parts.append("第%d页" % chunk.page)
    if chunk.clause_no:
        if chunk.clause_no.startswith("第") and chunk.clause_no.endswith("条"):
            parts.append(chunk.clause_no)
        else:
            parts.append("第%s条" % chunk.clause_no)
    return " / ".join(parts) if parts else "片段%d" % chunk.sequence


def _basis(citations: List[KnowledgeCitation]) -> str:
    if not citations:
        return "未检索到可引用依据，需人工复核。"
    return "；".join("%s（%s）" % (citation.source_title, citation.version) for citation in citations)


def _finding(
    rule_id: str,
    title: str,
    category: str,
    risk_type: str,
    severity: str,
    evidence: Optional[DocumentChunk],
    citations: List[KnowledgeCitation],
    explanation: str,
    recommendation: str,
    task_id: str = "",
) -> ReviewFinding:
    return ReviewFinding(
        task_id=task_id,
        rule_id=rule_id,
        title=title,
        category=category,
        risk_type=risk_type,
        severity=severity,
        evidence=evidence,
        contract_excerpt=evidence.text if evidence else "",
        location=_location(evidence),
        citations=citations,
        basis=_basis(citations),
        risk_explanation=explanation,
        recommendation=recommendation,
        requires_human_review=severity in {"red", "orange"} or not citations,
    )


def run_review_rules(
    fields: List[ExtractedField],
    clauses: List[ExtractedClause],
    knowledge_index: HybridKnowledgeIndex,
    contract_type: str,
    review_stance: str,
    task_id: str = "",
) -> List[ReviewFinding]:
    field_by_name = _field_map(fields)
    chunks = [clause.evidence for clause in clauses]
    for field in fields:
        chunks.append(field.evidence)
    findings: List[ReviewFinding] = []

    progress = field_by_name.get("progress_payment_ratio")
    progress_citations = knowledge_index.search("进度款 支付比例 80% 财建〔2022〕183号", contract_type, review_stance)
    if progress and _to_float(progress.value) < 80:
        findings.append(
            _finding(
                "progress-payment-ratio",
                "进度款支付比例偏低",
                "经营风险",
                "回款风险 / 合规关注",
                "orange",
                progress.evidence,
                progress_citations,
                "合同约定进度款支付比例为%s%%，低于国企工程价款支付的重点关注线，可能增加垫资和现金流压力。"
                % progress.value,
                "建议结合项目资金计划和招采文件，争取将进度款比例调整至不低于已完工程价款的80%，或补充明确付款触发条件与逾期责任。",
                task_id,
            )
        )
    elif not progress:
        chunk, _ = best_chunk_for_keywords(chunks, ["进度款", "支付", "付款"])
        findings.append(
            _finding(
                "progress-payment-ratio",
                "进度款支付比例未明确",
                "经营风险",
                "回款风险",
                "yellow",
                chunk,
                progress_citations,
                "未识别到明确的进度款支付比例，后续履约中可能难以判断付款节点。",
                "建议明确按月或按节点支付比例、计量口径、审核期限和逾期付款责任。",
                task_id,
            )
        )

    retention = field_by_name.get("retention_ratio")
    retention_citations = knowledge_index.search("质量保证金 3% 财建〔2022〕183号", contract_type, review_stance)
    if retention and _to_float(retention.value) > 3:
        findings.append(
            _finding(
                "retention-ratio",
                "质量保证金比例偏高",
                "经营风险",
                "资金占用风险",
                "orange",
                retention.evidence,
                retention_citations,
                "合同约定质量保证金比例为%s%%，超过常见国企工程项目质量保证金关注上限，可能造成资金沉淀。"
                % retention.value,
                "建议将质量保证金比例调整至不超过3%，并明确返还节点、返还条件和保函替代现金方式。",
                task_id,
            )
        )
    elif not retention:
        chunk, _ = best_chunk_for_keywords(chunks, ["质保金", "质量保证金"])
        findings.append(
            _finding(
                "retention-ratio",
                "质量保证金条款未明确",
                "经营风险",
                "资金占用风险",
                "yellow",
                chunk,
                retention_citations,
                "未识别到明确的质量保证金比例或返还条件。",
                "建议明确质量保证金比例、缺陷责任期、返还时间和保函替代机制。",
                task_id,
            )
        )

    labor = field_by_name.get("labor_fee_cycle_months")
    labor_citations = knowledge_index.search("人工费用 拨付周期 不得超过 1个月 保障农民工工资支付条例", contract_type, review_stance)
    if labor and _to_float(labor.value) > 1:
        findings.append(
            _finding(
                "labor-fee-cycle",
                "人工费用拨付周期过长",
                "合规问题",
                "农民工工资支付合规",
                "red",
                labor.evidence,
                labor_citations,
                "合同约定人工费用拨付周期超过1个月，可能触发农民工工资支付合规风险。",
                "建议将人工费用拨付周期调整为不超过1个月，并与工资专户、实名制和拨付节点保持一致。",
                task_id,
            )
        )
    elif not labor:
        findings.append(
            _finding(
                "labor-fee-cycle",
                "人工费用拨付周期未识别",
                "合规问题",
                "农民工工资支付合规",
                "yellow",
                None,
                labor_citations,
                "未识别到人工费用拨付周期，需要人工确认合同是否已约定工资保障安排。",
                "建议补充人工费用拨付周期、工资专户、实名制和总包代发等要求。",
                task_id,
            )
        )

    settlement = field_by_name.get("settlement_deadline_days")
    settlement_citations = knowledge_index.search("结算审核期限 逾期视为认可 过程结算", contract_type, review_stance)
    if settlement and _to_float(settlement.value) > 90:
        findings.append(
            _finding(
                "settlement-deadline",
                "结算审核期限偏长",
                "经营风险",
                "结算风险",
                "orange",
                settlement.evidence,
                settlement_citations,
                "合同约定结算审核期限为%s天，可能延长回款周期并增加审计核减不确定性。" % settlement.value,
                "建议压缩结算审核期限，增加逾期未审核视为认可或阶段性确认机制。",
                task_id,
            )
        )
    elif not settlement:
        findings.append(
            _finding(
                "settlement-deadline",
                "结算审核期限未明确",
                "经营风险",
                "结算风险",
                "yellow",
                None,
                settlement_citations,
                "未识别到明确的结算审核期限或逾期后果，可能导致最终结算久拖不决。",
                "建议明确提交结算资料后的审核期限、异议反馈期限和逾期处理规则。",
                task_id,
            )
        )

    _append_clause_presence_rule(
        findings,
        "variation-procedure",
        "变更签证流程需完善",
        "创效机会",
        "签证创效",
        "blue",
        clauses,
        ["变更", "签证", "现场指令"],
        knowledge_index.search("变更 签证 现场指令 价款调整", contract_type, review_stance),
        "变更签证条款是后续价款调整和创效的重要依据，需确保现场指令、确认时限和计价方式可执行。",
        "建议补充书面指令、现场签认、价款调整、资料提交时限和逾期确认规则。",
        task_id,
    )
    _append_clause_presence_rule(
        findings,
        "claim-right",
        "索赔权利保留不足",
        "创效机会",
        "索赔创效",
        "blue",
        clauses,
        ["索赔", "工期顺延", "停窝工"],
        knowledge_index.search("索赔 工期顺延 停窝工 费用补偿", contract_type, review_stance),
        "索赔条款决定停窝工、图纸延误、甲供材延误等事项能否转化为费用或工期补偿。",
        "建议明确可索赔事项、通知时限、证据材料、费用组成和工期顺延机制。",
        task_id,
    )
    _append_clause_presence_rule(
        findings,
        "breach-symmetry",
        "违约责任对等性需复核",
        "经营风险",
        "违约风险",
        "yellow",
        clauses,
        ["违约", "赔偿", "罚款"],
        knowledge_index.search("违约责任 对等 逾期付款 逾期竣工", contract_type, review_stance),
        "违约责任需要关注双方责任是否对等，尤其是逾期付款与逾期竣工责任是否均有约束。",
        "建议人工复核违约责任是否单向加重，并补充发包人逾期付款、资料延误等责任。",
        task_id,
    )
    _append_blue_opportunity(
        findings,
        "guarantee-cash-replacement",
        "保证金可争取保函替代",
        chunks,
        knowledge_index.search("保函 替代 现金保证金 履约担保 质量保证金", contract_type, review_stance),
        task_id,
    )
    _append_missing_basis_rule(
        findings,
        "subject-consistency",
        "合同主体一致性需与招采材料核对",
        "合规问题",
        "招采一致性",
        "red",
        "当前任务未上传或未结构化中标通知书、投标文件等外部依据，合同主体一致性需要人工核对。",
        "建议上传中标通知书、投标文件、内部审批单，并核对签约主体、授权代表和印章主体。",
        task_id,
    )
    _append_missing_basis_rule(
        findings,
        "amount-scope-consistency",
        "金额与工程范围需与招采结果核对",
        "合规问题",
        "国资与招采一致性",
        "red",
        "当前任务尚未形成招采结果与合同金额、范围的自动比对，存在实质性背离需复核。",
        "建议补充招标文件、中标通知书、投标报价和审批资料，核对金额、范围、工期和实质性条款。",
        task_id,
    )
    return findings


def _append_clause_presence_rule(
    findings: List[ReviewFinding],
    rule_id: str,
    title: str,
    category: str,
    risk_type: str,
    severity: str,
    clauses: List[ExtractedClause],
    keywords: List[str],
    citations: List[KnowledgeCitation],
    explanation: str,
    recommendation: str,
    task_id: str,
) -> None:
    chunk = None
    for clause in clauses:
        if any(keyword in clause.evidence.text for keyword in keywords):
            chunk = clause.evidence
            break
    findings.append(
        _finding(rule_id, title, category, risk_type, severity, chunk, citations, explanation, recommendation, task_id)
    )


def _append_blue_opportunity(
    findings: List[ReviewFinding],
    rule_id: str,
    title: str,
    chunks: List[DocumentChunk],
    citations: List[KnowledgeCitation],
    task_id: str,
) -> None:
    chunk, _ = best_chunk_for_keywords(chunks, ["保证金", "保函", "担保"])
    findings.append(
        _finding(
            rule_id,
            title,
            "创效机会",
            "资金创效",
            "blue",
            chunk,
            citations,
            "保证金和担保条款会直接影响现金占用，国企工程合同中可优先争取保函替代现金。",
            "建议在履约保证金、预付款担保、质量保证金条款中增加银行保函、保险保函等替代方式。",
            task_id,
        )
    )


def _append_missing_basis_rule(
    findings: List[ReviewFinding],
    rule_id: str,
    title: str,
    category: str,
    risk_type: str,
    severity: str,
    explanation: str,
    recommendation: str,
    task_id: str,
) -> None:
    findings.append(
        _finding(rule_id, title, category, risk_type, severity, None, [], explanation, recommendation, task_id)
    )


def _to_float(value: str) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0
