from collections import Counter
from typing import List, Optional

from app.models import Document, ReviewFinding, ReviewReport, ReviewTask


SEVERITY_LABELS = {
    "red": "红色",
    "orange": "橙色",
    "yellow": "黄色",
    "blue": "蓝色",
}


def build_report(task: ReviewTask, findings: List[ReviewFinding], documents: Optional[List[Document]] = None) -> ReviewReport:
    counts = Counter(finding.severity for finding in findings)
    lines = [
        "# %s 合同审查报告" % task.project_name,
        "",
        "## 审查结论摘要",
        "- 合同类型：%s" % task.contract_type,
        "- 审查立场：%s" % task.review_stance,
        "- 问题数量：红色 %d / 橙色 %d / 黄色 %d / 蓝色 %d"
        % (counts["red"], counts["orange"], counts["yellow"], counts["blue"]),
        "- 口径：AI 辅助审查，不替代法务、审计或授权审批意见。",
        "",
        "## 材料清单",
    ]
    if documents:
        for document in documents:
            lines.append(
                "- %s：%s，状态 %s，片段 %d"
                % (document.document_type, document.filename, document.parse_status, document.chunk_count)
            )
    else:
        lines.append("- 未上传材料。")
    lines.append("")
    sections = [
        ("合规问题", "## 合规问题"),
        ("经营风险", "## 经营风险"),
        ("创效机会", "## 创效机会"),
    ]
    for category, heading in sections:
        lines.append(heading)
        category_findings = [finding for finding in findings if finding.category == category]
        if not category_findings:
            lines.append("暂无。")
            lines.append("")
            continue
        for index, finding in enumerate(category_findings, start=1):
            lines.extend(
                [
                    "%d. 【%s】%s" % (index, SEVERITY_LABELS.get(finding.severity, finding.severity), finding.title),
                    "   - 位置：%s" % finding.location,
                    "   - 原文：%s" % (finding.contract_excerpt or "未定位到原文，需人工复核"),
                    "   - 依据：%s" % finding.basis,
                    "   - 说明：%s" % finding.risk_explanation,
                    "   - 建议：%s" % finding.recommendation,
                    "   - 复核状态：%s" % finding.review_status,
                ]
            )
        lines.append("")
    lines.append("## 修改建议清单")
    for finding in findings:
        lines.append("- %s：%s" % (finding.title, finding.recommendation))
    return ReviewReport(task_id=task.id, title="%s 合同审查报告" % task.project_name, content="\n".join(lines))
