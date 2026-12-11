
from pathlib import Path
import pandas as pd

RAW = Path("ai/fertilizer/dataset/raw")
OUT = Path("ai/fertilizer/dataset/processed")

EXCEL = RAW / "Cat FertComb data.xlsx"

F1 = "F1_Fertilizer Combination1:Advice1"
F2 = "F2_Fertilizer Combination2: Advice2"

# Use soil-test variables as predictors, not village/year metadata.
FEATURES = [
    "Ph", "Ph.1", "OC", "OC.1", "N", "N.1",
    "P", "K", "S", "Zn", "B", "Fe", "Mn", "Cu",
]


def clean_label(series):
    """Normalize formatting only; do not guess class meanings."""
    result = series.astype("string").str.strip().str.upper()
    return result.replace({"": pd.NA})


def main():
    if not EXCEL.is_file():
        raise FileNotFoundError(f"Dataset not found: {EXCEL}")

    df = pd.read_excel(EXCEL)

    missing = [
        column for column in FEATURES + [F1, F2]
        if column not in df.columns
    ]
    if missing:
        raise ValueError(f"Missing expected columns: {missing}")

    OUT.mkdir(parents=True, exist_ok=True)

    # Keep source columns and add explicitly normalized targets.
    df["F1_clean"] = clean_label(df[F1])
    df["F2_clean"] = clean_label(df[F2])

    # Report rows that cannot be used for both advisory targets.
    incomplete = df[df[["F1_clean", "F2_clean"]].isna().any(axis=1)]
    print("Source rows:", len(df))
    print("Rows missing either target:", len(incomplete))

    # Do not silently discard incomplete rows: save them for review.
    incomplete.to_csv(OUT / "rows_missing_targets.csv", index=False)

    complete = df.dropna(subset=["F1_clean", "F2_clean"]).copy()

    # Write row-level data with labels normalized for whitespace/case.
    complete.to_csv(OUT / "normalized_advisory_rows.csv", index=False)

    print("\nNormalized F1 label counts:")
    print(complete["F1_clean"].value_counts().to_string())

    print("\nNormalized F2 label counts:")
    print(complete["F2_clean"].value_counts().to_string())

    # Count every observed combination of the two advisory outputs.
    pairs = (
        complete.groupby(["F1_clean", "F2_clean"], dropna=False)
        .size()
        .rename("row_count")
        .reset_index()
        .sort_values("row_count", ascending=False)
    )
    pairs.to_csv(OUT / "advisory_pair_counts.csv", index=False)

    print("\nMost common advisory pairs:")
    print(pairs.head(20).to_string(index=False))

    # Group by identical soil measurements/ratings.
    # Location and year are intentionally excluded from the feature key.
    profiles = (
        complete.groupby(FEATURES, dropna=False, sort=False)
        .agg(
            source_rows=(F1, "size"),
            f1_labels=("F1_clean", lambda s: sorted(set(s.dropna()))),
            f2_labels=("F2_clean", lambda s: sorted(set(s.dropna()))),
        )
        .reset_index()
    )

    profiles["f1_label_count"] = profiles["f1_labels"].map(len)
    profiles["f2_label_count"] = profiles["f2_labels"].map(len)

    # Convert lists to readable strings for CSV export.
    profiles["f1_labels"] = profiles["f1_labels"].map(
        lambda labels: " | ".join(labels)
    )
    profiles["f2_labels"] = profiles["f2_labels"].map(
        lambda labels: " | ".join(labels)
    )

    profiles.to_csv(OUT / "soil_profile_advisory_sets.csv", index=False)

    print("\nSoil-profile summary")
    print("Unique soil profiles:", len(profiles))
    print(
        "Profiles with multiple F1 labels:",
        int((profiles["f1_label_count"] > 1).sum()),
    )
    print(
        "Profiles with multiple F2 labels:",
        int((profiles["f2_label_count"] > 1).sum()),
    )
    print(
        "Profiles with multiple labels for either target:",
        int(
            (
                (profiles["f1_label_count"] > 1)
                | (profiles["f2_label_count"] > 1)
            ).sum()
        ),
    )

    print("\nFiles saved to:", OUT.resolve())
    print("- normalized_advisory_rows.csv")
    print("- advisory_pair_counts.csv")
    print("- soil_profile_advisory_sets.csv")
    print("- rows_missing_targets.csv")

    print(
        "\nReminder: label meanings are not inferred or corrected. "
        "Verify the inconsistent labels before training."
    )


if __name__ == "__main__":
    main()
