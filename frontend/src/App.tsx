import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowRight,
  Bell,
  Camera,
  Check,
  ChevronDown,
  ChevronRight,
  CircleHelp,
  Command,
  Crosshair,
  Expand,
  ExternalLink,
  FileClock,
  ImageOff,
  Layers3,
  Map,
  Menu,
  Radio,
  RefreshCw,
  Settings2,
  Search,
  Upload,
  WifiOff,
  X,
} from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { imageUrl } from "./api";
import { localDate, localTime, relativeTime } from "./format";
import { SurveyMap } from "./components/SurveyMap";
import { UploadDialog } from "./components/UploadDialog";
import { useStation } from "./useStation";
import type { FrameRecord, View, WorkspaceSource } from "./types";
import "./App.css";

const EMPTY_FRAMES: FrameRecord[] = [];

const titles: Record<View, [string, string]> = {
  overview: [
    "Survey overview",
    "Monitor your cameras. Find what needs a closer look.",
  ],
  captures: [
    "Camera captures",
    "Review images and the observations behind every detection.",
  ],
  devices: ["Device activity", "Capture sources seen by your ground station."],
  history: [
    "Capture history",
    "A timestamped record of the images received by your station.",
  ],
};

function Mark() {
  return (
    <svg
      width="33"
      height="33"
      viewBox="0 0 36 36"
      fill="none"
      aria-hidden="true"
    >
      <path
        d="m18 3 13 7.5v15L18 33 5 25.5v-15L18 3Z"
        stroke="currentColor"
        strokeWidth="1.5"
      />
      <path
        d="m18 9 8 4.5v9L18 27l-8-4.5v-9L18 9Z"
        fill="currentColor"
        fillOpacity=".15"
      />
      <path d="m12 23 6-13 6 13-6-3-6 3Z" fill="currentColor" />
    </svg>
  );
}

function CaptureImage({
  frame,
  demo,
  className = "",
}: {
  frame: FrameRecord;
  demo: boolean;
  className?: string;
}) {
  const [failed, setFailed] = useState(false);
  return failed ? (
    <div className={`image-fallback ${className}`}>
      <ImageOff size={22} />
      <span>Image unavailable</span>
    </div>
  ) : (
    <img
      className={className}
      src={demo ? "/demo-capture.svg" : imageUrl(frame)}
      alt={
        demo
          ? "Illustrative overhead scene with sample water containers"
          : `Capture from ${frame.device_id} received at ${localTime(frame.received_at)}`
      }
      onError={() => setFailed(true)}
    />
  );
}

function Inspector({
  frame,
  demo,
  now,
  onUpload,
}: {
  frame: FrameRecord | undefined;
  demo: boolean;
  now: number;
  onUpload: () => void;
}) {
  const detection = frame?.detections?.[0];
  return (
    <section className="panel inspector" aria-label="Capture inspection">
      <div className="panel-heading">
        <div>
          <span className="eyebrow">CAMERA INSPECTION</span>
          <h2>{frame?.device_id ?? "Latest capture"}</h2>
        </div>
        {frame && (
          <span className="small-badge">
            {demo
              ? "Sample"
              : frame.mode === "inference"
                ? "Analysed"
                : "Capture only"}
          </span>
        )}
      </div>
      <div className="camera-stage">
        {frame ? (
          <>
            <CaptureImage
              key={`${demo}-${frame.frame_id}`}
              frame={frame}
              demo={demo}
            />
            <span className="camera-corner top-left" />
            <span className="camera-corner top-right" />
            <span className="camera-corner bottom-left" />
            <span className="camera-corner bottom-right" />
            <div className="camera-overlay">
              <span>{demo ? "ILLUSTRATIVE CAPTURE" : "RECEIVED CAPTURE"}</span>
              <span>
                {frame.width} × {frame.height}
              </span>
            </div>
            <a
              className="image-expand"
              href={demo ? "/demo-capture.svg" : imageUrl(frame)}
              target="_blank"
              rel="noreferrer"
              aria-label="Open full capture image"
            >
              <Expand size={14} />
            </a>
          </>
        ) : (
          <div className="camera-empty">
            <Camera size={30} strokeWidth={1.2} />
            <strong>Your camera view, right here</strong>
            <span>Upload an image to start a capture session.</span>
            <button className="button subtle small" onClick={onUpload}>
              <Upload size={14} />
              Upload image
            </button>
          </div>
        )}
      </div>
      <div className="inspection-detail">
        <div className="inspection-label">
          <span className={`status-dot ${detection ? "amber" : "muted-dot"}`} />
          <span>
            {frame
              ? frame.mode === "capture_only"
                ? "Image saved · model not run"
                : detection
                  ? "Potential breeding site"
                  : "No detections above threshold"
              : "Waiting for first capture"}
          </span>
          {detection && (
            <strong>
              {Math.round(detection.confidence * 100)}
              <span>%</span>
            </strong>
          )}
        </div>
        {detection && <p className="detected-class">{detection.class_name}</p>}
        <div className="inspection-metadata">
          <span>
            {frame
              ? `${relativeTime(frame.received_at, now)} · ${localTime(frame.received_at)}`
              : "Times shown in your local timezone"}
            <br />
            <small>
              {frame?.inference_ms != null
                ? `${Math.round(frame.inference_ms)} ms inference`
                : frame
                  ? `${frame.width} × ${frame.height} pixels`
                  : "No capture selected"}
            </small>
          </span>
          {frame && (
            <span className="frame-number">
              #{frame.frame_id.slice(-4).toUpperCase()}
            </span>
          )}
        </div>
      </div>
    </section>
  );
}

