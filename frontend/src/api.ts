import type { FrameRecord, StationSnapshot } from "./types";

export const MAX_IMAGE_BYTES = 8 * 1024 * 1024;
export const DEVICE_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$/;
const IMAGE_TYPES = new Set([
  "image/jpeg",
  "image/png",
  "image/webp",
  "image/bmp",
]);

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

export function isFrame(value: unknown): value is FrameRecord {
  if (!isObject(value)) return false;
  const { detections, mode, inference_ms: latency } = value;
  return (
    typeof value.frame_id === "string" &&
    /^\d{8}T\d{12}Z_[a-f0-9]{8}$/.test(value.frame_id) &&
    typeof value.device_id === "string" &&
    DEVICE_ID_PATTERN.test(value.device_id) &&
    typeof value.received_at === "string" &&
    Number.isFinite(Date.parse(value.received_at)) &&
    (value.captured_at === null ||
      (typeof value.captured_at === "string" &&
        Number.isFinite(Date.parse(value.captured_at)))) &&
    typeof value.width === "number" &&
    value.width > 0 &&
    typeof value.height === "number" &&
    value.height > 0 &&
    (latency === null ||
      (typeof latency === "number" &&
        Number.isFinite(latency) &&
        latency >= 0)) &&
    (value.model === null || isObject(value.model)) &&
    ((mode === "capture_only" && detections === null) ||
      (mode === "inference" &&
        Array.isArray(detections) &&
        detections.every(
          (item: unknown) =>
            isObject(item) &&
            typeof item.class_id === "number" &&
            typeof item.class_name === "string" &&
            typeof item.confidence === "number" &&
            item.confidence >= 0 &&
            item.confidence <= 1 &&
            Array.isArray(item.xyxy) &&
            item.xyxy.length === 4 &&
            item.xyxy.every(
              (n: unknown) => typeof n === "number" && Number.isFinite(n),
            ),
        )))
  );
}

async function requestJson(
  path: string,
  options: RequestInit = {},
): Promise<unknown> {
  const signal = options.signal
    ? AbortSignal.any([options.signal, AbortSignal.timeout(15_000)])
    : AbortSignal.timeout(15_000);
  const response = await fetch(`/api${path}`, { ...options, signal });
  if (!response.ok) {
    let message = `Station request failed (${response.status}).`;
    try {
      const body: unknown = await response.json();
      if (isObject(body) && typeof body.detail === "string")
        message = body.detail;
    } catch {
      /* A disconnected proxy may return an empty response. */
    }
    throw new Error(message);
  }
  return response.json();
}

export async function getSnapshot(
  signal: AbortSignal,
): Promise<StationSnapshot> {
  const [health, frames] = await Promise.all([
    requestJson("/health", { signal }),
    requestJson("/recent?limit=100", { signal }),
  ]);
  if (
    !isObject(health) ||
    health.status !== "ok" ||
    (health.mode !== "capture_only" && health.mode !== "inference") ||
    !Array.isArray(frames) ||
    !frames.every(isFrame)
  ) {
    throw new Error(
      "The station returned an unsupported response. Check the backend version.",
    );
  }
  return {
    health: { status: "ok", mode: health.mode },
    frames: [...frames].sort(
      (a, b) => Date.parse(b.received_at) - Date.parse(a.received_at),
    ),
  };
}

export function validateUpload(file: File, deviceId: string): string | null {
  if (!DEVICE_ID_PATTERN.test(deviceId))
    return "Use 1–64 letters, numbers, underscores or hyphens for the device ID.";
  if (!IMAGE_TYPES.has(file.type))
    return "Choose a JPEG, PNG, WebP or BMP image.";
  if (file.size === 0 || file.size > MAX_IMAGE_BYTES)
    return "Choose an image between 1 byte and 8 MiB.";
  return null;
}

export async function uploadFrame(
  file: File,
  deviceId: string,
  signal: AbortSignal,
): Promise<FrameRecord> {
  const error = validateUpload(file, deviceId);
  if (error) throw new Error(error);
  const result = await requestJson("/frames", {
    method: "POST",
    headers: { "Content-Type": file.type, "X-Device-ID": deviceId },
    body: file,
    signal,
  });
  if (!isFrame(result))
    throw new Error("The station returned an unsupported capture record.");
  return result;
}

export function imageUrl(frame: FrameRecord): string {
  return `/api/image/${encodeURIComponent(frame.device_id)}/${encodeURIComponent(frame.frame_id)}`;
}
