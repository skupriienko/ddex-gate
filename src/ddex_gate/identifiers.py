"""Music industry identifier validators, checksum mathematics, and CWR share parsers."""

import re
from dataclasses import dataclass
from decimal import Decimal

ISRC_ERN43_RE = re.compile(r"^[A-Z]{2}[A-Z0-9]{3}\d{7}$")
ISWC_RE = re.compile(r"^T-?(\d{9})-?(\d)$")
IPI_BASE_RE = re.compile(r"^I-?(\d{9})-?(\d)$")
IPI_NAME_RE = re.compile(r"^\d{11}$")
ICPN_RE = re.compile(r"^\d{12,14}$")
DPID_RE = re.compile(r"^PADPIDA\d{10}[0-9A-Z]$")
ISO8601_DURATION_RE = re.compile(
    r"^P(?:(\d+)Y)?(?:(\d+)M)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+(?:\.\d+)?)S)?)?$"
)
BCP47_RE = re.compile(r"^[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*$")
ISO8601_TZ_DATETIME_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


@dataclass(frozen=True)
class IdentifierCheck:
    """Result of an identifier or format validation."""

    valid: bool
    normalized: str
    message: str = ""


def validate_isrc(value: str) -> IdentifierCheck:
    """Validate ISO 3901 ISRC for DDEX ERN 4.3 (strictly 12 chars without hyphens)."""
    cleaned = value.strip()
    if "-" in cleaned:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="ERN 4.3 requires 12-character ISRC without hyphens (ISO 3901).",
        )
    if not ISRC_ERN43_RE.match(cleaned):
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Invalid ISRC format; expected ^[A-Z]{2}[A-Z0-9]{3}\\d{7}$ (12 chars).",
        )
    return IdentifierCheck(valid=True, normalized=cleaned)


def validate_icpn(value: str) -> IdentifierCheck:
    """Validate ICPN (UPC-12, EAN-13, GTIN-14) using GS1 Modulo-10 weights 3, 1 right-to-left."""
    cleaned = value.strip()
    if not ICPN_RE.match(cleaned) or len(cleaned) not in {12, 13, 14}:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="ICPN must be 12 (UPC), 13 (EAN), or 14 (GTIN) digits.",
        )
    digits = [int(ch) for ch in cleaned]
    payload = digits[:-1]
    check_digit = digits[-1]
    total = 0
    for idx, digit in enumerate(reversed(payload)):
        weight = 3 if idx % 2 == 0 else 1
        total += digit * weight
    expected = (10 - (total % 10)) % 10
    if check_digit != expected:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message=f"GS1 Modulo-10 check digit mismatch: expected {expected}, got {check_digit}.",
        )
    return IdentifierCheck(valid=True, normalized=cleaned)


def validate_iswc(value: str) -> IdentifierCheck:
    """Validate ISWC (ISO 15707): T-NNNNNNNNN-C or TNNNNNNNNNC."""
    cleaned = value.strip()
    match = ISWC_RE.match(cleaned)
    if not match:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Invalid ISWC format; expected T-NNNNNNNNN-C or TNNNNNNNNNC.",
        )
    body, check_str = match.group(1), match.group(2)
    total = 1 + sum((idx + 1) * int(ch) for idx, ch in enumerate(body))
    expected = (10 - (total % 10)) % 10
    if int(check_str) != expected:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message=f"ISWC ISO 15707 check digit mismatch: expected {expected}, got {check_str}.",
        )
    return IdentifierCheck(valid=True, normalized=f"T-{body}-{check_str}")


def validate_ipi_base(value: str) -> IdentifierCheck:
    """Validate CISAC IPI Base Number: I-NNNNNNNNN-C."""
    cleaned = value.strip()
    match = IPI_BASE_RE.match(cleaned)
    if not match:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Invalid IPI Base format; expected I-NNNNNNNNN-C.",
        )
    body, check_str = match.group(1), match.group(2)
    total = 2 + sum((idx + 1) * int(ch) for idx, ch in enumerate(body))
    expected = (10 - (total % 10)) % 10
    if int(check_str) != expected:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message=f"IPI Base check digit mismatch: expected {expected}, got {check_str}.",
        )
    return IdentifierCheck(valid=True, normalized=f"I-{body}-{check_str}")


def validate_ipi_name(value: str, *, allow_uncontrolled: bool = False) -> IdentifierCheck:
    """Validate CISAC IPI Name Number (11 digits, Mod-101)."""
    cleaned = value.strip()
    if cleaned == "" or cleaned == "00000000000":
        if allow_uncontrolled:
            return IdentifierCheck(valid=True, normalized=cleaned)
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="IPI Name # is required for controlled parties.",
        )
    if not IPI_NAME_RE.match(cleaned):
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="IPI Name # must be exactly 11 numeric digits.",
        )
    weighted_sum = sum(int(cleaned[i]) * (10 - i) for i in range(9))
    rem = weighted_sum % 101
    expected = "00" if rem == 0 else f"{(101 - rem) % 100:02d}"
    actual = cleaned[9:11]
    if actual != expected:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message=f"IPI Name Mod-101 check digits mismatch: expected {expected}, got {actual}.",
        )
    return IdentifierCheck(valid=True, normalized=cleaned)


def validate_dpid(value: str) -> IdentifierCheck:
    """Validate DDEX Party ID (DPID) format PADPIDA..."""
    cleaned = value.strip()
    if not DPID_RE.match(cleaned):
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Invalid DDEX DPID; expected PADPIDA followed by 10 digits and 1 check character.",
        )
    return IdentifierCheck(valid=True, normalized=cleaned)


def validate_iso8601_duration(value: str) -> IdentifierCheck:
    """Validate ISO 8601 duration and ensure it is non-zero for SoundRecording."""
    cleaned = value.strip()
    match = ISO8601_DURATION_RE.match(cleaned)
    if not match or cleaned in {"P", "PT"}:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Invalid ISO 8601 duration (expected e.g. PT3M45S).",
        )
    total_seconds = (
        int(match.group(1) or 0) * 31536000
        + int(match.group(2) or 0) * 2592000
        + int(match.group(3) or 0) * 86400
        + int(match.group(4) or 0) * 3600
        + int(match.group(5) or 0) * 60
        + float(match.group(6) or 0.0)
    )
    if total_seconds <= 0:
        return IdentifierCheck(
            valid=False,
            normalized=cleaned,
            message="Duration must be strictly greater than zero.",
        )
    return IdentifierCheck(valid=True, normalized=cleaned)


def parse_cwr_share(raw_5digits: str) -> Decimal:
    """Parse 5-digit CWR share (999v99) into exact Decimal percentage (e.g. '05000' -> Decimal('50.00'))."""
    cleaned = raw_5digits.strip()
    if len(cleaned) != 5 or not cleaned.isdigit():
        raise ValueError(f"CWR share must be 5 numeric digits (999v99), got {raw_5digits!r}")
    return (Decimal(cleaned) / Decimal("100")).quantize(Decimal("0.01"))