function DeviceList({
  frames,
  demo,
  now,
  expanded = false,
}: {
  frames: FrameRecord[];
  demo: boolean;
  now: number;
  expanded?: boolean;
}) {
  const devices = [...new Set(frames.map((frame) => frame.device_id))];
  return (
    <section className={`panel device-panel ${expanded ? "expanded" : ""}`}>
      <div className="panel-heading">
        <div>
          <span className="eyebrow">FLEET ACTIVITY</span>
          <h2>
            Devices <span className="count-badge">{devices.length}</span>
          </h2>
        </div>
        <Radio size={17} className="muted" />
      </div>
      {devices.length ? (
        <div className="device-list">
          {devices.map((id, index) => {
            const captures = frames.filter((frame) => frame.device_id === id);
            const last = captures[0];
            return (
              <div className="device-row" key={id}>
                <div className={`device-icon ${index % 2 ? "cyan" : ""}`}>
                  <Crosshair size={19} />
                </div>
                <div className="device-copy">
                  <strong>{id}</strong>
                  <span>
                    {demo ? "Sample device" : "Last received"} ·{" "}
                    {relativeTime(last.received_at, now)}
                  </span>
                </div>
                <div className="device-count">
                  <strong>{captures.length}</strong>
                  <span>frames</span>
                </div>
                {expanded && (
                  <div className="device-extra">
                    <span>
                      Last received <b>{localTime(last.received_at)}</b>
                    </span>
                    <span>
                      Battery / position <b>Not reported</b>
                    </span>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      ) : (
        <div className="device-empty">
          <Radio size={24} strokeWidth={1.3} />
          <p>No camera sources yet</p>
          <span>Devices appear after their first capture.</span>
        </div>
      )}
      <div className="panel-footnote">
        <span className="status-dot muted-dot" />
        {demo
          ? "Illustrative devices and capture counts"
          : "Capture history · connection status not reported"}
      </div>
    </section>
  );
}

function CaptureTable({
  frames,
  demo,
  selectedId,
  onSelect,
  now,
  full = false,
}: {
  frames: FrameRecord[];
  demo: boolean;
  selectedId: string | undefined;
  onSelect: (frame: FrameRecord) => void;
  now: number;
  full?: boolean;
}) {
  return (
    <div className="capture-table-wrap">
      <table className="capture-table">
        <thead>
          <tr>
            <th>Capture</th>
            <th>Observation</th>
            <th>Received</th>
            {full && <th>Processing</th>}
            <th>
              <span className="sr-only">Inspect</span>
            </th>
          </tr>
        </thead>
        <tbody>
          {frames.slice(0, full ? 100 : 4).map((frame) => (
            <tr
              key={frame.frame_id}
              className={selectedId === frame.frame_id ? "selected" : ""}
            >
              <td>
                <button
                  className="capture-select"
                  onClick={() => onSelect(frame)}
                  aria-label={`Inspect ${frame.device_id} capture received ${localTime(frame.received_at)}`}
                >
                  <CaptureImage
                    frame={frame}
                    demo={demo}
                    className="capture-thumb"
                  />
                  <span>
                    <strong>{frame.device_id}</strong>
                    <small>
                      {frame.width} × {frame.height}
                    </small>
                  </span>
                </button>
              </td>
              <td>
                <span
                  className={`result-dot ${frame.detections?.length ? "amber" : ""}`}
                />
                {frame.mode === "capture_only" ? (
                  "Capture only"
                ) : frame.detections?.length ? (
                  <span
                    title={frame.detections.map((d) => d.class_name).join(", ")}
                  >
                    {frame.detections[0].class_name}
                    {frame.detections.length > 1 && (
                      <small> +{frame.detections.length - 1}</small>
                    )}
                  </span>
                ) : (
                  "No detections"
                )}
              </td>
              <td>
                <time
                  dateTime={frame.received_at}
                  title={new Date(frame.received_at).toLocaleString()}
                >
                  {localTime(frame.received_at)}
                </time>
                <small>{relativeTime(frame.received_at, now)}</small>
              </td>
              {full && (
                <td>
                  {frame.inference_ms != null
                    ? `${Math.round(frame.inference_ms)} ms`
                    : "Model not run"}
                </td>
              )}
              <td>
                <button
                  className="icon-button"
                  aria-label={`Select capture ${frame.frame_id}`}
                  onClick={() => onSelect(frame)}
                >
                  <ChevronRight size={16} />
                </button>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      {frames.length === 0 && (
        <div className="table-empty">
          <Camera size={25} strokeWidth={1.3} />
          <strong>No captures to show</strong>
          <span>
            Upload an image, connect a camera, or adjust your filters.
          </span>
        </div>
      )}
    </div>
  );
}

function Metric({
  icon: Icon,
  label,
  value,
  unit,
  detail,
  accent = false,
}: {
  icon: LucideIcon;
  label: string;
  value: string | number;
  unit?: string;
  detail: string;
  accent?: boolean;
}) {
  return (
    <div className={`metric ${accent ? "accent" : ""}`}>
      <div className="metric-title">
        <span>{label}</span>
        <Icon size={16} strokeWidth={1.5} />
      </div>
      <div className="metric-value">
        {value}
        <span>{unit}</span>
      </div>
      <div className="metric-detail">
        {accent && <span className="status-dot amber" />}
        {detail}
      </div>
    </div>
  );
}

export default function App() {
  const [source, setSource] = useState<WorkspaceSource>("local");
  const [view, setView] = useState<View>("overview");
  const [pollMs, setPollMs] = useState(5000);
  const [mobileNav, setMobileNav] = useState(false);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selectedSite, setSelectedSite] = useState("container");
  const [query, setQuery] = useState("");
  const [device, setDevice] = useState("all");
  const [filter, setFilter] = useState("all");
  const [upload, setUpload] = useState(false);
  const [preferences, setPreferences] = useState(false);
  const [help, setHelp] = useState(false);
  const [notice, setNotice] = useState<string | null>(null);
  const [now, setNow] = useState(() => Date.now());
  const { snapshot, loading, error, updatedAt, refresh } = useStation(
    source,
    pollMs,
  );
  const demo = source === "demo";
  const frames = snapshot?.frames ?? EMPTY_FRAMES;
  const devices = [...new Set(frames.map((frame) => frame.device_id))];
  const modelReady = snapshot?.health.mode === "inference";

  useEffect(() => {
    const timer = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);
  useEffect(() => {
    if (!notice) return;
    const timer = setTimeout(() => setNotice(null), 7000);
    return () => clearTimeout(timer);
  }, [notice]);

  const filtered = useMemo(
    () =>
      frames.filter(
        (frame) =>
          (device === "all" || frame.device_id === device) &&
          (filter === "all" ||
            (filter === "detected"
              ? Boolean(frame.detections?.length)
              : frame.mode === "capture_only")) &&
          `${frame.device_id} ${frame.detections?.map((d) => d.class_name).join(" ") ?? ""} ${frame.frame_id}`
            .toLowerCase()
            .includes(query.toLowerCase()),
      ),
    [frames, query, device, filter],
  );
  const inspectionFrames = view === "overview" ? frames : filtered;
  const selectedFrame =
    inspectionFrames.find((frame) => frame.frame_id === selectedId) ??
    inspectionFrames[0];
  const detectionCount = frames.reduce(
    (total, frame) => total + (frame.detections?.length ?? 0),
    0,
  );
  const analysed = frames.filter((frame) => frame.mode === "inference").length;
  const latencies = frames
    .flatMap((frame) =>
      frame.inference_ms == null ? [] : [frame.inference_ms],
    )
    .sort((a, b) => a - b);
  const midpoint = Math.floor(latencies.length / 2);
  const median = latencies.length
    ? latencies.length % 2
      ? latencies[midpoint]
      : (latencies[midpoint - 1] + latencies[midpoint]) / 2
    : null;

  function navigate(next: View) {
    setView(next);
    setMobileNav(false);
  }
  function switchSource(next: WorkspaceSource) {
    setSource(next);
    setSelectedId(null);
    setDevice("all");
    setFilter("all");
    setQuery("");
  }
  function requestUpload() {
    if (demo) {
      setNotice("Switch to Local station to upload a real image.");
      return;
    }
    setUpload(true);
  }
  function exportRecords() {
    const payload = {
      schema_version: 1,
      exported_at: new Date().toISOString(),
      source: demo ? "demo_ui_fixtures" : "local_station",
      scope: "filtered recent captures, up to 100",
      frames: filtered,
    };
    const url = URL.createObjectURL(
      new Blob([JSON.stringify(payload, null, 2)], {
        type: "application/json",
      }),
    );
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `swarm-${demo ? "demo-" : ""}captures-${new Date().toISOString().slice(0, 10)}.json`;
    anchor.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
    setNotice(
      `Exported ${filtered.length} ${demo ? "sample " : ""}capture records.`,
    );
  }

  const nav: { id: View; label: string; icon: LucideIcon }[] = [
    { id: "overview", label: "Overview", icon: Layers3 },
    { id: "captures", label: "Captures", icon: Camera },
    { id: "devices", label: "Devices", icon: Radio },
    { id: "history", label: "Capture history", icon: FileClock },
  ];

  return (
    <div className="app-shell">
      <a className="skip-link" href="#main-content">
        Skip to content
      </a>
      {mobileNav && (
        <button
          className="nav-backdrop"
          aria-label="Close navigation"
          onClick={() => setMobileNav(false)}
        />
      )}
      <aside className={`sidebar ${mobileNav ? "mobile-open" : ""}`}>
        <a
          href="#overview"
          className="brand"
          onClick={(event) => {
            event.preventDefault();
            navigate("overview");
          }}
          aria-label="Swarm ground station overview"
        >
          <Mark />
          <span>
            swarm<span>GROUND STATION</span>
          </span>
        </a>
        <div className="workspace-label">
          <span className="workspace-initial">M</span>
          <span>
            Mosquito surveillance<small>Project workspace</small>
          </span>
          <ChevronDown size={13} />
        </div>
        <span className="nav-caption">WORKSPACE</span>
        <nav aria-label="Main navigation">
          {nav.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              className={`nav-item ${view === id ? "active" : ""}`}
              aria-current={view === id ? "page" : undefined}
              onClick={() => navigate(id)}
            >
              <Icon size={18} strokeWidth={1.6} />
              <span>{label}</span>
              {id === "captures" && frames.length > 0 && (
                <span className="nav-count">{frames.length}</span>
              )}
            </button>
          ))}
        </nav>
        <div className="sidebar-mission">
          <span className="eyebrow">
            <span className="status-dot lime" />
            CENTRALISED INTELLIGENCE
          </span>
          <div className="mission-rings">
            <Crosshair size={32} strokeWidth={1} />
          </div>
          <strong>
            One station.
            <br />A shared view.
          </strong>
          <p>Camera observations, together in one workspace.</p>
          <span className="sidebar-version">GROUND STATION / 0.1</span>
        </div>
        <div className="sidebar-bottom">
          <button className="nav-item" onClick={() => setPreferences(true)}>
            <Settings2 size={18} strokeWidth={1.5} />
            Preferences
          </button>
          <button className="nav-item" onClick={() => setHelp(true)}>
            <CircleHelp size={18} strokeWidth={1.5} />
            Quick start
          </button>
          <div className="station-identity">
            <div className="station-avatar">
              <Command size={17} />
            </div>
            <span>
              Local ground station<small>Drone swarm project</small>
            </span>
            <span className="status-dot muted-dot" />
          </div>
        </div>
      </aside>

      <div className="main-shell">
        <header className="topbar">
          <div className="topbar-breadcrumb">
            <button
              className="icon-button mobile-menu"
              aria-label="Open navigation"
              onClick={() => setMobileNav(true)}
            >
              <Menu size={20} />
            </button>
            <span>Workspace</span>
            <ChevronRight size={12} />
            <strong>Mosquito surveillance</strong>
          </div>
          <div className="topbar-right">
            <span className="clock">
              <time>{localDate(now)}</time>
              <i />
              {localTime(now)}
            </span>
            <span
              className={`connection-pill ${demo ? "demo" : error ? "offline" : ""}`}
            >
              <span
                className={`status-dot ${demo ? "amber" : error ? "muted-dot" : snapshot ? "lime" : "muted-dot"}`}
              />
              {demo
                ? "Demo workspace"
                : error
                  ? "Station unavailable"
                  : snapshot
                    ? "Station connected"
                    : "Connecting…"}
            </span>
            <button
              className="icon-button"
              aria-label="Show station status"
              onClick={() =>
                setNotice(
                  demo
                    ? "Demo workspace uses illustrative captures, results and positions."
                    : error
                      ? "The local station could not be reached. Check that the receiver is running."
                      : modelReady
                        ? "Station connected. A detection model is loaded."
                        : "Station connected in capture-only mode. Load a model to enable detection.",
                )
              }
            >
              <Bell size={17} />
            </button>
          </div>
        </header>

        <main id="main-content" tabIndex={-1}>
          <div className="page-heading">
            <div>
              <div className="page-kicker">
                <span className="status-dot lime" />
                FIELD OPERATIONS
              </div>
              <h1>
                {titles[view][0]}
                <span className="version-tag">BETA</span>
              </h1>
              <p>{titles[view][1]}</p>
            </div>
            <div className="page-actions">
              <label className="source-select">
                <span className="sr-only">Data source</span>
                <select
                  value={source}
                  onChange={(event) =>
                    switchSource(event.target.value as WorkspaceSource)
                  }
                >
                  <option value="local">Local station</option>
                  <option value="demo">Demo workspace</option>
                </select>
                <ChevronDown size={14} />
              </label>
              <button className="button primary" onClick={requestUpload}>
                <Upload size={15} />
                Upload image
              </button>
            </div>
          </div>

          {demo && (
            <div className="workspace-banner demo-banner">
              <span>
                <Activity size={16} />
                <strong>Demo workspace</strong>
                <span>
                  Sample images, detections and routes. No hardware is
                  connected.
                </span>
              </span>
              <button onClick={() => switchSource("local")}>
                Use local station
                <ArrowRight size={14} />
              </button>
            </div>
          )}
          {!demo && error && (
            <div className="workspace-banner error-banner" role="alert">
              <span>
                <WifiOff size={17} />
                <span>
                  <strong>Local station unavailable.</strong>{" "}
                  {snapshot ? "Showing the last received records. " : ""}Start
                  the camera receiver, then reconnect.
                </span>
              </span>
              <button onClick={refresh}>
                <RefreshCw size={14} />
                Reconnect
              </button>
            </div>
          )}
          {!demo && snapshot && !modelReady && !error && (
            <div className="workspace-banner capture-banner">
              <span>
                <Camera size={16} />
                <strong>Capture-only mode</strong>
                <span>
                  Images are saved. Load a trained model to enable detection.
                </span>
              </span>
              <button onClick={() => setHelp(true)}>
                Setup guide
                <ArrowRight size={14} />
              </button>
            </div>
          )}

          <div className="metrics-row" aria-label="Recent capture statistics">
            <Metric
              icon={Camera}
              label="Frames received"
              value={snapshot ? frames.length : "—"}
              detail={`${demo ? "Sample" : "Most recent"} capture window · up to 100`}
            />
            <Metric
              icon={Crosshair}
              label="Potential-site detections"
              value={
                analysed ? detectionCount.toString().padStart(2, "0") : "—"
              }
              detail={
                analysed
                  ? `Across ${analysed} analysed frames · may repeat`
                  : "Waiting for analysed images"
              }
              accent={analysed > 0}
            />
            <Metric
              icon={Radio}
              label="Devices seen"
              value={
                snapshot ? devices.length.toString().padStart(2, "0") : "—"
              }
              detail="Sources in recent capture history"
            />
            <Metric
              icon={Activity}
              label="Median inference"
              value={median == null ? "—" : Math.round(median)}
              unit={median == null ? "" : "ms"}
              detail={
                median == null
                  ? "No measured inference yet"
                  : `Measured across ${latencies.length} frames`
              }
            />
          </div>

          {view === "overview" ? (
            <div className="operations-grid">
              <div className="primary-column">
                <SurveyMap
                  demo={demo}
                  selected={selectedSite}
                  onSelect={setSelectedSite}
                />
                <section className="panel captures-panel">
                  <div className="panel-heading">
                    <div>
                      <span className="eyebrow">OBSERVATION FEED</span>
                      <h2>
                        Recent captures{" "}
                        <span className="count-badge">{frames.length}</span>
                      </h2>
                    </div>
                    <button
                      className="text-button"
                      onClick={() => navigate("captures")}
                    >
                      View all
                      <ArrowRight size={14} />
                    </button>
                  </div>
                  <CaptureTable
                    frames={frames}
                    demo={demo}
                    selectedId={selectedFrame?.frame_id}
                    onSelect={(frame) => setSelectedId(frame.frame_id)}
                    now={now}
                  />
                </section>
              </div>
              <div className="secondary-column">
                <Inspector
                  frame={selectedFrame}
                  demo={demo}
                  now={now}
                  onUpload={requestUpload}
                />
                <DeviceList frames={frames} demo={demo} now={now} />
                <div className="mapping-note">
                  <Map size={19} strokeWidth={1.3} />
                  <p>
                    From observation to action.
                    <span>
                      Review candidate sites before planning a field inspection.
                    </span>
                  </p>
                </div>
              </div>
            </div>
          ) : view === "devices" ? (
            <>
              <DeviceList frames={frames} demo={demo} now={now} expanded />
              <div className="info-panel">
                <Radio size={22} />
                <div>
                  <h3>Camera sources, without assumptions</h3>
                  <p>
                    A device appears when an image arrives with its device ID.
                    Battery, flight state, position and connection health will
                    appear when hardware telemetry is integrated.
                  </p>
                </div>
              </div>
            </>
          ) : (
            <div className="review-grid">
              <section className="panel captures-panel">
                <div className="panel-heading">
                  <div>
                    <span className="eyebrow">
                      {view === "history"
                        ? "TIMESTAMPED RECORDS"
                        : "IMAGE REVIEW"}
                    </span>
                    <h2>
                      {view === "history" ? "Capture records" : "All captures"}{" "}
                      <span className="count-badge">{filtered.length}</span>
                    </h2>
                  </div>
                  <button
                    className="button subtle small"
                    onClick={exportRecords}
                    disabled={!filtered.length}
                  >
                    <ArrowDownToLine size={14} />
                    Export JSON
                  </button>
                </div>
                <div className="capture-filters">
                  <label className="search-field">
                    <Search size={15} />
                    <input
                      aria-label="Search captures"
                      placeholder="Search devices or observations…"
                      value={query}
                      onChange={(event) => setQuery(event.target.value)}
                    />
                  </label>
                  <select
                    aria-label="Filter by device"
                    value={device}
                    onChange={(event) => setDevice(event.target.value)}
                  >
                    <option value="all">All devices</option>
                    {devices.map((id) => (
                      <option key={id} value={id}>
                        {id}
                      </option>
                    ))}
                  </select>
                  <select
                    aria-label="Filter by result"
                    value={filter}
                    onChange={(event) => setFilter(event.target.value)}
                  >
                    <option value="all">All results</option>
                    <option value="detected">Detections only</option>
                    <option value="capture">Capture only</option>
                  </select>
                </div>
                <CaptureTable
                  frames={filtered}
                  demo={demo}
                  selectedId={selectedFrame?.frame_id}
                  onSelect={(frame) => setSelectedId(frame.frame_id)}
                  now={now}
                  full
                />
                <div className="panel-footnote">
                  {view === "history"
                    ? "Up to 100 recent captures. Export includes the records matching your filters."
                    : "Confidence describes model output. Candidate sites require visual review."}
                </div>
              </section>
              <Inspector
                frame={selectedFrame}
                demo={demo}
                now={now}
                onUpload={requestUpload}
              />
            </div>
          )}

          <footer className="workspace-footer">
            <span>
              <span
                className={`status-dot ${demo ? "amber" : error ? "muted-dot" : "lime"}`}
              />
              {demo
                ? "Illustrative workspace · no real mission data"
                : updatedAt
                  ? `Last synced ${localTime(updatedAt)}${error ? " · connection lost" : ""}`
                  : loading
                    ? "Connecting to local station…"
                    : "Waiting for station"}
            </span>
            <div>
              {!demo && (
                <button onClick={refresh} disabled={loading}>
                  <RefreshCw size={12} className={loading ? "spin" : ""} />
                  Refresh
                </button>
              )}
              <span>All times local</span>
              <span>SWARM / 0.1</span>
            </div>
          </footer>
        </main>
      </div>

      {notice && (
        <div role="status" className="toast">
          <Check size={16} />
          <span>{notice}</span>
          <button
            className="icon-button"
            aria-label="Dismiss notification"
            onClick={() => setNotice(null)}
          >
            <X size={15} />
          </button>
        </div>
      )}
      {upload && (
        <UploadDialog
          modelReady={Boolean(modelReady)}
          onClose={() => setUpload(false)}
          onUploaded={(frame) => {
            setSelectedId(frame.frame_id);
            refresh();
            setNotice(
              frame.mode === "capture_only"
                ? "Image saved. Capture-only mode: no model was run."
                : `Image analysed. ${frame.detections?.length ?? 0} detections returned.`,
            );
          }}
        />
      )}
      {preferences && (
        <InfoDialog
          title="Workspace preferences"
          kicker="YOUR GROUND STATION"
          onClose={() => setPreferences(false)}
        >
          <label className="field-label" htmlFor="poll-rate">
            Refresh captures
          </label>
          <select
            id="poll-rate"
            className="text-input"
            value={pollMs}
            onChange={(event) => setPollMs(Number(event.target.value))}
          >
            <option value={5000}>Every 5 seconds</option>
            <option value={10000}>Every 10 seconds</option>
            <option value={0}>Manually</option>
          </select>
          <p className="field-help">
            Applies to the local station. Demo captures stay fixed.
          </p>
          <div className="info-divider" />
          <h3>Time display</h3>
          <p>
            Capture and receive times use your browser’s local timezone.
            Exported records retain their original UTC timestamps.
          </p>
          <h3>Position data</h3>
          <p>
            Live geographic mapping is awaiting hardware position data. Sample
            routes are available in the demo workspace.
          </p>
        </InfoDialog>
      )}
      {help && (
        <InfoDialog
          title="Get your station ready"
          kicker="QUICK START"
          onClose={() => setHelp(false)}
        >
          <ol className="setup-steps">
            <li>
              <span>01</span>
              <div>
                <h3>Start the camera receiver</h3>
                <p>From the project’s Python environment, run:</p>
                <code>swarm serve</code>
              </div>
            </li>
            <li>
              <span>02</span>
              <div>
                <h3>Send your first image</h3>
                <p>
                  Choose Local station, then Upload image. Enter a device ID to
                  identify the camera or test source.
                </p>
              </div>
            </li>
            <li>
              <span>03</span>
              <div>
                <h3>Enable detection when ready</h3>
                <p>Restart the receiver with your trained checkpoint:</p>
                <code>swarm serve --weights path/to/best.pt</code>
              </div>
            </li>
          </ol>
          <p className="field-help">
            Flight commands, mission execution and geographic mapping are later
            integration milestones.
          </p>
          <a
            className="button secondary small"
            href="https://github.com/josephkchandy/drone-swarm#readme"
            target="_blank"
            rel="noreferrer"
          >
            Project documentation
            <ExternalLink size={14} />
          </a>
        </InfoDialog>
      )}
    </div>
  );
}

function InfoDialog({
  title,
  kicker,
  onClose,
  children,
}: {
  title: string;
  kicker: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  const [element, setElement] = useState<HTMLDialogElement | null>(null);
  useEffect(() => {
    if (!element) return;
    const previous = document.activeElement;
    element.showModal();
    return () => {
      element.close();
      if (previous instanceof HTMLElement) previous.focus();
    };
  }, [element]);
  return (
    <dialog
      ref={setElement}
      className="info-dialog"
      aria-labelledby="info-title"
      onCancel={onClose}
      onClick={(event) => {
        if (event.target === element) onClose();
      }}
    >
      <div className="dialog-heading">
        <div>
          <span className="eyebrow">{kicker}</span>
          <h2 id="info-title">{title}</h2>
        </div>
        <button
          className="icon-button"
          aria-label="Close dialog"
          onClick={onClose}
        >
          <X size={20} />
        </button>
      </div>
      {children}
    </dialog>
  );
}
