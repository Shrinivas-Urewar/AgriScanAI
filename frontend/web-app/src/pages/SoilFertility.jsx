import { useEffect, useState } from "react";
import { analyzeSoil, checkSoilApi } from "../services/soilApi.js";
import "./SoilFertility.css";
import { registerSystemReport } from "../services/farmChatApi.js";

const nutrientOptions = [
  ["unknown", "Not available"],
  ["low", "Low (from lab report)"],
  ["medium", "Medium (from lab report)"],
  ["high", "High (from lab report)"],
];
const ecMethods = [
  ["unknown", "Not specified"],
  ["saturation_paste_extract", "Saturated-paste extract (ECe)"],
  ["soil_water_1_to_1", "Soil:water 1:1 extract"],
  ["soil_water_1_to_2", "Soil:water 1:2 extract"],
  ["soil_water_1_to_5", "Soil:water 1:5 extract"],
  ["field_probe", "Field probe / apparent EC"],
];

function labelFor(value) {
  return String(value || "").replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export default function SoilFertility() {
  const [apiStatus, setApiStatus] = useState("checking");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [form, setForm] = useState({
    crop: "maize",
    sample_id: "",
    ph: "",
    ec_dsm: "",
    ec_method: "unknown",
    nitrogen_status: "unknown",
    phosphorus_status: "unknown",
    potassium_status: "unknown",
    organic_carbon_status: "unknown",
    notes: "",
  });

  useEffect(() => {
    let active = true;
    checkSoilApi()
      .then(() => active && setApiStatus("online"))
      .catch(() => active && setApiStatus("offline"));
    return () => { active = false; };
  }, []);

  function update(event) {
    const { name, value } = event.target;
    setForm((old) => ({ ...old, [name]: value }));
    setResult(null);
  }

  async function submit(event) {
    event.preventDefault();
    setLoading(true);
    setError("");
    setResult(null);
    const payload = {
      crop: "maize",
      sample_id: form.sample_id.trim() || null,
      ph: form.ph === "" ? null : Number(form.ph),
      ec_dsm: form.ec_dsm === "" ? null : Number(form.ec_dsm),
      ec_method: form.ec_method,
      nitrogen_status: form.nitrogen_status,
      phosphorus_status: form.phosphorus_status,
      potassium_status: form.potassium_status,
      organic_carbon_status: form.organic_carbon_status,
      notes: form.notes.trim() || null,
    };
    try {
      
try {
  const data = await analyzeSoil(payload);
  setResult(data);

  const registration = await registerSystemReport({
    module: "soil",
    title: data.sample_id
      ? `Soil fertility screening - ${data.sample_id}`
      : "Maize soil fertility screening",
    reportId: data.report_id || `soil-${Date.now()}`,
    payload: {
      ...data,
      input_summary: payload,
      mode: "rule_based_screening",
    },
  });

  if (!registration.saved) {
    console.warn(
      "Soil report was not registered with the chatbot:",
      registration.error
    );
  }
} catch (err) {
  setError(
    `${err.message || "Soil analysis failed."} Check that the FastAPI server is running.`
  );
} finally {
  setLoading(false);
}

    } catch (err) {
      setError(`${err.message || "Soil analysis failed."} Check that the FastAPI server is running.`);
    } finally {
      setLoading(false);
    }
  }

  function downloadReport() {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = "AgriScanAI_soil_fertility_screening.json";
    anchor.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="soil-page">
      <section className="soil-heading">
        <div>
          <div className="section-kicker">SOIL-TEST INTERPRETATION</div>
          <h1>Soil fertility screening</h1>
          <p>Record lab-tested soil information and view transparent screening notes for maize.</p>
        </div>
        <div className={`soil-api-status ${apiStatus}`}><span /> API {apiStatus}</div>
      </section>

      <div className="soil-notice">
        <strong>Use laboratory measurements, not aerial appearance</strong>
        <p>This module does not estimate soil chemistry from a UAV photograph. Enter the actual values and laboratory categories, including the EC method when known.</p>
      </div>

      <form className="soil-form-grid" onSubmit={submit}>
        <section className="panel">
          <div className="panel-heading">
            <div><h2>Sample details</h2><p>Optional sample identifier and numeric lab results.</p></div>
            <span className="step-number">01</span>
          </div>
          <div className="soil-field">
            <label htmlFor="sample_id">Sample ID (optional)</label>
            <input id="sample_id" name="sample_id" value={form.sample_id} onChange={update} maxLength={80} placeholder="e.g. FIELD-01-SAMPLE-A" />
          </div>
          <div className="soil-field">
            <label htmlFor="ph">Soil pH (0–14)</label>
            <input id="ph" name="ph" type="number" min="0" max="14" step="0.1" value={form.ph} onChange={update} placeholder="Enter pH from report" />
            <small>Use the laboratory's reported pH value and method if stated.</small>
          </div>
          <div className="soil-field">
            <label htmlFor="ec_dsm">Electrical conductivity (dS/m)</label>
            <input id="ec_dsm" name="ec_dsm" type="number" min="0" max="100" step="0.01" value={form.ec_dsm} onChange={update} placeholder="Enter EC from report" />
          </div>
          <div className="soil-field">
            <label htmlFor="ec_method">EC measurement method</label>
            <select id="ec_method" name="ec_method" value={form.ec_method} onChange={update}>
              {ecMethods.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
            </select>
            <small>EC readings from different extraction ratios are not directly comparable.</small>
          </div>
          <div className="soil-field">
            <label htmlFor="notes">Optional notes</label>
            <textarea id="notes" name="notes" value={form.notes} onChange={update} rows={3} maxLength={500} placeholder="Lab method, soil texture or agronomist notes" />
          </div>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div><h2>Laboratory nutrient categories</h2><p>Select categories exactly as shown on the lab report.</p></div>
            <span className="step-number">02</span>
          </div>
          {[
            ["nitrogen_status", "Nitrogen (N)"],
            ["phosphorus_status", "Phosphorus (P)"],
            ["potassium_status", "Potassium (K)"],
            ["organic_carbon_status", "Organic carbon"],
          ].map(([name, label]) => (
            <div className="soil-field soil-nutrient-field" key={name}>
              <label htmlFor={name}>{label}</label>
              <select id={name} name={name} value={form[name]} onChange={update}>
                {nutrientOptions.map(([value, text]) => <option key={value} value={value}>{text}</option>)}
              </select>
            </div>
          ))}
          {error && <div className="error-message" role="alert">{error}</div>}
          <button className="primary-button full-width" disabled={loading || apiStatus !== "online"}>
            {loading ? <><span className="spinner" /> Analyzing sample…</> : <>Generate soil screening <span>→</span></>}
          </button>
          {apiStatus !== "online" && <p className="soil-helper">Soil API is {apiStatus}. Start or reload the backend.</p>}
        </section>
      </form>

      {result && (
        <section className="soil-results">
          <div className="soil-results-heading">
            <div><div className="section-kicker">SCREENING COMPLETE</div><h2>Sample report {result.sample_id ? `· ${result.sample_id}` : ""}</h2></div>
            <button className="secondary-button" type="button" onClick={downloadReport}>Download JSON report ↓</button>
          </div>
          <div className="soil-summary"><strong>Overall interpretation</strong><p>{result.summary}</p></div>
          <div className="soil-observation-grid">
            {(result.observations || []).map((item) => (
              <article className="panel soil-observation-card" key={item.parameter}>
                <div className="soil-observation-head">
                  <h3>{item.parameter}</h3>
                  <span className="soil-observation-value">{item.value == null ? "Not supplied" : `${item.value}${item.unit === "dS/m" ? " dS/m" : item.unit === "pH units" ? " pH" : item.unit === "soil-lab category" ? " · lab category" : ""}`}</span>
                </div>
                {item.classification && <span className="soil-classification">{labelFor(item.classification)}</span>}
                <p>{item.interpretation}</p>
              </article>
            ))}
          </div>
          {result.missing_fields?.length > 0 && (
            <div className="soil-missing"><strong>Missing or unknown fields</strong><p>{result.missing_fields.join(", ")}</p></div>
          )}
          <div className="soil-disclaimer">
            <strong>Limitations and sources</strong>
            <ul>{(result.limitations || []).map((item) => <li key={item}>{item}</li>)}</ul>
            <div className="soil-sources">{(result.references || []).map((ref) => <a href={ref.url} target="_blank" rel="noreferrer" key={ref.url}>{ref.title} ↗</a>)}</div>
          </div>
        </section>
      )}
    </div>
  );
}
