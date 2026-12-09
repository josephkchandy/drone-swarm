export type WorkspaceSource = "local" | "demo";
export type View = "overview" | "captures" | "devices" | "history";

export interface Detection {
  class_id: number;
  class_name: string;
  confidence: number;
  xyxy: [number, number, number, number];
}

export interface FrameRecord {
  schema_version: number;
  frame_id: string;
  device_id: string;
  captured_at: string | null;
  received_at: string;
  source_name: string | null;
  source_sha256: string;
  width: number;
  height: number;
  mode: "capture_only" | "inference";
  model: { weights_name?: string; [key: string]: unknown } | null;
  inference_ms: number | null;
  detections: Detection[] | null;
}

export interface StationSnapshot {
  health: { status: "ok"; mode: "capture_only" | "inference" };
  frames: FrameRecord[];
}
