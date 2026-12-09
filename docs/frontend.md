# Ground-station frontend

First implementation: 9 December 2026. The frontend lives in `frontend/` in the
same repository as the Python receiver. Its map-first workspace takes general
layout inspiration from Mission Planner; the interface and illustration assets
are original. No Mission Planner source code or assets are included.

![Desktop demo workspace — illustrative data](frontend-demo.png)

[Mobile workspace screenshot](frontend-mobile.png)

## Run locally

Use Node.js 24 LTS and the existing Python 3.10–3.12 environment.

In a terminal at the repository root, activate your Python environment and run:

```powershell
python -m pip install -e ".[web,dev]"
swarm serve
```

In a second terminal:

```powershell
cd frontend
npm ci
npm run dev
```

Open **http://127.0.0.1:5173**. The frontend starts in **Local station** mode.
Choose **Demo workspace** to explore sample captures and the illustrated survey.
The original receiver viewer remains available at http://127.0.0.1:8000.

Without weights, uploads are saved as `capture_only`, and `detections` remains
`null`. To run inference, restart the Python receiver with a trusted trained model:

```powershell
swarm serve --weights path/to/best.pt --device 0
```

## Implemented workflows

- Overview with a survey area, capture inspection, device sightings and statistics.
- Raw-image upload with device IDs, drag-and-drop, format and size validation,
  receiver error reporting and cancellation.
- Automatic refresh every five seconds; ten-second and manual options in Preferences.
- Capture selection, device/result filters, text search and filtered JSON exports.
- Capture history with receive timestamps and measured inference latency.
- Device activity derived from received frames, without fabricated battery or
  connection telemetry.
- Local browser time display, while exports preserve the original timestamps.
- Explicit demo fixtures, sample positions and an original SVG illustration.
- Small-screen layout, keyboard controls, native dialogs and reduced-motion support.

Statistics and exports cover the receiver's **100 most recent frames**, rather
than all-time totals. Detection counts may contain repeat observations of the same
site; deduplication is a later milestone. Capture-only frames never count as
successful negative detections. Model confidence is not a breeding probability.

## API connection

Vite development and preview servers proxy `/api/*` to `http://127.0.0.1:8000`,
removing the `/api` prefix. No backend CORS change is required.

| Frontend request | Existing receiver endpoint |
| --- | --- |
| `GET /api/health` | `GET /health` |
| `GET /api/recent?limit=100` | `GET /recent?limit=100` |
| `POST /api/frames` | `POST /frames` |
| `GET /api/image/{device_id}/{frame_id}` | `GET /image/{device_id}/{frame_id}` |

Uploads contain raw image bytes and `X-Device-ID`. A manually uploaded image does
not invent an `X-Captured-At`; the receiver records its actual receive time.
Stored camera capture timestamps are preserved in exports when available.

Failed refreshes retain the last local snapshot with a connection-lost notice.
The UI never automatically switches to demo data. Demo uploads are blocked, and
demo exports are explicitly identified by source and filename.

## Build and verify

```powershell
npm run build
npm run lint
npm test
```

To run browser integration checks, install the Python package's web extra first:

```powershell
npx playwright install chromium
npm run test:e2e
```

The browser tests start both servers, perform a real PNG upload through Vite to
FastAPI, verify JSON export semantics, exercise demo isolation and dialogs, and
check mobile navigation and document overflow. They save screenshots to
`docs/frontend-demo.png` and `docs/frontend-mobile.png`. Test captures are stored
under ignored `runs/frontend-e2e/`. Close other processes on ports 8000 and 5173
before running these tests to ensure their isolated test receiver is used.

An existing compatible Chromium can be selected with the optional
`PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` environment variable.

For a local production-build preview:

```powershell
npm run build
npm run preview
```

Open http://127.0.0.1:4173 with the Python receiver running. Opening `dist/index.html`
directly is not supported: it needs an HTTP server and the `/api` proxy.

## Remaining integration

Live position mapping, mission planning/execution, fleet coordination, flight
commands and telemetry are not implemented by this UI. The local map remains an
empty grid until a location-aware backend is added. The demo survey is an
illustration without geographic coordinates. Camera firmware and a real trained
model remain separate project milestones.
