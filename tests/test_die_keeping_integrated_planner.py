"""Tests for planner and dispatch logic embedded in the Die_Keeping FB."""
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).parent
TEST_HELPERS = ROOT / "MyRepo" / "tests"
if not TEST_HELPERS.exists():
    TEST_HELPERS = ROOT
sys.path.insert(0, str(TEST_HELPERS))
from test_v21_rotation_planner import Matrix, compile_st_subset

if (ROOT.parent / "v3_Die_Keeping.txt").exists():
    SOURCE_PATH = ROOT.parent / "v3_Die_Keeping.txt"
elif (ROOT / "MyRepo" / "v3_Die_Keeping.txt").exists():
    SOURCE_PATH = ROOT / "MyRepo" / "v3_Die_Keeping.txt"
else:
    SOURCE_PATH = ROOT / "DRAFT_Die_Keeping_V3.txt"
SOURCE = SOURCE_PATH.read_text()
HANDLER = SOURCE.split("(* KEEP PLAN HANDLER BEGIN *)", 1)[1].split(
    "(* KEEP PLAN HANDLER END *)", 1
)[0]
HANDLER = re.sub(r"\(\*.*?\*\)", "", HANDLER, flags=re.S)
scope = {
    "ABS": abs,
    "MIN": min,
    "MAX": max,
    "REAL_TO_LREAL": float,
    "TO_LREAL": float,
    "STRING_TO_LREAL": float,
    "STRING_TO_INT": int,
    "INT_TO_LREAL": float,
    "LREAL_TO_STRING": str,
    "INT_TO_STRING": str,
}
exec(compile_st_subset(HANDLER), scope)

FINALIZE = re.search(
    r"Shuttle_States\.S_KEEP_FINALIZE_INSERT:\s*(.*?)"
    r"(?=\n\s*Shuttle_States\.S_KEEP_EXECUTE_DIRECT_SLIDE:)",
    SOURCE,
    re.S,
).group(1)
FINALIZE = re.sub(r"\(\*.*?\*\)", "", FINALIZE, flags=re.S)
FINALIZE = FINALIZE.replace(
    "Shuttle_States.S_KEEP_ERROR", "'S_KEEP_ERROR'"
).replace(
    "Shuttle_States.S_KEEP_EXECUTE_PICK_PLACE", "'S_KEEP_EXECUTE_PICK_PLACE'"
).replace(
    "Shuttle_States.S_KEEP_EXECUTE_BUFFER_MOVE", "'S_KEEP_EXECUTE_BUFFER_MOVE'"
).replace(
    "DKeep_SH_SubState.DKSH_PNP_SET_DR_NORMAL", "'DKSH_PNP_SET_DR_NORMAL'"
).replace(
    "DKeep_SH_SubState.DKSH_BUF_SET_DR_NORMAL", "'DKSH_BUF_SET_DR_NORMAL'"
)
finalize_scope = {"ABS": abs}
exec(compile_st_subset(FINALIZE), finalize_scope)


class Names:
    def __getattr__(self, value):
        return value


