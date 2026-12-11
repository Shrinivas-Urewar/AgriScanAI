const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

async function parseResponse(response) {
  if (!response.ok) {
    let message = `Request failed with HTTP ${response.status}`;
    try {
      const body = await response.json();
      if (body.detail) message = body.detail;
    } catch { /* use status message */ }
    throw new Error(message);
  }
  return response.json();
}

export async function checkDiseaseApi() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/disease/health`));
}

export async function predictDisease(file) {
  const formData = new FormData();
  formData.append("file", file);
  return parseResponse(await fetch(`${API_BASE_URL}/api/disease/predict`, {
    method: "POST",
    body: formData,
  }));
}
