#!/usr/bin/env python3
"""Run an official MicroDuck ONNX policy against the converted Isaac asset."""

from __future__ import annotations

import argparse
import json
import hashlib
import math
from pathlib import Path
import time

from isaaclab.app import AppLauncher
import recovery
import walk_commands
from straight_walk import LineTracker, path_stats, yaw_xyzw
from policy_layout import CLOSED, OPEN, PRODUCTION, HOME_BY_NAME, PolicyLayout


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_USD = (
    PROJECT_ROOT
    / "assets/isaac/robot_allcollisions/robot_allcollisions.usda"
)
DEFAULT_POLICY = PROJECT_ROOT / "reference/policies/v7/alpha_walking.onnx"
DEFAULT_OUTPUT = PROJECT_ROOT / "artifacts/isaac/policy_rollout.json"

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("--usd", type=Path, default=DEFAULT_USD)
parser.add_argument("--policy", type=Path, default=DEFAULT_POLICY)
parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
parser.add_argument("--print-state", action="store_true",
                    help="Print measured pose and beak angle at 10 Hz of simulation time.")
parser.add_argument("--duration", type=float, default=5.0)
parser.add_argument("--vx", type=float, default=0.0)
parser.add_argument("--vy", type=float, default=0.0)
parser.add_argument("--straight", action="store_true", help="Use world Y and yaw to steer along X.")
parser.add_argument("--yaw-rate", type=float, default=0.0)
parser.add_argument("--action-scale", type=float, default=1.0)
parser.add_argument("--mouth-deg", type=float, default=-5.0)
parser.add_argument("--stiffness", type=float, default=0.55)
parser.add_argument("--damping", type=float, default=0.053)
parser.add_argument("--effort-limit", type=float, default=0.96)
parser.add_argument(
    "--follow-camera",
    action="store_true",
    help="Keep the Kit viewport centered on the robot; use together with --viz kit.",
)
walk_commands.add_options(parser)
recovery.add_options(parser)
AppLauncher.add_app_launcher_args(parser)
args_cli = parser.parse_args()

app_launcher = AppLauncher(args_cli)
simulation_app = app_launcher.app

import numpy as np
import onnxruntime as ort
import torch

import isaaclab.sim as sim_utils
from isaaclab.actuators import ImplicitActuatorCfg
from isaaclab.assets import Articulation
from isaaclab.assets.articulation import ArticulationCfg
from isaaclab.sim import SimulationContext
from isaaclab.utils.math import quat_apply_inverse


PHYSICS_TIMESTEP_S = 0.005
CONTROL_DECIMATION = 4
CONTROL_HZ = 1.0 / (PHYSICS_TIMESTEP_S * CONTROL_DECIMATION)


def build_robot_cfg() -> ArticulationCfg:
    """Build the imported floating-base articulation with the MJCF actuator model."""
    return ArticulationCfg(
        prim_path="/World/MicroDuck",
        articulation_root_prim_path="/Geometry/trunk_base",
        spawn=sim_utils.UsdFileCfg(
            usd_path=str(args_cli.usd.resolve()),
            rigid_props=sim_utils.RigidBodyPropertiesCfg(
                disable_gravity=False,
                max_depenetration_velocity=1.0,
            ),
            articulation_props=sim_utils.ArticulationRootPropertiesCfg(
                enabled_self_collisions=False,
                solver_position_iteration_count=8,
                solver_velocity_iteration_count=2,
            ),
        ),
        # trunk_base is authored at z=0.12 within the imported asset.  The
        # floating rigid-body pose is written explicitly after reset.
        init_state=ArticulationCfg.InitialStateCfg(pos=(0.0, 0.0, 0.005)),
        actuators={
            "policy_joints": ImplicitActuatorCfg(
                joint_names_expr=[".*"],
                effort_limit_sim=args_cli.effort_limit,
                velocity_limit_sim=6.0,
                stiffness=args_cli.stiffness,
                damping=args_cli.damping,
            )
        },
    )


def relative_path(path: Path) -> str:
    """Return a project-relative path where possible."""
    resolved = path.resolve()
    try:
        return str(resolved.relative_to(PROJECT_ROOT))
    except ValueError:
        return str(resolved)


def open_policy(path: Path) -> tuple[ort.InferenceSession, str, str, PolicyLayout]:
    """Load the ONNX graph and enforce the ONNX layout and mouth ownership."""
    session = ort.InferenceSession(
        str(path.resolve()), providers=["CPUExecutionProvider"]
    )
    inputs = session.get_inputs()
    outputs = session.get_outputs()
    layout = PolicyLayout.from_session(session)
    # Warm up before the timed control loop, matching the hardware runtime.
    zero_observation = np.zeros((1, layout.obs), dtype=np.float32)
    session.run([outputs[0].name], {inputs[0].name: zero_observation})
    return session, inputs[0].name, outputs[0].name, layout


