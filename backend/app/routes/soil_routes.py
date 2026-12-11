from __future__ import annotations

from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel, Field

from soil.analysis.fertility_analysis import analyze_soil_sample

router = APIRouter(prefix="/api/soil", tags=["Soil Fertility"])

NutrientLevel = Literal["low", "medium", "high", "unknown"]
ECMethod = Literal[
    "saturation_paste_extract",
    "soil_water_1_to_1",
    "soil_water_1_to_2",
    "soil_water_1_to_5",
    "field_probe",
    "unknown",
]


class SoilAnalysisRequest(BaseModel):
    crop: Literal["maize"] = "maize"
    sample_id: str | None = Field(default=None, max_length=80)
    ph: float | None = Field(default=None, ge=0, le=14)
    ec_dsm: float | None = Field(default=None, ge=0, le=100)
    ec_method: ECMethod = "unknown"
    nitrogen_status: NutrientLevel = "unknown"
    phosphorus_status: NutrientLevel = "unknown"
    potassium_status: NutrientLevel = "unknown"
    organic_carbon_status: NutrientLevel = "unknown"
    notes: str | None = Field(default=None, max_length=500)


@router.get("/health")
def soil_health():
    return {
        "module": "soil-fertility-screening",
        "status": "rule_based_screening",
        "trained_model_available": False,
        "supported_crop": "maize",
    }


@router.post("/analyze")
def soil_analyze(request: SoilAnalysisRequest):
    """Analyze explicitly supplied soil-test values; this is not image-based inference."""
    return analyze_soil_sample(request.model_dump())
