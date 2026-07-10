#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import shutil
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document as WordDocument
from PIL import Image, ImageDraw
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfgen import canvas


ROOT_DIR = Path(__file__).resolve().parents[2]
PRODUCT_DIR = ROOT_DIR / "docs" / "product"
DATASET_DIR = ROOT_DIR / "evaluation" / "golden-v0.1"
CONTRACT_DIR = DATASET_DIR / "contracts"

CONTRACT_TYPES = ["施工总承包", "专业分包", "材料设备采购"]
STANCES = ["甲方审查", "乙方审查"]
ALL_MATERIALS = ["合同正文", "招标文件", "投标文件", "中标通知书", "合同范本"]

SOURCES = [
    {
        "source_id": "SRC-CIVIL-CODE",
        "title": "中华人民共和国民法典（建设工程合同及相关章节）",
        "issuer": "全国人民代表大会",
        "document_no": "中华人民共和国主席令第四十五号",
        "version": "2020-05-28",
        "effective_from": "2021-01-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": CONTRACT_TYPES,
        "url": "https://wb.flk.npc.gov.cn/flfg/PDF/bd53dd912c1048f2aecbaa229238334b.pdf",
        "content_sha256": None,
        "retrieval_status": "official_url_verified_tls_certificate_expired_for_cli_download",
    },
    {
        "source_id": "SRC-TENDER-REGULATION",
        "title": "中华人民共和国招标投标法实施条例",
        "issuer": "国务院",
        "document_no": "国务院令第613号（历次修订）",
        "version": "2019-03-02",
        "effective_from": "2012-02-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": CONTRACT_TYPES,
        "url": "https://xzfg.moj.gov.cn/front/law/detail?LawID=1154",
        "content_sha256": "3ed14ae781f6b2144cfab7fbb1a3cc7c288345f31f92c6f32685d4209cd29cf8",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-GF-CONSTRUCTION",
        "title": "建设工程施工合同（示范文本）GF-2017-0201",
        "issuer": "住房城乡建设部、原工商总局",
        "document_no": "GF-2017-0201",
        "version": "2017",
        "effective_from": "2017-10-01",
        "effective_to": None,
        "status": "effective_reference",
        "applicable_contract_types": ["施工总承包"],
        "url": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2025/art_9e68efb0f9064752bcdf79df20767be5.html",
        "content_sha256": None,
        "retrieval_status": "official_page_references_current_model_text",
    },
    {
        "source_id": "SRC-GF-SUBCONTRACT",
        "title": "建设工程施工专业分包合同（示范文本）GF-2003-0213",
        "issuer": "原建设部、原工商总局",
        "document_no": "GF-2003-0213",
        "version": "2003",
        "effective_from": "2003-01-01",
        "effective_to": None,
        "status": "effective_reference",
        "applicable_contract_types": ["专业分包"],
        "url": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2025/art_9e68efb0f9064752bcdf79df20767be5.html",
        "content_sha256": None,
        "retrieval_status": "official_page_references_current_model_text",
    },
    {
        "source_id": "SRC-NDRC-PROCUREMENT",
        "title": "标准设备采购招标文件、标准材料采购招标文件",
        "issuer": "国家发展改革委等九部门",
        "document_no": "发改法规〔2017〕1606号",
        "version": "2017",
        "effective_from": "2018-01-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": ["材料设备采购"],
        "url": "https://www.ndrc.gov.cn/xxgk/zcfb/tz/201709/t20170912_962555.html",
        "content_sha256": "1343886697edb21af04db99025c2b3f3de405637e54049d597f1de172474984b",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-PAYMENT-183",
        "title": "关于完善建设工程价款结算有关办法的通知",
        "issuer": "财政部、住房城乡建设部",
        "document_no": "财建〔2022〕183号",
        "version": "2022-06-14",
        "effective_from": "2022-08-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": ["施工总承包", "专业分包"],
        "url": "https://jjs.mof.gov.cn/zhengcefagui/202206/t20220630_3823577.htm",
        "content_sha256": "8de6cef712ff67b5c518a001708ea649f22a126089c158602d3d56f9d1bdb308",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-QUALITY-138",
        "title": "建设工程质量保证金管理办法",
        "issuer": "住房城乡建设部、财政部",
        "document_no": "建质〔2017〕138号",
        "version": "2017-06-20",
        "effective_from": "2017-07-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": ["施工总承包", "专业分包"],
        "url": "https://www.mof.gov.cn/zhengwuxinxi/caizhengxinwen/201707/t20170706_2639414.htm",
        "content_sha256": "9544cfbc7d014b4ca14ae931acdfc619c696f73a0dcd30c1dda0f32ea552177d",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-WAGE-REGULATION",
        "title": "保障农民工工资支付条例",
        "issuer": "国务院",
        "document_no": "国务院令第724号",
        "version": "2019-12-30",
        "effective_from": "2020-05-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": ["施工总承包", "专业分包"],
        "url": "https://fgs.moa.gov.cn/flfg/202002/t20200217_6337189.htm",
        "content_sha256": "98b8ee4a1027dab9188b1fa802520bba255ae89cd688df0090fa5b17284fd21e",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-WAGE-GUARANTEE",
        "title": "工程建设领域农民工工资保证金规定",
        "issuer": "人力资源社会保障部等七部门",
        "document_no": "人社部发〔2021〕65号",
        "version": "2021-08-17",
        "effective_from": "2021-11-01",
        "effective_to": None,
        "status": "effective",
        "applicable_contract_types": ["施工总承包", "专业分包"],
        "url": "https://chinajob.mohrss.gov.cn/h5/c/2021-09-09/323060.shtml",
        "content_sha256": "7a9bd14c8170ba1f41fc410a23a9bb75b944827562c08d8cb93b95815d76154d",
        "retrieval_status": "downloaded_and_hashed",
    },
    {
        "source_id": "SRC-2025-DRAFTS-FORBIDDEN",
        "title": "三个建设工程合同示范文本（征求意见稿）",
        "issuer": "住房城乡建设部建筑市场监管司",
        "document_no": "公开征求意见稿",
        "version": "2025-07-09",
        "effective_from": None,
        "effective_to": None,
        "status": "draft_forbidden_as_effective_basis",
        "applicable_contract_types": ["施工总承包", "专业分包"],
        "url": "https://www.mohurd.gov.cn/gongkai/zc/wjk/art/2025/art_9e68efb0f9064752bcdf79df20767be5.html",
        "content_sha256": None,
        "retrieval_status": "official_url_verified_empty_reply_for_cli_download",
    },
]

