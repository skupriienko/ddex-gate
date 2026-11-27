"""Command-line interface for DDEX ERN 4.3 & CISAC CWR validation."""

import argparse
import json
import os
import sys
import time
from pathlib import Path

import uvicorn

from ddex_ern43_cwr_validator.ack_explainer import SAMPLE_ACK_CWR, explain_ack
from ddex_ern43_cwr_validator.api import create_app
from ddex_ern43_cwr_validator.cwr_parser import SAMPLE_CWR_V21, validate_cwr
from ddex_ern43_cwr_validator.ern43_validator import SAMPLE_ERN43_XML, validate_ern43
from ddex_ern43_cwr_validator.models import ValidationReport
from ddex_ern43_cwr_validator.storage import AuditVault


def _read_text(file_path: str) -> str:
    return Path(file_path).read_text(encoding="utf-8")


def _print_report(report: ValidationReport, *, as_json: bool, as_sarif: bool) -> int:
    if as_sarif:
        print(json.dumps(report.to_sarif(), indent=2))
    elif as_json:
        print(report.model_dump_json(indent=2))
    else:
        status = "PASS" if report.valid else "FAIL"
        print(f"[{status}] {report.standard}: {report.summary}")
        for issue in report.issues:
            loc = f" ({issue.location})" if issue.location else ""
            print(f"  - {issue.severity.upper()} {issue.code}{loc}: {issue.message}")
            if issue.remediation:
                print(f"    Remediation: {issue.remediation}")
    return 0 if report.valid else 1


def _detect_and_run(content: str, *, as_json: bool, as_sarif: bool) -> int:
    stripped = content.lstrip()
    if stripped.startswith("<"):
        return _print_report(validate_ern43(content), as_json=as_json, as_sarif=as_sarif)
    if "\nACK" in content or stripped.startswith("ACK"):
        ack_report = explain_ack(content)
        print(ack_report.model_dump_json(indent=2))
        return 0 if ack_report.rejected_count == 0 else 1
    return _print_report(validate_cwr(content), as_json=as_json, as_sarif=as_sarif)


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for ddex-cwr-validator / ddex-cwr-check."""
    parser = argparse.ArgumentParser(prog="ddex-cwr-validator", description="DDEX ERN 4.3 & CISAC CWR validator.")
    sub = parser.add_subparsers(dest="command", required=True)

    for cmd_name in ["check", "check-ern", "check-cwr", "explain-ack"]:
        p = sub.add_parser(cmd_name)
        p.add_argument("file", help="Path to input file")
        p.add_argument("--json", action="store_true", help="Output JSON")
        p.add_argument("--sarif", action="store_true", help="Output SARIF v2.1.0")

    serve_p = sub.add_parser("serve")
    serve_p.add_argument("--host", default="127.0.0.1")
    serve_p.add_argument("--port", type=int, default=8082)

    lic_p = sub.add_parser("verify-license")
    lic_p.add_argument("token", help="License key or ddex_cwr_offline_... token")

    sub.add_parser("benchmark")

    args = parser.parse_args(argv)
    if args.command == "check":
        return _detect_and_run(_read_text(args.file), as_json=args.json, as_sarif=args.sarif)
    if args.command == "check-ern":
        return _print_report(validate_ern43(_read_text(args.file)), as_json=args.json, as_sarif=args.sarif)
    if args.command == "check-cwr":
        return _print_report(validate_cwr(_read_text(args.file)), as_json=args.json, as_sarif=args.sarif)
    if args.command == "explain-ack":
        rep = explain_ack(_read_text(args.file))
        print(rep.model_dump_json(indent=2))
        return 0
    if args.command == "serve":
        uvicorn.run(create_app(), host=args.host, port=args.port)
        return 0
    if args.command == "verify-license":
        db_path = Path(os.environ.get("DDEX_CWR_DB_PATH", "ddex_cwr_audit.db"))
        vault = AuditVault(db_path)
        active = vault.is_license_active(args.token)
        print(json.dumps({"active": active}))
        return 0 if active else 1
    if args.command == "benchmark":
        t0 = time.perf_counter()
        for _ in range(200):
            validate_ern43(SAMPLE_ERN43_XML)
            validate_cwr(SAMPLE_CWR_V21)
            explain_ack(SAMPLE_ACK_CWR)
        elapsed = time.perf_counter() - t0
        print(json.dumps({"iterations": 200, "elapsed_seconds": round(elapsed, 4)}))
        return 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
