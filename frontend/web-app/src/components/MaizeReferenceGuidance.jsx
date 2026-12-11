import "./MaizeReferenceGuidance.css";

const nutrientTargets = [
  { key: "N", label: "Nitrogen (N)", amount: 120, unit: "kg/ha" },
  { key: "P₂O₅", label: "Phosphate (P₂O₅)", amount: 60, unit: "kg/ha" },
  { key: "K₂O", label: "Potash (K₂O)", amount: 40, unit: "kg/ha" },
];

const schedule = [
  {
    timing: "At sowing",
    nitrogen: "60 kg N/ha (half)",
    phosphorus: "60 kg P₂O₅/ha (full dose)",
    potassium: "40 kg K₂O/ha (full dose)",
  },
  {
    timing: "30 days after sowing",
    nitrogen: "30 kg N/ha",
    phosphorus: "No additional dose specified in this reference",
    potassium: "No additional dose specified in this reference",
  },
  {
    timing: "50 days after sowing",
    nitrogen: "30 kg N/ha",
    phosphorus: "No additional dose specified in this reference",
    potassium: "No additional dose specified in this reference",
  },
];

export default function MaizeReferenceGuidance() {
  return (
    <section className="maize-reference" aria-labelledby="maize-reference-title">
      <div className="maize-reference-header">
        <div>
          <div className="section-kicker">AGRONOMIC REFERENCE</div>
          <h2 id="maize-reference-title">Maize nutrient reference — Kharif season</h2>
          <p>
            General baseline from the ICAR Kharif Agro-Advisory for Farmers 2025.
            This is separate from the experimental ML label predictions.
          </p>
        </div>
        <span className="maize-reference-badge">Reference only</span>
      </div>

      <div className="maize-nutrient-targets">
        {nutrientTargets.map((item) => (
          <article className="maize-target-card" key={item.key}>
            <span>{item.label}</span>
            <strong>{item.amount}</strong>
            <small>{item.unit} of nutrient</small>
          </article>
        ))}
      </div>

      <div className="maize-schedule-wrap">
        <h3>Application timing in this reference</h3>
        <div className="maize-schedule-table">
          <table>
            <thead>
              <tr>
                <th>Timing</th>
                <th>Nitrogen</th>
                <th>Phosphate</th>
                <th>Potash</th>
              </tr>
            </thead>
            <tbody>
              {schedule.map((row) => (
                <tr key={row.timing}>
                  <td>{row.timing}</td>
                  <td>{row.nitrogen}</td>
                  <td>{row.phosphorus}</td>
                  <td>{row.potassium}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="maize-reference-warning">
        <strong>Do not treat this as a personalized fertilizer prescription.</strong>
        <p>
          Actual nutrient needs depend on soil-test results, season, irrigation,
          variety/hybrid, previous crop, and locally calibrated recommendations.
          This Kharif reference may not fit every maize field in Maharashtra. Prefer
          a current soil-test-based recommendation from your local Krishi Vigyan
          Kendra or agricultural university. These are nutrient amounts, not kilograms
          of urea, DAP, SSP, or MOP product.
        </p>
      </div>

      <div className="maize-reference-sources">
        <span>Reference sources</span>
        <a
          href="https://icar.org.in/sites/default/files/Circulars/ICAR%20En-Kharif%20Agro-Advisories%20for%20Farmers%202025.pdf"
          target="_blank"
          rel="noreferrer"
        >
          ICAR Kharif Agro-Advisory 2025 ↗
        </a>
        <a
          href="https://www.pib.gov.in/PressReleasePage.aspx?PRID=2244397&lang=1&reg=3"
          target="_blank"
          rel="noreferrer"
        >
          Government of India: soil-test-based balanced fertilization ↗
        </a>
      </div>
    </section>
  );
}
