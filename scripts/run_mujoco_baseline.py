#!/usr/bin/env python3
"""Run a deterministic, headless MicroDuck ONNX rollout in official MuJoCo."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any

import mujoco
import numpy as np
import onnxruntime as ort

import recovery
import walk_commands
from straight_walk import LineTracker, path_stats
from policy_layout import CLOSED, HOME_BY_NAME, OPEN, PRODUCTION, PolicyLayout


PROJECT_ROOT = Path(__file__).resolve().parents[1]
REFERENCE_ROOT = PROJECT_ROOT / "reference"
DEFAULT_SCENE = (
    REFERENCE_ROOT / "microduck_rl/src/mjlab_microduck/robot/microduck/scene.xml"
)
DEFAULT_POLICY = REFERENCE_ROOT / "policies/walking/velstand.onnx"
DEFAULT_OUTPUT = PROJECT_ROOT / "work/production/mujoco_rollout.json"

def object_id(model: mujoco.MjModel, obj_type: mujoco.mjtObj, name: str) -> int:
    """Resolve a named MuJoCo object and fail with context when absent."""
    index = mujoco.mj_name2id(model, obj_type, name)
    if index < 0:
        raise ValueError(f"Missing MuJoCo object {name!r} ({obj_type})")
    return index


def quat_rotate_inverse(quat_wxyz: np.ndarray, vector: np.ndarray) -> np.ndarray:
    """Rotate a world-frame vector into the quaternion's local frame."""
    scalar = float(quat_wxyz[0])
    xyz = quat_wxyz[1:4]
    return (
        vector * (2.0 * scalar * scalar - 1.0)
        - 2.0 * scalar * np.cross(xyz, vector)
        + 2.0 * xyz * np.dot(xyz, vector)
    )


