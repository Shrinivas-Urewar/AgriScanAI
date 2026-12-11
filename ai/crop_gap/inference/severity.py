from __future__ import annotations

from typing import Any


def add_review_priority(gaps: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Add conservative review-priority labels.

    These labels are not agronomic severity classes and are not validated
    predictions of crop loss.
    """
    reviewed = []
    for gap in gaps:
        item = dict(gap)
        ratio = float(item.get("distance_ratio", 0.0))
        if ratio > 4.0:
            priority = "uncertain_manual_review"
        elif ratio >= 2.0:
            priority = "candidate_manual_review"
        else:
            priority = "no_flag"
        item["review_priority"] = priority
        item["severity"] = "not_assessed"
        reviewed.append(item)
    return reviewed
