"""CISAC CWR v2.1 / v2.2 fixed-width ASCII parser, royalty split auditor, and GRT/TRL verifier."""

from dataclasses import dataclass, field
from decimal import Decimal

from ddex_ern43_cwr_validator.identifiers import (
    parse_cwr_share,
    validate_ipi_base,
    validate_ipi_name,
    validate_iswc,
)
from ddex_ern43_cwr_validator.models import Severity, ValidationIssue, ValidationReport

ALLOWED_SENDER_TYPES = {"PB", "SO", "WR", "AA"}
ALLOWED_EDI_STANDARDS = {"01.10", "02.10", "02.20"}
ALLOWED_TX_TYPES = {"NWR", "REV", "ACK", "ISW", "EXC"}
ALLOWED_PUB_TYPES = {"E", "AM", "PA", "SE", "ES"}
ALLOWED_WRITER_DESIG = {"C", "A", "CA", "AR", "AD", "TR", "SR", "SA"}

MIN_TOTAL_SHARE = Decimal("99.94")
MAX_TOTAL_SHARE = Decimal("100.06")
MIN_WRITER_PR = Decimal("50.00")


def _pad(line: str, length: int) -> str:
    return line.ljust(length)


def _build_sample_cwr() -> str:
    hdr = "HDR" + "PB" + "000001234" + "ACME MUSIC PUBLISHING".ljust(45) + "02.10" + "20260101" + "120000" + "20260101"
    grh = "GRH" + "NWR" + "00001" + "02.10"
    nwr = "NWR" + "00000000" + "00000000" + "NEON HORIZON".ljust(60) + "EN" + "WORK0000000001" + "T0345246801"
    spu = (
        "SPU"
        + "00000000"
        + "00000001"
        + "01"
        + "PUB000001"
        + "ACME MUSIC PUBLISHING".ljust(45)
        + " "
        + "E "
        + "         "
        + "00014107338"
        + " " * 17
        + "05000"
        + "   "
        + "05000"
        + "   "
        + "05000"
        + "   "
        + "I0000002297  "
    )
    spt = "SPT" + "00000000" + "00000002" + "PUB000001" + "      " + "05000" + "05000" + "05000" + "I" + "2136"
    swr = (
        "SWR"
        + "00000000"
        + "00000003"
        + "WRT000001"
        + "DOE".ljust(45)
        + "JANE".ljust(30)
        + " "
        + "CA"
        + "         "
        + "00014107338"
        + "   "
        + "05000"
        + "   "
        + "05000"
        + "   "
        + "05000"
        + "    "
        + "I0000002297  "
    )
    swt = "SWT" + "00000000" + "00000004" + "WRT000001" + "05000" + "05000" + "05000" + "I" + "2136"
    grt = "GRT" + "00001" + "00000001" + "00000007"
    trl = "TRL" + "00001" + "00000001" + "00000009"
    return "\n".join([hdr, grh, nwr, spu, spt, swr, swt, grt, trl])


SAMPLE_CWR_V21 = _build_sample_cwr()


@dataclass
class _WorkContext:
    line: int
    tx_type: str
    title: str
    pr_own: Decimal = Decimal("0.00")
    mr_own: Decimal = Decimal("0.00")
    sr_own: Decimal = Decimal("0.00")
    writer_pr: Decimal = Decimal("0.00")
    has_composer: bool = False
    terr_pr: dict[str, Decimal] = field(default_factory=dict)
    terr_mr: dict[str, Decimal] = field(default_factory=dict)
    terr_sr: dict[str, Decimal] = field(default_factory=dict)


def _add_cwr_issue(
    issues: list[ValidationIssue],
    *,
    code: str,
    message: str,
    line: int,
    remediation: str,
    pain_prevented: str,
    severity: Severity = Severity.ERROR,
) -> None:
    issues.append(
        ValidationIssue(
            code=code,
            severity=severity,
            message=message,
            location=f"line:{line}",
            line=line,
            remediation=remediation,
            pain_prevented=pain_prevented,
        )
    )


