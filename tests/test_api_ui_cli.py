"""Tests for FastAPI endpoints, strict-CSP Web UI, Paddle webhook, license, MCP, SARIF, and CLI."""

import hashlib
import hmac
import json
import warnings
from pathlib import Path

from fastapi import FastAPI
from pytest import MonkeyPatch

from ddex_ern43_cwr_validator.ack_explainer import SAMPLE_ACK_CWR
from ddex_ern43_cwr_validator.api import create_app
from ddex_ern43_cwr_validator.cli import main as cli_main
from ddex_ern43_cwr_validator.cwr_parser import SAMPLE_CWR_V21
from ddex_ern43_cwr_validator.ern43_validator import SAMPLE_ERN43_XML

with warnings.catch_warnings():
    warnings.simplefilter("ignore", DeprecationWarning)
    from fastapi.testclient import TestClient


def test_ui_strict_csp_and_no_unsafe_dom(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "audit.db")
    client = TestClient(app)

    res_html = client.get("/")
    assert res_html.status_code == 200
    csp = res_html.headers.get("content-security-policy", "")
    assert "default-src 'self'" in csp
    assert "script-src 'self'" in csp
    assert "style-src 'self'" in csp
    assert res_html.headers.get("x-content-type-options") == "nosniff"
    assert "<script>" not in res_html.text
    assert 'style="' not in res_html.text

    res_css = client.get("/ui.css")
    assert res_css.status_code == 200
    assert "text/css" in res_css.headers["content-type"]

    res_js = client.get("/ui.js")
    assert res_js.status_code == 200
    assert "innerHTML" not in res_js.text
    assert "outerHTML" not in res_js.text


def test_api_validate_ern43_cwr_and_ack(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "audit.db")
    client = TestClient(app)

    r_ern = client.post("/v1/validate/ern43", json={"content": SAMPLE_ERN43_XML})
    assert r_ern.status_code == 200
    assert r_ern.json()["valid"] is True

    r_cwr = client.post("/v1/validate/cwr", json={"content": SAMPLE_CWR_V21})
    assert r_cwr.status_code == 200
    assert r_cwr.json()["valid"] is True

    r_ack = client.post("/v1/explain/ack", json={"content": SAMPLE_ACK_CWR})
    assert r_ack.status_code == 200
    assert r_ack.json()["total_acks"] >= 2


def test_license_enforcement_and_paddle_webhook_and_offline_token(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    monkeypatch.setenv("DDEX_CWR_ENFORCE_LICENSE", "1")
    monkeypatch.setenv("DDEX_CWR_PADDLE_WEBHOOK_SECRET", "test_paddle_secret")
    monkeypatch.setenv("DDEX_CWR_OFFLINE_SECRET", "test_offline_secret")
    app = create_app(db_path=tmp_path / "audit.db")
    client = TestClient(app)

    # Unlicensed request blocked when enforcement is 1
    r_blocked = client.post("/v1/validate/ern43", json={"content": SAMPLE_ERN43_XML})
    assert r_blocked.status_code == 402

    # Provision via Paddle HMAC-SHA256 webhook
    payload = json.dumps(
        {"event_type": "subscription.activated", "data": {"id": "sub_123", "customer_id": "cus_1"}}
    ).encode()
    sig = hmac.new(b"test_paddle_secret", payload, hashlib.sha256).hexdigest()
    r_hook = client.post(
        "/v1/webhooks/mor",
        content=payload,
        headers={"Paddle-Signature": f"ts=1700000000;h1={sig}", "Content-Type": "application/json"},
    )
    assert r_hook.status_code == 200
    issued_key = r_hook.json()["license_key"]

    r_verify = client.post("/v1/license/verify", json={"license_key": issued_key})
    assert r_verify.status_code == 200
    assert r_verify.json()["active"] is True

    r_ok = client.post(
        "/v1/validate/ern43",
        json={"content": SAMPLE_ERN43_XML},
        headers={"X-Ddex-Cwr-License": issued_key},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["valid"] is True


def test_mcp_jsonrpc_and_sarif_and_cli(tmp_path: Path, capsys: object) -> None:
    app = create_app(db_path=tmp_path / "audit.db")
    client = TestClient(app)

    r_mcp = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}})
    assert r_mcp.status_code == 200
    tools = r_mcp.json()["result"]["tools"]
    assert any(t["name"] == "validate_ern43" for t in tools)

    ern_file = tmp_path / "sample.xml"
    ern_file.write_text(SAMPLE_ERN43_XML, encoding="utf-8")
    exit_code = cli_main(["check", str(ern_file), "--sarif"])
    assert exit_code == 0

    cwr_file = tmp_path / "sample.v21"
    cwr_file.write_text(SAMPLE_CWR_V21, encoding="utf-8")
    assert cli_main(["check", str(cwr_file), "--json"]) == 0


def test_offline_token_and_cli_verify_license(tmp_path: Path, monkeypatch: MonkeyPatch) -> None:
    from ddex_ern43_cwr_validator.storage import create_offline_token, verify_offline_token

    monkeypatch.setenv("DDEX_CWR_OFFLINE_SECRET", "offline_secret_123")
    monkeypatch.setenv("DDEX_CWR_DB_PATH", str(tmp_path / "audit.db"))
    token = create_offline_token(org="Acme Publishing", secret="offline_secret_123")
    assert token.startswith("ddex_cwr_offline_")
    assert verify_offline_token(token, secret="offline_secret_123") is True
    assert verify_offline_token(token + "x", secret="offline_secret_123") is False
    assert cli_main(["verify-license", token]) == 0
    app = create_app(db_path=tmp_path / "audit.db")
    assert isinstance(app, FastAPI)
