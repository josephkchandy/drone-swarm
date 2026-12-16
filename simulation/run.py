"""Launch isolated ArduCopter processes and drive the planner via MAVLink."""

import argparse
import asyncio
import csv
import math
import socket
import tempfile
import time
from pathlib import Path

from planner import arrived, survey
from pymavlink import mavutil as mv

M = mv.mavlink
LAT, LON = -35.363261, 149.165230
N = 111320
E = N * math.cos(math.radians(LAT))


def gps(x, y):
    return LAT + y / N, LON + x / E


def settings(profile):
    if profile == "no-gps":
        return "GPS1_TYPE 0\nGPS2_TYPE 0\n"
    if profile == "baseline":
        return ""
    return """SIM_SONAR_SCALE 10
RNGFND1_TYPE 1
RNGFND1_SCALING 10
RNGFND1_PIN 0
RNGFND1_MAX 50
RNGFND1_MIN 0
SIM_FLOW_ENABLE 1
FLOW_TYPE 10
"""


async def flight(i, route, folder, log, ready, sensors, options):
    defaults = folder / "vehicle.parm"
    defaults.write_text(
        Path("copter.parm").read_text() + "\n" + settings(options.profile)
    )
    counts = dict.fromkeys(["RAW_IMU", "GPS_RAW_INT", "OPTICAL_FLOW", "RANGEFINDER"], 0)
    boot_ms = 0

    def observe(m, typ, phase):
        nonlocal boot_ms
        if typ == "SYSTEM_TIME" or typ == "GLOBAL_POSITION_INT":
            boot_ms = m.time_boot_ms
        if typ not in counts:
            return
        if typ == "RAW_IMU":
            data = [m.xacc, m.yacc, m.zacc, m.xgyro, m.ygyro, m.zgyro]
        elif typ == "GPS_RAW_INT":
            data = [m.fix_type, m.lat / 1e7, m.lon / 1e7, m.satellites_visible]
            if m.fix_type < 3:
                return
        elif typ == "OPTICAL_FLOW":
            data = [m.flow_x, m.flow_y, m.quality]
            if m.quality == 0:
                return
        else:
            if not math.isfinite(m.distance) or m.distance <= 0:
                return
            data = [
                round(m.distance, 3),
                round(m.distance, 3)
                if m.distance <= options.tof_max
                else "out_of_range",
            ]
        counts[typ] += 1
        sensors.writerow([i, boot_ms, phase, typ, *data, *([""] * (6 - len(data)))])

    home = gps(*route[0])
    with open(folder / "sitl.log", "w") as out:  # noqa: ASYNC230
        proc = await asyncio.create_subprocess_exec(
            str(Path("arducopter").resolve()),
            "-I",
            str(i - 1),
            "--sysid",
            str(i),
            "-M",
            "+",
            "-s",
            "4",
            "-O",
            f"{home[0]},{home[1]},584,0",
            "--defaults",
            str(defaults.resolve()),
            cwd=folder,
            stdout=out,
            stderr=out,
        )
        link = None
        try:
            for _ in range(60):
                await asyncio.sleep(0.1)
                if proc.returncode is not None:
                    raise RuntimeError((folder / "sitl.log").read_text()[-600:])
                try:
                    link = mv.mavlink_connection(
                        f"tcp:127.0.0.1:{5760 + 10 * (i - 1)}", retries=1
                    )
                    break
                except OSError:
                    pass
            if link is None:
                raise TimeoutError("No SITL connection")
            last = 0

            def cmd(code, *args):
                link.mav.command_long_send(
                    i, 1, code, 0, *args, *([0] * (7 - len(args)))
                )

            async def wait(label, check, limit=35):
                nonlocal last
                end = time.monotonic() + limit
                while time.monotonic() < end:
                    if time.monotonic() - last > 0.18:
                        link.mav.heartbeat_send(
                            M.MAV_TYPE_GCS, M.MAV_AUTOPILOT_INVALID, 0, 0, 0
                        )
                        last = time.monotonic()
                    m = link.recv_match(blocking=False)
                    if m is None:
                        await asyncio.sleep(0.008)
                        continue
                    if m.get_srcSystem() != i:
                        continue
                    typ = m.get_type()
                    observe(m, typ, label)
                    if typ == "STATUSTEXT" and i == 1:
                        print(m.text, flush=True)
                    if typ == "GLOBAL_POSITION_INT" and m.lat:
                        pos = (
                            (m.lon * 1e-7 - LON) * E,
                            (m.lat * 1e-7 - LAT) * N,
                            m.relative_alt / 1000,
                        )
                        log.writerow(
                            [
                                i,
                                m.time_boot_ms,
                                *[round(v, 2) for v in pos],
                                label,
                                options.altitude,
                                options.layout,
                            ]
                        )
                    else:
                        pos = None
                    if check(m, typ, pos):
                        return
                raise TimeoutError(f"UAV {i} {label}")

            await wait(
                "boot",
                lambda m, k, p: (
                    k == "HEARTBEAT" and m.autopilot == M.MAV_AUTOPILOT_ARDUPILOTMEGA
                ),
            )
            link.mav.request_data_stream_send(i, 1, M.MAV_DATA_STREAM_ALL, 5, 1)
            for mid in (27, 24, 100, 173, 33):
                cmd(M.MAV_CMD_SET_MESSAGE_INTERVAL, mid, 200000)
            if options.profile == "no-gps":
                await wait("diagnostic", lambda m, k, p: boot_ms >= 45000)
                print(i, counts, flush=True)
                if counts["GPS_RAW_INT"] or not counts["RAW_IMU"]:
                    raise RuntimeError(
                        "Unexpected GPS fix or missing inertial readings"
                    )
                return
            await wait(
                "GPS",
                lambda m, k, p: (
                    p and m.time_boot_ms > 42000 and arrived(p, route[0], 3)
                ),
            )
            print(i, counts, flush=True)
            required = ["RAW_IMU", "GPS_RAW_INT"]
            if options.profile == "full":
                required += ["OPTICAL_FLOW"]
            if any(not counts[k] for k in required):
                raise RuntimeError(f"Missing sensor stream: {counts}")
            cmd(M.MAV_CMD_DO_SET_MODE, 1, 4)
            await wait(
                "GUIDED", lambda m, k, p: k == "HEARTBEAT" and m.custom_mode == 4
            )
            ready.add(i)
            await wait("sync", lambda m, k, p: len(ready) == 3)
            cmd(M.MAV_CMD_COMPONENT_ARM_DISARM, 1)
            await wait(
                "arm", lambda m, k, p: k == "HEARTBEAT" and m.base_mode & 128, 15
            )
            cmd(M.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, options.altitude)
            await wait("climb", lambda m, k, p: p and p[2] >= options.altitude - 0.5)
            for j, goal in enumerate(route):
                lat, lon = gps(*goal)
                link.mav.set_position_target_global_int_send(
                    0,
                    i,
                    1,
                    M.MAV_FRAME_GLOBAL_RELATIVE_ALT_INT,
                    3576,
                    round(lat * 1e7),
                    round(lon * 1e7),
                    options.altitude,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                    0,
                )
                await wait(
                    f"cell {j}",
                    lambda m, k, p, goal=goal: (
                        p and arrived(p, goal) and abs(p[2] - options.altitude) < 1.5
                    ),
                )
                print(f"UAV {i} visited {j + 1}/{len(route)}", flush=True)
            cmd(M.MAV_CMD_DO_SET_MODE, 1, 6)
            await wait("RTL", lambda m, k, p: k == "HEARTBEAT" and m.custom_mode == 6)
            await wait(
                "return", lambda m, k, p: p and arrived(p, route[0], 3) and p[2] < 0.5
            )
            await wait(
                "land", lambda m, k, p: k == "HEARTBEAT" and not m.base_mode & 128
            )
            print(i, counts, flush=True)
            if options.profile == "full" and not counts["RANGEFINDER"]:
                raise RuntimeError("No range observations")
            print(f"UAV {i} returned and disarmed", flush=True)
        finally:
            if link:
                link.close()
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


