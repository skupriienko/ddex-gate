"""DDEX ERN 4.3 / 4.3.2 XML validator (XXE guard, XSD sequence, AVS, DPID, ISRC, ICPN, referential integrity)."""

import re
import xml.etree.ElementTree as ET

from ddex_ern43_cwr_validator.identifiers import (
    BCP47_RE,
    ISO8601_TZ_DATETIME_RE,
    validate_dpid,
    validate_icpn,
    validate_iso8601_duration,
    validate_isrc,
)
from ddex_ern43_cwr_validator.models import Severity, ValidationIssue, ValidationReport

ERN43_NAMESPACE = "http://ddex.net/xml/ern/43"
XXE_PATTERN = re.compile(r"<!\s*(?:DOCTYPE|ENTITY)\b", re.IGNORECASE)

ALLOWED_RELEASE_PROFILES = {
    "Audio",
    "Video",
    "MixedMedia",
    "Ringtone",
    "SimpleAudioSingle",
    "CommonReleaseTypes/14/AudioAlbumMusicOnly",
    "CommonReleaseTypes/14/AudioSingle",
    "CommonReleaseTypes/14/VideoSingle",
}

ALLOWED_COMMERCIAL_MODELS = {
    "SubscriptionModel",
    "PayAsYouGoModel",
    "AdvertisementSupportedModel",
    "FreeOfChargeModel",
    "RightsClaimModel",
    "AsPerContract",
}

ALLOWED_USE_TYPES = {
    "OnDemandStream",
    "PermanentDownload",
    "ConditionalDownload",
    "NonInteractiveStream",
    "Stream",
    "UserMakeAvailableLabelProvided",
    "UserMakeAvailableUserProvided",
    "UseAsRingtone",
}

ALLOWED_RELEASE_TYPES = {
    "Album",
    "Single",
    "EP",
    "TrackRelease",
    "Bundle",
    "ClassicalAlbum",
    "VideoAlbum",
    "VideoSingle",
    "RingtoneRelease",
}

ALLOWED_CONTRIBUTOR_ROLES = {
    "MainArtist",
    "FeaturedArtist",
    "Composer",
    "Lyricist",
    "ComposerLyricist",
    "Producer",
    "AssociatedPerformer",
    "StudioPersonnel",
    "MixingEngineer",
    "MasteringEngineer",
    "Arranger",
}

TOP_LEVEL_ORDER = [
    "MessageHeader",
    "PartyList",
    "ResourceList",
    "CueSheetList",
    "ChapterList",
    "ReleaseList",
    "DealList",
]
REQUIRED_TOP_LEVEL = {"MessageHeader", "ResourceList", "ReleaseList", "DealList"}
ISO_3166_ALPHA2_RE = re.compile(r"^[A-Z]{2}$")
TIS_CODE_RE = re.compile(r"^\d{4}$")

