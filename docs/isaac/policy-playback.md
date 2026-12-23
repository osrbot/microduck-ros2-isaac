# Make MicroDuck walk in Isaac Sim

You need Isaac Sim and Isaac Lab for this page. The steps below get the
ready-made policies and add ONNX Runtime to this project.

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Time</span><strong>15–25 minutes</strong></div>
  <div role="listitem"><span>Run from</span><strong>Repository root</strong></div>
  <div role="listitem"><span>Windows</span><strong>Terminal + Isaac Sim</strong></div>
  <div role="listitem"><span>Result</span><strong>A walking duck and a saved report</strong></div>
</div>

<div class="md-tutorial-goals">
  <strong>You will</strong>
  <ul>
    <li>get the ready-made policies and ONNX Runtime;</li>
    <li>make the duck walk for 60 simulated seconds;</li>
    <li>run a 10-second no-window check and save a report.</li>
  </ul>
</div>

<div class="md-command-steps">
  <strong>Keep Terminal A open</strong>
  <p>Press <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd> and <code>cd</code> to the repository root. Run GUI playback, the standing policy, and the headless check one after another. Wait for the current command to finish or stop it with <kbd>Ctrl</kbd>+<kbd>C</kbd> first.</p>
</div>

<div class="md-step-kicker"><strong>Terminal A · repository root</strong></div>

