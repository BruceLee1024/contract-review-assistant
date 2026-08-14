import json
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document
from pypdf import PdfReader


ROOT_DIR = Path(__file__).resolve().parents[2]
PRODUCT_DIR = ROOT_DIR / "docs" / "product"
DATASET_DIR = ROOT_DIR / "evaluation" / "golden-v0.1"


def _read_jsonl(path: Path):
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def test_task2_guides_and_playbook_catalog_are_complete():
    for name in [
        "playbook-guideline-v0.1.md",
        "review-taxonomy-v0.1.md",
        "human-review-policy-v0.1.md",
    ]:
        assert (PRODUCT_DIR / name).exists()

    sources = json.loads((DATASET_DIR / "sources-manifest.json").read_text(encoding="utf-8"))
    source_ids = {source["source_id"] for source in sources["sources"]}
    rules = _read_jsonl(PRODUCT_DIR / "playbook-rules-v0.1.jsonl")
    required_fields = {
        "rule_id",
        "version",
        "name",
        "contract_types",
        "review_stances",
        "materials",
        "category",
        "severity",
        "decision_class",
        "trigger",
        "exceptions",
        "preferred_clause",
        "fallback_clause",
        "prohibited_position",
        "approval_role",
        "basis_sources",
        "evidence_requirements",
        "positive_example",
        "negative_example",
        "status",
    }

    assert len(rules) == 32
    assert len({rule["rule_id"] for rule in rules}) == 32
    assert all(required_fields <= rule.keys() for rule in rules)
    assert all(set(rule["basis_sources"]) <= source_ids for rule in rules)
    assert all("方面缺失、矛盾、明显单方化" not in rule["trigger"] for rule in rules)
    assert Counter(rule["scope_group"] for rule in rules) == {
        "common": 18,
        "construction": 5,
        "subcontract": 4,
        "procurement": 5,
    }


def test_candidate_contract_and_case_distributions_match_the_frozen_spec():
    contracts = json.loads((DATASET_DIR / "contracts-manifest.json").read_text(encoding="utf-8"))["contracts"]
    cases = _read_jsonl(DATASET_DIR / "golden-v0.1-candidate.jsonl")
    calibration = _read_jsonl(DATASET_DIR / "golden-v0.0-calibration.jsonl")

    assert len(contracts) == 20
    assert len(cases) == 200
    assert len(calibration) == 20
    assert Counter(item["contract_type"] for item in contracts) == {
        "施工总承包": 8,
        "专业分包": 6,
        "材料设备采购": 6,
    }
    assert Counter(item["split"] for item in contracts) == {"dev": 12, "validation": 4, "test": 4}
    assert Counter(item["format"] for item in contracts) == {"docx": 8, "pdf": 6, "txt": 6}
    assert sum(bool(item["is_image_pdf"]) for item in contracts) == 2
    assert all((DATASET_DIR / item["relative_path"]).exists() for item in contracts)
    formats_by_split = defaultdict(set)
    for contract in contracts:
        formats_by_split[contract["split"]].add(contract["format"])
    assert all(formats_by_split[split] == {"docx", "pdf", "txt"} for split in ("dev", "validation", "test"))

    assert Counter(case["case_type"] for case in cases) == {
        "knowledge": 70,
        "contract_evidence": 70,
        "finding": 60,
    }
    assert Counter(case["split"] for case in cases) == {"dev": 120, "validation": 40, "test": 40}
    assert Counter(case["difficulty"] for case in cases) == {
        "easy": 60,
        "paraphrase": 40,
        "multi_condition": 30,
        "cross_document": 25,
        "table": 20,
        "no_answer": 14,
        "ocr_noise": 11,
    }
    finding_cases = [case for case in cases if case["case_type"] == "finding"]
    assert Counter(case["expected_trigger"] for case in finding_cases) == {True: 40, False: 20}
    assert sum(case["no_answer"] for case in cases if case["case_type"] == "knowledge") == 14
    assert all(case["split"] != "test" for case in calibration)

    contract_map = {contract["contract_id"]: contract for contract in contracts}
    rule_map = {rule["rule_id"]: rule for rule in _read_jsonl(PRODUCT_DIR / "playbook-rules-v0.1.jsonl")}
    assert all(case["contract_type"] in rule_map[case["rule_id"]]["contract_types"] for case in cases)
    assert all(contract_map[case["contract_id"]]["format"] == "docx" for case in cases if case["difficulty"] == "table")
    assert all(contract_map[case["contract_id"]]["is_image_pdf"] for case in cases if case["difficulty"] == "ocr_noise")
    assert all("用户用语为" in case["query_text"] for case in cases if case["difficulty"] == "paraphrase")
    assert all("同时核对触发条件" in case["query_text"] for case in cases if case["difficulty"] == "multi_condition")
    assert all("具体表格行" in case["query_text"] for case in cases if case["difficulty"] == "table")
    assert all("不得伪造识别成功" in case["query_text"] for case in cases if case["difficulty"] == "ocr_noise")
    assert len({case["query_text"] for case in cases}) == 200
    assert all(
        ("触发事实" in case["query_text"]) if case["expected_trigger"] else ("不触发事实" in case["query_text"])
        for case in cases
        if case["case_type"] == "finding"
    )

    family_by_contract = {contract["contract_id"]: contract["family_id"] for contract in contracts}
    cross_document_cases = [case for case in cases if case["difficulty"] == "cross_document"]
    assert all(case.get("related_contract_id") for case in cross_document_cases)
    assert all(
        family_by_contract[case["contract_id"]] == family_by_contract[case["related_contract_id"]]
        and case["contract_id"] != case["related_contract_id"]
        for case in cross_document_cases
    )
    assert all(case["contract_type"] in rule_map[case["rule_id"]]["contract_types"] for case in calibration)
    assert all(contract_map[case["contract_id"]]["format"] == "docx" for case in calibration if case["difficulty"] == "table")


