# DDEX ERN 4.3 & CISAC CWR v2.1/v2.2 Validator

Industrial-grade pre-flight validator, royalty split auditor, and society `ACK`/`MSG` explainer for **DDEX Electronic Release Notification (`ERN 4.3` / `4.3.2`)** and **CISAC Common Works Registration (`CWR v2.1` / `v2.2`)**.

## Key Capabilities

- **DDEX ERN 4.3 / 4.3.2 XML Validator:**
  - XXE / `<!DOCTYPE` / `<!ENTITY` rejection before XML parsing.
  - Namespace enforcement (`http://ddex.net/xml/ern/43`), flagging legacy `ern/382` and `ern/411` mismatches.
  - Mandatory root attributes (`@AvsVersionId`, `@LanguageAndScriptCode` BCP-47, `@ReleaseProfileVersionId`).
  - Strict XSD top-level element sequence (`MessageHeader` -> `PartyList` -> `ResourceList` -> `CueSheetList`/`ChapterList` -> `ReleaseList` -> `DealList`).
  - `MessageHeader` DPID (`PADPIDA...`) and ISO-8601 timezone checks.
  - Referential integrity across `PartyReference`, `ResourceReference`, `ReleaseReference`, and `DealReleaseReference`.
  - ISO 3901 ISRC (12 chars, no hyphens), GS1 ICPN Mod-10 (`UPC-12`/`EAN-13`/`GTIN-14`), non-zero ISO 8601 `Duration`, and DDEX AVS checks.
- **CISAC CWR v2.1 / v2.2 & The MLC CWR Guide:**
  - Fixed-width ASCII parser (`HDR`, `GRH`, `NWR`/`REV`, `SPU`/`OPU`, `SPT`/`OPT`, `SWR`/`OWR`, `SWT`/`OWT`, `GRT`, `TRL`).
  - Exact `Decimal` `999v99` share math (`100.00% ± 0.06%` PR/MR/SR ownership & per-TIS territory splits, writer PR `>= 50.00%`, composer `C`/`CA` check).
  - `ISWC` (ISO 15707), `IPI Base` (Mod-10), `IPI Name` (Mod-101) checksum verification.
  - `GRT` and `TRL` physical line and transaction count verification.
- **Society `ACK` + `MSG` Explainer:** Translates `CO`, `RJ`, `DU`, `NP`, `AS`, `RA`, `AC` and `MSG` levels (`F`/`R`/`T`/`G`/`E`) into actionable remediation steps.
- **Zero-Build Strict-CSP Web UI, CLI, REST API, SARIF v2.1.0, MCP JSON-RPC 2.0, and Rust Core.**

## Quick Start

```bash
# Auto-detect and validate ERN 4.3 XML, CWR, or ACK files
ddex-cwr-validator check release.xml
ddex-cwr-validator check catalog.v21 --sarif
ddex-cwr-validator explain-ack return.ack

# Start strict-CSP Web UI & REST/MCP API on 127.0.0.1:8082
ddex-cwr-validator serve --host 127.0.0.1 --port 8082
```

## Licensing

- **Apache-2.0 (`LICENSE`)**: Open-source and Seed tier (`< 200` employees, `DDEX_CWR_ENFORCE_LICENSE=0`).
- **Commercial Enterprise (`LICENSE-COMMERCIAL.md`, `$149.00/mo`)**: Common Paper SLA v1.0, `DDEX_CWR_ENFORCE_LICENSE=1`, Paddle MoR webhook provisioning, and offline signed tokens (`ddex_cwr_offline_...`).
