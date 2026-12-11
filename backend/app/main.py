from __future__ import annotations
from fastapi.middleware.cors import CORSMiddleware
import json
import numpy as np
import uuid
from datetime import datetime, timezone
from pathlib import Path
import io
import zipfile
from fastapi.responses import StreamingResponse
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.staticfiles import StaticFiles
from PIL import Image, ImageDraw, UnidentifiedImageError
from backend.app.services.history_store import (
    initialize_history_db, save_analysis, list_analyses, get_analysis, count_analyses,
)
from backend.app.routes.disease_routes import router as disease_router
from backend.app.routes.fertilizer_routes import router as fertilizer_router
from backend.app.routes.soil_routes import router as soil_router
from backend.app.routes.field_routes import router as field_router
from backend.app.routes.fertilizer_ml_routes import (
    router as fertilizer_ml_router,
)
from backend.app.routes.chat_routes import router as chat_router
from backend.app.routes.auth_routes import router as auth_router
from backend.app.routes.auth_routes import current_farmer
from fastapi import Depends

PROJECT_ROOT = Path(__file__).resolve().parents[2]
UPLOAD_DIR = PROJECT_ROOT / "storage" / "uploads"
OUTPUT_DIR = PROJECT_ROOT / "storage" / "crop_gap_results"
MODEL_PATH = PROJECT_ROOT / "ai" / "crop_gap" / "models" / "best.pt"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
initialize_history_db()

app = FastAPI(
    title="AgriScanAI API",
    version="0.1.0",
    description="Prototype API for maize plant detection and crop-gap candidate analysis.",
)
app.include_router(fertilizer_router)
app.include_router(field_router)
app.include_router(soil_router)
app.include_router(fertilizer_ml_router)
app.include_router(disease_router)
app.include_router(chat_router)
app.include_router(auth_router)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.mount("/results", StaticFiles(directory=str(OUTPUT_DIR)), name="results")

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png"}
MAX_UPLOAD_BYTES = 30 * 1024 * 1024


@app.get("/")
def root():
    return {
        "name": "AgriScanAI API",
        "status": "running",
        "docs": "/docs",
        "model_path": str(MODEL_PATH),
        "model_exists": MODEL_PATH.is_file(),
    }


@app.get("/health")
def health():
    return {"status": "ok", "model_exists": MODEL_PATH.is_file()}

@app.get("/api/history")
def api_history(limit: int = 50, offset: int = 0, farmer: dict = Depends(current_farmer)):
    limit = min(max(limit, 1), 100)
    offset = max(offset, 0)
    return {
        "items": list_analyses(farmer["id"], limit=limit, offset=offset),
        "total": count_analyses(farmer["id"]),
        "limit": limit,
        "offset": offset,
    }


@app.get("/api/history/{job_id}")
def api_history_detail(job_id: str, farmer: dict = Depends(current_farmer)):
    result = get_analysis(job_id, farmer["id"])
    if result is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    return result

@app.get("/api/history/{job_id}/download")
def download_analysis_report(job_id: str, farmer: dict = Depends(current_farmer)):
    if get_analysis(job_id, farmer["id"]) is None:
        raise HTTPException(status_code=404, detail="Analysis not found.")
    # Job IDs are generated as 12-character hexadecimal strings.
    if (
        len(job_id) != 12
        or any(c not in "0123456789abcdef" for c in job_id)
    ):
        raise HTTPException(status_code=400, detail="Invalid job ID.")

    job_dir = OUTPUT_DIR / job_id

    if not job_dir.is_dir():
        raise HTTPException(
            status_code=404,
            detail="Analysis report not found."
        )

    expected_files = [
        "annotated.jpg",
        "plants.csv",
        "rows.csv",
        "candidate_gaps.csv",
        "report.json",
    ]

    existing_files = [
        job_dir / name
        for name in expected_files
        if (job_dir / name).is_file()
    ]

    if not existing_files:
        raise HTTPException(
            status_code=404,
            detail="No report files are available."
        )

    buffer = io.BytesIO()

    with zipfile.ZipFile(
        buffer, mode="w", compression=zipfile.ZIP_DEFLATED
    ) as archive:
        for path in existing_files:
            archive.write(path, arcname=path.name)

    buffer.seek(0)

    return StreamingResponse(
        buffer,
        media_type="application/zip",
        headers={
            "Content-Disposition":
                f'attachment; filename="AgriScanAI_report_{job_id}.zip"'
        },
    )

