from __future__ import annotations

import json
import os
import shutil
import sqlite3
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Mapping, Optional

from app.models import (
    Document,
    DocumentChunk,
    ExtractedClause,
    ExtractedField,
    KnowledgeSource,
    ReviewFinding,
    ReviewReport,
    ReviewRule,
    ReviewTask,
)


ROOT_DIR = Path(__file__).resolve().parents[2]
DEFAULT_DATA_DIR = (ROOT_DIR / "data").resolve()


@dataclass(frozen=True)
class StoreConfig:
    environment: str
    data_dir: Path
    db_path: Path
    upload_dir: Path
    allow_reset: bool
    protected_data_dir: Path

    @classmethod
    def from_environment(cls, environ: Mapping[str, str], root_dir: Path) -> "StoreConfig":
        environment = environ.get("CONTRACT_REVIEW_ENV", "development").strip().lower() or "development"
        default_data_dir = (root_dir / "data").resolve()
        configured_data_dir = environ.get("CONTRACT_REVIEW_DATA_DIR", "").strip()
        if environment == "test" and not configured_data_dir:
            raise RuntimeError("CONTRACT_REVIEW_DATA_DIR is required when CONTRACT_REVIEW_ENV=test")
        data_dir = Path(configured_data_dir).expanduser().resolve() if configured_data_dir else default_data_dir
        if environment == "test" and (
            data_dir == default_data_dir or default_data_dir in data_dir.parents
        ):
            raise RuntimeError("Test storage cannot use the default data directory")
        return cls(
            environment=environment,
            data_dir=data_dir,
            db_path=data_dir / "review.db",
            upload_dir=data_dir / "uploads",
            allow_reset=environment == "test",
            protected_data_dir=default_data_dir,
        )


STORE_CONFIG = StoreConfig.from_environment(os.environ, ROOT_DIR)
DATA_DIR = STORE_CONFIG.data_dir
UPLOAD_DIR = DATA_DIR / "uploads"
DB_PATH = DATA_DIR / "review.db"


