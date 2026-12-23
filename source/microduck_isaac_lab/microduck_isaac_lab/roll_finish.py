"""Score rolling and settling separately using the measured poses."""
import math

import numpy as np


def score_finish(history, times, target, resets, dt):
    """Require two quiet seconds on both feet after the last complete revolution."""
    steps = round(2.0 / dt)
    if len(history) != steps:
        raise ValueError("A finish test needs at least two seconds of observations")
    # Columns are center x/y/z, downward gravity projection, both feet loaded and elapsed time.
    rows = np.asarray(history)
    drift = np.linalg.norm(rows[:, :, :2] - rows[0, :, :2], axis=-1).max(axis=0)
    upright = rows[:, :, 3].min(axis=0)
    height = rows[:, :, 2].min(axis=0)
    support = rows[:, :, 4].mean(axis=0)
    outcomes = []
    for i, stamps in enumerate(times):
        quiet = (drift[i] <= .04 and upright[i] >= math.cos(.30)
                 and height[i] >= .09 and support[i] >= .80)
        passed = (resets[i] == 0 and len(stamps) == target and quiet
                  and stamps[-1] <= rows[-1, i, 5] - 2.
                  and max(b - a for a, b in zip([0.] + stamps, stamps)) <= 3.)
        outcomes.append(dict(passed=bool(passed), turns=len(stamps), double_support=float(support[i]),
                             max_drift_m=float(drift[i]), min_height_m=float(height[i]),
                             max_tilt_rad=math.acos(float(np.clip(upright[i], -1., 1.)))))
    return outcomes
