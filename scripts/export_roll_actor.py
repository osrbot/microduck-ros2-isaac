#!/usr/bin/env python3
"""Export an Isaac Lab roll actor using the matching ELU graph from roulade.onnx."""
import argparse
import hashlib
from pathlib import Path

import onnx
from onnx import numpy_helper
import torch
from rsl_rl.modules.normalization import EmpiricalNormalization

from policy_layout import LEGACY, PRODUCTION

TEMPLATE = Path(__file__).resolve().parents[1] / "reference/policies/v7/roulade.onnx"


def export(source, dest):
    if dest.exists() or dest.suffix != ".onnx":
        raise ValueError("Choose a new .onnx file")
    if hashlib.sha256(TEMPLATE.read_bytes()).hexdigest() != "3d60da08fc13f29c1b57f41977aa898132c0d60042100149d8e775affcbca32b":
        raise ValueError("Expected the project roulade.onnx template")
    actor = torch.load(source, map_location="cpu", weights_only=True)["actor_state_dict"]
    graph = onnx.load(TEMPLATE)
    width = actor["obs_normalizer._mean"].shape[1]
    order = {61: LEGACY, 65: PRODUCTION}[width]
    divisor = actor["obs_normalizer._std"] + EmpiricalNormalization(width).eps
    for entry in graph.graph.initializer:
        data = divisor if entry.name == "onnx::Div_24" else actor[entry.name]
        entry.CopyFrom(numpy_helper.from_array(data.numpy(), entry.name))
    graph.graph.input[0].type.tensor_type.shape.dim[1].dim_value = width
    graph.graph.output[0].type.tensor_type.shape.dim[1].dim_value = len(order)
    del graph.graph.value_info[:]
    onnx.helper.set_model_props(graph, {
        "task": "forward roll", "layout": "legacy" if width == 61 else "mouth-v1",
        "mouth": "robot" if width == 61 else "policy", "joint_names": ",".join(order),
        "action_scale": "1.0", "checkpoint_sha256": hashlib.sha256(source.read_bytes()).hexdigest()
    })
    onnx.checker.check_model(graph, full_check=True)
    dest.parent.mkdir(exist_ok=True, parents=True)
    onnx.save(graph, dest)
    print(dest, width, len(order), hashlib.sha256(dest.read_bytes()).hexdigest())


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    export(options.checkpoint, options.out)
