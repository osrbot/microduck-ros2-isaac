# Open MicroDuck in RViz with ROS 2

This is the quickest full route. Build the package, see the whole duck in RViz,
move all 15 joints, and read real `/joint_states` data. You do not need Isaac Sim
or a real robot.

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Time</span><strong>10–15 minutes</strong></div>
  <div role="listitem"><span>Environment</span><strong>Ubuntu 24.04 + Jazzy</strong></div>
  <div role="listitem"><span>Windows</span><strong>1 terminal + 2 GUIs</strong></div>
  <div role="listitem"><span>Result</span><strong>Complete model, 15 movable joints</strong></div>
</div>

<div class="md-tutorial-goals">
  <strong>You will</strong>
  <ul>
    <li>build only <code>microduck_description</code>;</li>
    <li>check the head, body, both legs, and both feet;</li>
    <li>move joints with Joint State Publisher;</li>
    <li>read one real <code>/joint_states</code> message.</li>
  </ul>
</div>

::: tip Starting directory
The first command assumes you are at the repository root, where `README.md` and `ros2_ws/` are visible.
:::

These commands use ROS 2 Jazzy. On Humble, replace `/opt/ros/jazzy/setup.bash` with `/opt/ros/humble/setup.bash` and keep the default window mode.

<div class="md-command-steps">
  <strong>Open Terminal A</strong>
  <p>Press <kbd>Ctrl</kbd>+<kbd>Alt</kbd>+<kbd>T</kbd>. If it opens in your home directory, run <code>cd /your/path/microduck-ros2-isaac</code> with the real repository path.</p>
</div>

<div class="md-step-kicker"><strong>Terminal A · Ctrl + Alt + T</strong></div>

## 1. Build the description package {#build-the-description-package}

```bash
cd ros2_ws
source /opt/ros/jazzy/setup.bash
colcon build --symlink-install --packages-select microduck_description
source install/setup.bash
```

A successful build ends with output similar to:

```text
Summary: 1 package finished
```

Confirm that ROS finds the package in this workspace:

```bash
ros2 pkg prefix microduck_description
```

The path should end in `ros2_ws/install/microduck_description`. If the package is missing, source
`install/setup.bash` again. If `colcon` is missing, return to [installation](/guide/installation).

<div class="md-checkpoint">
  <strong>Build looks good!</strong>
  <p>No package failed, and <code>ros2 pkg prefix</code> returns the current workspace path. Fix build errors before opening RViz.</p>
</div>

<div class="md-step-kicker"><strong>Terminal A · ros2_ws</strong></div>

## 2. Open the duck {#open-the-duck}

```bash
ros2 launch microduck_description view_microduck.launch.py
```

Leave Terminal A running. When RViz opens, look for `Global Status: Ok` on the left. Expand `Global Options` and check that `Fixed Frame` is set to `world`. If the duck is missing, make sure `MicroDuck` is checked.

<div class="md-result-label">RViz · Home pose</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/media/production/rviz-home.webp" alt="MicroDuck standing in RViz with its beak closed" width="1400" height="900" loading="lazy"></div>
  <figcaption>In the home pose the beak is closed and both feet rest on the grid.</figcaption>
</figure>

<div class="md-checkpoint">
  <strong>The duck looks right!</strong>
  <p>The complete robot is visible and RobotModel reports no mesh-path error. If parts are missing, use the <a href="/microduck-ros2-isaac/ros2/rviz">missing-part checklist</a> before moving on.</p>
</div>

<div class="md-step-kicker"><strong>Terminal A · restart with the GUI</strong></div>

## 3. Move the joints {#move-the-joints}

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> in Terminal A, wait for the launch to stop, then run:

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

Place **Joint State Publisher** next to RViz so you can watch the duck as you move the sliders.

1. Find `mouth` just below `head_roll` and drag it right to about `0.40`. The lower beak opens by about 23°.
2. Leave the beak open and move `head_yaw` left and right to turn the head.
3. Click **Center** to center the sliders. Move `mouth` back to `0.40` for the next step.

<div class="md-result-label">Joint sliders · Open beak</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/media/production/rviz-slider.webp" alt="The mouth slider reads 0.401 on the left and the beak opens in RViz on the right" width="1570" height="1080" loading="lazy"></div>
  <figcaption>The slider uses radians. Here <code>mouth</code> reads 0.401. You can check the same value in the terminal in the next step.</figcaption>
</figure>

<div class="md-step-kicker"><strong>Terminal B · new terminal</strong></div>

## 4. Check the ROS message {#check-the-ros-message}

Leave terminal A, RViz, and the sliders running. Press
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>N</kbd> in Terminal to open window B. Use
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>T</kbd> if you prefer a new tab.

```bash
cd /path/to/microduck-ros2-isaac/ros2_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 topic echo /joint_states --once
```

Use the path to your own `ros2_ws` directory on the first line. The command prints one message and exits.

Find `mouth` in `name` and read the matching entry in `position`. In this example it is the tenth entry and reads about `0.401`. Click **Center**, then press <kbd>↑</kbd> and <kbd>Enter</kbd> to repeat the last command. The value should return to near zero.

<div class="md-checkpoint">
  <strong>ROS data looks good!</strong>
  <p><code>/joint_states</code> returns all 15 joints and changes with the sliders. Both visualization and state publication now work.</p>
</div>

## Optional: change launch settings

These are the common launch options. If you use Humble, read the fullscreen compatibility note below.

| Option | Use it when |
| --- | --- |
| `use_gui:=true` | You want the joint sliders |
| `rviz_fullscreen:=true` | On Jazzy, start RViz fullscreen; not supported by RViz in Humble |
| `use_rviz:=false` | You only need the description and TF nodes |
| `with_collision_meshes:=true` | You are debugging collision geometry |

::: warning ROS 2 Humble: omit the fullscreen option
`rviz_fullscreen` is a project launch argument that passes `--fullscreen` to RViz.
RViz in Humble does not support that command-line option and exits if it is supplied.
On Humble, open RViz and the joint sliders without it, then maximize the window manually if needed:

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

The environment commands on this page target Jazzy. When testing on Humble, replace
`source /opt/ros/jazzy/setup.bash` with `source /opt/ros/humble/setup.bash`.
:::

On Jazzy, you can optionally open the sliders and full-screen RViz together:

```bash
ros2 launch microduck_description view_microduck.launch.py \
  use_gui:=true rviz_fullscreen:=true
```

<div class="md-page-complete">
  <strong>Your first ROS 2 duck run is done!</strong>
  <p>You built the package, saw the full duck, moved its joints, and read its ROS state. The next page shows how to move the camera and fix missing parts.</p>
</div>
