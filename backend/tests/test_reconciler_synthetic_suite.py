import uuid
from dataclasses import dataclass

from backend.app.db.tariff_store import TariffIndex
from backend.app.engine.reconciler import reconcile_packet
from backend.app.schemas.audit import FacilityContext, PageProgressItem
from backend.app.schemas.extraction import (
    BillLineItem,
    BoundingBox2D,
    ClinicalMilestone,
    ClinicalTimeline,
    ExtractedPacket,
    PrintedTotals,
)

_BOX = BoundingBox2D(ymin=120, xmin=60, ymax=170, xmax=920)


@dataclass(frozen=True)
class SyntheticPacketCase:
    case_id: str
    is_clean: bool
    expected_category: str | None
    packet: ExtractedPacket
    pages: list[PageProgressItem]


def build_25_bill_synthetic_suite() -> list[SyntheticPacketCase]:
    """Generates 15 controlled anomaly packets and 10 clean control bills for benchmark gating."""
    cases: list[SyntheticPacketCase] = []

    for idx in range(10):
        qty = str((idx % 3) + 1)
        rate = "350.00"
        line_tot = f"{((idx % 3) + 1) * 350}.00"
        line = BillLineItem(
            page_index=0,
            line_index=1,
            raw_description="General Ward Bed Charges",
            service_date="2026-11-10",
            category="room_bed",
            qty_raw=qty,
            unit_rate_raw=rate,
            line_total_raw=line_tot,
            bbox=_BOX,
            confidence=0.96,
        )
        cbc = BillLineItem(
            page_index=0,
            line_index=2,
            raw_description="Complete Blood Count (CBC)",
            service_date="2026-11-10",
            category="diagnostic_lab",
            qty_raw="1",
            unit_rate_raw="280.00",
            line_total_raw="280.00",
            bbox=_BOX,
            confidence=0.95,
        )
        hb_next_day = BillLineItem(
            page_index=0,
            line_index=3,
            raw_description="Hemoglobin (Hb) Follow-up",
            service_date="2026-11-12",
            category="diagnostic_lab",
            qty_raw="1",
            unit_rate_raw="180.00",
            line_total_raw="180.00",
            bbox=_BOX,
            confidence=0.95,
        )
        grand = f"{float(line_tot) + 280.0 + 180.0:.2f}"
        cases.append(
            SyntheticPacketCase(
                case_id=f"clean-{idx + 1}",
                is_clean=True,
                expected_category=None,
                packet=ExtractedPacket(
                    line_items=[line, cbc, hb_next_day],
                    printed_totals=[
                        PrintedTotals(
                            page_index=0, grand_total_raw=grand, bbox=_BOX, confidence=0.96
                        )
                    ],
                    clinical_timeline=ClinicalTimeline(
                        admission_ts="2026-11-10", discharge_ts="2026-11-13"
                    ),
                ),
                pages=[
                    PageProgressItem(
                        page_index=0, doc_role="itemized_bill", status="completed", quality_ok=True
                    )
                ],
            )
        )

    for idx in range(5):
        cases.append(
            SyntheticPacketCase(
                case_id=f"anomaly-math-{idx + 1}",
                is_clean=False,
                expected_category="arithmetic_mismatch",
                packet=ExtractedPacket(
                    line_items=[
                        BillLineItem(
                            page_index=0,
                            line_index=1,
                            raw_description="CSSD Consumable Kit",
                            service_date="2026-11-10",
                            qty_raw="3",
                            unit_rate_raw="400.00",
                            line_total_raw="1650.00",
                            bbox=_BOX,
                            confidence=0.95,
                        )
                    ],
                    printed_totals=[
                        PrintedTotals(
                            page_index=0, grand_total_raw="1650.00", bbox=_BOX, confidence=0.95
                        )
                    ],
                ),
                pages=[
                    PageProgressItem(
                        page_index=0, doc_role="itemized_bill", status="completed", quality_ok=True
                    )
                ],
            )
        )

    for idx in range(4):
        cases.append(
            SyntheticPacketCase(
                case_id=f"anomaly-ward-{idx + 1}",
                is_clean=False,
                expected_category="temporal_ward_mismatch",
                packet=ExtractedPacket(
                    line_items=[
                        BillLineItem(
                            page_index=0,
                            line_index=1,
                            raw_description="ICU Bed Charges",
                            service_date="2026-11-14",
                            category="icu_care",
                            qty_raw="1",
                            unit_rate_raw="5400.00",
                            line_total_raw="5400.00",
                            bbox=_BOX,
                            confidence=0.95,
                        )
                    ],
                    clinical_timeline=ClinicalTimeline(
                        icu_out_ts="2026-11-12T14:00:00",
                        ward_transfer_ts="2026-11-12T14:00:00",
                        milestones=[
                            ClinicalMilestone(
                                milestone_type="ward_transfer",
                                timestamp_iso="2026-11-12T14:00:00",
                                ward_or_device="General Ward",
                                source_quote="Shifted to General Ward on 12-Nov-2026.",
                                page_index=1,
                                bbox=_BOX,
                                confidence=0.94,
                            )
                        ],
                    ),
                ),
                pages=[
                    PageProgressItem(
                        page_index=0, doc_role="itemized_bill", status="completed", quality_ok=True
                    ),
                    PageProgressItem(
                        page_index=1,
                        doc_role="discharge_summary",
                        status="completed",
                        quality_ok=True,
                    ),
                ],
            )
        )

    for idx in range(3):
        cases.append(
            SyntheticPacketCase(
                case_id=f"anomaly-dup-{idx + 1}",
                is_clean=False,
                expected_category="exact_duplicate",
                packet=ExtractedPacket(
                    line_items=[
                        BillLineItem(
                            page_index=0,
                            line_index=1,
                            raw_description="Operation Theatre Gas Charge",
                            service_date="2026-11-11",
                            qty_raw="1",
                            unit_rate_raw="2200.00",
                            line_total_raw="2200.00",
                            bbox=_BOX,
                            confidence=0.95,
                        ),
                        BillLineItem(
                            page_index=0,
                            line_index=2,
                            raw_description="Operation Theatre Gas Charge",
                            service_date="2026-11-11",
                            qty_raw="1",
                            unit_rate_raw="2200.00",
                            line_total_raw="2200.00",
                            bbox=_BOX,
                            confidence=0.95,
                        ),
                    ],
                ),
                pages=[
                    PageProgressItem(
                        page_index=0, doc_role="itemized_bill", status="completed", quality_ok=True
                    )
                ],
            )
        )

    for idx in range(3):
        cases.append(
            SyntheticPacketCase(
                case_id=f"anomaly-nppa-{idx + 1}",
                is_clean=False,
                expected_category="nppa_statutory_check",
                packet=ExtractedPacket(
                    line_items=[
                        BillLineItem(
                            page_index=0,
                            line_index=1,
                            raw_description="Coronary Stent DES Drug Eluting",
                            service_date="2026-11-11",
                            category="implant_stent",
                            qty_raw="1",
                            unit_rate_raw="62000.00",
                            line_total_raw="62000.00",
                            bbox=_BOX,
                            confidence=0.96,
                        )
                    ],
                ),
                pages=[
                    PageProgressItem(
                        page_index=0, doc_role="itemized_bill", status="completed", quality_ok=True
                    )
                ],
            )
        )

    return cases


