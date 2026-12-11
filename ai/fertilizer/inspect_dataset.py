from pathlib import Path
import pandas as pd
from docx import Document

RAW = Path("ai/fertilizer/dataset/raw")

# Locate the downloaded files
excel_path = RAW / "Cat FertComb data.xlsx"
dictionary_path = RAW / "data_dictionary.csv"
readme_path = RAW / "README.docx"

for path in [excel_path, dictionary_path, readme_path]:
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")

# 1. Inspect the data dictionary
print("\n" + "=" * 70)
print("DATA DICTIONARY")
print("=" * 70)
print(dictionary_path.read_text(encoding="utf-8-sig"))

# 2. Inspect all Excel sheets
print("\n" + "=" * 70)
print("EXCEL WORKBOOK")
print("=" * 70)

workbook = pd.ExcelFile(excel_path)
print("Sheet names:", workbook.sheet_names)

for sheet_name in workbook.sheet_names:
    df = pd.read_excel(excel_path, sheet_name=sheet_name)

    print(f"\n--- Sheet: {sheet_name} ---")
    print("Shape:", df.shape)

    print("\nColumns and data types:")
    print(df.dtypes.to_string())

    print("\nMissing values per column:")
    print(df.isna().sum().to_string())

    print("\nUnique values per column:")
    print(df.nunique(dropna=True).to_string())

    print("\nFirst 5 rows:")
    print(df.head(5).to_string(index=False, max_cols=30))

    # Show category frequencies for low-cardinality columns
    print("\nCategorical/low-cardinality values:")
    for col in df.columns:
        if df[col].nunique(dropna=True) <= 20:
            print(f"\n{col}:")
            print(df[col].value_counts(dropna=False).head(20).to_string())

# 3. Read the README document
print("\n" + "=" * 70)
print("DATASET README")
print("=" * 70)

document = Document(readme_path)

for paragraph in document.paragraphs:
    text = paragraph.text.strip()
    if text:
        print(text)

for table_index, table in enumerate(document.tables, start=1):
    print(f"\nREADME table {table_index}:")
    for row in table.rows[:15]:
        print(" | ".join(cell.text.strip() for cell in row.cells))

print("\nInspection complete. No dataset files were modified.")