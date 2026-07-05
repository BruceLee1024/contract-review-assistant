from typing import List

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from starlette.status import HTTP_204_NO_CONTENT

from app.models import (
    Document,
    ExtractedClause,
    FindingReviewUpdate,
    ReviewFinding,
    ReviewReport,
    ReviewTask,
    ReviewTaskCreate,
)
from app.services.extraction import extract_contract_fields, identify_clauses, summarize_chunk_quality
from app.services.knowledge import HybridKnowledgeIndex
from app.services.parser import parse_document_bytes
from app.services.reporting import build_report
from app.services.rules import run_review_rules
from app.store import store


app = FastAPI(title="国企工程合同 AI 审查工具", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

SUPPORTED_UPLOAD_SUFFIXES = {"txt", "pdf", "docx", "xlsx"}


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/review-tasks", response_model=List[ReviewTask])
def list_review_tasks():
    return list(store.tasks.values())


@app.post("/review-tasks", response_model=ReviewTask, status_code=201)
def create_review_task(payload: ReviewTaskCreate):
    task = ReviewTask(**payload.model_dump())
    store.tasks[task.id] = task
    store.audit_log.append("created task %s" % task.id)
    return task


@app.post("/review-tasks/{task_id}/documents", response_model=Document, status_code=201)
async def upload_document(
    task_id: str,
    file: UploadFile = File(...),
    document_type: str = Form("合同正文"),
):
    task = _task(task_id)
    blob = await file.read()
    filename = file.filename or "uploaded.txt"
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else ""
    if not blob:
        raise HTTPException(status_code=400, detail="空文件无法上传。")
    if suffix not in SUPPORTED_UPLOAD_SUFFIXES:
        raise HTTPException(status_code=400, detail="当前仅支持 TXT、PDF、DOCX、XLSX 文件。")
    version_number = sum(
        1 for existing in _documents_for_task(task_id) if existing.document_type == document_type
    ) + 1
    document = Document(
        task_id=task.id,
        document_type=document_type,
        filename=filename,
        content_type=file.content_type or "application/octet-stream",
        version="v%d" % version_number,
    )
    store.documents[document.id] = document
    store.document_blobs[document.id] = blob
    task.status = "uploaded"
    store.audit_log.append("uploaded %s for task %s" % (document.id, task.id))
    return document


@app.get("/review-tasks/{task_id}/documents", response_model=List[Document])
def list_documents(task_id: str):
    _task(task_id)
    return _documents_for_task(task_id)


@app.delete("/review-tasks/{task_id}/documents/{document_id}", status_code=HTTP_204_NO_CONTENT)
def delete_document(task_id: str, document_id: str):
    _task(task_id)
    document = store.documents.get(document_id)
    if not document or document.task_id != task_id:
        raise HTTPException(status_code=404, detail="材料不存在")
    store.documents.pop(document_id, None)
    store.document_blobs.pop(document_id, None)
    store.chunks.pop(document_id, None)
    _clear_task_derivatives(task_id)
    store.audit_log.append("deleted %s for task %s" % (document_id, task_id))
    return None


@app.post("/review-tasks/{task_id}/documents/{document_id}/parse", response_model=Document)
def parse_single_document(task_id: str, document_id: str):
    _task(task_id)
    document = store.documents.get(document_id)
    if not document or document.task_id != task_id:
        raise HTTPException(status_code=404, detail="材料不存在")
    _parse_document(document)
    _clear_task_derivatives(task_id)
    store.audit_log.append("parsed document %s for task %s" % (document_id, task_id))
    return document


@app.get("/review-tasks/{task_id}/documents/{document_id}/preview")
def preview_document(task_id: str, document_id: str):
    _task(task_id)
    document = store.documents.get(document_id)
    if not document or document.task_id != task_id:
        raise HTTPException(status_code=404, detail="材料不存在")
    if document.parse_status != "parsed":
        _parse_document(document)
    return {"document_id": document.id, "preview_text": document.preview_text}


@app.post("/review-tasks/{task_id}/parse")
def parse_documents(task_id: str):
    task = _task(task_id)
    docs = _documents_for_task(task_id)
    if not docs:
        raise HTTPException(status_code=400, detail="请先上传合同或审查依据。")
    all_chunks = []
    for document in docs:
        chunks = _parse_document(document)
        all_chunks.extend(chunks)
    task.status = "parsed"
    store.audit_log.append("parsed task %s" % task.id)
    return {"chunk_count": len(all_chunks), "documents": len(docs), "quality_summary": summarize_chunk_quality(all_chunks)}


@app.post("/review-tasks/{task_id}/extract")
def extract_task(task_id: str):
    task = _task(task_id)
    chunks = _chunks_for_task(task_id)
    if not chunks:
        raise HTTPException(status_code=400, detail="请先解析文档。")
    fields = extract_contract_fields(chunks)
    clauses = identify_clauses(chunks, task_id=task_id)
    store.fields[task_id] = fields
    store.clauses[task_id] = clauses
    task.status = "extracted"
    store.audit_log.append("extracted task %s" % task.id)
    return {"field_count": len(fields), "clause_count": len(clauses)}


@app.post("/review-tasks/{task_id}/run-review")
def run_review(task_id: str):
    task = _task(task_id)
    if not any(document.document_type == "合同正文" for document in _documents_for_task(task_id)):
        raise HTTPException(status_code=400, detail="缺少合同正文，无法运行审查。")
    fields = store.fields.get(task_id)
    clauses = store.clauses.get(task_id)
    if fields is None or clauses is None:
        raise HTTPException(status_code=400, detail="请先执行结构化抽取。")
    index = HybridKnowledgeIndex(store.knowledge_sources)
    findings = run_review_rules(
        fields,
        clauses,
        index,
        contract_type=task.contract_type,
        review_stance=task.review_stance,
        task_id=task_id,
    )
    store.findings[task_id] = findings
    task.status = "reviewed"
    store.audit_log.append("reviewed task %s" % task.id)
    return {"finding_count": len(findings)}


@app.get("/review-tasks/{task_id}/findings", response_model=List[ReviewFinding])
def get_findings(task_id: str):
    _task(task_id)
    return store.findings.get(task_id, [])


@app.patch("/findings/{finding_id}/review", response_model=ReviewFinding)
def review_finding(finding_id: str, payload: FindingReviewUpdate):
    for findings in store.findings.values():
        for finding in findings:
            if finding.id == finding_id:
                finding.review_status = payload.review_status
                finding.reviewer_comment = payload.reviewer_comment
                store.audit_log.append("reviewed finding %s" % finding.id)
                return finding
    raise HTTPException(status_code=404, detail="审查发现不存在")


@app.post("/review-tasks/{task_id}/reports", response_model=ReviewReport, status_code=201)
def create_report(task_id: str):
    task = _task(task_id)
    findings = store.findings.get(task_id, [])
    if not findings:
        raise HTTPException(status_code=400, detail="请先执行审查。")
    report = build_report(task, findings, _documents_for_task(task_id))
    store.reports.setdefault(task_id, []).append(report)
    store.audit_log.append("reported task %s" % task.id)
    return report


@app.get("/review-tasks/{task_id}/reports/{report_id}/download", response_class=PlainTextResponse)
def download_report(task_id: str, report_id: str):
    _task(task_id)
    for report in store.reports.get(task_id, []):
        if report.id == report_id:
            return report.content
    raise HTTPException(status_code=404, detail="报告不存在")


@app.get("/knowledge-sources")
def knowledge_sources():
    return store.knowledge_sources


@app.get("/audit-log")
def audit_log():
    return store.audit_log


def _task(task_id: str) -> ReviewTask:
    task = store.tasks.get(task_id)
    if not task:
        raise HTTPException(status_code=404, detail="审查任务不存在")
    return task


def _documents_for_task(task_id: str) -> List[Document]:
    return [document for document in store.documents.values() if document.task_id == task_id]


def _chunks_for_task(task_id: str):
    chunks = []
    for document in _documents_for_task(task_id):
        chunks.extend(store.chunks.get(document.id, []))
    return chunks


def _parse_document(document: Document):
    try:
        chunks = parse_document_bytes(document.id, document.filename, store.document_blobs[document.id])
    except ValueError as exc:
        document.parse_status = "failed"
        document.error_message = str(exc)
        document.chunk_count = 0
        document.quality_summary = {}
        document.preview_text = ""
        raise HTTPException(status_code=400, detail=str(exc))
    document.parse_status = "parsed"
    document.error_message = ""
    document.raw_text = "\n".join(chunk.text for chunk in chunks)
    document.preview_text = document.raw_text[:1200]
    document.chunk_count = len(chunks)
    document.quality_summary = summarize_chunk_quality(chunks)
    store.chunks[document.id] = chunks
    return chunks


def _clear_task_derivatives(task_id: str):
    store.fields.pop(task_id, None)
    store.clauses.pop(task_id, None)
    store.findings.pop(task_id, None)
    store.reports.pop(task_id, None)