SAMPLE_ERN43_XML = """<?xml version="1.0" encoding="UTF-8"?>
<ern:NewReleaseMessage xmlns:ern="http://ddex.net/xml/ern/43"
    AvsVersionId="4"
    LanguageAndScriptCode="en"
    ReleaseProfileVersionId="Audio">
  <MessageHeader>
    <MessageThreadId>THREAD-2026-0001</MessageThreadId>
    <MessageId>MSG-2026-0001</MessageId>
    <MessageSender>
      <PartyId>PADPIDA2014120301G</PartyId>
      <PartyName><FullName>Acme Distribution</FullName></PartyName>
    </MessageSender>
    <MessageRecipient>
      <PartyId>PADPIDA2014120302E</PartyId>
      <PartyName><FullName>Global DSP</FullName></PartyName>
    </MessageRecipient>
    <MessageCreatedDateTime>2026-01-01T12:00:00Z</MessageCreatedDateTime>
  </MessageHeader>
  <PartyList>
    <Party>
      <PartyReference>P1</PartyReference>
      <PartyName><FullName>The Midnight Echo</FullName></PartyName>
    </Party>
  </PartyList>
  <ResourceList>
    <SoundRecording>
      <ResourceReference>A1</ResourceReference>
      <SoundRecordingId>
        <ISRC>USRC17607839</ISRC>
      </SoundRecordingId>
      <ReferenceTitle><TitleText>Neon Horizon</TitleText></ReferenceTitle>
      <Duration>PT3M45S</Duration>
      <DisplayArtist>
        <DisplayArtistPartyReference>P1</DisplayArtistPartyReference>
      </DisplayArtist>
      <Contributor>
        <ContributorPartyReference>P1</ContributorPartyReference>
        <Role>MainArtist</Role>
      </Contributor>
    </SoundRecording>
  </ResourceList>
  <ReleaseList>
    <Release>
      <ReleaseReference>R1</ReleaseReference>
      <ReleaseId>
        <ICPN>036000291452</ICPN>
      </ReleaseId>
      <ReleaseType>Single</ReleaseType>
      <ReleaseResourceReferenceList>
        <ReleaseResourceReference>A1</ReleaseResourceReference>
      </ReleaseResourceReferenceList>
    </Release>
  </ReleaseList>
  <DealList>
    <ReleaseDeal>
      <DealReleaseReference>R1</DealReleaseReference>
      <Deal>
        <DealTerms>
          <CommercialModelType>SubscriptionModel</CommercialModelType>
          <UseType>OnDemandStream</UseType>
          <TerritoryCode>Worldwide</TerritoryCode>
          <ValidityPeriod>
            <StartDate>2026-01-01</StartDate>
            <EndDate>2028-01-01</EndDate>
          </ValidityPeriod>
        </DealTerms>
      </Deal>
    </ReleaseDeal>
  </DealList>
</ern:NewReleaseMessage>
"""


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag


def _namespace(tag: str) -> str:
    if tag.startswith("{") and "}" in tag:
        return tag[1:].split("}", 1)[0]
    return ""


def _add_issue(
    issues: list[ValidationIssue],
    *,
    code: str,
    message: str,
    location: str,
    remediation: str,
    pain_prevented: str,
    severity: Severity = Severity.ERROR,
) -> None:
    issues.append(
        ValidationIssue(
            code=code,
            severity=severity,
            message=message,
            location=location,
            remediation=remediation,
            pain_prevented=pain_prevented,
        )
    )


def _validate_root(root: ET.Element, issues: list[ValidationIssue]) -> None:
    if _local_name(root.tag) != "NewReleaseMessage":
        _add_issue(
            issues,
            code="ERN_INVALID_ROOT",
            message=f"Expected root <NewReleaseMessage>, got <{_local_name(root.tag)}>.",
            location="/",
            remediation="Use <ern:NewReleaseMessage> as the XML root element.",
            pain_prevented="Prevents immediate DSP ingestion schema rejection.",
        )
    ns = _namespace(root.tag)
    if ns != ERN43_NAMESPACE:
        hint = ""
        if "382" in ns:
            hint = " Legacy ERN 3.8.2 namespace detected."
        elif "411" in ns:
            hint = " Legacy ERN 4.1.1 namespace detected."
        _add_issue(
            issues,
            code="ERN_NAMESPACE_MISMATCH",
            message=f"Expected namespace {ERN43_NAMESPACE!r}, got {ns!r}.{hint}",
            location="/NewReleaseMessage",
            remediation=f"Set xmlns:ern={ERN43_NAMESPACE!r}.",
            pain_prevented="Prevents silent DSP delivery rejection due to ERN version mismatch.",
        )

    avs_ver = root.attrib.get("AvsVersionId", "").strip()
    if not avs_ver.isdigit() or int(avs_ver) <= 0:
        _add_issue(
            issues,
            code="ERN_INVALID_AVS_VERSION",
            message=f"Mandatory @AvsVersionId must be a positive integer string, got {avs_ver!r}.",
            location="/NewReleaseMessage/@AvsVersionId",
            remediation='Set AvsVersionId="4" (or current positive integer AVS version).',
            pain_prevented="Prevents Allowed Value Set lookup failures at DSP ingest.",
        )

    lang = root.attrib.get("LanguageAndScriptCode", "").strip()
    if not lang or not BCP47_RE.match(lang):
        _add_issue(
            issues,
            code="ERN_INVALID_BCP47",
            message=f"Mandatory @LanguageAndScriptCode must be a valid BCP-47 tag, got {lang!r}.",
            location="/NewReleaseMessage/@LanguageAndScriptCode",
            remediation='Set LanguageAndScriptCode="en" (or valid BCP-47 tag).',
            pain_prevented="Prevents localization/script metadata rejection.",
        )

    profile = root.attrib.get("ReleaseProfileVersionId", "").strip()
    if profile and profile not in ALLOWED_RELEASE_PROFILES and not profile.startswith("CommonReleaseTypes/"):
        _add_issue(
            issues,
            code="ERN_INVALID_RELEASE_PROFILE",
            message=f"Unsupported @ReleaseProfileVersionId {profile!r}.",
            location="/NewReleaseMessage/@ReleaseProfileVersionId",
            remediation="Use Audio, Video, MixedMedia, Ringtone, SimpleAudioSingle, or CommonReleaseTypes/...",
            pain_prevented="Prevents DSP profile routing failures.",
        )


