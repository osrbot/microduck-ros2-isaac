"""Map the released forward-roll actor to the robot with a beak joint."""
import numpy as np

from .contract import POLICY_JOINTS, PRODUCTION_JOINTS, PRODUCTION_OBS_SIZE

JOINTS = [PRODUCTION_JOINTS.index(name) for name in POLICY_JOINTS]
# Gyro, gravity, three joint vectors, 13 motion commands, then a new beak command.
COLUMNS = [*range(6), *(base+i for base in (6, 21, 36) for i in JOINTS), *range(51, 64)]


def validate_order(names):
    if tuple(names.split(",")) != POLICY_JOINTS:
        raise ValueError("Expected the 14-joint roulade.onnx in servo order")


def expand_initializers(weights):
    """Copy the original actor exactly, with no initial dependence on the mouth."""
    out = weights.copy()
    divisor, = [key for key in weights if key.startswith("onnx::Div") and weights[key].size == 61]
    for key in ("mlp.0.weight", "obs_normalizer._mean", divisor):
        src = weights[key]
        dst = np.full((len(src), PRODUCTION_OBS_SIZE), int(key == divisor), dtype=src.dtype)
        dst[:, COLUMNS] = src
        out[key] = dst
    for key in ("mlp.6.weight", "mlp.6.bias"):
        src = weights[key]
        dst = np.zeros((len(PRODUCTION_JOINTS), *src.shape[1:]), dtype=src.dtype)
        dst[JOINTS] = src
        out[key] = dst
    return out
