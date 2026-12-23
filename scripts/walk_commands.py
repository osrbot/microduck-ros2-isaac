"""Velocity/heading requests for the 15-joint walker. All feedback is read-only."""
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path

HZ = 50
ROOT = Path(__file__).resolve().parents[1]
FIT = ROOT / "assets/walk_commands.json"
NAMES = ("slow_scale", "fast_scale", "speed_feedback", "accel", "brake",
         "left_scale", "right_scale", "heading", "cross_track", "turn_filter")
INITIAL = (1., 1., .25, .65, 1., 1.4, 1.9, 5., 12., .2)


@dataclass(frozen=True)
class Segment:
    seconds: float
    speed: float
    degrees: float = 0.

    @property
    def steps(self):
        return round(self.seconds * HZ)


def route(name):
    hold, stop = Segment(1.5, 0), Segment(2, 0)
    slow, fast, walk = Segment(2.5, .13), Segment(3, .28), Segment(2.5, .2)
    left, right = Segment(4, .16, 90), Segment(4, .16, -90)
    if name in ("left", "right"):
        return [hold, walk, left if name == "left" else right, walk, stop]
    if name == "speed":
        return [hold, slow, fast, slow, stop, walk, stop]
    if name == "restart":
        return [hold, walk, stop, walk, stop]
    if name in ("course", "mirror"):
        a, b = (left, right) if name == "course" else (right, left)
        return [hold, slow, fast, slow, a, walk, b, walk, stop, walk, stop]
    raise ValueError(f"Unknown command sequence {name}")


def wrap(angle):
    return math.atan2(math.sin(angle), math.cos(angle))


def clip(value, limit):
    return max(-limit, min(limit, value))


def add_options(parser):
    parser.add_argument("--maneuver", choices=("course", "mirror", "left", "right", "speed", "restart"),
                        help="Follow a command sequence at 50 Hz. The sequence determines duration.")
    parser.add_argument("--command-fit", type=Path, help="Fit from train_walk_commands.py")


def configure(args, turn_limit=1.4):
    name = getattr(args, "maneuver", None)
    fit = getattr(args, "command_fit", None)
    if not name:
        if fit:
            raise ValueError("--command-fit requires --maneuver")
        return None
    if (args.straight or args.vx or args.vy or args.yaw_rate or args.action_scale != 1.
            or getattr(args, "exercise", None) or getattr(args, "lane", False)):
        raise ValueError("--maneuver needs the unscaled walker without fixed commands, exercise or lane")
    plan = route(name)
    args.duration = sum(s.steps for s in plan) / HZ
    if hasattr(args, "candidate"):
        return Driver(plan, args.candidate)
    params = json.loads((fit or FIT).read_text())
    if hashlib.sha256(args.policy.read_bytes()).hexdigest() != params["policy_sha256"]:
        raise ValueError("Use the walk.onnx used for this command fit")
    return Driver(plan, tuple(params["gains"][n] for n in NAMES), turn_limit)


class Driver:
    """Use simulated pose to request velocity. Never set the robot's pose."""
    def __init__(self, plan, gains, turn_limit=1.4):
        self.limit = turn_limit
        self.plan = plan
        if gains is not None and (len(gains) != len(NAMES) or not all(math.isfinite(v) and v > 0 for v in gains)):
            raise ValueError("Expected positive, finite command gains")
        self.gains = gains
        self.index = -1
        self.remaining = 0
        self.yaw = self.speed = self.turn = self.measured = 0.
        self.last = None

    def step(self, x, y, yaw):
        if self.remaining == 0:
            self.index += 1
            self.segment = self.plan[self.index]
            self.remaining = self.segment.steps
            self.origin = x, y
            self.start_yaw = self.yaw
        s = self.segment
        elapsed = (s.steps - self.remaining) / HZ
        self.remaining -= 1
        # Leave time for the heading feedback to settle at the end of a bend.
        arc_time = s.seconds - .6
        rate = math.radians(s.degrees) / arc_time
        self.yaw = self.start_yaw + rate * min(elapsed + 1/HZ, arc_time)
        err = wrap(self.yaw - yaw)
        if self.last is not None:
            dx, dy = x - self.last[0], y - self.last[1]
            self.measured += .06 * (HZ*(math.cos(yaw)*dx + math.sin(yaw)*dy) - self.measured)
        self.last = x, y
        if self.gains is None:  # Unmodified actor with nominal twist requests.
            return s.speed, math.radians(s.degrees) / s.seconds
        low, high, fb, accel, brake, left, right, kp, ky, alpha = self.gains
        if not s.speed:
            self.speed = max(0., self.speed-brake/HZ)
            self.turn = 0.
            return self.speed, 0.
        scale = low + (high-low) * (s.speed-.13)/.15
        goal = s.speed*scale + fb*clip(s.speed-self.measured, .1)
        self.speed += max(-brake/HZ, min(accel/HZ, min(.34, goal)-self.speed))
        cross = (y-self.origin[1])*math.cos(self.yaw) - (x-self.origin[0])*math.sin(self.yaw)
        target = kp*err
        if s.degrees:
            if elapsed < arc_time:
                target += (left if rate > 0 else right) * rate
        else:
            target -= ky*cross
        self.turn += alpha * (clip(target, self.limit)-self.turn)
        return self.speed, self.turn

    def info(self, vx):
        return dict(segment=self.index, target_speed=self.segment.speed, vx_request=float(vx),
                    target_yaw=self.yaw, measured_vx=self.measured)

    def summary(self, trace):
        return dict(turn_limit=self.limit, gains=dict(zip(NAMES, self.gains)) if self.gains is not None else None,
                    **assess(self.plan, trace))


