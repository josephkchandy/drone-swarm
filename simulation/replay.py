"""Render a successful tracks.csv run as an offline MP4."""

import argparse
import csv
import subprocess
from functools import lru_cache

from PIL import Image, ImageDraw, ImageFont
from planner import arrived, survey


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


layout = None
traces = [[], [], []]
with open("tracks.csv") as stream:
    for row in list(csv.reader(stream))[1:]:
        mode = row[7] if len(row) > 7 else "aligned"
        if layout and layout != mode:
            raise ValueError("Mixed survey layouts")
        layout = mode
        i = int(row[0]) - 1
        ms = int(row[1])
        target = float(row[6]) if len(row) > 6 else 10.0
        p = tuple(map(float, row[2:5]))
        traces[i].append((ms, p, row[5]))
routes = survey(layout)
patterns = (
    ["Row sweep", "Column sweep", "Inward spiral"]
    if layout == "parallel"
    else ["Row sweep"] * 3
)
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

        completed = sum(t <= now for section in visits for t in section)
        label(54, 18, "Parallel area survey", 36)
        label(775, 25, f"{completed} / 48 points", 24, "#8ce4cf")
        d.rounded_rectangle((775, 66, 965, 72), 3, "#24394e")
        if completed:
            d.rounded_rectangle(
                (775, 66, 775 + round(190 * completed / 48), 72), 3, "#8ce4cf"
            )
        label(
            55,
            68,
            "ArduCopter SITL   /   MAVLink telemetry replay   /   4× speed",
            20,
            "#9ab7cc",
        )
        label(1055, 29, f"{(min(now, end) - start) / 1000:05.1f} s", 32)
        for i, (route, tr, col) in enumerate(zip(routes, traces, colors, strict=True)):
            pts = [point(p) for t, p, s in tr if t <= now]
            t, p, s = next(r for r in reversed(tr) if r[0] <= now)
            total = sum(v <= now for v in visits[i])
            left = 100 + 360 * i
            label(
                left + 3,
                106,
                ["WEST", "CENTRE", "EAST"][i] + "   /   " + patterns[i],
                19,
                col,
            )
            for j, g in enumerate(route):
                x, y = point(g)
                fill = (
                    ["#17506a", "#463660", "#155242"][i]
                    if j < total
                    else ["#102b3d", "#201f39", "#102d2b"][i]
                )
                d.rectangle((x - 44, y - 44, x + 44, y + 44), fill)
            d.rectangle((left + 1, 145, left + 358, 505), outline=col, width=2)
            d.line(list(map(point, route)), "#52697a", 2)
            if len(pts) > 1:
                d.line(pts, col, 4)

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
            left = 104 + i * 360
            label(left, 530, f"UAV {i + 1}    /    {total} of 16 points", 23, col)
            state = "Survey" if s.startswith("cell") else s.capitalize()
            if now >= tr[-1][0]:
                state = "Landed"
            label(left, 568, f"{state}    ·    {max(0, p[2]):.1f} m altitude")
            if args.sensors:
                label(left, 604, summary(i, now), 16, col)
        label(
            104,
            640,
            "Shaded cells mark visited centres. Lines show flight tracks. Grid spacing 10 m.",
            19,
        )
        label(
            104,
            668,
            "* ToF is a range proxy. Flow Q is optical-flow quality. A dash indicates no recent valid sample."
            if args.sensors
            else "Simulated GPS positions   •   Grid spacing 10 m   •   Each flight aligned by autopilot boot time",
            19,
            "#9ab7cc",
        )
        encoder.stdin.write(frame.tobytes())
if encoder.returncode:
    raise RuntimeError("Video encoding failed")
