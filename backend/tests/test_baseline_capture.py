import json
import subprocess
import sys
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parents[2]
SCRIPT_PATH = ROOT_DIR / "backend" / "scripts" / "capture_rule_baseline.py"


def test_baseline_capture_reports_expected_rule_behavior_without_default_storage():
    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--iterations", "2"],
        cwd=ROOT_DIR,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    scenarios = {scenario["id"]: scenario for scenario in payload["scenarios"]}

    assert payload["schema_version"] == "rule-behavior-v0.1"
    assert payload["disclaimer"] == "Synthetic regression baseline; not production accuracy."
    assert {item["rule_id"] for item in scenarios["risk-thresholds"]["findings"]} >= {
        "progress-payment-ratio",
        "retention-ratio",
    }
    boundary_rule_ids = {item["rule_id"] for item in scenarios["boundary-values"]["findings"]}
    assert not boundary_rule_ids.intersection(
        {
            "progress-payment-ratio",
            "retention-ratio",
            "labor-fee-cycle",
            "settlement-deadline",
        }
    )
    mismatch_findings = {
        item["rule_id"]: item for item in scenarios["cross-document-mismatch"]["findings"]
    }
    assert mismatch_findings["subject-consistency"]["severity"] == "red"
    assert mismatch_findings["amount-scope-consistency"]["severity"] == "red"
    missing_rule_ids = {item["rule_id"] for item in scenarios["missing-materials"]["findings"]}
    assert missing_rule_ids >= {
        "subject-consistency",
        "amount-scope-consistency",
        "template-deviation",
    }
    assert payload["performance"]["iterations"] == 2
    assert payload["performance"]["median_ms"] >= 0
    assert payload["performance"]["p95_ms"] >= payload["performance"]["median_ms"]


def test_baseline_capture_does_not_change_default_data_hashes():
    default_data_dir = ROOT_DIR / "data"
    before = _file_hashes(default_data_dir)

    result = subprocess.run(
        [sys.executable, str(SCRIPT_PATH), "--iterations", "1"],
        cwd=ROOT_DIR,
        check=False,
        capture_output=True,
        text=True,
    )

    assert result.returncode == 0, result.stderr
    assert _file_hashes(default_data_dir) == before


def _file_hashes(root: Path):
    import hashlib

    if not root.exists():
        return {}
    return {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
