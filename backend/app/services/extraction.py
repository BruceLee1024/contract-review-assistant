import re
from typing import Dict, List, Optional, Tuple

from app.models import DocumentChunk, ExtractedClause, ExtractedField


FIELD_PATTERNS = [
    (
        "owner_party",
        "发包人/采购人",
        "text",
        re.compile(r"(?:发包人|采购人|甲方)[:：为是\s]*([^，,；。\n]{2,40})"),
    ),
    (
        "contractor_party",
        "承包人/供应商",
        "text",
        re.compile(r"(?:承包人|供应商|乙方|中标人)[:：为是\s]*([^，,；。\n]{2,40})"),
    ),
    (
        "progress_payment_ratio",
        "进度款支付比例",
        "percent",
        re.compile(r"(?:进度款|工程进度款|进度支付)[\s\S]{0,120}?(\d{1,3})\s*%"),
    ),
    (
        "retention_ratio",
        "质量保证金比例",
        "percent",
        re.compile(r"(?:质量保证金|质保金)[\s\S]{0,120}?(\d{1,2})\s*%"),
    ),
    (
        "labor_fee_cycle_months",
        "人工费用拨付周期",
        "months",
        re.compile(r"(?:人工费|人工费用)[\s\S]{0,120}?(\d{1,2})\s*(?:个)?月"),
    ),
    (
        "settlement_deadline_days",
        "结算审核期限",
        "days",
        re.compile(r"(?:结算|审核)[\s\S]{0,120}?(\d{1,3})\s*(?:日|天|个工作日)"),
    ),
    (
        "contract_amount",
        "合同金额",
        "money",
        re.compile(r"(?:合同金额|合同价款|签约合同价)[\s\S]{0,120}?([0-9,.]+)\s*(?:万元|元)"),
    ),
    (
        "project_scope",
        "工程/采购范围",
        "text",
        re.compile(r"(?:工程范围|承包范围|采购范围)[：:\s]*([^。；\n]{4,120})"),
    ),
    (
        "duration_days",
        "合同工期",
        "days",
        re.compile(r"(?:合同工期|工期)[\s\S]{0,120}?(\d{1,4})\s*(?:日历天|天|日)"),
    ),
    (
        "tax_rate",
        "税率",
        "percent",
        re.compile(r"(?:税率|增值税)[\s\S]{0,120}?(\d{1,2})\s*%"),
    ),
]

CLAUSE_MARKER_RE = re.compile(
    r"(^|[\n。；;])\s*"
    r"(第[一二三四五六七八九十百千万零〇两]+条|\d+(?:\.\d+)+|(?:\d+\.)(?!\d)|（[一二三四五六七八九十百千万零〇两]+）)"
)

CLAUSE_KEYWORDS = [
    ("payment", "付款条款", ["进度款", "预付款", "支付", "付款"]),
    ("settlement", "结算条款", ["结算", "审价", "审核"]),
    ("retention", "质保金条款", ["质保金", "质量保证金"]),
    ("variation", "变更签证条款", ["变更", "签证", "现场指令"]),
    ("claim", "索赔条款", ["索赔", "工期顺延", "停窝工"]),
    ("breach", "违约责任条款", ["违约", "赔偿", "罚款"]),
    ("duration", "工期条款", ["工期", "开工", "竣工"]),
]


def extract_contract_fields(chunks: List[DocumentChunk]) -> List[ExtractedField]:
    fields: List[ExtractedField] = []
    seen = set()
    contexts = _chunk_contexts(chunks)
    for use_context in (False, True):
        for index, chunk in enumerate(chunks):
            search_text = contexts[index] if use_context else chunk.text
            _append_field_matches(fields, seen, chunk, search_text)
    return fields


def _append_field_matches(
    fields: List[ExtractedField],
    seen: set,
    chunk: DocumentChunk,
    search_text: str,
) -> None:
    for name, label, value_type, pattern in FIELD_PATTERNS:
        seen_key = (chunk.document_id, name)
        if seen_key in seen:
            continue
        match = pattern.search(search_text)
        if match:
            fields.append(
                ExtractedField(
                    name=name,
                    label=label,
                    value=match.group(1).replace(",", ""),
                    value_type=value_type,
                    confidence=0.9,
                    evidence=chunk,
                )
            )
            seen.add(seen_key)


