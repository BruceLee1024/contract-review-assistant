from fastapi.testclient import TestClient

import pytest

from app.main import app
from app.store import store


@pytest.fixture(autouse=True)
def reset_store():
    store.reset()


def test_review_task_workflow_from_upload_to_report():
    client = TestClient(app)

    task_response = client.post(
        "/review-tasks",
        json={
            "project_name": "城投道路改造项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    )
    assert task_response.status_code == 201
    task_id = task_response.json()["id"]

    upload_response = client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.txt", "进度款支付70%。质量保证金5%。结算审核期限未明确。", "text/plain")},
        data={"document_type": "合同正文"},
    )
    assert upload_response.status_code == 201

    assert client.post(f"/review-tasks/{task_id}/parse").status_code == 200
    assert client.post(f"/review-tasks/{task_id}/extract").status_code == 200

    review_response = client.post(f"/review-tasks/{task_id}/run-review")
    assert review_response.status_code == 200
    assert review_response.json()["finding_count"] >= 3

    findings_response = client.get(f"/review-tasks/{task_id}/findings")
    assert findings_response.status_code == 200
    findings = findings_response.json()
    assert any(finding["rule_id"] == "progress-payment-ratio" for finding in findings)

    report_response = client.post(f"/review-tasks/{task_id}/reports")
    assert report_response.status_code == 201
    report_id = report_response.json()["id"]

    download_response = client.get(f"/review-tasks/{task_id}/reports/{report_id}/download")
    assert download_response.status_code == 200
    assert "审查结论摘要" in download_response.text
    assert "材料清单" in download_response.text


def test_document_management_lists_parses_previews_and_deletes_materials():
    client = TestClient(app)
    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "城投道路改造项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]

    upload_response = client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.txt", "第一条 合同主体。第七条 进度款支付70%。", "text/plain")},
        data={"document_type": "合同正文"},
    )
    assert upload_response.status_code == 201
    document_id = upload_response.json()["id"]

    documents = client.get(f"/review-tasks/{task_id}/documents").json()
    assert documents[0]["filename"] == "contract.txt"
    assert documents[0]["document_type"] == "合同正文"
    assert documents[0]["parse_status"] == "uploaded"
    assert documents[0]["chunk_count"] == 0

    parse_response = client.post(f"/review-tasks/{task_id}/documents/{document_id}/parse")
    assert parse_response.status_code == 200
    assert parse_response.json()["parse_status"] == "parsed"
    assert parse_response.json()["chunk_count"] > 0
    assert parse_response.json()["quality_summary"]["chunk_count"] == parse_response.json()["chunk_count"]
    assert parse_response.json()["quality_summary"]["clause_chunk_count"] > 0

    preview = client.get(f"/review-tasks/{task_id}/documents/{document_id}/preview").json()
    assert "进度款支付70%" in preview["preview_text"]

    delete_response = client.delete(f"/review-tasks/{task_id}/documents/{document_id}")
    assert delete_response.status_code == 204
    assert client.get(f"/review-tasks/{task_id}/documents").json() == []


def test_upload_rejects_empty_and_unsupported_files_and_review_requires_contract_body():
    client = TestClient(app)
    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "城投道路改造项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]

    empty_response = client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("empty.txt", "", "text/plain")},
        data={"document_type": "合同正文"},
    )
    assert empty_response.status_code == 400
    assert "空文件" in empty_response.text

    unsupported_response = client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.doc", "binary", "application/msword")},
        data={"document_type": "合同正文"},
    )
    assert unsupported_response.status_code == 400
    assert "支持 TXT、PDF、DOCX、XLSX" in unsupported_response.text

    assert client.post(f"/review-tasks/{task_id}/run-review").status_code == 400


def test_sqlite_store_persists_uploaded_documents_and_review_outputs():
    client = TestClient(app)
    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "持久化项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]
    upload_response = client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.txt", "第七条 进度款支付70%。质量保证金5%。", "text/plain")},
        data={"document_type": "合同正文"},
    )
    document_id = upload_response.json()["id"]
    assert store._document_paths[document_id].exists()

    assert client.post(f"/review-tasks/{task_id}/parse").status_code == 200
    assert client.post(f"/review-tasks/{task_id}/extract").status_code == 200
    assert client.post(f"/review-tasks/{task_id}/run-review").status_code == 200
    report = client.post(f"/review-tasks/{task_id}/reports").json()

    store.reload()

    tasks = client.get("/review-tasks").json()
    assert any(task["id"] == task_id for task in tasks)
    assert client.get(f"/review-tasks/{task_id}/documents").json()[0]["id"] == document_id
    assert client.get(f"/review-tasks/{task_id}/findings").json()
    assert client.get(f"/review-tasks/{task_id}/reports").json()[0]["id"] == report["id"]


