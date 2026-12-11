const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export async function recommendFertilizer(payload) {
  const response = await fetch(`${API_BASE_URL}/api/fertilizer/recommend`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });

  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const body = await response.json();
      message = body.detail || message;
    } catch {
      // Leave HTTP status message in place.
    }
    throw new Error(message);
  }
  return response.json();
}

export async function checkFertilizerApi() {
  const response = await fetch(`${API_BASE_URL}/api/fertilizer/health`);
  if (!response.ok) throw new Error(`Health check failed (${response.status})`);
  return response.json();
}
