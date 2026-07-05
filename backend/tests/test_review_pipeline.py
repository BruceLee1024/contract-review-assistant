from app.models import DocumentChunk, ExtractedField, KnowledgeSource
from app.services.extraction import extract_contract_fields
from app.services.knowledge import HybridKnowledgeIndex
from app.services.rules import run_review_rules


def test_extracts_payment_and_guarantee_fields_with_evidence():
    chunks = [
        DocumentChunk(
            id="c1",
            document_id="d1",
            sequence=1,
            page=23,
            clause_no="7.2.2",
            heading_path=["第七条", "合同价款与支付"],
            text="7.2.2 进度款：按月支付，每月支付金额为当月完成工程价款的70%，发包人应在30日内支付。",
        ),
        DocumentChunk(
            id="c2",
            document_id="d1",
            sequence=2,
            page=23,
            clause_no="7.2.4",
            heading_path=["第七条", "合同价款与支付"],
            text="7.2.4 质量保证金：预留合同价款的5%作为质量保证金，缺陷责任期满12个月后返还。",
        ),
    ]

    fields = extract_contract_fields(chunks)
    by_name = {field.name: field for field in fields}

    assert by_name["progress_payment_ratio"].value == "70"
    assert by_name["progress_payment_ratio"].evidence.page == 23
    assert by_name["progress_payment_ratio"].evidence.clause_no == "7.2.2"
    assert by_name["retention_ratio"].value == "5"
    assert by_name["retention_ratio"].evidence.clause_no == "7.2.4"


def test_hybrid_knowledge_search_returns_versioned_citations():
    index = HybridKnowledgeIndex(
        [
            KnowledgeSource(
                id="k1",
                category="regulation",
                title="财建〔2022〕183号",
                version="2022-08-01",
                effective=True,
                contract_types=["施工合同"],
                review_stances=["甲方审查", "乙方审查"],
                text="国有企业建设工程进度款支付应不低于已完成工程价款的80%，质量保证金不超过工程价款总额3%。",
            )
        ]
    )

    results = index.search("进度款 支付比例 80%", contract_type="施工合同", review_stance="甲方审查")

    assert results
    assert results[0].source_id == "k1"
    assert results[0].version == "2022-08-01"
    assert "80%" in results[0].snippet


def test_rules_create_findings_and_mark_missing_basis_for_human_review():
    fields = [
        ExtractedField(
            id="f1",
            name="progress_payment_ratio",
            label="进度款支付比例",
            value="70",
            value_type="percent",
            confidence=0.91,
            evidence=DocumentChunk(
                id="c1",
                document_id="d1",
                sequence=1,
                page=23,
                clause_no="7.2.2",
                heading_path=["第七条", "合同价款与支付"],
                text="进度款按月支付70%。",
            ),
        ),
        ExtractedField(
            id="f2",
            name="retention_ratio",
            label="质量保证金比例",
            value="5",
            value_type="percent",
            confidence=0.9,
            evidence=DocumentChunk(
                id="c2",
                document_id="d1",
                sequence=2,
                page=23,
                clause_no="7.2.4",
                heading_path=["第七条", "合同价款与支付"],
                text="预留5%作为质量保证金。",
            ),
        ),
    ]
    index = HybridKnowledgeIndex(
        [
            KnowledgeSource(
                id="k1",
                category="regulation",
                title="财建〔2022〕183号",
                version="2022-08-01",
                effective=True,
                contract_types=["施工合同"],
                review_stances=["甲方审查"],
                text="国有企业建设工程进度款支付应不低于已完成工程价款的80%，质量保证金不超过工程价款总额3%。",
            )
        ]
    )

    findings = run_review_rules(fields, [], index, contract_type="施工合同", review_stance="甲方审查")
    by_rule = {finding.rule_id: finding for finding in findings}

    assert by_rule["progress-payment-ratio"].severity == "orange"
    assert by_rule["progress-payment-ratio"].requires_human_review is True
    assert by_rule["progress-payment-ratio"].citations[0].source_title == "财建〔2022〕183号"
    assert by_rule["retention-ratio"].severity == "orange"
    assert by_rule["settlement-deadline"].severity == "yellow"
    assert by_rule["settlement-deadline"].requires_human_review is True
    assert by_rule["settlement-deadline"].citations == []


def test_chinese_clause_location_is_not_wrapped_twice():
    fields = [
        ExtractedField(
            id="f1",
            name="progress_payment_ratio",
            label="进度款支付比例",
            value="70",
            value_type="percent",
            confidence=0.91,
            evidence=DocumentChunk(
                id="c1",
                document_id="d1",
                sequence=1,
                page=None,
                clause_no="第七条",
                heading_path=[],
                text="第七条 合同价款与支付：进度款支付70%。",
            ),
        )
    ]
    index = HybridKnowledgeIndex(
        [
            KnowledgeSource(
                id="k1",
                category="regulation",
                title="财建〔2022〕183号",
                version="2022-08-01",
                effective=True,
                contract_types=["施工合同"],
                review_stances=["甲方审查"],
                text="国有企业建设工程进度款支付应不低于已完成工程价款的80%。",
            )
        ]
    )

    findings = run_review_rules(fields, [], index, contract_type="施工合同", review_stance="甲方审查")

    assert findings[0].location == "第七条"
