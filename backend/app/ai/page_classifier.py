from backend.app.schemas.extraction import DocRole, PageClassification


async def classify_pages(
    page_count: int,
    role_hints: list[DocRole] | None = None,
    quality_flags: list[bool] | None = None,
) -> list[PageClassification]:
    results: list[PageClassification] = []
    for idx in range(page_count):
        hinted_role: DocRole = (
            role_hints[idx] if role_hints and idx < len(role_hints) else "itemized_bill"
        )
        quality_ok = quality_flags[idx] if quality_flags and idx < len(quality_flags) else True
        confidence = 0.94 if quality_ok else 0.45
        results.append(
            PageClassification(
                page_index=idx,
                doc_role=hinted_role,
                orientation_degrees=0,
                readability_confidence=confidence,
            )
        )
    return results
