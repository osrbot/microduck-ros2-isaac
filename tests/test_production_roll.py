"""Regression checks for beak insertion, including the shifted right leg."""
import importlib.util
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parents[1] / "source/microduck_isaac_lab/microduck_isaac_lab"


def load_helpers():
    # Exercise the pure NumPy mapping without starting Isaac's task registry.
    package = types.ModuleType("_roll_test")
    package.__path__ = [str(ROOT)]
    with patch.dict(sys.modules, {"_roll_test": package}):
        spec = importlib.util.spec_from_file_location("_roll_test.transfer", ROOT / "roll_transfer.py")
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        return helper


class ProductionRollTests(unittest.TestCase):
    def test_map(self):
        rc = load_helpers()
        self.assertEqual(rc.JOINTS, [*range(9), *range(10,15)])
        self.assertEqual(sorted(set(range(65)) - set(rc.COLUMNS)), [15, 30, 45, 64])
        self.assertEqual(rc.COLUMNS[-13:], list(range(51, 64)))
        rc.validate_order(",".join(rc.POLICY_JOINTS))
        with self.assertRaises(ValueError):
            rc.validate_order(",".join(rc.POLICY_JOINTS[::-1]))

    def test_transfer_preserves_hidden_inputs_and_all_original_actions(self):
        rc = load_helpers()
        rng = np.random.default_rng(7)
        w = {
            "mlp.0.weight": rng.normal(size=(10,61)),
            "obs_normalizer._mean": rng.normal(size=(1,61)),
            "onnx::Div_24": rng.uniform(.2, 2., (1,61)),
            "mlp.6.weight": rng.normal(size=(14,10)),
            "mlp.6.bias": rng.normal(size=14),
        }
        new = rc.expand_initializers(w)
        def run(params, inputs):
            x = (inputs - params["obs_normalizer._mean"]) / params["onnx::Div_24"]
            return np.tanh(x @ params["mlp.0.weight"].T) @ params["mlp.6.weight"].T + params["mlp.6.bias"]
        x = rng.normal(size=(8,65))
        before, after = run(w, x[:, rc.COLUMNS]), run(new, x)
        np.testing.assert_allclose(after[:, rc.JOINTS], before, atol=1e-10)
        np.testing.assert_array_equal(after[:, 9], 0.0)


class FinishTests(unittest.TestCase):
    def test_no_unearned_stops(self):
        spec = importlib.util.spec_from_file_location("finish", ROOT / "roll_finish.py")
        helper = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(helper)
        rows = np.tile([.1, 0., .12, 1., 1., 8.], (100, 7, 1))
        rows[-1, 1, 0] += .06
        rows[:, 2, 3] = -.99
        rows[:, 3, 4] = 0.
        times = [[1., 2., 3.]] * 5 + [[1., 2., 5.4], [1., 2., 3., 4.]]
        result = helper.score_finish(rows, times, 3, [0,0,0,0,1,0,0], .02)
        self.assertEqual([item["passed"] for item in result], [True] + [False]*6)


class CalibrationTests(unittest.TestCase):
    def test_calibration_only_changes_the_hips_and_rejects_stalls(self):
        with patch.object(sys, "path", [str(ROOT.parents[2] / "scripts"), *sys.path]):
            from tune_roll_heading import offsets, grid, select
        self.assertEqual(offsets(.02, -.01), [.02, -.01, *([0.]*8), .02, -.01, 0., 0., 0.])
        self.assertEqual(grid(0, 0, .01)[40], (0., 0.))
        trial = dict(heading_sweep=[0, 0, .01], num_envs=162, steps=2500,
                     resets_per_env=[0]*162, maximum_full_turn_gap_s_per_env=[1.6]*162,
                     max_consecutive_forward_turns=[37]*162, completed_forward_turns=[37]*162,
                     forward_displacement_m_per_env=[18.]*162, peak_abs_lateral_m_per_env=list(range(162)))
        trial["resets_per_env"][1] = 1
        trial["maximum_full_turn_gap_s_per_env"][2] = 8.
        trial["max_consecutive_forward_turns"][5] = 1
        trial["forward_displacement_m_per_env"][7] = 0.
        self.assertEqual(select(trial), (-.04, 0.))
        trial["resets_per_env"] = [1]*162
        with self.assertRaises(ValueError):
            select(trial)
