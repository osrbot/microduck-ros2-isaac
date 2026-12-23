#!/usr/bin/env python3
"""Fit a 15-joint walking actor by cross-entropy search in full MuJoCo/BAM rollouts.

The source is a specific VelStand graph. Preserve its hidden layers and train
a forward-command gain plus leg output weights/biases in a small subspace.
Optimization uses actual contact, displacement and tilt. No root corrections.
"""
import argparse
import contextlib
import hashlib
import io
import json
import multiprocessing as mp
import tempfile
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from policy_layout import PRODUCTION, MOUTH, LEGACY
from run_mujoco_baseline import DEFAULT_POLICY, DEFAULT_SCENE, PROJECT_ROOT, rollout

SOURCE = "ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a"
LEG = [0, 1, 2, 3, 4, 10, 11, 12, 13, 14]
# Each pair of leg joints shares a gain. Individual offsets are in radians.
SIGMA = np.array([.25] + [.055]*5 + [.010, .006, .009, .010, .007]*2)
LOW = np.array([.90] + [.78]*5 + [-.035]*10)
HIGH = np.array([2.50] + [1.22]*5 + [.035]*10)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_actor(theta, dest):
    import onnx
    from onnx import numpy_helper as tensor

    if digest(DEFAULT_POLICY) != SOURCE:
        raise ValueError("Expected the pinned 61-input VelStand actor")
    net = onnx.load(DEFAULT_POLICY)
    arrays = {w.name: w for w in net.graph.initializer}
    order = [PRODUCTION.index(name) for name in LEGACY]
    cols = list(range(6)) + [offset+i for offset in (6, 21, 36) for i in order] + list(range(51,64))
    for key, fill in [('obs_normalizer._mean', 0), ('onnx::Div_24', 1), ('mlp.0.weight', 0)]:
        src = tensor.to_array(arrays[key])
        dst = np.full((len(src), 65), fill, dtype=np.float32)
        dst[:, cols] = src
        if key == 'obs_normalizer._mean':
            dst[:, 51] /= theta[0]
        if key == 'onnx::Div_24':
            dst[:, 51] /= theta[0]
        arrays[key].CopyFrom(tensor.from_array(dst, key))
    for key in ['mlp.6.weight', 'mlp.6.bias']:
        src = tensor.to_array(arrays[key])
        dst = np.insert(src, MOUTH, 0, axis=0)
        gains = np.tile(theta[1:6], 2)
        if dst.ndim == 1:
            dst[LEG] = dst[LEG] * gains + theta[6:]
        else:
            dst[LEG] *= gains[:, None]
        arrays[key].CopyFrom(tensor.from_array(dst, key))
    net.graph.input[0].type.tensor_type.shape.dim[1].dim_value = 65
    net.graph.output[0].type.tensor_type.shape.dim[1].dim_value = 15
    del net.graph.value_info[:]
    onnx.helper.set_model_props(net, {
        "layout": "mouth-v1", "mouth": "robot", "joint_names": ",".join(PRODUCTION),
        "action_scale": "1.0", "base_sha256": SOURCE, "task": "flat forward walking",
    })
    onnx.checker.check_model(net)
    onnx.save(net, dest)