async def main(options):
    for port in (5760, 5770, 5780):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(("127.0.0.1", port))
    ready = set()
    with (
        tempfile.TemporaryDirectory() as root,
        open(  # noqa: ASYNC230
            "diagnostic.csv" if options.profile == "no-gps" else "tracks.csv",
            "w",
            newline="",
        ) as f,
        open(f"sensors-{options.profile}.csv", "w", newline="") as sf,  # noqa: ASYNC230
    ):
        sensors = csv.writer(sf)
        sensors.writerow(
            ["id", "ms", "phase", "sensor", "v1", "v2", "v3", "v4", "v5", "v6"]
        )
        log = csv.writer(f)
        log.writerow(
            ["id", "ms", "east", "north", "alt", "phase", "target_m", "layout"]
        )
        async with asyncio.TaskGroup() as group:
            for i, route in enumerate(survey(options.layout), 1):
                folder = Path(root) / str(i)
                folder.mkdir()
                group.create_task(
                    flight(i, route, folder, log, ready, sensors, options)
                )
    if options.profile == "no-gps":
        print("PASS: no GPS fixes, global survey withheld before arming")
        return
    print("PASS: all 48 survey waypoints and 3 returns verified")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--profile", choices=["full", "baseline", "no-gps"], default="full"
    )
    parser.add_argument(
        "--tof-max",
        type=float,
        default=4.0,
        help="Maximum metres for logged short-range proxy",
    )
    parser.add_argument(
        "--altitude",
        type=float,
        default=3.0,
        help="Survey altitude in simulated metres",
    )
    parser.add_argument("--layout", choices=["parallel", "aligned"], default="parallel")
    args = parser.parse_args()
    if not 2 <= args.altitude <= 30:
        parser.error("Select a survey height between 2 and 30 m")
    if not 0 < args.tof_max <= 50:
        parser.error("tof-max must be positive and at most 50 m")
    asyncio.run(main(args))
