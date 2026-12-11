$ErrorActionPreference = 'Stop'

$relativePath = 'frontend\web-app\src\components\SoilReportImporter.jsx'
$path = Join-Path (Get-Location) $relativePath

if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
    throw "Cannot find $relativePath. Run this script from the AgriScanAI project root."
}

$content = Get-Content -LiteralPath $path -Raw -Encoding UTF8
$pattern = '(?s)async function extractPdfText\(file, worker, setProgress\)\s*\{.*?\}\s*(?=export default function SoilReportImporter)'

$newFunction = @'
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
      setProgress(`Reading PDF page ${pageNumber} of ${pageCount}…`);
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

'@

$regex = [regex]::new($pattern)
$matches = $regex.Matches($content)
if ($matches.Count -ne 1) {
    throw "Expected exactly one extractPdfText function before SoilReportImporter; found $($matches.Count). No file changed."
}

$backup = "$path.bak-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
Copy-Item -LiteralPath $path -Destination $backup
$evaluator = [System.Text.RegularExpressions.MatchEvaluator]{ param($match) return $newFunction }
$updated = $regex.Replace($content, $evaluator, 1)
Set-Content -LiteralPath $path -Value $updated -Encoding UTF8

Write-Host "Fixed PDF.js cleanup in SoilReportImporter.jsx" -ForegroundColor Green
Write-Host "Backup saved to: $backup"
Write-Host "Next: restart Vite and retry the same PDF."
