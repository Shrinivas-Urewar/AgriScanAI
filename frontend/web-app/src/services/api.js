const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
import { authHeaders } from "./authApi.js";

async function readError(response) {
  try {
    const body = await response.json();
    return body.detail || body.message || JSON.stringify(body);
  } catch {
    return `Request failed with HTTP ${response.status}`;
  }
}

export async function parseResponse(response) {
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function checkApiHealth() {
  const response = await fetch(`${API_BASE_URL}/health`);
  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export async function analyzeCropGap(file) {
  const formData = new FormData();
  formData.append("file", file);

  const response = await fetch(`${API_BASE_URL}/api/crop-gap/analyze`, {
    method: "POST",
    body: formData, headers: authHeaders(),
  });

  if (!response.ok) throw new Error(await readError(response));
  return response.json();
}

export function resultUrl(path) {
  if (!path) return "";
  if (/^https?:\/\//i.test(path)) return path;
  return `${API_BASE_URL}${path.startsWith("/") ? "" : "/"}${path}`;
}

export async function importColabReport(files) {
  return parseResponse(await fetch(`${API_BASE_URL}/api/crop-gap/import-colab`, {
    method: "POST",
    headers: authHeaders(),
    body: files,
  }));
}

export async function getAnalysisHistory({ limit = 50, offset = 0 } = {}) {
  const response = await fetch(`${API_BASE_URL}/api/history?limit=${limit}&offset=${offset}`, { headers: authHeaders() });
  if (!response.ok) {
    let message = `History request failed (${response.status})`;
    try { const body = await response.json(); message = body.detail || message; } catch {}
    throw new Error(message);
  }
  return response.json();
}

export async function getAnalysisHistoryDetail(jobId) {
  const response = await fetch(`${API_BASE_URL}/api/history/${encodeURIComponent(jobId)}`, { headers: authHeaders() });
  if (!response.ok) {
    let message = `History detail request failed (${response.status})`;
    try { const body = await response.json(); message = body.detail || message; } catch {}
    throw new Error(message);
  }
  return response.json();
}

export { API_BASE_URL };

export async function downloadAnalysisReport(jobId) {
  const response = await fetch(`${API_BASE_URL}/api/history/${encodeURIComponent(jobId)}/download`, { headers: authHeaders() });
  if (!response.ok) throw new Error(await readError(response));
  const url = URL.createObjectURL(await response.blob());
  const link = document.createElement("a");
  link.href = url;
  link.download = `AgriScanAI_report_${jobId}.zip`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
