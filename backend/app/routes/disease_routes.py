from __future__ import annotations

import io
import uuid
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from PIL import Image, UnidentifiedImageError

from ai.disease.inference.predict import classify_leaf

PROJECT_ROOT = Path(__file__).resolve().parents[3]
MODEL_PATH = PROJECT_ROOT / "ai" / "disease" / "models" / "best.pt"
UPLOAD_DIR = PROJECT_ROOT / "storage" / "disease_uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
MAX_UPLOAD_BYTES = 15 * 1024 * 1024
router = APIRouter(prefix="/api/disease", tags=["Disease Prediction"])


@router.get("/health")
def disease_health():
    exists = MODEL_PATH.is_file() and MODEL_PATH.stat().st_size > 0
    return {
        "module": "disease-classification",
        "status": "ready" if exists else "model_missing",
        "model_exists": exists,
        "classes": ["Blight", "Common_Rust", "Gray_Leaf_Spot", "Healthy"],
        "input_type": "close-up maize leaf photograph",
    }


@router.post("/predict")
async def predict_disease(file: UploadFile = File(...)):
    original_name = Path(file.filename or "leaf_image.jpg").name
    suffix = Path(original_name).suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        await file.close()
        raise HTTPException(status_code=400, detail="Upload a JPG, PNG, or WEBP leaf image.")

    content = await file.read()
    await file.close()
    if not content:
        raise HTTPException(status_code=400, detail="The uploaded image is empty.")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Maximum upload size is 15 MB.")

    try:
        with Image.open(io.BytesIO(content)) as img:
            img.verify()
        with Image.open(io.BytesIO(content)) as img:
            width, height = img.size
    except (UnidentifiedImageError, OSError, ValueError) as exc:
        raise HTTPException(status_code=400, detail="Uploaded file is not a valid image.") from exc

    if not MODEL_PATH.is_file() or MODEL_PATH.stat().st_size == 0:
        raise HTTPException(status_code=500, detail=f"Disease model missing or empty: {MODEL_PATH}")

    job_id = uuid.uuid4().hex[:12]
    stored_path = UPLOAD_DIR / f"{job_id}{suffix}"
    stored_path.write_bytes(content)
    try:
        prediction = classify_leaf(stored_path, model_path=MODEL_PATH, top_k=4)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Disease prediction failed: {exc}") from exc

    return {
        "job_id": job_id,
        "input_filename": original_name,
        "image_dimensions": {"width": width, "height": height},
        **prediction,
    }
