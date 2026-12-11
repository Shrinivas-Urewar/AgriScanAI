from __future__ import annotations
from pathlib import Path
from typing import Literal
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from ai.fertilizer.inference.recommend_ml import predict_advisory_labels

router = APIRouter(prefix="/api/fertilizer-ml", tags=["Experimental Fertilizer ML"])
ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = ROOT / "ai" / "fertilizer" / "models" / "fertilizer_multilabel_baseline.joblib"
METRICS_PATH = ROOT / "ai" / "fertilizer" / "models" / "fertilizer_multilabel_metrics.json"
PHCategory = Literal["Moderately Alkaline", "Neutral", "Slightly acidic", "Strongly Alkaline", "Highly Acidic", "Moderately acidic"]
FiveLevel = Literal["VL", "L", "M", "H", "VH"]
ThreeLevel = Literal["L", "M", "H"]
KLevel = Literal["L", "M", "H", "VH"]

class SoilProfileRequest(BaseModel):
    ph_value: float = Field(ge=0, le=14)
    organic_carbon_value: float = Field(ge=0)
    nitrogen_value: float = Field(ge=0)
    ph_category: PHCategory
    organic_carbon_category: FiveLevel
    nitrogen_category: FiveLevel
    phosphorus_category: FiveLevel
    potassium_category: KLevel
    sulfur_category: ThreeLevel
    zinc_category: ThreeLevel
    boron_category: ThreeLevel
    iron_category: ThreeLevel
    manganese_category: ThreeLevel
    copper_category: ThreeLevel
    threshold: float = Field(default=0.5, ge=0, le=1)

    def to_profile(self) -> dict:
        return {
            "Ph": self.ph_value, "OC": self.organic_carbon_value, "N": self.nitrogen_value,
            "Ph.1": self.ph_category, "OC.1": self.organic_carbon_category,
            "N.1": self.nitrogen_category, "P": self.phosphorus_category,
            "K": self.potassium_category, "S": self.sulfur_category,
            "Zn": self.zinc_category, "B": self.boron_category,
            "Fe": self.iron_category, "Mn": self.manganese_category,
            "Cu": self.copper_category,
        }

@router.get("/health")
def fertilizer_ml_health():
    available = MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0
    metrics_available = METRICS_PATH.is_file()
    return {
        "module": "experimental-fertilizer-ml",
        "status": "ready" if available else "model_missing",
        "trained_model_available": available,
        "model_type": "exploratory multi-label Random Forest" if available else None,
        "metrics_available": metrics_available,
        "metrics_path": str(METRICS_PATH) if metrics_available else None,
        "supported_crop": "maize soil-profile advisory labels",
    }

@router.post("/predict")
def predict_fertilizer_ml(request: SoilProfileRequest):
    if not MODEL_PATH.is_file() or MODEL_PATH.stat().st_size == 0:
        raise HTTPException(status_code=503, detail="Model missing. Run ai/fertilizer/training/train.py first.")
    try:
        result = predict_advisory_labels(request.to_profile(), MODEL_PATH, request.threshold)
        result["input_summary"] = {
            "crop": "maize",
            "numeric_values_as_entered": {"pH": request.ph_value, "OC": request.organic_carbon_value, "N": request.nitrogen_value},
            "category_values_as_entered": {
                "pH": request.ph_category, "OC": request.organic_carbon_category,
                "N": request.nitrogen_category, "P": request.phosphorus_category,
                "K": request.potassium_category, "S": request.sulfur_category,
                "Zn": request.zinc_category, "B": request.boron_category,
                "Fe": request.iron_category, "Mn": request.manganese_category,
                "Cu": request.copper_category,
            },
        }
        return result
    except (FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Fertilizer ML inference failed: {exc}") from exc
