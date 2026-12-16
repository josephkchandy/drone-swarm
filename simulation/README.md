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
python "$DEMO/run.py" && python "$DEMO/replay.py" --sensors sensors-full.csv
```

Open SwarmFlight.mp4 after the PASS message and video encoding. Each process simulates a quadcopter at 4× requested speed. Actual runtime depends on CPU availability. The replay uses each autopilot's own clock, aligned at boot. The video starts just before arming. Position and altitude come from GLOBAL_POSITION_INT. The CSV phase is the controller's current task.

## Scope

- planner.py splits a rectangular grid into strips and generates alternating rows in local metres. This is the portable ground-station component.
- run.py starts three independent SITL processes, waits for positions near home and a startup interval, synchronizes launch readiness and commands GUIDED waypoints via pymavlink. Arrival requires a horizontal error of at most 2 m and altitude within 1.5 m of the target height. Each aircraft returns to its own home. Only a confirmed disarm after return counts as success. A timeout cancels the simulation. If positioning takes longer than expected, inspect the pre-arm messages.
- replay.py checks the logged visits with 1 cm rounding tolerance before drawing the tracks. The 48 positions represent sampling points. They do not measure camera coverage.
- Static allocation only. No dynamic reassignment, obstacle avoidance, shared collision physics, camera processing, ESP32 firmware simulation or live dashboard link. The hardware transport and coordinate source remain open. Do not repurpose the launcher for physical flight.

Tested on Linux x86-64 and Python 3.12. The upstream URLs can change. SHA-256 digests for the tested downloads follow.

```text
37e8502e9dd7ed19f4e825c37e2992f4128d41f1cc92837c1dc07a172b62cb1e  arducopter
5e01345b45d1c6190b28bece5638bbdd4cf1cce35e05bbbf480ab24d2b51aa0e  copter.parm
```

## Sensor experiments

Use the same shell and working directory as above. Save each run's tracks, sensor CSV and replay together before rerunning. The replay assumes matching inputs.

- Default full profile runs at 3 m. GPS and IMU support navigation. SITL provides generic optical flow and an analog downward rangefinder. The log also computes a short-range proxy by rejecting distances above 4 m. This limit only affects the displayed/logged proxy. The autopilot still receives the generic rangefinder. These streams do not model individual chips, lighting, reflectivity or real sensor drift. The experiment does not demonstrate GPS-free navigation.
- To repeat at 10 m, use `python "$DEMO/run.py" --profile full --altitude 10 --tof-max 4`. A short-range reading should be unavailable during the survey. Replay using the same command as for the default flight.
- To use the original SITL sensor defaults, run `python "$DEMO/run.py" --profile baseline --altitude 10`. Replay with `python "$DEMO/replay.py" --sensors sensors-baseline.csv`.
- Run `python "$DEMO/run.py" --profile no-gps` for a ground-only diagnostic. This disables GPS, skips the added optical flow and rangefinder, retains simulated inertial sensors and stops before arming. It checks for IMU messages and zero 3D GPS fixes. It does not simulate a board without an IMU. This diagnostic writes diagnostic.csv and sensors-no-gps.csv and leaves the last flight tracks intact.

In sensors-PROFILE.csv, ms is the most recent autopilot boot time observed. Fields after the message type are as follows.

| MAVLink stream | Values in order |
|---|---|
| RAW_IMU | Acceleration XYZ and angular rate XYZ, raw message fields |
| GPS_RAW_INT | Fix type, latitude and longitude in degrees, satellite count, 3D fixes or better only |
| OPTICAL_FLOW | Flow X, flow Y and quality, positive quality only |
| RANGEFINDER | Positive distance in metres, capped proxy reading or out_of_range |

See [ArduPilot simulated peripherals](https://ardupilot.org/dev/docs/adding_simulated_devices.html). The ESP-Drone hardware requires separate verification of onboard stabilization, networking and position feedback.

## Parallel area survey

The default layout divides one 12 × 4 grid into three 4 × 4 sectors. The west aircraft sweeps rows, the centre aircraft sweeps columns and the east aircraft spirals inward. All three work concurrently. Each has 16 unique targets, 150 m of planned travel between targets and a separate home. Return distances vary. These patterns illustrate independent assignments without claiming a speed advantage.

Use `--layout aligned` with run.py for the previous three row sweeps. The replay reads the layout from tracks.csv and treats older recordings as aligned. A cell changes colour after its centre meets the waypoint tolerance. This indicates sampling progress only. Camera footprint and image coverage are outside this test.
