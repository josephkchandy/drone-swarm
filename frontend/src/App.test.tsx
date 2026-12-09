import {
  act,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import App from "./App";
import { createDemoSnapshot } from "./demo";

function mockStation() {
  vi.stubGlobal(
    "fetch",
    vi.fn(async (url: string) =>
      Response.json(
        url.includes("/health") ? { status: "ok", mode: "capture_only" } : [],
      ),
    ),
  );
}

describe("ground station workspace", () => {
  it("starts with real station data and does not manufacture detections or device positions", async () => {
    mockStation();
    render(<App />);
    expect(await screen.findByText("Station connected")).toBeInTheDocument();
    expect(screen.getByText("Capture-only mode")).toBeInTheDocument();
    expect(screen.getByText("No position data")).toBeInTheDocument();
    expect(screen.getByText("No camera sources yet")).toBeInTheDocument();
    expect(screen.queryByText("uav-alpha")).not.toBeInTheDocument();
  });

  it("does not silently substitute demo data when the station is offline", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new Error("Network unavailable")),
    );
    render(<App />);
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Local station unavailable",
    );
    expect(screen.getByLabelText("Data source")).toHaveValue("local");
    expect(screen.queryByText("uav-alpha")).not.toBeInTheDocument();
  });

  it("allows explicit demo exploration, filters captures and keeps uploads out of the demo", async () => {
    mockStation();
    render(<App />);
    fireEvent.change(screen.getByLabelText("Data source"), {
      target: { value: "demo" },
    });
    expect(
      screen.getByText(/Sample images, detections and routes/),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /^Upload image$/ }));
    expect(screen.getByRole("status")).toHaveTextContent(
      "Switch to Local station",
    );
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /Captures/ }));
    fireEvent.change(screen.getByLabelText("Filter by device"), {
      target: { value: "uav-alpha" },
    });
    fireEvent.change(screen.getByLabelText("Search captures"), {
      target: { value: "Containers" },
    });
    expect(screen.getAllByRole("row")).toHaveLength(2);
  });

  it("ignores a delayed local response after the user switches to the demo workspace", async () => {
    let resolveFrames!: (response: Response) => void;
    vi.stubGlobal(
      "fetch",
      vi.fn((url: string) =>
        url.includes("/health")
          ? Promise.resolve(
              Response.json({ status: "ok", mode: "capture_only" }),
            )
          : new Promise<Response>((resolve) => {
              resolveFrames = resolve;
            }),
      ),
    );
    render(<App />);
    fireEvent.change(screen.getByLabelText("Data source"), {
      target: { value: "demo" },
    });
    await act(async () => resolveFrames(Response.json([])));
    expect(screen.getByLabelText("Data source")).toHaveValue("demo");
    expect(
      screen.getByText(/Sample images, detections and routes/),
    ).toBeInTheDocument();
    expect(screen.getByRole("button", { name: /Captures/ })).toHaveTextContent(
      "8",
    );
  });

  it("uploads to the real receiver and preserves the capture-only result", async () => {
    const fixture = {
      ...createDemoSnapshot().frames[0],
      device_id: "desk-test",
      mode: "capture_only",
      detections: null,
      model: null,
      inference_ms: null,
    };
    let uploaded = false;
    const fetchMock = vi.fn(async (url: string, options?: RequestInit) => {
      if (options?.method === "POST") {
        uploaded = true;
        return Response.json(fixture, { status: 201 });
      }
      return Response.json(
        url.includes("/health")
          ? { status: "ok", mode: "capture_only" }
          : uploaded
            ? [fixture]
            : [],
      );
    });
    vi.stubGlobal("fetch", fetchMock);
    render(<App />);
    await screen.findByText("Station connected");
    fireEvent.click(screen.getAllByRole("button", { name: "Upload image" })[0]);
    const dialog = screen.getByRole("dialog");
    fireEvent.change(within(dialog).getByLabelText("Capture image"), {
      target: {
        files: [new File(["bytes"], "frame.png", { type: "image/png" })],
      },
    });
    fireEvent.click(
      within(dialog).getByRole("button", { name: "Upload capture" }),
    );
    await waitFor(() =>
      expect(screen.queryByRole("dialog")).not.toBeInTheDocument(),
    );
    expect(
      await screen.findByText("Image saved · model not run"),
    ).toBeInTheDocument();
    expect(screen.getByRole("status")).toHaveTextContent("no model was run");
  });
});
