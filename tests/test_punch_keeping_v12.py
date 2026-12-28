"""V12 ST-fragment simulations; not PLC, CODESYS, or machine validation."""

import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_v21_rotation_planner import Matrix, compile_st_subset
from trace_fixture import ensure_trace

SOURCE = (ROOT / "v13_Punch_Keeping.txt").read_text()
text = SOURCE.split("PKeep_SH_SubState.PKSH_CLEAR_ANALYZE_TARGET:", 1)[1]
text = text.split("          IF PlanValid THEN", 1)[0]
text = re.sub(r"\(\*.*?\*\)", "", text, flags=re.S)
scope = {"MIN": min, "MAX": max, "INT_TO_LREAL": float}
exec(compile_st_subset(text), scope)


class Names:
    def __getattr__(self, value):
        return value


def state(name, env):
    ensure_trace(env)
    match = re.search(
        r"^\s*PKeep_SH_SubState\." + name +
        r":\s*\n(.*?)(?=^\s*PKeep_SH_SubState\.\w+:|^\s{8}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(name)
    fragment = re.sub(r"\(\*.*?\*\)", "", match.group(1), flags=re.S)
    fragment = fragment.replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    fns = {
        "MIN": min, "MAX": max, "ABS": abs, "LEN": len,
        "MID": lambda value, length, pos: value[pos - 1:pos - 1 + length],
        "STRING_TO_INT": lambda s: int(s) if str(s).lstrip("+-").isdigit() else 0,
        "STRING_TO_LREAL": float, "INT_TO_STRING": str,
        "LREAL_TO_STRING": str, "INT_TO_LREAL": float, "REAL_TO_LREAL": float,
        "TO_LREAL": float,
    }
    exec(compile_st_subset(fragment), fns)
    env.update(fns["preflight"](env))


def runtime(positions):
    env = plan(positions)
    for key in ("PlanPresent", "PlanLeft", "PlanRight", "PlanSimLeft",
                "PlanSimRight", "ClearOriginalZ", "ClearNames", "ClearExpectedZ",
                "ClearWidthText", "ClearDirections", "ClearDrawerByRow", "ClearSlotByRow",
                "ClearKeepByRow", "KeepOldIndex", "KeepWidth", "KeepCurrentZ",
                "KeepNewZ", "CurrentRangeStart", "CurrentRangeEnd",
                "ObstacleStart", "ObstacleEnd", "PunchActive"):
        env[key] = [0] * 16
    env["PlanChainCount"], env["PlanSideValid"] = [0] * 3, [False] * 3
    env["PlanChain"], env["PlanShiftRow"] = Matrix(2, 15, 0), [0] * 16
    old, keep, target, used = Matrix(15, 12), Matrix(15, 12), Matrix(15, 12), Matrix(16, 15, False)
    for row, position in enumerate(positions, 1):
        old[row, 3], old[row, 6], old[row, 7] = f"p{row}", str(position), "100"
        old[row, 8] = "0"
        old[row, 10], old[row, 11] = "4", str(row)
        used[4, row] = True
    for col in (3, 10, 11):
        keep[1, col] = old[1, col]
    keep[1, 12] = "1"
    target[1, 3], target[1, 6], target[1, 7], target[1, 8], target[1, 12] = old[1, 3], "500", "100", "0", "1"
    env.update({
        "PFields_Old": old, "Retain_KeepPunchList": keep,
        "Retain_KeepPunchListNew": target, "PunchUsed": used,
        "ClearSourceList": [""] * 13, "ClearTargetList": [""] * 13,
        "PunchHoleOffset": Matrix(16, 15, 0),
        "Retain_ZParameters": [0, 100, 10, 0, 0, 0, 0, 0, 0, 0] + [0] * 8 + [1000, 0],
        "Current_PunchIndex": 1, "SelectedWasBufferMove": False, "SelectedWasDirectSlide": False,
        "BufferTargetZ": 0, "ZOffset": 0, "KeepPosEps": 0.01,
        "PKeep_SH_SubState": Names(), "Shuttle_States": Names(), "KeepError": False,
        "EN_Axes": Names(),
        "Retain_DXParameters": [0, 0, 0, 12],
        "Retain_DRParameters": [0, 100, 10, 0, 4, 5],
        "pDrawerParam3": [0] + [30] * 16,
        "pDrawerParam6": [0] + [60] * 16,
        "pDrawerParam7": [0] + [70] * 16,
        "pDrawerParam8": [0] + [80] * 16,
        "ClampOff_Timer": SimpleNamespace(IN_=False, Q=False),
        "Pin1_On_Timer": SimpleNamespace(IN=False, Q=False),
        "Punch_Searching_Reqeust": False, "Punch_Searching_Ok": False,
        "Reset": False, "General_Stop": False,
        "Fmsc_PLC_IO": SimpleNamespace(
            Press_Upper_ClampOn=True, Press_Lower_ClampOn=True,
            Press_Upper_Clamp_Ok=True, Press_Lower_Clamp_Ok=True,
            Shuttle_Pin1_Inside=True, Shuttle_Pin2_Inside=True,
            Shuttle_Pin1_Outside=False, Shuttle_Pin2_Outside=False,
            Shuttle_Pin1_Move_Inside_Valve=False, Shuttle_Pin2_Move_Inside_Valve=False,
            Shuttle_Pin1_Move_Outside_Valve=False, Shuttle_Pin2_Move_Outside_Valve=False,
        ),
    })
    env["arAxes"] = {name: SimpleNamespace(ActualPos=0, TargetPos=0,
                                          AxisTravelRequestAbs=False, AxisAutoSetVelocity=0)
                     for name in ("ATC_DX", "ATC_DR", "ATC_Z")}
    env["KeepOldIndex"][1], env["KeepWidth"][1], env["KeepCurrentZ"][1] = 1, 100, positions[0]
    env["KeepNewZ"][1], env["PunchActive"][1] = 500, True
    return env


def plan(positions, lower=0, upper=1000):
    env = {
        "PlanPresent": [False] * 16,
        "PlanLeft": [0] * 16,
        "PlanRight": [0] * 16,
        "PlanSimLeft": [0] * 16,
        "PlanSimRight": [0] * 16,
        "PlanChainCount": [0] * 3,
        "PlanSideValid": [False] * 3,
        "PlanChain": Matrix(2, 15, 0),
        "PlanShiftRow": [0] * 16,
        "PlanSourceRow": 1,
        "PlanTargetZ": 500,
        "PlanTargetWidth": 100,
        "PlanLower": lower,
        "PlanUpper": upper,
    }
    for row, position in enumerate(positions, 1):
        env["PlanPresent"][row] = True
        env["PlanLeft"][row] = position - 50
        env["PlanRight"][row] = position + 50
    env.update(scope["preflight"](env))
    return env


class DraftClearancePlannerTests(unittest.TestCase):
    def test_four_sides_and_exact_gap(self):
        for positions, offset in (
            ([100], 0), ([100, 400], 2), ([100, 600], -2),
            ([100, 395], 0), ([100, 400, 600], -2),
        ):
            with self.subTest(positions=positions):
                result = plan(positions)
                self.assertTrue(result["PlanValid"])
                self.assertEqual(result["PlanInsertOffset"], offset)

    def test_source_punch_is_never_shifted(self):
        result = plan([300, 400, 600, 700])
        self.assertTrue(result["PlanValid"])
        self.assertEqual(result["PlanInsertOffset"], 2)
        self.assertEqual(result["PlanShiftRow"][1:3], [3, 4])
        self.assertFalse(result["PlanSideValid"][1])

    def test_no_feasible_side(self):
        result = plan([300, 400, 600], lower=200, upper=650)
        self.assertFalse(result["PlanValid"])

    def test_target_overlap_rejected(self):
        self.assertFalse(plan([100, 425])["PlanValid"])

    def test_source_does_not_count_as_target_neighbor_after_pickup(self):
        result = plan([400, 600])
        self.assertTrue(result["PlanValid"])
        self.assertEqual(result["PlanInsertOffset"], -2)
        self.assertEqual(result["PlanShiftCount"], 0)

    def test_integrated_inventory_and_planner_choose_opposite_side(self):
        env = runtime([300, 400, 600, 700])
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
            state(name, env)
            self.assertFalse(env["KeepError"], env.get("ErrorText"))
        self.assertEqual(env["PlanInsertZ"], 502)
        self.assertEqual(env["PlanShiftRow"][1:3], [3, 4])
        self.assertEqual(env["ClearCursor"], 2)

    def test_invalid_inventory_blocks_motion(self):
        env = runtime([300, 400])
        env["PFields_Old"][2, 6] = "not-a-number"
        state("PKSH_CLEAR_INIT", env)
        state("PKSH_CLEAR_READ_INVENTORY", env)
        self.assertTrue(env["KeepError"])

    def test_open_then_restore_complete_neighbor_motion_states(self):
        env = runtime([300, 400, 600, 700])
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
            state(name, env)
        reached = []
        io = env["Fmsc_PLC_IO"]

        def until(stop):
            for _ in range(500):
                current = env["PKeep_SH_SubStates"]
                if current == stop:
                    return
                for axis in env["arAxes"].values():
                    if axis.AxisTravelRequestAbs:
                        axis.ActualPos = axis.TargetPos
                for pin in (1, 2):
                    if getattr(io, f"Shuttle_Pin{pin}_Move_Inside_Valve"):
                        setattr(io, f"Shuttle_Pin{pin}_Inside", True)
                        setattr(io, f"Shuttle_Pin{pin}_Outside", False)
                    if getattr(io, f"Shuttle_Pin{pin}_Move_Outside_Valve"):
                        setattr(io, f"Shuttle_Pin{pin}_Inside", False)
                        setattr(io, f"Shuttle_Pin{pin}_Outside", True)
                io.Press_Upper_Clamp_Ok = io.Press_Upper_ClampOn
                io.Press_Lower_Clamp_Ok = io.Press_Lower_ClampOn
                env["ClampOff_Timer"].Q = env["ClampOff_Timer"].IN_
                if current == "PKSH_SHIFT_Z_WAIT":
                    reached.append(env["ClearCurrentTargetZ"])
                state(current, env)
                self.assertFalse(env["KeepError"], env.get("ErrorText"))
            self.fail(f"Stalled at {env['PKeep_SH_SubStates']}")

        until("PKSH_CLEAR_VALIDATE_PLAN")
        self.assertEqual(reached, [705, 605])
        state("PKSH_CLEAR_VALIDATE_PLAN", env)
        self.assertEqual(env["PKeep_SH_SubStates"], "PKSH_PREP_INIT")
        env["SelectedWasPickPlace"] = True
        env["SelectedWasBufferMove"] = False
        state("PKSH_COMMIT_UPDATE_PFIELDS_OLD", env)
        self.assertEqual(env["PFields_Old"][1, 6], "500")
        self.assertEqual(env["PKeep_SH_SubStates"], "PKSH_RESTORE_INIT")
        until("PKSH_COMMIT_MARK_RESULT")
        self.assertEqual(reached, [705, 605, 600, 700])
        self.assertEqual(float(env["PFields_Old"][3, 6]), 600)
        self.assertEqual(float(env["PFields_Old"][4, 6]), 700)

    def test_insertion_slide_waits_for_pins_and_clamp_feedback(self):
        env = runtime([300, 400, 600, 700])
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET"):
            state(name, env)
        io, z = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_Z"]
        io.Press_Upper_Clamp_Ok = False
        io.Press_Lower_Clamp_Ok = False
        io.Shuttle_Pin1_Outside = True
        io.Shuttle_Pin2_Outside = False
        state("PKSH_PNP_SLIDE_FINAL_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        io.Shuttle_Pin2_Outside = True
        state("PKSH_PNP_SLIDE_FINAL_REQ", env)
        self.assertEqual(z.TargetPos, 500)
        self.assertEqual(z.AxisAutoSetVelocity, 10)
        z.ActualPos = 500
        state("PKSH_PNP_SLIDE_FINAL_WAIT", env)
        self.assertEqual(env["PKeep_SH_SubStates"], "PKSH_PNP_PIN2_IN_CMD")
        self.assertEqual(z.AxisAutoSetVelocity, 100)

    def test_buffer_uses_its_own_target_and_dr4(self):
        env = runtime([300, 400, 600, 700])
        env["SelectedWasBufferMove"] = True
        env["SelectedWasPickPlace"] = False
        env["BufferTargetZ"] = 900
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT",
                     "PKSH_CLEAR_VALIDATE_PLAN"):
            state(name, env)
            self.assertFalse(env["KeepError"], env.get("ErrorText"))
        self.assertEqual(env["ClearInsertZ"], 900)
        self.assertEqual(env["PlanShiftCount"], 0)
        dr = env["arAxes"]["ATC_DR"]
        dr.ActualPos = 60
        state("PKSH_BUF_DR_RETRACT_REQ", env)
        self.assertEqual(dr.TargetPos, 56)
        state("PKSH_BUF_Z_BUFFER_REQ", env)
        self.assertEqual(env["arAxes"]["ATC_Z"].TargetPos, 900)
        dr.ActualPos = 56
        state("PKSH_BUF_DR_INSERT_REQ", env)
        self.assertEqual(dr.TargetPos, 60)
        state("PKSH_COMMIT_UPDATE_PFIELDS_OLD", env)
        self.assertEqual(float(env["PFields_Old"][1, 6]), 900)
        self.assertEqual(env["PKeep_SH_SubStates"], "PKSH_COMMIT_MARK_RESULT")

    def test_changed_keep_target_blocks_before_pick(self):
        env = runtime([300, 400])
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
            state(name, env)
        env["Retain_KeepPunchListNew"][1, 6] = "510"
        state("PKSH_CLEAR_VALIDATE_PLAN", env)
        self.assertTrue(env["KeepError"])

    def test_changed_target_or_direction_blocks_neighbor_shift(self):
        for field in ("target", "direction"):
            with self.subTest(field=field):
                env = runtime([300, 400, 600, 700])
                for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                             "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
                    state(name, env)
                if field == "target":
                    env["Retain_KeepPunchListNew"][1, 6] = "510"
                else:
                    env["PFields_Old"][3, 8] = "1"
                state("PKSH_SHIFT_SELECT", env)
                self.assertTrue(env["KeepError"])
                self.assertFalse(env["arAxes"]["ATC_Z"].AxisTravelRequestAbs)

    def test_changed_source_record_is_not_overwritten_at_commit(self):
        env = runtime([300, 400])
        env["SelectedWasPickPlace"] = True
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET"):
            state(name, env)
        env["PFields_Old"][1, 3] = "changed"
        state("PKSH_COMMIT_UPDATE_PFIELDS_OLD", env)
        self.assertTrue(env["KeepError"])
        self.assertEqual(env["PFields_Old"][1, 3], "changed")
        self.assertEqual(env["PFields_Old"][1, 6], "300")

    def test_rotation_mismatch_is_rejected(self):
        env = runtime([300, 400])
        env["Retain_KeepPunchListNew"][1, 8] = "1"
        state("PKSH_CLEAR_INIT", env)
        state("PKSH_CLEAR_READ_INVENTORY", env)
        self.assertTrue(env["KeepError"])

    def test_offsets_are_included_in_physical_plan(self):
        env = runtime([300, 400, 600, 700])
        env["ZOffset"] = 10
        env["KeepCurrentZ"][1], env["KeepNewZ"][1] = 310, 510
        for slot in range(1, 5):
            env["PunchHoleOffset"][4, slot] = 3
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET"):
            state(name, env)
            self.assertFalse(env["KeepError"], env.get("ErrorText"))
        self.assertEqual(env["PlanTargetZ"], 513)
        self.assertEqual(env["ClearInsertZ"], 515)
        self.assertEqual(env["PlanShiftRow"][1:3], [3, 4])

    def test_active_keep_neighbor_runtime_position_tracks_shift(self):
        env = runtime([300, 400, 600, 700])
        env["PunchActive"][2], env["KeepOldIndex"][2] = True, 3
        env["KeepWidth"][2], env["KeepCurrentZ"][2] = 100, 600
        for col in (3, 10, 11):
            env["Retain_KeepPunchList"][2, col] = env["PFields_Old"][3, col]
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET"):
            state(name, env)
            self.assertFalse(env["KeepError"], env.get("ErrorText"))
        env["ClearCursor"], env["ClearRestoring"] = 1, False
        state("PKSH_SHIFT_SELECT", env)
        io = env["Fmsc_PLC_IO"]
        io.Press_Upper_Clamp_Ok = io.Press_Lower_Clamp_Ok = False
        io.Shuttle_Pin1_Outside = io.Shuttle_Pin2_Outside = True
        state("PKSH_SHIFT_Z_REQ", env)
        env["arAxes"]["ATC_Z"].ActualPos = 605
        state("PKSH_SHIFT_Z_WAIT", env)
        self.assertEqual(env["KeepCurrentZ"][2], 605)
        self.assertEqual((env["CurrentRangeStart"][2], env["CurrentRangeEnd"][2]), (555, 655))

    def test_selected_pick_place_open_insert_restore_sequence(self):
        env = runtime([300, 400, 600, 700])
        env["SelectedWasPickPlace"] = True
        env["arAxes"]["ATC_DR"].ActualPos = 60
        for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                     "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
            state(name, env)
        io = env["Fmsc_PLC_IO"]
        shifts = []
        slide = []
        for _ in range(500):
            current = env["PKeep_SH_SubStates"]
            if current == "PKSH_COMMIT_MARK_RESULT":
                break
            for axis in env["arAxes"].values():
                if axis.AxisTravelRequestAbs:
                    axis.ActualPos = axis.TargetPos
            for pin in (1, 2):
                if getattr(io, f"Shuttle_Pin{pin}_Move_Inside_Valve"):
                    setattr(io, f"Shuttle_Pin{pin}_Inside", True)
                    setattr(io, f"Shuttle_Pin{pin}_Outside", False)
                if getattr(io, f"Shuttle_Pin{pin}_Move_Outside_Valve"):
                    setattr(io, f"Shuttle_Pin{pin}_Inside", False)
                    setattr(io, f"Shuttle_Pin{pin}_Outside", True)
            io.Press_Upper_Clamp_Ok = io.Press_Upper_ClampOn
            io.Press_Lower_Clamp_Ok = io.Press_Lower_ClampOn
            env["ClampOff_Timer"].Q = env["ClampOff_Timer"].IN_
            if current == "PKSH_SHIFT_Z_WAIT":
                shifts.append(env["ClearCurrentTargetZ"])
            if current == "PKSH_PNP_SLIDE_FINAL_WAIT":
                slide.append(env["arAxes"]["ATC_Z"].TargetPos)
            state(current, env)
            self.assertFalse(env["KeepError"], (current, env.get("ErrorText")))
        else:
            self.fail(f"Stalled at {env['PKeep_SH_SubStates']}")
        self.assertEqual(shifts, [705, 605, 600, 700])
        self.assertEqual(slide, [500])
        self.assertEqual(env["PFields_Old"][1, 6], "500")


if __name__ == "__main__":
    unittest.main()