def initialize_robot(
    robot: Articulation, sim: SimulationContext, layout: PolicyLayout, mouth: float
) -> tuple[torch.Tensor, torch.Tensor]:
    """Write a known root pose and home joint state to PhysX."""
    joint_names = tuple(robot.joint_names)
    policy_to_isaac = torch.tensor(layout.indices(joint_names), dtype=torch.long, device=sim.device)
    home_policy = torch.tensor(
        [[HOME_BY_NAME[n] for n in layout.names]], dtype=robot.data.joint_pos.torch.dtype, device=sim.device
    )
    home_isaac = torch.full_like(robot.data.joint_pos.torch, mouth)
    home_isaac[:, policy_to_isaac] = home_policy
    if "mouth" in joint_names:
        home_isaac[:, joint_names.index("mouth")] = mouth

    root_pose = robot.data.default_root_pose.torch.clone()
    root_pose[:, :3] = torch.tensor(
        [0.0, 0.0, 0.125], dtype=root_pose.dtype, device=sim.device
    )
    # Isaac Lab 3.0 pose tensors use quaternion order (x, y, z, w).
    root_pose[:, 3:] = torch.tensor(
        [0.0, 0.0, 0.0, 1.0], dtype=root_pose.dtype, device=sim.device
    )
    robot.write_root_pose_to_sim_index(root_pose=root_pose)
    robot.write_root_velocity_to_sim_index(
        root_velocity=torch.zeros_like(robot.data.default_root_vel.torch)
    )
    robot.write_joint_position_to_sim_index(position=home_isaac)
    robot.write_joint_velocity_to_sim_index(velocity=torch.zeros_like(home_isaac))
    robot.reset()
    return policy_to_isaac, home_policy