def identify_clauses(chunks: List[DocumentChunk], task_id: str = "") -> List[ExtractedClause]:
    clauses: List[ExtractedClause] = []
    for chunk in chunks:
        for clause_type, label, keywords in CLAUSE_KEYWORDS:
            if any(keyword in chunk.text for keyword in keywords):
                clauses.append(
                    ExtractedClause(
                        task_id=task_id,
                        clause_type=clause_type,
                        label=label,
                        evidence=chunk,
                        confidence=0.8,
                    )
                )
                break
    return clauses


def detect_clause_no(text: str) -> Optional[str]:
    match = re.match(
        r"\s*(第[一二三四五六七八九十百千万零〇两]+条|\d+(?:\.\d+)+|(?:\d+\.)(?!\d)|（[一二三四五六七八九十百千万零〇两]+）)",
        text,
    )
    if match:
        return match.group(1).rstrip(".")
    return None


def split_text_to_chunks(document_id: str, text: str, page: Optional[int] = None) -> List[DocumentChunk]:
    normalized = _normalize_contract_text(text)
    spans = _clause_spans(normalized)
    chunks: List[DocumentChunk] = []
    sequence = 1
    heading_path: List[str] = []
    last_by_level: Dict[int, str] = {}

    if spans:
        first_start = spans[0][0]
        for paragraph in _fallback_paragraphs(normalized[:first_start]):
            chunks.append(
                _build_chunk(document_id, sequence, paragraph, page, "paragraph", None, None, heading_path)
            )
            sequence += 1
        for start, end in spans:
            clause_text = normalized[start:end].strip()
            clause_no = detect_clause_no(clause_text)
            level = _clause_level(clause_no)
            parent_clause_no = _parent_clause_no(clause_no, level, last_by_level)
            if clause_no and level:
                last_by_level[level] = clause_no
                for stale_level in [key for key in last_by_level if key > level]:
                    last_by_level.pop(stale_level, None)
            if clause_no and level == 1:
                heading_path = [_heading_label(clause_text)]
            elif parent_clause_no and heading_path:
                heading_path = heading_path[:]
            chunks.append(
                _build_chunk(
                    document_id,
                    sequence,
                    clause_text,
                    page,
                    "clause",
                    clause_no,
                    parent_clause_no,
                    heading_path,
                )
            )
            sequence += 1
        return chunks

    paragraphs = _fallback_paragraphs(normalized)
    chunks: List[DocumentChunk] = []
    for index, paragraph in enumerate(paragraphs, start=1):
        chunks.append(
            _build_chunk(document_id, index, paragraph, page, "paragraph", detect_clause_no(paragraph), None, [])
        )
    return chunks


def best_chunk_for_keywords(chunks: List[DocumentChunk], keywords: List[str]) -> Tuple[Optional[DocumentChunk], int]:
    best: Optional[DocumentChunk] = None
    best_score = 0
    for chunk in chunks:
        score = sum(1 for keyword in keywords if keyword in chunk.text)
        if score > best_score:
            best = chunk
            best_score = score
    return best, best_score


def summarize_chunk_quality(chunks: List[DocumentChunk]) -> dict:
    chunk_count = len(chunks)
    clause_chunk_count = sum(1 for chunk in chunks if chunk.chunk_type == "clause")
    numbered_chunk_count = sum(1 for chunk in chunks if chunk.clause_no)
    short_fragment_count = sum(1 for chunk in chunks if "short_fragment" in chunk.quality_flags)
    possible_split_count = sum(1 for chunk in chunks if "possible_split" in chunk.quality_flags)
    topic_hits = {
        label: any(keyword in chunk.text for chunk in chunks for keyword in keywords)
        for label, _, keywords in CLAUSE_KEYWORDS
    }
    missing_key_topics = [label for label, found in topic_hits.items() if not found]
    return {
        "chunk_count": chunk_count,
        "clause_chunk_count": clause_chunk_count,
        "numbered_chunk_count": numbered_chunk_count,
        "numbered_ratio": round(numbered_chunk_count / chunk_count, 2) if chunk_count else 0,
        "short_fragment_count": short_fragment_count,
        "possible_split_count": possible_split_count,
        "missing_key_topics": missing_key_topics,
    }


