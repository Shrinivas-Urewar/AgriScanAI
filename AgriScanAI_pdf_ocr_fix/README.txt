AgriScanAI PDF OCR fix

Purpose
Fixes the error: "pdf.destroy is not a function" in
frontend/web-app/src/components/SoilReportImporter.jsx.

How to use
1. Extract this ZIP into the AgriScanAI project root (the folder containing backend, frontend, and ai).
2. Open PowerShell in that project root.
3. Run:
   powershell -ExecutionPolicy Bypass -File .\fix_soil_report_pdf.ps1
4. The script creates a timestamped backup of SoilReportImporter.jsx before changing anything.
5. Restart Vite with npm run dev from frontend/web-app and retry the PDF upload.

The patch keeps your existing OCR parsing logic. It stores the PDF.js loading task and calls loadingTask.destroy() in a finally block, including if PDF parsing/OCR raises an error.
