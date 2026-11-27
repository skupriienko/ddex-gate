"""FastAPI REST, strict-CSP Web UI, Paddle MoR webhook, License, and MCP JSON-RPC 2.0 server."""

import os
from pathlib import Path
from typing import Any

from fastapi import FastAPI, Header, HTTPException, Request, Response
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

from ddex_ern43_cwr_validator.ack_explainer import SAMPLE_ACK_CWR, explain_ack
from ddex_ern43_cwr_validator.cwr_parser import SAMPLE_CWR_V21, validate_cwr
from ddex_ern43_cwr_validator.ern43_validator import SAMPLE_ERN43_XML, validate_ern43
from ddex_ern43_cwr_validator.models import AckExplanationReport, ValidationReport
from ddex_ern43_cwr_validator.storage import AuditVault, verify_paddle_signature


class PayloadRequest(BaseModel):
    """Validation request body."""

    content: str


class LicenseVerifyRequest(BaseModel):
    """License verification request body."""

    license_key: str


class McpRequest(BaseModel):
    """JSON-RPC 2.0 MCP request."""

    jsonrpc: str = "2.0"
    id: int | str | None = 1
    method: str
    params: dict[str, Any] = {}


def _security_headers() -> dict[str, str]:
    from ddex_ern43_cwr_validator.ui import CSP_HEADER

    return {
        "Content-Security-Policy": CSP_HEADER,
        "X-Content-Type-Options": "nosniff",
    }


def _check_license_gate(vault: AuditVault, license_header: str | None) -> None:
    if os.environ.get("DDEX_CWR_ENFORCE_LICENSE", "0") != "1":
        return
    if not license_header or not vault.is_license_active(license_header):
        raise HTTPException(
            status_code=402,
            detail="Commercial license required (set X-Ddex-Cwr-License header).",
        )


def create_app(db_path: str | Path | None = None) -> FastAPI:
    """Create configured FastAPI application."""
    resolved_db = Path(db_path) if db_path else Path(os.environ.get("DDEX_CWR_DB_PATH", "ddex_cwr_audit.db"))
    vault = AuditVault(resolved_db)
    app = FastAPI(title="DDEX ERN 4.3 & CISAC CWR Validator", version="1.0.0")

    @app.get("/", response_class=HTMLResponse)
    def serve_ui() -> Response:
        from ddex_ern43_cwr_validator.ui import UI_HTML

        return HTMLResponse(content=UI_HTML, headers=_security_headers())

    @app.get("/ui.css")
    def serve_css() -> Response:
        from ddex_ern43_cwr_validator.ui import UI_CSS

        return Response(content=UI_CSS, media_type="text/css", headers=_security_headers())

    @app.get("/ui.js")
    def serve_js() -> Response:
        from ddex_ern43_cwr_validator.ui import UI_JS

        return Response(content=UI_JS, media_type="application/javascript", headers=_security_headers())

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok", "version": "1.0.0"}

    @app.get("/v1/samples/{kind}")
    def get_sample(kind: str) -> dict[str, str]:
        samples = {
            "ern43": SAMPLE_ERN43_XML,
            "cwr": SAMPLE_CWR_V21,
            "ack": SAMPLE_ACK_CWR,
        }
        if kind not in samples:
            raise HTTPException(status_code=404, detail="Unknown sample kind")
        return {"kind": kind, "content": samples[kind]}

    @app.post("/v1/validate/ern43", response_model=ValidationReport)
    def api_validate_ern43(
        req: PayloadRequest,
        x_ddex_cwr_license: str | None = Header(default=None),
    ) -> ValidationReport:
        _check_license_gate(vault, x_ddex_cwr_license)
        report = validate_ern43(req.content)
        vault.record_validation(
            standard=report.standard,
            valid=report.valid,
            error_count=report.error_count,
            summary=report.summary,
        )
        return report

    @app.post("/v1/validate/cwr", response_model=ValidationReport)
    def api_validate_cwr(
        req: PayloadRequest,
        x_ddex_cwr_license: str | None = Header(default=None),
    ) -> ValidationReport:
        _check_license_gate(vault, x_ddex_cwr_license)
        report = validate_cwr(req.content)
        vault.record_validation(
            standard=report.standard,
            valid=report.valid,
            error_count=report.error_count,
            summary=report.summary,
        )
        return report

    @app.post("/v1/explain/ack", response_model=AckExplanationReport)
    def api_explain_ack(
        req: PayloadRequest,
        x_ddex_cwr_license: str | None = Header(default=None),
    ) -> AckExplanationReport:
        _check_license_gate(vault, x_ddex_cwr_license)
        return explain_ack(req.content)

    @app.post("/v1/webhooks/mor")
    async def paddle_webhook(
        request: Request,
        paddle_signature: str = Header(default=""),
    ) -> JSONResponse:
        raw_body = await request.body()
        secret = os.environ.get("DDEX_CWR_PADDLE_WEBHOOK_SECRET", "")
        if not verify_paddle_signature(raw_body=raw_body, signature_header=paddle_signature, secret=secret):
            raise HTTPException(status_code=401, detail="Invalid Paddle signature")
        payload: dict[str, Any] = await request.json()
        data = payload.get("data", {})
        customer_id = str(data.get("customer_id", "unknown"))
        sub_id = str(data.get("id", "unknown"))
        key = vault.issue_license(customer_id=customer_id, subscription_id=sub_id)
        return JSONResponse({"status": "provisioned", "license_key": key})

    @app.post("/v1/license/verify")
    def verify_license(req: LicenseVerifyRequest) -> dict[str, Any]:
        return {"active": vault.is_license_active(req.license_key)}

    @app.post("/mcp")
    def mcp_endpoint(req: McpRequest) -> dict[str, Any]:
        if req.method == "tools/list":
            return {
                "jsonrpc": "2.0",
                "id": req.id,
                "result": {
                    "tools": [
                        {"name": "validate_ern43", "description": "Validate DDEX ERN 4.3/4.3.2 XML."},
                        {"name": "validate_cwr", "description": "Validate CISAC CWR v2.1/v2.2 file."},
                        {"name": "explain_ack", "description": "Explain CWR society ACK/MSG return file."},
                    ]
                },
            }
        if req.method == "tools/call":
            name = str(req.params.get("name", ""))
            args = req.params.get("arguments", {})
            content = str(args.get("content", ""))
            if name == "validate_ern43":
                out = validate_ern43(content).model_dump()
            elif name == "validate_cwr":
                out = validate_cwr(content).model_dump()
            elif name == "explain_ack":
                out = explain_ack(content).model_dump()
            else:
                return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": "Unknown tool"}}
            return {"jsonrpc": "2.0", "id": req.id, "result": out}
        return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": "Method not found"}}

    return app
