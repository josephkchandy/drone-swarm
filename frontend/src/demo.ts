import type { StationSnapshot } from "./types";

// UI fixtures only. Never written to the receiver or included in live exports.
export function createDemoSnapshot(now = Date.now()): StationSnapshot {
  const labels = [
    "Containers with Stagnant Water",
    "Natural Water Collectors",
    "Trash Dump",
  ];
  return {
    health: { status: "ok", mode: "inference" },
    frames: Array.from({ length: 8 }, (_, index) => ({
      schema_version: 1,
      frame_id: `20261209T0400${String(index).padStart(2, "0")}000000Z_${String(index).padStart(8, "0")}`,
      device_id: index % 3 === 0 ? "uav-alpha" : "uav-bravo",
      captured_at: new Date(now - (index * 43 + 15) * 1000).toISOString(),
      received_at: new Date(now - (index * 43 + 14) * 1000).toISOString(),
      source_name: "Illustrative capture",
      source_sha256: "demo",
      width: 640,
      height: 480,
      mode: "inference",
      model: { weights_name: "Demo model · illustrative results" },
      inference_ms: 104 + index * 7,
      detections:
        index === 3 || index === 6
          ? []
          : [
              {
                class_id: index % 3,
                class_name: labels[index % 3],
                confidence: 0.89 - index * 0.025,
                xyxy: [160, 105, 420, 355],
              },
            ],
    })),
  };
}