@app.post("/api/crop-gap/import-colab")
async def import_colab(plants: UploadFile = File(...), gaps: UploadFile = File(...), farmer: dict = Depends(current_farmer)):
    async def read_csv(upload, required):
        content = await upload.read(MAX_UPLOAD_BYTES + 1)
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(413, "CSV exceeds 30 MB.")
        table = pd.read_csv(
            io.BytesIO(content), dtype={"row_id": "string", "plant_id": "string"},
            float_precision="round_trip", index_col=False,
        )
        missing = set(required) - set(table)
        if missing:
            raise ValueError("Missing columns: " + ", ".join(sorted(missing)))
        return table[required].copy()

    try:
        points = await read_csv(plants, ["plant_id", "x_center", "y_center", "confidence", "row_id"])
        candidates = await read_csv(gaps, ["row_id", "candidate_x_px", "candidate_y_px"])
        for table, columns in [(points, ["x_center", "y_center", "confidence"]), (candidates, ["candidate_x_px", "candidate_y_px"])]:
            for column in columns:
                table[column] = pd.to_numeric(table[column])
                if not np.isfinite(table[column]).all():
                    raise ValueError(f"{column} must contain finite numbers.")
        if points.plant_id.isna().any() or points.plant_id.duplicated().any() or not points.confidence.between(0, 1).all():
            raise ValueError("Use unique plant IDs and confidence values between 0 and 1.")
        for table in (points, candidates):
            table["row_id"] = table.row_id.str.strip().replace({"": pd.NA, "-1": pd.NA, "-1.0": pd.NA})
        points["row_id"] = points.row_id.str.replace(r"^(\d+)\.0+$", r"\1", regex=True)
        candidates["row_id"] = candidates.row_id.str.replace(r"^(\d+)\.0+$", r"\1", regex=True)
        assigned = points.dropna(subset=["row_id"])
        if not candidates.row_id.isin(assigned.row_id).all():
            raise ValueError("Each candidate row_id must match an assigned plant row.")
    except (ValueError, UnicodeError, pd.errors.ParserError) as exc:
        raise HTTPException(422, str(exc)) from exc
    finally:
        await plants.close()
        await gaps.close()

    candidates["validation_status"] = "preliminary"
    candidates["review_status"] = "Preliminary Colab candidate"
    rows = [{"row_id": row, "detected_plants": len(group), "candidate_intervals": int((candidates.row_id == row).sum()), "status": "Colab assignment"} for row, group in assigned.groupby("row_id")]
    job = uuid.uuid4().hex[:12]
    directory = OUTPUT_DIR / job
    directory.mkdir()
    reports = {key: f"/results/{job}/{name}" for key, name in [("plants_csv","plants.csv"), ("rows_csv","rows.csv"), ("candidate_gaps_csv","candidate_gaps.csv"), ("json","report.json")]}
    result = {
        "job_id": job,
        "input_filename": plants.filename or "Colab detections",
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "plant_summary": {
            "plant_count": len(points),
            "mean_confidence": float(points.confidence.mean()) if len(points) else None,
        },
        "row_summary": rows,
        "candidate_gaps": candidates.to_dict(orient="records"),
        "analysis_metadata": {
            "method": "colab_import",
            "validation_status": "preliminary",
            "assigned_detection_count": len(assigned),
            "unassigned_detection_count": len(points) - len(assigned),
        },
        "warnings": ["Imported candidate coordinates require visual validation."],
        "reports": reports,
    }
    try:
        points.to_csv(directory / "plants.csv", index=False)
        pd.DataFrame(rows, columns=["row_id","detected_plants","candidate_intervals","status"]).to_csv(directory / "rows.csv", index=False)
        candidates.to_csv(directory / "candidate_gaps.csv", index=False)
        (directory / "report.json").write_text(json.dumps(result), encoding="utf-8")
        return save_analysis(result, farmer["id"])
    except Exception:
        for name in ("plants.csv", "rows.csv", "candidate_gaps.csv", "report.json"):
            (directory / name).unlink(missing_ok=True)
        directory.rmdir()
        raise