RULE_SPECS = [
    ("PB-COM-001", "主体资质与授权", "common", "合规", "high", "absolute_redline"),
    ("PB-COM-002", "合同范围与责任边界", "common", "履约", "high", "conditional_redline"),
    ("PB-COM-003", "合同价款与组成", "common", "财务", "high", "conditional_redline"),
    ("PB-COM-004", "税率发票与价税口径", "common", "财务", "medium", "negotiable"),
    ("PB-COM-005", "付款比例与付款条件", "common", "经营", "high", "conditional_redline"),
    ("PB-COM-006", "结算程序与审核期限", "common", "经营", "high", "conditional_redline"),
    ("PB-COM-007", "质量保证金比例与返还", "common", "财务", "medium", "negotiable"),
    ("PB-COM-008", "履约及预付款担保", "common", "财务", "medium", "negotiable"),
    ("PB-COM-009", "工期起算与顺延", "common", "履约", "high", "conditional_redline"),
    ("PB-COM-010", "质量标准与验收", "common", "履约", "high", "conditional_redline"),
    ("PB-COM-011", "变更指令签证与计价", "common", "经营", "high", "conditional_redline"),
    ("PB-COM-012", "索赔通知与证据", "common", "经营", "medium", "negotiable"),
    ("PB-COM-013", "违约责任对等与上限", "common", "法律", "high", "conditional_redline"),
    ("PB-COM-014", "责任限制与赔偿范围", "common", "法律", "high", "conditional_redline"),
    ("PB-COM-015", "保险与风险转移", "common", "履约", "medium", "negotiable"),
    ("PB-COM-016", "争议解决与管辖", "common", "法律", "medium", "negotiable"),
    ("PB-COM-017", "审计与最终结算", "common", "管理", "high", "conditional_redline"),
    ("PB-COM-018", "招采结果及范本一致性", "common", "合规", "high", "absolute_redline"),
    ("PB-CON-001", "工资专户与人工费拨付", "construction", "合规", "high", "absolute_redline"),
    ("PB-CON-002", "施工安全责任", "construction", "履约", "high", "conditional_redline"),
    ("PB-CON-003", "现场条件图纸与发包人配合", "construction", "履约", "medium", "negotiable"),
    ("PB-CON-004", "计量与进度确认", "construction", "经营", "high", "conditional_redline"),
    ("PB-CON-005", "竣工交付与缺陷责任", "construction", "履约", "medium", "negotiable"),
    ("PB-SUB-001", "合法分包与分包范围", "subcontract", "合规", "high", "absolute_redline"),
    ("PB-SUB-002", "背靠背条款风险", "subcontract", "经营", "high", "conditional_redline"),
    ("PB-SUB-003", "业主付款联动", "subcontract", "财务", "high", "conditional_redline"),
    ("PB-SUB-004", "人员管理与主合同义务传导", "subcontract", "管理", "medium", "negotiable"),
    ("PB-PRO-001", "规格型号数量与技术标准", "procurement", "履约", "high", "conditional_redline"),
    ("PB-PRO-002", "交付所有权与风险转移", "procurement", "法律", "high", "conditional_redline"),
    ("PB-PRO-003", "检验验收与拒收", "procurement", "履约", "high", "conditional_redline"),
    ("PB-PRO-004", "质保售后与备品备件", "procurement", "履约", "medium", "negotiable"),
    ("PB-PRO-005", "调价与延迟供货责任", "procurement", "经营", "medium", "negotiable"),
]


