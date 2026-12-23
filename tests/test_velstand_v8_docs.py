"""Offline contracts for the optional guide; never download or start training."""

import ast
from pathlib import Path
import re
import subprocess
import tomllib
import unittest


ROOT = Path(__file__).resolve().parents[1]
PAGES = [
    ROOT / "docs" / locale / "guide/velstand-v8.md"
    for locale in ("", "zh")
]
SOURCE_SHA = "bae39f5900b318f7e87fc485c30a31213cfa14eb"
TRAINING_REVISION = "64d28ce092253c509b51031ec7ccb53790a00d0d"
WEIGHT_SHA256 = "2c185f1e6982a0a43d41403239bc0c5b0a9d654e4840d25572200c16abe2aa6b"


class VelStandV8DocsTests(unittest.TestCase):
    def test_translations_keep_commands_and_anchors_identical(self):
        texts = [path.read_text() for path in PAGES]
        blocks = [re.findall(r"```bash\n(.*?)\n```", text, re.S) for text in texts]
        self.assertEqual(len(blocks[0]), 7)
        self.assertEqual(blocks[0], blocks[1])
        anchors = [re.findall(r"\{#([\w-]+)\}", text) for text in texts]
        self.assertEqual(anchors[0], anchors[1])
        self.assertEqual(len(anchors[0]), 7)

    def test_examples_are_syntax_checked_without_running(self):
        for code in re.findall(r"```bash\n(.*?)\n```", PAGES[0].read_text(), re.S):
            result = subprocess.run(
                ["/bin/bash", "-n", "-c", code], capture_output=True, text=True
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            for python in re.findall(r"<<'PY'\n(.*?)\nPY", code, re.S):
                ast.parse(python)

    def test_download_train_export_and_playback_use_one_workflow(self):
        for path in PAGES:
            text = path.read_text()
            for expected in (
                SOURCE_SHA, TRAINING_REVISION, WEIGHT_SHA256,
                "reference/microduck_rl-training",
                "env -u MICRODUCK_WARM_START uv run train",
                '--checkpoint-file "$candidate" --num-envs 1',
                "scripts/infer_policy.py",
                "scene_training_playback.xml",
                "robot_allcollisions_backlash.xml",
                '--walking "$export_dir/velstand-candidate.onnx"',
                "--new-cmd-obs --action-scale 1.0",
            ):
                with self.subTest(page=path, expected=expected):
                    self.assertIn(expected, text)

    def test_local_links_resolve(self):
        for page in PAGES:
            text = page.read_text()
            for target in re.findall(r"\]\(([^)]+)\)", text):
                if "://" in target or target.startswith("#"):
                    continue
                target = target.split("#")[0]
                resolved = page.parent / target
                self.assertTrue(
                    resolved.is_file() or resolved.with_suffix(".md").is_file()
                    or (resolved / "index.md").is_file(),
                    f"{page}: {target}",
                )

    def test_default_lock_and_runtime_inputs_are_not_promoted(self):
        with (ROOT / "upstream.lock").open("rb") as stream:
            lock = tomllib.load(stream)
        self.assertEqual(lock["policies"]["version"], "v7")
        self.assertEqual(
            lock["policies"]["revision"],
            "6677ec007142bbaf05123a468f6ae58d13808786",
        )
        self.assertEqual(
            lock["microduck_rl"]["commit"],
            "5cb94acc14fdaeca0e0e2b20e076b18761db0aaf",
        )
        self.assertEqual(
            lock["policies"]["files"]["velstand.onnx"],
            "ce894d30b3343036d499bfac1102bdaa58d59a21c1b58401ecb70fb6a2f63e0a",
        )
        for relative in (
            "scripts/fetch_upstream.sh",
            "scripts/run_isaac_playground.py",
            "scripts/run_isaac_policy.py",
            "scripts/run_mujoco_baseline.py",
        ):
            text = (ROOT / relative).read_text()
            self.assertNotIn("reference/policies/v8", text, relative)

    def test_no_commands_depend_on_unpublished_evaluators(self):
        for page in PAGES:
            text = page.read_text()
            self.assertNotIn("claude_experiments/", text)
            self.assertNotIn("j4i6yoq2_1250", text)
            self.assertNotIn("qz5g3bwi_1750", text)
            for code in re.findall(r"```bash\n(.*?)\n```", text, re.S):
                self.assertNotIn("claude_experiments/", code)
                self.assertNotIn("git push", code)
                self.assertNotIn("uv run publish", code)


if __name__ == "__main__":
    unittest.main()
