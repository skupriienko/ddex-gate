"""Edge-case tests, SQLite WAL audit vault tests, and strict public repo purity invariants."""

import re
from pathlib import Path

from ddex_ern43_cwr_validator.ack_explainer import explain_ack
from ddex_ern43_cwr_validator.cwr_parser import validate_cwr
from ddex_ern43_cwr_validator.ern43_validator import validate_ern43
from ddex_ern43_cwr_validator.storage import AuditVault

REPO_ROOT = Path(__file__).resolve().parent.parent
CYRILLIC_RE = re.compile(r"[\u0400-\u04ff]")
FORBIDDEN_TOKENS = [
    "domain:business",
    "TOKQOR",
    "tokqor",
    "Portfolio Rank",
    "Prototype #",
    "MCDA",
    "Swarm Run",
    "Trojan-Horse",
    "Founder Stack",
    "BWI",
    "Ideality",
    "Code Nodes",
]


def test_malformed_and_empty_inputs() -> None:
    r_ern = validate_ern43("")
    assert r_ern.valid is False

    r_cwr = validate_cwr("")
    assert r_cwr.valid is False

    r_ack = explain_ack("")
    assert r_ack.total_acks == 0


def test_sqlite_wal_audit_vault_closes_cleanly(tmp_path: Path) -> None:
    vault = AuditVault(tmp_path / "vault.db")
    vault.record_validation(standard="DDEX ERN 4.3", valid=True, error_count=0, summary="OK")
    records = vault.list_recent(limit=10)
    assert len(records) == 1
    assert records[0]["standard"] == "DDEX ERN 4.3"


def test_strict_public_repo_purity_and_english_only() -> None:
    this_file = Path(__file__).resolve()
    scan_dirs = [REPO_ROOT / "src", REPO_ROOT / "tests", REPO_ROOT / "docs", REPO_ROOT / "scripts", REPO_ROOT / "rust"]
    files_to_check: list[Path] = []
    for root_file in ["README.md", "LICENSE", "LICENSE-COMMERCIAL.md", "pyproject.toml"]:
        p = REPO_ROOT / root_file
        if p.exists():
            files_to_check.append(p)
    for d in scan_dirs:
        if d.exists():
            for p in d.rglob("*"):
                if p.is_file() and p.suffix in {".py", ".md", ".rs", ".toml", ".txt", ".json"}:
                    files_to_check.append(p)

    for file_path in files_to_check:
        if file_path.resolve() == this_file:
            continue
        text = file_path.read_text(encoding="utf-8", errors="replace")
        assert not CYRILLIC_RE.search(text), f"Cyrillic found in {file_path}"
        for token in FORBIDDEN_TOKENS:
            assert token not in text, f"Forbidden token {token!r} found in {file_path}"
