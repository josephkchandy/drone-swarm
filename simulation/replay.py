"""Render a successful tracks.csv run as an offline MP4."""

import argparse
import csv
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont
from planner import arrived, plan


@lru_cache
def font(size):
    return ImageFont.truetype("DejaVuSans.ttf", size)


def point(p):
    return (int(145 + p[0] * 9), int(460 - p[1] * 9))


parser = argparse.ArgumentParser()
parser.add_argument("--sensors", help="Sensor CSV from the same run as tracks.csv")
args = parser.parse_args()
readings = [{} for _ in range(3)]
if args.sensors:
    with open(args.sensors) as f:
        for r in csv.DictReader(f):
            readings[int(r["id"]) - 1].setdefault(r["sensor"], []).append(
                (int(r["ms"]), r)
            )


def summary(i, now):
    def sample(key, field):
        return next(
            (
                r[field]
                for ms, r in reversed(readings[i].get(key, []))
                if now - 500 <= ms <= now
            ),
            None,
        )

    gps = sample("GPS_RAW_INT", "v4") or "—"
    flow = sample("OPTICAL_FLOW", "v3") or "—"
    imu = "on" if sample("RAW_IMU", "v3") else "—"
    dist = sample("RANGEFINDER", "v2")
    height = (
        "—"
        if not dist
        else ("out" if dist == "out_of_range" else f"{float(dist):.2f} m")
    )
    return f"Sat {gps}   IMU {imu}   Flow Q {flow}   ToF* {height}"


routes = plan()
traces = [[], [], []]
with open("tracks.csv") as stream:
    for row in list(csv.reader(stream))[1:]:
        i = int(row[0]) - 1
        ms = int(row[1])
        target = float(row[6]) if len(row) > 6 else 10.0
        p = tuple(map(float, row[2:5]))
        traces[i].append((ms, p, row[5]))
visits = []
for route, trace in zip(routes, traces, strict=True):
    visits.append(
        [
            next(
                t
                for t, p, s in trace
                if s == f"cell {j}"
                and arrived(p, g, 2.01)
                and abs(p[2] - target) <= 1.51
            )
            for j, g in enumerate(route)
        ]
    )
    if trace[-1][2] != "land" or trace[-1][1][2] > 0.5:
        raise ValueError("Landing incomplete")
    print("16 points verified", trace[-1])
start = min(t for tr in traces for t, p, s in tr if s == "arm") - 500
end = max(tr[-1][0] for tr in traces)
colors = ["#5bd4ff", "#bda1ff", "#72e4ae"]
with subprocess.Popen(
    [
        "ffmpeg",
        "-loglevel",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        "1280x720",
        "-r",
        "20",
        "-i",
        "-",
        "-c:v",
        "libx264",
        "-threads",
        "3",
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        "SwarmFlight.mp4",
    ],
    stdin=subprocess.PIPE,
) as encoder:
    for now in range(start, end + 8000, 200):
        frame = Image.new("RGB", (1280, 720), "#091724")
        d = ImageDraw.Draw(frame)

        def label(x, y, text, size=21, color="#d8e6f1", d=d):
            d.text((x, y), text, font=font(size), fill=color)

        label(54, 30, "Three-drone survey", 36)
        label(
            55,
            83,
            "ArduCopter SITL   /   MAVLink telemetry replay   /   4× speed",
            20,
            "#9ab7cc",
        )
        label(1010, 48, f"{(min(now, end) - start) / 1000:05.1f} s", 32)
        d.rounded_rectangle((54, 135, 1226, 520), 16, "#102533")
        for x in range(145, 1140, 90):
            d.line((x, 156, x, 495), "#254050")
        for y in range(190, 461, 90):
            d.line((92, y, 1188, y), "#254050")
        for i, (route, tr, col) in enumerate(zip(routes, traces, colors, strict=True)):
            pts = [point(p) for t, p, s in tr if t <= now]
            t, p, s = next(r for r in reversed(tr) if r[0] <= now)
            d.line(list(map(point, route)), "#486073", 2)
            if len(pts) > 1:
                d.line(pts, col, 4)
            total = sum(v <= now for v in visits[i])
            for j, g in enumerate(route):
                x, y = point(g)
                d.ellipse(
                    (x - 7, y - 7, x + 7, y + 7),
                    col if j < total else "#102533",
                    col,
                    2,
                )
            x, y = point(p)
            d.ellipse((x - 17, y - 17, x + 17, y + 17), "#071621", col, 3)
            d.text((x, y), str(i + 1), font=font(20), anchor="mm", fill="white")
            left = 65 + i * 397
            label(left, 545, f"UAV {i + 1}    /    {total} of 16 points", 23, col)
            state = "Survey" if s.startswith("cell") else s.capitalize()
            if now >= tr[-1][0]:
                state = "Landed"
            label(left, 587, f"{state}    ·    {max(0, p[2]):.1f} m altitude")
            if args.sensors:
                label(left, 622, summary(i, now), 16, col)
        label(
            60,
            666,
            "* ToF is a range proxy. Flow Q is optical-flow quality. A dash indicates no recent valid sample."
            if args.sensors
            else "Simulated GPS positions   •   Grid spacing 10 m   •   Each flight aligned by autopilot boot time",
            19,
            "#9ab7cc",
        )
        encoder.stdin.write(frame.tobytes())
if encoder.returncode:
    raise RuntimeError("Video encoding failed")
