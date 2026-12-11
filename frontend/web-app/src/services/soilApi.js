const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function readResponse(response) {
  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) message = body.detail;
    } catch {
      // Keep HTTP status message.
    }
    throw new Error(message);
  }
  return response.json();
}

export async function checkSoilApi() {
  return readResponse(await fetch(`${API_BASE_URL}/api/soil/health`));
}

export async function analyzeSoil(payload) {
  return readResponse(await fetch(`${API_BASE_URL}/api/soil/analyze`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  }));
}
