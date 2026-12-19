# `ddex-gate`

![Version](https://img.shields.io/badge/version-1.0.1-blue)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/downloads/)

**DDEX ERN 4.3 & CISAC CWR Validator** — Eliminate DSP ingest rejections and royalty-split disputes before delivery. Validates DDEX ERN 4.3/4.3.2 XML, CISAC CWR v2.1/v2.2, publisher shares, and ACK/MSG explanations.

## Why This Exists

Record labels and music publishers lose weeks of streaming revenue when a single malformed DDEX ERN 4.3 release or unbalanced CISAC CWR split triggers an opaque DSP or PRO rejection. Debugging raw ACK/MSG files by hand slows every catalog drop.

## Quickstart & Verified Examples

Install editable or from source in Python 3.11+:

```bash
pip install -e .
ddex-gate verify-license --json
python examples/quickstart.py
```

Key capabilities:

- **Zero Runtime Python Dependencies:** Runs on Python `>=3.11` standard library.
- **Deterministic Validation:** Repeatable pass/fail outputs suited for CI/CD gates and pre-flight audits.
- **Pure Safe Rust Acceleration:** Uses `#![forbid(unsafe_code)]` Rust core with automatic Python fallback.

## Technical Architecture & Specialist Reference

See [docs/spec.md](docs/spec.md) for the full technical specification, schema rules, and exit codes.

- `src/ddex_gate/__init__.py`: Public Python API (7 exported symbols).
- `src/ddex_gate/cli.py`: CLI entrypoint supporting `serve, verify-license, benchmark` subcommands.
- `rust/`: Pure Safe Rust (`#![forbid(unsafe_code)]`) crate for hot-path checks.
- `examples/quickstart.py`: Runnable end-to-end verification script.
- `tests/`: Unit, integration, property, and mutation/fuzz test suites.

## When NOT to Use

- **Not a DSP Delivery Transport:** Validates and explains ERN/CWR payloads locally; it does not run SFTP/AS2/API delivery to Spotify, Apple, or PROs.
- **Not a Rights Accounting Ledger:** Audits split totals and structural rules per message rather than replacing full royalty payout ledgers.
- **Not an Audio Transcoder:** Inspects metadata and XML/CWR syntax without touching FLAC/WAV assets.

## Maintainer

Serhii Kupriienko (@skupriienko) — https://github.com/skupriienko · https://skupriienko.github.io/