def fixture(upper=1000, lower=0):
    old, wanted, keep_old, keep_new = (Matrix(15, 12) for _ in range(4))
    used = Matrix(20, 15, False)
    for row, name, center, drawer in ((1, "A", "300", "1"), (2, "B", "500", "2")):
        for col, value in ((3, name), (6, center), (7, "100"),
                           (10, drawer), (11, "1"), (12, str(row))):
            old[row, col] = value
            keep_old[row, col] = value
        used[int(drawer), 1] = True
    for keep, new_row, name, center in ((1, 2, "A", "500"), (2, 1, "B", "300")):
        for col, value in ((3, name), (6, center), (7, "100"), (12, str(new_row))):
            keep_new[keep, col] = value
            wanted[new_row, col] = value
    z = [0] * 20
    z[9], z[18], z[19] = lower, upper, 10
    env = {
        "initiated": True,
        "Local_Shuttle_State": "S_KEEP_PLAN_CYCLE",
        "Shuttle_States": Names(),
        "DKeep_SH_SubState": Names(),
        "DKeep_SH_SubStates": "DKSH_ANALYZE_INIT",
        "KeepStartCmd": True,
        "lastStartCmd": True,
        "KeepError": False,
        "KeepBusy": True,
        "KeepDone": False,
        "KeepStartAck": True,
        "PlanState": 0,
        "SearchState": 0,
        "SearchDepth": 1,
        "ActionCount": 0,
        "ActionIndex": 1,
        "ActionPhase": 0,
        "ShiftCursor": 0,
        "PlanScanCount": 0,
        "FrameNext": [0] * 32,
        "FrameKind": [0] * 32,
        "FrameTool": [0] * 32,
        "FrameShiftCount": [0] * 32,
        "FrameShiftDirection": [0] * 32,
        "FrameShiftRow": Matrix(31, 15, 0),
        "FrameTarget": [0.0] * 32,
        "FrameInsert": [0.0] * 32,
        "FrameCenter": Matrix(31, 15, 0.0),
        "FrameBuffered": Matrix(31, 15, False),
        "ValidSide": [False] * 3,
        "CountSide": [0] * 3,
        "Chain": Matrix(2, 15, 0),
        "ShiftRow": [0] * 16,
        "TempLeft": [0.0] * 16,
        "TempRight": [0.0] * 16,
        "Present": [False] * 16,
        "HasTarget": [False] * 16,
        "FinalTaken": [False] * 16,
        "FinalRow": [0] * 16,
        "KeepRow": [0] * 16,
        "Drawer": [0] * 16,
        "Slot": [0] * 16,
        "WorkCenter": [0.0] * 16,
        "Width": [0.0] * 16,
        "FinalCenter": [0.0] * 16,
        "Center": [0.0] * 16,
        "FinalPhysical": Matrix(15, 12),
        "FinalRowTaken": [False] * 16,
        "KeepOldIndex": [0] * 16,
        "KeepNewIndex": [0] * 16,
        "KeepCurrentZ": [0.0] * 16,
        "KeepNewZ": [0.0] * 16,
        "PhysicalSnapshot": Matrix(15, 12),
        "ProgramSnapshot": Matrix(15, 12),
        "KeepOldSnapshot": Matrix(15, 12),
        "KeepNewSnapshot": Matrix(15, 12),
        "SnapshotDrawer5": [0.0] * 21,
        "SnapshotDrawer7": [0.0] * 21,
        "DFields_Old": old,
        "DFields": wanted,
        "Retain_KeepDieList": keep_old,
        "Retain_KeepDieListNew": keep_new,
        "DieUsed": used,
        "Retain_ZParameters": z,
        "Retain_DXParameters": [0, 0, 0, 0, 0],
        "Retain_DRParameters": [0, 100, 10, 0, 0, 0, 10],
        "Retain_GeneralParameters": [0, 1, 1, 1, 1],
        "DDrawerParam5": [0] + [10] * 20,
        "DDrawerParam7": [0] + [20] * 20,
        "KeepPosEps": 0.01,
        "EN_Axes": Names(),
        "arAxes": {
            "ATC_DX": SimpleNamespace(AxisTravelRequestAbs=False, AxisAutoSetVelocity=0),
            "ATC_DR": SimpleNamespace(AxisTravelRequestAbs=False, AxisAutoSetVelocity=0),
            "ATC_Z": SimpleNamespace(AxisTravelRequestAbs=False, AxisAutoSetVelocity=0),
        },
    }
    return env


def scan(env):
    env.update(scope["preflight"](env))


def run_search(env, limit=50000):
    for _ in range(limit):
        scan(env)
        if env["SearchState"] in (2, 3) or env["KeepError"]:
            return
    raise AssertionError(f"whole-cycle search did not finish in {limit} scans")


def dispatch_operations(env, limit=200):
    result = []
    kinds = {1: "DIRECT_SLIDE", 2: "PICK_PLACE", 3: "BUFFER", 4: "OPEN", 5: "RESTORE"}
    for _ in range(limit):
        scan(env)
        if env["Local_Shuttle_State"] == "S_KEEP_DONE":
            return result
        if env["Local_Shuttle_State"] == "S_KEEP_ERROR":
            raise AssertionError(env.get("PlanErrorText"))
        if env["Local_Shuttle_State"] == "S_KEEP_PLAN_CYCLE":
            continue
        result.append((kinds[env["OpKind"]], env["OpTool"], env["OpTargetZ"],
                       env["OpInsertZ"] if env["OpKind"] in (2, 3) else None))
        row = env["CurrentPhysicalRow"]
        target = env["OpTargetZ"]
        env["DFields_Old"][row, 6] = str(target - env["ZOffset"])
        env["PhysicalSnapshot"][row, 6] = env["DFields_Old"][row, 6]
        env["WorkCenter"][row] = target
        if env["ActionPhase"] == 0:
            env["ShiftCursor"] -= 1
            if env["ShiftCursor"] == 0:
                env["ActionPhase"] = 1
        elif env["ActionPhase"] == 1:
            env["ActionPhase"] = 2
            env["ShiftCursor"] = 1
        else:
            env["ShiftCursor"] += 1
            if env["ShiftCursor"] > env["ShiftCount"]:
                env["ActionIndex"] += 1
                env["ActionPhase"] = 0
                env["ShiftCursor"] = 0
        env["SelectedWasBufferMove"] = False
        env["SelectedWasDirectSlide"] = False
        env["SelectedWasPickPlace"] = False
        env["Local_Shuttle_State"] = "S_KEEP_PLAN_CYCLE"
    raise AssertionError(f"operation dispatcher did not finish in {limit} operations")