def _validate_top_level_sequence(root: ET.Element, issues: list[ValidationIssue]) -> None:
    children = [_local_name(child.tag) for child in root]
    present = set(children)
    for req in sorted(REQUIRED_TOP_LEVEL):
        if req not in present:
            _add_issue(
                issues,
                code="ERN_MISSING_REQUIRED_SECTION",
                message=f"Missing mandatory top-level element <{req}>.",
                location=f"/NewReleaseMessage/{req}",
                remediation=f"Add <{req}> in canonical XSD order.",
                pain_prevented="Prevents incomplete release delivery rejection.",
            )

    order_map = {name: idx for idx, name in enumerate(TOP_LEVEL_ORDER)}
    last_idx = -1
    for child_name in children:
        idx = order_map.get(child_name)
        if idx is None:
            continue
        if idx < last_idx:
            _add_issue(
                issues,
                code="ERN_XSD_SEQUENCE_ORDER",
                message=f"Element <{child_name}> is out of XSD sequence order.",
                location=f"/NewReleaseMessage/{child_name}",
                remediation="Order top-level elements: MessageHeader -> PartyList -> ResourceList -> CueSheetList/ChapterList -> ReleaseList -> DealList.",
                pain_prevented="Prevents strict XSD parser rejection at major DSPs.",
            )
            break
        last_idx = idx


def _validate_header(root: ET.Element, issues: list[ValidationIssue]) -> None:
    for elem in root:
        if _local_name(elem.tag) != "MessageHeader":
            continue
        for sub in elem:
            sub_name = _local_name(sub.tag)
            if sub_name in {"MessageSender", "MessageRecipient"}:
                pid = next((c.text or "" for c in sub if _local_name(c.tag) == "PartyId"), "")
                dpid_res = validate_dpid(pid)
                if not dpid_res.valid:
                    _add_issue(
                        issues,
                        code="ERN_INVALID_DPID",
                        message=f"{sub_name}/PartyId invalid: {dpid_res.message}",
                        location=f"/NewReleaseMessage/MessageHeader/{sub_name}/PartyId",
                        remediation="Provide a valid DDEX Party ID starting with PADPIDA.",
                        pain_prevented="Prevents sender/recipient authentication failure.",
                    )
            elif sub_name == "MessageCreatedDateTime":
                dt_text = (sub.text or "").strip()
                if not ISO8601_TZ_DATETIME_RE.match(dt_text):
                    _add_issue(
                        issues,
                        code="ERN_INVALID_DATETIME_TZ",
                        message=f"MessageCreatedDateTime {dt_text!r} must include ISO-8601 timezone (Z or ±HH:MM).",
                        location="/NewReleaseMessage/MessageHeader/MessageCreatedDateTime",
                        remediation="Use e.g. 2026-01-01T12:00:00Z.",
                        pain_prevented="Prevents ambiguous release embargo timing across territories.",
                    )