class PersistentStore:
    def __init__(
        self,
        db_path: Path = DB_PATH,
        upload_dir: Path = UPLOAD_DIR,
        allow_reset: bool = False,
        protected_data_dir: Path = DEFAULT_DATA_DIR,
    ) -> None:
        self.db_path = Path(db_path).resolve()
        self.upload_dir = Path(upload_dir).resolve()
        self.allow_reset = allow_reset
        self.protected_data_dir = Path(protected_data_dir).resolve()
        self.knowledge_sources: List[KnowledgeSource] = seed_knowledge_sources()
        self.tasks: Dict[str, ReviewTask] = {}
        self.documents: Dict[str, Document] = {}
        self.document_blobs: Dict[str, bytes] = {}
        self.chunks: Dict[str, List[DocumentChunk]] = {}
        self.fields: Dict[str, List[ExtractedField]] = {}
        self.clauses: Dict[str, List[ExtractedClause]] = {}
        self.findings: Dict[str, List[ReviewFinding]] = {}
        self.reports: Dict[str, List[ReviewReport]] = {}
        self.review_rules: Dict[str, ReviewRule] = {}
        self.audit_log: List[str] = []
        self._document_paths: Dict[str, Path] = {}
        self._init_db()
        self.reload()

    def _connect(self) -> sqlite3.Connection:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS tasks (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    task_id TEXT NOT NULL,
                    payload TEXT NOT NULL,
                    file_path TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chunks (
                    document_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS fields (
                    task_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS clauses (
                    task_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS findings (
                    task_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS reports (
                    task_id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS review_rules (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS audit_log (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    message TEXT NOT NULL
                );
                """
            )

    def reload(self) -> None:
        self.tasks = {}
        self.documents = {}
        self.document_blobs = {}
        self.chunks = {}
        self.fields = {}
        self.clauses = {}
        self.findings = {}
        self.reports = {}
        self.review_rules = {}
        self.audit_log = []
        self._document_paths = {}
        with self._connect() as conn:
            for row in conn.execute("SELECT payload FROM tasks"):
                task = ReviewTask.model_validate_json(row["payload"])
                self.tasks[task.id] = task
            for row in conn.execute("SELECT id, payload, file_path FROM documents"):
                document = Document.model_validate_json(row["payload"])
                self.documents[document.id] = document
                self._document_paths[document.id] = Path(row["file_path"])
            for row in conn.execute("SELECT document_id, payload FROM chunks"):
                self.chunks[row["document_id"]] = _list_from_json(row["payload"], DocumentChunk)
            for row in conn.execute("SELECT task_id, payload FROM fields"):
                self.fields[row["task_id"]] = _list_from_json(row["payload"], ExtractedField)
            for row in conn.execute("SELECT task_id, payload FROM clauses"):
                self.clauses[row["task_id"]] = _list_from_json(row["payload"], ExtractedClause)
            for row in conn.execute("SELECT task_id, payload FROM findings"):
                self.findings[row["task_id"]] = _list_from_json(row["payload"], ReviewFinding)
            for row in conn.execute("SELECT task_id, payload FROM reports"):
                self.reports[row["task_id"]] = _list_from_json(row["payload"], ReviewReport)
            for row in conn.execute("SELECT id, payload FROM review_rules"):
                rule = ReviewRule.model_validate_json(row["payload"])
                self.review_rules[row["id"]] = rule
            self.audit_log = [row["message"] for row in conn.execute("SELECT message FROM audit_log ORDER BY id")]

    def reset(self) -> None:
        self._assert_reset_allowed()
        with self._connect() as conn:
            for table in [
                "tasks",
                "documents",
                "chunks",
                "fields",
                "clauses",
                "findings",
                "reports",
                "review_rules",
                "audit_log",
            ]:
                conn.execute("DELETE FROM %s" % table)
        if self.upload_dir.exists():
            shutil.rmtree(self.upload_dir)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.reload()

    def _assert_reset_allowed(self) -> None:
        if not self.allow_reset:
            raise RuntimeError("PersistentStore.reset() is disabled for this store")
        if _is_within(self.db_path, self.protected_data_dir) or _is_within(
            self.upload_dir, self.protected_data_dir
        ):
            raise RuntimeError("PersistentStore.reset() cannot modify the protected data directory")

    def save_task(self, task: ReviewTask) -> None:
        self.tasks[task.id] = task
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO tasks (id, payload) VALUES (?, ?)",
                (task.id, task.model_dump_json()),
            )

    def save_document(self, document: Document, blob: Optional[bytes] = None) -> None:
        self.documents[document.id] = document
        if blob is not None:
            file_path = self._blob_path(document)
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(blob)
            self.document_blobs[document.id] = blob
            self._document_paths[document.id] = file_path
        file_path = self._document_paths.get(document.id, self._blob_path(document))
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO documents (id, task_id, payload, file_path) VALUES (?, ?, ?, ?)",
                (document.id, document.task_id, document.model_dump_json(), str(file_path)),
            )

    def delete_document(self, document_id: str) -> None:
        path = self._document_paths.get(document_id)
        if path and path.exists():
            path.unlink()
        self.documents.pop(document_id, None)
        self.document_blobs.pop(document_id, None)
        self._document_paths.pop(document_id, None)
        self.chunks.pop(document_id, None)
        with self._connect() as conn:
            conn.execute("DELETE FROM documents WHERE id = ?", (document_id,))
            conn.execute("DELETE FROM chunks WHERE document_id = ?", (document_id,))

    def document_blob(self, document_id: str) -> bytes:
        if document_id in self.document_blobs:
            return self.document_blobs[document_id]
        path = self._document_paths.get(document_id)
        if not path or not path.exists():
            raise KeyError(document_id)
        blob = path.read_bytes()
        self.document_blobs[document_id] = blob
        return blob

    def save_chunks(self, document_id: str, chunks: List[DocumentChunk]) -> None:
        self.chunks[document_id] = chunks
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO chunks (document_id, payload) VALUES (?, ?)",
                (document_id, _list_to_json(chunks)),
            )

    def save_fields(self, task_id: str, fields: List[ExtractedField]) -> None:
        self.fields[task_id] = fields
        self._save_task_collection("fields", task_id, fields)

    def save_clauses(self, task_id: str, clauses: List[ExtractedClause]) -> None:
        self.clauses[task_id] = clauses
        self._save_task_collection("clauses", task_id, clauses)

    def save_findings(self, task_id: str, findings: List[ReviewFinding]) -> None:
        self.findings[task_id] = findings
        self._save_task_collection("findings", task_id, findings)

    def save_reports(self, task_id: str, reports: List[ReviewReport]) -> None:
        self.reports[task_id] = reports
        self._save_task_collection("reports", task_id, reports)

    def save_review_rule(self, rule: ReviewRule) -> None:
        self.review_rules[rule.id] = rule
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO review_rules (id, payload) VALUES (?, ?)",
                (rule.id, rule.model_dump_json()),
            )

    def delete_review_rule(self, rule_id: str) -> None:
        self.review_rules.pop(rule_id, None)
        with self._connect() as conn:
            conn.execute("DELETE FROM review_rules WHERE id = ?", (rule_id,))

    def clear_task_derivatives(self, task_id: str) -> None:
        self.fields.pop(task_id, None)
        self.clauses.pop(task_id, None)
        self.findings.pop(task_id, None)
        self.reports.pop(task_id, None)
        with self._connect() as conn:
            for table in ["fields", "clauses", "findings", "reports"]:
                conn.execute("DELETE FROM %s WHERE task_id = ?" % table, (task_id,))

    def append_audit(self, message: str) -> None:
        self.audit_log.append(message)
        with self._connect() as conn:
            conn.execute("INSERT INTO audit_log (message) VALUES (?)", (message,))

    def _save_task_collection(self, table: str, task_id: str, items: Iterable[object]) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO %s (task_id, payload) VALUES (?, ?)" % table,
                (task_id, _list_to_json(items)),
            )

    def _blob_path(self, document: Document) -> Path:
        safe_name = "".join(char if char.isalnum() or char in ".-_" else "_" for char in document.filename)
        return self.upload_dir / document.task_id / ("%s-%s" % (document.id, safe_name))


def _list_to_json(items: Iterable[object]) -> str:
    return json.dumps([json.loads(item.model_dump_json()) for item in items], ensure_ascii=False)


def _list_from_json(payload: str, model):
    return [model.model_validate(item) for item in json.loads(payload)]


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


def _is_within(path: Path, parent: Path) -> bool:
    try:
        path.resolve().relative_to(parent.resolve())
        return True
    except ValueError:
        return False


store = PersistentStore(
    db_path=STORE_CONFIG.db_path,
    upload_dir=STORE_CONFIG.upload_dir,
    allow_reset=STORE_CONFIG.allow_reset,
    protected_data_dir=STORE_CONFIG.protected_data_dir,
)
