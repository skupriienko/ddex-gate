# Architecture & Usage Guide

## 5-Layer Engineering Proposal Rationale

### 1. CS / OS / Protocol Fundamentals
Music supply-chain ingestion relies on two orthogonal wire protocols: **DDEX ERN 4.3/4.3.2** (namespaced XML with strict XSD element ordering and cross-element IDREFs) and **CISAC CWR v2.1/v2.2** (fixed-width ASCII flat files with hierarchical `HDR -> GRH -> NWR/REV -> SPU/SPT/SWR/SWT -> GRT -> TRL` state machines and physical line-count trailers). Both protocols are deterministic context-free/regular grammars that can be validated in linear $O(N)$ time without external network lookups.

### 2. Threat Model / Failure Mode
- **XXE & Billion Laughs:** Untrusted DDEX XML submitted to ingestion APIs can trigger external entity resolution (`<!ENTITY`) or DTD expansion (`<!DOCTYPE`).
- **Floating-Point Royalty Drift:** Using IEEE-754 binary floats for `999v99` CWR shares introduces rounding drift (`50.00 + 33.33 + 16.67 != 100.00`), causing false positives/negatives around the CISAC `±0.06%` tolerance window.
- **XSS in Browser Remediation Views:** Rendering untrusted XML tags or CWR work titles via `innerHTML` in a web validator enables DOM-based XSS.
- **SQLite Handle Leaks:** In Python 3.14, `with sqlite3.connect(...) as conn:` commits/rolls back transactions but does not close the underlying file descriptor, causing `ResourceWarning` and FD exhaustion under load.

### 3. Engineering Trade-off & Design Choice
- **Dual-Core Python + Rust:** Python provides rapid FastAPI/Pydantic/CLI/SARIF orchestration, while a zero-dependency Rust 2021 crate (`rust/src/lib.rs`) mirrors the hot-path identifier checksums and CWR trailer verifiers for native embedding.
- **Zero-Build Strict-CSP UI:** Serving static HTML5, CSS, and vanilla JS from `ui.py` with `Content-Security-Policy: default-src 'self'; script-src 'self'; style-src 'self'` eliminates Node/npm supply-chain risk and prevents inline script execution.
- **Offline Signed Tokens:** Supporting `ddex_cwr_offline_...` HMAC-SHA256 tokens alongside Paddle MoR webhooks enables air-gapped enterprise deployments.

### 4. Language Runtime & Stdlib Implementation
- XML parsing uses `xml.etree.ElementTree.fromstring` guarded by a pre-parse `<!DOCTYPE`/`<!ENTITY` regex check.
- Share math uses `decimal.Decimal` quantized to `0.01` (`Decimal("99.94") <= total <= Decimal("100.06")`).
- SQLite connections use `contextlib.closing(sqlite3.connect(self.db_path))` with `PRAGMA journal_mode=WAL;` and explicit `with conn:` transaction blocks.
- Web UI DOM updates use `document.createElement` and `.textContent` exclusively (zero `innerHTML`/`outerHTML`).

### 5. SDK / Package Use Cases & Edge Cases
- **CI/CD Pre-Flight Gate:** Run `ddex-cwr-validator check release.xml --sarif` in GitHub Actions to block broken deliveries before DSP/society upload.
- **Edge Cases Handled:** Uncontrolled `OPU`/`OWR` parties with blank/`00000000000` IPI Name # are permitted while controlled `SPU`/`SWR` parties require valid Mod-101 IPI Name #; empty/malformed inputs return structured `ValidationReport` errors without raising unhandled exceptions.
