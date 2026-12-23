#!/usr/bin/env python3
"""Fit stand-up and heading feedback on real MuJoCo/BAM rollouts, then test on new pushes."""
import argparse
import contextlib
import hashlib
import io
import json
import multiprocessing as mp
from pathlib import Path
from types import SimpleNamespace

import numpy as np

import recovery as rc
from run_mujoco_baseline import DEFAULT_SCENE, PROJECT_ROOT, rollout

SIGMA = np.array([.035, .05, .12, .035, 1.2, .25, .05, .045, .04])
LOW = [.92, .87, .24, .06, 3., 1.2, .10, .07, .115]
HIGH = [1.08, 1.13, .72, .18, 10., 2.25, .4, .29, .3]
TASKS = (*rc.PUSH, "nudge")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def loss(r):
    cost = (.45*(r["aligned_s"] or 12) + .8*r["final_3s_cross_m"] + .5*r["final_3s_heading_rad"]
            + 2*abs(.6-r["final_3s_m"]) + (0 if r["passed"] else 6.))
    if r["case"] == "nudge":
        return cost+3*r["peak_tilt_rad"]
    return cost + .7*(r["recovery_s"] or 10) + (0 if r["stood_up"] else 4.)


def episode(job):
    policy, gains, case, seed, mouth = job
    args = SimpleNamespace(scene=DEFAULT_SCENE, policy=policy, recovery_candidate=gains,
                           recover=case, push_seed=seed, seed=seed, mouth_deg=mouth,
                           simulation_timestep=.005, control_hz=50., action_scale=1.,
                           vx=0.,vy=0.,yaw_rate=0.,video=None,straight=False,exercise=None,maneuver=None)
    with contextlib.redirect_stdout(io.StringIO()):
        r=rollout(args)["summary"]["recovery"]
    r.pop("gains")
    return dict(mouth_deg=mouth, loss=loss(r), **r)


def conditions(seed, count):
    return [(name,seed+i,(-5.,20.,0.,10.)[i%4]) for i in range(count) for name in TASKS]


def score(pool, policy, candidates, cases):
    rows = pool.map(episode, [(policy,g,*case) for g in candidates for case in cases],chunksize=1)
    losses = np.array([r["loss"] for r in rows]).reshape(len(candidates),len(cases))
    return .75*losses.mean(1)+.25*losses.max(1),rows


def save(path,data):
    path.write_text(json.dumps(data, default=str, indent=2, allow_nan=False)+"\n")


