"""CPU checks for policy projection, ROS ordering and the optional public models."""

import importlib.util
from pathlib import Path
import re
import runpy
import subprocess
import sys
from types import SimpleNamespace
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from policy_layout import CLOSED, HOME_BY_NAME, LEGACY, MOUTH, PRODUCTION, PolicyLayout


def actor(obs, actions, **meta):
    def tensor(width):
        return SimpleNamespace(shape=[1, width], type="tensor(float)")
    return SimpleNamespace(
        get_inputs=lambda: [tensor(obs)], get_outputs=lambda: [tensor(actions)],
        get_modelmeta=lambda: SimpleNamespace(custom_metadata_map=meta),
    )


class TutorialTests(unittest.TestCase):
    def test_examples_match_in_both_languages(self):
        for page in ("guide/production", "reference/upstream-alignment", "isaac/training"):
            def commands(lang):
                text = (ROOT / "docs" / lang / (page + ".md")).read_text()
                return re.findall(r"```bash\n([\s\S]+?)\n```", text.split("{#production}")[-1])
            with self.subTest(page=page):
                self.assertEqual(commands("zh"), commands(""))
                self.assertTrue(commands(""))
                for command in commands("zh"):
                    subprocess.run(["bash", "-n"], input=command, text=True, check=True)

    def test_grasp_clip_is_available(self):
        self.assertGreater((ROOT / "docs/public/media/production/grasp.mp4").stat().st_size, 0)


@unittest.skipUnless((ROOT / "work/production/microduck.usdc").is_file()
                     and importlib.util.find_spec("pxr"), "Export the production USD first")
class ProductionAssetTests(unittest.TestCase):
    def test_physx_joint_dynamics_and_mesh_approximations(self):
        from pxr import Usd, UsdGeom, UsdPhysics
        from inspect_usd import inspect_stage

        path = ROOT / "work/production/microduck.usdc"
        report = inspect_stage(path, production=True)
        self.assertTrue(report["checks"]["joint_dynamics"])
        self.assertEqual(report["enabled_collision_count"], 10)
        stage = Usd.Stage.Open(str(path))
        meshes = [prim for prim in stage.Traverse() if prim.IsA(UsdGeom.Mesh)]
        self.assertEqual(len(meshes), report["mesh_count"])
        for prim in meshes:
            with self.subTest(mesh=prim.GetPath()):
                self.assertEqual(UsdPhysics.MeshCollisionAPI(prim).GetApproximationAttr().Get(),
                                 UsdPhysics.Tokens.convexHull)


class LayoutTests(unittest.TestCase):
    def test_legacy_on_new_robot_keeps_both_legs(self):
        layout = PolicyLayout.from_session(actor(61, 14))
        self.assertEqual(layout.indices(PRODUCTION), list(range(9)) + list(range(10, 15)))
        self.assertEqual(layout.indices(LEGACY), list(range(14)))
        self.assertEqual(layout.indices(PRODUCTION[::-1])[9], 4)

    def test_invalid_mappings_fail_before_motion(self):
        for shape, meta in [
            ((61, 15), {}), ((65, 14), {}), ((61, 14), {"mouth": "policy"}),
            ((65, 15), {"mouth": "unknown"}), ((65, 15), {"layout": "future"}),
            ((65, 15), {"joint_names": ",".join(PRODUCTION[::-1])}),
        ]:
            with self.assertRaises(ValueError):
                PolicyLayout.from_session(actor(*shape, **meta))
        layout = PolicyLayout.from_session(actor(65, 15))
        for joints in (LEGACY, PRODUCTION + ("mouth",), PRODUCTION[:-1] + ("mouth",)):
            with self.assertRaises(ValueError):
                layout.indices(joints)

    def test_robot_and_policy_feedback(self):
        for owner, expected in (("robot", 0.5), ("policy", -0.01)):
            layout = PolicyLayout.from_session(actor(65, 15, layout="mouth-v1", mouth=owner))
            action = {}
            action[..., MOUTH] = -0.01
            layout.feedback(action, 0.4, 0.8)
            self.assertAlmostEqual(action[..., MOUTH], expected)
        with self.assertRaises(ValueError):
            layout.feedback(action, CLOSED, 0)

    def test_ros_isaac_and_onnx_agree(self):
        contract = runpy.run_path(str(ROOT / "source/microduck_isaac_lab/microduck_isaac_lab/contract.py"))
        self.assertEqual(PRODUCTION, contract["PRODUCTION_JOINTS"])
        self.assertEqual(tuple(HOME_BY_NAME[n] for n in PRODUCTION), contract["PRODUCTION_HOME"])
        self.assertEqual(contract["PRODUCTION_OBS_SIZE"], 65)
        urdf = ET.parse(ROOT / "ros2_ws/src/microduck_description/urdf/microduck.urdf.xacro")
        joints = urdf.findall("joint[@type='revolute']")
        self.assertEqual(tuple(j.get("name") for j in joints), PRODUCTION)
        self.assertEqual(joints[MOUTH].find("child").get("link"), "jaw")
        motion = runpy.run_path(str(ROOT / "ros2_ws/src/microduck_examples/microduck_examples/motion_library.py"))
        self.assertEqual(motion["JOINT_NAMES"], PRODUCTION)
        self.assertGreater(motion["POSES"]["nod_up"][MOUTH], 0.3)
        for j, limits in zip(joints, motion["JOINT_LIMITS"], strict=True):
            self.assertEqual(tuple(float(j.find("limit").get(k)) for k in ("lower", "upper")), limits)


@unittest.skipUnless((ROOT / "reference/policies/grasp/policy.onnx").is_file()
                     and importlib.util.find_spec("onnxruntime"), "Fetch the public models for ONNX checks")
class DownloadedPolicyTests(unittest.TestCase):
    def test_pinned_layout_and_actors(self):
        import numpy as np
        import onnxruntime as ort
        source = runpy.run_path(str(ROOT / "reference/microduck_rl/src/mjlab_microduck/layout.py"))
        self.assertEqual(source["JOINT_NAMES"], PRODUCTION)
        self.assertEqual(source["LEGACY_JOINT_NAMES"], LEGACY)
        for path in sorted((ROOT / "reference/policies").glob("*/*.onnx")):
            with self.subTest(policy=path.name):
                session = ort.InferenceSession(str(path), providers=["CPUExecutionProvider"])
                layout = PolicyLayout.from_session(session)
                grasp = path.parent.name == "grasp"
                self.assertEqual(layout.names, PRODUCTION if grasp else LEGACY)
                self.assertEqual(layout.owner, "policy" if grasp else "robot")
                zeros = np.zeros((1, layout.obs), np.float32)
                action = session.run(None, {session.get_inputs()[0].name: zeros})[0]
                self.assertEqual(action.shape, (1, len(layout.names)))
                self.assertTrue(np.isfinite(action).all())


if __name__ == "__main__":
    unittest.main()
