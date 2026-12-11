from __future__ import annotations

from typing import Any


NUTRIENTS = ("nitrogen", "phosphorus", "potassium", "organic_carbon")


def _nutrient_observation(name: str, status: str) -> dict[str, Any]:
    label = name.replace("_", " ").title()
    if status == "unknown":
        text = (
            f"No laboratory category was supplied for {label.lower()}. "
            "Use the category and interpretation from the soil laboratory report; "
            "do not infer it from an aerial image."
        )
    elif status == "low":
        if name == "organic_carbon":
            text = (
                "The laboratory category supplied for organic carbon is Low. Organic carbon "
                "is a soil-health indicator; review locally suitable organic-matter management "
                "with an agronomist. This prototype does not calculate amendment rates."
            )
        else:
            text = (
                f"The laboratory category supplied for {label.lower()} is Low. "
                "Review the laboratory's interpretation and region-specific agronomic guidance. "
                "This prototype does not calculate a nutrient dose."
            )
    elif status == "medium":
        text = (
            f"The laboratory category supplied for {label.lower()} is Medium. "
            "Follow the locally calibrated soil-test recommendation; this screen does not "
            "calculate a dose."
        )
    else:
        if name == "organic_carbon":
            text = (
                "The laboratory category supplied for organic carbon is High. Interpret this "
                "result using the soil laboratory's method and local soil context; no amendment "
                "rate or additional application is inferred by this screen."
            )
        else:
            text = (
                f"The laboratory category supplied for {label.lower()} is High. "
                f"Avoid adding more {label.lower()} solely from this screen; confirm the "
                "lab interpretation and local guidance."
            )
    return {
        "parameter": label,
        "value": status,
        "unit": "soil-lab category",
        "interpretation": text,
        "source": "User-entered laboratory category; not independently verified",
    }


def _interpret_ph(ph: float | None) -> dict[str, Any]:
    if ph is None:
        return {
            "parameter": "pH",
            "value": None,
            "unit": "pH units",
            "classification": "not_provided",
            "interpretation": "Enter the pH from a soil-test report to receive a rough screening note.",
        }
    if ph < 5.5:
        category = "low_pH_flag"
        text = (
            "This pH is strongly acidic as a general screening flag. Confirm sampling and "
            "the lab's method, then seek locally calibrated advice. Do not calculate a lime "
            "rate from this screen."
        )
    elif ph < 6.0:
        category = "below_common_maize_reference"
        text = (
            "This pH is below a commonly cited maize preference range. Soil texture, "
            "exchangeable acidity, cultivar, and local conditions matter; use a local lab "
            "interpretation before choosing an amendment."
        )
    elif ph <= 7.2:
        category = "within_common_maize_reference"
        text = (
            "This falls within a commonly cited maize pH preference range (about 6.0–7.2), "
            "but it is only a broad reference, not a fertility diagnosis."
        )
    elif ph <= 8.5:
        category = "above_common_preference_context_dependent"
        text = (
            "This is above the commonly cited maize pH preference range. Some calcareous or "
            "irrigated soils may still support maize at higher pH; confirm local soil and "
            "nutrient availability interpretations."
        )
    else:
        category = "high_pH_flag"
        text = (
            "This is a high-pH screening flag. Ask a soil laboratory or local agronomist to "
            "interpret nutrient availability and suitable management for this soil."
        )
    return {
        "parameter": "pH",
        "value": float(ph),
        "unit": "pH units",
        "classification": category,
        "interpretation": text,
    }