def _finalize_work(work: _WorkContext, issues: list[ValidationIssue]) -> None:
    for code, label, total in [
        ("CWR_PR_OWNERSHIP_SUM", "PR ownership", work.pr_own),
        ("CWR_MR_OWNERSHIP_SUM", "MR ownership", work.mr_own),
        ("CWR_SR_OWNERSHIP_SUM", "SR ownership", work.sr_own),
    ]:
        if total < MIN_TOTAL_SHARE or total > MAX_TOTAL_SHARE:
            _add_cwr_issue(
                issues,
                code=code,
                message=f"Work {work.title!r} total {label} is {total}%, expected 100.00% (+/- 0.06%).",
                line=work.line,
                remediation=f"Adjust SPU/OPU/SWR/OWR {label} shares to sum to 100.00%.",
                pain_prevented="Prevents society over-claim/under-claim suspense holds.",
            )

    if work.writer_pr < MIN_WRITER_PR:
        _add_cwr_issue(
            issues,
            code="CWR_WRITER_PR_MIN",
            message=f"Work {work.title!r} writer PR ownership is {work.writer_pr}%, minimum 50.00% required.",
            line=work.line,
            remediation="Ensure controlled/other writers hold at least 50.00% PR ownership.",
            pain_prevented="Prevents PRO writer-share rejection (CISAC 50% rule).",
        )

    if not work.has_composer:
        _add_cwr_issue(
            issues,
            code="CWR_MISSING_COMPOSER",
            message=f"Work {work.title!r} has no writer with designation 'C' or 'CA'.",
            line=work.line,
            remediation="Assign at least one writer as Composer ('C') or Composer/Author ('CA').",
            pain_prevented="Prevents society registration rejection for missing composer.",
        )

    for tis, total in sorted(work.terr_pr.items()):
        if total < MIN_TOTAL_SHARE or total > MAX_TOTAL_SHARE:
            _add_cwr_issue(
                issues,
                code="CWR_TERRITORY_SPLIT_SUM",
                message=f"Work {work.title!r} TIS {tis} PR collection split is {total}%, expected 100.00% (+/- 0.06%).",
                line=work.line,
                remediation=f"Balance SPT/SWT PR collection shares for TIS {tis} to 100.00%.",
                pain_prevented="Prevents territorial collection suspense at PROs/MROs.",
            )


def _parse_share_field(raw: str, field_name: str, line_no: int, issues: list[ValidationIssue]) -> Decimal:
    try:
        return parse_cwr_share(raw)
    except ValueError:
        _add_cwr_issue(
            issues,
            code="CWR_INVALID_SHARE_FORMAT",
            message=f"Invalid 5-digit share {raw!r} in {field_name}.",
            line=line_no,
            remediation="Encode share as 5 digits (999v99, e.g. 05000 for 50.00%).",
            pain_prevented="Prevents fixed-width decimal parsing corruption.",
        )
        return Decimal("0.00")


