#!/usr/bin/env python3
"""Build an inspectable OpenUSD asset on a CPU, without invoking Isaac Sim."""

import hashlib
import math
from pathlib import Path

import mujoco as mj
import numpy as np
from pxr import Gf, Sdf, Usd, UsdGeom, UsdPhysics, Vt

from inspect_usd import inspect_stage
from policy_layout import PRODUCTION

ROOT = Path(__file__).resolve().parents[1]
MODEL = ROOT / "reference/microduck_rl/src/mjlab_microduck/robot/microduck/robot_groundcontact.xml"
OUTPUT = ROOT / "work/production/microduck.usdc"


def rotation(q):
    return Gf.Quatf(float(q[0]), Gf.Vec3f(*q[1:].tolist()))


def transform(obj, xyz, q):
    obj.AddTranslateOp().Set(Gf.Vec3d(*xyz.tolist()))
    obj.AddOrientOp().Set(rotation(q))


def shape(stage, model, link, i):
    mesh_id = model.geom_dataid[i]
    if model.geom_type[i] != mj.mjtGeom.mjGEOM_MESH:
        raise ValueError("This exporter requires mesh geometry")
    active = bool(model.geom_contype[i] & 1 and model.geom_conaffinity[i] & 1)
    mesh = UsdGeom.Mesh.Define(stage, f"{link}/geom_{i}")
    transform(mesh, model.geom_pos[i], model.geom_quat[i])
    v, n = model.mesh_vertadr[mesh_id], model.mesh_vertnum[mesh_id]
    f, count = model.mesh_faceadr[mesh_id], model.mesh_facenum[mesh_id]
    vertices = np.ascontiguousarray(model.mesh_vert[v:v+n], dtype=np.float32)
    faces = model.mesh_face[f:f+count].reshape(-1)
    mesh.CreatePointsAttr(Vt.Vec3fArray.FromNumpy(vertices))
    mesh.CreateFaceVertexCountsAttr(Vt.IntArray.FromNumpy(np.full(count, 3, dtype=np.int32)))
    mesh.CreateFaceVertexIndicesAttr(Vt.IntArray.FromNumpy(faces))
    mesh.CreateSubdivisionSchemeAttr("none")
    mesh.CreateExtentAttr(UsdGeom.PointBased.ComputeExtent(mesh.GetPointsAttr().Get()))
    mat = model.geom_matid[i]
    color = model.mat_rgba[mat] if mat >= 0 else model.geom_rgba[i]
    mesh.CreateDisplayColorAttr([Gf.Vec3f(*color[:3].tolist())])
    UsdPhysics.CollisionAPI.Apply(mesh.GetPrim()).CreateCollisionEnabledAttr(active)
    if model.geom_group[i] != 2:
        mesh.CreateVisibilityAttr("invisible")
    # PhysX parses even disabled colliders on dynamic links before filtering.
    # Set their mesh approximation too, keeping only the ten ground shapes active.
    UsdPhysics.MeshCollisionAPI.Apply(mesh.GetPrim()).CreateApproximationAttr("convexHull")


