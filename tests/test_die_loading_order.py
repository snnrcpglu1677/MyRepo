"""Source-executed Die selection tests; not a PLC or machine validation."""
import unittest
from types import SimpleNamespace

from test_die_loading_clearance_v2 import SOURCE, compile_fragment, fixture
from test_v21_rotation_planner import Matrix


SELECTION = SOURCE.split("(* Select against a stable snapshot;", 1)[1].split(
    "(* New die initialization", 1)[0]
SELECT = compile_fragment(SELECTION.split("*)", 1)[1])
COMMIT = compile_fragment(SOURCE.split("DLoad_SH_SubState.DLD_L17_DONE:", 1)[1].split(
    "\n      ELSE\n        DLoad_SH_SubStates :=", 1)[0])
START = compile_fragment("IF risingStart AND NOT initiated THEN" + SOURCE.split(
    "IF risingStart AND NOT initiated THEN", 1)[1].split(
    "(* Select against a stable snapshot;", 1)[0])


def setup(targets, positions=(500,), row_offset=10):
    env = fixture(positions)
    for axis in ("ATC_R", "ATC_X"):
        env["arAxes"][axis] = SimpleNamespace(AxisTravelRequestAbs=False)
    env.update(SelectionPending=True, SelectSnapshotReady=False, LoadStartCmd=True,
               LoadedDieCount=len(targets), CompletedCount=0, Current_DieIndex=0,
               LoadCompleted=[False] * 16, ImmediateCost=[0] * 16,
               General_Stop=False, lastStartCmd=False)
    for name in ("SelectOld", "SelectWanted", "SelectLoad", "SelectATC"):
        env[name] = Matrix(15, 12)
    env["SelectUsed"] = Matrix(20, 15, False)
    for column in range(1, 13):
        env["DFields"][15, column] = ""
    for index, (center, width) in enumerate(targets, 1):
        row = row_offset + index
        for column, value in ((3, f"new{index}"), (6, str(center)),
                              (7, str(width)), (12, str(row))):
            env["Retain_LoadDieList"][index, column] = value
            env["DFields"][row, column] = value
        env["Retain_ATCLoadDieList"][index, 2] = "20"
        env["Retain_ATCLoadDieList"][index, 3] = str(index)
    return env


def select(env):
    for _ in range(400):
        env.update(SELECT(env))
        if not env["SelectionPending"] or env["LoadError"]:
            return env["Current_DieIndex"]
    raise AssertionError("selection did not finish")


