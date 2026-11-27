# Commercial License & SLA (`ddex-ern43-cwr-validator`)

This project is dual-licensed:

1. **Apache License 2.0 (`LICENSE`)** — Free for open-source, academic, and Seed-tier organizations (`< 200` employees) running with `DDEX_CWR_ENFORCE_LICENSE=0`.
2. **Commercial Enterprise License (`$149.00/mo`)** — Required for organizations with `>= 200` employees, managed SaaS deployments, or environments enforcing `DDEX_CWR_ENFORCE_LICENSE=1` with `X-Ddex-Cwr-License` verification, Paddle Merchant-of-Record (`HMAC-SHA256`) webhook provisioning, offline signed tokens (`ddex_cwr_offline_...`), and Common Paper SLA v1.0.

## Common Paper Cloud Service Agreement & SLA v1.0 Summary

- **Uptime Commitment:** 99.9% monthly availability for licensed API & MCP endpoints.
- **Support Response:** 1 business day for Sev-1 validation/ingestion blockers.
- **Offline & Air-Gapped Deployments:** Supported via Ed25519/HMAC signed `ddex_cwr_offline_...` tokens verified locally with zero outbound network calls.
- **Audit Vault:** SQLite WAL-backed immutable validation audit log (`storage.py`) with SARIF v2.1.0 export.