def main() -> int:
    """Run the policy rollout and write machine-readable evidence."""
    if args_cli.duration <= 0.0:
        raise ValueError("--duration must be positive")
    if not args_cli.usd.is_file():
        raise FileNotFoundError(args_cli.usd)
    if not args_cli.policy.is_file():
        raise FileNotFoundError(args_cli.policy)

    # The direct USD needs more turning authority on right bends.
    driver = walk_commands.configure(args_cli, turn_limit=2.15)
    rescue = recovery.configure(args_cli)
    session, input_name, output_name, layout = open_policy(args_cli.policy)
    mouth = math.radians(args_cli.mouth_deg)
    if not CLOSED <= mouth <= OPEN or args_cli.action_scale <= 0:
        raise ValueError("Use a positive action scale and a mouth angle in [-5, 30] degrees")
    sim_cfg = sim_utils.SimulationCfg(
        dt=PHYSICS_TIMESTEP_S,
        # Draw every third command on the follow camera. Control remains at 50 Hz.
        render_interval=CONTROL_DECIMATION * (3 if driver and args_cli.follow_camera else 1),
        device=args_cli.device,
    )
    sim = SimulationContext(sim_cfg)
    ground_cfg = sim_utils.GroundPlaneCfg(
        physics_material=sim_utils.RigidBodyMaterialCfg(
            static_friction=1.0,
            dynamic_friction=1.0,
            restitution=0.0,
        )
    )
    ground_cfg.func("/World/Ground", ground_cfg)
    light_cfg = sim_utils.DomeLightCfg(
        intensity=2000.0, color=(0.75, 0.75, 0.75)
    )
    light_cfg.func("/World/Light", light_cfg)

    robot = Articulation(cfg=build_robot_cfg())
    sim.reset()
    robot.reset()
    policy_to_isaac, home_policy = initialize_robot(robot, sim, layout, mouth)
    if args_cli.follow_camera:
        sim.set_camera_view(eye=(0.45, -0.45, 0.3), target=(0.0, 0.0, 0.11))

    command = torch.zeros((1, 14 if layout.names == PRODUCTION else 13), dtype=torch.float32, device=sim.device)
    command[0, 0:3] = torch.tensor(
        [args_cli.vx, args_cli.vy, args_cli.yaw_rate],
        dtype=torch.float32,
        device=sim.device,
    )
    if layout.names == PRODUCTION:
        command[0, -1] = mouth
    last_action = torch.zeros_like(home_policy)
    gravity_world = torch.tensor(
        [[0.0, 0.0, -1.0]], dtype=torch.float32, device=sim.device
    )
    control_steps = round(args_cli.duration * CONTROL_HZ)

    mouth_index = robot.joint_names.index("mouth") if "mouth" in robot.joint_names else None
    trace: list[dict[str, float]] = []
    inference_times_ms: list[float] = []
    finite = True
    max_abs_action = 0.0
    rollout_started = time.perf_counter()
    progress_interval_steps = round(5.0 * CONTROL_HZ)

    tracker = LineTracker(args_cli.vx, args_cli.vy, args_cli.yaw_rate) if args_cli.straight else None
    nominal_command = command[0].cpu().tolist()
    if rescue:
        head_id = robot.body_names.index("bottom_head_shell")
        head_ids = torch.tensor([head_id], device=sim.device, dtype=torch.int32)
        wrench = robot.permanent_wrench_composer
    for control_step in range(control_steps):
        root_quat = robot.data.root_quat_w.torch
        if rescue:
            q = root_quat[0].tolist()
            tilt_now = math.acos(max(-1.,min(1.,1-2*(q[0]*q[0]+q[1]*q[1]))))
            command[0, 0], command[0, 2] = rescue.step(control_step,*robot.data.root_pos_w.torch[0].tolist(),
                                                       yaw_xyzw(q),tilt_now)
            command[0, 1] = rescue.vy
            # A world-frame force at the head CoM, removed after six control cycles.
            if rescue.start <= control_step <= rescue.end:
                wrench.reset()
                if control_step < rescue.end:
                    force = torch.tensor([[[*rescue.force(control_step),0.]]],device=sim.device,dtype=torch.float32)
                    wrench.add_forces_and_torques_index(forces=force,body_ids=head_ids,is_global=True)
        if driver:
            command[0, 0], command[0, 2] = driver.step(*robot.data.root_pos_w.torch[0, :2].tolist(),
                                                       yaw_xyzw(root_quat[0].tolist()))
        if tracker:
            command[0, 2] = tracker.update(float(robot.data.root_pos_w.torch[0, 1].item()),
                                           yaw_xyzw(root_quat[0].tolist()))
        base_ang_vel = quat_apply_inverse(
            root_quat, robot.data.root_ang_vel_w.torch
        )
        projected_gravity = quat_apply_inverse(root_quat, gravity_world)
        joint_pos_policy = robot.data.joint_pos.torch[:, policy_to_isaac]
        joint_vel_policy = robot.data.joint_vel.torch[:, policy_to_isaac]
        observation = torch.cat(
            (
                base_ang_vel,
                projected_gravity,
                joint_pos_policy - home_policy,
                joint_vel_policy,
                last_action,
                command,
            ),
            dim=1,
        )
        if observation.shape != (1, layout.obs) or not bool(
            torch.isfinite(observation).all()
        ):
            raise FloatingPointError(
                f"Invalid observation at control step {control_step}"
            )

        observation_np = observation.cpu().numpy().astype(np.float32, copy=False)
        started = time.perf_counter()
        action_np = session.run(
            [output_name], {input_name: observation_np}
        )[0]
        inference_times_ms.append((time.perf_counter() - started) * 1000.0)
        action = torch.as_tensor(
            action_np.reshape(1, len(layout.names)), dtype=torch.float32, device=sim.device
        )
        if not bool(torch.isfinite(action).all()):
            raise FloatingPointError(
                f"Invalid policy output at control step {control_step}"
            )

        if rescue:
            rescue.adjust(action)
        layout.feedback(action, mouth, args_cli.action_scale)
        target_policy = home_policy + args_cli.action_scale * action
        target_isaac = torch.full_like(robot.data.joint_pos.torch, mouth)
        target_isaac[:, policy_to_isaac] = target_policy
        last_action = action
        max_abs_action = max(max_abs_action, float(torch.max(torch.abs(action)).item()))

        for _ in range(CONTROL_DECIMATION):
            robot.set_joint_position_target_index(target=target_isaac)
            robot.write_data_to_sim()
            sim.step()
            robot.update(sim.get_physics_dt())

        root_pos = robot.data.root_pos_w.torch
        root_quat = robot.data.root_quat_w.torch
        projected_gravity = quat_apply_inverse(root_quat, gravity_world)
        tilt = torch.acos(torch.clamp(-projected_gravity[:, 2], -1.0, 1.0))
        finite = finite and bool(
            torch.isfinite(root_pos).all()
            and torch.isfinite(root_quat).all()
            and torch.isfinite(robot.data.joint_pos.torch).all()
            and torch.isfinite(robot.data.joint_vel.torch).all()
        )
        trace.append(
            {
                "time_s": (control_step + 1) / CONTROL_HZ,
                **(driver.info(command[0, 0].item()) if driver else {}),
                "yaw_request": float(command[0, 2].item()),
                "yaw_rad": yaw_xyzw(root_quat[0].tolist()),
                "root_x_m": float(root_pos[0, 0].item()),
                "root_y_m": float(root_pos[0, 1].item()),
                "root_z_m": float(root_pos[0, 2].item()),
                "tilt_rad": float(tilt[0].item()),
                "max_abs_action": float(torch.max(torch.abs(action)).item()),
            }
        )
        if rescue:
            x,y,z,w = root_quat[0].tolist()
            trace[-1].update(rescue.info(control_step,command[0,0].item(),2*(x*z+w*y),2*(y*z-w*x)))
        if mouth_index is not None:
            angle = robot.data.joint_pos.torch[0, mouth_index].item()
            trace[-1]["mouth_deg"] = math.degrees(angle)
        if args_cli.print_state and control_step % 5 == 0:
            print("MICRODUCK_STATE=" + json.dumps(trace[-1]), flush=True)
        if args_cli.follow_camera and control_step % 5 == 0:
            root_x = float(root_pos[0, 0].item())
            root_y = float(root_pos[0, 1].item())
            sim.set_camera_view(
                eye=(root_x + 0.45, root_y - 0.45, 0.3),
                target=(root_x, root_y, 0.11),
            )

        completed_steps = control_step + 1
        if (
            completed_steps % progress_interval_steps == 0
            or completed_steps == control_steps
        ):
            simulation_time_s = completed_steps / CONTROL_HZ
            elapsed_s = time.perf_counter() - rollout_started
            realtime_factor = simulation_time_s / max(elapsed_s, 1.0e-9)
            print(
                "Rollout progress: "
                f"sim={simulation_time_s:.1f}/{args_cli.duration:.1f}s, "
                f"wall={elapsed_s:.1f}s, realtime_factor={realtime_factor:.2f}",
                flush=True,
            )

    final = trace[-1]
    rollout_wall_time_s = time.perf_counter() - rollout_started
    summary = {
        "finite": finite,
        "upright_at_end": bool(
            finite and final["root_z_m"] > 0.08 and final["tilt_rad"] < 0.8
        ),
        "duration_s": args_cli.duration,
        "physics_timestep_s": PHYSICS_TIMESTEP_S,
        "control_hz": CONTROL_HZ,
        "decimation": CONTROL_DECIMATION,
        "command": nominal_command if not (driver or rescue) else None,
        "straight": bool(tracker),
        **(path_stats(trace) if not (driver or rescue) else {}),
        "action_scale": args_cli.action_scale,
        "mouth_owner": layout.owner,
        "final_mouth_deg": final.get("mouth_deg"),
        "obs_size": layout.obs,
        "start_root_z_m": 0.125,
        "final_root_xyz_m": [
            final["root_x_m"],
            final["root_y_m"],
            final["root_z_m"],
        ],
        "min_root_z_m": min(item["root_z_m"] for item in trace),
        "max_tilt_rad": max(item["tilt_rad"] for item in trace),
        "final_tilt_rad": final["tilt_rad"],
        "max_abs_action": max_abs_action,
        "inference_ms_mean": float(np.mean(inference_times_ms)),
        "inference_ms_max": float(np.max(inference_times_ms)),
        "rollout_wall_time_s": rollout_wall_time_s,
        "realtime_factor": args_cli.duration / rollout_wall_time_s,
    }
    if driver:
        summary.update(maneuver=args_cli.maneuver, motion=driver.summary(trace))
    if rescue:
        summary["recovery"] = rescue.summary(trace)
    report = {
        "usd": relative_path(args_cli.usd),
        "policy": relative_path(args_cli.policy),
        "device": str(sim.device),
        "onnxruntime_version": ort.__version__,
        "onnx_execution_provider": "CPUExecutionProvider",
        "follow_camera": args_cli.follow_camera,
        "policy_sha256": hashlib.sha256(args_cli.policy.read_bytes()).hexdigest(),
        "policy_joint_order": list(layout.names),
        "isaac_joint_order": list(robot.joint_names),
        "actuator": {
            "stiffness_nm_per_rad": args_cli.stiffness,
            "damping_nm_s_per_rad": args_cli.damping,
            "effort_limit_nm": args_cli.effort_limit,
        },
        "summary": summary,
        "trace": trace,
    }
    args_cli.output.parent.mkdir(parents=True, exist_ok=True)
    args_cli.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"Wrote {args_cli.output}")
    return 0 if summary["upright_at_end"] and all(summary.get(k, {}).get("passed", True) for k in ("motion","recovery")) else 2


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    finally:
        simulation_app.close()
