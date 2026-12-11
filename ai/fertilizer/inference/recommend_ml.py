from __future__ import annotations
from functools import lru_cache
from pathlib import Path
from typing import Any
import joblib
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
DEFAULT_MODEL = ROOT / "ai" / "fertilizer" / "models" / "fertilizer_multilabel_baseline.joblib"

@lru_cache(maxsize=2)
def load_bundle(model_path: str) -> dict[str, Any]:
    path = Path(model_path)
    if not path.is_file() or path.stat().st_size == 0:
        raise FileNotFoundError(f"Fertilizer ML baseline not found: {path}")
    return joblib.load(path)

def predict_advisory_labels(profile: dict[str, Any], model_path: str | Path | None = None, threshold: float = 0.5) -> dict[str, Any]:
    """Predict historical advisory-label associations; not doses or proven benefits."""
    path = Path(model_path) if model_path else DEFAULT_MODEL
    bundle = load_bundle(str(path.resolve()))
    features = bundle["features"]
    missing = [name for name in features if name not in profile]
    if missing:
        raise ValueError(f"Missing model input fields: {missing}")
    x = pd.DataFrame([{name: profile.get(name) for name in features}])
    for col in bundle["numeric_features"]:
        x[col] = pd.to_numeric(x[col], errors="coerce")
    for col in bundle["categorical_features"]:
        x[col] = x[col].astype("string").str.strip()

    pipeline = bundle["pipeline"]
    classifier = pipeline.named_steps["classifier"]
    label_binarizer = bundle["label_binarizer"]
    probability_outputs = pipeline.predict_proba(x)
    classes_by_output = classifier.classes_
    f1, f2 = [], []
    for index, full_label in enumerate(label_binarizer.classes_):
        output_classes = list(classes_by_output[index])
        score = float(probability_outputs[index][0, output_classes.index(1)]) if 1 in output_classes else 0.0
        item = {"label": str(full_label.split("::", 1)[1]), "model_score": score}
        if full_label.startswith("F1::"):
            f1.append(item)
        elif full_label.startswith("F2::"):
            f2.append(item)
    f1.sort(key=lambda item: item["model_score"], reverse=True)
    f2.sort(key=lambda item: item["model_score"], reverse=True)
    return {
        "mode": "exploratory_multilabel_random_forest_baseline",
        "f1_labels_above_threshold": [item for item in f1 if item["model_score"] >= threshold],
        "f2_labels_above_threshold": [item for item in f2 if item["model_score"] >= threshold],
        "f1_top_associations": f1[:3],
        "f2_top_associations": f2[:3],
        "threshold": threshold,
        "metrics": bundle.get("metrics", {}),
        "limitations": [
            "The workbook label vocabulary disagrees with the accompanying dictionary; unclear abbreviations were not merged.",
            "This model estimates associations with historical Pune soil-advisory labels, not causal fertilizer benefit.",
            "Model scores are not calibrated probabilities of yield improvement.",
            "No fertilizer amount, product rate, or kg/ha dose is predicted.",
            "The held-out evaluation used only 26 unique soil profiles and is uncertain.",
            "Confirm fertilizer products, rates, and timing with local agronomic guidance.",
        ],
    }