def _normalize_contract_text(text: str) -> str:
    lines = [line.strip() for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n")]
    merged: List[str] = []
    for line in lines:
        if not line:
            continue
        if merged and not detect_clause_no(line) and not merged[-1].endswith(("。", "；", ";", "：", ":", "！", "？")):
            merged[-1] = "%s%s" % (merged[-1], line)
        else:
            merged.append(line)
    return "\n".join(merged).strip()


def _clause_spans(text: str) -> List[Tuple[int, int]]:
    matches = list(CLAUSE_MARKER_RE.finditer(text))
    spans: List[Tuple[int, int]] = []
    for index, match in enumerate(matches):
        start = match.start(2)
        end = matches[index + 1].start(2) if index + 1 < len(matches) else len(text)
        spans.append((start, end))
    return spans


def _fallback_paragraphs(text: str) -> List[str]:
    return [part.strip() for part in re.split(r"\n{1,}", text) if part.strip()]


def _build_chunk(
    document_id: str,
    sequence: int,
    text: str,
    page: Optional[int],
    chunk_type: str,
    clause_no: Optional[str],
    parent_clause_no: Optional[str],
    heading_path: List[str],
    table_data: Optional[List[List[str]]] = None,
) -> DocumentChunk:
    flags: List[str] = []
    if not clause_no and chunk_type != "table_row":
        flags.append("no_clause_number")
    if len(text) < 18:
        flags.append("short_fragment")
    if text and not text.endswith(("。", "；", ";", "：", ":", "！", "？")) and chunk_type == "paragraph":
        flags.append("possible_split")
    return DocumentChunk(
        document_id=document_id,
        sequence=sequence,
        page=page,
        start_page=page,
        end_page=page,
        clause_no=clause_no,
        parent_clause_no=parent_clause_no,
        chunk_type=chunk_type,
        heading_path=heading_path.copy(),
        text=text,
        table_data=table_data,
        quality_flags=flags,
    )


def _clause_level(clause_no: Optional[str]) -> Optional[int]:
    if not clause_no:
        return None
    if clause_no.startswith("第") and clause_no.endswith("条"):
        return 1
    if clause_no.startswith("（"):
        return 2
    if "." in clause_no:
        return clause_no.count(".") + 1
    if clause_no.isdigit():
        return 1
    return None


def _parent_clause_no(clause_no: Optional[str], level: Optional[int], last_by_level: Dict[int, str]) -> Optional[str]:
    if not clause_no or not level or level == 1:
        return None
    if "." in clause_no:
        return ".".join(clause_no.split(".")[:-1])
    return last_by_level.get(level - 1)


def _heading_label(text: str) -> str:
    first_sentence = re.split(r"[。；;\n]", text, maxsplit=1)[0]
    return first_sentence[:80]


def _chunk_contexts(chunks: List[DocumentChunk]) -> List[str]:
    contexts: List[str] = []
    for index, chunk in enumerate(chunks):
        parts = [chunk.text]
        if index > 0 and _related_chunks(chunk, chunks[index - 1]):
            parts.insert(0, chunks[index - 1].text)
        if index + 1 < len(chunks) and _related_chunks(chunk, chunks[index + 1]):
            parts.append(chunks[index + 1].text)
        contexts.append("\n".join(parts))
    return contexts


def _related_chunks(chunk: DocumentChunk, other: DocumentChunk) -> bool:
    if chunk.document_id != other.document_id:
        return False
    if chunk.parent_clause_no and chunk.parent_clause_no in {other.clause_no, other.parent_clause_no}:
        return True
    if other.parent_clause_no and other.parent_clause_no in {chunk.clause_no, chunk.parent_clause_no}:
        return True
    return abs(chunk.sequence - other.sequence) == 1