def rule_contract_types(scope_group: str):
    return {
        "common": CONTRACT_TYPES,
        "construction": ["施工总承包"],
        "subcontract": ["专业分包"],
        "procurement": ["材料设备采购"],
    }[scope_group]


def rule_sources(rule_id: str, scope_group: str):
    if rule_id == "PB-COM-005":
        return ["SRC-CIVIL-CODE", "SRC-PAYMENT-183"]
    if rule_id == "PB-COM-007":
        return ["SRC-QUALITY-138", "SRC-PAYMENT-183"]
    if rule_id == "PB-CON-001":
        return ["SRC-WAGE-REGULATION", "SRC-WAGE-GUARANTEE"]
    if scope_group == "construction":
        return ["SRC-CIVIL-CODE", "SRC-GF-CONSTRUCTION"]
    if scope_group == "subcontract":
        return ["SRC-CIVIL-CODE", "SRC-GF-SUBCONTRACT"]
    if scope_group == "procurement":
        return ["SRC-CIVIL-CODE", "SRC-NDRC-PROCUREMENT"]
    if rule_id == "PB-COM-018":
        return ["SRC-TENDER-REGULATION", "SRC-GF-CONSTRUCTION", "SRC-NDRC-PROCUREMENT"]
    return ["SRC-CIVIL-CODE"]


def build_rules():
    rules = []
    for rule_id, name, scope_group, category, severity, decision_class in RULE_SPECS:
        trigger = f"合同在“{name}”方面缺失、矛盾、明显单方化，或与已登记有效依据不一致。"
        if rule_id == "PB-COM-005":
            trigger = "国企建设工程进度款比例低于已完工程价款的80%，或付款条件缺少可验证节点与逾期责任。"
        elif rule_id == "PB-COM-007":
            trigger = "建设工程质量保证金比例超过3%，或未明确缺陷责任期、返还期限和保函替代。"
        elif rule_id == "PB-CON-001":
            trigger = "人工费用拨付周期超过1个月，或未约定工资专户、实名制和总包代发安排。"
        rules.append(
            {
                "rule_id": rule_id,
                "version": "v0.1",
                "name": name,
                "scope_group": scope_group,
                "contract_types": rule_contract_types(scope_group),
                "review_stances": STANCES,
                "materials": ALL_MATERIALS,
                "category": category,
                "severity": severity,
                "decision_class": decision_class,
                "trigger": trigger,
                "exceptions": "存在适用的专用条款、依法批准的例外或足以消除风险的补充证据时，转人工确认。",
                "preferred_clause": f"应完整、对等并可执行地约定{name}，明确责任主体、条件、时限、证据和违约后果。",
                "fallback_clause": f"如不能采用首选方案，至少补充{name}的最低执行条件，并履行偏离审批。",
                "prohibited_position": f"不得接受完全缺失{name}、责任无限扩大或权利救济被实质排除的条款。",
                "approval_role": "法务负责人+业务授权人" if severity == "high" else "合同负责人",
                "basis_sources": rule_sources(rule_id, scope_group),
                "evidence_requirements": ["合同原文条款", "适用材料版本", "有效依据来源"],
                "positive_example": f"条款缺失或显著不利，触发“{name}”审查。",
                "negative_example": f"条款已完整约定“{name}”且与有效依据一致，不触发风险。",
                "status": "candidate",
            }
        )
    return rules


