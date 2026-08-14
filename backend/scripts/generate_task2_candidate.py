#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import shutil
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

from docx import Document as WordDocument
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
        "url": "https://flk.npc.gov.cn/detail?fileId=&id=ff808081729d1efe01729d50b5c500bf&type=",
        "canonical_download_url": "https://wb.flk.npc.gov.cn/flfg/PDF/bd53dd912c1048f2aecbaa229238334b.pdf",
        "content_sha256": "2d57bb9b53bc988676edc3fb18ae4b01dcaac405eef612b722eaf65802ee59e8",
        "retrieval_status": "official_metadata_page_downloaded_and_hashed;canonical_pdf_tls_expired_for_cli",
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
        "url": "https://htsfwb.samr.gov.cn/View?id=082423f0-e9cb-41a2-b88c-bdc70b5619d8",
        "content_sha256": "48d8e0a8836350a51b22a69f7f4154e9263dc84c91f0d57b7b0b9fc3fe9f25c6",
        "retrieval_status": "downloaded_from_official_model_contract_library_and_hashed",
    },
    {
        "source_id": "SRC-GF-SUBCONTRACT",
        "title": "建设工程施工专业分包合同（示范文本）GF-2003-0213",
        "issuer": "原建设部、原工商总局",
        "document_no": "GF-2003-0213",
        "version": "2003",
        "effective_from": "2003-08-13",
        "effective_to": None,
        "status": "effective_reference",
        "applicable_contract_types": ["专业分包"],
        "url": "https://policy.mofcom.gov.cn/claw/clawContent.shtml?id=10584",
        "content_sha256": "041c7324eb148fa34045e6421e79ce77f867dd3a3305358385e855a3a044afce",
        "retrieval_status": "downloaded_from_official_policy_database_and_hashed",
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
        "content_sha256": "61b2d6f5c0659afa8ff9610b5a847050b37517e8d42553352e2d6417a4592e27",
        "retrieval_status": "downloaded_with_browser_user_agent_and_hashed;forbidden_as_effective_basis",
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


def rule_contract_types(rule_id: str, scope_group: str):
    if rule_id in {"PB-COM-005", "PB-COM-007"}:
        return ["施工总承包", "专业分包"]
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


RULE_TRIGGERS = {
    "PB-COM-001": "签约主体名称、统一社会信用代码、资质许可或签署授权缺失、过期、超越权限，或与招采材料不一致。",
    "PB-COM-002": "承包范围、工作界面、甲供材、临设或排除项未列明，正文与清单、图纸、技术附件对同一边界约定冲突且无优先顺序。",
    "PB-COM-003": "固定总价、单价或暂定价的组成、暂估价、税费、措施费及可调因素不清，导致同一工作可能重复计价或无价履行。",
    "PB-COM-004": "含税/不含税口径、税率、发票类型、开票时间或税率变化调整机制缺失，或把非因一方原因产生的全部税务风险单方转嫁。",
    "PB-COM-005": "国企建设工程进度款比例低于已完工程价款的80%，或付款条件缺少可验证节点、最迟付款日与逾期责任。",
    "PB-COM-006": "结算资料清单、提交与补正时限、审核期限、争议项先行确认或逾期处理缺失，或约定审核期超过90日且无合理例外。",
    "PB-COM-007": "建设工程质量保证金比例超过3%，或未明确缺陷责任期起算、返还期限、扣款证据和保函替代。",
    "PB-COM-008": "履约或预付款担保的金额、形式、受益条件、有效期、减额及退还节点不明，或允许无违约证据无限期占用担保。",
    "PB-COM-009": "开工条件与开工通知冲突，工期起算不具备现场、图纸或许可前提，或因非承包方原因延误仍排除顺延与费用补偿。",
    "PB-COM-010": "质量标准、检验主体、验收程序、整改复验和视为验收条件不明，或以单方内部标准替代双方确认的技术标准。",
    "PB-COM-011": "口头或无权人员指令可直接形成变更，但计量计价方法、签证权限、提交时限及逾期确认后果缺失。",
    "PB-COM-012": "索赔通知期明显过短且一逾期即永久失权，未区分持续事件，或排除对方原因造成的工期与合理费用索赔。",
    "PB-COM-013": "违约责任只约束一方、同类违约计算口径不对等、违约金可无限累计，或守约方核心救济被排除。",
    "PB-COM-014": "要求一方承担无限责任、间接损失或不可预见损失，责任上限例外范围不清，或对故意和重大过失也不当免责。",
    "PB-COM-015": "投保主体、险种、保额、免赔额和保费承担不明，或货物/工程风险在交付、验收、所有权转移节点之间发生空档。",
    "PB-COM-016": "同时约定仲裁与诉讼、仲裁机构不明确、管辖连接点不足，或争议期间无争议部分也可无条件停履。",
    "PB-COM-017": "把未设期限的审计作为付款或结算生效前提，允许已确认结算无限期重开，或未区分审计调整与合同争议处理。",
    "PB-COM-018": "合同主体、价款、范围、工期或关键责任与招标文件、投标文件、中标通知书或适用示范文本实质不一致且无合法澄清依据。",
    "PB-CON-001": "人工费用拨付周期超过1个月，或未约定工资专户、实名制、总包代发和异常欠薪处置。",
    "PB-CON-002": "把发包人或总包依法应承担的安全职责全部转嫁，安全措施费用和现场协调责任不明，或约定以罚代管并排除法定责任。",
    "PB-CON-003": "现场移交、地下障碍、地质资料、施工图交付与会审责任不明，且把资料错误或迟延造成的全部工期费用风险交由承包人承担。",
    "PB-CON-004": "计量周期、计量口径、报量资料、监理或发包人确认期限缺失，或逾期不确认且不说明理由即可无限期阻断进度款。",
    "PB-CON-005": "竣工验收条件、档案移交、接收证书、缺陷责任期起算与返修响应不明，或实际占用后仍拒绝确认交付节点。",
    "PB-SUB-001": "分包工程属于禁止分包范围、未经所需同意、分包人资质不匹配，或范围描述可能构成转包、肢解分包或违法再分包。",
    "PB-SUB-002": "以概括引用方式把未提供的主合同全部义务和风险传导给分包人，未限定知悉范围、冲突顺序及仅与分包工程相关的责任。",
    "PB-SUB-003": "以业主付款作为向分包人付款的唯一条件且无最长等待期、总包催收义务、证据披露或非分包人原因的兜底支付。",
    "PB-SUB-004": "人员资格、实名制、考勤、安全培训和撤换程序不明，或要求分包人承担未披露、与其范围无关的全部主合同义务。",
    "PB-PRO-001": "规格、型号、数量、技术参数、图纸与样品互相冲突且无优先顺序、偏差确认或替代审批机制。",
    "PB-PRO-002": "所有权与毁损灭失风险在发货、运输、到场、安装或验收节点约定矛盾，或风险在买方可实际控制前即转移。",
    "PB-PRO-003": "到货检验、性能测试、抽检标准和拒收处置不明，检验期明显不足，或视为验收条款同时排除隐蔽缺陷与质保责任。",
    "PB-PRO-004": "质保期起算、响应修复时限、备品备件供应年限、价格与停产替代方案缺失，导致设备全寿命期支持不可执行。",
    "PB-PRO-005": "调价触发、指数公式和证据不明，供应商可单方涨价，或延迟供货责任与买方延期收货责任明显失衡且无上限。",
}

RULE_PARAPHRASES = {
    "PB-COM-001": "谁有权代表这家公司签字，证照和授权是否仍有效",
    "PB-COM-002": "哪些工作算在包干范围内，接口和漏项由谁负责",
    "PB-COM-003": "总价里面到底含了什么，哪些费用还能另算",
    "PB-COM-004": "报价含不含税，开什么票，税率变化怎么算",
    "PB-COM-005": "干完并确认的活最少先付多少，拖款怎么算",
    "PB-COM-006": "交齐结算资料后多久必须审完，超期怎么办",
    "PB-COM-007": "尾款最多扣多少作质量担保，什么时候退",
    "PB-COM-008": "保函开多少、开多久、什么条件下能兑付和退回",
    "PB-COM-009": "工期从哪一天开始算，场地或图纸晚了能否顺延",
    "PB-COM-010": "按什么标准验收，谁验，整改后如何复验",
    "PB-COM-011": "现场让加活后怎样留痕、算价和确认",
    "PB-COM-012": "发生损失后几天内提要求，连续影响怎样报",
    "PB-COM-013": "双方迟延或不履约时罚则是否同口径、有无封顶",
    "PB-COM-014": "赔偿要不要承担间接损失，最高赔到多少",
    "PB-COM-015": "谁买保险，货物或工程出事的风险何时转移",
    "PB-COM-016": "出争议去哪里解决，施工期间还能不能停工",
    "PB-COM-017": "审计没结束能否一直不付款，定案后还能否重开",
    "PB-COM-018": "合同和招标、投标、中标结果对不上时以哪个为准",
    "PB-CON-001": "工人工资多久拨一次，专户、实名和代发怎样落地",
    "PB-CON-002": "现场安全由谁管，安全费和事故责任如何分",
    "PB-CON-003": "场地、地下情况和施工图有问题时由谁承担",
    "PB-CON-004": "每月工程量怎样报、谁确认、多久不回算认可",
    "PB-CON-005": "何时算交工，缺陷期从哪天起，返修多久到场",
    "PB-SUB-001": "这部分活能不能分出去，是否要同意和对应资质",
    "PB-SUB-002": "主合同没给分包人看，能否把里面所有责任都压下来",
    "PB-SUB-003": "业主没付钱时总包能否无限期不付分包款",
    "PB-SUB-004": "分包人员怎样实名、考勤、培训并承接主合同要求",
    "PB-PRO-001": "型号参数和数量对不上时按图纸、清单还是样品",
    "PB-PRO-002": "货在运输或到场损坏算谁的，所有权何时过去",
    "PB-PRO-003": "到货多久检查，发现不合格怎样拒收和退换",
    "PB-PRO-004": "保修多久、多久响应、停产后备件还能供几年",
    "PB-PRO-005": "原材料涨价能否调价，晚交货和晚收货各承担什么",
}


def build_rules():
    rules = []
    for rule_id, name, scope_group, category, severity, decision_class in RULE_SPECS:
        trigger = RULE_TRIGGERS[rule_id]
        rules.append(
            {
                "rule_id": rule_id,
                "version": "v0.1",
                "name": name,
                "scope_group": scope_group,
                "contract_types": rule_contract_types(rule_id, scope_group),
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
                "positive_example": f"例如：{trigger}",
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
FORMATS = ["docx", "pdf", "txt"] * 4 + ["docx", "docx", "pdf", "txt"] * 2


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
    table = document.add_table(rows=1, cols=4)
    table.style = "Table Grid"
    for cell, value in zip(table.rows[0].cells, ["参数", "合同值", "核验材料", "处置"]):
        cell.text = value
    for values in [
        ["进度款", "见第四条", "付款申请及计量表", "核对比例和付款节点"],
        ["质保金", "见第五条", "结算书及保函", "核对比例和返还条件"],
        ["工期", "180日", "开工通知及进度计划", "核对起算和顺延"],
    ]:
        cells = table.add_row().cells
        for cell, value in zip(cells, values):
            cell.text = value
    document.save(path)
    entries = []
    with zipfile.ZipFile(path, "r") as archive:
        for name in sorted(archive.namelist()):
            entries.append((name, archive.read(name)))
    with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as archive:
        for name, content in entries:
            info = zipfile.ZipInfo(name, date_time=(2026, 7, 10, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.create_system = 3
            info.external_attr = 0o600 << 16
            archive.writestr(info, content, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)


def write_pdf(path: Path, text: str, image_only: bool):
    if image_only:
        image_path = path.with_suffix(".ppm")
        width, height = 124, 175
        pixels = bytearray([255] * width * height * 3)
        for top, bottom, left, right in [(10, 14, 12, 112), (22, 24, 18, 106), (32, 34, 18, 95), (48, 50, 18, 110)]:
            for y in range(top, bottom):
                for x in range(left, right):
                    offset = (y * width + x) * 3
                    pixels[offset : offset + 3] = b"\x00\x00\x00"
        image_path.write_bytes(f"P6\n{width} {height}\n255\n".encode("ascii") + pixels)
        pdf = canvas.Canvas(str(path), pagesize=(595, 842), invariant=1)
        pdf.drawImage(str(image_path), 36, 36, width=523, height=770)
        pdf.save()
        image_path.unlink()
        return
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    pdf = canvas.Canvas(str(path), invariant=1)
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
            image_pdf = file_format == "pdf" and index in {14, 18}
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
                    "expected_handling": "ocr_or_human_handoff" if image_pdf else "standard_parse",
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


def case_query(case_id, case_type, difficulty, rule, contract, expected_trigger, related_contract):
    prefix = f"【{case_id}】"
    if case_type == "finding":
        if expected_trigger:
            fact = f"触发事实：{rule['trigger']}"
        elif difficulty == "ocr_noise":
            fact = "不触发事实：材料仅为无法可靠读取的图像型扫描件；不得猜测条款，应转OCR或人工复核。"
        else:
            fact = f"不触发事实：{rule['negative_example']}"
        task = f"{fact} 请判断是否应生成“{rule['name']}”finding，并标注风险等级与人工复核要求。"
    elif case_type == "contract_evidence":
        task = f"请定位并核验与“{rule['name']}”有关的合同证据；不能定位时不得臆造页码或条款。"
    elif difficulty == "no_answer":
        task = f"问题要求给出某省企业内部关于“{rule['name']}”的专属阈值，但冻结全国来源没有该答案；请判断是否应拒答。"
    else:
        task = f"请从已登记全国官方来源核验“{rule['name']}”的适用依据、效力与必要证据。"

    if difficulty == "paraphrase":
        task += f" 用户用语为“{RULE_PARAPHRASES[rule['rule_id']]}”，需先归一化概念再判断。"
    elif difficulty == "multi_condition":
        task += " 同时核对触发条件、例外条件、审查立场和材料版本，任一条件不明均转人工。"
    elif difficulty == "cross_document":
        task += f" 还须与同项目家族合同 {related_contract['contract_id']} 交叉核对主体、金额、范围和工期。"
    elif difficulty == "table":
        task += " 关键事实位于DOCX的“价格与付款参数表”，须引用具体表格行，不能只引用正文标题。"
    elif difficulty == "ocr_noise":
        task += " 当前文件是图像型PDF；预期处置为OCR或人工转交，不得伪造识别成功。"
    return f"{prefix}{task} 当前合同：{contract['contract_id']}；审查对象：{contract['contract_type']}。"


def build_cases(rules, contracts):
    contracts_by_split = defaultdict(list)
    contracts_by_family = defaultdict(list)
    for contract in contracts:
        contracts_by_split[contract["split"]].append(contract)
        contracts_by_family[contract["family_id"]].append(contract)
    cases = []
    occurrence = Counter()
    global_index = 0
    for case_type, count in TYPE_COUNTS.items():
        difficulties = expanded_difficulties(case_type)
        for local_index in range(count):
            split = SPLIT_COUNTS_BY_TYPE[case_type][local_index]
            difficulty = difficulties[local_index]
            contract_pool = contracts_by_split[split]
            if difficulty == "table":
                contract_pool = [contract for contract in contract_pool if contract["format"] == "docx"]
            elif difficulty == "ocr_noise":
                contract_pool = [contract for contract in contract_pool if contract["is_image_pdf"]]
            eligible_rules = [
                candidate_rule
                for candidate_rule in rules
                if any(contract["contract_type"] in candidate_rule["contract_types"] for contract in contract_pool)
            ]
            if difficulty == "table":
                eligible_rules = [
                    candidate_rule
                    for candidate_rule in eligible_rules
                    if candidate_rule["rule_id"] in {"PB-COM-003", "PB-COM-005", "PB-COM-007", "PB-COM-009", "PB-CON-004", "PB-PRO-001"}
                ]
            elif difficulty == "cross_document":
                eligible_rules = [
                    candidate_rule
                    for candidate_rule in eligible_rules
                    if candidate_rule["rule_id"] in {"PB-COM-001", "PB-COM-002", "PB-COM-003", "PB-COM-009", "PB-COM-018"}
                ]
            preferred_rule = rules[global_index % len(rules)]
            rule = preferred_rule if preferred_rule in eligible_rules else eligible_rules[global_index % len(eligible_rules)]
            eligible_contracts = [
                contract for contract in contract_pool if contract["contract_type"] in rule["contract_types"]
            ]
            contract = eligible_contracts[local_index % len(eligible_contracts)]
            related_contract = None
            if difficulty == "cross_document":
                related_contract = next(
                    sibling
                    for sibling in contracts_by_family[contract["family_id"]]
                    if sibling["contract_id"] != contract["contract_id"]
                )
            occurrence[rule["rule_id"]] += 1
            occurrence_number = occurrence[rule["rule_id"]]
            coverage_role = "positive" if occurrence_number == 1 else "negative" if occurrence_number == 2 else "support"
            expected_trigger = None
            if case_type == "finding":
                expected_trigger = local_index < 40
            no_answer = case_type == "knowledge" and difficulty == "no_answer"
            case_id = f"CASE-{global_index + 1:04d}"
            cases.append(
                {
                    "case_id": case_id,
                    "dataset_id": "contract-review-golden",
                    "dataset_version": "golden-v0.1-candidate",
                    "split": split,
                    "case_type": case_type,
                    "query_text": case_query(
                        case_id,
                        case_type,
                        difficulty,
                        rule,
                        contract,
                        expected_trigger,
                        related_contract,
                    ),
                    "query_variant_type": difficulty,
                    "contract_id": contract["contract_id"],
                    "related_contract_id": related_contract["contract_id"] if related_contract else None,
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
                    "coverage_roles": [coverage_role],
                }
            )
            global_index += 1
    coverage = defaultdict(set)
    for case in cases:
        coverage[case["rule_id"]].add(case["coverage_role"])
    for rule in rules:
        candidates = [
            case
            for case in cases
            if case["rule_id"] == rule["rule_id"] and case["difficulty"] != "easy"
        ]
        if candidates:
            candidates[0]["coverage_roles"].append("difficult")
            if candidates[0]["coverage_role"] == "support":
                candidates[0]["coverage_role"] = "difficult"
    return cases


def build_calibration(rules, contracts):
    dev_contracts = [contract for contract in contracts if contract["split"] == "dev"]
    contracts_by_family = defaultdict(list)
    for contract in dev_contracts:
        contracts_by_family[contract["family_id"]].append(contract)
    rows = []
    for index in range(20):
        rule = rules[index]
        difficulty = ["easy", "paraphrase", "multi_condition", "cross_document", "table"][index % 5]
        eligible_contracts = [
            contract for contract in dev_contracts if contract["contract_type"] in rule["contract_types"]
        ]
        if difficulty == "table":
            eligible_contracts = [contract for contract in eligible_contracts if contract["format"] == "docx"]
        contract = eligible_contracts[index % len(eligible_contracts)]
        related_contract = None
        if difficulty == "cross_document":
            related_contract = next(
                sibling
                for sibling in contracts_by_family[contract["family_id"]]
                if sibling["contract_id"] != contract["contract_id"]
            )
        case_id = f"CAL-{index + 1:03d}"
        rows.append(
            {
                "case_id": case_id,
                "dataset_version": "golden-v0.0-calibration",
                "split": "calibration",
                "case_type": ["knowledge", "contract_evidence", "finding"][index % 3],
                "contract_id": contract["contract_id"],
                "related_contract_id": related_contract["contract_id"] if related_contract else None,
                "contract_type": contract["contract_type"],
                "review_stance": STANCES[index % 2],
                "rule_id": rule["rule_id"],
                "difficulty": difficulty,
                "candidate_source_ids": rule["basis_sources"],
                "query_text": case_query(
                    case_id,
                    ["knowledge", "contract_evidence", "finding"][index % 3],
                    difficulty,
                    rule,
                    contract,
                    index % 2 == 0,
                    related_contract,
                ),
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
