"""CISAC CWR Society ACK & MSG return file explainer."""

from ddex_ern43_cwr_validator.models import AckExplanationItem, AckExplanationReport, AckMessageItem

ACK_STATUS_MAP: dict[str, tuple[str, str]] = {
    "CO": ("Conflict (CO)", "Resolve overlapping ownership claim with conflicting publisher/society."),
    "RJ": ("Rejected (RJ)", "Fix the attached MSG validation errors and resubmit as NWR or REV."),
    "DU": ("Duplicate (DU)", "Work already registered; submit REV instead of NWR to update metadata."),
    "NP": ("No Participation (NP)", "Society has no controlled territory/interest; verify SPT/SWT TIS codes."),
    "AS": ("Accepted with Society Modifications (AS)", "Review society-adjusted shares/ISWC and sync local catalog."),
    "RA": ("Registration Accepted (RA)", "Work accepted into society database; monitor for AC/conflict updates."),
    "AC": ("Accepted / Active (AC)", "Work is active and cleared for royalty distribution."),
}

MSG_LEVEL_MAP: dict[str, str] = {
    "F": "Field-level error (F)",
    "R": "Record-level error (R)",
    "T": "Transaction-level error (T)",
    "G": "Group-level error (G)",
    "E": "Entire file error (E)",
}

SAMPLE_ACK_CWR = "\n".join(
    [
        "HDRSO000000044ASCAP                                        02.102026010210000020260102",
        "GRHACK0000102.10",
        "ACK0000000000000000202601020000000100000000NWRNEON HORIZON                                                WORK0000000001      SOC0000001          RJ",
        "MSG0000000000000001T00000001SPU001PR OWNERSHIP SUM EXCEEDS 100.00%",
        "ACK0000000100000000202601020000000200000000NWRMIDNIGHT ECHO                                               WORK0000000002      SOC0000002          CO",
        "MSG0000000100000001G00000002SWR002CONFLICTING CLAIM IN TERRITORY US (0840)",
        "GRT000010000000200000006",
        "TRL000010000000200000008",
    ]
)


def explain_ack(content: str) -> AckExplanationReport:
    """Parse CWR ACK and MSG records into actionable remediation guidance."""
    lines = [ln.rstrip("\r") for ln in content.splitlines() if ln.strip()]
    acks: list[AckExplanationItem] = []
    current_ack: AckExplanationItem | None = None

    for raw in lines:
        rec = raw[0:3]
        if rec == "ACK":
            p = raw.ljust(155)
            tx_seq = p[3:11].strip()
            work_title = p[46:106].strip()
            sub_id = p[106:126].strip()
            soc_id = p[126:146].strip()
            status_code = p[146:148].strip()
            label, rem = ACK_STATUS_MAP.get(
                status_code,
                (f"Unknown ({status_code})", "Inspect attached MSG records and CWR specification."),
            )
            current_ack = AckExplanationItem(
                transaction_seq=tx_seq,
                work_title=work_title,
                submitter_work_id=sub_id,
                society_work_id=soc_id,
                status_code=status_code,
                status_label=label,
                remediation=rem,
            )
            acks.append(current_ack)
        elif rec == "MSG" and current_ack is not None:
            p = raw.ljust(80)
            msg_level = p[19:20].strip()
            val_num = p[20:28].strip()
            orig_rec = p[28:31].strip()
            msg_text = p[34:].strip()
            current_ack.messages.append(
                AckMessageItem(
                    record_type=orig_rec,
                    message_level=msg_level,
                    message_level_label=MSG_LEVEL_MAP.get(msg_level, f"Level ({msg_level})"),
                    validation_number=val_num,
                    message_text=msg_text,
                )
            )

    rejected = sum(1 for a in acks if a.status_code == "RJ")
    accepted = sum(1 for a in acks if a.status_code in {"RA", "AC", "AS"})
    return AckExplanationReport(
        total_acks=len(acks),
        rejected_count=rejected,
        accepted_count=accepted,
        acks=acks,
    )
