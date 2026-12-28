"""V8 ST fragment simulations; these are not CODESYS or machine validation."""

import re
import random
import unittest
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset
from trace_fixture import ensure_trace


SOURCE = (Path(__file__).resolve().parents[1] / "v9_Punch_Loading.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def integer(text):
    try:
        return int(text)
    except ValueError:
        return 0


def state(name, env):
    ensure_trace(env)
    match = re.search(
        r"^\s*PLoad_SH_SubState\." + name
        + r":\s*\n(.*?)(?=^\s*PLoad_SH_SubState\.\w+:|^\s{6}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"Missing state {name}")
    fragment = re.sub(r"\(\*.*?\*\)", "", match.group(1), flags=re.S)
    fragment = fragment.replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    fragment = fragment.replace("ClampOn_Timer.IN", "ClampOn_Timer.IN_")
    scope = {
        "ABS": abs, "MIN": min, "MAX": max, "LEN": len,
        "MID": lambda value, length, pos: value[pos - 1:pos - 1 + length],
        "STRING_TO_INT": integer, "INT_TO_STRING": str,
        "STRING_TO_LREAL": float, "LREAL_TO_STRING": str,
        "INT_TO_LREAL": float, "REAL_TO_LREAL": float, "TO_LREAL": float,
    }
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def fixture(neighbors=(), lower=0, upper=1000, z_offset=0):
    load = Matrix(15, 12)
    atc = Matrix(15, 12)
    target, old = Matrix(15, 12), Matrix(15, 12)
    used = Matrix(16, 15, False)
    offsets = Matrix(16, 15, 0.0)
    load[1, 3], load[1, 6], load[1, 7] = "incoming", "500", "100"
    load[1, 2], load[1, 8] = "0", "0"
    load[1, 10], load[1, 11], load[1, 12] = "4", "1", "15"
    atc[1, 2], atc[1, 3] = "4", "1"
    target[15, 3], target[15, 6], target[15, 7] = "incoming", "500", "100"
    target[15, 8] = "0"
    for row, (position, width, drawer, slot) in enumerate(neighbors, 1):
        old[row, 3] = f"old{row}"
        old[row, 6], old[row, 7] = str(position), str(width)
        old[row, 10], old[row, 11] = str(drawer), str(slot)
        used[drawer, slot] = True
    axes = {
        name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                              AxisTravelRequestAbs=False, AxisAutoSetVelocity=0.0)
        for name in ("ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z", "ATC_W")
    }
    params = [0.0] * 20
    params[1], params[2], params[9], params[18], params[19] = 100, 10, lower, upper, z_offset
    io = SimpleNamespace(
        Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False,
        Press_Upper_ClampOn=True, Press_Lower_ClampOn=True,
        Shuttle_Pin1_Inside=True, Shuttle_Pin2_Inside=True,
        Shuttle_Pin1_Outside=True, Shuttle_Pin2_Outside=True,
        Shuttle_Pin1_Move_Inside_Valve=False, Shuttle_Pin2_Move_Inside_Valve=False,
        Shuttle_Pin1_Move_Outside_Valve=False, Shuttle_Pin2_Move_Outside_Valve=False,
        Rotation_Arm_Locked_CH2=True, Rotation_Arm_Locked_CH3=True,
    )
    env = {
        "Retain_LoadPunchList": load, "Retain_ATCLoadPunchList": atc,
        "PFields": target, "PFields_Old": old, "PunchUsed": used,
        "PunchHoleOffset": offsets, "Retain_ZParameters": params,
        "Retain_DXParameters": [0, 0, 0, 12],
        "pDrawerParam3": [0] + [30] * 16,
        "pDrawerParam6": [0] + [60] * 16,
        "pDrawerParam7": [0] + [70] * 16,
        "pDrawerParam8": [0] + [80] * 16,
        "arAxes": axes, "EN_Axes": Names(), "PLoad_SH_SubState": Names(),
        "PLoad_WH_SubState": Names(), "PLoad_RotArm_SubState": Names(),
        "Shuttle_States": Names(), "WareHouse_States": Names(), "RotationArm_States": Names(),
        "Fmsc_PLC_IO": io, "Current_PunchIndex": 1, "WH_Eps": 0.01,
        "ClampOff_Timer": SimpleNamespace(IN_=False, Q=False),
        "ClampOn_Timer": SimpleNamespace(IN_=False, Q=False),
        "Pin1_On_Timer": SimpleNamespace(IN=False, Q=False),
        "Punch_Searching_Reqeust": False, "Punch_Searching_Ok": False,
        "General_Stop": False,
        "ClearancePlanError": False, "LoadError": False, "Reset": False,
        "RotArm_ReadyForLoad": True, "Local_RotArm_State": "L_RotArm_Ready_For_Load",
        "SH_Z_Done": False, "SH_DR_Done": False,
        "SH_Z_MoveRequested": False, "SH_DR_MoveRequested": False,
        "PunchRecordCommitted": False, "RotationRecordError": False,
        "PhysicalRotation": "0", "LoadedPunchCount": 1, "Current_Punch_Count": 0,
        "LoadDone": False, "LoadBusy": True, "initiated": True,
        "Current_PunchLoaded": True, "LastInitializedPunch": 1,
        "DirectPending": [False, True] + [False] * 14,
    }
    for name in ("ClearanceShiftRow", "ClearanceLeftChain", "ClearanceRightChain",
                 "ClearanceOriginalZ", "ClearanceWidth", "ClearanceZAtPlan",
                 "ClearanceSimZ", "ClearanceDrawer", "ClearanceSlot",
                 "ClearanceName", "ClearanceExpectedZText", "ClearanceWidthText",
                 "ClearanceUsedAtPlan"):
        env[name] = [0] * 16
    return env


def plan(env):
    for name in ("PLD_PREP_INIT", "PLD_PREP_READ_INVENTORY",
                 "PLD_PREP_ANALYZE_TARGET", "PLD_PREP_PLAN_CHAIN",
                 "PLD_PREP_VALIDATE_PLAN"):
        state(name, env)
        if env["LoadError"]:
            break
    return env


@lru_cache(maxsize=1)
def selector():
    fragment = SOURCE.split("(* BEGIN DIRECT ORDER SELECTION", 1)[1]
    fragment = fragment.split("(* END DIRECT ORDER SELECTION *)", 1)[0]
    fragment = fragment.split("*)", 1)[1]
    fragment = re.sub(r"\(\*.*?\*\)", "", fragment, flags=re.S)
    scope = {
        "LEN": len, "MID": lambda value, length, pos: value[pos - 1:pos - 1 + length],
        "STRING_TO_INT": integer, "INT_TO_STRING": str, "STRING_TO_LREAL": float,
        "REAL_TO_LREAL": float,
    }
    exec(compile_st_subset(fragment), scope)
    return scope["preflight"]


def select_step(env):
    for name in ("SelectPresent", "SelectZ", "SelectWidth", "SelectTargetZ",
                 "SelectTargetWidth", "SelectRow", "SelectDrawer", "SelectSlot",
                 "SelectOldDrawer", "SelectOldSlot", "SelectOldName", "SelectOldZText",
                 "SelectOldWidthText", "SelectLoadName", "SelectLoadZText",
                 "SelectLoadWidthText", "SelectLoadRotation", "SelectOldHole", "SelectTargetHole"):
        env.setdefault(name, [0] * 17)
    env.setdefault("LoadStartCmd", True)
    env.update(selector()(env))
    return env


def select(env):
    for _ in range(260):
        select_step(env)
        if not env["DirectSelectPending"] or env["LoadError"]:
            return env
    raise AssertionError("selection did not finish")


def order_fixture(positions):
    env = fixture([(500, 100, 4, 3)])
    load, atc, fields = (env[key] for key in
                         ("Retain_LoadPunchList", "Retain_ATCLoadPunchList", "PFields"))
    env["LoadedPunchCount"] = len(positions)
    env["DirectPending"] = [False] + [True] * len(positions) + [False] * (15 - len(positions))
    env["DirectSelectPending"] = True
    env["Current_PunchIndex"] = 0
    for index, position in enumerate(positions, 1):
        row = 10 + sorted(positions).index(position)
        name = f"target{position}"
        for col, value in ((2, "0"), (3, name), (6, str(position)), (7, "40"),
                           (8, "0"), (10, "4"), (11, str(index)), (12, str(row))):
            load[index, col] = value
        atc[index, 2], atc[index, 3] = "4", str(index)
        fields[row, 3], fields[row, 6], fields[row, 7], fields[row, 8] = name, str(position), "40", "0"
    return env


class DirectOrderTests(unittest.TestCase):
    def test_start_marks_only_direct_list_rows_pending(self):
        env = order_fixture((390, 430))
        env["LoadedPunchCount"] = 3
        env["Retain_LoadPunchList"][2, 2] = "1"
        env["Retain_LoadPunchList"][3, 2] = "0"
        env["DirectPending"] = [True] * 16
        fragment = "NextDirectPunchIndex := 0;" + SOURCE.split(
            "  NextDirectPunchIndex := 0;", 1)[1].split("  IF NOT LoadListValid THEN", 1)[0]
        scope = {}
        exec(compile_st_subset(fragment), scope)
        env.update(scope["preflight"](env))
        self.assertEqual(env["DirectPending"][1:], [True, False, True] + [False] * 12)

    def test_lookahead_prefers_inward_on_both_sides_in_either_list_order(self):
        for positions, inward in (((390, 430), 430), ((430, 390), 430),
                                  ((570, 610), 570), ((610, 570), 570)):
            with self.subTest(positions=positions):
                env = select(order_fixture(positions))
                self.assertFalse(env["LoadError"])
                self.assertEqual(env["Current_PunchIndex"], positions.index(inward) + 1)
                self.assertEqual((env["SelectBestImmediate"], env["SelectBestLookahead"]), (0, 0))
                plan(env)
                self.assertFalse(env["LoadError"])

    def test_pfields_row_breaks_remaining_ties_and_drag_is_ignored(self):
        env = order_fixture((200, 100))
        env["LoadedPunchCount"] = 3
        env["Retain_LoadPunchList"][3, 2] = "1"
        env["DirectPending"][3] = False
        select(env)
        self.assertEqual(env["Current_PunchIndex"], 2)

    def test_one_trial_per_scan_and_no_motion_for_full_list(self):
        env = fixture()
        env["LoadedPunchCount"] = 15
        env["Current_PunchIndex"] = 0
        env["DirectPending"] = [False] + [True] * 15
        env["DirectSelectPending"] = True
        load, atc, fields = (env[key] for key in
                             ("Retain_LoadPunchList", "Retain_ATCLoadPunchList", "PFields"))
        for index in range(1, 16):
            row, pos = 16 - index, 50 + 60 * (15 - index)
            name = f"target{row}"
            for col, value in ((2, "0"), (3, name), (6, str(pos)), (7, "40"),
                               (8, "0"), (10, "4"), (11, str(index)), (12, str(row))):
                load[index, col] = value
            atc[index, 2], atc[index, 3] = "4", str(index)
            fields[row, 3], fields[row, 6], fields[row, 7], fields[row, 8] = name, str(pos), "40", "0"
        scans = 0
        while env["DirectSelectPending"]:
            previous = (env.get("SelectCandidate", 1), env.get("SelectPass", 0))
            for axis in env["arAxes"].values():
                axis.AxisTravelRequestAbs = True
            select_step(env)
            scans += 1
            self.assertFalse(env["LoadError"])
            self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))
            if env["DirectSelectPending"]:
                self.assertEqual(env["Current_PunchIndex"], 0)
                self.assertTrue(env["lastStartCmd"])
                self.assertIn((env["SelectCandidate"], env["SelectPass"]),
                              ((previous[0], previous[1] + 1), (previous[0] + 1, 0)))
            self.assertLessEqual(scans, 240)
        self.assertEqual(scans, 240)
        self.assertEqual(env["Current_PunchIndex"], 15)

    def test_changed_selection_inputs_abort_before_motion(self):
        def mutate_old(env):
            env["PFields_Old"][1, 6] = "501"

        def mutate_target(env):
            env["PFields"][10, 7] = "41"

        def mutate_offset(env):
            env["PunchHoleOffset"][4, 3] = 1

        def mutate_used(env):
            env["PunchUsed"][4, 1] = True

        def mutate_limits(env):
            env["Retain_ZParameters"][18] = 900

        for mutate in (mutate_old, mutate_target, mutate_offset, mutate_used, mutate_limits):
            with self.subTest(mutation=mutate.__name__):
                env = order_fixture((390, 430))
                select_step(env)
                self.assertTrue(env["DirectSelectPending"])
                mutate(env)
                for axis in env["arAxes"].values():
                    axis.AxisTravelRequestAbs = True
                select_step(env)
                self.assertTrue(env["ClearancePlanError"])
                self.assertEqual(env["Current_PunchIndex"], 0)
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))

    def test_immediate_cost_takes_priority_over_list_order(self):
        env = order_fixture((500, 200))
        old = env["PFields_Old"]
        old[1, 6] = "430"
        old[2, 3], old[2, 6], old[2, 7] = "right", "570", "100"
        old[2, 10], old[2, 11] = "4", "4"
        env["PunchUsed"][4, 4] = True
        select(env)
        self.assertFalse(env["LoadError"])
        self.assertEqual(env["Current_PunchIndex"], 2)
        self.assertEqual(env["SelectBestImmediate"], 0)

    def test_selection_reloads_physical_inventory(self):
        env = order_fixture((390, 430))
        select(env)
        self.assertEqual(env["Current_PunchIndex"], 2)
        env["PFields_Old"][1, 6] = "800"
        env["DirectSelectPending"] = True
        env["SelectPhase"] = 0
        select(env)
        self.assertEqual(env["Current_PunchIndex"], 1)

    def test_scoring_uses_physical_hole_offsets(self):
        env = order_fixture((390, 430))
        env["PunchHoleOffset"][4, 3] = 50
        select(env)
        self.assertFalse(env["LoadError"])
        self.assertEqual(env["Current_PunchIndex"], 1)

    def test_commit_then_select_can_return_to_earlier_list_row(self):
        env = select(order_fixture((390, 430)))
        self.assertEqual(env["Current_PunchIndex"], 2)
        plan(env)
        self.assertFalse(env["LoadError"])
        env["PunchUsed"][4, 2] = True
        env["arAxes"]["ATC_W"].ActualPos = 180
        state("PLD_L17_DONE", env)
        self.assertEqual(env["PFields_Old"][11, 6], "430")
        self.assertEqual(env["DirectPending"][1:3], [True, False])
        self.assertTrue(env["DirectSelectPending"])
        select(env)
        self.assertFalse(env["LoadError"])
        self.assertEqual(env["Current_PunchIndex"], 1)

    def test_invalid_input_fails_without_selecting_an_alternative(self):
        for column, value in ((6, "not-a-number"), (7, "-40"), (6, "2000")):
            with self.subTest(column=column, value=value):
                env = order_fixture((390, 430))
                env["Retain_LoadPunchList"][1, column] = value
                env["PFields"][10, column] = value
                select(env)
                self.assertTrue(env["ClearancePlanError"])
                self.assertTrue(env["LoadError"])
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))

    def test_selected_preflight_gates_warehouse_and_initial_arm(self):
        self.assertIn("IF NOT ClearancePlanReady THEN", SOURCE)
        self.assertIn("IF LoadStartCmd AND (ClearancePlanReady OR", SOURCE)
        self.assertIn("PLoad_SH_SubStates := PLoad_SH_SubState.PLD_PREP_INIT;", SOURCE)