def export():
    model = mj.MjModel.from_xml_path(str(MODEL))
    ids = model.actuator_trnid[:, 0]
    if tuple(model.joint(int(j)).name for j in ids) != PRODUCTION:
        raise ValueError("MJCF servo names changed")
    if not (np.allclose(model.jnt_axis[ids], [0, 0, 1]) and np.allclose(model.jnt_pos[ids], 0)):
        raise ValueError("Expected hinges at link origins along local Z")
    data = mj.MjData(model)
    mj.mj_forward(model, data)
    stage = Usd.Stage.CreateInMemory()
    root = UsdGeom.Xform.Define(stage, "/microduck")
    stage.SetDefaultPrim(root.GetPrim())
    stage.GetRootLayer().customLayerData = {
        "source_sha256": hashlib.sha256(MODEL.read_bytes()).hexdigest(),
        "geometry": "Pollen Robotics MicroDuck, CC BY-NC-SA 4.0",
    }
    UsdGeom.SetStageMetersPerUnit(stage, 1)
    UsdPhysics.SetStageKilogramsPerUnit(stage, 1)
    UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
    paths = {0: "/microduck/Geometry"}
    for b in range(1, model.nbody):
        path = paths[b] = paths[model.body_parentid[b]] + "/" + model.body(b).name
        obj = UsdGeom.Xform.Define(stage, path)
        # Nested rigid bodies have independent world transforms.
        obj.SetResetXformStack(True)
        transform(obj, data.xpos[b], data.xquat[b])
        prim = obj.GetPrim()
        UsdPhysics.RigidBodyAPI.Apply(prim)
        if b == 1:
            UsdPhysics.ArticulationRootAPI.Apply(prim)
        if model.body(b).name in ("ankle_left", "ankle_right"):
            prim.AddAppliedSchema("PhysxRigidBodyAPI")
            prim.AddAppliedSchema("PhysxContactReportAPI")
            prim.CreateAttribute("physxContactReport:threshold", Sdf.ValueTypeNames.Float).Set(0.0)
        mass = UsdPhysics.MassAPI.Apply(prim)
        mass.CreateMassAttr(float(model.body_mass[b]))
        mass.CreateCenterOfMassAttr(Gf.Vec3f(*model.body_ipos[b].tolist()))
        mass.CreatePrincipalAxesAttr(rotation(model.body_iquat[b]))
        mass.CreateDiagonalInertiaAttr(Gf.Vec3f(*model.body_inertia[b].tolist()))
        for i in np.flatnonzero(model.geom_bodyid == b):
            shape(stage, model, path, i)
    for a, j in enumerate(ids):
        child = model.jnt_bodyid[j]
        joint = UsdPhysics.RevoluteJoint.Define(stage, "/microduck/Joints/" + PRODUCTION[a])
        joint.CreateBody0Rel().SetTargets([paths[model.body_parentid[child]]])
        joint.CreateBody1Rel().SetTargets([paths[child]])
        joint.CreateLocalPos0Attr(Gf.Vec3f(*model.body_pos[child].tolist()))
        joint.CreateLocalRot0Attr(rotation(model.body_quat[child]))
        joint.CreateLocalPos1Attr(Gf.Vec3f(0))
        joint.CreateLocalRot1Attr(Gf.Quatf(1))
        joint.CreateAxisAttr("Z")
        low, high = np.degrees(model.jnt_range[j])
        joint.CreateLowerLimitAttr(float(low))
        joint.CreateUpperLimitAttr(float(high))
        # Match the Isaac MJCF importer. Omitting reflected rotor inertia
        # makes the light links accelerate much faster under the same PD gains.
        dof = model.jnt_dofadr[j]
        prim = joint.GetPrim()
        prim.AddAppliedSchema("PhysxJointAPI")
        prim.CreateAttribute("physxJoint:armature", Sdf.ValueTypeNames.Float).Set(
            float(model.dof_armature[dof])
        )
        prim.CreateAttribute("physxJoint:jointFriction", Sdf.ValueTypeNames.Float).Set(
            float(model.dof_frictionloss[dof])
        )
        drive = UsdPhysics.DriveAPI.Apply(prim, "angular")
        # USD angular drives use degrees. MJCF gains are per radian.
        drive.CreateStiffnessAttr(math.radians(model.actuator_gainprm[a, 0]))
        drive.CreateDampingAttr(math.radians(model.dof_damping[model.jnt_dofadr[j]]))
        drive.CreateMaxForceAttr(float(model.actuator_forcerange[a, 1]))
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    if not stage.GetRootLayer().Export(str(OUTPUT)):
        raise RuntimeError("USD export failed")
    report = inspect_stage(OUTPUT, production=True)
    if not report["all_checks_ok"]:
        raise RuntimeError(report["checks"])
    check = Usd.Stage.Open(str(OUTPUT))
    cache = UsdGeom.XformCache()
    for b, path in paths.items():
        if b == 0:
            continue
        world = cache.GetLocalToWorldTransform(check.GetPrimAtPath(path))
        np.testing.assert_allclose(np.asarray(world)[3, :3], data.xpos[b], atol=1e-6)
        np.testing.assert_allclose(np.asarray(world)[:3, :3].T, data.xmat[b].reshape(3, 3), atol=1e-6)
    print(f"{OUTPUT.relative_to(ROOT)}: {len(paths)-1} link poses, {model.nu} joints, "
          f"{report['enabled_collision_count']} colliders, {report['total_mass_kg']:.6f} kg")


if __name__ == "__main__":
    export()
