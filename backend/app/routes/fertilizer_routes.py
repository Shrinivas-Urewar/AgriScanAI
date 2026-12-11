from __future__ import annotations

from typing import Literal
from fastapi import APIRouter
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/fertilizer", tags=["Fertilizer Recommendation"])

NutrientLevel = Literal["low", "medium", "high", "unknown"]
GrowthStage = Literal[
    "pre_planting",
    "early_vegetative",
    "rapid_growth",
    "flowering",
    "grain_filling",
]


class FertilizerRequest(BaseModel):
    crop: Literal["maize"] = "maize"
    growth_stage: GrowthStage
    nitrogen_status: NutrientLevel = "unknown"
    phosphorus_status: NutrientLevel = "unknown"
    potassium_status: NutrientLevel = "unknown"
    organic_carbon_status: NutrientLevel = "unknown"
    soil_test_available: bool = True
    notes: str | None = Field(default=None, max_length=500)


def _nutrient_guidance(name: str, status: NutrientLevel, stage: GrowthStage) -> dict:
    title = name.capitalize()
    if status == "low":
        if name == "organic carbon":
            advice = (
                "The supplied soil-test interpretation marks organic carbon as low. "
                "This is a soil-health indicator, not a fertilizer rate. Review organic "
                "matter management options suitable for the field with a local agronomist; "
                "do not infer a nutrient dose from organic-carbon status alone."
            )
        elif name == "nitrogen":
            advice = (
                "The supplied soil-test interpretation marks nitrogen as low. "
                "Review the locally recommended, crop-stage-specific nitrogen plan. "
                "Maize nitrogen is commonly managed in split applications, but the "
                "amount and timing must come from a regional recommendation and soil test."
            )
        elif name == "phosphorus":
            advice = (
                "The supplied soil-test interpretation marks phosphorus as low. "
                "Confirm the locally calibrated soil-test result and review the "
                "recommended phosphorus source, placement, and application timing "
                "with a local agronomist or extension recommendation."
            )
        else:
            advice = (
                "The supplied soil-test interpretation marks potassium as low. "
                "Confirm the locally calibrated result and review potassium source "
                "and application rate against the soil test and local maize guidance."
            )
        priority = "review_low"
    elif status == "medium":
        advice = (
            f"The supplied soil-test interpretation rates {name} as medium. "
            "Follow a soil-test-based, locally calibrated maize recommendation; "
            "this prototype does not calculate an additional dose."
        )
        priority = "review"
    elif status == "high":
        advice = (
            f"The supplied soil-test interpretation rates {name} as high. "
            f"Do not add extra {name} solely because of this tool. Verify the laboratory "
            "interpretation and follow the local recommendation to avoid unnecessary application."
        )
        priority = "avoid_automatic_addition"
    else:
        advice = (
            f"No soil-test rating for {name} was supplied. Obtain or enter the rating "
            "from a soil-test report before making nutrient-specific decisions."
        )
        priority = "missing_data"
    return {
        "nutrient": title,
        "input_status": status,
        "priority": priority,
        "guidance": advice,
    }


@router.get("/health")
def fertilizer_health():
    return {
        "module": "fertilizer-recommendation",
        "status": "rule_based_prototype",
        "trained_model_available": False,
        "supported_crop": "maize",
    }


@router.post("/recommend")
def recommend_fertilizer(request: FertilizerRequest):
    nutrients = [
        _nutrient_guidance("nitrogen", request.nitrogen_status, request.growth_stage),
        _nutrient_guidance("phosphorus", request.phosphorus_status, request.growth_stage),
        _nutrient_guidance("potassium", request.potassium_status, request.growth_stage),
        _nutrient_guidance("organic carbon", request.organic_carbon_status, request.growth_stage),
    ]

    missing = [
        item["nutrient"]
        for item in nutrients
        if item["input_status"] == "unknown"
    ]

    if not request.soil_test_available:
        overall = (
            "No soil-test report was indicated. Treat this output as a checklist only; "
            "get a soil test before choosing fertilizer products or rates."
        )
    elif missing:
        overall = (
            "This is a preliminary screening report. Some nutrient ratings are missing. "
            "Complete the missing soil-test fields and consult the locally calibrated "
            "maize fertilizer recommendation before applying fertilizer."
        )
    else:
        overall = (
            "This is a rule-based screening report based on the ratings you supplied. "
            "It is not a calculated fertilizer dose or a substitute for a local soil-test-based recommendation."
        )

    return {
        "module": "fertilizer-recommendation",
        "mode": "rule_based_prototype",
        "crop": request.crop,
        "growth_stage": request.growth_stage,
        "soil_test_available": request.soil_test_available,
        "nutrient_guidance": nutrients,
        "missing_ratings": missing,
        "overall_guidance": overall,
        "limitations": [
            "No trained fertilizer model or fertilizer dataset is connected.",
            "No N-P-K application rate in kg/ha is calculated.",
            "Nutrient ratings must come from a soil-test report interpreted with the applicable local laboratory standards.",
            "The result is screening guidance only; confirm fertilizer products, rates, and timing with a qualified local agronomist or extension service.",
        ],
    }
