from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = PROJECT_ROOT / "ai" / "fertilizer" / "models" / "fertilizer_multilabel_baseline.joblib"


@lru_cache(maxsize=2)
def _load_bundle(path_string: str) -> dict[str, Any]:
    path = Path(path_string)
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Trained fertilizer baseline not found: {path}")
    return joblib.load(path)


def recommend_from_soil_profile(profile: dict[str, Any], model_path: str | Path | None = None, threshold: float = 0.50, top_k_per_target: int = 3) -> dict[str, Any]:
    """Predict historical advisory-label associations, not fertilizer doses."""
    path = Path(model_path) if model_path else DEFAULT_MODEL
    bundle = _load_bundle(str(path.resolve()))
    features = bundle["features"]
    missing = [feature for feature in features if feature not in profile]
    if missing:
        raise ValueError(f"Missing required soil input fields: {missing}")

    x = pd.DataFrame([{feature: profile.get(feature) for feature in features}])
    for col in bundle["numeric_features"]:
        x[col] = pd.to_numeric(x[col], errors="coerce")
    for col in bundle["categorical_features"]:
        x[col] = x[col].map(lambda v: str(v).strip() if pd.notna(v) and str(v).strip() else np.nan)

    pipeline = bundle["pipeline"]
    mlb = bundle["label_binarizer"]
    classifier = pipeline.named_steps["classifier"]
    probability_outputs = pipeline.predict_proba(x)
    classes_by_output = classifier.classes_
    f1, f2 = [], []

    for idx, namespaced_label in enumerate(mlb.classes_):
        classes = list(classes_by_output[idx])
        score = float(probability_outputs[idx][0, classes.index(1)]) if 1 in classes else 0.0
        item = {"label": str(namespaced_label.split("::", 1)[1]), "association_score": score}
        if namespaced_label.startswith("F1::"):
            f1.append(item)
        elif namespaced_label.startswith("F2::"):
            f2.append(item)

    f1.sort(key=lambda item: item["association_score"], reverse=True)
    f2.sort(key=lambda item: item["association_score"], reverse=True)
    return {
        "mode": "exploratory_multilabel_baseline",
        "f1_predicted_labels_at_threshold": [v for v in f1 if v["association_score"] >= threshold],
        "f2_predicted_labels_at_threshold": [v for v in f2 if v["association_score"] >= threshold],
        "f1_top_associations": f1[:top_k_per_target],
        "f2_top_associations": f2[:top_k_per_target],
        "threshold": threshold,
        "metrics": bundle.get("metrics", {}),
        "limitations": [
            "Workbook target labels do not fully match the data dictionary.",
            "Outputs describe historical associations, not causal fertilizer benefits.",
            "Scores are not calibrated probabilities of crop response.",
            "No fertilizer dose or kg/ha application rate is predicted.",
            "Verify recommendations against local agronomic guidance.",
        ],
    }
