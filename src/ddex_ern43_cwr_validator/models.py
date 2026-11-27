"""Pydantic v2 data models and SARIF v2.1.0 serializer for DDEX ERN 4.3 & CISAC CWR validation."""

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field


class Severity(StrEnum):
    """Validation issue severity levels."""

    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ValidationIssue(BaseModel):
    """Single validation finding with location, standard reference, and remediation."""

    code: str
    severity: Severity = Severity.ERROR
    message: str
    location: str = ""
    line: int | None = None
    remediation: str = ""
    pain_prevented: str = ""


class ValidationReport(BaseModel):
    """Unified validation report for DDEX ERN 4.3 XML or CISAC CWR files."""

    standard: str
    valid: bool
    error_count: int = 0
    warning_count: int = 0
    summary: str = ""
    pain_prevented_summary: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    issues: list[ValidationIssue] = Field(default_factory=list)

    def to_sarif(self) -> dict[str, Any]:
        """Convert report into SARIF v2.1.0 JSON structure."""
        rules_seen: dict[str, dict[str, Any]] = {}
        results: list[dict[str, Any]] = []

        for issue in self.issues:
            if issue.code not in rules_seen:
                rules_seen[issue.code] = {
                    "id": issue.code,
                    "shortDescription": {"text": issue.code},
                    "help": {"text": issue.remediation or issue.message},
                }
            level = "error" if issue.severity == Severity.ERROR else "warning"
            region: dict[str, Any] = {"startLine": issue.line if issue.line and issue.line > 0 else 1}
            results.append(
                {
                    "ruleId": issue.code,
                    "level": level,
                    "message": {"text": f"{issue.message} ({issue.remediation})".strip()},
                    "locations": [
                        {
                            "physicalLocation": {
                                "artifactLocation": {"uri": issue.location or "input"},
                                "region": region,
                            }
                        }
                    ],
                }
            )

        return {
            "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
            "version": "2.1.0",
            "runs": [
                {
                    "tool": {
                        "driver": {
                            "name": "ddex-ern43-cwr-validator",
                            "version": "1.0.0",
                            "rules": list(rules_seen.values()),
                        }
                    },
                    "results": results,
                }
            ],
        }


class AckMessageItem(BaseModel):
    """Single MSG record attached to an ACK transaction."""

    record_type: str
    message_level: str
    message_level_label: str
    validation_number: str
    message_text: str


class AckExplanationItem(BaseModel):
    """Parsed ACK transaction with human-readable status and remediation."""

    transaction_seq: str
    work_title: str
    submitter_work_id: str
    society_work_id: str
    status_code: str
    status_label: str
    remediation: str
    messages: list[AckMessageItem] = Field(default_factory=list)


class AckExplanationReport(BaseModel):
    """Complete ACK + MSG explanation report."""

    standard: str = "CISAC CWR ACK/MSG"
    total_acks: int = 0
    rejected_count: int = 0
    accepted_count: int = 0
    acks: list[AckExplanationItem] = Field(default_factory=list)
