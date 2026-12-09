import { useCallback, useEffect, useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { downloadAssamScenarioExample, downloadAssamScenarioTemplate, getAssamBacktest, getAssamFeatureInventory, getAssamHistory, getAssamModelInfo, getAssamScenarioExample, getAssamStationPerformance, getAssamStations, validateAssamScenario, type AssamBacktest, type AssamFeatureInventory, type AssamModelInfo, type AssamObservation, type AssamScenario, type AssamStation, type StationPerformance } from "../api/assam";
import { fetchHealth } from "../api/health";
import { AssamMap } from "./AssamMap";

type Tab = "Overview" | "3D Map" | "River Stations" | "Predictions" | "Historical Analysis" | "Model Performance" | "Model Features" | "Scenario Lab";
const tabs: Tab[] = ["Overview", "3D Map", "River Stations", "Predictions", "Historical Analysis", "Model Performance", "Model Features", "Scenario Lab"];
const targets = ["target_above_warning_24h", "target_above_danger_24h", "target_above_warning_48h", "target_above_danger_48h"];
const targetLabel = (target: string) => `${target.includes("warning") ? "Warning" : "Danger"} · D+${target.endsWith("24h") ? "1" : "2"}`;

export function AssamTwin() {
  const [tab, setTab] = useState<Tab>("Overview");
  const [stations, setStations] = useState<AssamStation[]>([]);
  const [selectedCode, setSelectedCode] = useState("");
  const [history, setHistory] = useState<AssamObservation[]>([]);
  const [modelInfo, setModelInfo] = useState<AssamModelInfo | null>(null);
  const [featureInventory, setFeatureInventory] = useState<AssamFeatureInventory | null>(null);
  const [scenarioResult, setScenarioResult] = useState<AssamScenario | null>(null);
  const [scenarioHistory, setScenarioHistory] = useState<AssamScenario[]>([]);
  const [scenarioFile, setScenarioFile] = useState("");
  const [scenarioBusy, setScenarioBusy] = useState(false);
  const [backtest, setBacktest] = useState<AssamBacktest | null>(null);
  const [stationPerformance, setStationPerformance] = useState<StationPerformance | null>(null);
  const [performanceTarget, setPerformanceTarget] = useState(targets[0]);
  const [target, setTarget] = useState(targets[0]);
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [search, setSearch] = useState("");
  const [apiState, setApiState] = useState<"loading" | "ready" | "offline">("loading");
  const [databaseState, setDatabaseState] = useState<"checking" | "connected" | "not_configured" | "unavailable">("checking");
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const selected = stations.find((station) => station.station_code === selectedCode) ?? null;
  const latest = history.at(-1) ?? null;
  const observedState = !latest || latest.level_max === null ? "unknown" : latest.danger_level !== null && latest.level_max >= latest.danger_level ? "danger" : latest.warning_level !== null && latest.level_max >= latest.warning_level ? "warning" : "normal";
  const onSelect = useCallback((code: string) => setSelectedCode(code), []);

  useEffect(() => {
    const controller = new AbortController();
    Promise.all([getAssamStations(controller.signal), getAssamModelInfo(controller.signal)])
      .then(([stationResponse, models]) => {
        setStations(stationResponse.stations);
        setSelectedCode((current) => current || stationResponse.stations[0]?.station_code || "");
        setModelInfo(models);
        setApiState("ready");
      })
      .catch(() => setApiState("offline"));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (tab !== "Model Features") return;
    const controller = new AbortController();
    getAssamFeatureInventory(controller.signal).then(setFeatureInventory).catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [tab]);

  useEffect(() => {
    const controller = new AbortController();
    fetchHealth(controller.signal)
      .then((health) => setDatabaseState(health.database))
      .catch(() => setDatabaseState("unavailable"));
    return () => controller.abort();
  }, []);

  useEffect(() => {
    if (!selectedCode) return;
    const controller = new AbortController();
    setHistory([]);
    setBacktest(null);
    setMessage("");
    getAssamHistory(selectedCode, controller.signal)
      .then((result) => setHistory(result.records))
      .catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [selectedCode]);

  useEffect(() => {
    if (tab !== "Model Performance" || !modelInfo?.inference_artifacts_available) return;
    const controller = new AbortController();
    getAssamStationPerformance(performanceTarget, controller.signal)
      .then(setStationPerformance)
      .catch((error: Error) => setMessage(error.message));
    return () => controller.abort();
  }, [tab, performanceTarget, modelInfo?.inference_artifacts_available]);

  const filteredStations = useMemo(() => stations.filter((station) => `${station.station_name} ${station.station_code} ${station.river_name ?? ""}`.toLowerCase().includes(search.toLowerCase())), [stations, search]);
  const historyChart = useMemo(() => history.map((row) => ({ ...row, shortDate: row.date.slice(0, 10) })), [history]);

  const runBacktest = async () => {
    if (!selectedCode) return;
    setBusy(true);
    setMessage("");
    try {
      setBacktest(await getAssamBacktest(selectedCode, target, dateFrom || undefined, dateTo || undefined));
    } catch (error) {
      setMessage(error instanceof Error ? error.message : "Backtest request failed.");
      setBacktest(null);
    } finally {
      setBusy(false);
    }
  };

  const keepScenario = (result: AssamScenario) => {
    setScenarioResult(result);
    setScenarioHistory((current) => [result, ...current].slice(0, 10));
  };
  const runScenarioExample = async (name: "normal" | "emergency") => {
    setScenarioBusy(true); setMessage("");
    try { keepScenario(await getAssamScenarioExample(name)); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Could not load scenario example."); }
    finally { setScenarioBusy(false); }
  };
  const uploadScenario = async (event: React.ChangeEvent<HTMLInputElement>) => {
    const file = event.target.files?.[0]; if (!file) return;
    setScenarioFile(file.name); setScenarioBusy(true); setMessage("");
    try { keepScenario(await validateAssamScenario(await file.text())); }
    catch (error) { setMessage(error instanceof Error ? error.message : "Scenario CSV validation failed."); }
    finally { setScenarioBusy(false); event.target.value = ""; }
  };

  const title = tab === "Overview" ? "Assam river-stage twin" : tab;
  return (
    <main className="assam-app">
      <header className="assam-topbar">
        <div className="brand-lockup"><div className="brand-icon" aria-hidden="true"><span /></div><div><strong>FIELD<span className="brand-light">/TWIN</span></strong><small>RIVER-STAGE RESEARCH SYSTEM</small></div></div>
        <div className="region-lockup"><span className="region-dot" />ASSAM · BRAHMAPUTRA BASIN CONTEXT <i /> RETROSPECTIVE RESEARCH</div>
        <div className={`api-pill ${apiState}`}><span />{apiState === "ready" ? "LOCAL API READY" : apiState === "loading" ? "LOADING DATA" : "API OFFLINE"}</div>
        <div className={`api-pill database ${databaseState}`} title="MongoDB status from the local API; CSV-backed dashboard features remain available independently."><span />DB {databaseState === "checking" ? "CHECKING" : databaseState.replace("_", " ").toUpperCase()}</div>
      </header>
      <nav className="assam-nav" aria-label="Assam dashboard sections">
        {tabs.map((item) => <button key={item} className={tab === item ? "active" : ""} onClick={() => setTab(item)}>{item}</button>)}
      </nav>
      <div className="assam-content">
        <div className="assam-heading"><div><span className="eyebrow">ASSAM STATION NETWORK <b>/</b> {tab.toUpperCase()}</span><h1>{title}</h1><p>Daily river-stage threshold research. Station status applies to its gauge record only, never to nearby land.</p></div><span className="scope-tag">NOT AN OPERATIONAL FORECAST</span></div>

        {apiState === "offline" ? <div className="notice notice-error">The local API is unavailable. Start the backend to load the Assam data and model evaluation.</div> : null}
        {message ? <div className="notice">{message}</div> : null}

        {tab === "Overview" && <section className="overview-grid">
          <div className="overview-main">
            <div className="metric-grid">
              <Metric label="STATION CODES" value={stations.length.toString()} detail="Exact code identities retained" />
              <Metric label="COORDINATE CHECKS" value={`${stations.filter((s) => s.mappable).length}/${stations.length}`} detail="Source tables agree; datum metadata absent" />
              <Metric label="LIVE OBSERVATIONS" value="—" detail="No operational feed connected" />
              <Metric label="LIVE WARNINGS" value="—" detail="Not calculated from the archive" />
            </div>
            <div className="map-panel"><div className="section-head"><div><span className="eyebrow">GEOGRAPHIC CONTEXT</span><h2>Assam gauge locations</h2></div><button className="text-button" onClick={() => setTab("3D Map")}>Open 3D map →</button></div><AssamMap stations={stations} selectedCode={selectedCode} observedState={observedState} onSelect={onSelect} /></div>
            <div className="panel-card"><div className="section-head"><div><span className="eyebrow">STATION HISTORY</span><h2>{selected?.station_name ?? "Select a station"}</h2></div>{latest && <span className="data-date">ARCHIVE · {latest.date}</span>}</div><LevelChart rows={historyChart} /></div>
          </div>
          <aside className="detail-column"><StationPicker stations={filteredStations} selectedCode={selectedCode} search={search} setSearch={setSearch} onSelect={onSelect} /><StationDetails station={selected} latest={latest} historyCount={history.length} observedState={observedState} /><OperationalCard /><ModelSummary modelInfo={modelInfo} /></aside>
        </section>}

        {tab === "3D Map" && <div className="map-page-grid"><div className="map-panel map-panel-tall"><div className="section-head"><div><span className="eyebrow">3D GEOGRAPHIC VIEW</span><h2>Assam administrative context & gauge points</h2></div><button className="text-button" onClick={() => setTab("River Stations")}>Station directory →</button></div><AssamMap stations={stations} selectedCode={selectedCode} observedState={observedState} onSelect={onSelect} /></div><aside className="detail-column"><StationPicker stations={filteredStations} selectedCode={selectedCode} search={search} setSearch={setSearch} onSelect={onSelect} /><StationDetails station={selected} latest={latest} historyCount={history.length} observedState={observedState} /></aside></div>}

        {tab === "River Stations" && <div className="station-page-grid"><StationPicker stations={filteredStations} selectedCode={selectedCode} search={search} setSearch={setSearch} onSelect={onSelect} /><div className="panel-card station-record-card"><StationDetails station={selected} latest={latest} historyCount={history.length} observedState={observedState} /><h2>Archived daily levels</h2><LevelChart rows={historyChart} /></div></div>}

        {tab === "Predictions" && <div className="research-grid"><div className="panel-card"><span className="eyebrow">CURRENT INFERENCE</span><h2>Live prediction unavailable</h2><p className="body-copy">The source is a retrospective daily archive. No current observation feed or publish-time metadata is available, so the service returns no operational prediction and no issue timestamp.</p><div className="not-available"><strong>NO LIVE PROBABILITY</strong><span>Historical model results are shown in the backtest and performance sections.</span></div></div><div className="panel-card"><span className="eyebrow">SUPPORTED RESEARCH TARGETS</span><h2>Calendar-day threshold exceedance</h2><div className="target-grid">{targets.map((item) => <div className="target-card" key={item}><span>{targetLabel(item)}</span><strong>{modelInfo?.inference_artifacts_available ? "Artifact ready" : "Artifact missing"}</strong><small>Next / second future calendar date</small></div>)}</div></div></div>}

        {tab === "Historical Analysis" && <div className="research-grid"><div className="panel-card"><span className="eyebrow">RETROSPECTIVE ONLY · FROZEN TEST PARTITION</span><h2>Station backtest</h2><p className="body-copy">Predictions use only the selected input date’s current and lagged features. Each outcome is paired with the exact future calendar-day record. The supplied test split is not used for fitting or threshold selection.</p><div className="backtest-controls"><label>Station<select value={selectedCode} onChange={(e) => onSelect(e.target.value)}>{stations.map((s) => <option key={s.station_code} value={s.station_code}>{s.station_name} · {s.station_code}</option>)}</select></label><label>Target<select value={target} onChange={(e) => setTarget(e.target.value)}>{targets.map((item) => <option value={item} key={item}>{targetLabel(item)}</option>)}</select></label><label>From<input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} /></label><label>Through<input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} /></label><button className="primary-button" disabled={!modelInfo?.inference_artifacts_available || busy} onClick={runBacktest}>{busy ? "Running…" : "Run test-period backtest"}</button></div>{backtest && <><div className="confusion-grid">{([["Correct warnings", backtest.metrics.tp], ["Missed events", backtest.metrics.fn], ["False alarms", backtest.metrics.fp], ["Correct non-warnings", backtest.metrics.tn]] as const).map(([name, value]) => <div key={name}><small>{name}</small><strong>{value}</strong></div>)}</div><p className="metric-line">Precision {backtest.metrics.precision.toFixed(3)} · Recall {backtest.metrics.recall.toFixed(3)} · F1 {backtest.metrics.f1.toFixed(3)} · {backtest.metrics.rows} records</p><BacktestChart result={backtest} /></>}</div><aside className="panel-card"><span className="eyebrow">EVALUATION LIMITS</span><h2>What this result means</h2><ul className="limit-list"><li>Retrospective Assam station-day classification.</li><li>Horizon is the next/second calendar day, not an exact 24/48-hour lead.</li><li>Publication timing is unknown, so historical feature availability cannot be verified.</li><li>No event-held-out or probability calibration evidence is available.</li><li>Not a Chalakudy model and not a spatial flood prediction.</li></ul></aside></div>}

        {tab === "Model Performance" && <div className="performance-layout"><div className="panel-card performance-card"><div className="section-head"><div><span className="eyebrow">CHRONOLOGICAL TEST HOLDOUT · BY STATION CODE</span><h2>Station-level model performance</h2></div><label className="performance-target">Target<select value={performanceTarget} onChange={(e) => setPerformanceTarget(e.target.value)}>{targets.map((item) => <option key={item} value={item}>{targetLabel(item)}</option>)}</select></label></div><p className="body-copy">Each bar uses predictions on the supplied test partition only. The probability score is not calibrated, and the station codes remain distinct.</p>{stationPerformance && <><div className="performance-chart"><ResponsiveContainer width="100%" height={Math.max(420, stationPerformance.stations.length * 28)}><BarChart data={stationPerformance.stations} layout="vertical" margin={{ top: 10, right: 25, bottom: 10, left: 25 }}><CartesianGrid stroke="#23323a" strokeDasharray="3 5" /><XAxis type="number" domain={[0, 1]} tick={{ fill: "#829398", fontSize: 9 }} /><YAxis type="category" dataKey="station_code" width={130} tick={{ fill: "#b9c8ca", fontSize: 9 }} /><Tooltip contentStyle={{ background: "#101a21", border: "1px solid #30434b", color: "#e4ecee", fontSize: 11 }} /><Legend /><Bar dataKey="recall" fill="#67cbb7" barSize={7} /><Bar dataKey="precision" fill="#719acb" barSize={7} /><Bar dataKey="f1" fill="#dbb768" barSize={7} /></BarChart></ResponsiveContainer></div><div className="table-scroll"><table><thead><tr><th>Station code</th><th>Test rows</th><th>Recall</th><th>Precision</th><th>F1</th><th>False negatives</th></tr></thead><tbody>{stationPerformance.stations.map((row) => <tr key={row.station_code}><td>{row.station_code}</td><td>{row.rows}</td><td>{row.recall.toFixed(3)}</td><td>{row.precision.toFixed(3)}</td><td>{row.f1.toFixed(3)}</td><td>{row.false_negatives}</td></tr>)}</tbody></table></div></>}</div><aside className="panel-card"><span className="eyebrow">MODEL LEVEL SUMMARY</span><h2>Completed evaluation</h2><div className="table-scroll"><table><thead><tr><th>Target</th><th>F1</th><th>Recall</th><th>Rows</th></tr></thead><tbody>{(modelInfo?.evaluation_metrics ?? []).map((row, index) => <tr key={String(row.target ?? index)}><td>{targetLabel(String(row.target ?? ""))}</td><td>{fmt(row.f1)}</td><td>{fmt(row.recall)}</td><td>{fmt(row.rows)}</td></tr>)}</tbody></table></div><p className="body-copy">This table reads the saved evaluation report. It is not recalculated from the selected station.</p></aside></div>}

        {tab === "Model Features" && <div className="research-grid"><section className="panel-card"><span className="eyebrow">SAVED MODEL INPUT CONTRACT</span><h2>Ordered features used by all four targets</h2><p className="body-copy">The inference artifact expects these ten numeric values in this exact order. Missing feature values are median-imputed; missing indicators are appended for the lag and rise fields.</p>{featureInventory ? <div className="table-scroll"><table><thead><tr><th>#</th><th>Feature</th><th>Description</th><th>Units</th><th>Availability</th></tr></thead><tbody>{featureInventory.features.map((feature) => <tr key={feature.name}><td>{feature.position}</td><td><code>{feature.name}</code></td><td>{feature.description}</td><td>{feature.unit}</td><td>{feature.availability}</td></tr>)}</tbody></table></div> : <p className="chart-empty">Loading feature inventory…</p>}<div className="notice notice-error">Uploaded point observations cannot be converted to the saved daily feature vector: daily aggregation and lag/rise/margin formulas are not documented. The Scenario Lab therefore does not run model inference.</div></section><aside className="panel-card"><span className="eyebrow">TRAINING & EVALUATION</span><h2>Reproducibility notes</h2><dl className="feature-details"><dt>Model</dt><dd>{modelInfo?.model_type ?? "Median imputation + StandardScaler + balanced logistic regression"}</dd><dt>Training</dt><dd>{modelInfo?.training_partition ?? "Chronological train partition only"}</dd><dt>Threshold selection</dt><dd>{modelInfo?.validation_partition ?? "Chronological validation partition; maximum F1"}</dd><dt>Evaluation</dt><dd>{modelInfo?.test_partition ?? "Frozen chronological test partition"}</dd><dt>Targets</dt><dd>Same-station daily maximum threshold exceedance at the next or second future calendar date.</dd><dt>Feature importance</dt><dd>{featureInventory?.feature_importance_note ?? "Not calculated. Coefficients are not feature importance."}</dd></dl><p className="body-copy">Rainfall and discharge are not among the saved model inputs. No live forecast or Chalakudy transfer is supported.</p></aside></div>}

        {tab === "Scenario Lab" && <div className="scenario-layout"><section className="panel-card"><span className="eyebrow">CSV INPUT · SCENARIO ONLY</span><h2>Validate a station scenario</h2><p className="body-copy">Upload timestamped records with station_code, timezone-aware observed_at, water_level, water_level_unit, source and quality_flag. Optional rainfall and discharge values require their own unit columns. Uploaded rows are retained for review but remain status unknown when the archived threshold units cannot be verified.</p><div className="scenario-actions"><button className="text-button" onClick={() => void downloadAssamScenarioTemplate().catch((error: Error) => setMessage(error.message))}>Download CSV template</button><label className="upload-button">Choose CSV<input type="file" accept=".csv,text/csv" onChange={uploadScenario} /></label><button className="text-button" disabled={scenarioBusy} onClick={() => void runScenarioExample("normal")}>Load normal demo</button><button className="text-button" disabled={scenarioBusy} onClick={() => void runScenarioExample("emergency")}>Load emergency demo</button><button className="text-button" onClick={() => void downloadAssamScenarioExample("normal").catch((error: Error) => setMessage(error.message))}>Download normal demo CSV</button><button className="text-button" onClick={() => void downloadAssamScenarioExample("emergency").catch((error: Error) => setMessage(error.message))}>Download emergency demo CSV</button><button className="text-button" onClick={() => { setScenarioResult(null); setScenarioHistory([]); setScenarioFile(""); }}>Reset lab</button></div>{scenarioFile && <small className="units-note">File: {scenarioFile}</small>}<div className="scenario-warning"><strong>Scientific limits</strong><span>No unit conversion, stale-as-normal assignment, geographical flood inference, or model inference occurs here. Synthetic examples compare numeric values to archived thresholds on an explicitly unverified same-scale assumption; they are not observations or alerts.</span></div>{scenarioResult && <><div className="scenario-summary"><strong>{scenarioResult.label ?? `Scenario validation · ${scenarioResult.accepted_rows}/${scenarioResult.row_count} structurally valid rows`}</strong><span>Model inference: {scenarioResult.model_inference}</span>{scenarioResult.threshold_caveat && <small>{scenarioResult.threshold_caveat}</small>}{scenarioResult.model_inference_reason && <small>{scenarioResult.model_inference_reason}</small>}</div><div className="table-scroll"><table><thead><tr><th>Station</th><th>Time (UTC)</th><th>Water level</th><th>Source / type</th><th>Status</th><th>Validation details</th></tr></thead><tbody>{scenarioResult.rows.map((row) => <tr key={`${row.row_number}-${row.station_code}`}><td>{row.station_code}</td><td>{row.observed_at ?? "Invalid timestamp"}</td><td>{row.water_level ?? "—"} {row.water_level_unit}</td><td>{row.record_type}</td><td><strong className={`scenario-status ${row.status}`}>{row.status.toUpperCase()}</strong></td><td>{[...row.errors, ...row.warnings].join(" · ") || row.reason}</td></tr>)}</tbody></table></div></>}{scenarioHistory.length > 0 && <details className="scenario-history"><summary>In-memory scenario history ({scenarioHistory.length})</summary>{scenarioHistory.map((result, index) => <p key={`${index}-${result.label ?? result.rows[0]?.observed_at}`}>{result.label ?? `${result.accepted_rows}/${result.row_count} rows accepted`} · {result.rows[0]?.status ?? "no status"}</p>)}</details>}</section><aside className="scenario-side"><div className="map-panel"><div className="section-head"><div><span className="eyebrow">STATION LOCATION CONTEXT</span><h2>Selected gauge</h2></div></div><AssamMap stations={stations} selectedCode={selectedCode} observedState={observedState} onSelect={onSelect} /></div><StationPicker stations={filteredStations} selectedCode={selectedCode} search={search} setSearch={setSearch} onSelect={onSelect} /><p className="body-copy">The map shows source station locations and supplied administrative boundaries only. It does not map scenario levels to inundation or downstream areas.</p></aside></div>}
      </div>
      <footer className="assam-footer"><span>LOCAL RESEARCH DIGITAL TWIN</span><span>ARCHIVE DATA · STATION-SCALE · NON-OPERATIONAL</span></footer>
    </main>
  );
}

function fmt(value: unknown) { return typeof value === "number" ? value < 1 ? value.toFixed(3) : value.toLocaleString() : "—"; }
function Metric({ label, value, detail }: { label: string; value: string; detail: string }) { return <div className="metric-card"><small>{label}</small><strong>{value}</strong><span>{detail}</span></div>; }
function StationPicker({ stations, selectedCode, search, setSearch, onSelect }: { stations: AssamStation[]; selectedCode: string; search: string; setSearch: (value: string) => void; onSelect: (code: string) => void }) {
  return <section className="panel-card station-picker"><div className="section-head"><div><span className="eyebrow">GAUGE DIRECTORY</span><h2>River stations</h2></div><span className="count-pill">{stations.length}</span></div><input aria-label="Search stations" placeholder="Search station or code" value={search} onChange={(e) => setSearch(e.target.value)} /><div className="station-list">{stations.map((station) => <button key={station.station_code} className={station.station_code === selectedCode ? "selected" : ""} onClick={() => onSelect(station.station_code)}><span className="station-initial">{station.station_name[0]?.toUpperCase()}</span><span><strong>{station.station_name}</strong><small>{station.station_code} · {station.river_name ?? "River association unknown"}</small></span><i>{station.mappable ? "●" : "○"}</i></button>)}</div></section>;
}
function StationDetails({ station, latest, historyCount, observedState }: { station: AssamStation | null; latest: AssamObservation | null; historyCount: number; observedState: string }) {
  if (!station) return <div className="panel-card"><p>Select a station.</p></div>;
  return <section className="panel-card station-details"><span className="eyebrow">SELECTED GAUGE</span><h2>{station.station_name}</h2><div className="code-chip">{station.station_code}</div><dl><dt>River</dt><dd>{station.river_name ?? "Not established in source"}</dd><dt>Coordinates</dt><dd>{station.mappable ? `Lat ${station.latitude?.toFixed(5)}°, Lon ${station.longitude?.toFixed(5)}°` : "Withheld / unavailable"}</dd><dt>Coordinate evidence</dt><dd>{station.coordinate_verification_status}</dd><dt>Latest archived row</dt><dd>{latest?.date ?? "Unavailable"}</dd><dt>River level max</dt><dd>{latest?.level_max ?? "—"}</dd><dt>Warning / danger</dt><dd>{latest?.warning_level ?? "—"} / {latest?.danger_level ?? "—"}</dd><dt>Archive rows</dt><dd>{historyCount.toLocaleString()}</dd></dl><div className={`observed-status ${observedState}`}><span />{observedState === "unknown" ? "STATUS UNKNOWN" : `ARCHIVED OBSERVATION · ${observedState.toUpperCase()}`}</div><small className="units-note">Source units and vertical datum are not documented.</small></section>;
}
function OperationalCard() { return <div className="panel-card operational-card"><span className="eyebrow">OPERATIONAL FEED</span><strong>Not connected</strong><p>No current gauge observation or forecast provider is configured.</p></div>; }
function ModelSummary({ modelInfo }: { modelInfo: AssamModelInfo | null }) { return <div className="panel-card model-summary"><span className="eyebrow">MODEL STATUS</span><strong>{modelInfo?.inference_artifacts_available ? "4 local artifacts available" : "Evaluation record only"}</strong><p>Offline logistic regression · thresholds selected on validation.</p></div>; }
function LevelChart({ rows }: { rows: AssamObservation[] }) {
  if (!rows.length) return <div className="chart-empty">Select a station to load the historical daily series.</div>;
  const every = Math.max(1, Math.ceil(rows.length / 150));
  const data = rows.filter((_, index) => index % every === 0 || index === rows.length - 1);
  return <div className="chart-wrap"><ResponsiveContainer width="100%" height={270}><LineChart data={data} margin={{ top: 12, right: 18, bottom: 4, left: 0 }}><CartesianGrid stroke="#23323a" strokeDasharray="3 5" /><XAxis dataKey="date" tick={{ fill: "#809097", fontSize: 9 }} tickFormatter={(v) => String(v).slice(0, 7)} minTickGap={35} /><YAxis tick={{ fill: "#809097", fontSize: 9 }} width={42} /><Tooltip contentStyle={{ background: "#101a21", border: "1px solid #30434b", color: "#e4ecee", fontSize: 11 }} /><Line type="monotone" dataKey="level_max" name="Daily max" stroke="#66d2bb" strokeWidth={1.7} dot={false} connectNulls={false} /><Line type="monotone" dataKey="level_mean" name="Daily mean" stroke="#7595cb" strokeWidth={1.2} dot={false} connectNulls={false} /><Line type="stepAfter" dataKey="warning_level" name="Warning threshold" stroke="#e5b95e" strokeDasharray="5 4" dot={false} /><Line type="stepAfter" dataKey="danger_level" name="Danger threshold" stroke="#dd756b" strokeDasharray="5 4" dot={false} /></LineChart></ResponsiveContainer></div>;
}
function BacktestChart({ result }: { result: AssamBacktest }) {
  const data = result.predictions.map((row) => ({ date: row.input_observation_date, probability: row.probability, observed: row.observed_exceedance ? 1 : 0 }));
  return <div className="chart-wrap backtest-chart"><ResponsiveContainer width="100%" height={250}><LineChart data={data}><CartesianGrid stroke="#23323a" strokeDasharray="3 5" /><XAxis dataKey="date" tick={{ fill: "#809097", fontSize: 9 }} minTickGap={30} /><YAxis domain={[0, 1]} tick={{ fill: "#809097", fontSize: 9 }} /><Tooltip contentStyle={{ background: "#101a21", border: "1px solid #30434b", color: "#e4ecee", fontSize: 11 }} /><ReferenceLine y={0.5} stroke="#60727a" strokeDasharray="5 4" /><Line type="monotone" dataKey="probability" name="Model score (uncalibrated)" stroke="#68d1ba" dot={false} /><Line type="stepAfter" dataKey="observed" name="Observed future exceedance" stroke="#e5b95e" dot={false} /></LineChart></ResponsiveContainer></div>;
}
