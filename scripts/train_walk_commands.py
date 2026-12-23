#!/usr/bin/env python3
"""Fit a feedback policy over a frozen ONNX walker using MuJoCo/BAM episodes."""
import argparse
import contextlib
import hashlib
import io
import json
import multiprocessing as mp
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import walk_commands as wc
from run_mujoco_baseline import DEFAULT_SCENE, PROJECT_ROOT, rollout

SIGMA = np.array([.075, .06, .15, .28, .42, .28, .36, 1.4, 3., .06])
LOW = [.78, .84, .02, .28, .5, .6, 1., 3., 5., .09]
HIGH = [1.16, 1.18, .75, 1.6, 2.5, 2.4, 2.9, 10., 23., .42]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loss(motion):
    # Penalize drift and delay on starts, tracking on bends and motion after stopping.
    terms = []
    for s in motion["segments"]:
        value = .045*s["end_error_deg"] + 6*s.get("cross_m", 0)
        if s["goal_mps"]:
            value += 12*abs(s["mps"]-s["goal_mps"])
            if s["start"]:
                value += 5*abs(s["first_m"]-s["goal_mps"])
            if s["target_turn_deg"]:
                value += .12*abs(s["turn_deg"]-s["target_turn_deg"])
        else:
            value += 9*s["runout_m"] + 18*s["drift_m"] + (1-s["double_support"])
        terms.append(value + (0 if s["pass"] else 3))
    return .7*sum(terms)/len(terms) + .3*max(terms) + motion["peak_tilt_rad"] + (0 if motion["passed"] else 2)


def episode(job):
    path, gains, name, seed, mouth = job
    args = SimpleNamespace(policy=path, seed=seed, mouth_deg=mouth, straight=False, exercise=None,
                           scene=DEFAULT_SCENE, action_scale=1., vx=0., vy=0., yaw_rate=0.,
                           control_hz=50., simulation_timestep=.005, video=None, maneuver=name, candidate=gains)
    with contextlib.redirect_stdout(io.StringIO()):
        report = rollout(args)
    m = report["summary"]["motion"]
    return dict(seed=seed, mouth_deg=mouth, maneuver=name, loss=loss(m), **m)


def cases(start, count, name=None):
    return [(name or ("course","mirror")[i%2], start+i, (-5,20,0,10,20,-5,10,0)[i%8])
            for i in range(count)]


def score(pool, policy, candidates, tests):
    runs = pool.map(episode, [(policy,g,*t) for g in candidates for t in tests], chunksize=1)
    costs = np.reshape([r["loss"] for r in runs], (len(candidates),len(tests)))
    return .7*costs.mean(axis=1)+.3*costs.max(axis=1), runs


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False, default=str)+"\n")


def train(args, pool):
    rng = np.random.default_rng(args.seed)
    mean, sigma = np.array(wc.INITIAL), SIGMA.copy()
    best = float("inf")
    for gen in range(args.generations):
        samples = np.clip(rng.normal(mean,sigma,(args.population,len(mean))),LOW,HIGH)
        samples[0] = mean
        tests = cases(args.seed+2*gen, 2)
        if gen % 2:
            tests = [(n,s,m) for (n,s,_),m in zip(tests,(10,0))]
        scores, runs = score(pool, args.policy, samples.tolist(), tests)
        elite = samples[scores.argsort()[:max(3,args.population//4)]]
        mean = .25*mean + .75*elite.mean(axis=0)
        sigma = np.maximum(.12*SIGMA, .4*sigma+.6*elite.std(axis=0))
        row = dict(gen=gen, candidates=samples.tolist(), scores=scores.tolist(), episodes=runs,
                   mean=mean.tolist(), sigma=sigma.tolist())
        if gen%3 == 0 or gen == args.generations-1:
            choices = [samples[scores.argmin()].tolist(),mean.tolist()]
            dev, checks = score(pool, args.policy, choices, cases(73101,8))
            row.update(dev_scores=dev.tolist(), developer=checks)
            j = int(dev.argmin())
            if dev[j] < best:
                best = float(dev[j])
                params = dict(policy_sha256=sha(args.policy), gains=dict(zip(wc.NAMES,choices[j])),
                              seed=args.seed, generation=gen, dev_loss=best)
                save(args.out/"best.json",params)
        with (args.out/"progress.jsonl").open("a") as stream:
            print(json.dumps(row, allow_nan=False), file=stream)
        print(f"gen={gen} best={best:.5f} train={min(scores):.5f}", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--policy", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--workers",type=int,default=8)
    parser.add_argument("--seed",type=int,default=81301)
    parser.add_argument("--population",type=int,default=16)
    parser.add_argument("--generations",type=int,default=16)
    parser.add_argument("--evaluate",type=Path,help="Test a fitted controller JSON")
    parser.add_argument("--baseline",action="store_true",help="Test direct twist commands only")
    parser.add_argument("--count",type=int,default=64)
    parser.add_argument("--maneuver",choices=("speed","restart","left","right","course","mirror"))
    a = parser.parse_args()
    if not a.out.resolve().is_relative_to(PROJECT_ROOT) or min(a.workers,a.count,a.generations)<1 or a.population<5:
        parser.error("Choose a new project directory and positive run sizes (population >=5)")
    if a.baseline and a.evaluate or a.maneuver and not (a.baseline or a.evaluate):
        parser.error("Specify either --baseline or --evaluate to select a test route")
    policy_hash = sha(a.policy)
    if policy_hash != json.loads((PROJECT_ROOT/"assets/straight_walk.json").read_text())["sha256"]:
        parser.error("Expected the exported straight walking model")
    fit = json.loads(a.evaluate.read_text()) if a.evaluate else None
    if fit and fit["policy_sha256"] != policy_hash:
        parser.error("Mismatched command fit and ONNX")
    a.out.mkdir(parents=True,exist_ok=False)
    files = [Path(__file__),Path(wc.__file__),Path(__file__).with_name("run_mujoco_baseline.py"),DEFAULT_SCENE]
    save(a.out/"settings.json",dict(vars(a),sha256=policy_hash,fit=fit,source={p.name:sha(p) for p in files},
                                  initial=wc.INITIAL,low=LOW,high=HIGH,sigma=SIGMA.tolist()))
    with mp.Pool(a.workers) as pool:
        if a.baseline or fit:
            gains = [fit["gains"][n] for n in wc.NAMES] if fit else None
            _, rows = score(pool,a.policy,[gains],cases(a.seed,a.count,a.maneuver))
            summary = dict(passed=sum(r["passed"] for r in rows),count=len(rows),
                           max_tilt=max(r["peak_tilt_rad"] for r in rows))
            print(summary)
            save(a.out/"evaluation.json",dict(summary=summary,cases=rows))
        else:
            train(a,pool)


if __name__ == "__main__":
    main()
