"""Quickstart example for ddex-gate."""

from ddex_gate import validate_ern43


def main() -> None:
    sample_xml = """<?xml version="1.0" encoding="UTF-8"?>
<ern:NewReleaseMessage xmlns:ern="http://ddex.net/xml/ern/43" MessageSchemaVersionId="ern/43">
  <MessageHeader>
    <MessageId>MSG-2026-001</MessageId>
    <MessageCreatedDateTime>2026-12-08T00:00:00Z</MessageCreatedDateTime>
  </MessageHeader>
</ern:NewReleaseMessage>
"""
    report = validate_ern43(sample_xml)
    print(f"Valid: {report.valid} | Issues: {len(report.issues)}")


if __name__ == "__main__":
    main()
