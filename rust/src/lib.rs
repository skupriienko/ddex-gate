//! Zero-dependency Rust 2021 core for DDEX ERN 4.3 & CISAC CWR checksums and trailer verification.

/// Validate ISO 3901 ISRC for DDEX ERN 4.3 (12 ASCII alphanumeric chars, no hyphens).
pub fn validate_isrc(value: &str) -> bool {
    let s = value.trim();
    if s.len() != 12 {
        return false;
    }
    let bytes = s.as_bytes();
    bytes[0..2].iter().all(|b| b.is_ascii_uppercase())
        && bytes[2..5]
            .iter()
            .all(|b| b.is_ascii_uppercase() || b.is_ascii_digit())
        && bytes[5..12].iter().all(|b| b.is_ascii_digit())
}

/// Validate GS1 ICPN (UPC-12, EAN-13, GTIN-14) using Modulo-10 weights 3, 1 right-to-left.
pub fn validate_icpn(value: &str) -> bool {
    let s = value.trim();
    if !(12..=14).contains(&s.len()) || !s.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    let digits: Vec<u32> = s.bytes().map(|b| u32::from(b - b'0')).collect();
    let check = digits[digits.len() - 1];
    let mut sum = 0u32;
    for (idx, d) in digits[..digits.len() - 1].iter().rev().enumerate() {
        let weight = if idx % 2 == 0 { 3 } else { 1 };
        sum += d * weight;
    }
    let expected = (10 - (sum % 10)) % 10;
    check == expected
}

/// Validate ISWC (ISO 15707): `T-NNNNNNNNN-C` or `TNNNNNNNNNC`.
pub fn validate_iswc(value: &str) -> bool {
    let s = value.trim();
    let compact: String = s.chars().filter(|&c| c != '-').collect();
    if compact.len() != 11 || !compact.starts_with('T') {
        return false;
    }
    let body = &compact[1..10];
    let check_ch = compact.as_bytes()[10];
    if !body.bytes().all(|b| b.is_ascii_digit()) || !check_ch.is_ascii_digit() {
        return false;
    }
    let mut total = 1u32;
    for (idx, b) in body.bytes().enumerate() {
        total += (idx as u32 + 1) * u32::from(b - b'0');
    }
    let expected = (10 - (total % 10)) % 10;
    u32::from(check_ch - b'0') == expected
}

/// Validate CISAC IPI Base Number: `I-NNNNNNNNN-C`.
pub fn validate_ipi_base(value: &str) -> bool {
    let s = value.trim();
    let compact: String = s.chars().filter(|&c| c != '-').collect();
    if compact.len() != 11 || !compact.starts_with('I') {
        return false;
    }
    let body = &compact[1..10];
    let check_ch = compact.as_bytes()[10];
    if !body.bytes().all(|b| b.is_ascii_digit()) || !check_ch.is_ascii_digit() {
        return false;
    }
    let mut total = 2u32;
    for (idx, b) in body.bytes().enumerate() {
        total += (idx as u32 + 1) * u32::from(b - b'0');
    }
    let expected = (10 - (total % 10)) % 10;
    u32::from(check_ch - b'0') == expected
}

/// Validate CISAC IPI Name Number (11 digits, Mod-101).
pub fn validate_ipi_name(value: &str, allow_uncontrolled: bool) -> bool {
    let s = value.trim();
    if s.is_empty() || s == "00000000000" {
        return allow_uncontrolled;
    }
    if s.len() != 11 || !s.bytes().all(|b| b.is_ascii_digit()) {
        return false;
    }
    let mut weighted_sum = 0u32;
    for (i, b) in s.as_bytes()[0..9].iter().enumerate() {
        weighted_sum += u32::from(b - b'0') * (10 - i as u32);
    }
    let rem = weighted_sum % 101;
    let expected = if rem == 0 { 0 } else { (101 - rem) % 100 };
    let actual: u32 = match s[9..11].parse() {
        Ok(v) => v,
        Err(_) => return false,
    };
    actual == expected
}