def test_25_bill_synthetic_benchmark_gates():
    suite = build_25_bill_synthetic_suite()
    assert len(suite) == 25

    index = TariffIndex.from_seed_defaults()
    clean_false_positives = 0
    clean_total = 0
    math_false_flags = 0
    expected_recalls = 0
    expected_hits = 0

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
                f.category in {"arithmetic_mismatch", "total_mismatch"} for f in report.findings
            ):
                math_false_flags += 1
        else:
            expected_recalls += 1
            if any(f.category == case.expected_category for f in report.findings):
                expected_hits += 1

    assert math_false_flags == 0
    assert (clean_false_positives / clean_total) < 0.05
    assert expected_hits == expected_recalls


def test_ocr_confidence_gate_suppresses_blurry_page_findings():
    index = TariffIndex.from_seed_defaults()
    blurry_packet = ExtractedPacket(
        line_items=[
            BillLineItem(
                page_index=0,
                line_index=1,
                raw_description="Blurry Consumable",
                qty_raw="2",
                unit_rate_raw="100.00",
                line_total_raw="900.00",
                bbox=_BOX,
                confidence=0.80,
            )
        ]
    )
    report = reconcile_packet(
        job_id=uuid.uuid4(),
        packet=blurry_packet,
        page_items=[
            PageProgressItem(
                page_index=0, doc_role="itemized_bill", status="completed", quality_ok=False
            )
        ],
        facility_context=FacilityContext(),
        tariff_index=index,
    )
    assert report.findings == []
    assert report.suppressed_low_confidence_count == 1
