import { useEffect, useState } from "react";
import { fetchHealth, type HealthResponse } from "./api/health";
import { CityViewer } from "./components/CityViewer";

type ConnectionState = "loading" | "connected" | "disconnected";

export default function App() {
  const [connection, setConnection] = useState<ConnectionState>("loading");
  const [health, setHealth] = useState<HealthResponse | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((payload) => {
        setHealth(payload);
        setConnection("connected");
      })
      .catch(() => setConnection("disconnected"));
    return () => controller.abort();
  }, []);

  const databaseLabel = health?.database === "connected"
    ? "Atlas connected"
    : health?.database === "not_configured"
      ? "Atlas not configured"
      : health?.database === "unavailable"
        ? "Atlas unavailable"
        : "Database status pending";

  return (
    <main className="app-frame">
      <header className="topbar">
        <div className="brand-lockup">
          <div className="brand-icon" aria-hidden="true"><span /></div>
          <div>
            <strong>FIELD<span className="brand-light">/TWIN</span></strong>
            <small>URBAN RESILIENCE PLATFORM</small>
          </div>
        </div>
        <div className="topbar-center">
          <span className="live-dot" />
          <span>FLOOD OPERATIONS</span>
          <span className="divider" />
          <span className="muted">RESEARCH PROTOTYPE</span>
        </div>
        <div className="service-status" aria-live="polite">
          <span className={`status-led ${connection}`} />
          <span>{connection === "connected" ? "API ONLINE" : connection === "loading" ? "CONNECTING" : "API OFFLINE"}</span>
        </div>
      </header>

      <div className="workspace">
        <section className="main-column">
          <div className="page-heading">
            <div>
              <p className="eyebrow">CITY DIGITAL TWIN <span>/</span> OVERVIEW</p>
              <h1>Flood scenario workspace</h1>
              <p className="subtitle">Explore real geography and evaluate hypothetical flood conditions.</p>
            </div>
            <div className="scenario-badge"><span /> HYPOTHETICAL MODE</div>
          </div>
          <CityViewer />
          <div className="bottom-strip">
            <div className="strip-icon">⌖</div>
            <div>
              <strong>Ready for a study area</strong>
              <span>Geographical layers and impact analytics will be populated from configured data providers.</span>
            </div>
            <span className="phase-tag">FOUNDATION PHASE</span>
          </div>
        </section>

        <aside className="control-panel">
          <div className="panel-heading">
            <div>
              <span className="eyebrow">CONTROL DESK</span>
              <h2>Situation</h2>
            </div>
            <span className="panel-index">01</span>
          </div>

          <section className="panel-section">
            <div className="section-title"><span className="section-mark weather-mark">◌</span><h3>Live conditions</h3></div>
            <div className="empty-card">
              <span className="muted-icon">⌁</span>
              <strong>Weather feed not connected</strong>
              <p>Current observations and forecasts will be labelled separately when the provider adapter is configured.</p>
              <span className="source-label">SOURCE · OPEN-METEO · PENDING</span>
            </div>
          </section>

          <section className="panel-section">
            <div className="section-title"><span className="section-mark risk-mark">◈</span><h3>Area risk</h3></div>
            <div className="risk-card">
              <div className="risk-empty"><span>—</span><small>NO AREA SELECTED</small></div>
              <p>Risk category requires a selected study area and available environmental inputs.</p>
            </div>
          </section>

          <section className="panel-section scenario-section">
            <div className="section-title"><span className="section-mark scenario-mark">✳</span><h3>Scenario setup</h3></div>
            <div className="field-label">DISASTER TYPE</div>
            <button className="select-field" disabled><span>Urban flooding</span><span>⌄</span></button>
            <div className="field-label">RAINFALL INTENSITY</div>
            <div className="input-placeholder"><span>Set after area and model are configured</span><span>mm/h</span></div>
            <button className="run-button" disabled><span>▶</span> Configure study area first</button>
            <p className="scenario-note">Scenario output will be labelled hypothetical and will not represent a verified forecast.</p>
          </section>

          <div className="database-card">
            <div className={`db-indicator ${health?.database === "connected" ? "ready" : ""}`} />
            <div><strong>{databaseLabel}</strong><span>SCENARIO STORAGE</span></div>
            <span className="database-chevron">›</span>
          </div>
        </aside>
      </div>
      <footer className="footer"><span>URBAN FLOOD DIGITAL TWIN</span><span>PROTOTYPE · OUTPUTS REQUIRE VALIDATION</span></footer>
    </main>
  );
}