class ClearancePlanningTests(unittest.TestCase):
    def test_used_substates_exist_in_v8_enum(self):
        enum = (Path(__file__).resolve().parents[1] / "Punch_Loading_SubStates_V8.txt").read_text()
        declared = set(re.findall(r"^\s*(\w+)\s*:=", enum, re.M))
        used = set(re.findall(r"PLoad_SH_SubState\.(\w+)", SOURCE))
        self.assertEqual(used - declared, set())

    def test_four_clearance_cases(self):
        for neighbors, offset, chain in (
            ([], 0, []),
            ([(400, 100, 4, 2)], 2, []),
            ([(600, 100, 4, 2)], -2, []),
            ([(300, 100, 1, 1), (400, 100, 4, 2),
              (600, 100, 4, 3), (700, 100, 4, 4), (800, 100, 4, 5)],
             -2, [2, 1]),
            ([(300, 100, 1, 1), (400, 100, 4, 2), (600, 100, 4, 3)],
             2, [3]),
        ):
            with self.subTest(neighbors=neighbors):
                env = plan(fixture(neighbors))
                self.assertFalse(env["LoadError"])
                self.assertEqual(env["ClearanceInsertZ"], 500 + offset)
                self.assertEqual(env["ClearanceShiftRow"][1:1 + env["ClearanceShiftCount"]], chain)

    def test_exact_five_gap_tie_and_alternate_side(self):
        env = plan(fixture([(395, 100, 4, 2)]))
        self.assertEqual(env["ClearanceInsertOffset"], 0)
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3)]))
        self.assertEqual((env["ClearanceShiftDirection"], env["ClearanceShiftCount"]), (-1, 1))
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3),
                            (700, 100, 4, 4)], lower=350))
        self.assertFalse(env["LoadError"])
        self.assertEqual((env["ClearanceLeftCount"], env["ClearanceRightCount"]), (1, 2))
        self.assertFalse(env["ClearanceLeftFeasible"])
        self.assertEqual(env["ClearanceShiftDirection"], 1)

    def test_blocked_bounds_invalid_numbers_and_occupied_row_fail(self):
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3)],
                           lower=350, upper=650))
        self.assertTrue(env["LoadError"])
        env = fixture()
        env["Retain_LoadPunchList"][1, 6] = "wrong"
        self.assertTrue(plan(env)["LoadError"])
        env = fixture()
        env["PFields_Old"][15, 3] = "occupied"
        self.assertTrue(plan(env)["LoadError"])
        env = fixture()
        env["PunchUsed"][4, 1] = True
        self.assertTrue(plan(env)["LoadError"])
        env = plan(fixture([(425, 100, 4, 2)]))
        self.assertTrue(env["LoadError"])

    def test_z_offset_kept_in_physical_motion_but_not_program_record(self):
        env = plan(fixture([(400, 100, 4, 2)], z_offset=10))
        self.assertEqual(env["ClearanceFinalZ"], 510)
        self.assertEqual(env["ClearanceInsertZ"], 512)
        self.assertEqual(env["ClearanceOriginalZ"][1], 400)

    def test_varied_nonoverlapping_layouts_match_clearance_rule(self):
        rng = random.Random(8)
        for _ in range(120):
            neighbors = []
            sides = []
            for direction in (-1, 1):
                edge = 450 if direction < 0 else 550
                side = []
                for _ in range(rng.randrange(5)):
                    gap, width = rng.choice((0, 1, 4, 5, 7, 20)), rng.choice((20, 50, 80))
                    near = edge + direction * gap
                    far = near + direction * width
                    if far < 0 or far > 1000:
                        break
                    neighbors.append(((near + far) / 2, width, 1, len(neighbors) + 1))
                    side.append((gap, far, len(neighbors)))
                    edge = far
                sides.append(side)
            left, right = sides
            blocked_left = bool(left and left[0][0] < 5)
            blocked_right = bool(right and right[0][0] < 5)
            left_chain = []
            right_chain = []
            for side, chain in ((left, left_chain), (right, right_chain)):
                for gap, far, row in side:
                    if gap >= 5:
                        break
                    chain.append((far, row))
            left_ok = not left_chain or left_chain[-1][0] - 5 >= 0
            right_ok = not right_chain or right_chain[-1][0] + 5 <= 1000
            env = plan(fixture(neighbors))
            if blocked_left and blocked_right and not left_ok and not right_ok:
                self.assertTrue(env["LoadError"], neighbors)
                continue
            self.assertFalse(env["LoadError"], (neighbors, env.get("ClearanceErrorText")))
            if blocked_left and blocked_right:
                choose_left = left_ok and (not right_ok or len(left_chain) <= len(right_chain))
                expected_chain = left_chain if choose_left else right_chain
                expected_offset = -2 if choose_left else 2
                self.assertEqual(env["ClearanceShiftRow"][1:1 + len(expected_chain)],
                                 [row for _, row in expected_chain])
                self.assertEqual(env["ClearanceShiftCount"], len(expected_chain))
            else:
                expected_offset = 2 if blocked_left else -2 if blocked_right else 0
                self.assertEqual(env["ClearanceShiftCount"], 0)
            self.assertEqual(env["ClearanceInsertOffset"], expected_offset, neighbors)


