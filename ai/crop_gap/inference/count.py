from __future__ import annotations

from typing import Any
import numpy as np


def count_plants(detections: dict[str, Any]) -> dict[str, Any]:
    """Summarize the unique detections returned by detect_plants()."""
    boxes = detections.get("boxes", np.empty((0, 4)))
    scores = detections.get("scores", np.empty((0,)))
    return {
        "plant_count": int(len(boxes)),
        "mean_confidence": float(np.mean(scores)) if len(scores) else None,
        "min_confidence": float(np.min(scores)) if len(scores) else None,
        "max_confidence": float(np.max(scores)) if len(scores) else None,
        "note": "Count is the number of model detections after tile-level deduplication; missed or false detections may affect it.",
    }
