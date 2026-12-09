import { describe, expect, it, vi } from "vitest";
import {
  getSnapshot,
  isFrame,
  MAX_IMAGE_BYTES,
  uploadFrame,
  validateUpload,
} from "./api";
import { createDemoSnapshot } from "./demo";

describe("receiver contract", () => {
  it("keeps capture-only distinct from a completed inference with no detections", () => {
    const fixture = createDemoSnapshot().frames[0];
    expect(
      isFrame({
        ...fixture,
        mode: "capture_only",
        detections: null,
        model: null,
        inference_ms: null,
      }),
    ).toBe(true);
    expect(isFrame({ ...fixture, detections: [] })).toBe(true);
    expect(isFrame({ ...fixture, mode: "capture_only", detections: [] })).toBe(
      false,
    );
    expect(isFrame({ ...fixture, detections: null })).toBe(false);
  });

  it("rejects malformed records rather than displaying invalid metrics", () => {
    const fixture = createDemoSnapshot().frames[0];
    expect(isFrame({ ...fixture, received_at: "not a date" })).toBe(false);
    expect(isFrame({ ...fixture, inference_ms: -1 })).toBe(false);
    expect(
      isFrame({
        ...fixture,
        detections: [{ ...fixture.detections![0], confidence: 1.2 }],
      }),
    ).toBe(false);
  });

  it("sorts real capture records by receive time and reads the existing routes", async () => {
    const frames = createDemoSnapshot().frames;
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(Response.json({ status: "ok", mode: "inference" }))
      .mockResolvedValueOnce(Response.json([...frames].reverse()));
    vi.stubGlobal("fetch", fetchMock);
    const snapshot = await getSnapshot(new AbortController().signal);
    expect(snapshot.frames[0].frame_id).toBe(frames[0].frame_id);
    expect(fetchMock.mock.calls.map((args) => args[0])).toEqual([
      "/api/health",
      "/api/recent?limit=100",
    ]);
  });

  it("sends raw image bytes and device ID without inventing a capture timestamp", async () => {
    const frame = createDemoSnapshot().frames[0];
    const fetchMock = vi.fn().mockResolvedValue(Response.json(frame));
    vi.stubGlobal("fetch", fetchMock);
    const file = new File(["image bytes"], "capture.jpg", {
      type: "image/jpeg",
    });
    await uploadFrame(file, "camera-1", new AbortController().signal);
    const [path, request] = fetchMock.mock.calls[0];
    expect(path).toBe("/api/frames");
    expect(request.method).toBe("POST");
    expect(request.body).toBe(file);
    expect(request.headers).toEqual({
      "Content-Type": "image/jpeg",
      "X-Device-ID": "camera-1",
    });
  });

  it("surfaces receiver validation messages to the user", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json(
            { detail: "Image could not be decoded." },
            { status: 422 },
          ),
        ),
    );
    await expect(
      uploadFrame(
        new File(["bad"], "bad.jpg", { type: "image/jpeg" }),
        "test",
        new AbortController().signal,
      ),
    ).rejects.toThrow("Image could not be decoded.");
  });

  it("blocks unsupported files, oversized images and invalid device IDs before upload", () => {
    expect(
      validateUpload(
        new File(["svg"], "x.svg", { type: "image/svg+xml" }),
        "camera-1",
      ),
    ).toMatch(/JPEG/);
    expect(
      validateUpload(
        new File([new Uint8Array(MAX_IMAGE_BYTES + 1)], "x.jpg", {
          type: "image/jpeg",
        }),
        "camera-1",
      ),
    ).toMatch(/8 MiB/);
    expect(
      validateUpload(
        new File(["x"], "x.jpg", { type: "image/jpeg" }),
        "../camera",
      ),
    ).toMatch(/device ID/);
  });
});
