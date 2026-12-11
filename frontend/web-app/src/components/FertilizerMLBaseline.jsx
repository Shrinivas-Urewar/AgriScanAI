import { useEffect, useState } from "react";
import { checkFertilizerMlHealth, predictFertilizerMl } from "../services/fertilizerMlApi.js";
import SoilReportImporter from "./SoilReportImporter.jsx";
import "./FertilizerMLBaseline.css";
import { registerSystemReport } from "../services/farmChatApi.js";

const phCategories = ["Moderately Alkaline", "Neutral", "Slightly acidic", "Strongly Alkaline", "Highly Acidic", "Moderately acidic"];
const five = ["VL", "L", "M", "H", "VH"];
const three = ["L", "M", "H"];
const potassium = ["L", "M", "H", "VH"];
const fields = [
  ["ph_category", "pH category", phCategories],
  ["organic_carbon_category", "Organic carbon (OC)", five],
  ["nitrogen_category", "Nitrogen (N)", five],
  ["phosphorus_category", "Phosphorus (P)", five],
  ["potassium_category", "Potassium (K)", potassium],
  ["sulfur_category", "Sulfur (S)", three],
  ["zinc_category", "Zinc (Zn)", three],
  ["boron_category", "Boron (B)", three],
  ["iron_category", "Iron (Fe)", three],
  ["manganese_category", "Manganese (Mn)", three],
  ["copper_category", "Copper (Cu)", three],
];
const initial = {
  ph_value: "", organic_carbon_value: "", nitrogen_value: "", threshold: "0.50",
  ph_category: "", organic_carbon_category: "", nitrogen_category: "",
  phosphorus_category: "", potassium_category: "", sulfur_category: "",
  zinc_category: "", boron_category: "", iron_category: "", manganese_category: "", copper_category: "",
};

function AssociationList({ title, items }) {
  return <section className="panel fml-association-panel"><h3>{title}</h3><p className="fml-subtitle">Top associations in the historical dataset</p>
    {items?.length ? items.map((item) => <div className="fml-score" key={item.label}>
      <div><strong>{item.label}</strong><span>{(Number(item.model_score) * 100).toFixed(1)}% model score</span></div>
      <div className="fml-bar"><span style={{ width: `${Math.min(100, Math.max(0, Number(item.model_score) * 100))}%` }} /></div>
    </div>) : <p>No association outputs available.</p>}
  </section>;
}