def _interpret_ec(value: float | None, method: str) -> dict[str, Any]:
    if value is None:
        return {
            "parameter": "Electrical conductivity (EC)",
            "value": None,
            "unit": "dS/m",
            "classification": "not_provided",
            "interpretation": "EC was not supplied. Enter the value and exact method from the laboratory report if available.",
        }
    if method == "saturation_paste_extract":
        # USDA NRCS soil descriptions classify salinity using saturated-paste extract ECe.
        if value < 2:
            category = "nonsaline_reference_class"
            text = "For saturated-paste extract ECe, this is in the nonsaline reference class (<2 dS/m). Crop response still varies."
        elif value < 4:
            category = "very_slightly_saline_reference_class"
            text = "For saturated-paste extract ECe, this is in the very slightly saline reference class (2 to <4 dS/m). Crop sensitivity varies."
        elif value < 8:
            category = "slightly_saline_reference_class"
            text = "For saturated-paste extract ECe, this is in the slightly saline reference class (4 to <8 dS/m). Seek crop- and region-specific advice."
        elif value < 16:
            category = "moderately_saline_reference_class"
            text = "For saturated-paste extract ECe, this is in the moderately saline reference class (8 to <16 dS/m). Seek qualified agronomic advice."
        else:
            category = "strongly_saline_reference_class"
            text = "For saturated-paste extract ECe, this is in the strongly saline reference class (≥16 dS/m). Confirm the result with the laboratory and seek advice."
        return {
            "parameter": "Electrical conductivity (EC)",
            "value": float(value),
            "unit": "dS/m",
            "method": method,
            "classification": category,
            "interpretation": text,
        }
    return {
        "parameter": "Electrical conductivity (EC)",
        "value": float(value),
        "unit": "dS/m",
        "method": method,
        "classification": "method_specific_interpretation_required",
        "interpretation": (
            "EC was provided, but it was not measured using a saturated-paste extract. "
            "Values from soil:water ratios and field probes are not directly comparable to ECe; "
            "use the laboratory or instrument's method-specific interpretation."
        ),
    }


def analyze_soil_sample(payload: dict[str, Any]) -> dict[str, Any]:
    """Create transparent, non-diagnostic screening notes from soil-test inputs."""
    observations = [
        _interpret_ph(payload.get("ph")),
        _interpret_ec(payload.get("ec_dsm"), payload.get("ec_method", "unknown")),
    ]
    for nutrient in NUTRIENTS:
        observations.append(
            _nutrient_observation(nutrient, payload.get(f"{nutrient}_status", "unknown"))
        )

    missing = []
    if payload.get("ph") is None:
        missing.append("pH")
    if payload.get("ec_dsm") is None:
        missing.append("electrical conductivity (EC)")
    for nutrient in NUTRIENTS:
        if payload.get(f"{nutrient}_status", "unknown") == "unknown":
            missing.append(nutrient.replace("_", " ").title() + " laboratory category")

    if len(missing) == len(observations):
        summary = (
            "Insufficient soil-test information for interpretation. Enter measured values and/or "
            "laboratory categories; do not infer soil fertility from an aerial field image."
        )
    else:
        summary = (
            "Screening report generated from the values and laboratory categories supplied. "
            "This is not a validated fertility score, fertilizer rate, or complete soil diagnosis. "
            "Interpret results using the laboratory method, soil type, crop, and local recommendations."
        )

    return {
        "module": "soil-fertility-screening",
        "mode": "rule_based_screening",
        "sample_id": payload.get("sample_id") or None,
        "crop": payload.get("crop", "maize"),
        "observations": observations,
        "missing_fields": missing,
        "summary": summary,
        "notes": payload.get("notes") or None,
        "limitations": [
            "This module is rule-based; no trained soil-fertility model or soil dataset is connected.",
            "The report depends on the values and categories entered by the user and does not independently verify laboratory results.",
            "Nutrient status categories are taken as entered; this module does not map raw N, P or K concentrations to categories because laboratory extraction methods and units vary.",
            "The pH interpretation is a broad maize reference, not a universal target. Local soil conditions and crop management can change interpretation.",
            "EC salinity classes are shown only when the selected method is saturated-paste extract ECe; other EC methods are not directly comparable.",
            "No fertilizer, lime, gypsum, or other amendment rates are calculated.",
        ],
        "references": [
            {
                "title": "Maize cultivation and soil pH context",
                "url": "https://icl-growingsolutions.com/en-in/agriculture/crops/maize/",
            },
            {
                "title": "USDA NRCS Field Book for Describing and Sampling Soils, Version 4.0",
                "url": "https://www.nrcs.usda.gov/sites/default/files/2025-04/Field-Book-for-Describing-and-Sampling-Soils-v4.pdf",
            },
        ],
    }
