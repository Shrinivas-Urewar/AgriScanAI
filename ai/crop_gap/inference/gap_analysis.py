from __future__ import annotations

from typing import Any
import numpy as np
from sklearn.linear_model import RANSACRegressor


def _ransac_groups(centers, threshold, minimum, max_slope):
    """Extract supported near-horizontal lines; leave rejected points unassigned."""
    remaining = np.arange(len(centers))
    groups = []
    while len(remaining) >= minimum:
        pts = centers[remaining]
        if np.ptp(pts[:, 0]) <= 0:
            break
        model = RANSACRegressor(
            min_samples=2, residual_threshold=threshold,
            max_trials=1000, random_state=42,
            is_model_valid=lambda estimator, x, y: abs(float(estimator.coef_[0])) <= max_slope,
        )
        try:
            model.fit(pts[:, :1], pts[:, 1])
        except ValueError:
            break
        mask = model.inlier_mask_
        if int(mask.sum()) < minimum:
            break
        slope = float(model.estimator_.coef_[0])
        if abs(slope) > max_slope:
            break
        groups.append(remaining[mask].tolist())
        remaining = remaining[~mask]
    return sorted(groups, key=lambda inds: float(np.median(centers[inds, 1])))


def analyze_gaps(
    detections: dict[str, Any],
    row_eps_px: float = 30.0,
    min_samples: int = 3,
    min_plants_per_row: int = 6,
    gap_ratio: float = 2.0,
    uncertain_ratio: float = 4.0,
    max_abs_row_slope: float = 0.25,
) -> dict[str, Any]:
    """
    Heuristic crop-gap candidate analysis for mostly horizontal maize rows.

    This does not confirm crop loss. Pixel spacing is not physical spacing.
    """
    centers = np.asarray(detections.get("centers", np.empty((0, 2))), dtype=float)
    if centers.size == 0:
        centers = np.empty((0, 2))
    if centers.ndim != 2 or centers.shape[1] != 2 or not np.isfinite(centers).all():
        raise ValueError("centers must be finite x/y pairs")
    if not np.isfinite([row_eps_px, gap_ratio, uncertain_ratio, max_abs_row_slope]).all() or row_eps_px <= 0 or min_plants_per_row < 3 or min_samples < 2 or gap_ratio <= 1 or uncertain_ratio < gap_ratio or max_abs_row_slope < 0:
        raise ValueError("Invalid row or gap analysis settings")
    ordered_groups = _ransac_groups(
        centers, row_eps_px, max(min_samples, min_plants_per_row), max_abs_row_slope
    )
    assignments = [None] * len(centers)
    rows: list[dict[str, Any]] = []
    gaps: list[dict[str, Any]] = []
    row_id = 0

    for inds in ordered_groups:
        pts = centers[inds]
        if len(pts) >= 3:
            slope, intercept = np.polyfit(pts[:, 0], pts[:, 1], 1)
        else:
            slope, intercept = 0.0, float(np.median(pts[:, 1]))

        row_id += 1
        for index in inds:
            assignments[index] = row_id
        row_result: dict[str, Any] = {
            "row_id": row_id,
            "detected_plants": int(len(pts)),
            "row_slope": float(slope),
            "typical_spacing_px": None,
            "candidate_intervals": 0,
            "uncertain_long_intervals": 0,
            "status": "Heuristic; requires validation",
        }

        if abs(slope) > max_abs_row_slope:
            row_result["status"] = "Excluded: not sufficiently horizontal"
            rows.append(row_result)
            continue

        if len(pts) < min_plants_per_row:
            row_result["status"] = "Insufficient detections for spacing estimate"
            rows.append(row_result)
            continue

        # Sort along x because the intended input rows are nearly horizontal.
        pts = pts[np.argsort(pts[:, 0])]
        projected = (pts[:, 0] + slope * pts[:, 1]) / np.sqrt(1 + slope**2)
        distances = np.diff(projected)
        positive = distances[distances > 0]

        if len(positive) < 5:
            row_result["status"] = "Insufficient spacing samples"
            rows.append(row_result)
            continue

        lower_half = positive[positive <= np.percentile(positive, 50)]
        if len(lower_half) < 3:
            row_result["status"] = "Spacing estimate unreliable"
            rows.append(row_result)
            continue

        typical = float(np.median(lower_half))
        if not np.isfinite(typical) or typical <= 0:
            row_result["status"] = "Spacing estimate unreliable"
            rows.append(row_result)
            continue

        row_result["typical_spacing_px"] = typical
        for i, distance in enumerate(distances):
            ratio = float(distance / typical)
            p1, p2 = pts[i], pts[i + 1]
            base_gap = {
                "row_id": row_id,
                "left_x_px": float(p1[0]),
                "left_y_px": float(p1[1]),
                "right_x_px": float(p2[0]),
                "right_y_px": float(p2[1]),
                "gap_distance_px": float(distance),
                "typical_spacing_px": typical,
                "distance_ratio": ratio,
                "estimated_missing_positions": max(1, round(ratio) - 1),
                "validation_status": "preliminary",
                "candidate_x_px": float((p1[0] + p2[0]) / 2),
                "candidate_y_px": float((p1[1] + p2[1]) / 2),
            }

            if ratio > uncertain_ratio:
                row_result["uncertain_long_intervals"] += 1
                gaps.append({
                    **base_gap,
                    "review_status": "UNCERTAIN - very long interval; manual review",
                })
            elif ratio >= gap_ratio:
                row_result["candidate_intervals"] += 1
                gaps.append({
                    **base_gap,
                    "review_status": "CANDIDATE - inspect original image",
                })

        rows.append(row_result)

    warnings = [
        "Gap intervals are heuristic candidates, not confirmed missing plants.",
        "Spacing is measured in image pixels; no ground sampling distance or georeferencing is applied.",
        "Missed plant detections can create false gap candidates.",
        "Current method is intended for mostly horizontal, parallel rows.",
    ]
    unassigned = [i + 1 for i, row in enumerate(assignments) if row is None]
    if not len(centers):
        warnings.append("No plants detected.")
    if unassigned:
        warnings.append(f"{len(unassigned)} detections are unassigned; no gaps are inferred from them.")
    return {
        "rows": rows, "gaps": gaps, "warnings": warnings,
        "row_assignments": assignments,
        "analysis_metadata": {
            "method": "sequential_ransac", "validation_status": "preliminary",
            "assigned_detection_count": len(centers) - len(unassigned),
            "unassigned_detection_count": len(unassigned),
            "unassigned_plant_ids": unassigned,
            "parameters": {"residual_threshold_px": row_eps_px,
                           "min_plants_per_row": max(min_samples, min_plants_per_row),
                           "max_abs_row_slope": max_abs_row_slope,
                           "gap_ratio": gap_ratio, "uncertain_ratio": uncertain_ratio,
                           "random_state": 42},
        },
    }
