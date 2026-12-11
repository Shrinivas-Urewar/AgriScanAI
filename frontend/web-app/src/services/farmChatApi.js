const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";
import { authHeaders } from "./authApi.js";

async function parseResponse(response) {
  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const body = await response.json();
      if (body.detail) message = body.detail;
    } catch {}
    throw new Error(message);
  }
  return response.json();
}

function compactReport(module, title, reportId, payload, createdAt) {
  // Keep only report outputs useful to the farm assistant; never send image bytes.
  const data = payload && typeof payload === "object" ? payload : { value: payload };
  let safePayload = data;

  if (module === "crop_gap") {
    safePayload = {
      job_id: data.job_id,
      input_filename: data.input_filename,
      image_dimensions: data.image_dimensions,
      plant_summary: data.plant_summary,
      row_summary: data.row_summary,
      candidate_gaps: Array.isArray(data.candidate_gaps) ? data.candidate_gaps.slice(0, 60) : [],
      reports: data.reports,
      note: data.note,
      limitations: data.limitations,
    };
  } else if (module === "disease") {
    safePayload = {
      job_id: data.job_id,
      input_filename: data.input_filename,
      image_dimensions: data.image_dimensions,
      predicted_class: data.predicted_class,
      confidence: data.confidence,
      top_predictions: data.top_predictions,
      note: data.note,
    };
  } else if (module === "fertilizer") {
    safePayload = {
      module: data.module,
      mode: data.mode,
      input_summary: data.input_summary,
      f1_predicted_labels_at_threshold: data.f1_predicted_labels_at_threshold,
      f2_predicted_labels_at_threshold: data.f2_predicted_labels_at_threshold,
      f1_top_associations: data.f1_top_associations,
      f2_top_associations: data.f2_top_associations,
      metrics: data.metrics,
      overall_guidance: data.overall_guidance,
      nutrient_guidance: data.nutrient_guidance,
      limitations: data.limitations,
    };
  } else if (module === "soil") {
    safePayload = {
      report_id: data.report_id,
      sample_name: data.sample_name,
      sample_id: data.sample_id,
      crop: data.crop,
      results: data.results,
      measurements: data.measurements,
      interpretations: data.interpretations,
      overall_interpretation: data.overall_interpretation,
      limitations: data.limitations,
    };
  }

  return {
    module,
    title: String(title || `${module} report`).slice(0, 180),
    report_id: String(reportId || data.job_id || data.report_id || `${Date.now()}`),
    created_at: createdAt || data.created_at || new Date().toISOString(),
    payload: safePayload,
  };
}

export async function registerSystemReport({ module, title, reportId, payload, createdAt }) {
  try {
    const body = compactReport(module, title, reportId, payload, createdAt);
    return await parseResponse(await fetch(`${API_BASE_URL}/api/chat/reports`, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...authHeaders() },
      body: JSON.stringify(body),
    }));
  } catch (error) {
    // Report storage must not turn a successful analysis into a failed analysis.
    console.warn("AgriScanAI report registration failed:", error.message);
    return { saved: false, error: error.message };
  }
}

export async function getFarmChatHealth() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/chat/health`, { headers: authHeaders() }));
}

export async function getFarmChatReports() {
  return parseResponse(await fetch(`${API_BASE_URL}/api/chat/reports`, { headers: authHeaders() }));
}

export async function askFarmAssistant(message, history = []) {
  return parseResponse(await fetch(`${API_BASE_URL}/api/chat/ask`, {
    method: "POST",
    headers: { "Content-Type": "application/json", ...authHeaders() },
    body: JSON.stringify({ message, history: history.slice(-10) }),
  }));
}
