import { useEffect, useRef, useState } from "react";
import { askFarmAssistant, getFarmChatHealth, getFarmChatReports } from "../services/farmChatApi.js";
import "./FarmChatbot.css";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

const STARTER_PROMPTS = [
  "Summarize my latest crop-gap report.",
  "Explain the latest disease prediction.",
  "What do my saved soil and fertilizer reports say?",
];

export default function FarmChatbot() {
  const [open, setOpen] = useState(false);
  const [health, setHealth] = useState(null);
  const [reportIndex, setReportIndex] = useState(null);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content: "Hello! I'm the AgriScanAI Farm Assistant. I can explain your saved crop-gap, disease, fertilizer, and soil reports. I will tell you when a report value is missing or uncertain.",
    },
  ]);
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");
  const bottomRef = useRef(null);
  const inputRef = useRef(null);

  useEffect(() => {
    getFarmChatHealth().then(setHealth).catch(() => setHealth({ status: "offline" }));
    getFarmChatReports().then(setReportIndex).catch(() => {});
  }, []);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, sending, open]);

  async function send(text = draft) {
    const message = text.trim();
    if (!message || sending) return;
    const prior = messages.filter((item) => item.role === "user" || item.role === "assistant");
    const updated = [...prior, { role: "user", content: message }];
    setMessages(updated);
    setDraft("");
    setError("");
    setSending(true);
    try {
      const response = await askFarmAssistant(
        message,
        updated.slice(-11, -1).map(({ role, content }) => ({ role, content }))
      );
      setMessages((current) => [...current, { role: "assistant", content: response.answer }]);
      setReportIndex({
        reports: response.reports_in_context || [],
        total_including_crop_gap_history: (response.reports_in_context || []).length,
      });
    } catch (err) {
      setError(err.message || "The farm assistant could not respond.");
    } finally {
      setSending(false);
      inputRef.current?.focus();
    }
  }

  const reportModules = [
    ["crop_gap", "Crop gap"],
    ["disease", "Disease"],
    ["fertilizer", "Fertilizer"],
    ["soil", "Soil"],
  ];
  const indexed = reportIndex?.reports || [];
  const apiReady = health?.status === "configured";

  return (
    <>
      {open && (
        <aside className="farm-chat-panel" aria-label="AgriScanAI Farm Assistant">
          <header className="farm-chat-header">
            <div className="farm-chat-avatar">A</div>
            <div className="farm-chat-header-copy">
              <strong>AgriScanAI Farm Assistant</strong>
              <span>
                <i className={apiReady ? "is-ready" : health?.status === "api_key_missing" ? "is-warning" : ""} />
                {apiReady ? "Connected to Gemini" : health?.status === "api_key_missing" ? "Gemini key not configured" : health?.status === "offline" ? "API offline" : "Checking connection…"}
              </span>
            </div>
            <button type="button" className="farm-chat-close" onClick={() => setOpen(false)} aria-label="Close chatbot">×</button>
          </header>

          <div className="farm-chat-context">
            <div className="farm-chat-context-title">
              <span>Report access</span>
              <button type="button" onClick={() => getFarmChatReports().then(setReportIndex).catch((e) => setError(e.message))}>Refresh</button>
            </div>
            <div className="farm-chat-report-chips">
              {reportModules.map(([module, label]) => {
                const count = indexed.filter((report) => report.module === module).length;
                return <span key={module} className={count ? "has-reports" : ""}>{label} · {count}</span>;
              })}
            </div>
            <small>{reportIndex?.total_including_crop_gap_history ?? "—"} report(s) in current context. New module reports are added after report registration is connected.</small>
          </div>

<div className="farm-chat-messages" role="log" aria-live="polite">
  {messages.map((item, index) => (
    <div
      className={`farm-chat-message ${item.role}`}
      key={`${item.role}-${index}`}
    >
      <div className="farm-chat-bubble">
        {item.role === "assistant" ? (
          <ReactMarkdown remarkPlugins={[remarkGfm]}>
  {String(item.content ?? "")
    .replace(/\n{3,}/g, "\n\n")
    .replace(/^\s*[-*]\s*(?=\n|$)/gm, "")
    .trim()}
</ReactMarkdown>
        ) : (
          item.content
        )}
      </div>
    </div>
  ))}

  {sending && (
    <div className="farm-chat-message assistant">
      <div className="farm-chat-bubble farm-chat-typing">
        Checking farm reports…
      </div>
    </div>
  )}

  <div ref={bottomRef} />
</div>

{messages.length <= 1 && (
  <div className="farm-chat-starters">
    {STARTER_PROMPTS.map((prompt) => (
      <button
        type="button"
        key={prompt}
        onClick={() => send(prompt)}
        disabled={sending}
      >
        {prompt}
      </button>
    ))}
  </div>
)}


          {error && <div className="farm-chat-error" role="alert">{error}</div>}

          <form className="farm-chat-compose" onSubmit={(event) => { event.preventDefault(); send(); }}>
            <input
              ref={inputRef}
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              placeholder="Ask about your farm reports…"
              maxLength={2000}
              aria-label="Message the farm assistant"
              disabled={sending}
            />
            <button type="submit" disabled={sending || !draft.trim()} aria-label="Send message">➤</button>
          </form>
          <footer className="farm-chat-footer">Farm and AgriScanAI reports only · Verify important decisions locally</footer>
        </aside>
      )}

      <button
        type="button"
        className={`farm-chat-launcher ${open ? "opened" : ""}`}
        onClick={() => { setOpen((value) => !value); setTimeout(() => inputRef.current?.focus(), 50); }}
        aria-label={open ? "Close farm assistant" : "Open farm assistant"}
      >
        {open ? "×" : <><span className="farm-chat-launcher-icon">✳</span><span>Ask Farm AI</span></>}
      </button>
    </>
  );
}
