import { authHeaders } from "./authApi.js";
const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function parseResponse(response) {
  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) message = body.detail;
    } catch {}
    throw new Error(message);
  }
  return response.json();
}

export async function checkFieldApi() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/field/health`));
}

export async function getFieldCropGapRuns() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/field/crop-gap-runs?limit=100`, { headers: authHeaders() }));
}

export async function getFieldRecords() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/field/records?limit=50`));
}

export async function createFieldRecord(payload) {
  return parseResponse(await fetch(`${API_BASE_URL}/api/field/records`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify(payload),
  }));
}
