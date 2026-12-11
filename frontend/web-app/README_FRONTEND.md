# AgriScanAI React frontend files

This bundle is intended to merge into the existing `frontend/web-app` Vite + React project.

## Files included
- `src/main.jsx`
- `src/App.jsx`
- `src/styles.css`
- `src/pages/CropGap.jsx`
- `src/services/api.js`

## Apply
1. Back up your current `frontend/web-app/src` directory.
2. Copy the `src` folder from this bundle into `frontend/web-app`, merging folders and replacing only the matching files if they are empty.
3. Keep your existing `package.json` and `package-lock.json`.
4. Start the FastAPI backend from the repository root:
   `python -m uvicorn backend.app.main:app --reload`
5. In a second terminal:
   `cd frontend/web-app`
   `npm run dev`
6. Open the local Vite URL printed in the terminal.

The frontend expects the backend at `http://127.0.0.1:8000`. To change it, create `frontend/web-app/.env` with:
`VITE_API_BASE_URL=http://127.0.0.1:8000`

The non-crop-gap navigation entries are placeholders and do not yet implement disease, fertilizer, soil, field-analysis, or history features.
