# AgriScanAI fertilizer ML baseline

## Why multilabel
The workbook has 1,653 rows but only 126 unique soil profiles. Identical soil profiles are associated with multiple advisory labels. The script aggregates all observed outputs for each unique profile, then splits by unique profile to reduce identical-profile leakage between train and test.

## Label treatment
The workbook target values conflict with the data dictionary. This baseline only strips outer whitespace and uppercases labels. It does not guess that `US` means `UP`, or merge abbreviations whose meanings have not been verified.

## Train
From the repository root with the project's `.venv` active:

```powershell
python -m pip install joblib scikit-learn pandas openpyxl
python .\ai\fertilizer\training\train.py
```

Outputs:
- `ai/fertilizer/models/fertilizer_multilabel_baseline.joblib`
- `ai/fertilizer/models/fertilizer_multilabel_metrics.json`
- `ai/fertilizer/dataset/processed/profile_level_training_data.csv`

This is an exploratory baseline with only 126 unique profiles. Rare labels and metrics may be unstable. It must not be described as a validated fertilizer recommendation system.

## Inference example

```python
from ai.fertilizer.inference.recommend import recommend_from_soil_profile

profile = {
    "Ph": 8.16, "OC": 0.48, "N": 338.17,
    "Ph.1": "Moderately Alkaline", "OC.1": "L", "N.1": "M",
    "P": "M", "K": "M", "S": "H", "Zn": "L", "B": "M",
    "Fe": "M", "Mn": "M", "Cu": "M",
}
print(recommend_from_soil_profile(profile))
```

Inputs should be taken from the correct soil-health-card fields and label vocabulary. Missing numerical measurements are imputed by the pipeline; categorical categories must not be guessed.

## Guardrails
- Outputs are historical label associations from Pune district records, not validated fertilizer schedules.
- The model does not predict dose, kg/ha, product amount, yield benefit, or causal treatment response.
- Keep using locally calibrated soil-test advice for real application decisions.