def _collect_and_check_references(
    root: ET.Element, issues: list[ValidationIssue]
) -> tuple[set[str], set[str], set[str]]:
    party_ids: set[str] = set()
    resource_ids: set[str] = set()
    release_ids: set[str] = set()

    for elem in root.iter():
        name = _local_name(elem.tag)
        text = (elem.text or "").strip()
        if not text:
            continue
        if name == "PartyReference":
            if text in party_ids:
                _add_issue(
                    issues,
                    code="ERN_DUPLICATE_PARTY_ID",
                    message=f"Duplicate PartyReference {text!r}.",
                    location=f"//PartyReference[{text}]",
                    remediation="Ensure every PartyReference anchor is unique.",
                    pain_prevented="Prevents ambiguous artist/contributor attribution.",
                )
            party_ids.add(text)
        elif name == "ResourceReference":
            if text in resource_ids:
                _add_issue(
                    issues,
                    code="ERN_DUPLICATE_RESOURCE_ID",
                    message=f"Duplicate ResourceReference {text!r}.",
                    location=f"//ResourceReference[{text}]",
                    remediation="Ensure every ResourceReference anchor is unique.",
                    pain_prevented="Prevents track-to-release linking corruption.",
                )
            resource_ids.add(text)
        elif name == "ReleaseReference":
            if text in release_ids:
                _add_issue(
                    issues,
                    code="ERN_DUPLICATE_RELEASE_ID",
                    message=f"Duplicate ReleaseReference {text!r}.",
                    location=f"//ReleaseReference[{text}]",
                    remediation="Ensure every ReleaseReference anchor is unique.",
                    pain_prevented="Prevents duplicate release ingestion collisions.",
                )
            release_ids.add(text)

    for elem in root.iter():
        name = _local_name(elem.tag)
        text = (elem.text or "").strip()
        if not text:
            continue
        if name in {"DisplayArtistPartyReference", "ContributorPartyReference", "ReleaseLabelReference"}:
            if text not in party_ids:
                _add_issue(
                    issues,
                    code="ERN_DANGLING_PARTY_REF",
                    message=f"Dangling {name} {text!r} has no matching PartyReference in PartyList.",
                    location=f"//{name}",
                    remediation=f"Declare <Party><PartyReference>{text}</PartyReference></Party> in PartyList.",
                    pain_prevented="Prevents missing artist credits and royalty misrouting.",
                )
        elif name == "ReleaseResourceReference" and text not in resource_ids:
            _add_issue(
                issues,
                code="ERN_DANGLING_RESOURCE_REF",
                message=f"Dangling ReleaseResourceReference {text!r} has no matching ResourceReference.",
                location="//ReleaseResourceReference",
                remediation=f"Declare ResourceReference {text!r} in ResourceList.",
                pain_prevented="Prevents silent trackless release deliveries.",
            )
        elif name == "DealReleaseReference" and text not in release_ids:
            _add_issue(
                issues,
                code="ERN_DANGLING_RELEASE_REF",
                message=f"Dangling DealReleaseReference {text!r} has no matching ReleaseReference.",
                location="//DealReleaseReference",
                remediation=f"Declare ReleaseReference {text!r} in ReleaseList.",
                pain_prevented="Prevents unmonetized or blocked DSP release availability.",
            )

    return party_ids, resource_ids, release_ids


