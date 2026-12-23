#!/usr/bin/env python3
"""Select the smallest lateral excursion among continuous 50-second roll trials."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean

from policy_layout import PRODUCTION


def grid(yaw, roll, interval):
    return [(round(yaw + i * interval, 8), round(roll + j * interval, 8))
            for i in range(-4, 5) for j in range(-4, 5)]


def offsets(yaw, roll):
    result = [0.] * len(PRODUCTION)
    for side in ("left", "right"):
        result[PRODUCTION.index(side + "_hip_yaw")] = yaw
        result[PRODUCTION.index(side + "_hip_roll")] = roll
    return result


def select(report):
    pairs = grid(*report["heading_sweep"])
    n = report["num_envs"] // len(pairs)
    if n < 1 or n * len(pairs) != report["num_envs"] or report["steps"] != 2500:
        raise ValueError("Expected a full 50-second sweep")
    candidates = []
    for i, pair in enumerate(pairs):
        ids = range(i*n, (i+1)*n)
        if any(report["resets_per_env"][j] or report["maximum_full_turn_gap_s_per_env"][j] > 3
               or report["max_consecutive_forward_turns"][j] < 34
               or report["max_consecutive_forward_turns"][j] != report["completed_forward_turns"][j]
               or report["forward_displacement_m_per_env"][j] < 15 for j in ids):
            continue
        peaks = [report["peak_abs_lateral_m_per_env"][j] for j in ids]
        candidates.append((mean(peaks) + max(peaks), pair))
    if not candidates:
        raise ValueError("No candidate passed")
    return min(candidates)[1]


def calibrate(source, report, dest):
    import torch
    if dest.exists() or dest.suffix != ".pt":
        raise ValueError("Use a new .pt output path")
    if report["profile"] != "production_roll" or hashlib.sha256(source.read_bytes()).hexdigest() != report["checkpoint_sha256"]:
        raise ValueError("Sweep and input checkpoint must match")
    pair = select(report)
    state = torch.load(source, map_location="cpu", weights_only=True)
    state["actor_state_dict"]["mlp.6.bias"] += torch.tensor(offsets(*pair))
    dest.parent.mkdir(exist_ok=True, parents=True)
    torch.save(state, dest)
    print("hip yaw / roll (rad)", *pair, "SHA256", hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--sweep", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    calibrate(args.checkpoint, json.loads(args.sweep.read_text()), args.out)
