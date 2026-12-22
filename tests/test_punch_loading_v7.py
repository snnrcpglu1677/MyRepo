"""Execute selected V7 ST states; this is not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset
from trace_fixture import ensure_trace


SOURCE = (Path(__file__).resolve().parents[1] / "v9_Punch_Loading.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def state(name, env, group="PLoad_SH_SubState"):
    ensure_trace(env)
    match = re.search(
        r"^\s*" + group + r"\." + name
        + r":\s*\n(.*?)(?=^\s*" + group + r"\.\w+:|^\s{6}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    scope = {"ABS": abs, "TO_LREAL": float, "TO_INT": int,
             "STRING_TO_INT": int, "INT_TO_STRING": str, "STRING_TO_LREAL": float,
             "REAL_TO_LREAL": float}
    fragment = match.group(1).replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def fixture(rotation):
    axes = {name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                                  AxisTravelRequestAbs=False,
                                  AxisAutoSetVelocity=0.0)
            for name in ("ATC_R", "ATC_X", "ATC_DR", "ATC_DX", "ATC_Z", "ATC_W")}
    axes["ATC_W"].ActualPos = 180.0
    load = Matrix(15, 12)
    atc = Matrix(15, 5)
    offsets = Matrix(16, 5, 0.0)
    load[1, 2], load[1, 3], load[1, 8] = "0", "punch", rotation
    load[1, 6], load[1, 7], load[1, 10], load[1, 11], load[1, 12] = "500", "100", "4", "1", "1"
    atc[1, 2], atc[1, 3] = "4", "1"
    target, old = Matrix(15, 12), Matrix(15, 12)
    target[1, 3], target[1, 6], target[1, 7], target[1, 8] = "punch", "500", "100", rotation
    return {"arAxes": axes, "EN_Axes": Names(), "PLoad_SH_SubState": Names(),
            "PLoad_WH_SubState": Names(), "PLoad_RotArm_SubState": Names(),
            "Shuttle_States": Names(), "WareHouse_States": Names(),
            "RotationArm_States": Names(), "Reset": False, "WH_Eps": 0.01,
            "Retain_DRParameters": [0, 100, 10, 0, 0, 20],
            "Retain_DXParameters": [0, 0, 0, 3],
            "Retain_ZParameters": [0] * 19 + [10],
            "Retain_LoadPunchList": load, "Retain_ATCLoadPunchList": atc,
            "PFields": target, "PFields_Old": old,
            "PunchHoleOffset": offsets, "PunchUsed": Matrix(16, 5, False),
            "Current_PunchIndex": 1, "RotArm_ReadyForLoad": True,
            "ClearanceTargetDrawer": 4, "ClearanceTargetSlot": 1,
            "ClearanceTargetRow": 1, "ClearanceTargetName": "punch",
            "ClearanceTargetProgramZ": "500", "ClearanceTargetWidthText": "100",
            "ClearanceFinalZ": 510, "ClearanceInsertZ": 510, "ClearanceInsertOffset": 0,
            "ClearancePlanReady": True, "ClearanceLower": 0, "ClearanceUpper": 0,
            "ClearanceUsedAtPlan": [False] * 16, "ClearanceShiftCount": 0,
            "ClearanceRestoreDone": True,
            "Local_RotArm_State": "L_RotArm_Ready_For_Load",
            "PhysicalRotation": "", "RotationCycleRequested": False,
            "RotationRecordError": False, "PunchRecordCommitted": False, "LoadedPunchCount": 1,
            "DirectPending": [False, True] + [False] * 14,
            "Current_Punch_Count": 0, "LoadError": False, "LoadDone": False,
            "Fmsc_PLC_IO": SimpleNamespace(Rotation_Arm_Punch_Lock_Valve=False,
                                            Rotation_Arm_Punch_Unlock_Valve=False,
                                            Punch_Locked_on_Rotation_Arm=False,
                                            Rotation_Arm_Locked_CH2=True,
                                            Rotation_Arm_Locked_CH3=True)}


class DirectLoadingTests(unittest.TestCase):
    def test_insert_requests_wait_for_arm_punch_unlock(self):
        for prefix in ("PLD_L13_DR_INSERT_TO_ROT", "PLD_L17_DR_INSERT_TO_PRESS"):
            with self.subTest(prefix=prefix):
                env = fixture("1")
                env["ClampOff_Timer"] = SimpleNamespace(IN_=True)
                env["PLoad_SH_SubStates"] = prefix + "_REQ"
                io = env["Fmsc_PLC_IO"]
                io.Rotation_Arm_Punch_Lock_Valve = True
                io.Punch_Locked_on_Rotation_Arm = True
                dr = env["arAxes"]["ATC_DR"]
                dr.ActualPos, dr.TargetPos = 100, 33
                state(prefix + "_REQ", env)
                self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
                self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
                self.assertFalse(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.TargetPos, 33)
                self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_REQ")
                io.Punch_Locked_on_Rotation_Arm = False
                state(prefix + "_REQ", env)
                self.assertTrue(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.TargetPos, 120)
                self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_WAIT")

    def test_unrotated_punch_exits_drawer_then_dx_then_z(self):
        env = fixture("0")
        dr, dx, z = (env["arAxes"][name] for name in ("ATC_DR", "ATC_DX", "ATC_Z"))
        dr.ActualPos, dx.ActualPos = 100, 30
        state("PLD_L11_DR_PICK_FROM_WH_REQ", env)
        self.assertEqual(dr.TargetPos, 80)
        dr.ActualPos = 80
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L11_DONE")
        state("PLD_L12_INIT", env)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(dx.TargetPos, 3)
        dx.ActualPos = 3
        state(env["PLoad_SH_SubStates"], env)
        env.update(SH_Z_Done=True, SH_DR_Done=True)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ")
        self.assertFalse(env["SH_Z_Done"])
        self.assertFalse(env["SH_DR_Done"])
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(z.TargetPos, 510)
        self.assertTrue(z.AxisTravelRequestAbs)
        self.assertEqual(dr.TargetPos, 80)

    def test_rotation_path_still_extracts_from_arm_after_l15(self):
        env = fixture("1")
        state("PLD_L10_DONE", env)
        self.assertEqual(env["PhysicalRotation"], "0")
        state("PLD_L12_DONE", env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L13_INIT")
        state("PLD_L15_DONE", env)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_DR_PICK_FROM_ROTARM_REQ")
        dr = env["arAxes"]["ATC_DR"]
        dr.ActualPos = 100
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(dr.TargetPos, 80)
        dr.ActualPos = 80
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_DX_TO_SAFE_REQ")

    def test_rotation_decision_is_made_for_each_punch(self):
        env = fixture("1")
        for rotation, expected in (
            ("1", "PLD_L13_INIT"),
            ("0", "PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ"),
            ("1", "PLD_L13_INIT"),
        ):
            env["Retain_LoadPunchList"][1, 8] = rotation
            state("PLD_L10_DONE", env)
            state("PLD_L12_DONE", env)
            self.assertEqual(env["PLoad_SH_SubStates"], expected)

    def test_rotation_tracking_requires_w_and_both_locks(self):
        for missing in ("arm2", "arm3", "punch", "position", "requested", "initial"):
            with self.subTest(missing=missing):
                env = fixture("1")
                state("PLD_L10_DONE", env)
                io = env["Fmsc_PLC_IO"]
                io.Rotation_Arm_Locked_CH2 = missing != "arm2"
                io.Rotation_Arm_Locked_CH3 = missing != "arm3"
                io.Punch_Locked_on_Rotation_Arm = missing != "punch"
                env["arAxes"]["ATC_W"].ActualPos = 1 if missing == "position" else 0
                env["RotationCycleRequested"] = missing != "requested"
                if missing == "initial":
                    env["PhysicalRotation"] = ""
                env["RotArm_RotationDone"] = False
                env["PLoad_RotArm_SubStates"] = "ROT_L_INT_WAIT_ARM_LOCKED"
                state("ROT_L_INT_WAIT_ARM_LOCKED", env, "PLoad_RotArm_SubState")
                self.assertFalse(env["RotArm_RotationDone"])
                self.assertEqual(env["PhysicalRotation"], "" if missing == "initial" else "0")
                self.assertEqual(env["PLoad_RotArm_SubStates"], "ROT_L_INT_WAIT_ARM_LOCKED")

        env = fixture("1")
        state("PLD_L10_DONE", env)
        io = env["Fmsc_PLC_IO"]
        io.Rotation_Arm_Locked_CH2 = io.Rotation_Arm_Locked_CH3 = True
        io.Punch_Locked_on_Rotation_Arm = True
        env["arAxes"]["ATC_W"].ActualPos = 0
        state("ROT_L_INT_WAIT_ARM_LOCKED", env, "PLoad_RotArm_SubState")
        self.assertEqual(env["PhysicalRotation"], "1")
        self.assertTrue(env["RotArm_RotationDone"])
        self.assertEqual(env["PLoad_RotArm_SubStates"], "ROT_L_INT_WAIT_SHUTTLE_PICKBACK")

    def test_commit_uses_tracked_direction_for_rotated_and_unrotated_punches(self):
        for rotation in ("0", "1"):
            with self.subTest(rotation=rotation):
                env = fixture(rotation)
                state("PLD_L10_DONE", env)
                if rotation == "1":
                    io = env["Fmsc_PLC_IO"]
                    io.Rotation_Arm_Locked_CH2 = io.Rotation_Arm_Locked_CH3 = True
                    io.Punch_Locked_on_Rotation_Arm = True
                    env["arAxes"]["ATC_W"].ActualPos = 0
                    state("ROT_L_INT_WAIT_ARM_LOCKED", env, "PLoad_RotArm_SubState")
                    env["arAxes"]["ATC_W"].ActualPos = 180
                state("PLD_L17_DONE", env)
                self.assertEqual(env["PFields_Old"][1, 8], rotation)
                self.assertEqual(env["PFields_Old"][1, 10], "4")
                self.assertEqual(env["Current_Punch_Count"], 1)
                self.assertTrue(env["LoadDone"])

    def test_last_punch_commits_once_and_waits_for_confirmed_arm_home(self):
        for missing in ("ready", "state", "position", "motion", "arm2", "arm3"):
            with self.subTest(missing=missing):
                env = fixture("0")
                state("PLD_L10_DONE", env)
                env["PLoad_SH_SubStates"] = "PLD_L17_DONE"
                io = env["Fmsc_PLC_IO"]
                if missing == "ready":
                    env["RotArm_ReadyForLoad"] = False
                elif missing == "state":
                    env["Local_RotArm_State"] = "L_RotArm_Rotation_Interrupt_Active"
                elif missing == "position":
                    env["arAxes"]["ATC_W"].ActualPos = 179.9
                elif missing == "motion":
                    env["arAxes"]["ATC_W"].AxisTravelRequestAbs = True
                elif missing == "arm2":
                    io.Rotation_Arm_Locked_CH2 = False
                else:
                    io.Rotation_Arm_Locked_CH3 = False
                for _ in range(3):
                    state("PLD_L17_DONE", env)
                    self.assertFalse(env["LoadDone"])
                    self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L17_DONE")
                    self.assertEqual(env["Current_PunchIndex"], 1)
                    self.assertEqual(env["Current_Punch_Count"], 1)
                    self.assertEqual(env["PFields_Old"][1, 8], "0")
                env["RotArm_ReadyForLoad"] = True
                env["Local_RotArm_State"] = "L_RotArm_Ready_For_Load"
                env["arAxes"]["ATC_W"].ActualPos = 180
                env["arAxes"]["ATC_W"].AxisTravelRequestAbs = False
                io.Rotation_Arm_Locked_CH2 = io.Rotation_Arm_Locked_CH3 = True
                state("PLD_L17_DONE", env)
                self.assertTrue(env["LoadDone"])
                self.assertEqual(env["Current_Punch_Count"], 1)
                self.assertEqual(env["Current_PunchIndex"], 0)
                self.assertEqual(env["Local_RotArm_State"], 0)

    def test_next_selection_waits_for_arm_home(self):
        env = fixture("0")
        state("PLD_L10_DONE", env)
        env["LoadedPunchCount"] = 2
        env["Retain_LoadPunchList"][2, 2] = "0"
        env["DirectPending"][2] = True
        env["RotArm_ReadyForLoad"] = False
        env["Local_RotArm_State"] = "L_RotArm_Rotation_Interrupt_Active"
        state("PLD_L17_DONE", env)
        self.assertEqual(env["Current_PunchIndex"], 1)
        self.assertFalse(env["DirectSelectPending"])
        self.assertEqual(env["Current_Punch_Count"], 1)
        self.assertFalse(env["LoadDone"])
        self.assertEqual(env["Local_RotArm_State"], "L_RotArm_Rotation_Interrupt_Active")
        env["RotArm_ReadyForLoad"] = True
        env["Local_RotArm_State"] = "L_RotArm_Ready_For_Load"
        state("PLD_L17_DONE", env)
        self.assertEqual(env["Current_PunchIndex"], 0)
        self.assertTrue(env["DirectSelectPending"])

    def test_next_punch_resets_record_latch_before_final_wait(self):
        env = fixture("0")
        state("PLD_L10_DONE", env)
        env["LoadedPunchCount"] = 2
        env["Retain_LoadPunchList"][2, 2] = "0"
        env["DirectPending"][2] = True
        env["Retain_LoadPunchList"][2, 8] = "0"
        env["Retain_LoadPunchList"][2, 12] = "2"
        env["Retain_ATCLoadPunchList"][2, 2] = "4"
        env["Retain_ATCLoadPunchList"][2, 3] = "2"
        env["PFields"][2, 8] = "0"
        env["RotArm_ReadyForLoad"] = False
        state("PLD_L17_DONE", env)
        self.assertTrue(env["PunchRecordCommitted"])
        env["RotArm_ReadyForLoad"] = True
        state("PLD_L17_DONE", env)
        self.assertTrue(env["DirectSelectPending"])
        # This test exercises the commit latch; selection is tested with valid
        # geometry in the V8 source-subset tests.
        env["Current_PunchIndex"] = 2
        fragment = "IF (Current_PunchIndex <> 0) AND" + SOURCE.split(
            "IF (Current_PunchIndex <> 0) AND", 1)[1].split(
                "(* ============================================================ *)", 1)[0]
        fragment = re.sub(r"\bEND_IF\s*$", "END_IF;", fragment)
        scope = {}
        exec(compile_st_subset(fragment), scope)
        env.update(scope["preflight"](env))
        self.assertFalse(env["PunchRecordCommitted"])
        for col in (3, 6, 7):
            env["Retain_LoadPunchList"][2, col] = env["Retain_LoadPunchList"][1, col]
            env["PFields"][2, col] = env["PFields"][1, col]
        env["ClearanceTargetRow"], env["ClearanceTargetSlot"] = 2, 2
        env["RotArm_ReadyForLoad"] = False
        state("PLD_L10_DONE", env)
        state("PLD_L17_DONE", env)
        self.assertEqual(env["Current_Punch_Count"], 2)
        self.assertEqual(env["PFields_Old"][2, 8], "0")
        self.assertFalse(env["LoadDone"])
        env["RotArm_ReadyForLoad"] = True
        state("PLD_L17_DONE", env)
        self.assertTrue(env["LoadDone"])
        self.assertEqual(env["Current_Punch_Count"], 2)

    def test_last_punch_waits_through_arm_return_and_lock(self):
        env = fixture("1")
        state("PLD_L10_DONE", env)
        env["PhysicalRotation"] = "1"
        env["RotArm_ReadyForLoad"] = False
        env["Local_RotArm_State"] = "L_RotArm_Rotation_Interrupt_Active"
        env["PLoad_SH_SubStates"] = "PLD_L17_DONE"
        w = env["arAxes"]["ATC_W"]
        w.TargetPos, w.ActualPos, w.AxisTravelRequestAbs = 180, 90, True
        io = env["Fmsc_PLC_IO"]
        io.Rotation_Arm_Locked_CH2 = io.Rotation_Arm_Locked_CH3 = False
        state("PLD_L17_DONE", env)
        state("ROT_L_INT_RETURN_W_TO_180_WAIT", env, "PLoad_RotArm_SubState")
        self.assertFalse(env["LoadDone"])
        w.ActualPos = 180
        state("ROT_L_INT_RETURN_W_TO_180_WAIT", env, "PLoad_RotArm_SubState")
        state(env["PLoad_RotArm_SubStates"], env, "PLoad_RotArm_SubState")
        state(env["PLoad_RotArm_SubStates"], env, "PLoad_RotArm_SubState")
        state("PLD_L17_DONE", env)
        self.assertFalse(env["LoadDone"])
        io.Rotation_Arm_Locked_CH2 = io.Rotation_Arm_Locked_CH3 = True
        state(env["PLoad_RotArm_SubStates"], env, "PLoad_RotArm_SubState")
        state(env["PLoad_RotArm_SubStates"], env, "PLoad_RotArm_SubState")
        state("PLD_L17_DONE", env)
        self.assertTrue(env["LoadDone"])
        self.assertEqual(env["Current_Punch_Count"], 1)

    def test_commit_rejects_mismatch_and_invalid_rows_without_advancing(self):
        for case in ("missing_rotation", "changed_target", "changed_list", "empty",
                     "invalid_row", "malformed_row"):
            with self.subTest(case=case):
                env = fixture("1")
                state("PLD_L10_DONE", env)
                if case != "missing_rotation":
                    env["PhysicalRotation"] = "1"
                if case == "changed_target":
                    env["PFields"][1, 8] = "0"
                elif case == "changed_list":
                    env["Retain_LoadPunchList"][1, 8] = "0"
                elif case == "empty":
                    env["PhysicalRotation"] = ""
                    env["PFields"][1, 8] = ""
                    env["Retain_LoadPunchList"][1, 8] = ""
                elif case == "invalid_row":
                    env["Retain_LoadPunchList"][1, 12] = "16"
                elif case == "malformed_row":
                    env["Retain_LoadPunchList"][1, 12] = "01"
                env["PFields_Old"][1, 8] = "untouched"
                for axis in env["arAxes"].values():
                    axis.AxisTravelRequestAbs = True
                state("PLD_L17_DONE", env)
                self.assertTrue(env["RotationRecordError"])
                self.assertTrue(env["LoadError"])
                self.assertFalse(env["LoadDone"])
                self.assertEqual(env["Current_Punch_Count"], 0)
                self.assertEqual(env["PFields_Old"][1, 8], "untouched")
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))

    def test_initial_validation_rejects_invalid_direct_rotation(self):
        fragment = SOURCE.split("  LoadListValid := TRUE;", 1)[1]
        fragment = "LoadListValid := TRUE;" + fragment.split("  NextDirectPunchIndex := 0;", 1)[0]
        scope = {"STRING_TO_INT": int, "INT_TO_STRING": str}
        exec(compile_st_subset(fragment), scope)
        for kind, rotation, valid in (("0", "0", True), ("0", "1", True),
                                      ("0", "", False), ("0", "2", False),
                                      ("1", "", True)):
            with self.subTest(kind=kind, rotation=rotation):
                env = fixture(rotation)
                env["Retain_LoadPunchList"][1, 2] = kind
                self.assertEqual(scope["preflight"](env)["LoadListValid"], valid)
        for row, target in (("", "1"), ("16", "1"), ("01", "1"), ("1", "0")):
            with self.subTest(row=row, target=target):
                env = fixture("1")
                env["Retain_LoadPunchList"][1, 12] = row
                env["PFields"][1, 8] = target
                self.assertFalse(scope["preflight"](env)["LoadListValid"])

    def test_record_error_stays_latched_and_cuts_requests(self):
        fragment = SOURCE.split("IF RotationRecordError THEN", 1)[1]
        fragment = "IF RotationRecordError THEN" + fragment.split(
            "(* ------------------------------------------------------------ *)", 1)[0]
        scope = {}
        exec(compile_st_subset(fragment), scope)
        env = fixture("1")
        env["RotationRecordError"] = True
        for axis in env["arAxes"].values():
            axis.AxisTravelRequestAbs = True
        env.update(scope["preflight"](env))
        self.assertTrue(env["RotationRecordError"])
        self.assertTrue(env["LoadError"])
        self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))

    def test_relative_dr_resume_preserves_target_for_each_motion(self):
        for prefix, target, progress, next_state in (
            ("PLD_L11_DR_PICK_FROM_WH", 80, 90, "PLD_L11_DONE"),
            ("PLD_L13_DR_INSERT_TO_ROT", 120, 110, "PLD_L13_PIN2_INSIDE_CMD"),
            ("PLD_L16_DR_PICK_FROM_ROTARM", 80, 90, "PLD_L16_DX_TO_SAFE_REQ"),
            ("PLD_L17_DR_INSERT_TO_PRESS", 120, 110, "PLD_L17_PIN2_INSIDE_CMD"),
        ):
            with self.subTest(prefix=prefix):
                env = fixture("1")
                env["ClampOff_Timer"] = SimpleNamespace(IN_=True)
                dr = env["arAxes"]["ATC_DR"]
                dr.ActualPos = 100
                state(prefix + "_REQ", env)
                self.assertEqual(dr.TargetPos, target)
                dr.ActualPos, dr.AxisTravelRequestAbs = progress, False
                env["Reset"] = True
                state(prefix + "_WAIT", env)
                self.assertFalse(dr.AxisTravelRequestAbs)
                env["Reset"] = False
                for _ in range(2):
                    state(prefix + "_WAIT", env)
                    self.assertTrue(dr.AxisTravelRequestAbs)
                    self.assertEqual(dr.TargetPos, target)
                    self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_WAIT")
                    dr.AxisTravelRequestAbs = False
                dr.ActualPos = target
                state(prefix + "_WAIT", env)
                self.assertEqual(env["PLoad_SH_SubStates"], next_state)
                self.assertFalse(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.AxisAutoSetVelocity, 100)
                dr.ActualPos = 200
                state(prefix + "_REQ", env)
                self.assertEqual(dr.TargetPos, 180 if target == 80 else 220)


if __name__ == "__main__":
    unittest.main()
