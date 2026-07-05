from io import BytesIO
from typing import List

from app.models import DocumentChunk
from app.services.extraction import detect_clause_no, split_text_to_chunks


def parse_document_bytes(document_id: str, filename: str, data: bytes) -> List[DocumentChunk]:
    suffix = filename.lower().rsplit(".", 1)[-1] if "." in filename else "txt"
    if not data:
        raise ValueError("空文件无法解析")
    if suffix == "txt":
        return split_text_to_chunks(document_id, data.decode("utf-8", errors="ignore"))
    if suffix == "pdf":
        return _parse_pdf(document_id, data)
    if suffix == "docx":
        return _parse_docx(document_id, data)
    if suffix == "xlsx":
        return _parse_xlsx(document_id, data)
    raise ValueError("暂不支持该文件类型；第一版支持 PDF、DOCX、XLSX、TXT，不支持扫描件 OCR。")


def _parse_pdf(document_id: str, data: bytes) -> List[DocumentChunk]:
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(data))
    chunks: List[DocumentChunk] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        chunks.extend(split_text_to_chunks(document_id, text, page=page_number))
    chunks = _merge_page_continuations(chunks)
    _renumber(chunks)
    if not chunks:
        raise ValueError("未提取到可复制文本，疑似扫描件；第一版暂不支持 OCR。")
    return chunks


def _parse_docx(document_id: str, data: bytes) -> List[DocumentChunk]:
    from docx import Document as DocxDocument

    doc = DocxDocument(BytesIO(data))
    text_parts: List[str] = []
    chunks: List[DocumentChunk] = []
    heading_path: List[str] = []
    for paragraph in doc.paragraphs:
        text = paragraph.text.strip()
        if not text:
            continue
        if _looks_like_heading(paragraph, text):
            heading_path = [text]
        text_parts.append(text)
    if text_parts:
        chunks.extend(split_text_to_chunks(document_id, "\n".join(text_parts)))
        if heading_path:
            for chunk in chunks:
                if not chunk.heading_path:
                    chunk.heading_path = heading_path.copy()
    sequence = len(chunks) + 1
    for table in doc.tables:
        rows = [[cell.text.strip() for cell in row.cells] for row in table.rows]
        table_chunks = semantic_table_chunks(document_id, rows, sequence, heading_path)
        chunks.extend(table_chunks)
        sequence += len(table_chunks)
    if not chunks:
        raise ValueError("DOCX 未提取到正文内容。")
    return chunks


def _parse_xlsx(document_id: str, data: bytes) -> List[DocumentChunk]:
    from openpyxl import load_workbook

    workbook = load_workbook(BytesIO(data), data_only=True)
    chunks: List[DocumentChunk] = []
    sequence = 1
    for sheet in workbook.worksheets:
        rows = [
            [str(value).strip() if value is not None else "" for value in row]
            for row in sheet.iter_rows(values_only=True)
        ]
        sheet_chunks = semantic_table_chunks(document_id, rows, sequence, [sheet.title])
        chunks.extend(sheet_chunks)
        sequence += len(sheet_chunks)
    if not chunks:
        raise ValueError("XLSX 未提取到有效单元格内容。")
    return chunks


def semantic_table_chunks(
    document_id: str,
    rows: List[List[str]],
    sequence_start: int,
    heading_path: List[str],
) -> List[DocumentChunk]:
    clean_rows = [[cell.strip() for cell in row] for row in rows if any(cell.strip() for cell in row)]
    if not clean_rows:
        return []
    headers = clean_rows[0]
    data_rows = clean_rows[1:] if len(clean_rows) > 1 else clean_rows
    chunks: List[DocumentChunk] = []
    for offset, row in enumerate(data_rows):
        cells = []
        for index, value in enumerate(row):
            if not value:
                continue
            header = headers[index] if index < len(headers) and headers[index] else "列%d" % (index + 1)
            cells.append("%s：%s" % (header, value))
        if not cells:
            continue
        text = "；".join(cells)
        chunks.append(
            DocumentChunk(
                document_id=document_id,
                sequence=sequence_start + len(chunks),
                heading_path=heading_path.copy(),
                clause_no=detect_clause_no(text),
                chunk_type="table_row",
                text=text,
                table_data=[headers, row],
                quality_flags=[],
            )
        )
    return chunks


def _looks_like_heading(paragraph, text: str) -> bool:
    if paragraph.style and paragraph.style.name.startswith("Heading"):
        return True
    if detect_clause_no(text):
        return False
    if len(text) <= 30 and any(keyword in text for keyword in ["合同", "条款", "价款", "支付", "工期", "结算"]):
        return True
    if paragraph.alignment == 1 and len(text) <= 40:
        return True
    return False


def _merge_page_continuations(chunks: List[DocumentChunk]) -> List[DocumentChunk]:
    merged: List[DocumentChunk] = []
    for chunk in chunks:
        if (
            merged
            and chunk.chunk_type == "paragraph"
            and not chunk.clause_no
            and merged[-1].chunk_type == "clause"
            and merged[-1].end_page is not None
            and chunk.page == merged[-1].end_page + 1
        ):
            merged[-1].text = "%s\n%s" % (merged[-1].text, chunk.text)
            merged[-1].end_page = chunk.page
            merged[-1].page = merged[-1].start_page
            continue
        merged.append(chunk)
    return merged


def _renumber(chunks: List[DocumentChunk]) -> None:
    for index, chunk in enumerate(chunks, start=1):
        chunk.sequence = index
