from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, HTTPException, Depends
from backend.app.routes.auth_routes import current_farmer
from pydantic import BaseModel, Field

from backend.app.services.field_store import (
    count_field_records,
    get_field_record,
    initialize_field_db,
    list_field_records,
    save_field_record,
)
from backend.app.services.history_store import get_analysis, list_analyses

router = APIRouter(prefix="/api/field", tags=["Field Analysis"])
initialize_field_db()


class FieldRecordRequest(BaseModel):
    field_name: str = Field(min_length=1, max_length=120)
    crop: Literal["maize"] = "maize"
    location: str | None = Field(default=None, max_length=200)
    area_ha: float | None = Field(default=None, gt=0, le=100000)
    crop_stage: Literal[
        "unknown", "pre_planting", "early_vegetative", "rapid_growth",
        "flowering", "grain_filling", "maturity"
    ] = "unknown"
    sample_date: date | None = None
    notes: str | None = Field(default=None, max_length=1500)
    crop_gap_job_id: str | None = Field(default=None, max_length=32)


@router.get("/health")
def field_health():
    return {
        "module": "field-analysis",
        "status": "ready",
        "storage": "sqlite",
        "supported_crop": "maize",
        "note": "Field records can link to saved crop-gap runs; this is not a composite agronomic health score.",
    }


@router.get("/crop-gap-runs")
def field_crop_gap_runs(limit: int = 50, offset: int = 0, farmer: dict = Depends(current_farmer)):
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    items = list_analyses(farmer["id"], limit=limit, offset=offset)
    return {"items": items, "total": len(items), "limit": limit, "offset": offset}


@router.get("/records")
def field_records(limit: int = 50, offset: int = 0):
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return {
        "items": list_field_records(limit=limit, offset=offset),
        "total": count_field_records(),
        "limit": limit,
        "offset": offset,
    }


@router.get("/records/{record_id}")
def field_record_detail(record_id: str):
    item = get_field_record(record_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Field record not found.")
    return item


@router.post("/records")
def create_field_record(request: FieldRecordRequest, farmer: dict = Depends(current_farmer)):
    field_name = request.field_name.strip()
    if not field_name:
        raise HTTPException(status_code=422, detail="Field name cannot be blank.")

    crop_analysis = None
    if request.crop_gap_job_id:
        crop_analysis = get_analysis(request.crop_gap_job_id, farmer["id"])
        if crop_analysis is None:
            raise HTTPException(status_code=404, detail="Selected crop-gap analysis was not found in saved history.")

    record = {
        "record_id": uuid4().hex[:12],
        "field_name": field_name,
        "crop": request.crop,
        "location": request.location.strip() if request.location and request.location.strip() else None,
        "area_ha": request.area_ha,
        "crop_stage": request.crop_stage,
        "sample_date": request.sample_date.isoformat() if request.sample_date else None,
        "notes": request.notes.strip() if request.notes and request.notes.strip() else None,
        "crop_gap_job_id": request.crop_gap_job_id,
        "crop_gap_summary": None,
        "interpretation_note": (
            "Field metadata saved. Crop-gap values below, if present, are model detections and heuristic candidates, "
            "not confirmed crop loss or a complete agronomic assessment."
        ),
    }
    if crop_analysis:
        summary = crop_analysis.get("plant_summary") or {}
        rows = crop_analysis.get("row_summary") or []
        gaps = crop_analysis.get("candidate_gaps") or []
        record["crop_gap_summary"] = {
            "job_id": crop_analysis.get("job_id"),
            "input_filename": crop_analysis.get("input_filename"),
            "plant_count": summary.get("plant_count"),
            "mean_confidence": summary.get("mean_confidence"),
            "row_count": len(rows),
            "analysis_metadata": crop_analysis.get("analysis_metadata", {}),
            "candidate_interval_count": len(gaps),
            "annotated_image_url": crop_analysis.get("annotated_image_url"),
            "reports": crop_analysis.get("reports", {}),
        }

    return save_field_record(record)
