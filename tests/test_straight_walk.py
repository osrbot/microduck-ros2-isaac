"""Regression tests for measured steering, transfer and direction conventions."""
from pathlib import Path
import importlib.util
import math
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from straight_walk import LineTracker, path_stats, yaw_xyzw


class TrackingTests(unittest.TestCase):
    def test_yaw_both_directions(self):
        for angle in (0., -.23, .35, math.pi/2):
            self.assertAlmostEqual(yaw_xyzw([0, 0, math.sin(angle/2), math.cos(angle/2)]), angle)

    def test_feedback(self):
        steer = LineTracker(.3, 0., 0.)
        self.assertEqual(steer.update(0., 0.), 0.)
        self.assertAlmostEqual(steer.update(.02, 0.), -.048)
        self.assertGreater(steer.update(0., -.1), 0.)
        for _ in range(100):
            self.assertGreaterEqual(steer.update(1., 1.), -1.4)
        self.assertAlmostEqual(steer.turn, -1.4)

    def test_forward_only(self):
        for cmd in [(.3, .1, 0), (.3, 0, .1), (0, 0, 0), (-.2, 0, 0)]:
            with self.assertRaises(ValueError):
                LineTracker(*cmd)

    def test_peak_is_not_endpoint(self):
        stats = path_stats([dict(root_y_m=y, yaw_rad=.02, yaw_request=-.3) for y in (-.25,.01)])
        self.assertEqual(stats["peak_lateral_m"], .25)
        self.assertAlmostEqual(stats["rms_lateral_m"], math.hypot(.25,.01)/math.sqrt(2))


@unittest.skipUnless(all(importlib.util.find_spec(n) for n in ("numpy","mujoco","onnx","onnxruntime"))
                     and (ROOT/"reference/policies/walking/velstand.onnx").exists(), "Needs training env")
class TransferTests(unittest.TestCase):
    def test_neutral_transfer_preserves_legs_including_right_side(self):
        import numpy as np
        import onnxruntime as ort
        from train_straight_walk import DEFAULT_POLICY, make_actor
        from policy_layout import PolicyLayout, PRODUCTION, LEGACY
        with tempfile.TemporaryDirectory() as directory:
            dest = Path(directory)/"actor.onnx"
            make_actor(np.array([1.]*6 + [0.]*10), dest)
            old, new = (ort.InferenceSession(str(p), providers=["CPUExecutionProvider"])
                        for p in (DEFAULT_POLICY, dest))
            self.assertEqual(PolicyLayout.from_session(new).names, PRODUCTION)
            for seed in range(3):
                x = np.random.default_rng(seed).normal(0, .1, (1,65)).astype("float32")
                legacy = np.delete(x, [15,30,45,64], axis=1)
                def predict(model, state):
                    return model.run(None, {model.get_inputs()[0].name: state})[0]
                np.testing.assert_allclose(predict(old, legacy),
                                           predict(new,x)[:,[PRODUCTION.index(j) for j in LEGACY]],
                                           atol=1e-5, rtol=1e-5)
