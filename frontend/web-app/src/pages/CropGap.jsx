import { useEffect, useMemo, useState } from "react";
import { analyzeCropGap, checkApiHealth, resultUrl, downloadAnalysisReport, importColabReport } from "../services/api.js";
import { registerSystemReport } from "../services/farmChatApi.js";

function MetricCard({ label, value, detail, accent = "" }) {
  return (
    <div className={`metric-card ${accent}`}>
      <div className="metric-label">{label}</div>
      <div className="metric-value">{value}</div>
      <div className="metric-detail">{detail}</div>
    </div>
  );
}

function downloadLink(path, label) {
  return (
    <a className="download-link" href={resultUrl(path)} target="_blank" rel="noreferrer" key={label}>
      <span className="download-icon">↓</span>
      <span>{label}</span>
      <span className="download-arrow"> -  -  - </span>
    </a>
  );
}

export default function CropGap() {
  const [file, setFile] = useState(null);
  const [preview, setPreview] = useState("");
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [apiStatus, setApiStatus] = useState("checking");

  useEffect(() => {
    let alive = true;
    checkApiHealth()
      .then(() => alive && setApiStatus("online"))
      .catch(() => alive && setApiStatus("offline"));
    return () => { alive = false; };
  }, []);

  useEffect(() => {
    if (!file) {
      setPreview("");
      return;
    }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  const rows = result?.row_summary || [];
  const gaps = result?.candidate_gaps || [];
  const imported = result?.analysis_metadata?.method === "colab_import";
  const plantCount = result?.plant_summary?.plant_count ?? "—";
  const meanConfidence = result?.plant_summary?.mean_confidence;
  const avgConfidence = typeof meanConfidence === "number"
    ? `${(meanConfidence * 100).toFixed(1)}%`
    : "—";

  const annotatedUrl = useMemo(
    () => resultUrl(result?.annotated_image_url),
    [result?.annotated_image_url]
  );

  function chooseFile(nextFile) {
    setError("");
    setResult(null);
    if (!nextFile) {
      setFile(null);
      return;
    }
    if (!["image/jpeg", "image/png"].includes(nextFile.type)) {
      setError("Please select a JPG or PNG image.");
      setFile(null);
      return;
    }
    setFile(nextFile);
  }

  async function submitColab(event) {
    event.preventDefault();
    const files = new FormData(event.currentTarget);
    setLoading(true);
    setError("");
    setResult(null);
    try {
      setResult(await importColabReport(files));
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  async function submit(event) {
    event.preventDefault();
    if (!file) {
      setError("Choose a UAV image before starting analysis.");
      return;
    }
    setLoading(true);
    setError("");
    setResult(null);
    
try {
  const data = await analyzeCropGap(file);
  setResult(data);

  // Make this crop-gap report available to the farm chatbot.
  const registration = await registerSystemReport({
    module: "crop_gap",
    title: data.input_filename || file.name,
    reportId: data.job_id,
    payload: data,
  });

  if (!registration.saved) {
    console.warn(
      "Crop-gap report was not registered with the chatbot:",
      registration.error
    );
  }
} catch (err) {

      setError(`${err.message || "Analysis failed."} Check that the FastAPI server is running at http://127.0.0.1:8000.`);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="page-content">
      <section className="page-heading">
        <div>
          <div className="section-kicker">UAV INTELLIGENCE</div>
          <h1>Crop gap detection</h1>
          <p>Upload a field image to detect plants, analyze row spacing, and review possible gaps.</p>
        </div>
        <div className={`connection-chip ${apiStatus}`}>
          <span className="status-indicator" />
          API {apiStatus === "checking" ? "checking" : apiStatus}
        </div>
      </section>

      <section className="intro-banner">
        <div className="banner-symbol">✳</div>
        <div>
          <strong>Maize field analysis</strong>
          <p>YOLO11n plant detection with row-based heuristic gap screening.</p>
        </div>
        <div className="banner-tag">PROTOTYPE</div>
      </section>

      <div className="workspace-grid">
        <section className="panel upload-panel">
          <div className="panel-heading">
            <div>
              <h2>Upload field image</h2>
              <p>Choose a clear UAV image in JPG or PNG format.</p>
            </div>
            <span className="step-number">01</span>
          </div>

          <form onSubmit={submit}>
            <label
              className={`dropzone ${preview ? "has-preview" : ""}`}
              htmlFor="uav-image"
            >
              {preview ? (
                <img src={preview} alt="Selected UAV field preview" className="upload-preview" />
              ) : (
                <>
                  <div className="upload-icon">↑</div>
                  <strong>Drop your image here</strong>
                  <span>or click to browse files</span>
                  <small>JPG or PNG · Maximum 30 MB</small>
                </>
              )}
            </label>
            <input
              id="uav-image"
              className="visually-hidden"
              type="file"
              accept=".jpg,.jpeg,.png,image/jpeg,image/png"
              onChange={(event) => chooseFile(event.target.files?.[0] || null)}
            />
            {file && (
              <div className="selected-file">
                <span className="file-type">IMG</span>
                <div className="file-meta">
                  <strong>{file.name}</strong>
                  <span>{(file.size / (1024 * 1024)).toFixed(2)} MB</span>
                </div>
                <button className="text-button" type="button" onClick={() => chooseFile(null)}>Remove</button>
              </div>
            )}
            {error && <div className="error-message" role="alert">{error}</div>}
            <button className="primary-button full-width" disabled={loading || apiStatus === "offline"}>
              {loading ? <><span className="spinner" /> Analyzing image…</> : <>Run crop-gap analysis <span>→</span></>}
            </button>
            {apiStatus === "offline" && (
              <p className="helper-warning">API unavailable. Start the backend and refresh this page.</p>
            )}
          </form>
        </section>

        <section className="panel workflow-panel">
          <div className="panel-heading">
            <div>
              <h2>Analysis workflow</h2>
              <p>What happens when you submit an image.</p>
            </div>
            <span className="step-number">02</span>
          </div>
          <div className="workflow-list">
            <div className="workflow-item">
              <div className="workflow-icon">01</div>
              <div><strong>Plant detection</strong><span>YOLO11n analyzes overlapping image tiles.</span></div>
            </div>
            <div className="workflow-item">
              <div className="workflow-icon">02</div>
              <div><strong>Row grouping</strong><span>RANSAC fits approximate horizontal rows; unsupported detections remain unassigned.</span></div>
            </div>
            <div className="workflow-item">
              <div className="workflow-icon">03</div>
              <div><strong>Gap screening</strong><span>Unusually large plant intervals are flagged for review.</span></div>
            </div>
            <div className="workflow-item">
              <div className="workflow-icon">04</div>
              <div><strong>Report generation</strong><span>Annotated image and CSV reports are produced.</span></div>
            </div>
          </div>
          <div className="method-note">
            <strong>Interpretation note</strong>
            <p>Candidate gaps are estimates, not confirmed missing plants. Distances are in image pixels and require manual review.</p>
          </div>
        </section>
      </div>

     

      {result && (
        <section className="results-section">
          <div className="results-heading">
            <div>
              <div className="section-kicker">ANALYSIS COMPLETE</div>
              <h2>{imported ? "Imported Colab results" : "Field analysis results"}</h2>
              <p>Job ID: <code>{result.job_id}</code> · {result.input_filename}</p>
            </div>
            <span className="result-status"><span className="status-indicator" /> Complete</span>
          </div>

          <div className="metrics-grid">
            <MetricCard label="Detected plants" value={plantCount} detail="Unique model detections" accent="metric-green" />
            <MetricCard label="Rows analyzed" value={rows.length} detail="Detected row groups" />
            <MetricCard label={imported ? "Candidate locations" : "Candidate intervals"} value={gaps.length} detail="Require visual review" accent="metric-amber" />
            <MetricCard label="Mean confidence" value={avgConfidence} detail="Across plant detections" />
          </div>

          <div className="method-note">
            <strong>Preliminary screening  -  validation required</strong>
            <p>Unassigned detections: {result.analysis_metadata?.unassigned_detection_count ?? "Not recorded"}.</p>
            {(result.warnings || []).map((warning) => <p key={warning}>{warning}</p>)}
          </div>

          {!imported && <div className="panel annotated-panel">
            <div className="panel-heading">
              <div>
                <h2>Annotated UAV image</h2>
                <p>Blue boxes indicate detected plants; colored lines indicate candidate or uncertain intervals.</p>
              </div>
              {annotatedUrl && <a className="small-link" href={annotatedUrl} target="_blank" rel="noreferrer">Open full image  -  -  - </a>}
            </div>
            {annotatedUrl ? (
              <a href={annotatedUrl} target="_blank" rel="noreferrer" className="annotated-image-link">
                <img src={annotatedUrl} alt="Annotated UAV image showing plant detections and candidate gaps" className="annotated-image" />
              </a>
            ) : <p className="empty-state">No annotated image was returned.</p>}
          </div>}

          <div className="results-grid">
            <section className="panel">
              <div className="panel-heading">
                <div><h2>Row summary</h2><p>Image-coordinate spacing estimates.</p></div>
              </div>
              {rows.length ? (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Row</th><th>Plants</th><th>Spacing (px)</th><th>Candidates</th><th>Status</th></tr></thead>
                    <tbody>{rows.map((row) => (
                      <tr key={row.row_id}>
                        <td>R{row.row_id}</td>
                        <td>{row.detected_plants}</td>
                        <td>{Number.isFinite(row.typical_spacing_px) ? row.typical_spacing_px.toFixed(1) : "—"}</td>
                        <td>{row.candidate_intervals ?? 0}</td>
                        <td><span className="table-status">{row.status || "Review"}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              ) : <p className="empty-state">No rows were returned.</p>}
            </section>

            <section className="panel">
              <div className="panel-heading">
                <div><h2>{imported ? "Candidate gap locations" : "Candidate gap intervals"}</h2><p>All candidates require manual review.</p></div>
              </div>
              {gaps.length ? (
                <div className="table-wrap">
                  <table>
                    <thead><tr><th>Row</th><th>Location (x, y) px</th><th>Distance (px)</th><th>Ratio</th><th>Unvalidated position estimate</th><th>Review</th></tr></thead>
                    <tbody>{gaps.map((gap, index) => (
                      <tr key={`${gap.row_id}-${gap.left_x_px}-${index}`}>
                        <td>R{gap.row_id}</td>
                        <td>{Number.isFinite(gap.candidate_x_px) && Number.isFinite(gap.candidate_y_px) ? `${gap.candidate_x_px}, ${gap.candidate_y_px}` : "-"}</td>
                        <td>{Number.isFinite(gap.gap_distance_px) ? gap.gap_distance_px.toFixed(1) : "-"}</td>
                        <td>{Number.isFinite(gap.distance_ratio) ? `${gap.distance_ratio.toFixed(2)}x` : "-"}</td>
                        <td>{gap.estimated_missing_positions ?? "—"}</td>
                        <td><span className={`review-badge ${String(gap.review_priority || gap.review_status).includes("uncertain") || String(gap.review_status).includes("UNCERTAIN") ? "uncertain" : "candidate"}`}>{gap.review_priority || gap.review_status || "Review"}</span></td>
                      </tr>
                    ))}</tbody>
                  </table>
                </div>
              ) : <p className="empty-state">No candidate intervals were identified in this image.</p>}
            </section>
          </div>

          <section className="panel downloads-panel">
            <div className="panel-heading">
              <div><h2>Download reports</h2><p>Export generated analysis files.</p></div>
            </div>
            <div className="downloads-grid">
              {downloadLink(result.reports?.plants_csv, "Plant detections CSV")}
              {downloadLink(result.reports?.rows_csv, "Row summary CSV")}
              {downloadLink(result.reports?.candidate_gaps_csv, "Candidate gaps CSV")}
              {downloadLink(result.reports?.json, "Complete JSON report")}
              <button type="button" className="download-link" onClick={() => downloadAnalysisReport(result.job_id).catch(err => setError(err.message))}>Complete report ZIP</button>
            </div>
          </section>

          <div className="disclaimer">
            <strong>Research limitation</strong>
            <p>Plant detections and spacing-based candidate intervals are not ground-truth crop-gap labels. Do not interpret the estimated missing positions as confirmed crop loss or validated severity.</p>
          </div>
        </section>
      )}
    </div>
  );
}
