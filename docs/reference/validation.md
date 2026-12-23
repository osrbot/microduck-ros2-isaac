# How this project was tested

Check model files, simulation, training, and ROS communication in turn, saving
a separate report for each. Prepare the [Linux, ROS, and Isaac environment](./environment)
before running the full suite.

## Run the headless suite

Run from the repository root:

```bash
./scripts/validate_all.sh
```

The script checks source files, Python interfaces, MuJoCo playback, USD
conversion, Isaac playback and short training, then ROS packages and
ROS-to-Isaac communication. It starts a short training run and requires a
Linux host with a working GPU and ROS installation.

Conversion writes to a separate directory. If that directory already exists,
archive the old result before rerunning. Training checks cover both models. The ROS bridge check uses the bundled USD.

## Numerical settings and interfaces

- Physics timestep: 0.005 s; policy decimation: 4; control rate: 50 Hz.
- Walking policy input: `obs[1,61]`; output: `actions[1,14]`.
- Walking scale: 0.9; standing scale: 1.0.
- Source-to-ROS pose comparison: 108 transforms with `1e-9` rotation tolerance.
- The pickup policy reads 65 observations and produces 15 actions. The tenth moves the beak.

See [recorded results](./results) for actual values and retained artifact names.

## Recorded check results

These results are from tests run in August and September 2026. Local checks
for the beak model are listed under [model and source versions](./upstream-alignment);
Isaac and ROS tests have not been rerun for that update.

| Check | What is checked |
| --- | --- |
| Source versions | Immutable upstream revisions |
| MJCF structure | Bodies, joints, sensors, actuators, policy shapes |
| MuJoCo runtime | Released standing and walking policies |
| USD structure | Units, bodies, joints, mass, collisions |
| Isaac runtime | 61-to-14 adapter and ONNX execution |
| Skill playground | Policy loading, switching, and playback without NaN values |
| Short training run | Task registration, parallel envs, PPO update, checkpoint |
| Cross-engine short playback | No NaN or infinite values; upright with matching commands and duration |
| ROS package/runtime | Generation, pose parity, build, launch, JointState, TF |
| ROS-to-Isaac bridge | Limits plus live ROS → Isaac → ROS policy/state round trip |
| GUI interaction/stability | RViz input and bounded Isaac Kit run |

These checks passed at the time; GUI tests ran on one host.
The demo's visual review and recording rehearsal were not completed then.
The physical robot and mouth actuator have not been tested.
