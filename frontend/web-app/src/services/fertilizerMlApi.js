const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function parseResponse(response) {
  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try { const body = await response.json(); if (body.detail) message = body.detail; } catch {}
    throw new Error(message);
  }
  return response.json();
}

export async function checkFertilizerMlHealth() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/fertilizer-ml/health`));
}

export async function predictFertilizerMl(payload) {
  return parseResponse(await fetch(`${API_BASE_URL}/api/fertilizer-ml/predict`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }));
}
