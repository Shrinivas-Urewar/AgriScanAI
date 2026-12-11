from __future__ import annotations

import json
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import accuracy_score, f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler, MultiLabelBinarizer

ROOT = Path(__file__).resolve().parents[3]
RAW = ROOT / "ai" / "fertilizer" / "dataset" / "raw"
OUT = ROOT / "ai" / "fertilizer" / "dataset" / "processed"
MODEL_DIR = ROOT / "ai" / "fertilizer" / "models"
EXCEL_PATH = RAW / "Cat FertComb data.xlsx"
F1_COL = "F1_Fertilizer Combination1:Advice1"
F2_COL = "F2_Fertilizer Combination2: Advice2"
NUMERIC_FEATURES = ["Ph", "OC", "N"]
CATEGORICAL_FEATURES = ["Ph.1", "OC.1", "N.1", "P", "K", "S", "Zn", "B", "Fe", "Mn", "Cu"]
FEATURES = NUMERIC_FEATURES + CATEGORICAL_FEATURES


def normalize_label(value) -> str:
    # Normalize formatting only; do not infer semantic synonyms.
    return str(value).strip().upper()


def build_profile_dataset(df: pd.DataFrame):
    required = FEATURES + [F1_COL, F2_COL]
    missing = [c for c in required if c not in df.columns]
    if missing:
        raise ValueError(f"Missing columns in workbook: {missing}")

    working = df[required].copy()
    for col in NUMERIC_FEATURES:
        working[col] = pd.to_numeric(working[col], errors="coerce")
    for col in CATEGORICAL_FEATURES:
        working[col] = working[col].astype("object").map(
            lambda v: str(v).strip() if pd.notna(v) and str(v).strip() else np.nan
        )
    working["__f1"] = working[F1_COL].map(normalize_label)
    working["__f2"] = working[F2_COL].map(normalize_label)
    working = working.dropna(subset=["__f1", "__f2"])

    profile_rows, label_sets = [], []
    # Aggregate exact input profiles before splitting to avoid duplicate-profile leakage.
    for key, group in working.groupby(FEATURES, dropna=False, sort=False):
        if not isinstance(key, tuple):
            key = (key,)
        record = dict(zip(FEATURES, key))
        f1_labels = sorted(set(group["__f1"].tolist()))
        f2_labels = sorted(set(group["__f2"].tolist()))
        record["source_row_count"] = int(len(group))
        record["f1_labels"] = " | ".join(f1_labels)
        record["f2_labels"] = " | ".join(f2_labels)
        profile_rows.append(record)
        label_sets.append([f"F1::{v}" for v in f1_labels] + [f"F2::{v}" for v in f2_labels])

    return pd.DataFrame(profile_rows), label_sets


def main():
    if not EXCEL_PATH.is_file():
        raise FileNotFoundError(f"Workbook not found: {EXCEL_PATH}")
    OUT.mkdir(parents=True, exist_ok=True)
    MODEL_DIR.mkdir(parents=True, exist_ok=True)

    source = pd.read_excel(EXCEL_PATH)
    profiles, label_sets = build_profile_dataset(source)
    profiles.to_csv(OUT / "profile_level_training_data.csv", index=False)
    mlb = MultiLabelBinarizer()
    y = mlb.fit_transform(label_sets)

    print("Source rows:", len(source))
    print("Unique soil profiles:", len(profiles))
    print("Output labels:", len(mlb.classes_))
    print("Labels:", list(mlb.classes_))
    print("\nTarget labels are retained as observed (case/outer whitespace normalized only).")
    print("This is exploratory multi-label modeling, not a validated agronomic prescription.")

    train_idx, test_idx = train_test_split(np.arange(len(profiles)), test_size=0.20, random_state=42)
    x_train = profiles.iloc[train_idx][FEATURES].copy()
    x_test = profiles.iloc[test_idx][FEATURES].copy()
    y_train, y_test = y[train_idx], y[test_idx]

    support_train = y_train.sum(axis=0)
    support_test = y_test.sum(axis=0)
    rare = [(str(mlb.classes_[i]), int(support_train[i]), int(support_test[i]))
            for i in range(len(mlb.classes_)) if support_train[i] < 3]
    if rare:
        print("\nWARNING: rare outputs (label, train profile positives, test profile positives):")
        for item in rare:
            print(" ", item)

    numeric_pipe = Pipeline([("imputer", SimpleImputer(strategy="median")), ("scaler", StandardScaler())])
    categorical_pipe = Pipeline([("imputer", SimpleImputer(strategy="most_frequent")), ("onehot", OneHotEncoder(handle_unknown="ignore"))])
    prep = ColumnTransformer([
        ("numeric", numeric_pipe, NUMERIC_FEATURES),
        ("categorical", categorical_pipe, CATEGORICAL_FEATURES),
    ])
    classifier = RandomForestClassifier(n_estimators=400, min_samples_leaf=2, max_features="sqrt", random_state=42, n_jobs=-1)
    pipeline = Pipeline([("preprocess", prep), ("classifier", classifier)])
    pipeline.fit(x_train, y_train)
    predicted = pipeline.predict(x_test)

    metrics = {
        "model_type": "RandomForestClassifier multi-output multilabel baseline",
        "source_rows": int(len(source)), "unique_profiles": int(len(profiles)),
        "train_profiles": int(len(train_idx)), "test_profiles": int(len(test_idx)),
        "label_count": int(len(mlb.classes_)),
        "subset_accuracy_exact_label_set": float(accuracy_score(y_test, predicted)),
        "micro_f1": float(f1_score(y_test, predicted, average="micro", zero_division=0)),
        "macro_f1": float(f1_score(y_test, predicted, average="macro", zero_division=0)),
        "micro_precision": float(precision_score(y_test, predicted, average="micro", zero_division=0)),
        "micro_recall": float(recall_score(y_test, predicted, average="micro", zero_division=0)),
        "warning": "Exploratory only: label definitions disagree with the dictionary, profiles have multiple advisory labels, and only 126 unique profiles were observed. Not a validated fertilizer recommendation.",
    }
    print("\nHeld-out profile metrics (20% test split):")
    print(json.dumps(metrics, indent=2))

    bundle = {
        "pipeline": pipeline, "label_binarizer": mlb, "features": FEATURES,
        "numeric_features": NUMERIC_FEATURES, "categorical_features": CATEGORICAL_FEATURES,
        "source": "Soil Macro Nutrient Dataset for Fertilizer Combinations Advice, Pune",
        "model_type": "exploratory multilabel baseline", "metrics": metrics,
        "notes": [
            "Labels are preserved after stripping outer whitespace and uppercasing.",
            "No uncertain abbreviations were merged.",
            "Identical input profiles were aggregated before train/test split.",
            "No fertilizer dosage or kg/ha rate is predicted."
        ],
    }
    model_path = MODEL_DIR / "fertilizer_multilabel_baseline.joblib"
    joblib.dump(bundle, model_path)
    metrics_path = MODEL_DIR / "fertilizer_multilabel_metrics.json"
    metrics_path.write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print("\nSaved model:", model_path)
    print("Saved metrics:", metrics_path)
    print("Saved profile dataset:", OUT / "profile_level_training_data.csv")


if __name__ == "__main__":
    main()
