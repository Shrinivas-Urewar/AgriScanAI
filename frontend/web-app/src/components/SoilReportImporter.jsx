import { useRef, useState } from "react";
import { createWorker } from "tesseract.js";
import * as pdfjsLib from "pdfjs-dist";
import pdfWorkerUrl from "pdfjs-dist/build/pdf.worker.min.mjs?url";
import "./SoilReportImporter.css";

pdfjsLib.GlobalWorkerOptions.workerSrc = pdfWorkerUrl;

const IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp"];
const MAX_BYTES = 15 * 1024 * 1024;
const MAX_PDF_PAGES = 5;

const FIELD_META = [
  ["ph_value", "Measured pH", "Numeric value"],
  ["organic_carbon_value", "Organic carbon numeric value", "Numeric value"],
  ["nitrogen_value", "Nitrogen numeric value", "Numeric value"],
  ["ph_category", "pH category", "Category"],
  ["organic_carbon_category", "Organic carbon category", "Category"],
  ["nitrogen_category", "Nitrogen category", "Category"],
  ["phosphorus_category", "Phosphorus category", "Category"],
  ["potassium_category", "Potassium category", "Category"],
  ["sulfur_category", "Sulfur category", "Category"],
  ["zinc_category", "Zinc category", "Category"],
  ["boron_category", "Boron category", "Category"],
  ["iron_category", "Iron category", "Category"],
  ["manganese_category", "Manganese category", "Category"],
  ["copper_category", "Copper category", "Category"],
];

function cleanLines(text) {
  return String(text || "")
    .replace(/\r/g, "\n")
    .split("\n")
    .map((line) => line.replace(/[|]/g, " ").replace(/\s+/g, " ").trim())
    .filter(Boolean);
}

function findNumeric(lines, labelRegex, { min = 0, max = Infinity } = {}) {
  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const match = labelRegex.exec(line);
    if (!match) continue;
    const afterLabel = line.slice(match.index + match[0].length);
    const numberMatch = afterLabel.match(/^[^\d+-]{0,36}([+-]?\d+(?:[.,]\d+)?)/);
    let raw = numberMatch?.[1];
    if (!raw && i + 1 < lines.length) {
      const next = lines[i + 1];
      const nextMatch = next.match(/^\s*([+-]?\d+(?:[.,]\d+)?)(?:\s|$)/);
      if (nextMatch && next.length < 60) raw = nextMatch[1];
    }
    if (!raw) continue;
    const value = Number(raw.replace(",", "."));
    if (Number.isFinite(value) && value >= min && value <= max) {
      return { value: String(value), sourceLine: line };
    }
  }
  return null;
}

function ratingFromText(text, levels = "five") {
  const upper = String(text || "").toUpperCase().replace(/[_-]/g, " ");
  const fullMatches = [
    [/(?:VERY\s*LOW|VERYLOW)/, "VL"],
    [/(?:VERY\s*HIGH|VERYHIGH)/, "VH"],
    [/\bLOW\b/, "L"],
    [/\bMEDIUM\b|\bMODERATE\b/, "M"],
    [/\bHIGH\b/, "H"],
  ];
  for (const [regex, value] of fullMatches) {
    if (regex.test(upper)) {
      if (levels === "three" && (value === "VL" || value === "VH")) continue;
      return value;
    }
  }
  // Compact category codes are accepted only when they occur after a delimiter,
  // a number, or an explicit rating/category/grade cue, reducing accidental matches.
  const shortMatch = upper.match(/(?:RATING|CATEGORY|GRADE)\s*[:=\-]?\s*(VL|VH|V\s*L|V\s*H|L|M|H)\b|(?:\d+(?:[.,]\d+)?)\s+(VL|VH|V\s*L|V\s*H|L|M|H)\s*$/);
  const code = shortMatch?.[1] || shortMatch?.[2];
  if (code) {
    const compact = code.replace(/\s/g, "");
    if (levels === "three" && (compact === "VL" || compact === "VH")) return null;
    if (["VL", "VH", "L", "M", "H"].includes(compact)) return compact;
  }
  return null;
}