def metrics(job):
    policy, seed, mouth, duration, straight, vx, stage, *scale = job
    args = SimpleNamespace(policy=Path(policy), seed=seed, mouth_deg=mouth, duration=duration,
                           straight=straight, exercise=None, scene=DEFAULT_SCENE, action_scale=scale[0] if scale else 1.,
                           vx=vx, vy=0., yaw_rate=0., control_hz=50., simulation_timestep=.005, video=None)
    if stage == 1:
        args.tracking_options = {"gains": (3.5, 5., .65)}
    with contextlib.redirect_stdout(io.StringIO()):
        report = rollout(args)
    s, trace = report['summary'], report['trace']
    single = [t['feet'][0] for t in trace if sum(t['feet']) == 1]
    switches = sum(a != b for a,b in zip(single, single[1:]))
    speeds = np.diff([0.] + [t['root_x_m'] for t in trace[49::50]])
    y = s['peak_lateral_m']
    tilt = s['max_tilt_rad']
    x = s['final_root_xyz_m'][0]
    ok = (s['finite'] and s['min_root_z_m'] >= .085 and tilt <= .35
          and switches >= 2*duration and min(speeds) > .06)
    stable = bool(ok and y <= .12 and x/duration >= .6*vx and s['peak_yaw_rad'] <= .35)
    loss = ((9.0 if stage == 2 else 5.0)*abs(x/duration - vx) + .8*np.mean(np.abs(speeds-vx))
            + 2*y + 2*s['rms_lateral_m'] + .48*s['peak_yaw_rad'] + .5*tilt
            + .05*s['peak_yaw_command'] + (0 if ok else 5))
    return dict(seed=seed, mouth=mouth, vx=vx, duration=duration, straight=straight,
                x=x, end_y=s['final_root_xyz_m'][1], peak_y=y, tilt=tilt, min_z=s['min_root_z_m'],
                max_yaw=s['peak_yaw_rad'], switches=switches, min_1s=float(min(speeds)),
                upright=s['upright_at_end'], stable=stable, loss=float(loss))


def grouped(pool, paths, cases):
    rows = pool.map(metrics, [(p, *case) for p in paths for case in cases], chunksize=1)
    scores = np.array([r['loss'] for r in rows]).reshape(len(paths), -1)
    return .75*scores.mean(1)+.25*scores.max(1), rows