def test_review_fields_clauses_rules_and_material_difference_findings():
    client = TestClient(app)
    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "差异审查项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]
    materials = {
        "合同正文": "第一条 发包人为甲城投，承包人为乙建设。合同金额1000万元。工程范围：道路改造工程。合同工期180天。第七条 进度款支付80%。质量保证金3%。",
        "中标通知书": "中标人为丙建设。合同金额900万元。工程范围：道路改造工程。合同工期180天。",
    }
    for document_type, text in materials.items():
        client.post(
            f"/review-tasks/{task_id}/documents",
            files={"file": ("%s.txt" % document_type, text, "text/plain")},
            data={"document_type": document_type},
        )

    assert client.post(f"/review-tasks/{task_id}/parse").status_code == 200
    assert client.post(f"/review-tasks/{task_id}/extract").status_code == 200
    fields = client.get(f"/review-tasks/{task_id}/extracted-fields").json()
    assert len([field for field in fields if field["name"] == "contract_amount"]) == 2
    assert client.get(f"/review-tasks/{task_id}/clauses").status_code == 200
    assert any(rule["id"] == "subject-consistency" for rule in client.get("/review-rules").json())

    client.post(f"/review-tasks/{task_id}/run-review")
    findings = client.get(f"/review-tasks/{task_id}/findings").json()
    by_rule = {finding["rule_id"]: finding for finding in findings}
    assert by_rule["subject-consistency"]["severity"] == "red"
    assert by_rule["amount-scope-consistency"]["severity"] == "red"


def test_admin_rule_configuration_updates_published_rules_and_review_execution():
    client = TestClient(app)

    rules_response = client.get("/admin/review-rules")
    assert rules_response.status_code == 200
    assert any(rule["id"] == "progress-payment-ratio" for rule in rules_response.json())

    update_response = client.patch(
        "/admin/review-rules/progress-payment-ratio",
        json={
            "enabled": False,
            "suggestion_template": "本规则由后台配置停用。",
            "runtime_parameters": {"minimum_progress_payment_ratio": 0.85},
        },
    )
    assert update_response.status_code == 200
    assert update_response.json()["enabled"] is False
    assert update_response.json()["status"] == "published"
    assert update_response.json()["runtime_parameters"]["minimum_progress_payment_ratio"] == 0.85

    public_rules = client.get("/review-rules").json()
    configured_rule = next(rule for rule in public_rules if rule["id"] == "progress-payment-ratio")
    assert configured_rule["enabled"] is False
    assert configured_rule["suggestion_template"] == "本规则由后台配置停用。"

    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "后台规则配置项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]
    client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.txt", "第七条 进度款支付70%。质量保证金5%。", "text/plain")},
        data={"document_type": "合同正文"},
    )
    client.post(f"/review-tasks/{task_id}/parse")
    client.post(f"/review-tasks/{task_id}/extract")
    assert client.post(f"/review-tasks/{task_id}/run-review").status_code == 200

    rule_ids = {finding["rule_id"] for finding in client.get(f"/review-tasks/{task_id}/findings").json()}
    assert "progress-payment-ratio" not in rule_ids
    assert "retention-ratio" in rule_ids


def test_finding_review_is_persisted_and_rendered_in_report():
    client = TestClient(app)
    task_id = client.post(
        "/review-tasks",
        json={
            "project_name": "复核项目",
            "contract_type": "施工合同",
            "review_stance": "甲方审查",
            "created_by": "合约部",
        },
    ).json()["id"]
    client.post(
        f"/review-tasks/{task_id}/documents",
        files={"file": ("contract.txt", "第七条 进度款支付70%。质量保证金5%。", "text/plain")},
        data={"document_type": "合同正文"},
    )
    client.post(f"/review-tasks/{task_id}/parse")
    client.post(f"/review-tasks/{task_id}/extract")
    client.post(f"/review-tasks/{task_id}/run-review")
    finding = client.get(f"/review-tasks/{task_id}/findings").json()[0]

    review_response = client.patch(
        f"/findings/{finding['id']}/review",
        json={"review_status": "confirmed", "reviewer_comment": "已与合约部确认。"},
    )
    assert review_response.json()["reviewer_comment"] == "已与合约部确认。"
    report = client.post(f"/review-tasks/{task_id}/reports").json()
    assert "人工复核意见" in report["content"]
    assert "已与合约部确认" in report["content"]
