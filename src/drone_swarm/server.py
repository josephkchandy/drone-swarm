"""Small ground-station capture API and recent-images viewer."""

import json
import re
from pathlib import Path

from fastapi import FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, HTMLResponse
from starlette.concurrency import run_in_threadpool

from .io import MAX_IMAGE_BYTES, normalize_timestamp, process_frame, validate_device_id

VIEWER = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Drone Swarm — Captures</title>
<style>body{font:16px system-ui;max-width:1050px;margin:40px auto;padding:0 20px;background:#f5f7fa;color:#18283b}
article{background:white;padding:20px;margin:18px 0;border-radius:12px}img{max-width:100%;max-height:500px}
small{color:#526277}button{padding:10px 18px;cursor:pointer}h1{margin-bottom:6px}</style>
<h1>Drone Swarm</h1><p>Recent camera captures and potential-site detections</p>
<button id="refresh">Refresh captures</button><p id="status"></p><main id="frames"></main>
<script>
async function refresh(){
 const status=document.querySelector('#status'), root=document.querySelector('#frames');
 try {
  const response=await fetch('/recent'); if(!response.ok)throw Error('Could not load captures');
  const frames=await response.json();root.replaceChildren();
  status.textContent=frames.length?'Times below are shown in your local timezone.':'Waiting for the first image.';
  for(const f of frames){
   const card=document.createElement('article'),title=document.createElement('h2'),meta=document.createElement('p');
   title.textContent=f.device_id+' · '+(f.mode==='inference'?'Detection complete':'Capture only');
   meta.textContent='Received '+new Date(f.received_at).toLocaleString()+' · '+f.width+' × '+f.height;
   const image=document.createElement('img');image.alt='Captured frame from '+f.device_id;
   image.src='/image/'+encodeURIComponent(f.device_id)+'/'+encodeURIComponent(f.frame_id);
   const detail=document.createElement('p');
   detail.textContent=f.detections===null?'No model was run on this image.':
    (f.detections.length?f.detections.map(d=>d.class_name+' '+Math.round(d.confidence*100)+'%').join(', '):'No detections above the configured threshold.');
   card.append(title,meta,image,detail);root.append(card);
  }
 }catch(e){status.textContent=e.message;}
}
document.querySelector('#refresh').onclick=refresh;refresh();
</script></html>"""


def create_app(output_root="runs/captures", detector=None):
    root = Path(output_root).resolve()
    root.mkdir(parents=True, exist_ok=True)
    app = FastAPI(title="Drone Swarm Ground Station", version="0.1.0")

    @app.get("/", response_class=HTMLResponse)
    def index():
        return VIEWER

    @app.get("/health")
    def health():
        return {"status": "ok", "mode": "inference" if detector is not None else "capture_only"}

    @app.post("/frames", status_code=201)
    async def frames(
        request: Request,
        x_device_id: str = Header(default="camera-1"),
        x_captured_at: str | None = Header(default=None),
    ):
        try:
            validate_device_id(x_device_id)
            normalize_timestamp(x_captured_at)
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        body = bytearray()
        async for chunk in request.stream():
            if len(body) + len(chunk) > MAX_IMAGE_BYTES:
                raise HTTPException(413, "Frame exceeds the 8 MiB limit.")
            body.extend(chunk)
        try:
            result, _ = await run_in_threadpool(
                process_frame,
                bytes(body),
                root,
                device_id=x_device_id,
                captured_at=x_captured_at,
                detector=detector,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        return result

    @app.get("/recent")
    def recent(limit: int = Query(default=20, ge=1, le=100)):
        # Frame IDs start with UTC timestamps, so the basename orders frames across devices.
        files = sorted(root.glob("*/*/result.json"), key=lambda p: p.parent.name, reverse=True)
        return [json.loads(path.read_text(encoding="utf-8")) for path in files[:limit]]

    @app.get("/image/{device_id}/{frame_id}")
    def frame_image(device_id: str, frame_id: str):
        try:
            validate_device_id(device_id)
        except ValueError as exc:
            raise HTTPException(404, "Frame not found.") from exc
        if not re.fullmatch(r"[0-9]{8}T[0-9]{12}Z_[a-f0-9]{8}", frame_id):
            raise HTTPException(404, "Frame not found.")
        directory = root / device_id / frame_id
        image = directory / "annotated.jpg"
        if not image.exists():
            image = directory / "image.jpg"
        if not image.is_file():
            raise HTTPException(404, "Frame not found.")
        return FileResponse(image, media_type="image/jpeg")

    return app
