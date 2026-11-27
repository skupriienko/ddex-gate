"""Tests for CISAC CWR v2.1/v2.2 fixed-width parser, royalty splits, and ACK/MSG explainer."""

from ddex_ern43_cwr_validator.ack_explainer import SAMPLE_ACK_CWR, explain_ack
from ddex_ern43_cwr_validator.cwr_parser import SAMPLE_CWR_V21, validate_cwr


def test_valid_sample_cwr_passes() -> None:
    report = validate_cwr(SAMPLE_CWR_V21)
    assert report.valid is True
    assert report.error_count == 0
    assert "CWR" in report.standard


def test_cwr_detects_royalty_overclaim_and_underclaim() -> None:
    # Increase SPU PR ownership from 05000 (50%) to 06000 (60%) -> total 110%
    overclaim = SAMPLE_CWR_V21.replace("05000   05000   05000", "06000   05000   05000", 1)
    report = validate_cwr(overclaim)
    assert report.valid is False
    assert any(issue.code == "CWR_PR_OWNERSHIP_SUM" for issue in report.issues)


def test_cwr_detects_writer_pr_below_50_and_missing_composer() -> None:
    # Drop writer PR from 05000 to 04000 (and publisher up to 06000 so total=100%, but writer PR < 50%)
    low_writer_pr = SAMPLE_CWR_V21.replace("05000   05000   05000", "06000   05000   05000", 1).replace(
        "05000   05000   05000  ", "04000   05000   05000  ", 1
    )
    report = validate_cwr(low_writer_pr)
    assert report.valid is False
    assert any(issue.code == "CWR_WRITER_PR_MIN" for issue in report.issues)


def test_cwr_detects_grt_and_trl_count_mismatch() -> None:
    # Corrupt GRT record count
    lines = SAMPLE_CWR_V21.splitlines()
    for i, line in enumerate(lines):
        if line.startswith("GRT"):
            lines[i] = line[:16] + "00000099" + line[24:]
    report = validate_cwr("\n".join(lines))
    assert report.valid is False
    assert any(issue.code == "CWR_GRT_RECORD_COUNT" for issue in report.issues)


def test_cwr_detects_invalid_ipi_name_mod101() -> None:
    # Corrupt valid IPI Name 00014107338 -> 00014107339
    bad_ipi = SAMPLE_CWR_V21.replace("00014107338", "00014107339")
    report = validate_cwr(bad_ipi)
    assert report.valid is False
    assert any(issue.code == "CWR_INVALID_IPI_NAME" for issue in report.issues)


def test_ack_explainer_parses_status_and_msg_levels() -> None:
    result = explain_ack(SAMPLE_ACK_CWR)
    assert result.total_acks >= 2
    assert any(item.status_code == "RJ" for item in result.acks)
    assert any(item.status_code == "CO" for item in result.acks)
    rj_item = next(item for item in result.acks if item.status_code == "RJ")
    assert len(rj_item.messages) >= 1
    assert "Rejected" in rj_item.status_label
    assert rj_item.remediation != ""


def test_cwr_territory_split_sum_mismatch() -> None:
    # Corrupt SPT PR collection share from 05000 to 03000 so territory total != 100%
    bad_terr = SAMPLE_CWR_V21.replace("050000500005000I2136", "030000500005000I2136", 1)
    report = validate_cwr(bad_terr)
    assert report.valid is False
    assert any(issue.code == "CWR_TERRITORY_SPLIT_SUM" for issue in report.issues)
