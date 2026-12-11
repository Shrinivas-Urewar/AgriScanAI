from pathlib import Path
import pandas as pd

DATA_PATH = Path("ai/fertilizer/dataset/raw/Cat FertComb data.xlsx")

TARGETS = [
    "F1_Fertilizer Combination1:Advice1",
    "F2_Fertilizer Combination2: Advice2",
]

if not DATA_PATH.is_file():
    raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")

df = pd.read_excel(DATA_PATH)

print("=" * 75)
print("DATASET SUMMARY")
print("=" * 75)
print("Rows:", len(df))
print("Columns:", len(df.columns))
print("Columns:", df.columns.tolist())

for target in TARGETS:
    print("\n" + "=" * 75)
    print(f"TARGET: {target}")
    print("=" * 75)

    # Show exact values, including invisible spaces and case differences.
    print("\nExact raw labels:")
    for value, count in df[target].value_counts(dropna=False).items():
        print(f"{repr(value):45s} {count:5d}")

    # Diagnostic only: normalize spaces and case to identify likely variants.
    normalized = df[target].astype("string").str.strip().str.upper()

    print("\nAfter trimming whitespace and normalizing case:")
    print(normalized.value_counts(dropna=False).to_string())

# Check whether identical soil/input records have conflicting outputs.
feature_columns = [
    c for c in df.columns if c not in TARGETS
]

print("\n" + "=" * 75)
print("DUPLICATE INPUT / CONFLICTING ADVICE AUDIT")
print("=" * 75)

groups = df.groupby(feature_columns, dropna=False, sort=False)

conflicting_groups = []

for _, group in groups:
    if len(group) <= 1:
        continue

    conflict = {
        "rows": len(group),
        "F1_labels": group[TARGETS[0]].nunique(dropna=False),
        "F2_labels": group[TARGETS[1]].nunique(dropna=False),
    }

    if conflict["F1_labels"] > 1 or conflict["F2_labels"] > 1:
        conflicting_groups.append((conflict, group))

print("Repeated input groups with conflicting advice:", len(conflicting_groups))

for i, (summary, group) in enumerate(conflicting_groups[:10], start=1):
    print(f"\nExample {i}: {summary}")

    print(
        group[TARGETS]
        .drop_duplicates()
        .to_string(index=False)
    )

print("\nAudit complete. No data was modified.")