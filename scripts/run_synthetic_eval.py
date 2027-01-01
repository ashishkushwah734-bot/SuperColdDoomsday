import argparse
import json
import sys
import time
import uuid

from backend.app.db.tariff_store import TariffIndex
from backend.app.engine.reconciler import reconcile_packet
from backend.app.schemas.audit import FacilityContext
from backend.tests.test_reconciler_synthetic_suite import build_25_bill_synthetic_suite


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run 25-bill synthetic acceptance benchmark"
    )
    parser.add_argument("--offline-fixtures", action="store_true", default=True)
    args = parser.parse_args()
    _ = args.offline_fixtures

    suite = build_25_bill_synthetic_suite()
    index = TariffIndex.from_seed_defaults()

    started = time.perf_counter()
    clean_total = 0
    clean_false_positives = 0
    math_false_flags = 0
    anomaly_total = 0
    anomaly_hits = 0

    for case in suite:
        report = reconcile_packet(
            job_id=uuid.uuid4(),
            packet=case.packet,
            page_items=case.pages,
            facility_context=FacilityContext(),
            tariff_index=index,
        )
        if case.is_clean:
            clean_total += 1
            if report.findings:
                clean_false_positives += 1
            if any(
                f.category in {"arithmetic_mismatch", "total_mismatch"}
                for f in report.findings
            ):
                math_false_flags += 1
        else:
            anomaly_total += 1
            if any(f.category == case.expected_category for f in report.findings):
                anomaly_hits += 1

    elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
    clean_fp_rate = clean_false_positives / max(1, clean_total)
    recall = anomaly_hits / max(1, anomaly_total)

    summary = {
        "total_packets": len(suite),
        "clean_bills": clean_total,
        "clean_false_positive_rate": clean_fp_rate,
        "math_false_flags": math_false_flags,
        "anomaly_recall": recall,
        "elapsed_ms": elapsed_ms,
    }
    print(json.dumps(summary, indent=2))

    if math_false_flags > 0 or clean_fp_rate >= 0.05 or recall < 1.0:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
