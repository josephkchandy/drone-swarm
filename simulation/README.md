# Three-drone survey with ArduCopter SITL

Runs separately from the React dashboard. Use an isolated Linux x86-64 environment (Ubuntu or WSL2 on Windows), Python 3.11 or 3.12, and free local TCP ports 5760, 5770 and 5780. Keep physical vehicles and telemetry bridges disconnected. This simulation launcher automatically arms the local simulator processes. Keep SITL ports off public networks.

From the repository root in a fresh shell, run the following commands. The working directory holds the downloaded simulator, parameters, and output. A rerun replaces tracks.csv and SwarmFlight.mp4.

```bash
sudo apt update
sudo apt install -y python3-venv curl ffmpeg fonts-dejavu-core
mkdir -p ~/swarm-sitl
export DEMO="$PWD/simulation"
cd ~/swarm-sitl
python3 -m venv .venv
source .venv/bin/activate
python -m pip install pymavlink==2.4.50 pillow
curl -fsSL https://firmware.ardupilot.org/Copter/stable/SITL_x86_64_linux_gnu/arducopter -o arducopter
curl -fsSL https://raw.githubusercontent.com/ArduPilot/ardupilot/master/Tools/autotest/default_params/copter.parm -o copter.parm
chmod +x arducopter
python "$DEMO/run.py" && python "$DEMO/replay.py"
```

Open SwarmFlight.mp4 after the PASS message and video encoding. Each process simulates a quadcopter at 4× requested speed. Actual runtime depends on CPU availability. The replay uses each autopilot's own clock, aligned at boot. The video starts just before arming. Position and altitude come from GLOBAL_POSITION_INT. The CSV phase is the controller's current task.

## Scope

- planner.py splits a rectangular grid into strips and generates alternating rows in local metres. This is the portable ground-station component.
- run.py starts three independent SITL processes, waits for positions near home and a startup interval, synchronizes launch readiness and commands GUIDED waypoints via pymavlink. Arrival requires a horizontal error of at most 2 m and altitude within 1.5 m of 10 m. Each aircraft returns to its own home. Only a confirmed disarm after return counts as success. A timeout cancels the simulation. If positioning takes longer than expected, inspect the pre-arm messages.
- replay.py checks the logged visits with 1 cm rounding tolerance before drawing the tracks. The 48 positions represent sampling points. They do not measure camera coverage.
- Static allocation only. No dynamic reassignment, obstacle avoidance, shared collision physics, camera processing, ESP32 firmware simulation or live dashboard link. The hardware transport and coordinate source remain open. Do not repurpose the launcher for physical flight.

Tested on Linux x86-64 and Python 3.12. The upstream URLs can change. SHA-256 digests for the tested downloads follow.

```text
37e8502e9dd7ed19f4e825c37e2992f4128d41f1cc92837c1dc07a172b62cb1e  arducopter
5e01345b45d1c6190b28bece5638bbdd4cf1cce35e05bbbf480ab24d2b51aa0e  copter.parm
```