def test_contract_files_open_and_image_pdfs_fail_closed():
    contracts = json.loads((DATASET_DIR / "contracts-manifest.json").read_text(encoding="utf-8"))["contracts"]

    for contract in contracts:
        path = DATASET_DIR / contract["relative_path"]
        if contract["format"] == "docx":
            document = Document(path)
            assert any(paragraph.text.strip() for paragraph in document.paragraphs)
            assert document.tables
        elif contract["format"] == "pdf":
            reader = PdfReader(path)
            assert reader.pages
            extracted_text = "".join(page.extract_text() or "" for page in reader.pages).strip()
            assert bool(extracted_text) is not contract["is_image_pdf"]
            if contract["is_image_pdf"]:
                assert contract["expected_handling"] == "ocr_or_human_handoff"
        else:
            assert path.read_text(encoding="utf-8").strip()


def test_family_split_and_rule_coverage_do_not_leak():
    contracts = json.loads((DATASET_DIR / "contracts-manifest.json").read_text(encoding="utf-8"))["contracts"]
    cases = _read_jsonl(DATASET_DIR / "golden-v0.1-candidate.jsonl")
    rule_ids = {rule["rule_id"] for rule in _read_jsonl(PRODUCT_DIR / "playbook-rules-v0.1.jsonl")}
    family_splits = defaultdict(set)
    for contract in contracts:
        family_splits[contract["family_id"]].add(contract["split"])
    assert len(family_splits) == 10
    assert all(len(splits) == 1 for splits in family_splits.values())

    coverage = defaultdict(set)
    for case in cases:
        coverage[case["rule_id"]].update(case["coverage_roles"])
    assert set(coverage) == rule_ids
    assert all({"positive", "negative", "difficult"} <= roles for roles in coverage.values())


def test_candidate_is_not_falsely_marked_as_frozen():
    manifest = json.loads((DATASET_DIR / "dataset-manifest.json").read_text(encoding="utf-8"))

    assert manifest["dataset_version"] == "golden-v0.1-candidate"
    assert manifest["status"] == "candidate"
    assert manifest["expert_annotation_status"] == "awaiting_double_blind_annotation"
    assert manifest["kappa"] is None
    assert manifest["weighted_kappa"] is None
    assert manifest["evidence_iou"] is None
    assert not (DATASET_DIR / "golden-v0.1.jsonl").exists()


def test_source_and_annotation_manifests_preserve_the_human_checkpoint():
    sources = json.loads((DATASET_DIR / "sources-manifest.json").read_text(encoding="utf-8"))["sources"]
    draft = next(source for source in sources if source["source_id"] == "SRC-2025-DRAFTS-FORBIDDEN")
    assert draft["status"] == "draft_forbidden_as_effective_basis"
    assert all(len(source["content_sha256"]) == 64 for source in sources)

    annotation_pack = json.loads(
        (DATASET_DIR / "annotation-pack-manifest.json").read_text(encoding="utf-8")
    )
    workbooks = {item["role_id"]: item for item in annotation_pack["workbooks"]}
    assert annotation_pack["dataset_status"] == "candidate"
    assert workbooks["ANNOTATOR_A"]["case_count"] == 200
    assert workbooks["ANNOTATOR_B"]["case_count"] == 200
    assert workbooks["ADJUDICATOR_C"]["case_count"] == 0
    assert workbooks["ADJUDICATOR_C"]["status"] == "waiting_for_ab_disagreements"
