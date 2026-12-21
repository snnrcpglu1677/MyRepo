"""Selected V23 clearance worker states; not PLC or machine validation."""

import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_v21_rotation_planner import Matrix, compile_st_subset

KEEP = (ROOT / "DRAFT_v4_Punch_Relocate_SubDraggKeep.txt").read_text()
ROT = (ROOT / "DRAFT_v3_Punch_SubDraggDirectRotation.txt").read_text()
MAIN = (ROOT / "DRAFT_v23_Punch_Relocate.txt").read_text()


class Names:
    def __getattr__(self, value):
        return value


def state(source, prefix, name, env):
    source = re.sub(r"\(\*.*?\*\)", "", source, flags=re.S)
    m = re.search(
        r"^\s*" + re.escape(prefix) + r"\." + name +
        r":\s*\n(.*?)(?=^\s*" + re.escape(prefix) + r"\.\w+:)",
        source, re.M | re.S,
    )
    if not m:
        raise ValueError(name)
    text = re.sub(r";[ \t]+(?=[A-Za-z_]\w*\s*:=)", ";\n", m.group(1))
    scope = {"ABS": abs, "TO_LREAL": float, "LREAL_TO_STRING": str}
    exec(compile_st_subset(text), scope)
    env.update(scope["preflight"](env))


