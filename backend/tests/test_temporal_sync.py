from backend.app.engine.temporal_sync import run_temporal_sync_checks
from backend.app.schemas.extraction import (
    BillLineItem,
    BoundingBox2D,
    ClinicalMilestone,
    ClinicalTimeline,
)

_BOX = BoundingBox2D(ymin=100, xmin=50, ymax=140, xmax=900)


def test_icu_post_transfer_carryover_and_transfer_day_grace():
    timeline = ClinicalTimeline(
        admission_ts="2026-11-10T09:00:00",
        icu_out_ts="2026-11-12T15:00:00",
        ward_transfer_ts="2026-11-12T15:00:00",
        discharge_ts="2026-11-14T11:00:00",
        milestones=[
            ClinicalMilestone(
                milestone_type="ward_transfer",
                timestamp_iso="2026-11-12T15:00:00",
                ward_or_device="General Ward",
                source_quote="Shifted from ICU to General Ward on 12-Nov-2026.",
                page_index=1,
                bbox=_BOX,
                confidence=0.95,
            ),
            ClinicalMilestone(
                milestone_type="device_removal",
                timestamp_iso="2026-11-11T18:00:00",
                ward_or_device="Ventilator",
                source_quote="Extubated and weaned off ventilator on 11-Nov-2026.",
                page_index=1,
                bbox=_BOX,
                confidence=0.94,
            ),
        ],
    )

    items = [
        # Transfer day overlap on Nov 12 must NOT trigger false alarm.
        BillLineItem(
            page_index=0,
            line_index=1,
            raw_description="ICU Bed Transfer Day",
            service_date="2026-11-12",
            category="icu_care",
            line_total_raw="5400.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        # Day after transfer MUST trigger dual-evidence finding.
        BillLineItem(
            page_index=0,
            line_index=2,
            raw_description="ICU Bed Carryover",
            service_date="2026-11-13",
            category="icu_care",
            line_total_raw="5400.00",
            bbox=_BOX,
            confidence=0.95,
        ),
        # Ventilator billed after Nov 11 removal MUST flag.
        BillLineItem(
            page_index=0,
            line_index=3,
            raw_description="Ventilator Support Charge",
            service_date="2026-11-13",
            category="icu_care",
            line_total_raw="2500.00",
            bbox=_BOX,
            confidence=0.95,
        ),
    ]

    findings = run_temporal_sync_checks(items, timeline)
    assert len(findings) == 2
    assert findings[0].category == "temporal_ward_mismatch"
    assert len(findings[0].evidence) == 2
    assert findings[1].category == "temporal_device_mismatch"
