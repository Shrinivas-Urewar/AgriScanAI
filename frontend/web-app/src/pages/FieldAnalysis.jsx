import { useCallback, useEffect, useState } from "react";
import { checkFieldApi, createFieldRecord, getFieldCropGapRuns, getFieldRecords } from "../services/fieldApi.js";
import { resultUrl } from "../services/api.js";
import "./FieldAnalysis.css";

const stages = [
  ["unknown", "Not specified"],
  ["pre_planting", "Pre-planting"],
  ["early_vegetative", "Early vegetative"],
  ["rapid_growth", "Rapid vegetative growth"],
  ["flowering", "Flowering"],
  ["grain_filling", "Grain filling"],
  ["maturity", "Maturity"],
];

function dateLabel(value) {
  if (!value) return "Date not supplied";
  const parsed = new Date(value);
  return Number.isNaN(parsed.getTime()) ? value : parsed.toLocaleString();
}

export default function FieldAnalysis() {
  const [status, setStatus] = useState("checking");
  const [runs, setRuns] = useState([]);
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [form, setForm] = useState({
    field_name: "",
    crop: "maize",
    location: "",
    area_ha: "",
    crop_stage: "unknown",
    sample_date: new Date().toISOString().slice(0, 10),
    notes: "",
    crop_gap_job_id: "",
  });

  const refresh = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const [health, runData, recordData] = await Promise.all([
        checkFieldApi(), getFieldCropGapRuns(), getFieldRecords(),
      ]);
      setStatus(health.status || "ready");
      setRuns(runData.items || []);
      setRecords(recordData.items || []);
    } catch (err) {
      setStatus("offline");
      setError(err.message || "Could not load field analysis data.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  function update(event) {
    const { name, value } = event.target;
    setForm((previous) => ({ ...previous, [name]: value }));
    setSuccess("");
  }

  async function submit(event) {
    event.preventDefault();
    setSaving(true);
    setError("");
    setSuccess("");
    try {
      const payload = {
        ...form,
        field_name: form.field_name.trim(),
        location: form.location.trim() || null,
        area_ha: form.area_ha === "" ? null : Number(form.area_ha),
        sample_date: form.sample_date || null,
        notes: form.notes.trim() || null,
        crop_gap_job_id: form.crop_gap_job_id || null,
      };
      const saved = await createFieldRecord(payload);
      setSelectedRecord(saved);
      setSuccess(`Field record saved: ${saved.field_name} (${saved.record_id}).`);
      setForm((previous) => ({ ...previous, field_name: "", location: "", area_ha: "", notes: "" }));
      await refresh();
      setSelectedRecord(saved);
    } catch (err) {
      setError(err.message || "Could not save field record.");
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="field-analysis-page">
      <section className="field-analysis-heading">
        <div>
          <div className="section-kicker">FIELD MANAGEMENT</div>
          <h1>Field analysis</h1>
          <p>Create a field record and optionally attach a saved crop-gap analysis.</p>
        </div>
        <div className={`field-api-status ${status === "ready" ? "online" : "offline"}`}><span /> API {status}</div>
      </section>

      <div className="field-info-banner">
        <span className="field-info-icon">⌖</span>
        <div>
          <strong>Field record and analysis traceability</strong>
          <p>Records keep field metadata and a link to an earlier analysis. This page does not calculate a combined field-health score, GPS boundary, yield, or confirmed crop-loss estimate.</p>
        </div>
      </div>

      <div className="field-analysis-grid">
        <section className="panel">
          <div className="panel-heading">
            <div><h2>Create field record</h2><p>Enter the information you actually know.</p></div>
            <span className="step-number">01</span>
          </div>
          <form onSubmit={submit}>
            <div className="field-form-row">
              <div className="field-form-control">
                <label htmlFor="field_name">Field name *</label>
                <input id="field_name" name="field_name" value={form.field_name} onChange={update} required maxLength={120} placeholder="e.g. North plot" />
              </div>
              <div className="field-form-control">
                <label htmlFor="crop">Crop</label>
                <select id="crop" name="crop" value={form.crop} onChange={update}><option value="maize">Maize</option></select>
              </div>
            </div>
            <div className="field-form-control">
              <label htmlFor="location">Location or field reference (optional)</label>
              <input id="location" name="location" value={form.location} onChange={update} maxLength={200} placeholder="Village, plot number, or internal reference" />
              <small>Free-text reference only; not GPS coordinates or a mapped boundary.</small>
            </div>
            <div className="field-form-row">
              <div className="field-form-control">
                <label htmlFor="area_ha">Area (hectares, optional)</label>
                <input id="area_ha" name="area_ha" type="number" min="0.001" max="100000" step="any" value={form.area_ha} onChange={update} placeholder="e.g. 1.5" />
              </div>
              <div className="field-form-control">
                <label htmlFor="sample_date">Observation date</label>
                <input id="sample_date" name="sample_date" type="date" value={form.sample_date} onChange={update} />
              </div>
            </div>
            <div className="field-form-control">
              <label htmlFor="crop_stage">Crop growth stage</label>
              <select id="crop_stage" name="crop_stage" value={form.crop_stage} onChange={update}>
                {stages.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
              </select>
            </div>
            <div className="field-form-control">
              <label htmlFor="crop_gap_job_id">Attach a saved crop-gap analysis (optional)</label>
              <select id="crop_gap_job_id" name="crop_gap_job_id" value={form.crop_gap_job_id} onChange={update}>
                <option value="">No analysis attached</option>
                {runs.map((run) => <option key={run.job_id} value={run.job_id}>{run.input_filename} · {run.plant_count} detections · {run.job_id}</option>)}
              </select>
            </div>
            <div className="field-form-control">
              <label htmlFor="notes">Notes (optional)</label>
              <textarea id="notes" name="notes" rows={3} value={form.notes} onChange={update} maxLength={1500} placeholder="Field observations or sampling notes" />
            </div>
            {error && <div className="error-message" role="alert">{error}</div>}
            {success && <div className="field-success" role="status">{success}</div>}
            <button className="primary-button full-width" disabled={saving || status !== "ready" || loading}>
              {saving ? "Saving field record…" : <>Save field record <span>→</span></>}
            </button>
          </form>
        </section>

        <section className="panel field-previous-panel">
          <div className="panel-heading">
            <div><h2>Recent field records</h2><p>Stored locally in the project database.</p></div>
            <button className="field-refresh" type="button" onClick={refresh} disabled={loading}>{loading ? "Loading…" : "↻ Refresh"}</button>
          </div>
          <div className="field-count-row"><span>Saved records</span><strong>{records.length}</strong></div>
          {records.length === 0 ? (
            <div className="field-empty"><div>⌖</div><strong>No field records yet</strong><p>Complete the form to create your first record.</p></div>
          ) : (
            <div className="field-record-list">
              {records.map((record) => (
                <button className={`field-record-item ${selectedRecord?.record_id === record.record_id ? "selected" : ""}`} type="button" key={record.record_id} onClick={() => setSelectedRecord(record)}>
                  <div className="field-record-icon">⌖</div>
                  <div className="field-record-text"><strong>{record.field_name}</strong><span>{record.location || "No location reference"} · {dateLabel(record.created_at)}</span><small>{record.crop_gap_summary ? `${record.crop_gap_summary.plant_count ?? "—"} plant detections · ${record.crop_gap_summary.candidate_interval_count ?? "—"} candidate intervals` : "No crop-gap run attached"}</small></div>
                  <span className="field-record-arrow">›</span>
                </button>
              ))}
            </div>
          )}

          {selectedRecord && (
            <div className="field-record-detail">
              <div className="section-kicker">SELECTED RECORD</div>
              <h3>{selectedRecord.field_name}</h3>
              <p>{selectedRecord.interpretation_note}</p>
              <dl>
                <div><dt>Record ID</dt><dd>{selectedRecord.record_id}</dd></div>
                <div><dt>Crop stage</dt><dd>{stages.find(([key]) => key === selectedRecord.crop_stage)?.[1] || selectedRecord.crop_stage}</dd></div>
                <div><dt>Area</dt><dd>{selectedRecord.area_ha == null ? "Not supplied" : `${selectedRecord.area_ha} ha`}</dd></div>
              </dl>
              {selectedRecord.crop_gap_summary?.annotated_image_url && (
                <a className="field-annotated-link" href={resultUrl(selectedRecord.crop_gap_summary.annotated_image_url)} target="_blank" rel="noreferrer">Open attached annotated image ↗</a>
              )}
            </div>
          )}
        </section>
      </div>
    </div>
  );
}
