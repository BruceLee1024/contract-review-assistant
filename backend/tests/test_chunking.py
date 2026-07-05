from app.models import DocumentChunk
from app.services.extraction import extract_contract_fields, split_text_to_chunks
from app.services.parser import semantic_table_chunks


def test_clause_numbered_text_stays_in_complete_clause_chunks():
    text = (
        "第七条 合同价款与支付：进度款按月支付。"
        "每月支付金额为当月完成工程价款的70%，发包人应在30日内支付。\n"
        "7.2.4 质量保证金：预留合同价款的5%作为质量保证金，缺陷责任期满12个月后返还。\n"
        "（一）承包人应提交完整结算资料。\n"
        "1.1 违约责任：逾期付款应承担违约责任。"
    )

    chunks = split_text_to_chunks("doc1", text)

    assert [chunk.clause_no for chunk in chunks] == ["第七条", "7.2.4", "（一）", "1.1"]
    assert chunks[0].chunk_type == "clause"
    assert "进度款按月支付。每月支付金额" in chunks[0].text
    assert chunks[1].parent_clause_no == "7.2"
    assert chunks[0].quality_flags == []


def test_unnumbered_text_falls_back_to_paragraph_chunks():
    chunks = split_text_to_chunks("doc1", "合同主体为发包人与承包人。\n付款安排另行约定。")

    assert [chunk.chunk_type for chunk in chunks] == ["paragraph", "paragraph"]
    assert all("no_clause_number" in chunk.quality_flags for chunk in chunks)


def test_field_extraction_uses_neighbor_context_when_value_crosses_chunks():
    chunks = [
        DocumentChunk(document_id="doc1", sequence=1, text="第七条 进度款支付按月办理。", clause_no="第七条"),
        DocumentChunk(document_id="doc1", sequence=2, text="每月支付金额为当月完成工程价款的70%。", parent_clause_no="第七条"),
    ]

    fields = extract_contract_fields(chunks)

    by_name = {field.name: field for field in fields}
    assert by_name["progress_payment_ratio"].value == "70"
    assert by_name["progress_payment_ratio"].evidence.sequence == 1


def test_semantic_table_chunks_inherit_headers():
    chunks = semantic_table_chunks(
        "doc1",
        [["付款节点", "支付比例", "审核期限"], ["主体封顶", "70%", "30日内"]],
        sequence_start=3,
        heading_path=["第七条", "合同价款与支付"],
    )

    assert len(chunks) == 1
    assert chunks[0].chunk_type == "table_row"
    assert "付款节点：主体封顶" in chunks[0].text
    assert "支付比例：70%" in chunks[0].text
    assert chunks[0].heading_path == ["第七条", "合同价款与支付"]
