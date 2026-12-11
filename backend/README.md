# AgriScanAI backend

## Start from the project root

Activate the existing virtual environment and install dependencies from the root `requirements.txt`.

```powershell
python -m uvicorn backend.app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` and use `POST /api/crop-gap/analyze` to upload a JPG/PNG.

The API expects the valid checkpoint at `ai/crop_gap/models/best.pt`.

This is a prototype. Candidate gap intervals are heuristic, not confirmed crop losses. Pixel distances are not physical distances, and current validation is limited.
