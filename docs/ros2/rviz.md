# Move the camera and joints in RViz

Learn to rotate, zoom, and pan the camera, use joint sliders, and diagnose missing parts or joints that do not move.

Replace `/path/to/microduck-ros2-isaac` in the commands below with your repository path.

<div class="md-tutorial-meta" role="list" aria-label="Page overview">
  <div role="listitem"><span>Time</span><strong>8–12 minutes</strong></div>
  <div role="listitem"><span>Prerequisite</span><strong>RViz already opens</strong></div>
  <div role="listitem"><span>Windows</span><strong>RViz + one terminal</strong></div>
  <div role="listitem"><span>Result</span><strong>Camera, parts, and joints all work</strong></div>
</div>

<div class="md-step-kicker"><strong>RViz window</strong></div>

## 1. Move the camera {#move-the-camera}

The supplied RViz profile starts with **Move Camera** selected:

- left-drag rotates around the robot;
- the mouse wheel zooms;
- middle-drag pans the view.

<div class="md-result-label">REAL RUN · AFTER ROTATING AND ZOOMING</div>

<figure class="md-doc-figure">
  <div class="md-doc-image-stage"><img src="/images/ros-isaac-rviz-camera.webp" alt="Close RViz view after rotating and zooming the Orbit camera" width="1400" height="900" loading="lazy"></div>
  <figcaption><strong>Drag to change the viewing angle.</strong>Distance, Yaw, and Pitch change as you zoom and rotate.</figcaption>
</figure>

::: warning ROS 2 Humble: omit the fullscreen option
Do not add `rviz_fullscreen:=true` on Humble: it passes the unsupported `--fullscreen`
option to RViz, causing it to exit before the window opens. Use the command below
and maximize the window manually if needed:

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

The environment commands below target Jazzy. When testing on Humble, use
`source /opt/ros/humble/setup.bash` instead of `source /opt/ros/jazzy/setup.bash`.
:::

On Jazzy, if a remote desktop will not let you maximize RViz, you can launch it fullscreen:

```bash
ros2 launch microduck_description view_microduck.launch.py \
  rviz_fullscreen:=true
```

Dragging the robot itself does not move a joint. Use the sliders instead.

<div class="md-checkpoint">
  <strong>The camera works!</strong>
  <p>Left-drag rotates, the wheel zooms, and middle-drag pans. If nothing moves, select <strong>Move Camera</strong> in the toolbar.</p>
</div>

<div class="md-step-kicker"><strong>Terminal · sourced ros2_ws</strong></div>

## 2. Move the joints {#move-the-joints}

If the previous launch is still running, return to its terminal, press
<kbd>Ctrl</kbd>+<kbd>C</kbd>, and wait for the log to stop before running:

```bash
ros2 launch microduck_description view_microduck.launch.py use_gui:=true
```

Move one slider at a time, or click **Randomize** for a quick demonstration.
Move `mouth` from `-0.087` to `0.52` radians. The lower beak should open while both legs stay still.

<div class="md-checkpoint">
  <strong>The joints move!</strong>
  <p>Moving one slider changes the matching joint chain, and returning it to zero restores a recognizable pose.</p>
</div>

<div class="md-step-kicker"><strong>Only when the model looks incomplete</strong></div>

## Missing or detached parts {#missing-or-detached-parts}

<figure class="md-doc-figure md-bug-figure">
  <img src="/images/rviz-missing-parts.png" alt="Incorrect RViz view with MicroDuck's head detached and visible parts missing" width="646" height="674" loading="lazy">
  <figcaption><strong>This view is incorrect.</strong> Follow the checks below if the head floats, the body has a large gap, or the left and right sides do not match.</figcaption>
</figure>

1. Rotate around the robot first. Some parts are hidden from the front view.
2. In the **Views** panel, click **Reset**.
3. In **RobotModel**, make sure **Visual Enabled** is on and **Alpha** is `1`.
4. Expand **Links**. A mesh that failed to load will show an error beside its
   link name.
5. Check the launch terminal for a failed
   `package://microduck_description/meshes/...` path.
6. Re-source the workspace and launch again:

   ```bash
   cd /path/to/microduck-ros2-isaac/ros2_ws
   source /opt/ros/jazzy/setup.bash
   source install/setup.bash
   ros2 launch microduck_description view_microduck.launch.py use_gui:=true
   ```

For missing visible parts, check the visual-mesh paths. Collision meshes serve contact calculations and usually use simpler geometry.

<div class="md-step-kicker"><strong>Open Terminal B · check ROS data</strong></div>

## The sliders move, but the duck does not {#the-sliders-move-but-the-duck-does-not}

Keep RViz and the sliders running. Press
<kbd>Ctrl</kbd>+<kbd>Shift</kbd>+<kbd>N</kbd> in the original terminal to open a
new window, source the workspace, and check that joint states are being
published:

```bash
cd /path/to/microduck-ros2-isaac/ros2_ws
source /opt/ros/jazzy/setup.bash
source install/setup.bash
ros2 topic echo /joint_states --once
```

The command exits after one message. Seeing `name:` and `position:` means data
arrived. If it waits forever, check that Joint State Publisher is still running.

If no message appears, restart the launch with `use_gui:=true` and check the
Joint State Publisher terminal for errors.

## Optional: show collision geometry

Press <kbd>Ctrl</kbd>+<kbd>C</kbd> in the launch terminal to stop the current display, then run:

```bash
ros2 launch microduck_description view_microduck.launch.py \
  with_collision_meshes:=true
```

Then enable **Collision Enabled** in RobotModel. Turn it off again for normal
viewing because it makes RViz heavier.

<div class="md-page-complete">
  <strong>RViz looks good!</strong>
  <p>The camera moves, every part is there, and ROS can read all 15 joints. The next page runs the ready-made ROS 2 motion examples.</p>
</div>
