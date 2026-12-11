from __future__ import annotations
from fastapi.middleware.cors import CORSMiddleware
import json
import shutil
import uuid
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
        content = await file.read()
        if not content:
            raise HTTPException(status_code=400, detail="Uploaded file is empty.")
        if len(content) > MAX_UPLOAD_BYTES:
            raise HTTPException(status_code=413, detail="Maximum upload size is 30 MB.")

        input_path.write_bytes(content)

        try:
            with Image.open(input_path) as check:
                check.verify()
        except (UnidentifiedImageError, OSError):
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
            }
            for i, center in enumerate(detections["centers"])
        ])
        plants_df.to_csv(job_dir / "plants.csv", index=False)
        pd.DataFrame(gap_result["rows"]).to_csv(job_dir / "rows.csv", index=False)
        pd.DataFrame(gap_result["gaps"]).to_csv(job_dir / "candidate_gaps.csv", index=False)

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
