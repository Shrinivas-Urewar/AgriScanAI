import { useEffect, useState } from "react";
import CropGap from "./pages/CropGap.jsx";
import History from "./pages/History.jsx";
import DiseasePrediction from "./pages/DiseasePrediction.jsx";
import FertilizerRecommendation from "./pages/FertilizerRecommendation.jsx";
import SoilFertility from "./pages/SoilFertility.jsx";
import FieldAnalysis from "./pages/FieldAnalysis.jsx";
import FarmChatbot from "./components/FarmChatbot.jsx";
import FarmerAccount from "./components/FarmerAccount.jsx";
import { getProfile } from "./services/authApi.js";

const navigation = [
  { label: "Overview", icon: "▦", description: "Project overview" },
  { label: "Crop Gap Detection", icon: "⌁", description: "UAV image analysis" },
  { label: "Disease Prediction", icon: "✳", description: "Planned module" },
  { label: "Fertilizer Recommendation", icon: "♧", description: "Planned module" },
  { label: "Soil Fertility", icon: "◈", description: "Planned module" },
  { label: "Field Analysis", icon: "⌖", description: "Planned module" },
  { label: "History", icon: "◷", description: "Analysis history" },
];

export default function App() {
  const [active, setActive] = useState("Crop Gap Detection");
  const [farmer, setFarmer] = useState(null);
  const [authLoading, setAuthLoading] = useState(true);

  useEffect(() => { getProfile().then(setFarmer).catch(() => {}).finally(() => setAuthLoading(false)); }, []);

  if (authLoading) return <div className="auth-loading">Loading AgriScanAI…</div>;
  if (!farmer) return <div className="auth-page"><div className="auth-page-brand"><div className="brand-mark">A</div><div><div className="brand-name">AgriScan<span>AI</span></div><div className="brand-subtitle">SMART AGRICULTURE</div></div></div><div className="auth-page-copy"><div className="section-kicker">PRIVATE FARM WORKSPACE</div><h1>Sign in to access your farm tools and history.</h1><p>Your analyses and saved reports are available only to your farmer account.</p><FarmerAccount farmer={null} onSignedIn={setFarmer} onSignedOut={() => {}} onProfileUpdated={setFarmer} /></div></div>;

  return (
    <div className="app-shell">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark">A</div>
          <div>
            <div className="brand-name">AgriScan<span>AI</span></div>
            <div className="brand-subtitle">SMART AGRICULTURE</div>
          </div>
        </div>

        <div className="nav-label">WORKSPACE</div>
        <nav className="nav-list">
          {navigation.map((item) => (
            <button
              className={`nav-item ${active === item.label ? "active" : ""}`}
              key={item.label}
              onClick={() => setActive(item.label)}
              type="button"
            >
              <span className="nav-icon">{item.icon}</span>
              <span>{item.label}</span>
              {item.label === "Crop Gap Detection" && <span className="nav-dot" />}
            </button>
          ))}
        </nav>

        <div className="sidebar-bottom">
          <div className="status-indicator" />
          <div>
            <strong>Prototype environment</strong>
            <span>YOLO11n · Maize</span>
          </div>
        </div>
      </aside>

      <main className="main-area">
        <header className="topbar">
          <div>
            <div className="eyebrow">AGRISCANAI / WORKSPACE</div>
            <div className="topbar-title">{active}</div>
          </div>
          <div className="topbar-actions"><div className="api-pill"><span className="status-indicator" /> Local API</div><FarmerAccount farmer={farmer} onSignedIn={setFarmer} onSignedOut={() => setFarmer(null)} onProfileUpdated={setFarmer} /></div>
        </header>

        {active === "Crop Gap Detection" ? (
          <CropGap />
        ) : active === "Overview" ? (
          <section className="placeholder-page">
            <div className="section-kicker">PROJECT WORKSPACE</div>
            <h1>Welcome to AgriScanAI</h1>
            <p>Analyze UAV imagery to detect plants and review possible crop-gap intervals.</p>
            <button className="primary-button" onClick={() => setActive("Crop Gap Detection")}>
              Open Crop Gap Detection <span>→</span>
            </button>
            <div className="notice-card">
              <strong>Current capability</strong>
              <p>Maize plant detection and heuristic crop-gap candidates are available. Other modules are placeholders until their models and services are integrated.</p>
            </div>
          </section>
        ) : active === "History" ? (
          <History />
        ) : active === "Disease Prediction" ? (
          <DiseasePrediction />
        ) : active === "Fertilizer Recommendation" ? (
          <FertilizerRecommendation />
        ) : active === "Soil Fertility" ? (
          <SoilFertility />
        ) : active === "Field Analysis" ? (
          <FieldAnalysis />
        ) : (
          <section className="placeholder-page">
            <div className="section-kicker">MODULE STATUS</div>
            <h1>{active}</h1>
            <p>This module is reserved in the existing AgriScanAI navigation. Its implementation has not been connected yet.</p>
            <div className="notice-card">
              <strong>Not connected yet</strong>
              <p>We will integrate this module after the crop-gap workflow and shared application structure are stable.</p>
            </div>
            <button className="secondary-button" onClick={() => setActive("Crop Gap Detection")}>
              Return to Crop Gap Detection
            </button>
          </section>
        )}
      </main>
      <FarmChatbot />
    </div>
  );
}
