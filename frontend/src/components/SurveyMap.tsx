import { useState } from "react";
import {
  Crosshair,
  Layers,
  LocateFixed,
  Minus,
  Plus,
  ScanLine,
} from "lucide-react";

interface Props {
  demo: boolean;
  selected: string;
  onSelect: (id: string) => void;
}
const pins = [
  { x: 445, y: 231, id: "container", label: "Container · sample" },
  { x: 646, y: 304, id: "collector", label: "Water collector · sample" },
  { x: 348, y: 370, id: "trash", label: "Trash dump · sample" },
];

export function SurveyMap({ demo, selected, onSelect }: Props) {
  const [zoom, setZoom] = useState(1);
  const [grid, setGrid] = useState(true);
  const [routes, setRoutes] = useState(true);
  const [layers, setLayers] = useState(false);
  return (
    <section className="panel map-panel" aria-label="Survey map">
      <div className="panel-heading map-heading">
        <div>
          <span className="eyebrow">SPATIAL OVERVIEW</span>
          <h2>
            Survey area{" "}
            <span className="small-badge">
              {demo ? "Illustrative" : "Local grid"}
            </span>
          </h2>
        </div>
        <button
          className={`button subtle small ${layers ? "is-active" : ""}`}
          onClick={() => setLayers(!layers)}
          aria-expanded={layers}
        >
          <Layers size={15} />
          Layers
        </button>
      </div>
      <div className={`map-canvas ${demo ? "has-survey" : ""}`}>
        <svg
          viewBox="0 0 920 510"
          className="terrain"
          role="img"
          aria-label={
            demo
              ? "Illustrative survey grid with two device routes and three sample sites. No geographic coordinates."
              : "Empty local survey grid. No position data is available."
          }
        >
          <defs>
            <pattern
              id="map-grid"
              width="46"
              height="46"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M 46 0 L 0 0 0 46"
                fill="none"
                stroke="#b6c5b8"
                strokeOpacity=".08"
                strokeWidth="1"
              />
            </pattern>
            <pattern
              id="trees"
              width="31"
              height="29"
              patternUnits="userSpaceOnUse"
            >
              <circle cx="8" cy="9" r="8" fill="#294336" />
              <circle cx="24" cy="24" r="9" fill="#304735" />
              <circle cx="10" cy="10" r="4" fill="#344d3c" />
            </pattern>
            <pattern
              id="roof"
              width="8"
              height="8"
              patternUnits="userSpaceOnUse"
            >
              <path
                d="M0 0v8"
                stroke="#738074"
                strokeOpacity=".22"
                strokeWidth="2"
              />
            </pattern>
            <radialGradient id="map-glow">
              <stop stopColor="#618d65" stopOpacity=".12" />
              <stop offset="1" stopColor="#141d1b" stopOpacity="0" />
            </radialGradient>
          </defs>
          <rect width="920" height="510" fill="#1b2823" />
          <rect width="920" height="510" fill="url(#map-glow)" />
          {demo && (
            <g
              transform={`translate(${460 - 460 * zoom} ${255 - 255 * zoom}) scale(${zoom})`}
            >
              <path d="M0 0H920V510H0Z" fill="#29372c" />
              <path
                d="M-50 80Q135 120 205 28T490 -50H-50ZM760 -30Q696 70 770 172T1010 270V-30ZM-30 360Q110 310 180 380T440 510H-30Z"
                fill="url(#trees)"
              />
              <path
                d="M-40 225Q85 185 152 225T268 325Q310 388 257 560"
                fill="none"
                stroke="#37585c"
                strokeWidth="90"
              />
              <path
                d="M-40 225Q85 185 152 225T268 325Q310 388 257 560"
                fill="none"
                stroke="#476c6a"
                strokeWidth="65"
              />
              <path
                d="M-30 239Q84 198 146 238T250 331Q288 390 239 530"
                fill="none"
                stroke="#6e9490"
                strokeWidth="1"
                strokeOpacity=".3"
              />
              <path
                d="M175 -30L510 550M-20 427L950 111"
                stroke="#17211b"
                strokeWidth="36"
              />
              <path
                d="M175 -30L510 550M-20 427L950 111"
                stroke="#75786a"
                strokeWidth="24"
              />
              <path
                d="M175 -30L510 550M-20 427L950 111"
                stroke="#b2ae8a"
                strokeWidth="1.2"
                strokeDasharray="8 9"
                strokeOpacity=".5"
              />
              <path
                d="M398 -10L434 94L622 56L677 202M419 330L574 462L788 391L731 250"
                stroke="#525d4a"
                strokeWidth="13"
                fill="none"
              />
              {[
                [354, 80, 98, 50, -17],
                [486, 57, 102, 48, -17],
                [570, 119, 58, 74, -17],
                [760, 232, 103, 63, -17],
                [680, 382, 86, 50, -17],
                [505, 388, 67, 50, 39],
                [426, 167, 76, 51, -17],
              ].map(([x, y, w, h, rotate], i) => (
                <g key={i} transform={`rotate(${rotate} ${x} ${y})`}>
                  <rect
                    x={x + 5}
                    y={y + 7}
                    width={w}
                    height={h}
                    fill="#15201a"
                    opacity=".6"
                  />
                  <rect
                    x={x}
                    y={y}
                    width={w}
                    height={h}
                    rx="2"
                    fill={i % 2 ? "#606656" : "#747566"}
                  />
                  <rect x={x} y={y} width={w} height={h} fill="url(#roof)" />
                  <path
                    d={`M${x + w / 2} ${y}v${h}`}
                    stroke="#9b9b82"
                    strokeOpacity=".4"
                  />
                </g>
              ))}
              <path
                d="M333 156L675 104L799 338L456 451Z"
                fill="#b5e879"
                fillOpacity=".04"
                stroke="#b9e785"
                strokeOpacity=".85"
                strokeWidth="1.5"
                strokeDasharray="6 5"
              />
              {routes && (
                <>
                  <path
                    d="M361 175L646 130L664 164L380 209L399 243L683 198L702 232L418 277"
                    stroke="#d0ee96"
                    strokeWidth="2"
                    strokeOpacity=".85"
                    fill="none"
                  />
                  <path
                    d="M437 312L720 267L739 300L456 345L475 379L758 334L777 367L494 412"
                    stroke="#83bfc6"
                    strokeWidth="2"
                    strokeOpacity=".85"
                    fill="none"
                  />
                  <circle
                    cx="399"
                    cy="243"
                    r="22"
                    fill="#d0ee96"
                    opacity=".08"
                  />
                  <circle
                    cx="399"
                    cy="243"
                    r="11"
                    fill="#1e2b25"
                    stroke="#d0ee96"
                  />
                  <path d="m394 247 5-11 5 11-5-2z" fill="#d0ee96" />
                  <circle
                    cx="739"
                    cy="300"
                    r="20"
                    fill="#83bfc6"
                    opacity=".08"
                  />
                  <circle
                    cx="739"
                    cy="300"
                    r="11"
                    fill="#1e2b25"
                    stroke="#83bfc6"
                  />
                  <path d="m734 304 5-11 5 11-5-2z" fill="#83bfc6" />
                </>
              )}
              {pins.map((pin) => (
                <g
                  key={pin.id}
                  role="button"
                  tabIndex={0}
                  aria-label={pin.label}
                  aria-pressed={selected === pin.id}
                  className="map-pin"
                  onClick={() => onSelect(pin.id)}
                  onKeyDown={(event) => {
                    if (event.key === "Enter" || event.key === " ") {
                      event.preventDefault();
                      onSelect(pin.id);
                    }
                  }}
                  transform={`translate(${pin.x} ${pin.y})`}
                >
                  <title>{pin.label}</title>
                  <circle
                    r="22"
                    fill="#e9b66e"
                    opacity={selected === pin.id ? ".17" : ".06"}
                  />
                  <circle
                    r="10"
                    fill="#e8ba75"
                    stroke="#202b24"
                    strokeWidth="3"
                  />
                  <circle r="3" fill="#473c29" />
                </g>
              ))}
            </g>
          )}
          {grid && (
            <rect
              width="920"
              height="510"
              fill="url(#map-grid)"
              pointerEvents="none"
            />
          )}
          <path
            d="M460 237v36M442 255h36"
            stroke="#dae3d6"
            strokeOpacity=".25"
          />
        </svg>
        {demo ? (
          <>
            <div className="map-area-label">
              <span className="status-dot lime" />
              DEMO SURVEY · SECTOR A
            </div>
            <div className="map-device alpha">
              <span className="status-dot lime" />
              ALPHA
            </div>
            <div className="map-device bravo">
              <span className="status-dot blue" />
              BRAVO
            </div>
            <div className="map-site-label">
              {pins.find((pin) => pin.id === selected)?.label ?? pins[0].label}
              <span>Illustrative site</span>
            </div>
          </>
        ) : (
          <div className="map-empty">
            <div className="empty-icon">
              <ScanLine size={27} strokeWidth={1.3} />
            </div>
            <h3>Ready to map your survey</h3>
            <p>
              Located captures will appear here.
              <br />
              Camera positions have not been supplied yet.
            </p>
            <span className="small-badge">No position data</span>
          </div>
        )}
        {layers && (
          <div className="layer-menu">
            <strong>Map layers</strong>
            <label>
              <input
                type="checkbox"
                checked={grid}
                onChange={(event) => setGrid(event.target.checked)}
              />
              Survey grid
            </label>
            <label>
              <input
                type="checkbox"
                checked={routes}
                disabled={!demo}
                onChange={(event) => setRoutes(event.target.checked)}
              />
              {demo ? "Sample routes" : "Routes unavailable"}
            </label>
          </div>
        )}
        <div className="map-compass">
          <span>N</span>
          <LocateFixed size={22} strokeWidth={1.3} />
        </div>
        <div className="map-tools">
          <button
            aria-label="Zoom in"
            disabled={!demo || zoom >= 1.6}
            onClick={() => setZoom((z) => Math.min(1.6, z + 0.2))}
          >
            <Plus size={17} />
          </button>
          <button
            aria-label="Zoom out"
            disabled={!demo || zoom <= 0.8}
            onClick={() => setZoom((z) => Math.max(0.8, z - 0.2))}
          >
            <Minus size={17} />
          </button>
          <button aria-label="Reset map view" onClick={() => setZoom(1)}>
            <Crosshair size={17} />
          </button>
        </div>
        <div className="map-caption">
          <span>
            {demo
              ? "Illustration · no geographic coordinates"
              : "Local coordinates · awaiting survey data"}
          </span>
          <span>{Math.round(zoom * 100)}%</span>
        </div>
      </div>
      <div className="map-legend">
        <span>
          <i className="legend-line lime" />
          {demo ? "Alpha route" : "Device routes"}
        </span>
        {demo && (
          <span>
            <i className="legend-line blue" />
            Bravo route
          </span>
        )}
        <span>
          <i className="legend-circle" />
          Potential site
        </span>
        <span className="map-note">
          {demo ? "Sample positions and routes" : "Spatial mapping pending"}
        </span>
      </div>
    </section>
  );
}
