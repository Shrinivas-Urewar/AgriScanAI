import { useCallback, useEffect, useState } from "react";
import { getAnalysisHistory, getAnalysisHistoryDetail, resultUrl, downloadAnalysisReport } from "../services/api.js";
import "./History.css";

function formatDate(value) {
  if (!value) return "Date unavailable";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleString();
}

export default function History() {
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);

  const refresh = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const data = await getAnalysisHistory({ limit: 50, offset: 0 });
      setItems(data.items || []); setTotal(data.total || 0);
    } catch (err) { setError(err.message || "Unable to load analysis history."); }
    finally { setLoading(false); }
  }, []);

  useEffect(() => { refresh(); }, [refresh]);

  async function openDetails(jobId) {
    setDetailLoading(true); setError("");
    try { setSelected(await getAnalysisHistoryDetail(jobId)); }
    catch (err) { setError(err.message || "Unable to load this analysis."); }
    finally { setDetailLoading(false); }
  }

  return <div className="history-page">
    <section className="history-heading">
      <div><div className="section-kicker">SAVED ANALYSES</div><h1>Analysis history</h1><p>Review previous crop-gap runs saved on this computer.</p></div>
      <button className="history-refresh" onClick={refresh} disabled={loading}>{loading ? "Refreshing…" : "↻ Refresh"}</button>
    </section>
    <div className="history-summary"><div><span>Total saved analyses</span><strong>{total}</strong></div><p>History is stored locally in the project SQLite database. It is not shared with a remote service.</p></div>
    {error && <div className="history-error" role="alert">{error}</div>}
    {loading ? <div className="history-empty">Loading saved analyses…</div> : items.length === 0 ? (
      <div className="history-empty"><div className="history-empty-icon">◷</div><h2>No saved analyses yet</h2><p>Complete a crop-gap analysis. Successful runs will appear here automatically after history storage is connected.</p></div>
    ) : <div className="history-layout">
      <section className="history-list">{items.map(item => <article className={`history-record ${selected?.job_id === item.job_id ? "selected" : ""}`} key={item.job_id}>
        <div className="history-record-top"><span className="history-image-badge">UAV</span><div className="history-record-title"><strong>{item.input_filename}</strong><span>{formatDate(item.created_at)}</span></div></div>
        <div className="history-record-metrics"><span><strong>{item.plant_count}</strong> plants</span><span><strong>{item.row_count}</strong> rows</span><span><strong>{item.candidate_gap_count}</strong> intervals</span></div>
        <div className="history-record-bottom"><code>{item.job_id}</code><button className="history-open" onClick={() => openDetails(item.job_id)} disabled={detailLoading}>View report →</button></div>
      </article>)}</section>
      <section className="history-detail panel">{!selected ? <div className="history-empty compact"><div className="history-empty-icon">↖</div><h2>Choose an analysis</h2><p>Select a saved run to view its annotated image and report links.</p></div> : <>
        <div className="history-detail-heading"><div><div className="section-kicker">SAVED REPORT</div><h2>{selected.input_filename}</h2><p>{formatDate(selected.created_at)} · Job {selected.job_id}</p></div></div>
        <div className="history-detail-metrics"><div><span>Plants</span><strong>{selected.plant_summary?.plant_count ?? "—"}</strong></div><div><span>Rows</span><strong>{selected.row_summary?.length ?? "—"}</strong></div><div><span>Candidate intervals</span><strong>{selected.candidate_gaps?.length ?? "—"}</strong></div></div>
        {selected.annotated_image_url && <a className="history-image-link" href={resultUrl(selected.annotated_image_url)} target="_blank" rel="noreferrer"><img src={resultUrl(selected.annotated_image_url)} alt={`Annotated results for ${selected.input_filename}`} /></a>}
        <div className="history-report-links">{Object.entries(selected.reports || {}).map(([key, url]) => <a href={resultUrl(url)} target="_blank" rel="noreferrer" key={key}>Download {key.replaceAll("_", " ")} ↗</a>)}
        <a href={resultUrl(`/api/history/${selected.job_id}/download`)}key="complete-report-zip">Download complete report ZIP ↓</a></div>
        <p className="history-caveat">Candidate intervals are heuristic screening results, not confirmed crop loss.</p>
      </>}</section>
    </div>}
  </div>;
}