function categoryFromLines(lines, keywordRegex, { levels = "five", allowNeighbour = true } = {}) {
  for (let i = 0; i < lines.length; i += 1) {
    if (!keywordRegex.test(lines[i])) continue;
    const candidates = [lines[i]];
    if (allowNeighbour && i + 1 < lines.length) candidates.push(lines[i + 1]);
    // Only inspect one adjacent line: this is a suggestion, and the user confirms it.
    for (const candidate of candidates) {
      const value = ratingFromText(candidate, levels);
      if (value) return { value, sourceLine: candidate };
    }
  }
  return null;
}

function parseSoilReport(text) {
  const lines = cleanLines(text);
  const extracted = {};
  const sources = {};

  const numericFields = [
    ["ph_value", /\bp\s*h\b/i, { min: 0, max: 14 }],
    ["organic_carbon_value", /\b(?:organic\s*carbon|org\.?\s*carbon|oc)\b/i, { min: 0, max: 100 }],
    ["nitrogen_value", /\b(?:available\s+nitrogen|nitrogen|nitro\.?|n)\b/i, { min: 0, max: 1e9 }],
  ];
  for (const [key, regex, limits] of numericFields) {
    const found = findNumeric(lines, regex, limits);
    if (found) {
      extracted[key] = found.value;
      sources[key] = found.sourceLine;
    }
  }

  const phCategoryOptions = [
    [/MODERATELY\s+ALKALINE/i, "Moderately Alkaline"],
    [/NEUTRAL/i, "Neutral"],
    [/SLIGHTLY\s+ACID(?:IC)?/i, "Slightly acidic"],
    [/STRONGLY\s+ALKALINE/i, "Strongly Alkaline"],
    [/HIGHLY\s+ACID(?:IC)?/i, "Highly Acidic"],
    [/MODERATELY\s+ACID(?:IC)?/i, "Moderately acidic"],
  ];
  for (let i = 0; i < lines.length; i += 1) {
    if (!/\bp\s*h\b|acidity|alkaline/i.test(lines[i])) continue;
    const match = phCategoryOptions.find(([regex]) => regex.test(lines[i]) || (lines[i + 1] && regex.test(lines[i + 1])));
    if (match) {
      extracted.ph_category = match[1];
      sources.ph_category = lines[i];
      break;
    }
  }

  const categoryFields = [
    ["organic_carbon_category", /\b(?:organic\s*carbon|org\.?\s*carbon|oc)\b/i, "five"],
    ["nitrogen_category", /\b(?:available\s+nitrogen|nitrogen|nitro\.?|n)\b/i, "five"],
    ["phosphorus_category", /\b(?:phosphorus|phosphate|(?<![a-z])p(?![a-z]))\b/i, "five"],
    ["potassium_category", /\b(?:potassium|(?<![a-z])k(?![a-z]))\b/i, "potassium"],
    ["sulfur_category", /\b(?:sulfur|sulphur|(?<![a-z])s(?![a-z]))\b/i, "three"],
    ["zinc_category", /\b(?:zinc|(?<![a-z])zn(?![a-z]))\b/i, "three"],
    ["boron_category", /\b(?:boron|(?<![a-z])b(?![a-z]))\b/i, "three"],
    ["iron_category", /\b(?:iron|(?<![a-z])fe(?![a-z]))\b/i, "three"],
    ["manganese_category", /\b(?:manganese|(?<![a-z])mn(?![a-z]))\b/i, "three"],
    ["copper_category", /\b(?:copper|(?<![a-z])cu(?![a-z]))\b/i, "three"],
  ];
  for (const [key, regex, levelType] of categoryFields) {
    const found = categoryFromLines(lines, regex, { levels: levelType === "potassium" ? "five" : levelType });
    if (found) {
      let value = found.value;
      // The trained dataset's potassium vocabulary has VL/L/M/H/VH in its dictionary,
      // but the observed workbook had no VL. Restrict to API-supported options.
      if (key === "potassium_category" && !["L", "M", "H", "VH"].includes(value)) continue;
      if (key === "sulfur_category" && !["L", "M", "H"].includes(value)) continue;
      if (["zinc_category", "boron_category", "iron_category", "manganese_category", "copper_category"].includes(key) && !["L", "M", "H"].includes(value)) continue;
      extracted[key] = value;
      sources[key] = found.sourceLine;
    }
  }

  const fields = {};
  for (const [key] of FIELD_META) {
    if (Object.prototype.hasOwnProperty.call(extracted, key)) fields[key] = extracted[key];
  }
  return { fields, sources, text: String(text || ""), linesFound: lines.length };
}

