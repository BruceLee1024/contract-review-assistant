#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import tempfile
import time
from pathlib import Path


BACKEND_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = BACKEND_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

_temporary_storage = tempfile.TemporaryDirectory(prefix="contract-review-baseline-")
os.environ["CONTRACT_REVIEW_ENV"] = "test"
os.environ["CONTRACT_REVIEW_DATA_DIR"] = _temporary_storage.name

from app.models import Document  # noqa: E402
from app.services.extraction import extract_contract_fields, identify_clauses, split_text_to_chunks  # noqa: E402
from app.services.knowledge import HybridKnowledgeIndex  # noqa: E402
from app.services.rules import run_review_rules  # noqa: E402
from app.store import seed_knowledge_sources  # noqa: E402


SCENARIOS = [
    {
        "id": "risk-thresholds",
        "documents": [
            (
                "合同正文",
                "第七条 进度款支付70%。质量保证金5%。人工费用每1个月拨付。结算审核期限90天。",
            )
        ],
    },
    {
        "id": "boundary-values",
        "documents": [
            (
                "合同正文",
                "第七条 进度款支付80%。质量保证金3%。人工费用每1个月拨付。结算审核期限90天。",
            )
        ],
    },
    {
        "id": "cross-document-mismatch",
        "documents": [
            (
                "合同正文",
                "第一条 发包人为甲城投，承包人为乙建设。合同金额1000万元。工程范围：道路改造工程。合同工期180天。第七条 进度款支付80%。质量保证金3%。人工费用每1个月拨付。结算审核期限90天。",
            ),
            (
                "中标通知书",
                "中标人为丙建设。合同金额900万元。工程范围：道路改造工程。合同工期180天。",
            ),
        ],
    },
    {
        "id": "missing-materials",
        "documents": [
            (
                "合同正文",
                "第七条 进度款支付80%。质量保证金3%。人工费用每1个月拨付。结算审核期限90天。",
            )
        ],
    },
]


def run_scenario(scenario):
    documents = []
    chunks = []
    for index, (document_type, text) in enumerate(scenario["documents"], start=1):
        document_id = f"{scenario['id']}-doc-{index}"
        documents.append(
            Document(
                id=document_id,
                task_id=scenario["id"],
                document_type=document_type,
                filename=f"{document_type}.txt",
                content_type="text/plain",
            )
        )
        chunks.extend(split_text_to_chunks(document_id, text))
    fields = extract_contract_fields(chunks)
    clauses = identify_clauses(chunks, task_id=scenario["id"])
    findings = run_review_rules(
        fields,
        clauses,
        HybridKnowledgeIndex(seed_knowledge_sources()),
        contract_type="施工合同",
        review_stance="甲方审查",
        task_id=scenario["id"],
        documents=documents,
    )
    return {
        "id": scenario["id"],
        "findings": sorted(
            [
                {
                    "rule_id": finding.rule_id,
                    "severity": finding.severity,
                    "title": finding.title,
                }
                for finding in findings
            ],
            key=lambda item: (item["rule_id"], item["severity"], item["title"]),
        ),
    }


def capture_baseline(iterations: int):
    scenarios = [run_scenario(scenario) for scenario in SCENARIOS]
    run_scenario(SCENARIOS[0])
    durations_ms = []
    for _ in range(iterations):
        started = time.perf_counter()
        run_scenario(SCENARIOS[0])
        durations_ms.append((time.perf_counter() - started) * 1000)
    ordered = sorted(durations_ms)
    p95_index = max(0, min(len(ordered) - 1, int((len(ordered) * 0.95) + 0.999999) - 1))
    return {
        "schema_version": "rule-behavior-v0.1",
        "disclaimer": "Synthetic regression baseline; not production accuracy.",
        "scenarios": scenarios,
        "performance": {
            "scenario_id": SCENARIOS[0]["id"],
            "warmup_iterations": 1,
            "iterations": iterations,
            "median_ms": round(statistics.median(ordered), 3),
            "p95_ms": round(ordered[p95_index], 3),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Capture the deterministic rule behavior baseline.")
    parser.add_argument("--iterations", type=int, default=30)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if args.iterations < 1:
        parser.error("--iterations must be at least 1")
    payload = capture_baseline(args.iterations)
    rendered = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    else:
        sys.stdout.write(rendered)


if __name__ == "__main__":
    try:
        main()
    finally:
        _temporary_storage.cleanup()
