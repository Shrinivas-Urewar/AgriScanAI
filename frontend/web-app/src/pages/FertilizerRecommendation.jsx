import { useEffect, useState } from "react";
import { checkFertilizerApi, recommendFertilizer } from "../services/fertilizerApi.js";
import FertilizerMLBaseline from "../components/FertilizerMLBaseline.jsx";
import "./FertilizerRecommendation.css";
import MaizeReferenceGuidance from "../components/MaizeReferenceGuidance.jsx";
import { registerSystemReport } from "../services/farmChatApi.js";

const levelOptions = [
  { value: "unknown", label: "Not available" },
  { value: "low", label: "Low (as stated on soil report)" },
  { value: "medium", label: "Medium (as stated on soil report)" },
  { value: "high", label: "High (as stated on soil report)" },
];

const stages = [
  ["pre_planting", "Pre-planting"],
  ["early_vegetative", "Early vegetative"],
  ["rapid_growth", "Rapid vegetative growth"],
  ["flowering", "Flowering"],
  ["grain_filling", "Grain filling"],
];

function displayLevel(value) {
  return value === "unknown" ? "Not available" : value[0].toUpperCase() + value.slice(1);
}

export default function FertilizerRecommendation() {
  const [apiStatus, setApiStatus] = useState("checking");
  const [form, setForm] = useState({
    crop: "maize",
    growth_stage: "pre_planting",
    nitrogen_status: "unknown",
    phosphorus_status: "unknown",
    potassium_status: "unknown",
    organic_carbon_status: "unknown",
    soil_test_available: true,
    notes: "",
  });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    checkFertilizerApi()
      .then(() => alive && setApiStatus("online"))
      .catch(() => alive && setApiStatus("offline"));
    return () => { alive = false; };
  }, []);

  function update(event) {
    const { name, value, type, checked } = event.target;
    setForm((old) => ({ ...old, [name]: type === "checkbox" ? checked : value }));
    setResult(null);
  }

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    try {
      
const payload = { ...form, notes: form.notes.trim() || null };
const data = await recommendFertilizer(payload);
setResult(data);

const registration = await registerSystemReport({
  module: "fertilizer",
  title: "Maize soil-test screening",
  reportId: data.report_id || `fertilizer-screening-${Date.now()}`,
  payload: {
    ...data,
    input_summary: payload,
    mode: "rule_based_screening",
  },
});

if (!registration.saved) {
  console.warn(
    "Fertilizer screening report was not registered with the chatbot:",
    registration.error
  );
}

    } catch (err) {
      setError(`${err.message || "Recommendation failed."} Check that FastAPI is running.`);
    } finally {
      setLoading(false);
    }
  }

  function downloadJson() {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "AgriScanAI_fertilizer_screening.json";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="fertilizer-page">
      <section className="fertilizer-heading">
        <div>
          <div className="section-kicker">SOIL-TEST DECISION SUPPORT</div>
          <h1>Fertilizer recommendation</h1>
          <p>Review lab-reported nutrient ratings for maize. This prototype does not calculate fertilizer rates.</p>
        </div>
        <div className={`fertilizer-status ${apiStatus}`}><span /> API {apiStatus}</div>
      </section>

      <div className="fertilizer-notice">
        <span className="fertilizer-notice-icon">i</span>
        <div>
          <strong>Use actual soil-test ratings</strong>
          <p>Select Low, Medium, or High only as reported or interpreted by your soil laboratory. If you do not have a soil test, leave fields as Not available.</p>
        </div>
      </div>

      <form onSubmit={submit} className="fertilizer-form-grid">
        <section className="panel fertilizer-form-panel">
          <div className="panel-heading">
            <div><h2>Crop and soil information</h2><p>Provide context for the screening report.</p></div>
            <span className="step-number">01</span>
          </div>

          <div className="fertilizer-field">
            <label htmlFor="crop">Crop</label>
            <select id="crop" name="crop" value={form.crop} onChange={update}>
              <option value="maize">Maize</option>
            </select>
            <small>Other crops are not supported by this baseline.</small>
          </div>
          <MaizeReferenceGuidance />

          <div className="fertilizer-field">
            <label htmlFor="growth_stage">Growth stage</label>
            <select id="growth_stage" name="growth_stage" value={form.growth_stage} onChange={update}>
              {stages.map(([value, label]) => <option value={value} key={value}>{label}</option>)}
            </select>
          </div>

          <div className="fertilizer-field fertilizer-checkbox">
            <label>
              <input
                type="checkbox"
                name="soil_test_available"
                checked={form.soil_test_available}
                onChange={update}
              />
              I have a soil-test report
            </label>
          </div>

          <div className="fertilizer-field">
            <label htmlFor="notes">Optional notes</label>
            <textarea id="notes" name="notes" value={form.notes} onChange={update} maxLength={500} placeholder="For example, lab reference or agronomist comments (do not enter private information)." rows={3} />
          </div>

          {error && <div className="error-message" role="alert">{error}</div>}
          <button className="primary-button full-width" disabled={loading || apiStatus !== "online"}>
            {loading ? <><span className="spinner" /> Preparing screening…</> : <>Generate screening report <span>→</span></>}
          </button>
          {apiStatus !== "online" && <p className="fertilizer-helper">Fertilizer API is {apiStatus}. Start or reload the backend.</p>}
        </section>

        <section className="panel fertilizer-nutrients-panel">
          <div className="panel-heading">
            <div><h2>Soil-test nutrient ratings</h2><p>Use the soil report's own categories and methods.</p></div>
            <span className="step-number">02</span>
          </div>

          {[
            ["nitrogen_status", "Nitrogen (N)", "Mainly supports vegetative growth; interpret using your lab's rating."],
            ["phosphorus_status", "Phosphorus (P)", "Interpret the report's P result using its stated method."],
            ["potassium_status", "Potassium (K)", "Interpret the report's K result using its stated method."],
            ["organic_carbon_status", "Organic carbon", "Optional soil-health indicator; it is not itself a fertilizer rate."],
          ].map(([name, label, help]) => (
            <div className="fertilizer-field nutrient-field" key={name}>
              <label htmlFor={name}>{label}</label>
              <select id={name} name={name} value={form[name]} onChange={update}>
                {levelOptions.map((option) => <option key={option.value} value={option.value}>{option.label}</option>)}
              </select>
              <small>{help}</small>
            </div>
          ))}
        </section>
      </form>

      {result && (
        <section className="fertilizer-results">
          <div className="fertilizer-results-heading">
            <div>
              <div className="section-kicker">SCREENING COMPLETE</div>
              <h2>Soil-test guidance</h2>
            </div>
            <button className="secondary-button" type="button" onClick={downloadJson}>Download JSON report ↓</button>
          </div>

          <div className="fertilizer-summary">
            <strong>Overall guidance</strong>
            <p>{result.overall_guidance}</p>
          </div>

          <div className="fertilizer-guidance-grid">
            {(result.nutrient_guidance || []).map((item) => (
              <article className="panel nutrient-guidance-card" key={item.nutrient}>
                <div className="nutrient-guidance-top">
                  <h3>{item.nutrient}</h3>
                  <span className={`level-pill level-${item.input_status}`}>{displayLevel(item.input_status)}</span>
                </div>
                <p>{item.guidance}</p>
                <small>{item.priority.replaceAll("_", " ")}</small>
              </article>
            ))}
          </div>

          <div className="fertilizer-disclaimer">
            <strong>Important limitation</strong>
            <ul>
              {(result.limitations || []).map((item) => <li key={item}>{item}</li>)}
            </ul>
          </div>
        </section>
      )}
      <FertilizerMLBaseline />
    </div>
  );
}