Start with the bundled model. To see how the duck opens its beak on command, try the [beak exercise](#beak) after setup.

## 1. Get the runner ready {#_1-get-the-runner-ready}

From the repository root:

```bash
./scripts/fetch_upstream.sh
export ISAACLAB_DIR=/path/to/IsaacLab
./scripts/setup_isaac_python_env.sh
```

You can omit `ISAACLAB_DIR` when Isaac Lab is at the default
`~/rlgpu_ws/IsaacLab` path.

<div class="md-checkpoint">
  <strong>Ready to run!</strong>
  <p>Released policies exist under <code>reference/policies/v7/</code>, and <code>work/isaac_python_pkgs/onnxruntime</code> exists. This setup is required only once.</p>
</div>

<div class="md-step-kicker"><strong>Keep the terminal open · GUI replay</strong></div>

## 2. Run the walking policy {#_2-run-the-walking-policy}

Run this from a graphical Linux desktop:

```bash
./scripts/run_isaac_policy.sh \
  --duration 60 \
  --vx 0.3 \
  --action-scale 0.9 \
  --follow-camera \
  --viz kit
```

After <kbd>Enter</kbd>, logs continue and the prompt does not return immediately.
The first Kit extension load may take several minutes. Do not start the same
command again while the first process is warming up.

Isaac Sim should open, place MicroDuck on the ground, and run the walking policy
while the camera follows the robot. The simulation may run slower than real
time; the terminal prints progress every five simulated seconds.

A line such as `Rollout progress: sim=5.0/60.0s` confirms that the control loop is advancing. Check that the robot is on
the ground, joints continue moving, the camera follows, and no traceback appears.

<div class="md-result-label">REAL RUN · WALKING POLICY ACTIVE</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/images/isaac-action-walk.webp" alt="MicroDuck replaying the released walking policy in Isaac Sim" width="1200" height="750" loading="lazy"></div>
  <figcaption><strong>Walking-policy playback.</strong>Watch the joints and travel direction, and check the terminal for errors.</figcaption>
</figure>

<div class="md-checkpoint">
  <strong>The duck is walking!</strong>
  <p>Progress reaches 60 simulated seconds and the process exits cleanly with a report. Next, watch the travel direction and body pose to assess stability.</p>
</div>

## Open the beak while walking {#beak}

Wait for playback to exit. [Generate the USD](./training#production) and return here once `all_checks_ok` is `true`. Use the pretrained walking policy and set a separate 20° target for the beak.

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy reference/policies/walking/velstand.onnx \
  --duration 15 --vx 0.3 --action-scale 0.9 --mouth-deg 20 \
  --follow-camera --viz kit --print-state \
  --output work/production/walk-open.json
```

Watch the lower beak as the duck walks. After 15 simulated seconds, open `walk-open.json` and look for `final_mouth_deg` and `upright_at_end` under `summary`. In our run the beak ended at 20.42° and the duck stayed upright, drifting to the left.

## Walk straight for one minute {#straight}

[Export the walking model](../guide/production#straight) and generate `microduck.usdc` as described above. From the project root, run the following command.

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --straight --vx 0.3 --duration 60 \
  --output work/production/straight-isaac.json
```

To watch the walk, append `--follow-camera --viz kit`. Our duck covered 15.63 m and stayed within 4.0 cm of the centerline. To turn, remove `--straight` before setting `--yaw-rate`.

For the [native USD import](../reference/upstream-alignment#sim-comparison), set `--usd` to `assets/isaac/robot_groundcontact/robot_groundcontact.usda`, use `--vx 0.2` and choose a different report name. At 0.3 this model drifted by as much as 16.9 cm. At 0.2 it covered 13.47 m in one minute with a peak deviation of 9.4 cm.

## Take two turns, stop and restart {#commands}

First [try the course in MuJoCo](../guide/production#commands). Keep the walking model and the directly exported USD from the previous section. Run this command to follow the duck for 29 seconds of simulation time.

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --maneuver course --follow-camera --viz kit --print-state \
  --output work/production/course-isaac.json
```

Watch `time_s` in the terminal. The left turn begins at 9.5 seconds and the right turn at 16. At 22.5 seconds the duck comes to a stop. It waits two seconds and sets off again. Rendering can take longer than the simulated motion. For a headless check, remove `--follow-camera --viz kit --print-state`.

Open `course-isaac.json` and look at `summary.motion.segments`. In our headless run, the duck turned 92.2° left and 89.5° right. With `--maneuver mirror --mouth-deg 20` and a new report filename, it walked with its beak open, turning 88.7° right and then 86.7° left.

If the duck keeps turning after the right bend, check `yaw_request`. On our first run the request stayed at −1.4 and the duck turned just 63° in four seconds. Raising the steering limit to 2.15 in Isaac brought the turn to about 88° under the same conditions. The scripts set the limits separately. MuJoCo still uses 1.4. These results apply to the directly exported `microduck.usdc`.

## Fall forward, get up and walk on {#recovery}

First [try a forward fall in MuJoCo](../guide/production#recovery). Use the same USD and walking model as above. Watch the beak to see which way the duck faces as it gets up.

```bash
./scripts/run_isaac_policy.sh \
  --usd work/production/microduck.usdc \
  --policy work/production/straight/walk.onnx \
  --recover front --push-seed 2026 --mouth-deg 0 \
  --follow-camera --viz kit --print-state \
  --output work/production/recovery-isaac.json
```

Watch the simulation clock in the terminal. The forward push starts at 1.76 seconds and ends at 1.88. In this replay the duck steadied itself 1.78 seconds after release and walked 54.5 cm in the last three seconds.

Open `recovery-isaac.json` and find `summary.recovery`. Check `fallen` first, then `stood_up` and `resumed`. Replace `front` with `back`, `left` or `right` and choose a new report name to change the direction. Try `nudge` for a gentle push.

**Why did the test fail even though the duck kept walking?** This Isaac script counts a fall when tilt reaches at least 60° for three consecutive samples and the base drops below 9 cm. Changing just the direction to `left` produced about 96° of tilt, but the base stayed at least 10.5 cm high. The report credits the walk and leaves the fall unconfirmed. MuJoCo also tracks foot and body contacts, so check the two simulators separately.

## Optional: run the standing policy

Wait for the 60-second run to finish. To stop early, press
<kbd>Ctrl</kbd>+<kbd>C</kbd> in terminal A and wait for the prompt before running:

```bash
./scripts/run_isaac_policy.sh \
  --policy reference/policies/v7/alpha_stand.onnx \
  --duration 30 \
  --action-scale 1.0 \
  --follow-camera \
  --viz kit
```

<div class="md-step-kicker"><strong>Terminal · no-window check</strong></div>

## 3. Run a quick test without the window {#_3-run-a-quick-test-without-the-window}

Make sure the GUI playback has exited, then use this quick terminal check:

```bash
./scripts/run_isaac_policy.sh \
  --duration 10 \
  --vx 0.3 \
  --action-scale 0.9 \
  --headless
```

The run writes a small JSON summary to `artifacts/isaac/policy_rollout.json`.
You do not need to read that file for the tutorial unless you are debugging a
problem.

```bash
test -s artifacts/isaac/policy_rollout.json \
  && echo "Policy rollout report: OK"
```

The final line must print `Policy rollout report: OK`. No output usually means
the previous headless run did not finish or did not write the file.

## Isaac Sim crashes during playback

- Start the policy through `run_isaac_policy.sh`, not by calling the Python file
  directly. The wrapper selects a single NVIDIA Vulkan device when needed.
- Close other Isaac Sim windows before starting another run.
- Check that the NVIDIA driver, Vulkan, and Isaac Sim itself work with a simple
  empty stage.
- Try the headless command. If headless works but the GUI fails, the problem is
  likely in the rendering or desktop session rather than the policy.
- See [troubleshooting](/troubleshooting) for the GPU environment overrides.

::: details Advanced options
The wrapper normally uses `cuda:0`. Multi-GPU hosts can override the selected
devices when required:

```bash
export MICRODUCK_ISAAC_DEVICE=cuda:0
export MICRODUCK_VULKAN_ICD=/etc/vulkan/icd.d/nvidia_icd.json
export MICRODUCK_ISAAC_ACTIVE_GPU=0
```

This walking policy reads 61 values and controls the 14 joints of the legs, neck and head. Physics runs at 200 Hz and policy inference at 50 Hz. These
details matter when modifying the runner, but not for the first playback.
:::


For recovery and turning training, see [chapter 16](../guide/velstand-v8).

::: details Model and policy sources
This page uses `alpha_walking.onnx` and `alpha_stand.onnx` from
`reference/policies/v7/`, with the bundled USD. See
[model and source versions](../reference/upstream-alignment) for the revisions.
:::

<div class="md-page-complete">
  <strong>One policy is up and running!</strong>
  <p>You ran the ready-made ONNX policy in a window and without one. The next page puts all the released moves under your keyboard.</p>
</div>