def assess(plan, trace):
    """Score body motion, including both stop windows, independently of the driver."""
    if len(trace) != sum(s.steps for s in plan):
        raise ValueError("Incomplete command sequence")
    i, heading, previous = 0, 0., 0.
    x0, y0, yaw0 = 0., 0., 0.
    rows = []
    for s in plan:
        section = trace[i:i+s.steps]
        i += s.steps
        heading += math.radians(s.degrees)
        # Circular mean over the last 0.2 s reduces gait oscillation.
        end = [p["yaw_rad"] for p in section[-10:]]
        yaw = math.atan2(sum(map(math.sin, end)), sum(map(math.cos, end)))
        dx = [p["root_x_m"]-x0 for p in section]
        dy = [p["root_y_m"]-y0 for p in section]
        error = abs(math.degrees(wrap(yaw-heading)))
        row = dict(goal_mps=s.speed, seconds=s.seconds, target_turn_deg=s.degrees,
                   turn_deg=math.degrees(wrap(yaw-yaw0)), end_error_deg=error)
        if s.speed:
            t = [p["yaw_rad"] for p in section]
            fwd = [((x-a)*math.cos(w)+(y-b)*math.sin(w))
                   for x,y,a,b,w in zip(dx,dy,[0.]+dx,[0.]+dy,t)]
            speed = sum(fwd[40:])/(s.seconds-.8)
            first = sum(fwd[:HZ])
            row.update(mps=speed, first_m=first, start=not previous)
            ok = abs(speed-s.speed) <= .055 and error <= 12 and first >= .055
            if s.degrees:
                ok &= abs(row["turn_deg"]-s.degrees) <= 15
            else:
                cross = max(abs(y*math.cos(heading)-x*math.sin(heading)) for x,y in zip(dx,dy))
                row["cross_m"] = cross
                ok &= cross <= .12
            if "feet" in section[0]:
                feet = [p["feet"][0] for p in section if sum(p["feet"]) == 1]
                row["switches"] = sum(a != b for a,b in zip(feet,feet[1:]))
                ok &= row["switches"] >= int(1.5*s.seconds)
        else:
            runout = max(map(math.hypot, dx, dy))
            drift = max(math.hypot(x-dx[-HZ], y-dy[-HZ]) for x,y in zip(dx[-HZ:],dy[-HZ:]))
            row.update(runout_m=runout, drift_m=drift)
            ok = runout <= .10 and drift <= .02 and error <= 12
            if "feet" in section[0]:
                row["double_support"] = sum(all(p["feet"]) for p in section[-HZ:])/HZ
                ok &= row["double_support"] >= .8
        row["pass"] = bool(ok)
        rows.append(row)
        previous = s.speed
        x0, y0, yaw0 = section[-1]["root_x_m"], section[-1]["root_y_m"], yaw
    tilt = max(p["tilt_rad"] for p in trace)
    z = min(p["root_z_m"] for p in trace)
    good = tilt <= .35 and z >= .085 and all(r["pass"] for r in rows)
    return dict(passed=good, segments=rows, peak_tilt_rad=tilt, min_height_m=z)