class DieOrderTests(unittest.TestCase):
    def test_trial_geometry_matches_execution_geometry(self):
        trial = SOURCE.split("(* Same clearance geometry as Phase 1; temporary arrays only. *)", 1)[1]
        trial = trial.split("\n      TrialCost := 16;", 1)[0]
        actual = SOURCE.split("IF Phase = 1 THEN", 1)[1]
        actual = "  PlanValid := TRUE;" + actual.split("  PlanValid := TRUE;", 1)[1]
        actual = actual.split("\n  IF NOT PlanInputValid OR NOT PlanValid THEN", 1)[0]
        self.assertEqual(trial.strip(), actual.strip())

    def test_lookahead_selects_inward_first_on_both_sides(self):
        for targets, expected in (([(390, 40), (430, 40)], 2),
                                  ([(570, 40), (610, 40)], 1),
                                  ([(610, 40), (570, 40)], 2)):
            with self.subTest(targets=targets):
                env = setup(targets)
                self.assertEqual(select(env), expected)
                self.assertEqual(env["BestImmediate"], 0)
                self.assertEqual(env["BestLookahead"], 0)
                self.assertFalse(any(axis.AxisTravelRequestAbs
                                     for axis in env["arAxes"].values()))

    def test_immediate_cost_precedes_lookahead(self):
        env = setup([(500, 100), (100, 40)], (300, 400, 600, 700, 800))
        self.assertEqual(select(env), 2)
        self.assertGreater(env["ImmediateCost"][1], env["ImmediateCost"][2])
        env = setup([(100, 40), (200, 40)], ())
        self.assertEqual(select(env), 1)

    def test_equal_costs_choose_original_pfields_row_before_list_index(self):
        env = setup([(100, 40), (200, 40)], ())
        wanted = env["DFields"]
        for column in range(1, 13):
            wanted[11, column], wanted[12, column] = wanted[12, column], wanted[11, column]
        env["Retain_LoadDieList"][1, 12] = "12"
        env["Retain_LoadDieList"][2, 12] = "11"
        self.assertEqual(select(env), 2)
        self.assertEqual((env["BestImmediate"], env["BestLookahead"]), (0, 0))

    def test_identical_pfields_rows_fall_back_to_list_index(self):
        env = setup([(100, 40), (100, 40)], ())
        env["Retain_LoadDieList"][2, 3] = env["Retain_LoadDieList"][1, 3]
        env["Retain_LoadDieList"][2, 12] = "11"
        self.assertEqual(select(env), 1)
        self.assertEqual(env["BestLookahead"], 16)

    def test_commit_marks_actual_index_and_reselects_from_committed_inventory(self):
        env = setup([(390, 40), (430, 40)])
        self.assertEqual(select(env), 2)
        env.update(TargetCommitted=True, Current_DieLoaded=True, LastInitializedDie=2,
                   Phase=5, Current_Die_Count=1)
        # A committed load occupies its original physical row and warehouse slot.
        for column in range(1, 13):
            env["DFields_Old"][12, column] = env["DFields"][12, column]
        env["DFields_Old"][12, 10], env["DFields_Old"][12, 11] = "20", "2"
        env["DieUsed"][20, 2] = True
        env.update(COMMIT(env))
        self.assertTrue(env["LoadCompleted"][2])
        self.assertFalse(env["LoadCompleted"][1])
        self.assertEqual(env["Current_DieIndex"], 0)
        self.assertTrue(env["SelectionPending"])
        self.assertEqual(select(env), 1)
        self.assertFalse(env["LoadError"])

    def test_reselection_uses_new_inventory_not_previous_scores(self):
        env = setup([(390, 40), (430, 40), (610, 40)])
        self.assertEqual(select(env), 1)
        env.update(TargetCommitted=True, Current_DieLoaded=True, LastInitializedDie=1,
                   Phase=5, Current_Die_Count=1)
        for column in range(1, 13):
            env["DFields_Old"][11, column] = env["DFields"][11, column]
        env["DFields_Old"][11, 10], env["DFields_Old"][11, 11] = "20", "1"
        env["DieUsed"][20, 1] = True
        env.update(COMMIT(env))
        self.assertEqual(select(env), 3)
        self.assertEqual(env["ImmediateCost"][2], 1)
        self.assertEqual(env["ImmediateCost"][3], 0)

    def test_selection_pauses_and_rejects_changed_snapshot(self):
        env = setup([(390, 40), (430, 40)])
        env.update(SELECT(env))
        candidate = env["SelectCandidate"]
        env["LoadStartCmd"] = False
        env.update(SELECT(env))
        self.assertEqual(env["SelectCandidate"], candidate)
        env["DFields_Old"][1, 6] = "501"
        env.update(SELECT(env))
        self.assertTrue(env["LoadError"])
        self.assertTrue(env["General_Stop"])
        self.assertFalse(env["initiated"])

    def test_selection_fails_closed_for_any_changed_snapshot_input(self):
        for index, name in enumerate(("wanted", "load", "warehouse", "used", "limit")):
            with self.subTest(input=name):
                env = setup([(390, 40), (430, 40)])
                env.update(SELECT(env))
                if index == 0:
                    env["DFields"][11, 3] = "changed"
                elif index == 1:
                    env["Retain_LoadDieList"][1, 3] = "changed"
                elif index == 2:
                    env["Retain_ATCLoadDieList"][1, 2] = "19"
                elif index == 3:
                    env["DieUsed"][20, 1] = True
                else:
                    env["Retain_ZParameters"][9] += 1
                env.update(SELECT(env))
                self.assertTrue(env["LoadError"])
                self.assertTrue(env["General_Stop"])
                self.assertFalse(env["initiated"])
                self.assertFalse(any(axis.AxisTravelRequestAbs
                                     for axis in env["arAxes"].values()))

    def test_selection_finishes_with_bounded_scans_and_no_motion(self):
        env = setup([(30 + i * 60, 40) for i in range(15)], (), row_offset=0)
        scans = 0
        while env["SelectionPending"] and not env["LoadError"]:
            env.update(SELECT(env))
            scans += 1
            self.assertLessEqual(scans, 257)
            self.assertFalse(any(axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))
        self.assertEqual(env["Current_DieIndex"], 1)

    def test_start_keeps_workers_idle_and_resume_does_not_restart(self):
        env = setup([(390, 40), (430, 40)])
        env.update(risingStart=True, initiated=False, LoadStartAck=False,
                   Current_DieLoaded=False, Local_WareHouse_State=0, Local_Shuttle_State=0)
        env.update(START(env))
        self.assertTrue(env["SelectionPending"])
        self.assertEqual((env["Current_DieIndex"], env["Local_WareHouse_State"],
                          env["Local_Shuttle_State"]), (0, 0, 0))
        env["CompletedCount"] = 1
        env["LoadCompleted"][2] = True
        env.update(START(env))
        self.assertEqual(env["CompletedCount"], 1)
        self.assertTrue(env["LoadCompleted"][2])

    def test_final_commit_finishes_without_restarting_workers(self):
        env = setup([(390, 40)])
        self.assertEqual(select(env), 1)
        env.update(TargetCommitted=True, Current_DieLoaded=True, LastInitializedDie=1,
                   Phase=5, Current_Die_Count=1)
        env.update(COMMIT(env))
        self.assertTrue(env["LoadDone"])
        self.assertFalse(env["initiated"])
        self.assertEqual((env["Current_DieIndex"], env["Local_WareHouse_State"],
                          env["Local_Shuttle_State"]), (0, 0, 0))

    def test_no_feasible_candidate_fails_without_worker_motion(self):
        env = setup([(500, 40)])
        select(env)
        self.assertTrue(env["LoadError"])
        self.assertTrue(env["General_Stop"])
        self.assertFalse(any(axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))


if __name__ == "__main__":
    unittest.main()
