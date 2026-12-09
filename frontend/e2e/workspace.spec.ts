import { test, expect } from "@playwright/test";

test("real upload reaches FastAPI and stays capture-only without weights", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.getByText("Station connected")).toBeVisible();
  await page
    .getByRole("button", { name: /^Upload image$/ })
    .first()
    .click();
  await page.getByLabel("Device ID").fill("browser-test");
  // One opaque 1×1 PNG. The receiver must really decode and save it.
  await page.getByLabel("Capture image", { exact: true }).setInputFiles({
    name: "pilot.png",
    mimeType: "image/png",
    buffer: Buffer.from(
      "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+aSx0AAAAASUVORK5CYII=",
      "base64",
    ),
  });
  await page.getByRole("button", { name: "Upload capture" }).click();
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByText("Image saved · model not run")).toBeVisible();
  await expect(page.getByText("No position data")).toBeVisible();
  await expect(page.getByText("Station connected")).toBeVisible();
  await page.getByRole("button", { name: /^Captures/ }).click();
  await page.getByLabel("Filter by device").selectOption("browser-test");
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).not.toContain("demo");
  const stream = await download.createReadStream();
  const chunks: Buffer[] = [];
  for await (const chunk of stream!) chunks.push(Buffer.from(chunk));
  const record = JSON.parse(Buffer.concat(chunks).toString());
  expect(record.source).toBe("local_station");
  expect(
    record.frames.every(
      (frame: { mode: string; detections: unknown }) =>
        frame.mode === "capture_only" && frame.detections === null,
    ),
  ).toBe(true);
  expect(errors).toEqual([]);
});

test("demo exploration, keyboard dialogs and export are isolated from real captures", async ({
  page,
}) => {
  await page.goto("/");
  await page.getByLabel("Data source").selectOption("demo");
  await expect(
    page.getByText(
      "Sample images, detections and routes. No hardware is connected.",
    ),
  ).toBeVisible();
  await page.getByRole("button", { name: "Layers", exact: true }).click();
  await page.getByLabel("Survey grid", { exact: true }).uncheck();
  await page.getByRole("button", { name: "Layers", exact: true }).click();
  await page.getByRole("button", { name: "Zoom in" }).click();
  await expect(page.getByText("120%", { exact: true })).toBeVisible();
  await page.getByRole("button", { name: "Reset map view" }).click();
  await page.screenshot({ path: "../docs/frontend-demo.png", fullPage: true });
  await page.getByRole("button", { name: "Preferences" }).click();
  await expect(page.getByRole("dialog")).toBeVisible();
  await page.keyboard.press("Escape");
  await expect(page.getByRole("dialog")).toHaveCount(0);
  await expect(page.getByRole("button", { name: "Preferences" })).toBeFocused();
  await page.getByRole("button", { name: /^Captures/ }).click();
  await page.getByLabel("Search captures").fill("Trash Dump");
  await expect(page.getByRole("row")).toHaveCount(3);
  const downloadPromise = page.waitForEvent("download");
  await page.getByRole("button", { name: "Export JSON" }).click();
  const download = await downloadPromise;
  expect(download.suggestedFilename()).toContain("demo");
  await page.getByLabel("Data source").selectOption("local");
  await expect(page.getByText("Station connected")).toBeVisible();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await expect(page.getByText("No position data")).toBeVisible();
  await expect(page.getByText("uav-alpha", { exact: true })).toHaveCount(0);
});

test("mobile navigation works without document overflow", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/");
  await page.getByLabel("Data source").selectOption("demo");
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("button", { name: "Devices", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: /Device activity/ }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("button", { name: "Overview", exact: true }).click();
  await page.screenshot({
    path: "../docs/frontend-mobile.png",
    fullPage: true,
  });
});
