from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pydantic import BaseModel, Field


def new_id(prefix: str) -> str:
    return "%s_%s" % (prefix, uuid4().hex[:12])


class ReviewTaskCreate(BaseModel):
    project_name: str
    contract_type: str
    review_stance: str
    created_by: str


class ReviewTask(BaseModel):
    id: str = Field(default_factory=lambda: new_id("task"))
    project_name: str
    contract_type: str
    review_stance: str
    created_by: str
    status: str = "created"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class Document(BaseModel):
    id: str = Field(default_factory=lambda: new_id("doc"))
    task_id: str
    document_type: str
    filename: str
    content_type: str
    version: str = "v1"
    parse_status: str = "uploaded"
    error_message: str = ""
    chunk_count: int = 0
    quality_summary: Dict[str, Any] = Field(default_factory=dict)
    preview_text: str = ""
    raw_text: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DocumentChunk(BaseModel):
    id: str = Field(default_factory=lambda: new_id("chunk"))
    document_id: str
    sequence: int
    page: Optional[int] = None
    start_page: Optional[int] = None
    end_page: Optional[int] = None
    clause_no: Optional[str] = None
    parent_clause_no: Optional[str] = None
    chunk_type: str = "paragraph"
    heading_path: List[str] = Field(default_factory=list)
    text: str
    table_data: Optional[List[List[str]]] = None
    quality_flags: List[str] = Field(default_factory=list)
    vector_index_id: Optional[str] = None


class ExtractedClause(BaseModel):
    id: str = Field(default_factory=lambda: new_id("clause"))
    task_id: str = ""
    clause_type: str
    label: str
    evidence: DocumentChunk
    confidence: float = 0.75


class ExtractedField(BaseModel):
    id: str = Field(default_factory=lambda: new_id("field"))
    name: str
    label: str
    value: str
    value_type: str
    evidence: DocumentChunk
    confidence: float = 0.75


class KnowledgeSource(BaseModel):
    id: str = Field(default_factory=lambda: new_id("knowledge"))
    category: str
    title: str
    version: str
    effective: bool = True
    contract_types: List[str] = Field(default_factory=list)
    review_stances: List[str] = Field(default_factory=list)
    text: str
    published_at: Optional[str] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class KnowledgeCitation(BaseModel):
    source_id: str
    source_title: str
    category: str
    version: str
    snippet: str
    score: float


class ReviewRule(BaseModel):
    id: str
    name: str
    category: str = "经营风险"
    contract_types: List[str]
    review_stances: List[str] = Field(default_factory=list)
    severity: str
    risk_type: str
    basis_query: str
    suggestion_template: str
    enabled: bool = True
    rule_type: str = "parameterized"
    runtime_parameters: Dict[str, Any] = Field(default_factory=dict)
    status: str = "published"
    version: str = "v1"
    updated_by: str = "system"


class ReviewRuleCreate(BaseModel):
    id: str
    name: str
    category: str = "经营风险"
    contract_types: List[str]
    review_stances: List[str] = Field(default_factory=list)
    severity: str
    risk_type: str
    basis_query: str
    suggestion_template: str
    enabled: bool = True
    rule_type: str = "parameterized"
    runtime_parameters: Dict[str, Any] = Field(default_factory=dict)
    status: str = "draft"
    version: str = "v1"
    updated_by: str = "admin"


class ReviewRuleUpdate(BaseModel):
    name: Optional[str] = None
    category: Optional[str] = None
    contract_types: Optional[List[str]] = None
    review_stances: Optional[List[str]] = None
    severity: Optional[str] = None
    risk_type: Optional[str] = None
    basis_query: Optional[str] = None
    suggestion_template: Optional[str] = None
    enabled: Optional[bool] = None
    rule_type: Optional[str] = None
    runtime_parameters: Optional[Dict[str, Any]] = None
    status: Optional[str] = None
    version: Optional[str] = None
    updated_by: Optional[str] = None


class ReviewFinding(BaseModel):
    id: str = Field(default_factory=lambda: new_id("finding"))
    task_id: str = ""
    rule_id: str
    title: str
    category: str
    risk_type: str
    severity: str
    evidence: Optional[DocumentChunk] = None
    contract_excerpt: str = ""
    location: str = "未定位"
    citations: List[KnowledgeCitation] = Field(default_factory=list)
    basis: str = ""
    risk_explanation: str
    recommendation: str
    requires_human_review: bool = True
    review_status: str = "pending"
    reviewer_comment: str = ""
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FindingReviewUpdate(BaseModel):
    review_status: str
    reviewer_comment: str = ""


class ReviewReport(BaseModel):
    id: str = Field(default_factory=lambda: new_id("report"))
    task_id: str
    title: str
    content: str
    format: str = "txt"
    created_at: datetime = Field(default_factory=datetime.utcnow)
