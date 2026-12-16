"""Launch isolated ArduCopter processes and drive the planner via MAVLink."""

import asyncio
import csv
import math
import socket
import tempfile
import time
from pathlib import Path

from planner import arrived, plan
from pymavlink import mavutil as mv

M = mv.mavlink
LAT, LON = -35.363261, 149.165230
N = 111320
E = N * math.cos(math.radians(LAT))


def gps(x, y):
    return LAT + y / N, LON + x / E


async def flight(i, route, folder, log, ready):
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
            str(Path("copter.parm").resolve()),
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
                    if typ == "STATUSTEXT" and i == 1:
                        print(m.text, flush=True)
                    if typ == "GLOBAL_POSITION_INT" and m.lat:
                        pos = (
                            (m.lon * 1e-7 - LON) * E,
                            (m.lat * 1e-7 - LAT) * N,
                            m.relative_alt / 1000,
                        )
                        log.writerow(
                            [i, m.time_boot_ms, *[round(v, 2) for v in pos], label]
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
            await wait(
                "GPS",
                lambda m, k, p: (
                    p and m.time_boot_ms > 42000 and arrived(p, route[0], 3)
                ),
            )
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
            cmd(M.MAV_CMD_NAV_TAKEOFF, 0, 0, 0, 0, 0, 0, 10)
            await wait("climb", lambda m, k, p: p and p[2] >= 9.5)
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
                    10,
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
                        p and arrived(p, goal) and abs(p[2] - 10) < 1.5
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
            print(f"UAV {i} returned and disarmed", flush=True)
        finally:
            if link:
                link.close()
            if proc.returncode is None:
                proc.kill()
                await proc.wait()


async def main():
    for port in (5760, 5770, 5780):
        with socket.socket() as probe:
            probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            probe.bind(("127.0.0.1", port))
    ready = set()
    with (
        tempfile.TemporaryDirectory() as root,
        open("tracks.csv", "w", newline="") as f,  # noqa: ASYNC230
    ):
        log = csv.writer(f)
        log.writerow(["id", "ms", "east", "north", "alt", "phase"])
        async with asyncio.TaskGroup() as group:
            for i, route in enumerate(plan(), 1):
                folder = Path(root) / str(i)
                folder.mkdir()
                group.create_task(flight(i, route, folder, log, ready))
    print("PASS: all 48 survey waypoints and 3 returns verified")


if __name__ == "__main__":
    asyncio.run(main())
