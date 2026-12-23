"""Train and score recovery on a moving robot. Never modify its pose or velocities."""
from collections import deque
import hashlib
import json
import math
import random
from pathlib import Path

from walk_commands import Driver, Segment, NAMES as WALK_GAINS, FIT as WALK_FIT, wrap, clip

FIT = WALK_FIT.with_name("recovery.json")
PUSH = {"front": (1,0), "back": (-1,0), "left": (0,1), "right": (0,-1)}
NAMES = ("leg_response", "neck_response", "stand_time", "turn_speed", "yaw_gain",
         "turn_limit", "filter", "straight_gate", "balance_gate")
STEP = ("side_response", "braking_speed")
START = (1., 1., .42, .11, 5., 1.5, .2, .16, .16)
HZ = 50
DURATION = 14


def add_options(parser):
    parser.add_argument("--recover", choices=(*PUSH,"nudge"),
                        help="Walk forward, take a 120 ms push, recover and walk on.")
    parser.add_argument("--push-seed", type=int, default=42, help="Controls push timing and strength")
    parser.add_argument("--recovery-fit",type=Path,help="Use a separate recovery fit")


def configure(args):
    case = getattr(args, "recover", None)
    if not case:
        if getattr(args,"recovery_fit",None):
            raise ValueError("--recovery-fit requires --recover")
        return None
    if (args.vx or args.vy or args.yaw_rate or args.straight or args.maneuver or args.action_scale != 1.
            or getattr(args,"lane",False) or getattr(args,"exercise",None)):
        raise ValueError("--recover uses its own walking command and duration")
    fit = json.loads(WALK_FIT.read_text())
    if hashlib.sha256(args.policy.read_bytes()).hexdigest() != fit["policy_sha256"]:
        raise ValueError("Export the 15-joint walk.onnx before running recovery")
    if hasattr(args,"recovery_candidate"):
        gains = args.recovery_candidate
    else:
        params = json.loads((args.recovery_fit or FIT).read_text())
        if params["policy_sha256"] != fit["policy_sha256"] or params["walker_sha256"] != hashlib.sha256(WALK_FIT.read_bytes()).hexdigest():
            raise ValueError("Recovery parameters require the matching walk.onnx and walk_commands.json")
        names = NAMES+STEP if STEP[0] in params["gains"] else NAMES
        gains = [params["gains"][n] for n in names]
    args.duration = DURATION if case != "nudge" else 7.
    return Recovery(case, args.push_seed, gains, [fit["gains"][k] for k in WALK_GAINS])


class Recovery:
    """Use the existing walker to stand, regain the original heading and resume."""
    def __init__(self, case, seed, gains, walk):
        self.case, self.seed, self.gains = case, seed, gains
        if gains is not None and (len(gains) not in (len(NAMES),len(NAMES+STEP)) or not all(math.isfinite(x) and x>0 for x in gains)):
            raise ValueError("Invalid recovery gains")
        rng = random.Random(seed)
        self.start = rng.randint(85,110)
        self.end = self.start+6
        self.strength = rng.uniform(1.35,1.65) if case=="nudge" else rng.uniform(11.3,11.7)
        self.direction = rng.choice(["left","right"]) if case=="nudge" else case
        self.walk = walk
        self.tracker = Driver([Segment(DURATION,.20)],walk)
        self.mode, self.upright = "walk", 0
        self.turn = self.vy = 0.
        self.y_prev = None
        self.stalled = deque(maxlen=30)
        self.fold_ticks = self.retries = 0

    def force(self, step):
        magnitude = self.strength if self.start <= step < self.end else 0.
        a,b = PUSH[self.direction]
        return magnitude*a, magnitude*b

    def step(self, i, x, y, z, yaw, tilt):
        vx,w = self._forward(x,y,z,yaw,tilt)
        # Estimate side slip from the measured position. No push labels or timing enter control.
        side = (y-self.y_prev)*HZ if self.y_prev is not None else 0.
        self.y_prev = y
        if self.gains is not None and len(self.gains)>len(NAMES):
            self.vy *= .77
            if self.mode in ("walk","balance") and abs(side)>.23:
                self.vy = clip(self.gains[-2]*side,.25)
                vx = self.gains[-1]
            if self.mode=="rise":
                self.vy = 0.
            # A duck lying motionless on its side may need a different posture.
            # Change the leg response only while the measured pose is stuck.
            if self.mode != "rise":
                self.stalled.clear()
                self.fold_ticks = 0
            elif not self.fold_ticks:
                self.stalled.append((tilt,yaw))
                if len(self.stalled)==self.stalled.maxlen:
                    a,b = zip(*self.stalled)
                    if min(a)>1. and max(a)-min(a)<.09 and max(b)-min(b)<.18:
                        self.fold_ticks = 20
                        self.retries += 1
                        self.stalled.clear()
        return vx,w

    def _forward(self,x,y,z,yaw,tilt):
        if self.gains is None:
            return self.tracker.step(x,y,yaw)
        _, _, settle, speed, gain, limit, alpha, gate, balance = self.gains[:len(NAMES)]
        if tilt > .56 or z < .074:
            self.mode = "rise"
            self.turn = self.upright = 0
        elif self.mode in ("walk","resume") and tilt>balance:
            # Once displaced, recover heading without steering back across the old lane.
            self.mode = "balance"
        if self.mode == "balance":
            self.turn += alpha*(clip(-yaw*gain,limit)-self.turn)
            if tilt<.10 and abs(yaw)<.1:
                self.tracker = Driver([Segment(DURATION,.20)], self.walk)
                self.tracker.speed = .2
                self.mode = "resume"
            return .20, self.turn
        if self.mode == "rise":
            self.upright = self.upright+1 if tilt<.24 and z>.098 else 0
            if self.upright < round(settle*HZ):
                return 0., 0.
            self.mode = "align"
        if self.mode == "align":
            if abs(yaw)>gate:
                target = clip(-yaw*gain,limit)
                self.turn += alpha*(target-self.turn)
                return speed, self.turn
            self.mode = "resume"
            self.tracker = Driver([Segment(DURATION,.20)], self.walk)
        return self.tracker.step(x,y,yaw)

    def adjust(self, action):
        # The 15 joint layout places the beak at index 9.
        if self.mode=="rise":
            action[..., :5] *= self.gains[0]
            action[..., 5:9] *= self.gains[1]
            action[..., 10:] *= self.gains[0]
            if self.fold_ticks:
                action[..., :5] *= .15
                action[..., 10:] *= .15
                self.fold_ticks -= 1

    def info(self,i,vx,up_x,up_y):
        return dict(mode=self.mode,retries=self.retries,vx_request=float(vx),vy_request=self.vy,force_xy_n=self.force(i),
                    up_xy=[float(up_x),float(up_y)])

    def summary(self, trace):
        return dict(case=self.case,retries=self.retries, push_seed=self.seed, direction=self.direction, force_n=self.strength,
                    start_s=self.start/HZ, end_s=self.end/HZ, body="bottom_head_shell",
                    gains=dict(zip(NAMES+STEP,self.gains)) if self.gains else None,
                    **assess(trace,self.start,self.end,self.case))