class ClearanceMotionTests(unittest.TestCase):
    def test_direct_and_drag_dx_and_dr_targets(self):
        for drawer, direct, dx in ((4, True, 80), (1, False, 70)):
            with self.subTest(drawer=drawer):
                env = plan(fixture([(400, 100, drawer, 2), (600, 100, 4, 3)]))
                env["ClearanceShiftCursor"] = 1
                env["ClearanceRestoring"] = False
                state("PLD_SHIFT_SELECT", env)
                self.assertEqual(env["ClearanceDirect"], direct)
                state("PLD_SHIFT_DX_ALIGN_REQ", env)
                self.assertEqual(env["arAxes"]["ATC_DX"].TargetPos, dx)
                state("PLD_SHIFT_DR_PREP_REQ", env)
                if direct:
                    self.assertEqual(env["PLoad_SH_SubStates"], "PLD_SHIFT_Z_REQ")
                else:
                    self.assertEqual(env["arAxes"]["ATC_DR"].TargetPos, 30)

    def test_z_arrival_updates_record_and_restore_reverses(self):
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3)]))
        env["ClearanceShiftCursor"], env["ClearanceRestoring"] = 1, False
        state("PLD_SHIFT_SELECT", env)
        state("PLD_SHIFT_Z_REQ", env)
        z = env["arAxes"]["ATC_Z"]
        self.assertEqual(z.TargetPos, 395)
        self.assertEqual(z.AxisAutoSetVelocity, 10)
        z.ActualPos = 395
        state("PLD_SHIFT_Z_WAIT", env)
        self.assertEqual(float(env["PFields_Old"][1, 6]), 395)
        self.assertEqual(z.AxisAutoSetVelocity, 100)
        env["PunchUsed"][4, 1] = True
        state("PLD_L17_DONE", env)
        env["ClearanceRestoring"] = True
        state("PLD_SHIFT_SELECT", env)
        state("PLD_SHIFT_Z_REQ", env)
        self.assertEqual(z.TargetPos, 400)
        z.ActualPos = 400
        state("PLD_SHIFT_Z_WAIT", env)
        self.assertEqual(float(env["PFields_Old"][1, 6]), 400)

    def test_slide_requires_clamp_feedback_pins_and_no_reset(self):
        env = plan(fixture([(400, 100, 4, 2)]))
        z, io = env["arAxes"]["ATC_Z"], env["Fmsc_PLC_IO"]
        io.Press_Upper_Clamp_Ok = True
        state("PLD_L17_SLIDE_FINAL_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        io.Press_Upper_Clamp_Ok = False
        io.Shuttle_Pin2_Outside = False
        state("PLD_L17_SLIDE_FINAL_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        io.Shuttle_Pin2_Outside = True
        env["Reset"] = True
        state("PLD_L17_SLIDE_FINAL_REQ", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        env["Reset"] = False
        state("PLD_L17_SLIDE_FINAL_REQ", env)
        self.assertEqual(z.TargetPos, 500)
        self.assertTrue(z.AxisTravelRequestAbs)

    def test_reset_waits_and_resumes_same_shift_target(self):
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3)]))
        env["ClearanceShiftCursor"], env["ClearanceRestoring"] = 1, False
        state("PLD_SHIFT_SELECT", env)
        state("PLD_SHIFT_Z_REQ", env)
        z = env["arAxes"]["ATC_Z"]
        z.ActualPos, z.AxisTravelRequestAbs = 398, False
        env["Reset"] = True
        state("PLD_SHIFT_Z_WAIT", env)
        self.assertFalse(z.AxisTravelRequestAbs)
        self.assertEqual(env["PFields_Old"][1, 6], "400")
        env["Reset"] = False
        state("PLD_SHIFT_Z_WAIT", env)
        self.assertTrue(z.AxisTravelRequestAbs)
        self.assertEqual(z.TargetPos, 395)

    def test_insertion_revalidates_inventory_before_positioning(self):
        env = plan(fixture([(400, 100, 4, 2)]))
        state("PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ", env)
        self.assertEqual(env["arAxes"]["ATC_Z"].TargetPos, 502)
        env = plan(fixture([(400, 100, 4, 2)]))
        env["PFields_Old"][1, 7] = "110"
        state("PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ", env)
        self.assertTrue(env["LoadError"])
        self.assertFalse(env["arAxes"]["ATC_Z"].AxisTravelRequestAbs)

    def test_unrelated_neighbor_change_blocks_next_shift(self):
        env = plan(fixture([(300, 100, 1, 1), (400, 100, 4, 2),
                            (600, 100, 4, 3)]))
        env["ClearanceShiftCursor"] = 1
        env["ClearanceRestoring"] = False
        env["PFields_Old"][1, 6] = "301"
        state("PLD_SHIFT_SELECT", env)
        self.assertTrue(env["LoadError"])
        self.assertFalse(env["arAxes"]["ATC_Z"].AxisTravelRequestAbs)

    def test_new_punch_recorded_once_restore_required_before_done(self):
        env = plan(fixture([(400, 100, 4, 2), (600, 100, 4, 3)]))
        env["arAxes"]["ATC_W"].ActualPos = 180
        state("PLD_L17_DONE", env)
        self.assertEqual(env["PFields_Old"][15, 3], "incoming")
        self.assertEqual(env["Current_Punch_Count"], 1)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_RESTORE_INIT")
        self.assertFalse(env["LoadDone"])
        env["ClearanceRestoreDone"] = True
        env["arAxes"]["ATC_W"].ActualPos = 179
        state("PLD_L17_DONE", env)
        self.assertFalse(env["LoadDone"])
        env["arAxes"]["ATC_W"].ActualPos = 180
        state("PLD_L17_DONE", env)
        self.assertTrue(env["LoadDone"])
        self.assertEqual(env["Current_Punch_Count"], 1)

    def test_stale_target_row_is_never_overwritten_at_commit(self):
        env = plan(fixture())
        env["PFields_Old"][15, 3] = "other"
        state("PLD_L17_DONE", env)
        self.assertTrue(env["LoadError"])
        self.assertEqual(env["PFields_Old"][15, 3], "other")
        self.assertEqual(env["Current_Punch_Count"], 0)

    def test_next_punch_initializes_a_fresh_plan(self):
        env = plan(fixture())
        env["LoadedPunchCount"] = 2
        env["DirectPending"][2] = True
        load, atc, fields = (env[key] for key in ("Retain_LoadPunchList",
                                                  "Retain_ATCLoadPunchList", "PFields"))
        for column, value in ((2, "0"), (3, "second"), (6, "700"), (7, "100"),
                              (8, "0"), (10, "4"), (11, "2"), (12, "14")):
            load[2, column] = value
        atc[2, 2], atc[2, 3] = "4", "2"
        fields[14, 3], fields[14, 6], fields[14, 7], fields[14, 8] = "second", "700", "100", "0"
        env["PunchUsed"][4, 1] = True
        env["arAxes"]["ATC_W"].ActualPos = 180
        state("PLD_L17_DONE", env)
        self.assertTrue(env["DirectSelectPending"])
        select(env)
        self.assertEqual(env["Current_PunchIndex"], 2)
        fragment = "IF (Current_PunchIndex <> 0) AND" + SOURCE.split(
            "IF (Current_PunchIndex <> 0) AND", 1)[1].split(
                "(* ============================================================ *)", 1)[0]
        fragment = re.sub(r"\bEND_IF\s*$", "END_IF;", fragment)
        scope = {}
        exec(compile_st_subset(fragment), scope)
        env.update(scope["preflight"](env))
        self.assertFalse(env["ClearancePlanReady"])
        self.assertFalse(env["PunchRecordCommitted"])
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_PREP_INIT")
        plan(env)
        self.assertFalse(env["LoadError"])
        self.assertEqual(env["ClearanceFinalZ"], 700)

    def test_chain_open_then_reverse_restore_as_complete_scan_sequence(self):
        env = plan(fixture([(300, 100, 1, 1), (400, 100, 4, 2),
                            (600, 100, 4, 3), (700, 100, 4, 4),
                            (800, 100, 4, 5)]))
        env["arAxes"]["ATC_W"].ActualPos = 180
        state("PLD_PREP_START_SHIFT", env)
        reached = []

        def run_until(final):
            io = env["Fmsc_PLC_IO"]
            for _ in range(500):
                current = env["PLoad_SH_SubStates"]
                if current == final:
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
                env["ClampOn_Timer"].Q = env["ClampOn_Timer"].IN_
                if current == "PLD_SHIFT_Z_WAIT":
                    reached.append(env["ClearanceCurrentTargetZ"])
                state(current, env)
                self.assertFalse(env["LoadError"], env.get("ClearanceErrorText"))
            self.fail(f"Shift sequence stalled at {env['PLoad_SH_SubStates']}")

        run_until("PLD_L10_INIT")
        self.assertEqual(reached, [295, 395])
        self.assertEqual(float(env["PFields_Old"][1, 6]), 295)
        self.assertEqual(float(env["PFields_Old"][2, 6]), 395)
        env["PunchUsed"][4, 1] = True
        state("PLD_L17_DONE", env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_RESTORE_INIT")
        run_until("PLD_L17_DONE")
        self.assertEqual(reached, [295, 395, 400, 300])
        self.assertEqual(float(env["PFields_Old"][1, 6]), 300)
        self.assertEqual(float(env["PFields_Old"][2, 6]), 400)
        self.assertTrue(env["ClearanceRestoreDone"])
        state("PLD_L17_DONE", env)
        self.assertTrue(env["LoadDone"])


if __name__ == "__main__":
    unittest.main()
