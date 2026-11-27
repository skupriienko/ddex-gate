# Standards & Industry Pain Matrix

| Standard / Rule | Failure Mode Prevented | Validation Check Implemented |
| :--- | :--- | :--- |
| **DDEX ERN 4.3 Namespace** | Silent DSP delivery rejection from legacy `ern/382` or `ern/411` payloads | Exact `http://ddex.net/xml/ern/43` check with explicit legacy version diagnostics |
| **XXE / DOCTYPE Guard** | XML External Entity (XXE) & SSRF attacks in ingestion pipelines | Pre-parse rejection of `<!DOCTYPE` and `<!ENTITY` |
| **XSD Top-Level Sequence** | Strict XSD parser failure at major DSPs | Enforces `MessageHeader -> PartyList -> ResourceList -> CueSheetList/ChapterList -> ReleaseList -> DealList` |
| **Referential Integrity** | Missing artist credits, trackless releases, or unmonetized deals | Resolves all `PartyReference`, `ReleaseResourceReference`, and `DealReleaseReference` anchors |
| **ISO 3901 ISRC & GS1 ICPN** | Sound recording royalty tracking loss & barcode ingestion errors | 12-char hyphenless ISRC + GS1 Mod-10 (`3, 1` right-to-left) for UPC-12/EAN-13/GTIN-14 |
| **CWR 100% Ownership & TIS Split** | Society over-claim/under-claim suspense holds | Exact `Decimal` `999v99` sum in `[99.94%, 100.06%]` + writer PR `>= 50.00%` + composer `C`/`CA` |
| **IPI Name Mod-101 & ISWC Mod-10** | Writer/publisher royalty misattribution | Exact CISAC Mod-101 (`11`-digit) and ISO 15707 (`T-NNNNNNNNN-C`) checksums |
| **GRT / TRL Physical Counts** | File truncation or trailer checksum rejection at societies | Verifies group & file transaction counts and physical line counts |
| **Society ACK/MSG Return** | Cryptic `RJ`/`CO`/`DU` society rejections delaying payouts | Maps `ACK` status codes and `MSG` (`F`/`R`/`T`/`G`/`E`) into remediation steps |
