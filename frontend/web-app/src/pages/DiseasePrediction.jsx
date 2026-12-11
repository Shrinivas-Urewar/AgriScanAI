import { useEffect, useState } from "react";
import { checkDiseaseApi, predictDisease } from "../services/diseaseApi.js";
import "./DiseasePrediction.css";
import { registerSystemReport } from "../services/farmChatApi.js";

const LABELS = {
  Blight: "Blight",
  Common_Rust: "Common Rust",
  Gray_Leaf_Spot: "Gray Leaf Spot",
  Healthy: "Healthy",
};
const pretty = (label) => LABELS[label] || String(label || "").replaceAll("_", " ");
const pct = (value) => `${(Number(value || 0) * 100).toFixed(1)}%`;

export default function DiseasePrediction() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [apiStatus, setApiStatus] = useState("checking");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  useEffect(() => {
    let active = true;
    checkDiseaseApi()
      .then((data) => active && setApiStatus(data.model_exists ? "online" : "model missing"))
      .catch(() => active && setApiStatus("offline"));
    return () => { active = false; };
  }, []);

  useEffect(() => {
    if (!file) { setPreview(""); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  function selectFile(nextFile) {
    setError(""); setResult(null);
    if (!nextFile) { setFile(null); return; }
    if (!["image/jpeg", "image/png", "image/webp"].includes(nextFile.type)) {
      setError("Choose a JPG, PNG, or WEBP image."); setFile(null); return;
    }
    if (nextFile.size > 15 * 1024 * 1024) {
      setError("Image must be 15 MB or smaller."); setFile(null); return;
    }
    setFile(nextFile);
  }

  async function submit(event) {
    event.preventDefault();
    if (!file) { setError("Choose a close-up maize leaf photo first."); return; }
    setLoading(true); setError(""); setResult(null);
    
try {
  const data = await predictDisease(file);
  setResult(data);

  // Register the disease prediction for the farm chatbot.
  const registration = await registerSystemReport({
    module: "disease",
    title: data.input_filename || file.name,
    reportId: data.job_id || `disease-${Date.now()}`,
    payload: data,
  });

  if (!registration.saved) {
    console.warn(
      "Disease report was not registered with the chatbot:",
      registration.error
    );
  }
} catch (err) {
  setError(`${err.message || "Prediction failed."} Check the FastAPI terminal.`);
} finally {
  setLoading(false);
}

  }

  const confidence = result?.confidence;
  const predictedLabel = pretty(result?.predicted_class);

  return (
    <div className="disease-page">
      <section className="disease-heading">
        <div><div className="section-kicker">PLANT HEALTH INTELLIGENCE</div>
          <h1>Maize leaf disease prediction</h1>
          <p>Classify a close-up leaf photograph into one of four trained classes.</p>
        </div>
        <div className={`disease-api-status ${apiStatus === "online" ? "online" : ["offline", "model missing"].includes(apiStatus) ? "offline" : ""}`}><span /> API {apiStatus}</div>
      </section>

      <div className="disease-info-banner"><span className="disease-info-icon">✳</span>
        <div><strong>Four-class maize leaf classifier</strong><p>Blight · Common Rust · Gray Leaf Spot · Healthy</p></div>
        <span className="disease-model-tag">YOLO11n-cls</span>
      </div>

      <div className="disease-workspace">
        <section className="panel"><div className="panel-heading"><div><h2>Leaf image</h2><p>Use a clear, close-up photograph of a maize leaf.</p></div><span className="step-number">01</span></div>
          <form onSubmit={submit}>
            <label className={`disease-dropzone ${preview ? "has-preview" : ""}`} htmlFor="disease-image">
              {preview ? <img src={preview} alt="Selected maize leaf preview" /> : <><span className="disease-upload-icon">↑</span><strong>Choose a leaf image</strong><span>Click to browse JPG, PNG, or WEBP</span><small>Maximum 15 MB</small></>}
            </label>
            <input id="disease-image" className="visually-hidden" type="file" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp" onChange={(e) => selectFile(e.target.files?.[0] || null)} />
            {file && <div className="disease-file-name"><span>{file.name}</span><button type="button" onClick={() => selectFile(null)}>Remove</button></div>}
            {error && <div className="error-message" role="alert">{error}</div>}
            <button className="primary-button full-width" disabled={loading || apiStatus !== "online"}>{loading ? <><span className="spinner" /> Classifying leaf…</> : <>Predict disease <span>→</span></>}</button>
            {apiStatus !== "online" && <p className="disease-helper">Disease API status: {apiStatus}. Start/restart the backend, then refresh this page.</p>}
          </form>
        </section>

        <section className="panel"><div className="panel-heading"><div><h2>Prediction classes</h2><p>The classifier was trained on close-up leaf images.</p></div><span className="step-number">02</span></div>
          <div className="disease-class-list">{[["Blight","Blight class"],["Common_Rust","Common rust class"],["Gray_Leaf_Spot","Gray leaf spot class"],["Healthy","Healthy leaf class"]].map(([label, detail], i) => <div className="disease-class-row" key={label}><span className={`class-color class-${i}`} /><div><strong>{pretty(label)}</strong><span>{detail}</span></div></div>)}</div>
          <div className="disease-caveat"><strong>Decision-support limitation</strong><p>Confidence is model output, not a verified probability. This model has not been validated for UAV aerial imagery. Seek agronomist review before consequential treatment decisions.</p></div>
        </section>
      </div>

      {result && <section className="panel disease-results">
        <div className="disease-result-header"><div><div className="section-kicker">PREDICTION COMPLETE</div><h2>{predictedLabel}</h2><p>{result.input_filename} · Job {result.job_id}</p></div><div className="disease-confidence"><span>Top-class score</span><strong>{pct(confidence)}</strong></div></div>
        <div className="disease-prediction-list">{(result.top_predictions || []).map((prediction) => <div className="disease-prediction-row" key={prediction.label}><div className="disease-prediction-label"><strong>{pretty(prediction.label)}</strong><span>{pct(prediction.confidence)}</span></div><div className="disease-progress"><span style={{ width: pct(prediction.confidence) }} /></div></div>)}</div>
        {result.note && <div className="disease-caveat result-caveat"><strong>Interpretation</strong><p>{result.note}</p></div>}
      </section>}
    </div>
  );
}
