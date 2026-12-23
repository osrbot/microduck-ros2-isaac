"""Steer through velocity commands only. Requires simulated world pose feedback."""
import math


class LineTracker:
    """Follow the initial world X axis at 50 Hz, positive Y and yaw to the left."""

    def __init__(self, vx, vy, yaw_rate, gains=(5.0, 12.0, 1.4)):
        if not (vx > 0 and vy == yaw_rate == 0):
            raise ValueError("--straight requires --vx > 0, --vy 0 and --yaw-rate 0")
        self.turn = 0.0
        self.heading, self.lateral, self.limit = gains

    def update(self, y, yaw):
        # The pose includes a foot-to-foot oscillation. Smooth the steering request.
        target = max(-self.limit, min(self.limit, -self.heading * yaw - self.lateral * y))
        self.turn += 0.2 * (target - self.turn)
        return self.turn


def yaw_xyzw(q):
    x, y, z, w = q
    return math.atan2(2 * (w*z + x*y), 1 - 2 * (y*y + z*z))


def path_stats(trace):
    return {
        "peak_lateral_m": max(abs(t["root_y_m"]) for t in trace),
        "rms_lateral_m": math.sqrt(sum(t["root_y_m"]**2 for t in trace) / len(trace)),
        "peak_yaw_rad": max(abs(t["yaw_rad"]) for t in trace),
        "peak_yaw_command": max(abs(t["yaw_request"]) for t in trace),
    }