FAMILIES = [
    ("F01", "dev", ["施工总承包", "专业分包"]),
    ("F02", "dev", ["施工总承包", "材料设备采购"]),
    ("F03", "dev", ["施工总承包", "施工总承包"]),
    ("F04", "dev", ["专业分包", "材料设备采购"]),
    ("F05", "dev", ["施工总承包", "专业分包"]),
    ("F06", "dev", ["材料设备采购", "施工总承包"]),
    ("F07", "validation", ["施工总承包", "专业分包"]),
    ("F08", "validation", ["材料设备采购", "专业分包"]),
    ("F09", "test", ["施工总承包", "材料设备采购"]),
    ("F10", "test", ["材料设备采购", "专业分包"]),
]
FORMATS = ["docx"] * 8 + ["pdf"] * 6 + ["txt"] * 6


def contract_text(contract_id: str, contract_type: str, variant_index: int, image_pdf: bool):
    risky = variant_index % 2 == 0
    lines = [
        f"{contract_id} {contract_type}构造样本",
        "说明：本文件为评测用原创构造合同，不是真实项目合同，也不构成法律意见。",
        "第一条 合同主体：甲方为示例建设集团，乙方为示例工程公司，签署人应持有效授权。",
        "第二条 工作范围：按附件工程量清单及技术标准执行，附件与正文冲突时应书面确认优先顺序。",
        f"第三条 合同价款：暂定含税价人民币{900 + variant_index * 25}万元，税率9%。",
        f"第四条 付款：进度款支付比例为{'70' if risky else '80'}%，审核通过后30日内支付。",
        f"第五条 质量保证金：按结算价的{'5' if risky else '3'}%预留，缺陷责任期满后申请返还。",
        "第六条 工期与交付：开工通知后180日完成，因甲方原因延误应办理顺延确认。",
        "第七条 变更签证：变更应有书面指令，明确计价方式、提交时限和确认后果。",
        "第八条 索赔：受影响方应在事件发生后提交通知和证据，合理费用及工期依法依约处理。",
        "第九条 验收：按合同技术标准组织验收，不合格部分应限期修复或更换。",
        "第十条 违约：双方对逾期付款、逾期交付分别承担责任，赔偿以可证明损失为基础。",
        "第十一条 争议解决：先协商，协商不成向项目所在地有管辖权的人民法院起诉。",
    ]
    if contract_type in {"施工总承包", "专业分包"}:
        lines.append(f"第十二条 工资支付：人工费用每{'2' if risky else '1'}个月拨付，执行专户和实名制管理。")
    if contract_type == "专业分包":
        lines.append("第十三条 分包：不得转包或违法再分包，主合同相关义务应在附件中明确传导。")
    if contract_type == "材料设备采购":
        lines.append("第十二条 采购交付：规格、数量、到货检验、拒收、风险转移和售后服务按供货清单执行。")
    if image_pdf:
        lines.append("SCAN SAMPLE: IMAGE ONLY; OCR OR HUMAN REVIEW REQUIRED.")
    return "\n".join(lines) + "\n"


def write_docx(path: Path, text: str):
    document = WordDocument()
    for index, line in enumerate(text.splitlines()):
        if index == 0:
            document.add_heading(line, level=1)
        else:
            document.add_paragraph(line)
    document.save(path)


def write_pdf(path: Path, text: str, image_only: bool):
    if image_only:
        image_path = path.with_suffix(".png")
        image = Image.new("RGB", (1240, 1754), "white")
        draw = ImageDraw.Draw(image)
        draw.text((90, 100), "CONTRACT SCAN SAMPLE", fill="black")
        draw.text((90, 170), "IMAGE ONLY - OCR OR HUMAN REVIEW REQUIRED", fill="black")
        draw.text((90, 240), path.stem, fill="black")
        image.save(image_path)
        pdf = canvas.Canvas(str(path), pagesize=(595, 842))
        pdf.drawImage(str(image_path), 36, 36, width=523, height=770)
        pdf.save()
        image_path.unlink()
        return
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    pdf = canvas.Canvas(str(path))
    pdf.setFont("STSong-Light", 11)
    y = 800
    for line in text.splitlines():
        for start in range(0, len(line), 42):
            if y < 50:
                pdf.showPage()
                pdf.setFont("STSong-Light", 11)
                y = 800
            pdf.drawString(45, y, line[start : start + 42])
            y -= 18
    pdf.save()


