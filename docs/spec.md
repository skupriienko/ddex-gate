# `ddex-gate` Specification (v1.0.1)

## Overview

Eliminate DSP ingest rejections and royalty-split disputes before delivery. Validates DDEX ERN 4.3/4.3.2 XML, CISAC CWR v2.1/v2.2, publisher shares, and ACK/MSG explanations.

## Problem Statement

Record labels and music publishers lose weeks of streaming revenue when a single malformed DDEX ERN 4.3 release or unbalanced CISAC CWR split triggers an opaque DSP or PRO rejection. Debugging raw ACK/MSG files by hand slows every catalog drop.

## Public Python API (`ddex_gate`)

- `AckExplanationReport`
- `ValidationIssue`
- `ValidationReport`
- `__version__`
- `explain_ack`
- `validate_cwr`
- `validate_ern43`

## CLI Interface

Primary entrypoint: `ddex-gate`

Subcommands:

- `serve`
- `verify-license`
- `benchmark`

Exit codes:
- `0`: Validation passed or informational command succeeded.
- `1`: Validation failed (errors detected) or invalid arguments.

## Rust Acceleration

Includes a Pure Safe Rust (`#![forbid(unsafe_code)]`) crate under `rust/` with deterministic Python fallback.

## Security & Determinism

- Zero `#![forbid(unsafe_code)]` violations across Python and Rust sources.
- Zero hardcoded credentials or secret tokens.
- Offline-first deterministic validation by default.