class IntegratedKeepingPlannerTests(unittest.TestCase):
    def test_motion_state_machine_st_subset_parses(self):
        body = SOURCE.split("*)\nIF initiated THEN", 1)[1].split(
            "(* Edge memory update", 1
        )[0]
        body = "IF initiated THEN" + body
        body = re.sub(r"\(\*.*?\*\)|//[^\n]*", "", body, flags=re.S)
        body = re.sub(r"^\s*;\s*$", "KeepBusy := KeepBusy;", body, flags=re.M)
        enum_names = sorted(set(re.findall(
            r"(?:Shuttle_States|DKeep_SH_SubState)\.\w+", body
        )))
        for value, name in enumerate(enum_names, 1):
            body = body.replace(name, str(value))
        compile(compile_st_subset(body), "die_keeping_main", "exec")

    def test_insert_offset_slides_to_nominal_target_before_regripping(self):
        axis = SimpleNamespace(ActualPos=708, TargetPos=710,
                               AxisTravelRequestAbs=False, AxisAutoSetVelocity=90)
        io = SimpleNamespace(Shuttle_Pin1_Outside=True, Shuttle_Pin2_Outside=True,
                             Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False)
        env = {
            "FinalizeStage": 0, "Fmsc_PLC_IO": io, "arAxes": {"ATC_Z": axis},
            "EN_Axes": Names(), "OpTargetZ": 700, "KeepPosEps": 0.01,
            "Retain_ZParameters": [0, 100, 50], "SH_Z_MoveRequested": False,
            "SH_Z_Done": False, "SelectedWasPickPlace": True,
            "DKeep_SH_SubState": Names(), "Local_Shuttle_State": "S_KEEP_FINALIZE_INSERT",
        }
        env.update(finalize_scope["preflight"](env))
        self.assertEqual(env["FinalizeStage"], 1)
        self.assertEqual(axis.TargetPos, 700)
        self.assertTrue(axis.AxisTravelRequestAbs)
        self.assertEqual(axis.AxisAutoSetVelocity, 50)

    def test_insert_final_slide_feedback_loss_cuts_request(self):
        axis = SimpleNamespace(ActualPos=708, TargetPos=700,
                               AxisTravelRequestAbs=True, AxisAutoSetVelocity=50)
        io = SimpleNamespace(Shuttle_Pin1_Outside=True, Shuttle_Pin2_Outside=False,
                             Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False)
        env = {
            "FinalizeStage": 1, "Fmsc_PLC_IO": io, "arAxes": {"ATC_Z": axis},
            "EN_Axes": Names(), "OpTargetZ": 700, "KeepPosEps": 0.01,
            "Retain_ZParameters": [0, 100, 50], "SH_Z_MoveRequested": True,
            "SH_Z_Done": False, "SelectedWasPickPlace": True, "KeepError": False,
            "PlanErrorText": "", "DKeep_SH_SubState": Names(),
            "Local_Shuttle_State": "S_KEEP_FINALIZE_INSERT",
        }
        env.update(finalize_scope["preflight"](env))
        self.assertTrue(env["KeepError"])
        self.assertFalse(axis.AxisTravelRequestAbs)
        self.assertFalse(env["SH_Z_MoveRequested"])

    def test_plan_is_complete_before_first_operation_and_matches_reference(self):
        env = fixture()
        run_search(env)
        self.assertEqual(env["PlanState"], 2)
        self.assertEqual(env["Local_Shuttle_State"], "S_KEEP_PLAN_CYCLE")
        self.assertEqual(env["ActionCount"], env["SearchDepth"] - 1)
        self.assertIsNone(env.get("OpKind", 0) or None)
        actual = dispatch_operations(env)
        self.assertEqual(actual, [
            ("BUFFER", 1, 710.0, 710.0),
            ("DIRECT_SLIDE", 2, 310.0, None),
            ("DIRECT_SLIDE", 1, 510.0, None),
        ])
        self.assertEqual(env["DFields_Old"][1, 3], "B")
        self.assertEqual(env["DFields_Old"][2, 3], "A")

    def test_infeasible_exchange_errors_without_dispatching_motion(self):
        env = fixture(upper=560, lower=250)
        run_search(env)
        self.assertTrue(env["KeepError"])
        self.assertEqual(env["SearchState"], 3)
        self.assertNotEqual(env["Local_Shuttle_State"], "S_KEEP_PREPARE_PINS_AND_SAFE")
        self.assertEqual(env["DFields_Old"][1, 3], "A")
        self.assertEqual(env["DFields_Old"][2, 3], "B")

    def test_corrupt_action_kind_errors_before_dispatch(self):
        env = fixture()
        run_search(env)
        env["FrameKind"][1] = 99
        scan(env)
        self.assertTrue(env["KeepError"])
        self.assertFalse(env["arAxes"]["ATC_DX"].AxisTravelRequestAbs)
        self.assertFalse(env["arAxes"]["ATC_DR"].AxisTravelRequestAbs)
        self.assertFalse(env["arAxes"]["ATC_Z"].AxisTravelRequestAbs)

    def test_external_inventory_change_invalidates_plan_before_next_action(self):
        env = fixture()
        run_search(env)
        env["DFields_Old"][2, 3] = "changed"
        scan(env)
        self.assertTrue(env["KeepError"])
        self.assertEqual(env["Local_Shuttle_State"], "S_KEEP_ERROR")


if __name__ == "__main__":
    unittest.main()