def parse_args() -> argparse.Namespace:
    """Parse rollout options."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exercise", choices=("grasp", "kick-left", "kick-right", "rollers"))
    parser.add_argument("--object-xy", nargs=2, type=float, default=(0.10, 0.0), metavar=("X", "Y"))
    parser.add_argument("--scene", type=Path, default=DEFAULT_SCENE)
    parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
    parser.add_argument("--mouth-deg", type=float, default=-5.0)
    parser.add_argument("--seed", type=int, default=42, help="BAM command-delay seed")
    parser.add_argument("--duration", type=float, default=5.0)
    parser.add_argument("--vx", type=float, default=0.0)
    parser.add_argument("--vy", type=float, default=0.0)
    parser.add_argument("--straight", action="store_true", help="Use world Y and yaw to steer along X.")
    parser.add_argument("--yaw-rate", type=float, default=0.0)
    parser.add_argument("--action-scale", type=float, default=1.0)
    parser.add_argument("--control-hz", type=float, default=50.0)
    parser.add_argument(
        "--simulation-timestep",
        type=float,
        default=0.005,
        help="MuJoCo physics timestep in seconds; 0.005 matches the official inference script.",
    )
    parser.add_argument("--lane", action="store_true", help="Draw a centerline and 12 cm margins in walking videos")
    parser.add_argument("--video", type=Path, help="Record an MP4 at real time (requires ffmpeg and OpenGL)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    walk_commands.add_options(parser)
    recovery.add_options(parser)
    return parser.parse_args()


def grasp_contacts(robot):
    """Rebuild the physical opening between the pads, leaving the visual meshes intact.

    Contact dimensions and friction from Pollen Robotics, microduck_rl
    40e54b997d35d74fdad1bc59e540e691377d1e76, robot/grasp.py (Apache-2.0).
    """
    ET.SubElement(robot.getroot(), "option", cone="elliptic", impratio="10")
    head = robot.find(".//body[@name='bottom_head_shell']")
    jaw = head.find("body[@name='jaw']")
    for geom in robot.findall(".//body/geom[@class='collision']"):
        if geom.get("mesh").startswith("sole_"):
            geom.attrib.update(priority="1", condim="3")
        else:
            geom.set("condim", "1")
    for body in (head, jaw):
        body.remove(body.find(f"geom[@class='collision'][@mesh='{body.get('name')}']"))
    ET.SubElement(head, "geom", name="head_rear", type="box", group="3", condim="1",
                  pos="0 0.00685 -0.00175", size="0.0459 0.01005 0.04025")
    pad = dict(type="box", group="3", condim="4", friction="1.5 0.02 0.0001")
    ET.SubElement(head, "geom", name="upper_pad", pos="0 0.00525 -0.060",
                  size="0.0459 0.00395 0.018", **pad)
    # The lower lip is measured in the same head frame at zero hinge angle.
    quat = np.fromstring(jaw.get("quat"), sep=" ")
    rotation = np.empty(9)
    mujoco.mju_quat2Mat(rotation, quat / np.linalg.norm(quat))
    inverse = rotation.reshape(3, 3).T
    center = inverse @ ([0, 0.0134, -0.05985] - np.fromstring(jaw.get("pos"), sep=" "))
    size = np.abs(inverse) @ [0.044, 0.004, 0.01785]
    ET.SubElement(jaw, "geom", name="lower_pad", pos=" ".join(map(str, center)),
                  size=" ".join(map(str, size)), **pad)


def exercise_scene(args, directory, motors):
    """Add one free object before reset. No force or pose writes during the rollout."""
    if args.exercise is None:
        return args.scene, None
    if args.scene != DEFAULT_SCENE or args.policy != DEFAULT_POLICY:
        raise ValueError("--exercise chooses its own scene and policy")
    policies = REFERENCE_ROOT / "policies"
    if args.exercise == "rollers":
        if not -0.5 <= args.vx <= 0.6 or args.vy or abs(args.yaw_rate) > 1:
            raise ValueError("Roller commands: vx [-0.5, 0.6], vy 0, heading error [-1, 1]")
        args.policy = policies / "walking/roller.onnx"
        args.action_scale = 0.8
        return DEFAULT_SCENE.with_name("scene_rollers.xml"), None
    folder = DEFAULT_SCENE.parent
    robot = ET.parse(folder / "robot_groundcontact.xml")
    robot.find("compiler").set("meshdir", str(folder / "assets"))
    world = robot.find("worldbody")
    ET.SubElement(robot.find("asset"), "texture", type="skybox", builtin="gradient",
                  rgb1="0.18 0.32 0.45", rgb2="0.36 0.51 0.59", width="512", height="3072")
    ET.SubElement(world, "light", pos="-0.1 -0.6 1.5", dir="0.1 0.6 -1.5",
                  ambient="0.24 0.24 0.24", diffuse="0.51 0.51 0.51", specular="0.15 0.15 0.15")
    ET.SubElement(world, "geom", name="floor", type="plane", size="0 0 0.05",
                  rgba="0.29 0.40 0.48 1")
    if args.exercise == "grasp":
        x, y = args.object_xy
        if not (0.07 <= x <= 0.13 and abs(y) <= 0.03):
            raise ValueError("Place the box 0.07–0.13 m ahead and within ±0.03 m sideways")
        args.policy = policies / "grasp/policy.onnx"
        args.vx, args.vy, args.yaw_rate = x, y, 0.0
        args.duration, args.action_scale = 3.0, 1.0
        grasp_contacts(robot)
        obj = ET.SubElement(world, "body", name="block", pos=f"{x} {y} 0.008")
        ET.SubElement(obj, "freejoint", name="block_free")
        ET.SubElement(obj, "geom", type="box", size="0.01 0.01 0.008", mass="0.012",
                      rgba="0.95 0.2 0.1 1", condim="4", friction="1.2 0.02 0.0001")
    else:
        side = args.exercise.split("-")[1]
        args.policy = policies / f"walking/ball_kick_{side}.onnx"
        args.duration, args.action_scale = 0.5, 1.0
        args.vx = args.vy = args.yaw_rate = 0.0
        obj = ET.parse(folder / "ball.xml").find("worldbody/body")
        y = motors.BALL_OFFSET_ABS_Y * (1 if side == "left" else -1)
        obj.set("pos", f"{motors.BALL_OFFSET_X} {y} {motors.BALL_RADIUS}")
        world.append(obj)
    scene = Path(directory) / "exercise.xml"
    robot.write(scene, encoding="utf-8")
    return scene, obj.get("name")


def object_contacts(model, data, object_id):
    touching = set()
    for contact in data.contact:
        a, b = model.geom_bodyid[contact.geom]
        if object_id in (a, b):
            other = int(contact.geom[1 if a == object_id else 0])
            name = model.geom(other).name
            touching.add(name if name in ("upper_pad", "lower_pad") else model.body(int(model.geom_bodyid[other])).name)
    return touching


def draw_lane(scene, x):
    """Decorate only the rendering scene. All distances are in world coordinates."""
    def stripe(center_x, y, half_length, half_width, rgba):
        if scene.ngeom >= scene.maxgeom:
            raise RuntimeError("Not enough visual geometry slots for lane")
        geom = scene.geoms[scene.ngeom]
        scene.ngeom += 1
        mujoco.mjv_initGeom(geom, mujoco.mjtGeom.mjGEOM_BOX,
                            np.array([half_length, half_width, .00015]),
                            np.array([center_x, y, .00025]), np.eye(3).ravel(),
                            np.array(rgba, dtype=np.float32))

    for y in (-.12, .12):
        stripe(x, y, 3., .002, [.13, .86, .76, 1.])
    for k in range(math.floor(x*5)-6, math.floor(x*5)+15):
        stripe(k/5, 0., .048, .0025, [1., .76, .22, 1.])


def record_video(model, frames, path, exercise, lane=False, maneuver=None, recover=False):
    """Render the actual physics samples at 25 fps without changing the control loop."""
    if path.suffix.lower() != ".mp4" or path.exists():
        raise ValueError("Choose a new .mp4 file for --video")
    width, height = 1920, 1080
    path.parent.mkdir(parents=True, exist_ok=True)
    model.vis.global_.offwidth, model.vis.global_.offheight = width, height
    model.vis.quality.offsamples = 2
    camera = mujoco.MjvCamera()
    camera.azimuth, camera.elevation, camera.distance = 102, -27, 0.49
    camera.lookat[:] = [0.050, 0.0, 0.131]
    if maneuver:
        camera.azimuth = 125 if maneuver in ("left","course") else 64
        camera.elevation, camera.distance = -32, .64
        camera.lookat[2] = .12
    if recover:
        camera.azimuth, camera.elevation, camera.distance = 119, -22, .78
        camera.lookat[2] = .12
    if lane:
        camera.azimuth, camera.elevation, camera.distance = 155, -32, .78
        camera.lookat[2] = .118
    if exercise in ("kick-left", "kick-right"):
        camera.distance, camera.lookat[0] = 0.63, 0.19
    if exercise in ("grasp", "kick-left", "kick-right"):
        model.vis.map.fogstart = 0.70 / model.stat.extent
        model.vis.map.fogend = 1.5 / model.stat.extent
        model.vis.rgba.fog[:] = (0.29, 0.40, 0.48, 1)
    view_data = mujoco.MjData(model)
    option = mujoco.MjvOption()
    option.geomgroup[3:] = 0
    option.sitegroup[:] = 0
    command = ["ffmpeg", "-nostdin", "-loglevel", "error", "-n", "-f", "rawvideo",
               "-pix_fmt", "rgb24", "-s", f"{width}x{height}", "-r", "25", "-i", "-",
               "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(path)]
    with mujoco.Renderer(model, height=height, width=width) as renderer:
        with subprocess.Popen(command, stdin=subprocess.PIPE) as encoder:
            for pose in frames:
                view_data.qpos[:] = pose
                mujoco.mj_forward(model, view_data)
                if exercise in (None, "rollers"):
                    camera.lookat[:2] = view_data.body("trunk_base").xpos[:2]
                if lane:
                    camera.lookat[1] *= .68
                renderer.update_scene(view_data, camera=camera, scene_option=option)
                if lane:
                    draw_lane(renderer.scene, camera.lookat[0])
                encoder.stdin.write(renderer.render().tobytes())
            encoder.stdin.close()
            if encoder.wait():
                raise RuntimeError("ffmpeg could not save the MP4")


def rollout(args: argparse.Namespace) -> dict[str, Any]:
    """Execute the rollout and return a compact trace and summary."""
    driver = walk_commands.configure(args)
    rescue = recovery.configure(args)
    # Reuse the exact per-servo motor models and command delay from the pinned source.
    rl = REFERENCE_ROOT / "microduck_rl"
    sys.path[:0] = [str(rl / "scripts"), str(rl / "src"), str(REFERENCE_ROOT / "bam")]
    import infer_policy as motors

    if args.simulation_timestep != 0.005 or args.control_hz != 50.0:
        raise ValueError("BAM rehearsal requires 5 ms physics and 50 Hz control")
    with tempfile.TemporaryDirectory() as directory:
        scene, obj = exercise_scene(args, directory, motors)
        scene_sha = hashlib.sha256(scene.read_bytes().replace(str(DEFAULT_SCENE.parent).encode(), b".")).hexdigest()
        model, data, controller, _ = motors.load_mujoco_with_bam(
            str(scene.resolve()), motors.load_bam_model(motors.BAM_KP_FW, 7.4, None),
            args.simulation_timestep, 0.1, motors.BAM_VIN_MIN,
        )
    if "rollers" in scene.stem:
        for j in range(model.njnt):
            if model.joint(j).name.startswith("passive_"):
                model.dof_frictionloss[model.jnt_dofadr[j]] = 0.003
    delay = motors.BamCommandDelay(motors.BAM_DELAY_MIN_LAG, motors.BAM_DELAY_MAX_LAG, args.seed)
    runtime = ort.SessionOptions()
    runtime.intra_op_num_threads = 1
    session = ort.InferenceSession(str(args.policy.resolve()), runtime, providers=["CPUExecutionProvider"])
    layout = PolicyLayout.from_session(session)
    joint_ids = model.actuator_trnid[:, 0].astype(int)
    names = tuple(model.joint(int(j)).name for j in joint_ids)
    if names != PRODUCTION:
        raise ValueError(f"Expected the production MJCF actuator order, got {names}")
    indices = layout.indices(names)
    mouth = math.radians(args.mouth_deg)
    if not CLOSED <= mouth <= OPEN:
        raise ValueError("--mouth-deg must be between -5 and 30")
    jaw = names.index("mouth")
    targets = np.array([HOME_BY_NAME[n] for n in names])
    targets[jaw] = mouth
    home = np.array([HOME_BY_NAME[n] for n in layout.names], dtype=np.float32)
    qpos_indices = model.jnt_qposadr[joint_ids[indices]]
    qvel_indices = model.jnt_dofadr[joint_ids[indices]]
    root_joint_id = object_id(
        model, mujoco.mjtObj.mjOBJ_JOINT, "trunk_base_freejoint"
    )
    root_qpos = int(model.jnt_qposadr[root_joint_id])
    trunk_body_id = object_id(model, mujoco.mjtObj.mjOBJ_BODY, "trunk_base")
    gyro_id = object_id(model, mujoco.mjtObj.mjOBJ_SENSOR, "imu_ang_vel")
    gyro_address = int(model.sensor_adr[gyro_id])

    spawn_z = 0.1385 if "rollers" in scene.stem else 0.125
    data.qpos[root_qpos : root_qpos + 3] = (0.0, 0.0, spawn_z)
    data.qpos[root_qpos + 3 : root_qpos + 7] = (1.0, 0.0, 0.0, 0.0)
    data.qpos[model.jnt_qposadr[joint_ids]] = targets
    controller.reset(data.qpos)
    delay.reset(targets)
    mujoco.mj_forward(model, data)
    if obj:
        obj_id = model.body(obj).id
        initial = data.xpos[obj_id].copy()
        contacts = set()
    input_name = session.get_inputs()[0].name
    output_name = session.get_outputs()[0].name

    control_period = 1.0 / args.control_hz
    decimation = round(control_period / model.opt.timestep)
    if not math.isclose(
        decimation * model.opt.timestep, control_period, rel_tol=0.0, abs_tol=1e-9
    ):
        raise ValueError(
            f"Simulation timestep {model.opt.timestep} cannot produce {args.control_hz} Hz"
        )

    command = np.zeros(14 if layout.names == PRODUCTION else 13, dtype=np.float32)
    if layout.names == PRODUCTION:
        command[-1] = mouth
    command[0:3] = (args.vx, args.vy, args.yaw_rate)
    last_action = np.zeros_like(home)
    gravity_world = np.asarray([0.0, 0.0, -1.0], dtype=np.float32)
    trace = []
    frames = []
    steps = round(args.duration * args.control_hz)

    tracker = None
    if args.straight:
        if args.exercise:
            raise ValueError("Use --straight only for forward walking")
        tracker = LineTracker(args.vx, args.vy, args.yaw_rate, **getattr(args, "tracking_options", {}))
    feet = [model.body("ankle_" + side).id for side in ("left", "right")]
    nominal_command = command.tolist()
    head_id = model.body("bottom_head_shell").id if rescue else None
    for control_step in range(steps):
        if rescue:
            mat = data.xmat[trunk_body_id]
            yaw = math.atan2(mat[3],mat[0])
            tilt = math.acos(max(-1.,min(1.,float(mat[8]))))
            command[0], command[2] = rescue.step(control_step, *map(float,data.qpos[root_qpos:root_qpos+3]), yaw, tilt)
            command[1] = rescue.vy
            data.xfrc_applied[head_id, :2] = rescue.force(control_step)
        if driver:
            yaw = math.atan2(data.xmat[trunk_body_id, 3], data.xmat[trunk_body_id, 0])
            command[0], command[2] = driver.step(*map(float, data.qpos[root_qpos:root_qpos+2]), yaw)
        if tracker:
            yaw = math.atan2(data.xmat[trunk_body_id, 3], data.xmat[trunk_body_id, 0])
            command[2] = tracker.update(float(data.qpos[root_qpos + 1]), yaw)
        if args.video and control_step % 2 == 0:
            frames.append(data.qpos.copy())
        gyro = data.sensordata[gyro_address : gyro_address + 3].astype(np.float32)
        quat = data.xquat[trunk_body_id].astype(np.float32)
        projected_gravity = quat_rotate_inverse(quat, gravity_world).astype(np.float32)
        joint_pos = data.qpos[qpos_indices].astype(np.float32) - home
        joint_vel = data.qvel[qvel_indices].astype(np.float32)
        observation = np.concatenate(
            (gyro, projected_gravity, joint_pos, joint_vel, last_action, command)
        ).astype(np.float32)
        if observation.shape != (layout.obs,) or not np.all(np.isfinite(observation)):
            raise FloatingPointError(
                f"Invalid observation at control step {control_step}: {observation}"
            )

        action = session.run(
            [output_name], {input_name: observation.reshape(1, layout.obs)}
        )[0].reshape(len(layout.names)).astype(np.float32)
        if not np.all(np.isfinite(action)):
            raise FloatingPointError(
                f"Invalid policy output at control step {control_step}: {action}"
            )
        if rescue:
            rescue.adjust(action)
        layout.feedback(action, mouth, args.action_scale)
        targets[indices] = home + args.action_scale * action
        delay.command = targets
        last_action = action

        for _ in range(decimation):
            delay.apply(controller)
            controller.update()
            mujoco.mj_step(model, data)
            if obj:
                contacts.update(object_contacts(model, data, obj_id))

        quat = data.xquat[trunk_body_id].astype(np.float32)
        projected_gravity = quat_rotate_inverse(quat, gravity_world)
        tilt_rad = math.acos(float(np.clip(-projected_gravity[2], -1.0, 1.0)))
        foot_contacts = set()
        for g1, g2 in data.contact.geom:
            b1, b2 = model.geom_bodyid[g1], model.geom_bodyid[g2]
            if b1 == 0 or b2 == 0:
                foot_contacts.add(int(b1 or b2))
        trace.append(
            {
                "time_s": float(data.time),
                "yaw_request": float(command[2]),
                **(driver.info(command[0]) if driver else {}),
                **(rescue.info(control_step,command[0],data.xmat[trunk_body_id,2],data.xmat[trunk_body_id,5])
                   if rescue else {}),
                **({"body_contact":bool(foot_contacts.difference(feet))} if rescue else {}),
                "feet": [foot in foot_contacts for foot in feet],
                "mouth_deg": math.degrees(float(data.qpos[model.jnt_qposadr[joint_ids[jaw]]])),
                "yaw_rad": float(math.atan2(data.xmat[trunk_body_id, 3], data.xmat[trunk_body_id, 0])),
                "root_x_m": float(data.qpos[root_qpos]),
                "root_y_m": float(data.qpos[root_qpos + 1]),
                "root_z_m": float(data.qpos[root_qpos + 2]),
                "tilt_rad": tilt_rad,
                **({"object_xyz_m": data.xpos[obj_id].tolist()} if obj else {}),
                "max_abs_action": float(np.max(np.abs(action))),
            }
        )

    if args.video:
        record_video(model, frames, args.video, args.exercise, args.lane, getattr(args, "maneuver", None), bool(rescue))
    finite = bool(
        np.all(np.isfinite(data.qpos))
        and np.all(np.isfinite(data.qvel))
        and all(math.isfinite(item["tilt_rad"]) for item in trace)
    )
    final = trace[-1]
    summary = {
        "finite": finite,
        "duration_s": args.duration,
        "control_hz": args.control_hz,
        "simulation_timestep_s": float(model.opt.timestep),
        "decimation": decimation,
        "command": nominal_command if not (driver or rescue) else None,
        "straight": bool(tracker),
        **(path_stats(trace) if not (driver or rescue) else {}),
        "action_scale": args.action_scale,
        "start_root_z_m": spawn_z,
        "final_mouth_deg": final["mouth_deg"],
        "final_yaw_rad": final["yaw_rad"],
        "mouth_owner": layout.owner,
        "obs_size": layout.obs,
        "actuator": "BAM M6, 7.4 V, sag 0.1, 3-6 steps delay",
        "seed": args.seed,
        "final_root_xyz_m": [
            final["root_x_m"],
            final["root_y_m"],
            final["root_z_m"],
        ],
        "min_root_z_m": min(item["root_z_m"] for item in trace),
        "max_tilt_rad": max(item["tilt_rad"] for item in trace),
        "final_tilt_rad": final["tilt_rad"],
    }
    if driver:
        summary.update(maneuver=args.maneuver, motion=driver.summary(trace))
    if rescue:
        summary["recovery"] = rescue.summary(trace)
    summary["upright_at_end"] = bool(
        finite and final["root_z_m"] > 0.08 and final["tilt_rad"] < 0.8
    )
    if obj:
        mujoco.mj_forward(model, data)
        end = object_contacts(model, data, obj_id)
        delta = data.xpos[obj_id] - initial
        summary.update(object_delta_m=delta.tolist(), contacts=sorted(contacts), final_contacts=sorted(end))
        if obj == "block":
            summary["held_upright"] = bool(
                summary["upright_at_end"] and {"upper_pad", "lower_pad"} <= end
                and "world" not in end and delta[2] > 0.02
            )
        else:
            foot = "ankle_" + args.exercise.split("-")[1]
            summary["kicked_forward"] = bool(foot in contacts and delta[0] > 0.035)
    if args.exercise == "rollers" and args.vx > 0:
        summary["rolled_forward"] = final["root_x_m"] > 0.05
    return {
        "scene": args.exercise if obj else str(scene.resolve().relative_to(PROJECT_ROOT)),
        "policy": str(args.policy.resolve().relative_to(PROJECT_ROOT)),
        "scene_sha256": scene_sha,
        "exercise": args.exercise,
        "policy_sha256": hashlib.sha256(args.policy.read_bytes()).hexdigest(),
        "mujoco_version": mujoco.__version__,
        "joint_order": list(layout.names),
        "actuator_order": list(names),
        "summary": summary,
        "trace": trace,
    }


def main() -> int:
    """Run the requested baseline and write its evidence."""
    args = parse_args()
    if args.lane and (not args.video or args.exercise):
        raise ValueError("--lane requires a walking --video")
    if args.duration <= 0.0:
        raise ValueError("--duration must be positive")
    if args.simulation_timestep <= 0.0:
        raise ValueError("--simulation-timestep must be positive")
    report = rollout(args)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report["summary"], indent=2))
    print(f"Wrote {args.output}")
    summary = report["summary"]
    if not all(summary.get(k, {}).get("passed", True) for k in ("motion","recovery")):
        return 2
    return 0 if all(summary.get(key, True) for key in ("upright_at_end", "held_upright", "kicked_forward", "rolled_forward")) else 1


if __name__ == "__main__":
    raise SystemExit(main())
