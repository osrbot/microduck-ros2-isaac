"""Policy order is independent of simulator joint order. No engine imports here."""

from dataclasses import dataclass
from math import radians, isfinite


LEGACY = (
    "left_hip_yaw",
    "left_hip_roll",
    "left_hip_pitch",
    "left_knee",
    "left_ankle",
    "neck_pitch",
    "head_pitch",
    "head_yaw",
    "head_roll",
    "right_hip_yaw",
    "right_hip_roll",
    "right_hip_pitch",
    "right_knee",
    "right_ankle",
)

MOUTH = LEGACY.index("right_hip_yaw")
PRODUCTION = LEGACY[:MOUTH] + ("mouth",) + LEGACY[MOUTH:]
CLOSED = radians(-5)
OPEN = radians(30)
HOME = (0.0, -0.0873, -0.4579, -0.0049, 0.4530, 0.3491, 0.3491, 0.0, 0.0,
        0.0, 0.0873, 0.4579, 0.0049, -0.4530)
HOME_BY_NAME = dict(zip(LEGACY, HOME, strict=True), mouth=0.0)


@dataclass(frozen=True)
class PolicyLayout:
    names: tuple[str, ...]
    obs: int
    owner: str

    @classmethod
    def from_session(cls, session):
        inputs, outputs = session.get_inputs(), session.get_outputs()
        if len(inputs) != 1 or len(outputs) != 1:
            raise ValueError("Expected one actor input and one action output")
        for tensor in (inputs[0], outputs[0]):
            if (tensor.type != "tensor(float)" or len(tensor.shape) != 2
                    or isinstance(tensor.shape[0], int) and tensor.shape[0] != 1):
                raise ValueError(f"Expected a float32 single-batch actor, got {tensor}")
        dims = inputs[0].shape[1], outputs[0].shape[1]
        meta = session.get_modelmeta().custom_metadata_map
        if dims == (61, 14):
            names, tag = LEGACY, "legacy"
        elif dims == (65, 15):
            names, tag = PRODUCTION, "mouth-v1"
        else:
            raise ValueError(f"Unsupported observation/action widths {dims}")
        if "joint_names" in meta and tuple(meta["joint_names"].split(",")) != names:
            raise ValueError("ONNX joint order does not match the declared shape")
        if meta.get("layout", tag) != tag:
            raise ValueError(f"Unexpected ONNX layout {meta['layout']!r} for {dims}")
        owner = meta.get("mouth", "robot")
        if owner not in ("robot", "policy") or (owner == "policy" and names == LEGACY):
            raise ValueError(f"Invalid mouth owner {owner!r} for {dims}")
        return cls(names, dims[0], owner)

    def indices(self, robot_names):
        actual = tuple(robot_names)
        if (len(set(actual)) != len(actual) or set(actual) not in (set(LEGACY), set(PRODUCTION))
                or not set(self.names).issubset(actual)):
            raise ValueError(f"Incompatible robot joints for {self.obs} observations: {actual}")
        return [actual.index(name) for name in self.names]

    def feedback(self, action, mouth, scale):
        """Robot-owned mouth must also replace the previous action seen by the actor."""
        if not isfinite(scale) or scale <= 0 or not CLOSED <= mouth <= OPEN:
            raise ValueError("Use positive action scale and mouth angle in [-5, 30] degrees")
        if self.names == PRODUCTION and self.owner == "robot":
            action[..., MOUTH] = mouth / scale
        return action