class WorkerDraftTests(unittest.TestCase):
    def fixture(self):
        io = SimpleNamespace(Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False,
                             Press_Upper_ClampOn=True, Press_Lower_ClampOn=True,
                             Shuttle_Pin1_Outside=True, Shuttle_Pin2_Outside=True)
        axes = {name: SimpleNamespace(ActualPos=0, TargetPos=0, AxisTravelRequestAbs=False,
                                      AxisAutoSetVelocity=0)
                for name in ("ATC_DX", "ATC_DR", "ATC_Z", "ATC_W")}
        return {
            "Fmsc_PLC_IO": io, "arAxes": axes, "EN_Axes": Names(), "Eps": 0.01,
            "Punch_Relocate_SH_SubDrKeep_SubState": Names(),
            "PunchRelocate_SH_SubDr_Rotation": Names(),
            "PunchRelocate_SH_SubState": Names(),
            "Retain_ZParameters": [0, 100, 10] + [0] * 17,
            "Retain_DXParameters": [0, 0, 0, 30],
            "pDrawerParam7": [0] + [70] * 16,
            "pDrawerParam8": [0] + [80] * 16,
            "Drawer": 4, "IsDirect": True, "ClearanceShift": True, "Error": False,
            "ClampOff_Timer": SimpleNamespace(Q=True), "DestinationZ": 500,
            "InsertZ": 498, "Retain_DRParameters": [0, 100, 10, 0, 4, 5],
            "KeepPosEps": 0.01, "PlanOperationIndex": 1,
            "VOpInsertZ": [0, 498], "VOpZ": [0, 500], "Reset": False,
        }

    def test_direct_and_drag_clamp_and_alignment(self):
        for direct in (True, False):
            with self.subTest(direct=direct):
                env = self.fixture()
                env["IsDirect"] = direct
                io = env["Fmsc_PLC_IO"]
                state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", "SH_DX_TO_PICKPOS_REQ", env)
                self.assertEqual(env["arAxes"]["ATC_DX"].TargetPos, 80 if direct else 70)
                state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", "SH_PRESS_CLAMPS_OFF_CMD", env)
                self.assertFalse(io.Press_Upper_ClampOn)
                self.assertEqual(io.Press_Lower_ClampOn, direct)
                io.Press_Upper_Clamp_Ok = True
                env["SH_State"] = "SH_WAIT_PRESS_CLAMPS_OFF"
                state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", env["SH_State"], env)
                self.assertEqual(env["SH_State"], "SH_WAIT_PRESS_CLAMPS_OFF")
                io.Press_Upper_Clamp_Ok = False
                state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", env["SH_State"], env)
                self.assertEqual(env["SH_State"], "SH_PIN2_OUTSIDE_CMD")

    def test_arrival_updates_record_without_waiting_for_clamps(self):
        env = self.fixture()
        env.update(OldIndex=1, Slot=2, TargetProgramZ=395, Snapshot=[""] * 13,
                   PFields_Old=Matrix(15, 12), PunchUsed=Matrix(16, 15, False),
                   OldAssignedDrawer=[0] * 16, OldAssignedSlot=[0] * 16)
        for col, value in ((3, "punch"), (6, "400"), (7, "100"), (8, "0"), (10, "4"), (11, "2")):
            env["Snapshot"][col] = value
            env["PFields_Old"][1, col] = value
        env["PunchUsed"][4, 2] = True
        env["OldAssignedDrawer"][1], env["OldAssignedSlot"][1] = 4, 2
        env["arAxes"]["ATC_Z"].ActualPos = env["arAxes"]["ATC_Z"].TargetPos = 395
        state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", "SH_Z_DRAG_WAIT", env)
        self.assertEqual(env["PFields_Old"][1, 6], "395")
        self.assertEqual(env["SH_State"], "SH_PIN2_INSIDE_CMD")

    def test_arrival_inventory_mismatch_does_not_advance(self):
        env = self.fixture()
        env.update(OldIndex=1, Slot=2, TargetProgramZ=395, Snapshot=[""] * 13,
                   PFields_Old=Matrix(15, 12), PunchUsed=Matrix(16, 15, False),
                   OldAssignedDrawer=[0] * 16, OldAssignedSlot=[0] * 16,
                   SH_State="SH_Z_DRAG_WAIT")
        env["PFields_Old"][1, 3] = "changed"
        env["arAxes"]["ATC_Z"].ActualPos = env["arAxes"]["ATC_Z"].TargetPos = 395
        state(KEEP, "Punch_Relocate_SH_SubDrKeep_SubState", "SH_Z_DRAG_WAIT", env)
        self.assertTrue(env["Error"])
        self.assertEqual(env["SH_State"], "SH_Z_DRAG_WAIT")

    def test_relocate_final_slide_requires_clamp_and_pin_feedback(self):
        env = self.fixture()
        io, z = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_Z"]
        io.Press_Upper_Clamp_Ok = True
        state(MAIN, "PunchRelocate_SH_SubState", "PRSH_FINAL_SLIDE_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        io.Press_Upper_Clamp_Ok = False
        env["Reset"] = True
        state(MAIN, "PunchRelocate_SH_SubState", "PRSH_FINAL_SLIDE_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        env["Reset"] = False
        state(MAIN, "PunchRelocate_SH_SubState", "PRSH_FINAL_SLIDE_REQ", env)
        self.assertEqual((z.TargetPos, z.AxisAutoSetVelocity), (500, 10))

    def test_rotation_direct_slide_requires_both_clamps_and_pins(self):
        env = self.fixture()
        io, z = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_Z"]
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", "SH_X_TO_PRESS_REQ", env)
        self.assertEqual(z.TargetPos, 498)
        z.AxisTravelRequestAbs = False
        io.Press_Lower_Clamp_Ok = True
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", "SH_X_FINAL_SLIDE_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        io.Press_Lower_Clamp_Ok = False
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", "SH_X_FINAL_SLIDE_REQ", env)
        self.assertEqual((z.TargetPos, z.AxisAutoSetVelocity), (500, 10))

    def test_rotation_clamps_must_be_released_before_insertion(self):
        env = self.fixture()
        env["SH_State"] = "SH_X_WAIT_CLAMPS_OFF2"
        env["Fmsc_PLC_IO"].Press_Lower_Clamp_Ok = True
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_WAIT_CLAMPS_OFF2")
        env["Fmsc_PLC_IO"].Press_Lower_Clamp_Ok = False
        env["ClampOff_Timer"].Q = False
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_WAIT_CLAMPS_OFF2")
        env["ClampOff_Timer"].Q = True
        state(ROT, "PunchRelocate_SH_SubDr_Rotation", env["SH_State"], env)
        self.assertEqual(env["SH_State"], "SH_X_DR_INSERT_TO_PRESS_REQ")


if __name__ == "__main__":
    unittest.main()
