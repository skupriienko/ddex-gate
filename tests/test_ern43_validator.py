"""Tests for DDEX ERN 4.3 / 4.3.2 XML validation."""

from ddex_ern43_cwr_validator.ern43_validator import SAMPLE_ERN43_XML, validate_ern43


def test_valid_sample_ern43_passes() -> None:
    report = validate_ern43(SAMPLE_ERN43_XML)
    assert report.valid is True
    assert report.error_count == 0
    assert report.standard == "DDEX ERN 4.3"


def test_ern43_rejects_xxe_doctype() -> None:
    xxe_xml = '<?xml version="1.0"?><!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><NewReleaseMessage/>'
    report = validate_ern43(xxe_xml)
    assert report.valid is False
    assert any(issue.code == "ERN_XXE_FORBIDDEN" for issue in report.issues)


def test_ern43_flags_legacy_namespace_382_and_411() -> None:
    legacy_382 = SAMPLE_ERN43_XML.replace("http://ddex.net/xml/ern/43", "http://ddex.net/xml/ern/382")
    report_382 = validate_ern43(legacy_382)
    assert report_382.valid is False
    assert any(issue.code == "ERN_NAMESPACE_MISMATCH" and "382" in issue.message for issue in report_382.issues)

    legacy_411 = SAMPLE_ERN43_XML.replace("http://ddex.net/xml/ern/43", "http://ddex.net/xml/ern/411")
    report_411 = validate_ern43(legacy_411)
    assert report_411.valid is False
    assert any(issue.code == "ERN_NAMESPACE_MISMATCH" and "411" in issue.message for issue in report_411.issues)


def test_ern43_validates_root_attributes_and_sequence() -> None:
    bad_attrs = (
        SAMPLE_ERN43_XML.replace('AvsVersionId="4"', 'AvsVersionId="abc"')
        .replace('LanguageAndScriptCode="en"', 'LanguageAndScriptCode="123_BAD"')
        .replace('ReleaseProfileVersionId="Audio"', 'ReleaseProfileVersionId="InvalidProfile"')
    )
    report = validate_ern43(bad_attrs)
    codes = {issue.code for issue in report.issues}
    assert "ERN_INVALID_AVS_VERSION" in codes
    assert "ERN_INVALID_BCP47" in codes
    assert "ERN_INVALID_RELEASE_PROFILE" in codes

    # Swap ReleaseList and ResourceList to break XSD sequence
    out_of_order = SAMPLE_ERN43_XML.replace("<ResourceList>", "<TEMP_RL>").replace("</ResourceList>", "</TEMP_RL>")
    # Move ReleaseList before TEMP_RL
    start_rel = out_of_order.index("<ReleaseList>")
    end_rel = out_of_order.index("</ReleaseList>") + len("</ReleaseList>")
    rel_block = out_of_order[start_rel:end_rel]
    out_of_order = out_of_order[:start_rel] + out_of_order[end_rel:]
    out_of_order = out_of_order.replace("<TEMP_RL>", rel_block + "\n  <ResourceList>").replace(
        "</TEMP_RL>", "</ResourceList>"
    )
    seq_report = validate_ern43(out_of_order)
    assert seq_report.valid is False
    assert any(issue.code == "ERN_XSD_SEQUENCE_ORDER" for issue in seq_report.issues)


def test_ern43_referential_integrity_and_duplicate_ids() -> None:
    dangling = SAMPLE_ERN43_XML.replace(
        "<DealReleaseReference>R1</DealReleaseReference>", "<DealReleaseReference>R999</DealReleaseReference>"
    )
    report = validate_ern43(dangling)
    assert report.valid is False
    assert any(issue.code == "ERN_DANGLING_RELEASE_REF" for issue in report.issues)

    dangling_party = SAMPLE_ERN43_XML.replace(
        "<DisplayArtistPartyReference>P1</DisplayArtistPartyReference>",
        "<DisplayArtistPartyReference>P999</DisplayArtistPartyReference>",
    )
    report_p = validate_ern43(dangling_party)
    assert report_p.valid is False
    assert any(issue.code == "ERN_DANGLING_PARTY_REF" for issue in report_p.issues)


def test_ern43_avs_codes_and_deal_dates_and_missing_deals() -> None:
    bad_avs = (
        SAMPLE_ERN43_XML.replace(
            "<CommercialModelType>SubscriptionModel</CommercialModelType>",
            "<CommercialModelType>FreePiracyModel</CommercialModelType>",
        )
        .replace("<UseType>OnDemandStream</UseType>", "<UseType>InvalidUseType</UseType>")
        .replace("<StartDate>2026-01-01</StartDate>", "<StartDate>2027-01-01</StartDate>")
        .replace("<EndDate>2028-01-01</EndDate>", "<EndDate>2026-06-01</EndDate>")
    )
    report = validate_ern43(bad_avs)
    codes = {issue.code for issue in report.issues}
    assert "ERN_INVALID_AVS_VALUE" in codes
    assert "ERN_DEAL_DATE_ORDER" in codes

    no_deals = SAMPLE_ERN43_XML.replace(
        "<DealReleaseReference>R1</DealReleaseReference>", "<DealReleaseReference>R_OTHER</DealReleaseReference>"
    )
    report_no_deals = validate_ern43(no_deals)
    assert any(issue.code == "ERN_MISSING_RELEASE_DEAL" for issue in report_no_deals.issues)


def test_ern43_message_header_dpid_and_timezone() -> None:
    bad_hdr = SAMPLE_ERN43_XML.replace("PADPIDA2014120301G", "INVALID_DPID").replace(
        "2026-01-01T12:00:00Z", "2026-01-01T12:00:00"
    )
    report = validate_ern43(bad_hdr)
    codes = {issue.code for issue in report.issues}
    assert "ERN_INVALID_DPID" in codes
    assert "ERN_INVALID_DATETIME_TZ" in codes
