"""Selected V2 ST state simulations, not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "v2_Punch_SubDraggDirectRotation.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def execute(fragment, env):
    scope = {"ABS": abs, "TO_LREAL": float}
    fragment = re.sub(r";[ \t]+(?=[A-Za-z_]\w*\s*:=)", ";\n", fragment)
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def state(name, env):
    source = re.sub(r"\(\*.*?\*\)", "", SOURCE, flags=re.S)
    match = re.search(
        r"^\s*PunchRelocate_SH_SubDr_Rotation\." + name +
        r":\s*\n(.*?)(?=^\s*PunchRelocate_SH_SubDr_Rotation\.\w+:|^\s{4}ELSE\s*$)",
        source, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    execute(match.group(1), env)


def fixture():
    axes = {name: SimpleNamespace(ActualPos=100.0, TargetPos=100.0,
                                  AxisTravelRequestAbs=False, AxisAutoSetVelocity=0)
            for name in ("ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z", "ATC_W")}
    dr = [0] * 9
    dr[1], dr[2], dr[5], dr[8] = 100, 10, 20, 800
    z = [0] * 12
    z[1], z[2], z[8], z[11] = 100, 20, 800, 1100
    io = SimpleNamespace(Shuttle_Pin2_Outside=True, Shuttle_Pin2_Move_Outside_Valve=True,
                         Shuttle_Pin2_Inside=False, Shuttle_Pin2_Move_Inside_Valve=False,
                         Punch_Locked_on_Rotation_Arm=True,
                         Rotation_Arm_Punch_Lock_Valve=True,
                         Rotation_Arm_Punch_Unlock_Valve=False)
    return {"arAxes": axes, "EN_Axes": Names(), "Eps": 0.01,
            "PunchRelocate_SH_SubDr_Rotation": Names(),
            "PunchRelocate_RotArm_SubDr_Rotation": Names(),
            "Fmsc_PLC_IO": io, "Drawer": 2, "Retain_DRParameters": dr,
            "Retain_DXParameters": [0, 0, 0, 30, 40], "Retain_ZParameters": z,
            "pDrawerParam3": [0, 0, 33], "pDrawerParam5": [0, 0, 55],
            "pDrawerParam6": [0, 0, 66], "pDrawerParam9": [0, 0, 99],
            "DestinationZ": 500}


class RotationTests(unittest.TestCase):
    def test_drag_preposition_and_press_movement(self):
        env = fixture()
        axes = env["arAxes"]
        state("SH_D_WAIT_PIN2_OUTSIDE", env)
        self.assertEqual(env["SH_State"], "SH_D_DR_TO_DRAG_REQ")
        state(env["SH_State"], env)
        self.assertEqual(axes["ATC_DR"].TargetPos, 33)
        self.assertFalse(axes["ATC_Z"].AxisTravelRequestAbs)
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_D_DR_TO_DRAG_WAIT")
        axes["ATC_DR"].AxisTravelRequestAbs = False
        state(env["SH_State"], env)
        self.assertTrue(axes["ATC_DR"].AxisTravelRequestAbs)
        axes["ATC_DR"].ActualPos = 33
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_D_Z_TO_ARM_REQ")
        state("SH_D_TO_PICKUP_REQ", env)
        self.assertEqual((axes["ATC_DR"].TargetPos, axes["ATC_DX"].TargetPos), (33, 99))
        axes["ATC_DR"].AxisTravelRequestAbs = False
        state("SH_D_Z_DR_TO_PRESS_REQ", env)
        self.assertEqual(axes["ATC_DR"].TargetPos, 33)
        self.assertFalse(axes["ATC_DR"].AxisTravelRequestAbs)
        self.assertEqual(axes["ATC_Z"].TargetPos, 500)
        axes["ATC_Z"].ActualPos = 500
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_D_DR_PRESS_UP_REQ")
        state(env["SH_State"], env)
        self.assertEqual(axes["ATC_DR"].TargetPos, 66)

    def test_direct_unlock_insert_pin2_lock_pin1_order(self):
        env = fixture()
        io, dr = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_DR"]
        env["SH_State"] = "SH_X_DR_INSERT_TO_ARM_REQ"
        state(env["SH_State"], env)
        self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        self.assertFalse(dr.AxisTravelRequestAbs)
        self.assertEqual(env["SH_State"], "SH_X_DR_INSERT_TO_ARM_REQ")
        io.Punch_Locked_on_Rotation_Arm = False
        state(env["SH_State"], env)
        self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
        self.assertEqual(dr.TargetPos, 120)
        self.assertTrue(dr.AxisTravelRequestAbs)
        dr.ActualPos = 120
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_PIN2_INSIDE_CMD")
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        state(env["SH_State"], env)
        state(env["SH_State"], env)
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        io.Shuttle_Pin2_Inside = True
        state(env["SH_State"], env)
        self.assertFalse(io.Rotation_Arm_Punch_Unlock_Valve)
        self.assertTrue(io.Rotation_Arm_Punch_Lock_Valve)
        self.assertEqual(env["SH_State"], "SH_X_WAIT_PUNCH_LOCKED")
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_WAIT_PUNCH_LOCKED")
        io.Punch_Locked_on_Rotation_Arm = True
        state(env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_PIN1_INSIDE_CMD")

    def test_requested_position_targets(self):
        for name, axis, target in (
            ("SH_DX_TO_INSIDE_REQ", "ATC_DX", 30),
            ("SH_D_DX_TO_SAFE_REQ", "ATC_DX", 30),
            ("SH_X_DX_TO_INSIDE_REQ", "ATC_DX", 30),
            ("SH_X_DX_TO_ARM_ALIGN_REQ", "ATC_DX", 99),
            ("SH_X_TO_SAFE_REQ", "ATC_DX", 30),
            ("SH_X_TO_ARM_PICKUP_REQ", "ATC_DR", 55),
            ("SH_X_DX_TO_ARM_PICKUP_REQ", "ATC_DX", 99),
            ("SH_X_DX_TO_POSTROT_REQ", "ATC_DX", 30),
            ("SH_X_DX_TO_SAFE_REQ", "ATC_DX", 30),
        ):
            with self.subTest(state=name):
                env = fixture()
                state(name, env)
                self.assertEqual(env["arAxes"][axis].TargetPos, target)
                self.assertTrue(env["arAxes"][axis].AxisTravelRequestAbs)

    def test_stop_clears_axis_requests_and_preserves_state_reset(self):
        env = fixture()
        for axis in env["arAxes"].values():
            axis.AxisTravelRequestAbs = True
        env.update(Active=True, Done=True, Error=True)
        execute(SOURCE.split("IF Stop THEN", 1)[1].split("\nEND_IF;", 1)[0], env)
        self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))
        self.assertFalse(env["Active"])
        self.assertFalse(env["Done"])
        self.assertFalse(env["Error"])
        self.assertEqual(env["SH_State"], "SH_IDLE")

if __name__ == "__main__":
    unittest.main()
