"""Configure the 15-joint robot for walking or forward rolls."""

from isaaclab.managers import ObservationTermCfg, RewardTermCfg, SceneEntityCfg
import isaaclab_tasks.manager_based.locomotion.velocity.mdp as base_mdp

from ...assets import PROJECT_ROOT
from ...contract import PRODUCTION_HOME, PRODUCTION_JOINTS, PRODUCTION_OBS_SIZE
from . import mdp


def configure_production(cfg, *, rolling=False):
    path = PROJECT_ROOT / "work/production/microduck.usdc"
    if not path.is_file():
        raise FileNotFoundError("Run scripts/export_production_usd.py before selecting production")
    robot = cfg.scene.robot
    robot.spawn.usd_path = str(path)
    # Isaac Lab resets the root body directly. Its height is absolute, not
    # a 5 mm offset added to the initial 0.12 m authored in the USD.
    robot.init_state.pos = (0.0, 0.0, 0.125)
    robot.init_state.joint_pos = dict(zip(PRODUCTION_JOINTS, PRODUCTION_HOME, strict=True))
    robot.actuators["policy_joints"].joint_names_expr = list(PRODUCTION_JOINTS)
    cfg.actions.joint_pos.joint_names = list(PRODUCTION_JOINTS)
    root = "{ENV_REGEX_NS}/Robot/Geometry/trunk_base/"
    cfg.scene.left_foot_contact.prim_path = root + "yaw2roll/hip_l/upper_leg_left/leg_left/ankle_left"
    cfg.scene.right_foot_contact.prim_path = root + "yaw2roll_2/hip_l_2/upper_leg_right/leg_right/ankle_right"
    obs = cfg.observations.policy
    for term in (obs.joint_pos, obs.joint_vel, cfg.rewards.joint_torques,
                 cfg.rewards.joint_limits, getattr(cfg.rewards, "joint_acceleration", None)):
        if term is None:
            continue
        term.params["asset_cfg"] = SceneEntityCfg(
            "robot", joint_names=list(PRODUCTION_JOINTS), preserve_order=True
        )
    cfg.commands.mouth = mdp.UniformVectorCommandCfg(
        resampling_time_range=(2.0, 5.0), ranges=((-0.0872664626, 0.5235987756),)
    )
    if rolling:
        # The new asset already resets at 0.125 m. Do not add the legacy offset.
        cfg.events.reset_base.params["pose_range"].pop("z", None)
        cfg.commands.mouth.ranges = ((0.0, 0.0),)
    # Append after body_pose. The policy uses q, qd, last_action in servo order.
    obs.mouth_command = ObservationTermCfg(
        func=base_mdp.generated_commands, params={"command_name": "mouth"}
    )
    cfg.rewards.mouth_tracking = RewardTermCfg(
        func=mdp.head_pose_tracking, weight=0.5,
        params={"command_name": "mouth", "std": 0.1,
                "asset_cfg": SceneEntityCfg("robot", joint_names=["mouth"])},
    )


def verify_production(env):
    """Check the live actor layout and body state after the first reset."""
    manager = env.unwrapped.observation_manager
    if (manager.group_obs_dim["policy"] != (PRODUCTION_OBS_SIZE,)
            or manager.active_terms["policy"][-1] != "mouth_command"
            or env.unwrapped.action_manager.total_action_dim != len(PRODUCTION_JOINTS)):
        raise RuntimeError("Expected 65 actor observations ending in mouth_command and 15 actions")

    height = env.unwrapped.scene["robot"].data.root_pos_w.torch[:, 2]
    if not bool((height > 0.06).all()):
        raise RuntimeError("MicroDuck starts below the minimum root height of 0.06 m")
    print(f"MICRODUCK_PRODUCTION=65 obs, 15 actions, min reset height {height.min().item():.4f} m")