/// Parse 5-digit CWR share (`999v99`) into basis points (`05000` -> `5000`, i.e., 50.00%).
pub fn parse_cwr_share_bp(raw: &str) -> Result<u32, &'static str> {
    let s = raw.trim();
    if s.len() != 5 || !s.bytes().all(|b| b.is_ascii_digit()) {
        return Err("CWR share must be 5 ASCII digits");
    }
    s.parse::<u32>().map_err(|_| "Invalid share integer")
}

/// Check if a sum of basis points is within `100.00% ± 0.06%` (`[9994, 10006]`).
pub fn verify_share_sum_bp(total_bp: u32) -> bool {
    (9994..=10006).contains(&total_bp)
}

/// Verify CWR `GRT` and `TRL` physical line and transaction counts.
pub fn verify_cwr_trailers(content: &str) -> bool {
    let lines: Vec<&str> = content
        .lines()
        .map(|l| l.trim_end_matches('\r'))
        .filter(|l| !l.trim().is_empty())
        .collect();
    if lines.is_empty() {
        return false;
    }

    let mut total_groups = 0usize;
    let mut total_txs = 0usize;
    let mut group_start = 0usize;
    let mut group_txs = 0usize;
    let mut trl_seen = false;

    for (idx, line) in lines.iter().enumerate() {
        let line_no = idx + 1;
        if line.len() < 3 {
            return false;
        }
        match &line[0..3] {
            "GRH" => {
                total_groups += 1;
                group_start = line_no;
                group_txs = 0;
            }
            "NWR" | "REV" => {
                total_txs += 1;
                group_txs += 1;
            }
            "GRT" => {
                if line.len() < 24 {
                    return false;
                }
                let tx_cnt: usize = line[8..16].parse().unwrap_or(usize::MAX);
                let rec_cnt: usize = line[16..24].parse().unwrap_or(usize::MAX);
                let actual_rec = line_no - group_start + 1;
                if tx_cnt != group_txs || rec_cnt != actual_rec {
                    return false;
                }
            }
            "TRL" => {
                if line.len() < 24 {
                    return false;
                }
                let grp_cnt: usize = line[3..8].parse().unwrap_or(usize::MAX);
                let tx_cnt: usize = line[8..16].parse().unwrap_or(usize::MAX);
                let rec_cnt: usize = line[16..24].parse().unwrap_or(usize::MAX);
                if grp_cnt != total_groups || tx_cnt != total_txs || rec_cnt != lines.len() {
                    return false;
                }
                trl_seen = true;
            }
            _ => {}
        }
    }
    trl_seen
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn test_identifiers_and_shares() {
        assert!(validate_isrc("USRC17607839"));
        assert!(!validate_isrc("US-RC1-76-07839"));
        assert!(validate_icpn("036000291452"));
        assert!(validate_icpn("4006381333931"));
        assert!(!validate_icpn("036000291453"));
        assert!(validate_iswc("T-034524680-1"));
        assert!(!validate_iswc("T-034524680-2"));
        assert!(validate_ipi_base("I-000000229-7"));
        assert!(!validate_ipi_base("I-000000229-8"));
        assert!(validate_ipi_name("00014107338", false));
        assert!(!validate_ipi_name("00014107339", false));
        assert!(validate_ipi_name("00000000000", true));
        assert_eq!(parse_cwr_share_bp("05000"), Ok(5000));
        assert!(verify_share_sum_bp(10000));
        assert!(verify_share_sum_bp(9994));
        assert!(!verify_share_sum_bp(9993));
    }

    #[test]
    fn test_cwr_trailers() {
        let sample = "HDRPB000001234\nGRHNWR0000102.10\nNWR00000000\nGRT000010000000100000003\nTRL000010000000100000005";
        assert!(verify_cwr_trailers(sample));
        let bad = "HDRPB000001234\nGRHNWR0000102.10\nNWR00000000\nGRT000010000000100000099\nTRL000010000000100000005";
        assert!(!verify_cwr_trailers(bad));
    }
}
