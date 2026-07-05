from typing import Dict, List

from app.models import (
    Document,
    DocumentChunk,
    ExtractedClause,
    ExtractedField,
    KnowledgeSource,
    ReviewFinding,
    ReviewReport,
    ReviewTask,
)


class InMemoryStore:
    def __init__(self) -> None:
        self.tasks: Dict[str, ReviewTask] = {}
        self.documents: Dict[str, Document] = {}
        self.document_blobs: Dict[str, bytes] = {}
        self.chunks: Dict[str, List[DocumentChunk]] = {}
        self.fields: Dict[str, List[ExtractedField]] = {}
        self.clauses: Dict[str, List[ExtractedClause]] = {}
        self.findings: Dict[str, List[ReviewFinding]] = {}
        self.reports: Dict[str, List[ReviewReport]] = {}
        self.knowledge_sources: List[KnowledgeSource] = seed_knowledge_sources()
        self.audit_log: List[str] = []

    def reset(self) -> None:
        self.__init__()


def seed_knowledge_sources() -> List[KnowledgeSource]:
    common_contracts = ["施工合同", "专业分包合同", "材料设备采购合同"]
    common_stances = ["甲方审查", "乙方审查", "集团管控"]
    return [
        KnowledgeSource(
            id="reg_183",
            category="regulation",
            title="财建〔2022〕183号",
            version="2022-08-01",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="政府机关、事业单位、国有企业建设工程进度款支付应不低于已完成工程价款的80%；质量保证金原则上不超过工程价款结算总额的3%。",
        ),
        KnowledgeSource(
            id="reg_wage",
            category="regulation",
            title="保障农民工工资支付条例",
            version="2020-05-01",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="工程建设领域施工合同应当约定工程款计量周期、工程款进度结算办法以及人工费用拨付周期，人工费用拨付周期不得超过1个月。",
        ),
        KnowledgeSource(
            id="reg_tender",
            category="regulation",
            title="招标投标法及实施条例",
            version="现行有效",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="依法必须招标项目的合同实质性内容应与招标文件、投标文件和中标结果保持一致，不得背离实质性条款。",
        ),
        KnowledgeSource(
            id="policy_compliance",
            category="enterprise_policy",
            title="中央企业合规管理重点",
            version="2022",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="中央企业应以防控合规风险为导向，强化制度执行、审查留痕和违规风险整改，重大事项应履行授权审批和集体决策程序。",
        ),
        KnowledgeSource(
            id="template_variation",
            category="template",
            title="工程合同范本-变更签证建议条款",
            version="v1",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="变更、签证、现场指令应以书面形式确认，并明确提交时限、审核时限、计价依据、逾期确认及费用调整方式。",
        ),
        KnowledgeSource(
            id="template_claim",
            category="template",
            title="工程合同范本-索赔与工期顺延建议条款",
            version="v1",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="因发包人原因、图纸延误、甲供材延误、停水停电、不可抗力等导致停窝工或工期延误的，承包人有权申请工期顺延和费用补偿。",
        ),
        KnowledgeSource(
            id="value_guarantee",
            category="value_creation",
            title="资金创效规则-保函替代现金保证金",
            version="v1",
            effective=True,
            contract_types=common_contracts,
            review_stances=common_stances,
            text="履约保证金、质量保证金、预付款担保可优先争取银行保函、保险保函等形式，减少现金沉淀和资金占用。",
        ),
    ]


store = InMemoryStore()