def train(args, pool):
    out = args.out
    rng = np.random.default_rng(args.seed)
    stage = 2 if args.refine_from else 1
    best = float('inf')
    mu = np.array([1.7] + [1.]*5 + [0.]*10)
    sd = SIGMA.copy()
    if args.refine_from:
        previous = json.loads(args.refine_from.read_text())
        mu = np.array(previous['theta'])
        if mu.shape != LOW.shape or not np.isfinite(mu).all():
            raise ValueError("Invalid starting parameters")
        sd *= .38
        sd[0] = .19
    dev = [(7120+i, m, 10, k, .30, stage) for i, (m,k) in enumerate(
        [(-5,False), (20,False), (-5,True), (20,True), (0,True), (10,True)])]
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        paths = [Path(tmp)/f'candidate-{i}.onnx' for i in range(args.population)]
        for gen in range(args.generations):
            theta = np.clip(rng.normal(mu, sd, (len(paths), len(mu))), LOW, HIGH)
            theta[0] = mu
            for p, t in zip(paths, theta):
                make_actor(t, p)
            cases = [(args.seed+gen*2, -5, 6, False, .30, stage),
                     (args.seed+gen*2+1, 20, 6, True, .30, stage)]
            loss, rows = grouped(pool, paths, cases)
            elite = theta[np.argsort(loss)[:max(3,len(paths)//5)]]
            mu = .25*mu+.75*elite.mean(0)
            sd = np.maximum(.13*SIGMA, .4*sd + .6*elite.std(0))
            i = int(np.argmin(loss))
            entry = dict(gen=gen, loss=loss.tolist(), theta=theta.tolist(), cases=rows)
            if gen % 3 == 0 or gen == args.generations-1:
                make_actor(mu, paths[-1])
                make_actor(theta[i], paths[0])
                scores, samples = grouped(pool, [paths[0], paths[-1]], dev)
                j = int(np.argmin(scores))
                entry.update(dev=samples, dev_loss=scores.tolist(), mean=mu.tolist())
                if scores[j] < best:
                    best = float(scores[j])
                    ck = out / f'epoch-{gen:03d}.onnx'
                    make_actor((theta[i], mu)[j], ck)
                    meta = dict(gen=gen, file=ck.name, sha256=digest(ck), loss=best,
                                theta=(theta[i], mu)[j].tolist(), samples=samples[6*j:6*j+6])
                    (out/'best.json').write_text(json.dumps(meta, indent=2))
            with (out/'progress.jsonl').open('a') as f:
                print(json.dumps(entry), file=f)
            print(f"generation={gen} train={loss[i]:.4f} dev_best={best:.4f} gain={mu[0]:.3f}", flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--out', type=Path, required=True, help='New directory for this run')
    p.add_argument('--workers', type=int, default=8)
    p.add_argument('--seed', type=int, default=12301)
    p.add_argument('--population', type=int, default=24)
    p.add_argument('--generations', type=int, default=24)
    mode = p.add_mutually_exclusive_group()
    mode.add_argument('--export', action='store_true', help='Rebuild the selected ONNX using assets/straight_walk.json')
    mode.add_argument('--refine-from', type=Path, help='Refine a first-pass best.json with stronger speed tracking')
    mode.add_argument('--evaluate', type=Path)
    p.add_argument('--count', type=int, default=32)
    p.add_argument('--duration', type=int, default=10)
    p.add_argument('--action-scale', type=float, default=1., help='Evaluation only')
    p.add_argument('--vx', type=float, default=.3)
    p.add_argument('--straight', action='store_true')
    args = p.parse_args()
    if not args.out.resolve().is_relative_to(PROJECT_ROOT):
        p.error("Choose an output directory under the project root")
    if args.workers < 1 or args.vx <= 0 or args.action_scale <= 0:
        p.error("Use positive values for workers, speed and action scale")
    if args.duration < 1 or args.population < 5 or args.count < 1 or args.generations < 1:
        p.error("Check duration, population, count and generations")
    if not args.evaluate and (args.straight or args.action_scale != 1 or args.vx != .3):
        p.error("--straight, --vx and --action-scale are evaluation options")
    args.out.mkdir(parents=True, exist_ok=False)
    settings = dict(vars(args), source_sha256=SOURCE, sigma=SIGMA.tolist(), low=LOW.tolist(),
                    high=HIGH.tolist(), script_sha256=digest(Path(__file__)))
    (args.out/'settings.json').write_text(json.dumps(settings, default=str, indent=2))
    if args.export:
        fit = json.loads((PROJECT_ROOT/"assets/straight_walk.json").read_text())
        if fit["source_sha256"] != SOURCE:
            raise ValueError("The saved fit references a different source actor")
        with tempfile.TemporaryDirectory(dir=args.out) as scratch:
            tmp = Path(scratch)/"walk.onnx"
            make_actor(np.array(fit["theta"]), tmp)
            if digest(tmp) != fit["sha256"]:
                raise ValueError("Unexpected ONNX bytes. Use the locked training environment.")
            tmp.rename(args.out/"walk.onnx")
        print(f"Saved {args.out/'walk.onnx'}  {fit['sha256']}")
        return
    with mp.Pool(args.workers) as pool:
        if args.evaluate:
            cases = [(args.seed+i, (-5,20,0,10)[i%4], args.duration, args.straight, args.vx, 0, args.action_scale)
                     for i in range(args.count)]
            _, rows = grouped(pool, [args.evaluate], cases)
            summary = dict(pass_count=sum(r['stable'] for r in rows), total=len(rows),
                           down_at_end=sum(not r['upright'] for r in rows), sha256=digest(args.evaluate),
                           max_lateral_m=max(r['peak_y'] for r in rows),
                           avg_forward_m=float(np.mean([r['x'] for r in rows])),
                           avg_peak_y=float(np.mean([r['peak_y'] for r in rows])),
                           max_tilt_rad=max(r['tilt'] for r in rows))
            print(summary)
            (args.out/'evaluation.json').write_text(json.dumps(dict(summary=summary, cases=rows), indent=2))
        else:
            train(args, pool)


if __name__ == '__main__':
    main()