def _validate_identifiers_and_avs(root: ET.Element, release_ids: set[str], issues: list[ValidationIssue]) -> None:
    deal_release_refs: set[str] = set()

    for elem in root.iter():
        name = _local_name(elem.tag)
        text = (elem.text or "").strip()

        if name == "ISRC" and text:
            res = validate_isrc(text)
            if not res.valid:
                _add_issue(
                    issues,
                    code="ERN_INVALID_ISRC",
                    message=res.message,
                    location="//ISRC",
                    remediation="Use 12-character ISO 3901 ISRC without hyphens.",
                    pain_prevented="Prevents sound recording royalty tracking loss.",
                )
        elif name == "ICPN" and text:
            res = validate_icpn(text)
            if not res.valid:
                _add_issue(
                    issues,
                    code="ERN_INVALID_ICPN",
                    message=res.message,
                    location="//ICPN",
                    remediation="Provide valid UPC-12, EAN-13, or GTIN-14 with GS1 Mod-10 check digit.",
                    pain_prevented="Prevents barcode/catalog ingestion failure.",
                )
        elif name == "SoundRecording":
            dur = next((c.text or "" for c in elem if _local_name(c.tag) == "Duration"), "")
            dur_res = validate_iso8601_duration(dur)
            if not dur_res.valid:
                _add_issue(
                    issues,
                    code="ERN_INVALID_DURATION",
                    message=dur_res.message,
                    location="//SoundRecording/Duration",
                    remediation="Provide non-zero ISO 8601 duration (e.g. PT3M45S).",
                    pain_prevented="Prevents zero-length track rejection at DSPs.",
                )
        elif name == "CommercialModelType" and text not in ALLOWED_COMMERCIAL_MODELS:
            _add_issue(
                issues,
                code="ERN_INVALID_AVS_VALUE",
                message=f"Invalid CommercialModelType {text!r}.",
                location="//CommercialModelType",
                remediation=f"Use one of: {', '.join(sorted(ALLOWED_COMMERCIAL_MODELS))}.",
                pain_prevented="Prevents DSP monetization tier misconfiguration.",
            )
        elif name == "UseType" and text not in ALLOWED_USE_TYPES:
            _add_issue(
                issues,
                code="ERN_INVALID_AVS_VALUE",
                message=f"Invalid UseType {text!r}.",
                location="//UseType",
                remediation=f"Use one of: {', '.join(sorted(ALLOWED_USE_TYPES))}.",
                pain_prevented="Prevents rights usage mismatch on DSP storefronts.",
            )
        elif name == "ReleaseType" and text not in ALLOWED_RELEASE_TYPES:
            _add_issue(
                issues,
                code="ERN_INVALID_AVS_VALUE",
                message=f"Invalid ReleaseType {text!r}.",
                location="//ReleaseType",
                remediation=f"Use one of: {', '.join(sorted(ALLOWED_RELEASE_TYPES))}.",
                pain_prevented="Prevents Album/Single catalog classification errors.",
            )
        elif name == "Role" and text not in ALLOWED_CONTRIBUTOR_ROLES:
            _add_issue(
                issues,
                code="ERN_INVALID_AVS_VALUE",
                message=f"Invalid Contributor Role {text!r}.",
                location="//Contributor/Role",
                remediation=f"Use valid DDEX AVS Role such as {', '.join(sorted(ALLOWED_CONTRIBUTOR_ROLES)[:5])}.",
                pain_prevented="Prevents performer/producer credit omission.",
            )
        elif name == "TerritoryCode" and text != "Worldwide":
            if not ISO_3166_ALPHA2_RE.match(text) and not TIS_CODE_RE.match(text):
                _add_issue(
                    issues,
                    code="ERN_INVALID_AVS_VALUE",
                    message=f"Invalid TerritoryCode {text!r}.",
                    location="//TerritoryCode",
                    remediation="Use 'Worldwide', ISO 3166-1 alpha-2 (e.g. 'US'), or 4-digit TIS code.",
                    pain_prevented="Prevents territorial rights blackout or over-exposure.",
                )
        elif name == "DealReleaseReference" and text:
            deal_release_refs.add(text)
        elif name == "ValidityPeriod":
            start = next((c.text or "" for c in elem if _local_name(c.tag) == "StartDate"), "").strip()
            end = next((c.text or "" for c in elem if _local_name(c.tag) == "EndDate"), "").strip()
            if start and end and start > end:
                _add_issue(
                    issues,
                    code="ERN_DEAL_DATE_ORDER",
                    message=f"Deal ValidityPeriod StartDate ({start}) is after EndDate ({end}).",
                    location="//ValidityPeriod",
                    remediation="Ensure StartDate <= EndDate.",
                    pain_prevented="Prevents accidental immediate takedown or unplayable release.",
                )

    for rel_id in sorted(release_ids):
        if rel_id not in deal_release_refs:
            _add_issue(
                issues,
                code="ERN_MISSING_RELEASE_DEAL",
                message=f"Release {rel_id!r} has no corresponding ReleaseDeal in DealList.",
                location="/NewReleaseMessage/DealList",
                remediation=f"Add a <ReleaseDeal><DealReleaseReference>{rel_id}</DealReleaseReference>...</ReleaseDeal>.",
                pain_prevented="Prevents release from going dark / unavailable on DSPs.",
            )