export default function FertilizerMLBaseline() {
  const [status, setStatus] = useState("checking");
  const [form, setForm] = useState(initial);
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [filledFromReport, setFilledFromReport] = useState([]);

  useEffect(() => {
    let alive = true;
    checkFertilizerMlHealth().then((data) => alive && setStatus(data.trained_model_available ? "ready" : "model missing"))
      .catch(() => alive && setStatus("API offline"));
    return () => { alive = false; };
  }, []);

  function update(event) {
    setForm((old) => ({ ...old, [event.target.name]: event.target.value }));
    setResult(null);
    if (filledFromReport.includes(event.target.name)) {
      setFilledFromReport((old) => old.filter((name) => name !== event.target.name));
    }
  }

  function applyOcrValues(values) {
    setForm((old) => ({ ...old, ...values }));
    setFilledFromReport(Object.keys(values));
    setResult(null);
    setError("");
  }

  
async function submit(event) {
  event.preventDefault();
  setError("");
  setResult(null);
  setLoading(true);

  const payload = {
    ...form,
    ph_value: Number(form.ph_value),
    organic_carbon_value: Number(form.organic_carbon_value),
    nitrogen_value: Number(form.nitrogen_value),
    threshold: Number(form.threshold),
  };

  try {
    const data = await predictFertilizerMl(payload);
    setResult(data);

    // Register the successful prediction with the farm chatbot.
    const registration = await registerSystemReport({
      module: "fertilizer",
      title: "Fertilizer ML advisory prediction",
      reportId: data.report_id || `fertilizer-ml-${Date.now()}`,
      payload: {
        ...data,
        input_summary: payload,
        mode: "trained_ml_model",
        report_type: "historical_fertilizer_label_associations",
      },
    });

    if (!registration.saved) {
      console.warn(
        "Fertilizer ML report was not registered with the chatbot:",
        registration.error
      );
    }
  } catch (err) {
    setError(err.message || "Fertilizer ML prediction failed.");
  } finally {
    setLoading(false);
  }
}


  function download() {
    if (!result) return;
    const url = URL.createObjectURL(new Blob([JSON.stringify(result, null, 2)], { type: "application/json" }));
    const a = document.createElement("a"); a.href = url; a.download = "AgriScanAI_fertilizer_ml_result.json"; a.click(); URL.revokeObjectURL(url);
  }

  return <section className="fml-section">
    <div className="fml-heading"><div><div className="section-kicker">TRAINED MODEL · EXPERIMENTAL</div><h2>Historical fertilizer-label model</h2><p>Upload a soil report to prefill values, then review and confirm them before prediction.</p></div><span className={`fml-status ${status === "ready" ? "ready" : ""}`}>● {status}</span></div>
    <div className="fml-warning"><strong>Interpret with caution</strong><p>This exploratory multi-label model was trained on 126 unique soil profiles. Its 26-profile holdout and inconsistent source labels make the metrics uncertain. Scores are historical label associations, not calibrated benefits. The model does not predict fertilizer doses. Use report values comparable to the original dataset and have an agronomist review decisions.</p></div>

    <SoilReportImporter onApply={applyOcrValues} />

    <form onSubmit={submit}>
      <div className="fml-manual-heading"><div><h3>Review soil values</h3><p>Confirm every value against the original report. Fields marked below may have been prefilled by OCR; unrecognized fields must be entered manually.</p></div><span>{filledFromReport.length} field(s) prefilled</span></div>
      <div className="fml-input-grid">
        <div className="fml-numeric panel"><h3>Numeric measurements</h3><p className="fml-subtitle">Use the source report's units/format and confirm they are comparable with the training data.</p>
          {[ ["ph_value", "Measured pH", "e.g. 8.16", 14], ["organic_carbon_value", "Organic carbon numeric value", "as reported", null], ["nitrogen_value", "Nitrogen numeric value", "as reported", null] ].map(([name, label, placeholder, max]) => <div className={`fertilizer-field ${filledFromReport.includes(name) ? "fml-prefilled" : ""}`} key={name}><label htmlFor={`fml-${name}`}>{label}{filledFromReport.includes(name) && <span className="fml-auto-tag">OCR suggestion</span>}</label><input id={`fml-${name}`} name={name} type="number" min="0" max={max ?? undefined} step="any" value={form[name]} onChange={update} required placeholder={placeholder} /></div>)}
          <div className="fertilizer-field"><label htmlFor="fml-threshold">Model-score threshold</label><select id="fml-threshold" name="threshold" value={form.threshold} onChange={update}><option value="0.30">0.30 — broader candidate set</option><option value="0.40">0.40</option><option value="0.50">0.50 — default</option><option value="0.60">0.60</option><option value="0.70">0.70 — stricter</option></select><small>Filtering only; this does not calibrate scores.</small></div>
        </div>
        <div className="fml-categories panel"><h3>Soil-card categories</h3><p className="fml-subtitle">Choose categories exactly as reported by the soil laboratory. OCR suggestions are editable.</p><div className="fml-category-grid">
          {fields.map(([name, label, options]) => <div className={`fertilizer-field ${filledFromReport.includes(name) ? "fml-prefilled" : ""}`} key={name}><label htmlFor={`fml-${name}`}>{label}{filledFromReport.includes(name) && <span className="fml-auto-tag">OCR suggestion</span>}</label><select id={`fml-${name}`} name={name} value={form[name]} onChange={update} required><option value="">Select from report…</option>{options.map((option) => <option key={option} value={option}>{option}</option>)}</select></div>)}
        </div></div>
      </div>
      {error && <div className="error-message" role="alert">{error}</div>}
      <button className="primary-button full-width" disabled={loading || status !== "ready"}>{loading ? "Predicting associations…" : "Predict historical label associations →"}</button>
    </form>
    {result && <div className="fml-results"><div className="fml-heading"><div><div className="section-kicker">MODEL OUTPUT</div><h2>Top advisory-label associations</h2></div><button className="secondary-button" type="button" onClick={download}>Download JSON report ↓</button></div>
      <div className="fml-output-grid"><AssociationList title="Fertilizer Combination 1" items={result.f1_top_associations}/><AssociationList title="Fertilizer Combination 2" items={result.f2_top_associations}/></div>
      <div className="fml-metrics panel"><h3>Held-out profile metrics</h3><div className="fml-metric-row"><span>Exact label-set accuracy</span><strong>{(Number(result.metrics?.subset_accuracy_exact_label_set || 0)*100).toFixed(1)}%</strong></div><div className="fml-metric-row"><span>Micro-F1</span><strong>{(Number(result.metrics?.micro_f1 || 0)*100).toFixed(1)}%</strong></div><div className="fml-metric-row"><span>Test profiles</span><strong>{result.metrics?.test_profiles ?? "—"}</strong></div><p className="fml-subtitle">These exploratory metrics are from a small profile-level holdout and do not establish agronomic effectiveness.</p></div>
      <div className="fml-warning"><strong>Limitations</strong><ul>{(result.limitations || []).map((item) => <li key={item}>{item}</li>)}</ul></div>
    </div>}
  </section>;
}