def validate_cwr(content: str) -> ValidationReport:
    """Parse and validate a CISAC CWR v2.1/v2.2 fixed-width ASCII file."""
    issues: list[ValidationIssue] = []
    lines = [ln.rstrip("\r") for ln in content.splitlines() if ln.strip()]
    if not lines:
        _add_cwr_issue(
            issues,
            code="CWR_EMPTY_INPUT",
            message="Empty CWR file.",
            line=1,
            remediation="Provide a non-empty CWR v2.1/v2.2 ASCII file.",
            pain_prevented="Prevents empty batch submission.",
        )
        return ValidationReport(
            standard="CISAC CWR v2.1/v2.2",
            valid=False,
            error_count=1,
            summary="Validation failed: empty CWR input.",
            issues=issues,
        )

    if not lines[0].startswith("HDR"):
        _add_cwr_issue(
            issues,
            code="CWR_MISSING_HDR",
            message="File must begin with HDR record.",
            line=1,
            remediation="Add a valid HDR record on line 1.",
            pain_prevented="Prevents immediate society file header rejection.",
        )

    current_group_id: str | None = None
    group_start_line = 0
    group_tx_count = 0
    total_groups = 0
    total_txs = 0
    current_work: _WorkContext | None = None

    for idx, raw_line in enumerate(lines, start=1):
        rec_type = raw_line[0:3]
        if rec_type == "HDR":
            p = _pad(raw_line, 80)
            sender_type = p[3:5].strip()
            edi_std = p[59:64].strip()
            if sender_type not in ALLOWED_SENDER_TYPES:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_HDR",
                    message=f"Invalid HDR Sender Type {sender_type!r}.",
                    line=idx,
                    remediation="Use PB, SO, WR, or AA.",
                    pain_prevented="Prevents sender identification rejection.",
                )
            if edi_std not in ALLOWED_EDI_STANDARDS:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_HDR",
                    message=f"Invalid HDR EDI Standard {edi_std!r}.",
                    line=idx,
                    remediation="Use 01.10, 02.10, or 02.20.",
                    pain_prevented="Prevents CWR version mismatch rejection.",
                )
        elif rec_type == "GRH":
            p = _pad(raw_line, 20)
            tx_type = p[3:6].strip()
            gid = p[6:11]
            ver = p[11:16].strip()
            if tx_type not in ALLOWED_TX_TYPES:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_GRH",
                    message=f"Invalid GRH Transaction Type {tx_type!r}.",
                    line=idx,
                    remediation="Use NWR, REV, ACK, ISW, or EXC.",
                    pain_prevented="Prevents group transaction routing failure.",
                )
            if not gid.isdigit() or len(gid) != 5:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_GRH",
                    message=f"GRH Group ID {gid!r} must be 5 digits.",
                    line=idx,
                    remediation="Format Group ID as 5 zero-padded digits.",
                    pain_prevented="Prevents group sequencing failure.",
                )
            if ver not in {"02.10", "02.20"}:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_GRH",
                    message=f"Unsupported GRH version {ver!r}; expected 02.10 or 02.20.",
                    line=idx,
                    remediation="Set GRH version to 02.10 or 02.20.",
                    pain_prevented="Prevents CWR schema version rejection.",
                )
            current_group_id = gid
            group_start_line = idx
            group_tx_count = 0
            total_groups += 1
        elif rec_type in {"NWR", "REV"}:
            if current_work is not None:
                _finalize_work(current_work, issues)
            p = _pad(raw_line, 110)
            title = p[19:79].strip()
            sub_work_id = p[81:95].strip()
            iswc = p[95:106].strip()
            if not title:
                _add_cwr_issue(
                    issues,
                    code="CWR_BLANK_WORK_TITLE",
                    message=f"{rec_type} Work Title [19:79] cannot be blank.",
                    line=idx,
                    remediation="Provide a non-blank Work Title.",
                    pain_prevented="Prevents unnamed work rejection.",
                )
            if not sub_work_id:
                _add_cwr_issue(
                    issues,
                    code="CWR_BLANK_SUBMITTER_ID",
                    message=f"{rec_type} Submitter Work # [81:95] cannot be blank.",
                    line=idx,
                    remediation="Provide a unique Submitter Work #.",
                    pain_prevented="Prevents society ACK matching failure.",
                )
            if iswc:
                iswc_res = validate_iswc(iswc)
                if not iswc_res.valid:
                    _add_cwr_issue(
                        issues,
                        code="CWR_INVALID_ISWC",
                        message=iswc_res.message,
                        line=idx,
                        remediation="Provide a valid ISO 15707 ISWC or leave blank.",
                        pain_prevented="Prevents work deduplication failure.",
                    )
            group_tx_count += 1
            total_txs += 1
            current_work = _WorkContext(line=idx, tx_type=rec_type, title=title)
        elif rec_type in {"SPU", "OPU"}:
            p = _pad(raw_line, 155)
            pub_type = p[76:78].strip()
            ipi_name = p[87:98].strip()
            pr = _parse_share_field(p[115:120], f"{rec_type}.PR", idx, issues)
            mr = _parse_share_field(p[123:128], f"{rec_type}.MR", idx, issues)
            sr = _parse_share_field(p[131:136], f"{rec_type}.SR", idx, issues)
            ipi_base = p[139:152].strip()
            if pub_type and pub_type not in ALLOWED_PUB_TYPES:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_PUB_TYPE",
                    message=f"Invalid {rec_type} Publisher Type {pub_type!r}.",
                    line=idx,
                    remediation="Use E, AM, PA, SE, or ES.",
                    pain_prevented="Prevents publisher role misclassification.",
                )
            ipi_res = validate_ipi_name(ipi_name, allow_uncontrolled=(rec_type == "OPU"))
            if not ipi_res.valid:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_IPI_NAME",
                    message=ipi_res.message,
                    line=idx,
                    remediation="Provide a valid 11-digit Mod-101 IPI Name #.",
                    pain_prevented="Prevents publisher royalty misattribution.",
                )
            if ipi_base:
                base_res = validate_ipi_base(ipi_base)
                if not base_res.valid:
                    _add_cwr_issue(
                        issues,
                        code="CWR_INVALID_IPI_BASE",
                        message=base_res.message,
                        line=idx,
                        remediation="Provide a valid I-NNNNNNNNN-C IPI Base # or leave blank.",
                        pain_prevented="Prevents IPI Base lookup failure.",
                    )
            if current_work is not None:
                current_work.pr_own += pr
                current_work.mr_own += mr
                current_work.sr_own += sr
        elif rec_type in {"SPT", "OPT"}:
            p = _pad(raw_line, 56)
            pr = _parse_share_field(p[34:39], f"{rec_type}.PR", idx, issues)
            mr = _parse_share_field(p[39:44], f"{rec_type}.MR", idx, issues)
            sr = _parse_share_field(p[44:49], f"{rec_type}.SR", idx, issues)
            ie_flag = p[49:50]
            tis = p[50:54].strip()
            if current_work is not None and ie_flag == "I" and tis:
                current_work.terr_pr[tis] = current_work.terr_pr.get(tis, Decimal("0.00")) + pr
                current_work.terr_mr[tis] = current_work.terr_mr.get(tis, Decimal("0.00")) + mr
                current_work.terr_sr[tis] = current_work.terr_sr.get(tis, Decimal("0.00")) + sr
        elif rec_type in {"SWR", "OWR"}:
            p = _pad(raw_line, 170)
            desig = p[104:106].strip()
            ipi_name = p[115:126].strip()
            pr = _parse_share_field(p[129:134], f"{rec_type}.PR", idx, issues)
            mr = _parse_share_field(p[137:142], f"{rec_type}.MR", idx, issues)
            sr = _parse_share_field(p[145:150], f"{rec_type}.SR", idx, issues)
            ipi_base = p[154:167].strip()
            if desig and desig not in ALLOWED_WRITER_DESIG:
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_WRITER_DESIG",
                    message=f"Invalid Writer Designation {desig!r}.",
                    line=idx,
                    remediation="Use C, A, CA, AR, AD, TR, SR, or SA.",
                    pain_prevented="Prevents writer role rejection.",
                )
            ipi_res = validate_ipi_name(ipi_name, allow_uncontrolled=(rec_type == "OWR"))
            if not ipi_res.valid:
                _add_issue_ipi_msg = ipi_res.message
                _add_cwr_issue(
                    issues,
                    code="CWR_INVALID_IPI_NAME",
                    message=_add_issue_ipi_msg,
                    line=idx,
                    remediation="Provide a valid 11-digit Mod-101 IPI Name #.",
                    pain_prevented="Prevents writer royalty suspense.",
                )
            if ipi_base:
                base_res = validate_ipi_base(ipi_base)
                if not base_res.valid:
                    _add_cwr_issue(
                        issues,
                        code="CWR_INVALID_IPI_BASE",
                        message=base_res.message,
                        line=idx,
                        remediation="Provide a valid I-NNNNNNNNN-C IPI Base # or leave blank.",
                        pain_prevented="Prevents IPI Base lookup failure.",
                    )
            if current_work is not None:
                current_work.pr_own += pr
                current_work.mr_own += mr
                current_work.sr_own += sr
                current_work.writer_pr += pr
                if desig in {"C", "CA"}:
                    current_work.has_composer = True
        elif rec_type in {"SWT", "OWT"}:
            p = _pad(raw_line, 50)
            pr = _parse_share_field(p[28:33], f"{rec_type}.PR", idx, issues)
            mr = _parse_share_field(p[33:38], f"{rec_type}.MR", idx, issues)
            sr = _parse_share_field(p[38:43], f"{rec_type}.SR", idx, issues)
            ie_flag = p[43:44]
            tis = p[44:48].strip()
            if current_work is not None and ie_flag == "I" and tis:
                current_work.terr_pr[tis] = current_work.terr_pr.get(tis, Decimal("0.00")) + pr
                current_work.terr_mr[tis] = current_work.terr_mr.get(tis, Decimal("0.00")) + mr
                current_work.terr_sr[tis] = current_work.terr_sr.get(tis, Decimal("0.00")) + sr
        elif rec_type == "GRT":
            if current_work is not None:
                _finalize_work(current_work, issues)
                current_work = None
            p = _pad(raw_line, 24)
            gid = p[3:8]
            tx_cnt_str = p[8:16]
            rec_cnt_str = p[16:24]
            if current_group_id is not None and gid != current_group_id:
                _add_cwr_issue(
                    issues,
                    code="CWR_GRT_GROUP_ID",
                    message=f"GRT Group ID {gid!r} does not match GRH Group ID {current_group_id!r}.",
                    line=idx,
                    remediation="Match GRT Group ID to its opening GRH.",
                    pain_prevented="Prevents group boundary corruption.",
                )
            if not tx_cnt_str.isdigit() or int(tx_cnt_str) != group_tx_count:
                _add_cwr_issue(
                    issues,
                    code="CWR_GRT_TX_COUNT",
                    message=f"GRT Transaction Count {tx_cnt_str!r} != actual {group_tx_count}.",
                    line=idx,
                    remediation="Set GRT[8:16] to exact transaction count in group.",
                    pain_prevented="Prevents batch transaction count mismatch rejection.",
                )
            actual_group_records = (idx - group_start_line) + 1 if group_start_line else 0
            if not rec_cnt_str.isdigit() or int(rec_cnt_str) != actual_group_records:
                _add_cwr_issue(
                    issues,
                    code="CWR_GRT_RECORD_COUNT",
                    message=f"GRT Record Count {rec_cnt_str!r} != actual {actual_group_records} (incl. GRH/GRT).",
                    line=idx,
                    remediation="Set GRT[16:24] to total physical lines in group including GRH and GRT.",
                    pain_prevented="Prevents society trailer checksum rejection.",
                )
            current_group_id = None
        elif rec_type == "TRL":
            p = _pad(raw_line, 24)
            grp_cnt_str = p[3:8]
            tx_cnt_str = p[8:16]
            rec_cnt_str = p[16:24]
            if not grp_cnt_str.isdigit() or int(grp_cnt_str) != total_groups:
                _add_cwr_issue(
                    issues,
                    code="CWR_TRL_GROUP_COUNT",
                    message=f"TRL Group Count {grp_cnt_str!r} != actual {total_groups}.",
                    line=idx,
                    remediation="Set TRL[3:8] to total GRH/GRT groups.",
                    pain_prevented="Prevents file trailer group count rejection.",
                )
            if not tx_cnt_str.isdigit() or int(tx_cnt_str) != total_txs:
                _add_cwr_issue(
                    issues,
                    code="CWR_TRL_TX_COUNT",
                    message=f"TRL Transaction Count {tx_cnt_str!r} != actual {total_txs}.",
                    line=idx,
                    remediation="Set TRL[8:16] to total transactions in file.",
                    pain_prevented="Prevents file trailer transaction count rejection.",
                )
            if not rec_cnt_str.isdigit() or int(rec_cnt_str) != len(lines):
                _add_cwr_issue(
                    issues,
                    code="CWR_TRL_RECORD_COUNT",
                    message=f"TRL Record Count {rec_cnt_str!r} != actual {len(lines)} (incl. HDR/groups/TRL).",
                    line=idx,
                    remediation="Set TRL[16:24] to total physical lines in file.",
                    pain_prevented="Prevents file truncation rejection at society ingest.",
                )

    if current_work is not None:
        _finalize_work(current_work, issues)

    error_count = sum(1 for i in issues if i.severity == Severity.ERROR)
    warning_count = sum(1 for i in issues if i.severity == Severity.WARNING)
    pain_summary = sorted({i.pain_prevented for i in issues if i.pain_prevented})
    valid = error_count == 0
    summary = (
        f"CISAC CWR validation passed ({total_txs} work(s), {len(lines)} records)."
        if valid
        else f"CISAC CWR validation failed with {error_count} error(s)."
    )
    return ValidationReport(
        standard="CISAC CWR v2.1/v2.2",
        valid=valid,
        error_count=error_count,
        warning_count=warning_count,
        summary=summary,
        pain_prevented_summary=pain_summary,
        metadata={"groups": total_groups, "transactions": total_txs, "records": len(lines)},
        issues=issues,
    )