async function canvasFromPdfPage(page, scale = 1.6) {
  const viewport = page.getViewport({ scale });
  const canvas = document.createElement("canvas");
  canvas.width = Math.ceil(viewport.width);
  canvas.height = Math.ceil(viewport.height);
  const context = canvas.getContext("2d", { alpha: false });
  if (!context) throw new Error("Could not create a canvas for PDF OCR.");
  await page.render({ canvasContext: context, viewport }).promise;
  return canvas;
}

async function extractPdfText(file, worker, setProgress) {
  const bytes = new Uint8Array(await file.arrayBuffer());
  const loadingTask = pdfjsLib.getDocument({ data: bytes });
  let pdf;

  try {
    pdf = await loadingTask.promise;
    const totalPages = pdf.numPages;
    const pageCount = Math.min(totalPages, MAX_PDF_PAGES);
    const texts = [];
    let pagesOcr = 0;

    for (let pageNumber = 1; pageNumber <= pageCount; pageNumber += 1) {
      setProgress(`Reading PDF page ${pageNumber} of ${pageCount}â€¦`);
      const page = await pdf.getPage(pageNumber);
      const textContent = await page.getTextContent();
      const embeddedText = textContent.items
        .map((item) => ("str" in item ? item.str : ""))
        .join(" ")
        .trim();

      if (embeddedText.length >= 30) {
        texts.push(embeddedText);
      } else {
        const canvas = await canvasFromPdfPage(page);
        const result = await worker.recognize(canvas);
        texts.push(result.data.text || "");
        pagesOcr += 1;
        // Release the temporary canvas backing store after OCR.
        canvas.width = 0;
        canvas.height = 0;
      }

      page.cleanup?.();
    }

    return {
      text: texts.join("\n"),
      warning: totalPages > MAX_PDF_PAGES
        ? `Only the first ${MAX_PDF_PAGES} pages were inspected. If the nutrient table is later in the PDF, upload that page separately as an image.`
        : null,
      pagesOcr,
    };
  } finally {
    // getDocument() returns a PDFDocumentLoadingTask. Destroy that task,
    // not the PDFDocumentProxy returned by loadingTask.promise.
    await loadingTask.destroy().catch(() => {});
  }
}
export default function SoilReportImporter({ onApply }) {
  const inputRef = useRef(null);
  const [file, setFile] = useState(null);
  const [status, setStatus] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [parsed, setParsed] = useState(null);
  const [progress, setProgress] = useState(0);
  const [pdfWarning, setPdfWarning] = useState("");

  function chooseFile(nextFile) {
    setError(""); setStatus(""); setParsed(null); setProgress(0); setPdfWarning("");
    if (!nextFile) { setFile(null); return; }
    const isPdf = nextFile.type === "application/pdf" || nextFile.name.toLowerCase().endsWith(".pdf");
    if (!isPdf && !IMAGE_TYPES.includes(nextFile.type)) {
      setError("Choose a JPG, PNG, WEBP image or PDF soil report."); setFile(null); return;
    }
    if (nextFile.size > MAX_BYTES) {
      setError("The report must be 15 MB or smaller."); setFile(null); return;
    }
    setFile(nextFile);
  }

  async function readReport() {
    if (!file) { setError("Choose a soil report first."); return; }
    setBusy(true); setError(""); setParsed(null); setProgress(0); setStatus("Preparing OCR…"); setPdfWarning("");
    let worker;
    try {
      worker = await createWorker("eng", 1, {
        logger: (message) => {
          if (message.status === "recognizing text" && Number.isFinite(message.progress)) {
            setProgress(Math.round(message.progress * 100));
            setStatus(`Reading text… ${Math.round(message.progress * 100)}%`);
          } else if (message.status) setStatus(message.status.replace(/_/g, " "));
        },
      });

      let text = "";
      if (file.type === "application/pdf" || file.name.toLowerCase().endsWith(".pdf")) {
        const pdfResult = await extractPdfText(file, worker, setStatus);
        text = pdfResult.text;
        setPdfWarning(pdfResult.warning || "");
      } else {
        setStatus("Recognizing text in the image…");
        const result = await worker.recognize(file);
        text = result.data.text || "";
      }

      if (!text.trim()) throw new Error("No text could be read. Try a sharper, well-lit report image or enter values manually.");
      const result = parseSoilReport(text);
      setParsed(result);
      const found = Object.keys(result.fields).length;
      setProgress(100);
      setStatus(`Read complete — ${found} of ${FIELD_META.length} fields suggested`);
      if (found === 0) {
        setError("Text was detected, but no supported nutrient fields were confidently recognized. Review the extracted text below and use manual entry for the values.");
      }
    } catch (err) {
      setError(err?.message || "Could not read this report. Try an image or enter values manually.");
      setStatus("");
    } finally {
      if (worker) await worker.terminate().catch(() => {});
      setBusy(false);
    }
  }

  function applyValues() {
    if (!parsed || !Object.keys(parsed.fields).length) return;
    onApply(parsed.fields, parsed.sources || {});
    setStatus("Suggested values copied into the form. Review every field before prediction.");
  }

  return (
    <section className="soil-report-importer">
      <div className="sri-heading">
        <div className="sri-icon">⇧</div>
        <div className="sri-title-wrap">
          <h3>Upload soil health card</h3>
          <p>Read a report and prefill any values the OCR can recognize. You only need to complete or correct missing fields.</p>
        </div>
        <span className="sri-tag">AUTO-FILL</span>
      </div>

      <div className="sri-upload-row">
        <input
          ref={inputRef}
          className="sri-file-input"
          type="file"
          accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
          onChange={(event) => chooseFile(event.target.files?.[0] || null)}
        />
        <button type="button" className="sri-choose" onClick={() => inputRef.current?.click()} disabled={busy}>Choose report</button>
        <div className="sri-selected-file">
          {file ? <><strong>{file.name}</strong><span>{(file.size / 1024 / 1024).toFixed(2)} MB</span></> : <span>JPG, PNG, WEBP or PDF · max 15 MB</span>}
        </div>
        <button type="button" className="sri-read" onClick={readReport} disabled={busy || !file}>{busy ? "Reading…" : "Read report"}</button>
      </div>

      <div className="sri-privacy-note">OCR runs in your browser. On first use, the OCR engine and English language resources may download from their configured CDN. Your report file is sent to the AgriScanAI API only if you separately submit a prediction; this reader does not upload the file to FastAPI.</div>

      {busy && <div className="sri-progress-wrap"><div className="sri-progress"><span style={{ width: `${progress}%` }} /></div><span>{status || "Processing…"}</span></div>}
      {!busy && status && <div className="sri-status">{status}</div>}
      {pdfWarning && <div className="sri-warning">{pdfWarning}</div>}
      {error && <div className="sri-error" role="alert">{error}</div>}

      {parsed && Object.keys(parsed.fields).length > 0 && (
        <div className="sri-detected">
          <div className="sri-detected-head">
            <div><strong>{Object.keys(parsed.fields).length} suggested field(s)</strong><p>These are OCR guesses. Confirm every applied value against the original report.</p></div>
            <button type="button" className="sri-apply" onClick={applyValues}>Apply detected values ↓</button>
          </div>
          <div className="sri-table-wrap">
            <table className="sri-table">
              <thead><tr><th>Field</th><th>Detected value</th><th>OCR source text</th></tr></thead>
              <tbody>
                {FIELD_META.filter(([key]) => parsed.fields[key] !== undefined).map(([key, label]) => (
                  <tr key={key}><td>{label}</td><td><strong>{parsed.fields[key]}</strong></td><td>{parsed.sources[key] || "Detected in report"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {parsed?.text && <details className="sri-raw-text"><summary>Review all recognized text</summary><pre>{parsed.text}</pre></details>}
    </section>
  );
}

