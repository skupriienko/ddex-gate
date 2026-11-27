"""Throughput benchmark for DDEX ERN 4.3, CISAC CWR v2.1, and ACK/MSG validation."""

import json
import time

from ddex_ern43_cwr_validator.ack_explainer import SAMPLE_ACK_CWR, explain_ack
from ddex_ern43_cwr_validator.cwr_parser import SAMPLE_CWR_V21, validate_cwr
from ddex_ern43_cwr_validator.ern43_validator import SAMPLE_ERN43_XML, validate_ern43


def run_benchmark(iterations: int = 500) -> dict[str, float | int]:
    t0 = time.perf_counter()
    for _ in range(iterations):
        r_ern = validate_ern43(SAMPLE_ERN43_XML)
        r_cwr = validate_cwr(SAMPLE_CWR_V21)
        r_ack = explain_ack(SAMPLE_ACK_CWR)
        assert r_ern.valid and r_cwr.valid and r_ack.total_acks >= 2
    elapsed = time.perf_counter() - t0
    ops_per_sec = (iterations * 3) / elapsed if elapsed > 0 else 0.0
    return {
        "iterations": iterations,
        "total_validations": iterations * 3,
        "elapsed_seconds": round(elapsed, 4),
        "validations_per_second": round(ops_per_sec, 1),
    }


if __name__ == "__main__":
    print(json.dumps(run_benchmark(), indent=2))