def validate_ern43(xml_content: str) -> ValidationReport:
    """Validate a DDEX ERN 4.3 / 4.3.2 XML payload."""
    issues: list[ValidationIssue] = []
    if not xml_content or not xml_content.strip():
        _add_issue(
            issues,
            code="ERN_EMPTY_INPUT",
            message="Empty ERN XML payload.",
            location="/",
            remediation="Provide a non-empty DDEX ERN 4.3 XML document.",
            pain_prevented="Prevents empty payload ingestion errors.",
        )
        return ValidationReport(
            standard="DDEX ERN 4.3",
            valid=False,
            error_count=1,
            summary="Validation failed: empty XML input.",
            issues=issues,
        )

    if XXE_PATTERN.search(xml_content):
        _add_issue(
            issues,
            code="ERN_XXE_FORBIDDEN",
            message="XML contains forbidden <!DOCTYPE or <!ENTITY declaration (XXE safety guard).",
            location="/",
            remediation="Remove <!DOCTYPE and <!ENTITY declarations before submission.",
            pain_prevented="Prevents XML External Entity (XXE) injection and SSRF vulnerabilities.",
        )
        return ValidationReport(
            standard="DDEX ERN 4.3",
            valid=False,
            error_count=1,
            summary="Validation failed: XXE/DOCTYPE rejected.",
            pain_prevented_summary=[issues[0].pain_prevented],
            issues=issues,
        )

    try:
        root = ET.fromstring(xml_content)
    except ET.ParseError as exc:
        _add_issue(
            issues,
            code="ERN_XML_PARSE_ERROR",
            message=f"Malformed XML: {exc}",
            location="/",
            remediation="Fix XML syntax errors.",
            pain_prevented="Prevents immediate DSP XML parser failure.",
        )
        return ValidationReport(
            standard="DDEX ERN 4.3",
            valid=False,
            error_count=1,
            summary="Validation failed: malformed XML.",
            issues=issues,
        )

    _validate_root(root, issues)
    _validate_top_level_sequence(root, issues)
    _validate_header(root, issues)
    _party_ids, _resource_ids, release_ids = _collect_and_check_references(root, issues)
    _validate_identifiers_and_avs(root, release_ids, issues)

    error_count = sum(1 for i in issues if i.severity == Severity.ERROR)
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    pain_summary = sorted({i.pain_prevented for i in issues if i.pain_prevented})
    valid = error_count == 0
    summary = (
        "DDEX ERN 4.3 validation passed with 0 errors."
        if valid
        else f"DDEX ERN 4.3 validation failed with {error_count} error(s)."
    )
    return ValidationReport(
        standard="DDEX ERN 4.3",
        valid=valid,
        error_count=error_count,
        warning_count=warning_count,
        summary=summary,
        pain_prevented_summary=pain_summary,
        metadata={"release_count": len(release_ids)},
        issues=issues,
    )
