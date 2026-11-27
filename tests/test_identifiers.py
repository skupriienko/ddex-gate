"""Unit tests for music industry identifiers, checksums, and CWR share math."""

from decimal import Decimal

import pytest

from ddex_ern43_cwr_validator.identifiers import (
    parse_cwr_share,
    validate_dpid,
    validate_icpn,
    validate_ipi_base,
    validate_ipi_name,
    validate_iso8601_duration,
    validate_isrc,
    validate_iswc,
)


def test_isrc_valid_and_invalid_ern43() -> None:
    assert validate_isrc("USRC17607839").valid is True
    # ERN 4.3 strictly forbids hyphens in ISRC
    res_hyphen = validate_isrc("US-RC1-76-07839")
    assert res_hyphen.valid is False
    assert "12" in res_hyphen.message or "hyphen" in res_hyphen.message.lower()
    assert validate_isrc("12RC17607839").valid is False
    assert validate_isrc("USRC1760783A").valid is False


def test_icpn_gs1_mod10_upc12_ean13_gtin14() -> None:
    # Valid UPC-12: 036000291452
    assert validate_icpn("036000291452").valid is True
    # Valid EAN-13: 4006381333931
    assert validate_icpn("4006381333931").valid is True
    # Valid GTIN-14: 10614141000415
    assert validate_icpn("10614141000415").valid is True
    # Bad check digit
    bad = validate_icpn("036000291453")
    assert bad.valid is False
    assert "check" in bad.message.lower()
    # Wrong length
    assert validate_icpn("12345").valid is False


def test_iswc_iso15707_checksum() -> None:
    # T-034524680-1: S = 1 + 1*0 + 2*3 + 3*4 + 4*5 + 5*2 + 6*4 + 7*6 + 8*8 + 9*0 = 1+0+6+12+20+10+24+42+64+0 = 179 -> (10 - 9)%10 = 1
    assert validate_iswc("T-034524680-1").valid is True
    assert validate_iswc("T0345246801").valid is True
    bad = validate_iswc("T-034524680-2")
    assert bad.valid is False
    assert "check" in bad.message.lower()


def test_ipi_base_and_ipi_name_mod101() -> None:
    # IPI Base: I-000000229-7 -> S = 2 + 7*2 + 8*2 + 9*9 = 2 + 14 + 16 + 81 = 113 -> (10 - 3)%10 = 7
    assert validate_ipi_base("I-000000229-7").valid is True
    assert validate_ipi_base("I-000000229-8").valid is False

    # IPI Name Mod-101: 00014107338
    # digits d0..d8 = 0,0,0,1,4,1,0,7,3; weights 10..2:
    # 0*10+0*9+0*8+1*7+4*6+1*5+0*4+7*3+3*2 = 7+24+5+21+6 = 63; 101 - 63 = 38 -> "38"
    assert validate_ipi_name("00014107338").valid is True
    assert validate_ipi_name("00014107339").valid is False
    # Uncontrolled blank / zeros allowed when allow_uncontrolled=True
    assert validate_ipi_name("00000000000", allow_uncontrolled=True).valid is True
    assert validate_ipi_name("00000000000", allow_uncontrolled=False).valid is False


def test_cwr_share_and_duration_and_dpid() -> None:
    assert parse_cwr_share("05000") == Decimal("50.00")
    assert parse_cwr_share("10000") == Decimal("100.00")
    assert parse_cwr_share("00000") == Decimal("0.00")
    with pytest.raises(ValueError):
        parse_cwr_share("ABCDE")

    assert validate_iso8601_duration("PT3M45S").valid is True
    assert validate_iso8601_duration("PT0S").valid is False
    assert validate_iso8601_duration("3:45").valid is False

    assert validate_dpid("PADPIDA2014120301G").valid is True
    assert validate_dpid("BADID12345").valid is False