def assess(trace, start, end, case):
    """Measure the motion without consulting the controller's internal state."""
    section = trace[start:]
    before = trace[start-1]
    if len(section)<3*HZ:
        raise ValueError("Incomplete recovery rollout")
    has_contacts = "body_contact" in before
    down = [i for i,p in enumerate(section) if p["tilt_rad"]>=math.pi/3]
    hit = [i for i,p in enumerate(section) if p.get("body_contact",False)]
    seen_down = any(k+2 == m for k,m in zip(down,down[2:]))
    # PhysX here has pose data only. MuJoCo also requires a non-foot floor contact.
    fallen = seen_down and (bool(hit) if has_contacts else min(p["root_z_m"] for p in section)<.09)
    tilt = max(p["tilt_rad"] for p in section)
    direction = None
    if seen_down:
        point = next(p for p in section if p["tilt_rad"]>=math.pi/4)
        x,y = point["up_xy"]
        direction = max(PUSH, key=lambda k: x*PUSH[k][0]+y*PUSH[k][1])
    # Reject a fleeting upright pose or a second fall during the final walk.
    recovered = None
    count = 0
    after = max(end-start, down[0] if down else 0)
    for i,p in enumerate(section[after:], after):
        count = count+1 if p["tilt_rad"]<.27 and p["root_z_m"]>.095 and not p.get("body_contact",False) else 0
        if count>=25:
            recovered=(start+i+1-end)/HZ
            break
    tail = trace[-3*HZ:]
    t0 = trace[-3*HZ-1]
    progress = [tail[j+49]["root_x_m"]-(tail[j-1] if j else t0)["root_x_m"] for j in range(0,len(tail),HZ)]
    heading = max(abs(wrap(p["yaw_rad"])) for p in tail)
    side = max(abs(p["root_y_m"]-t0["root_y_m"]) for p in tail)
    switches = None
    if has_contacts:
        feet = [p["feet"][0] for p in tail if sum(p["feet"])==1]
        switches = sum(a!=b for a,b in zip(feet,feet[1:]))
    walked = (before["root_x_m"]>=.20 and min(progress)>=.10 and sum(progress)>=.45 and
              heading<=.35 and side<=.12 and (switches is None or switches>=6) and
              all(p["tilt_rad"]<.35 and p["root_z_m"]>=.085 for p in tail))
    stable = recovered is not None and recovered <= 5.
    aligned = None
    streak = 0
    for i,p in enumerate(section[after:],after):
        on_course = (p["tilt_rad"]<.27 and p["root_z_m"]>.095 and abs(p["yaw_rad"])<.24)
        streak = streak+1 if on_course else 0
        if streak >= HZ:
            aligned = (start+i+1-end)/HZ
            break
    if case=="nudge":
        ok = walked and tilt<.56 and not hit and min(p["root_z_m"] for p in section)>.085
    else:
        ok = fallen and direction==case and stable and walked
    return dict(passed=bool(ok), aligned_s=aligned, fallen=fallen, fall_direction=direction, recovery_s=recovered,
                peak_tilt_rad=tilt, min_z_m=min(p["root_z_m"] for p in section),
                contact_samples=len(hit) if has_contacts else None, stood_up=bool(fallen and stable),
                resumed=bool(walked), final_3s_m=sum(progress), worst_1s_m=min(progress),
                final_3s_cross_m=side, final_3s_heading_rad=heading, switches=switches)