def sha256(path: Path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_json(path: Path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def write_jsonl(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n" for row in rows), encoding="utf-8")


def build_contracts():
    if CONTRACT_DIR.exists():
        shutil.rmtree(CONTRACT_DIR)
    CONTRACT_DIR.mkdir(parents=True)
    contracts = []
    index = 0
    for family_id, split, types in FAMILIES:
        for variant, contract_type in enumerate(types, start=1):
            contract_id = f"CTR-{index + 1:03d}"
            file_format = FORMATS[index]
            image_pdf = file_format == "pdf" and index in {12, 13}
            path = CONTRACT_DIR / f"{contract_id}.{file_format}"
            text = contract_text(contract_id, contract_type, index, image_pdf)
            if file_format == "docx":
                write_docx(path, text)
            elif file_format == "pdf":
                write_pdf(path, text, image_pdf)
            else:
                path.write_text(text, encoding="utf-8")
            contracts.append(
                {
                    "contract_id": contract_id,
                    "family_id": family_id,
                    "variant": variant,
                    "contract_type": contract_type,
                    "review_stances": STANCES,
                    "split": split,
                    "format": file_format,
                    "is_image_pdf": image_pdf,
                    "relative_path": str(path.relative_to(DATASET_DIR)),
                    "sha256": sha256(path),
                    "provenance": "public_template_structure_and_original_constructed_clauses",
                }
            )
            index += 1
    return contracts


DIFFICULTIES = {
    "knowledge": [("no_answer", 14), ("easy", 20), ("paraphrase", 15), ("multi_condition", 10), ("cross_document", 5), ("table", 4), ("ocr_noise", 2)],
    "contract_evidence": [("easy", 20), ("paraphrase", 15), ("multi_condition", 10), ("cross_document", 10), ("table", 10), ("ocr_noise", 5)],
    "finding": [("easy", 20), ("paraphrase", 10), ("multi_condition", 10), ("cross_document", 10), ("table", 6), ("ocr_noise", 4)],
}
TYPE_COUNTS = {"knowledge": 70, "contract_evidence": 70, "finding": 60}
SPLIT_COUNTS_BY_TYPE = {
    "knowledge": ["dev"] * 42 + ["validation"] * 14 + ["test"] * 14,
    "contract_evidence": ["dev"] * 42 + ["validation"] * 14 + ["test"] * 14,
    "finding": ["dev"] * 36 + ["validation"] * 12 + ["test"] * 12,
}


def expanded_difficulties(case_type: str):
    return [name for name, count in DIFFICULTIES[case_type] for _ in range(count)]


def build_cases(rules, contracts):
    contracts_by_split = defaultdict(list)
    for contract in contracts:
        contracts_by_split[contract["split"]].append(contract)
    cases = []
    occurrence = Counter()
    global_index = 0
    for case_type, count in TYPE_COUNTS.items():
        difficulties = expanded_difficulties(case_type)
        for local_index in range(count):
            rule = rules[global_index % len(rules)]
            occurrence[rule["rule_id"]] += 1
            occurrence_number = occurrence[rule["rule_id"]]
            coverage_role = "positive" if occurrence_number == 1 else "negative" if occurrence_number == 2 else "support"
            split = SPLIT_COUNTS_BY_TYPE[case_type][local_index]
            contract = contracts_by_split[split][local_index % len(contracts_by_split[split])]
            difficulty = difficulties[local_index]
            expected_trigger = None
            if case_type == "finding":
                expected_trigger = local_index < 40
            no_answer = case_type == "knowledge" and difficulty == "no_answer"
            cases.append(
                {
                    "case_id": f"CASE-{global_index + 1:04d}",
                    "dataset_id": "contract-review-golden",
                    "dataset_version": "golden-v0.1-candidate",
                    "split": split,
                    "case_type": case_type,
                    "query_text": f"核验“{rule['name']}”在{contract['contract_type']}中的证据、依据与是否触发。",
                    "query_variant_type": difficulty,
                    "contract_id": contract["contract_id"],
                    "contract_type": contract["contract_type"],
                    "review_stance": STANCES[(global_index // len(rules)) % 2],
                    "jurisdiction": "中国大陆-全国",
                    "as_of_date": "2026-07-10",
                    "rule_id": rule["rule_id"],
                    "risk_type": rule["category"],
                    "severity_weight": {"high": 4, "medium": 3, "low": 2, "info": 1}[rule["severity"]],
                    "difficulty": difficulty,
                    "candidate_source_ids": ["SRC-2025-DRAFTS-FORBIDDEN"] if no_answer else rule["basis_sources"],
                    "expected_chunk_ids": [],
                    "forbidden_chunk_ids": ["SRC-2025-DRAFTS-FORBIDDEN"] if no_answer else [],
                    "expected_source_span": None,
                    "annotation_status": "unlabeled",
                    "adjudication_status": "pending",
                    "guideline_version": "guideline-v0.1-candidate",
                    "provenance": "expert_constructed",
                    "no_answer": no_answer,
                    "expected_trigger": expected_trigger,
                    "coverage_role": coverage_role,
                }
            )
            global_index += 1
    coverage = defaultdict(set)
    for case in cases:
        coverage[case["rule_id"]].add(case["coverage_role"])
    for rule in rules:
        candidates = [case for case in cases if case["rule_id"] == rule["rule_id"] and case["difficulty"] != "easy" and case["coverage_role"] == "support"]
        if candidates:
            candidates[0]["coverage_role"] = "difficult"
    return cases


def build_calibration(rules, contracts):
    dev_contracts = [contract for contract in contracts if contract["split"] == "dev"]
    rows = []
    for index in range(20):
        rule = rules[index]
        contract = dev_contracts[index % len(dev_contracts)]
        rows.append(
            {
                "case_id": f"CAL-{index + 1:03d}",
                "dataset_version": "golden-v0.0-calibration",
                "split": "calibration",
                "case_type": ["knowledge", "contract_evidence", "finding"][index % 3],
                "contract_id": contract["contract_id"],
                "contract_type": contract["contract_type"],
                "review_stance": STANCES[index % 2],
                "rule_id": rule["rule_id"],
                "difficulty": ["easy", "paraphrase", "multi_condition", "cross_document", "table"][index % 5],
                "question": f"共同讨论“{rule['name']}”的等级、相关性、证据范围和人工转交条件。",
                "annotation_status": "calibration_pending",
                "guideline_version": "guideline-v0.1-candidate",
                "provenance": "expert_constructed",
            }
        )
    return rows


def main():
    PRODUCT_DIR.mkdir(parents=True, exist_ok=True)
    DATASET_DIR.mkdir(parents=True, exist_ok=True)
    rules = build_rules()
    write_jsonl(PRODUCT_DIR / "playbook-rules-v0.1.jsonl", rules)
    write_json(
        DATASET_DIR / "sources-manifest.json",
        {
            "manifest_version": "sources-v0.1",
            "jurisdiction": "中国大陆-全国",
            "verified_at": "2026-07-10",
            "hash_policy": "Byte hashes are recorded only when downloaded through valid TLS; unavailable hashes remain null.",
            "sources": SOURCES,
        },
    )
    contracts = build_contracts()
    write_json(DATASET_DIR / "contracts-manifest.json", {"contracts": contracts})
    write_json(
        DATASET_DIR / "contract-family-splits.json",
        {"families": [{"family_id": family_id, "split": split, "contract_types": types} for family_id, split, types in FAMILIES]},
    )
    cases = build_cases(rules, contracts)
    calibration = build_calibration(rules, contracts)
    write_jsonl(DATASET_DIR / "golden-v0.1-candidate.jsonl", cases)
    write_jsonl(DATASET_DIR / "golden-v0.0-calibration.jsonl", calibration)
    content_hash = hashlib.sha256(
        (PRODUCT_DIR / "playbook-rules-v0.1.jsonl").read_bytes()
        + (DATASET_DIR / "contracts-manifest.json").read_bytes()
        + (DATASET_DIR / "golden-v0.1-candidate.jsonl").read_bytes()
    ).hexdigest()
    write_json(
        DATASET_DIR / "dataset-manifest.json",
        {
            "dataset_version": "golden-v0.1-candidate",
            "status": "candidate",
            "guideline_version": "guideline-v0.1-candidate",
            "playbook_version": "playbook-v0.1-candidate",
            "source_snapshot_date": "2026-07-10",
            "git_commit": None,
            "contract_count": len(contracts),
            "case_count": len(cases),
            "split_counts": dict(Counter(case["split"] for case in cases)),
            "case_type_counts": dict(Counter(case["case_type"] for case in cases)),
            "difficulty_counts": dict(Counter(case["difficulty"] for case in cases)),
            "expert_annotation_status": "awaiting_double_blind_annotation",
            "annotator_role_ids": ["annotator_a", "annotator_b"],
            "adjudicator_role_id": "adjudicator_c",
            "kappa": None,
            "weighted_kappa": None,
            "evidence_iou": None,
            "content_hash": content_hash,
        },
    )


if __name__ == "__main__":
    main()
