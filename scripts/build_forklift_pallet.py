import omni.usd
import omni.graph.core as og
from pxr import Gf, Usd, UsdGeom, UsdPhysics
from isaacsim.storage.native import get_assets_root_path

# ---------- Parameter ----------
ROOT = get_assets_root_path()
ENV      = "/Isaac/Environments/Simple_Warehouse/warehouse.usd"
FORKLIFT = "/Isaac/Robots/IsaacSim/ForkliftB/forklift_b.usd"
PALLET   = "/Isaac/Props/Pallet/pallet.usd"
ROBOT    = "/World/Forklift/forklift_b"
G        = "/World/ForkliftControl"

PALLET_POS, PALLET_YAW = (2.5, 0, 0), 0.0   # nach Test anpassen
LIFT_LOWER, LIFT_UPPER = -0.10, 2.5          # m

# ---------- Szene ----------
ctx = omni.usd.get_context()
ctx.new_stage()
stage = ctx.get_stage()
UsdGeom.SetStageUpAxis(stage, UsdGeom.Tokens.z)
UsdGeom.SetStageMetersPerUnit(stage, 1.0)
UsdPhysics.Scene.Define(stage, "/World/PhysicsScene")

def place(parent, name, url, pos=(0, 0, 0), yaw=0.0):
    p = UsdGeom.Xform.Define(stage, parent)
    p.AddTranslateOp().Set(Gf.Vec3d(*pos))
    p.AddRotateZOp().Set(yaw)
    child = stage.DefinePrim(f"{parent}/{name}", "Xform")
    child.GetReferences().AddReference(ROOT + url)
    return child

place("/World/Env", "warehouse", ENV)
place("/World/Forklift", "forklift_b", FORKLIFT)
pallet = place("/World/Pallet", "pallet", PALLET, pos=PALLET_POS, yaw=PALLET_YAW)

# ---------- Palette: dynamisch, SDF-Kollision (Gabelöffnungen bleiben frei) ----------
UsdPhysics.RigidBodyAPI.Apply(pallet)
UsdPhysics.MassAPI.Apply(pallet).CreateMassAttr(25.0)
for prim in Usd.PrimRange(pallet):
    if prim.IsA(UsdGeom.Mesh):
        UsdPhysics.CollisionAPI.Apply(prim)
        UsdPhysics.MeshCollisionAPI.Apply(prim).CreateApproximationAttr("sdf")

# ---------- Hubgelenk: Grenzen erweitern, Antrieb versteifen ----------
lift = stage.GetPrimAtPath(f"{ROBOT}/lift_joint")
j = UsdPhysics.PrismaticJoint(lift)
j.GetLowerLimitAttr().Set(LIFT_LOWER)
j.GetUpperLimitAttr().Set(LIFT_UPPER)
drive = UsdPhysics.DriveAPI.Apply(lift, "linear")
drive.CreateStiffnessAttr(1e5)
drive.CreateDampingAttr(1e4)
drive.CreateMaxForceAttr(1e5)

# ---------- Steuerung (Action Graph) ----------
keys = og.Controller.Keys
og.Controller.edit(
    {"graph_path": G, "evaluator_name": "execution"},
    {
        keys.CREATE_NODES: [
            ("Tick", "omni.graph.action.OnPlaybackTick"),
            ("DriveCtrl", "isaacsim.core.nodes.IsaacArticulationController"),
            ("PosCtrl", "isaacsim.core.nodes.IsaacArticulationController"),
        ],
        keys.CONNECT: [
            ("Tick.outputs:tick", "DriveCtrl.inputs:execIn"),
            ("Tick.outputs:tick", "PosCtrl.inputs:execIn"),
        ],
        keys.SET_VALUES: [
            ("DriveCtrl.inputs:robotPath", ROBOT),
            ("DriveCtrl.inputs:jointNames", ["back_wheel_drive"]),
            ("DriveCtrl.inputs:velocityCommand", [0.0]),
            ("PosCtrl.inputs:robotPath", ROBOT),
            ("PosCtrl.inputs:jointNames", ["back_wheel_swivel", "lift_joint"]),
            ("PosCtrl.inputs:positionCommand", [0.0, 0.0]),
        ],
    },
)

def cmd(v=0.0, steer=0.0, lift=0.0):
    """v [rad/s Radgeschw.], steer [rad], lift [m]"""
    og.Controller.set(og.Controller.attribute(f"{G}/DriveCtrl.inputs:velocityCommand"), [v])
    og.Controller.set(og.Controller.attribute(f"{G}/PosCtrl.inputs:positionCommand"), [steer, lift])

print("Szene + Steuerung bereit. Play drücken, dann teleop_wasd.py ausführen.")