@app.post("/api/crop-gap/analyze")
async def analyze_crop_gap(file: UploadFile = File(...), farmer: dict = Depends(current_farmer)):
    if not MODEL_PATH.is_file():
        raise HTTPException(
            status_code=500,
            detail=f"Model checkpoint not found: {MODEL_PATH}",
        )

    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(status_code=400, detail="Upload a JPG, JPEG, or PNG image.")

    job_id = uuid.uuid4().hex[:12]
    input_path = UPLOAD_DIR / f"{job_id}{suffix}"
    job_dir = OUTPUT_DIR / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    try:
        content = await file.read(MAX_UPLOAD_BYTES + 1)
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Maximum upload size is 30 MB.")

        input_path.write_bytes(content)

        try:
            with Image.open(input_path, formats=("JPEG", "PNG")) as check:
                check.verify()
        except (UnidentifiedImageError, OSError, ModuleNotFoundError):
            raise HTTPException(status_code=400, detail="File is not a valid image.")

        # Imports are deferred so the API health route can start even if model
        # dependencies are being debugged.
        from ai.crop_gap.inference.detect import detect_plants
        from ai.crop_gap.inference.count import count_plants
        from ai.crop_gap.inference.gap_analysis import analyze_gaps
        from ai.crop_gap.inference.severity import add_review_priority

        detections = detect_plants(
            input_path,
            model_path=MODEL_PATH,
            confidence=0.40,
            tile_size=640,
            overlap=0.20,
        )
        gap_result = analyze_gaps(detections)
        gap_result["gaps"] = add_review_priority(gap_result["gaps"])
        count_result = count_plants(detections)

        image = detections["image"].copy()
        draw = ImageDraw.Draw(image)
        for box in detections["boxes"]:
            draw.rectangle(tuple(map(float, box)), outline="blue", width=3)

        for gap in gap_result["gaps"]:
            x1, y1 = gap["left_x_px"], gap["left_y_px"]
            x2, y2 = gap["right_x_px"], gap["right_y_px"]
            if gap["review_status"].startswith("UNCERTAIN"):
                color = "orange"
            else:
                color = "red"
            draw.line([(x1, y1), (x2, y2)], fill=color, width=4)

        annotated_name = "annotated.jpg"
        image.save(job_dir / annotated_name, quality=92)

        plants_df = pd.DataFrame([
            {
                "plant_id": i + 1,
                "center_x_px": float(center[0]),
                "center_y_px": float(center[1]),
                "confidence": float(detections["scores"][i]),
                "row_id": gap_result["row_assignments"][i],
            }
            for i, center in enumerate(detections["centers"])
        ], columns=["plant_id", "center_x_px", "center_y_px", "confidence", "row_id"])
        plants_df.to_csv(job_dir / "plants.csv", index=False)
        pd.DataFrame(gap_result["rows"], columns=["row_id", "detected_plants", "row_slope", "typical_spacing_px", "candidate_intervals", "uncertain_long_intervals", "status"]).to_csv(job_dir / "rows.csv", index=False)
        pd.DataFrame(gap_result["gaps"], columns=["row_id", "left_x_px", "left_y_px", "right_x_px", "right_y_px", "gap_distance_px", "typical_spacing_px", "distance_ratio", "estimated_missing_positions", "validation_status", "candidate_x_px", "candidate_y_px", "review_status", "review_priority", "severity"]).to_csv(job_dir / "candidate_gaps.csv", index=False)

        response = {
            "job_id": job_id,
            "input_filename": file.filename,
            "image_dimensions": {
                "width": detections["width"],
                "height": detections["height"],
            },
            "plant_summary": count_result,
            "row_summary": gap_result["rows"],
            "candidate_gaps": gap_result["gaps"],
            "warnings": gap_result["warnings"],
            "analysis_metadata": gap_result["analysis_metadata"],
            "annotated_image_url": f"/results/{job_id}/{annotated_name}",
            "reports": {
                "plants_csv": f"/results/{job_id}/plants.csv",
                "rows_csv": f"/results/{job_id}/rows.csv",
                "candidate_gaps_csv": f"/results/{job_id}/candidate_gaps.csv",
            },
        }
        (job_dir / "report.json").write_text(
            json.dumps(response, indent=2), encoding="utf-8"
        )
        response["reports"]["json"] = f"/results/{job_id}/report.json"
        response = save_analysis(response, farmer["id"])
        (job_dir / "report.json").write_text(
        json.dumps(response, indent=2), encoding="utf-8"
        )
        return response
        

    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {exc}") from exc
    finally:
        await file.close()