def train(a,pool,identity):
    rng = np.random.default_rng(a.seed)
    mean, sd = np.array(rc.START), SIGMA.copy()
    best = float("inf")
    dev = conditions(14021,4)
    for gen in range(a.generations):
        group = np.clip(rng.normal(mean,sd,(a.population,len(mean))),LOW,HIGH)
        group[0] = mean
        cases = [(task,a.seed+gen*5+j,(-5,20,0,10)[(j+gen)%4]) for j,task in enumerate(TASKS)]
        scores,rows = score(pool,a.policy,group.tolist(),cases)
        elite = group[scores.argsort()[:max(3,a.population//4)]]
        mean = .25*mean+.75*elite.mean(0)
        sd = np.maximum(.15*SIGMA,.4*sd+.6*elite.std(0))
        entry = dict(generation=gen,candidates=group.tolist(),scores=scores.tolist(),
                     episodes=rows,mean=mean.tolist(),sigma=sd.tolist())
        if gen%3==0 or gen==a.generations-1:
            choices=[group[scores.argmin()].tolist(),mean.tolist()]
            if gen==0:
                choices.append(list(rc.START))
            results,checks = score(pool,a.policy,choices,dev)
            entry.update(development=checks,dev_scores=results.tolist())
            j=int(results.argmin())
            if results[j]<best:
                best=float(results[j])
                save(a.out/"best.json",dict(**identity,seed=a.seed,generation=gen,dev_loss=best,
                                            gains=dict(zip(rc.NAMES,choices[j]))))
        with (a.out/"progress.jsonl").open("a") as f:
            print(json.dumps(entry,allow_nan=False),file=f)
        print(f"gen={gen} train={scores.min():.4f} dev_best={best:.4f}",flush=True)


def balance(a,pool,identity,params):
    # Include slips found on the development set alongside fresh pushes.
    candidates=[params]+[params+[k,v] for k in (.1,.18,.25,.34,.44) for v in (.01,.04,.08)]
    difficult=[(21200,-5),(21224,-5),(21244,-5),(21248,-5),(14023,0),(307,10)]
    trials=[("nudge",s,m) for s,m in difficult]+[("nudge",a.seed+i,(-5,20,0,10)[i%4]) for i in range(18)]
    scores,rows=score(pool,a.policy,candidates,trials)
    shortlist=[params]+[candidates[k] for k in np.argsort(scores) if k!=0][:3]
    dev=conditions(14711,6)
    checks,test=score(pool,a.policy,shortlist,dev)
    ranks=[float(checks[j]+scores[candidates.index(g)]) for j,g in enumerate(shortlist)]
    j=int(np.argmin(ranks))
    save(a.out/"balance.json",dict(candidates=candidates,scores=scores.tolist(),episodes=rows,
         shortlisted=shortlist,development=test,dev_scores=checks.tolist(),combined=ranks))
    save(a.out/"best.json",dict(**identity,seed=a.seed,base_sha256=digest(a.balance_from),
                               gains=dict(zip(rc.NAMES+rc.STEP,shortlist[j]))))
    print("balance",ranks,shortlist[j])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--policy",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--workers",type=int,default=8)
    p.add_argument("--seed",type=int,default=123401)
    p.add_argument("--generations",type=int,default=13)
    p.add_argument("--population",type=int,default=16)
    modes=p.add_mutually_exclusive_group()
    modes.add_argument("--balance-from",type=Path,help="Refine sideways balance from a saved recovery fit")
    modes.add_argument("--evaluate",type=Path)
    modes.add_argument("--baseline",action="store_true",help="Keep walking with the previous feedback")
    modes.add_argument("--initial",action="store_true",help="Use untrained recovery feedback")
    p.add_argument("--count",type=int,default=16,help="Evaluation seeds per direction, plus light pushes")
    a=p.parse_args()
    if (not a.out.resolve().is_relative_to(PROJECT_ROOT) or min(a.workers,a.generations,a.count)<1
            or a.population<5 or a.seed<0):
        p.error("Choose a project subdirectory, nonnegative seed and positive run sizes (population >= 5)")
    identity=dict(policy_sha256=digest(a.policy),walker_sha256=digest(rc.WALK_FIT))
    if identity["policy_sha256"]!=json.loads(rc.WALK_FIT.read_text())["policy_sha256"]:
        p.error("Export the matching walking policy first")
    params=None
    if a.evaluate or a.balance_from:
        data=json.loads((a.evaluate or a.balance_from).read_text())
        if not all(data[k]==v for k,v in identity.items()):
            p.error("Different policy or walker")
        names=rc.NAMES+rc.STEP if rc.STEP[0] in data["gains"] else rc.NAMES
        params=[data["gains"][n] for n in names]
        if a.balance_from and names != rc.NAMES:
            p.error("Choose a first-pass best.json for balance refinement")
    elif a.initial:
        params=list(rc.START)
    a.out.mkdir(parents=True,exist_ok=False)
    files=[Path(__file__),Path(rc.__file__),Path(__file__).with_name("run_mujoco_baseline.py"),
           Path(__file__).with_name("walk_commands.py"),DEFAULT_SCENE]
    save(a.out/"settings.json",dict(vars(a),**identity,source={x.name:digest(x) for x in files},
                                    low=LOW,high=HIGH,sigma=SIGMA.tolist(),initial_gains=rc.START,params=params))
    with mp.Pool(a.workers) as pool:
        if a.balance_from:
            balance(a,pool,identity,params)
        elif a.evaluate or a.baseline or a.initial:
            _,rows=score(pool,a.policy,[params],conditions(a.seed,a.count))
            summary={}
            for task in TASKS:
                group=[r for r in rows if r["case"]==task]
                summary[task]={k:sum(r[k] for r in group) for k in ("fallen","stood_up","resumed","passed")}
            save(a.out/"evaluation.json",dict(summary=summary,cases=rows))
            print(summary)
        else:
            train(a,pool,identity)


if __name__=="__main__":
    main()
