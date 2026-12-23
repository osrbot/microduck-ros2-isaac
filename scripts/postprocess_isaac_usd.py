#!/usr/bin/env python3
"""Normalize MJCF collision masks that the Isaac importer cannot preserve."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from pxr import Sdf, Usd, UsdPhysics


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INSTANCES = (
    PROJECT_ROOT
    / "assets/isaac/robot_allcollisions/payloads/instances.usda"
)
DEFAULT_OUTPUT = PROJECT_ROOT / "artifacts/isaac/usd_postprocess.json"

# In the source MJCF this duplicate power-support mesh uses contype=2 and
# conaffinity=2: it exists only for the self-collision sensor and must not hit
# the ground. The Isaac importer retains mjc:group but drops those bitmasks.
SELF_COLLISION_ONLY_PRIMS = (
    "/Instances/power_support_1/power_support",
)

STABLE_LAYER_DOCUMENTATION = (
    "Generated from the pinned Pollen Robotics MicroDuck MJCF with Isaac Sim "
    "6.0.1; validated and post-processed by microduck_ros_isaac."
)


def normalize_layer_documentation(asset_root: Path) -> list[str]:
    """Replace importer temporary paths in both text and binary USD layers."""
    changed = []
    layer_paths = sorted(asset_root.rglob("*.usd")) + sorted(
        asset_root.rglob("*.usda")
    )
    for path in layer_paths:
        layer = Sdf.Layer.FindOrOpen(str(path.resolve()))
        if layer is None:
            raise ValueError(f"Unable to open generated USD layer: {path}")
        if layer.documentation != STABLE_LAYER_DOCUMENTATION:
            layer.documentation = STABLE_LAYER_DOCUMENTATION
            layer.Save()
            changed.append(str(path.relative_to(asset_root)))
    return changed


# The converter authors the robot as a nested rigid-body tree. Isaac Lab's
# generic contact activation stops descending as soon as it sees the root
# rigid body, so the two ankle bodies need PhysX contact reports in the asset
# layer itself. Keeping this in the PhysX payload avoids changing the MuJoCo,
# Newton, and backend-neutral variants.
def enable_nested_foot_contact_reports(asset_root: Path) -> list[dict[str, object]]:
    """Author PhysX contact reporting on both nested ankle rigid bodies."""

    def applied_schema_tokens(prim: Usd.Prim) -> set[str]:
        # Headless USD Python does not register the PhysX schema plugin, so
        # GetAppliedSchemas() filters out its tokens even though the authored
        # apiSchemas list-op is correct. Inspect the composed metadata instead.
        schema_list_op = prim.GetMetadata("apiSchemas")
        if schema_list_op is None:
            return set()
        return set(schema_list_op.GetAppliedItems())

    physx_path = asset_root / "payloads/Physics/physx.usda"
    stage = Usd.Stage.Open(str(physx_path), load=Usd.Stage.LoadAll)
    if stage is None:
        raise RuntimeError(f"Unable to open PhysX payload: {physx_path}")

    changes = []
    for name in ("ankle_left", "ankle_right"):
        paths = [p.GetPath() for p in stage.TraverseAll() if p.GetName() == name and p.HasAPI(UsdPhysics.RigidBodyAPI)]
        if len(paths) != 1:
            raise ValueError(f"Expected one rigid body for {name}, found {paths}")
        path = str(paths[0])
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.IsValid() or not prim.HasAPI(UsdPhysics.RigidBodyAPI):
            raise ValueError(f"Expected nested foot rigid body is missing: {path}")
        schemas_before = applied_schema_tokens(prim)
        if "PhysxRigidBodyAPI" not in schemas_before:
            prim.AddAppliedSchema("PhysxRigidBodyAPI")
        if "PhysxContactReportAPI" not in schemas_before:
            prim.AddAppliedSchema("PhysxContactReportAPI")
        prim.CreateAttribute(
            "physxRigidBody:sleepThreshold", Sdf.ValueTypeNames.Float
        ).Set(0.0)
        prim.CreateAttribute(
            "physxContactReport:threshold", Sdf.ValueTypeNames.Float
        ).Set(0.0)
        schemas_after = applied_schema_tokens(prim)
        changes.append(
            {
                "prim": path,
                "physx_rigid_body_api_before": (
                    "PhysxRigidBodyAPI" in schemas_before
                ),
                "contact_report_api_before": (
                    "PhysxContactReportAPI" in schemas_before
                ),
                "physx_rigid_body_api_after": (
                    "PhysxRigidBodyAPI" in schemas_after
                ),
                "contact_report_api_after": (
                    "PhysxContactReportAPI" in schemas_after
                ),
                "threshold": 0.0,
                "reason": (
                    "Isaac Lab contact activation stops at the nested articulation "
                    "root and does not reach this ankle rigid body."
                ),
            }
        )
    stage.GetRootLayer().Save()
    return changes


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--instances", type=Path, default=DEFAULT_INSTANCES)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    if not args.instances.is_file():
        raise FileNotFoundError(args.instances)

    stage = Usd.Stage.Open(str(args.instances.resolve()), load=Usd.Stage.LoadAll)
    if stage is None:
        raise RuntimeError(f"Unable to open {args.instances}")
    changes = []
    for path in SELF_COLLISION_ONLY_PRIMS:
        prim = stage.GetPrimAtPath(path)
        if not prim or not prim.IsValid() or not prim.HasAPI(UsdPhysics.CollisionAPI):
            raise ValueError(f"Expected source self-collision prim is missing: {path}")
        collision_api = UsdPhysics.CollisionAPI(prim)
        before = collision_api.GetCollisionEnabledAttr().Get()
        collision_api.CreateCollisionEnabledAttr(False).Set(False)
        after = collision_api.GetCollisionEnabledAttr().Get()
        changes.append(
            {
                "prim": path,
                "source_mjcf_class": "self_collision_only",
                "source_contype": 2,
                "source_conaffinity": 2,
                "collision_enabled_before": True if before is None else bool(before),
                "collision_enabled_after": bool(after),
                "reason": (
                    "Isaac runtime profile disables articulation self-collision; "
                    "do not turn this source-only sensor mesh into ground collision."
                ),
            }
        )
    stage.GetRootLayer().Save()

    asset_root = args.instances.resolve().parents[1]
    nested_foot_contacts = enable_nested_foot_contact_reports(asset_root)
    normalized_layers = normalize_layer_documentation(asset_root)
    host_specific_documentation_remaining = []
    layer_paths = sorted(asset_root.rglob("*.usd")) + sorted(
        asset_root.rglob("*.usda")
    )
    for path in layer_paths:
        layer = Sdf.Layer.FindOrOpen(str(path.resolve()))
        documentation = layer.documentation if layer is not None else ""
        if layer is None or any(
            marker in documentation for marker in ("/home/", "/tmp/")
        ):
            host_specific_documentation_remaining.append(
                str(path.relative_to(asset_root))
            )

    report = {
        "instances_layer": str(args.instances.resolve().relative_to(PROJECT_ROOT)),
        "changes": changes,
        "nested_foot_contact_reports": nested_foot_contacts,
        "normalized_layer_documentation": normalized_layers,
        "host_specific_layer_documentation_remaining": (
            host_specific_documentation_remaining
        ),
        "all_self_collision_only_disabled": all(
            not item["collision_enabled_after"] for item in changes
        ),
        "all_nested_foot_contacts_enabled": all(
            item["physx_rigid_body_api_after"]
            and item["contact_report_api_after"]
            for item in nested_foot_contacts
        ),
    }
    report["all_checks_pass"] = bool(
        report["all_self_collision_only_disabled"]
        and report["all_nested_foot_contacts_enabled"]
        and not report["host_specific_layer_documentation_remaining"]
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))
    return 0 if report["all_checks_pass"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
