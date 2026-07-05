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
