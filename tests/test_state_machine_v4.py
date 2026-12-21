"""V4 phase-transition checks; this is not a CODESYS or machine test."""
import re
import unittest
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset
import test_punchchanger_v16_rotation as changer

source = (Path(__file__).resolve().parents[1] / "v4_State_Machine.txt").read_text()
body = source.split("(* Trigger edge detect *)", 1)[1]
body = re.sub(r"\(\*.*?\*\)", "", body, flags=re.S)
names = [
    "M_IDLE", "M_DONE", "M_RUN_PUNLOAD_DIRECT", "M_RUN_PRELOCATE",
    "M_RUN_PDRAGGING", "M_RUN_PDRAGGING_LOAD", "M_RUN_PKEEP",
    "M_RUN_PLOAD", "M_RUN_DUNLOAD", "M_RUN_DKEEP", "M_RUN_DLOAD",
]
states = SimpleNamespace(**{name: i for i, name in enumerate(names)})
scope = {"Machine_States": states}
exec(compile_st_subset(body), scope)
scan = scope["preflight"]


def fixture(phase=states.M_IDLE):
    env = dict(CurrentPhase=phase, Trigger=False, lastTrigger=False,
               Cycle_Force_Stop=False, Current_Rack_Type=1,
               PrimaryIsPunch=True, PrimaryDone=False, SecondaryDone=False)
    for key in ("PUnloadDirectDone", "PRelocateDone", "PDraggingDone",
                "PDraggingLoadDone", "PKeepDone", "PLoadDone",
                "DUnloadDone", "DKeepDone", "DLoadDone"):
        env[key] = False
    for name in ("UnloadPunch", "LoadPunch", "KeepPunch",
                 "UnloadDie", "KeepDie", "LoadDie"):
        env[f"Retain_{name}List"] = defaultdict(str)
    env["Retain_KeepPunchListNew"] = defaultdict(str)
    return env


def row(env, list_name, row_number=1, mode=None):
    data = env[f"Retain_{list_name}List"]
    data[row_number, 3] = "punch"
    if list_name == "KeepPunch":
        data[row_number, 10] = "4"
        data[row_number, 6] = "100"
        data[row_number, 8] = "0"
        env["Retain_KeepPunchListNew"][row_number, 6] = "100"
        env["Retain_KeepPunchListNew"][row_number, 8] = "0"
    if mode is not None:
        data[row_number, 2] = mode


def step(env):
    env.update(scan(env))
    return env


class StateMachineV4Tests(unittest.TestCase):
    def test_initial_routes(self):
        cases = [
            (True, "1", None, states.M_RUN_PRELOCATE),
            (True, None, "1", states.M_RUN_PRELOCATE),
            (False, "1", "1", states.M_RUN_PDRAGGING),
            (False, None, "1", states.M_RUN_PDRAGGING_LOAD),
            (True, None, None, states.M_RUN_PKEEP),
            (False, None, "0", states.M_RUN_PLOAD),
        ]
        for keep, unload, load, expected in cases:
            with self.subTest(keep=keep, unload=unload, load=load):
                env = fixture()
                env["Trigger"] = True
                if keep:
                    row(env, "KeepPunch", 3)
                if unload is not None:
                    row(env, "UnloadPunch", 5, unload)
                if load is not None:
                    row(env, "LoadPunch", 8, load)
                self.assertEqual(step(env)["CurrentPhase"], expected)

    def test_direct_unload_then_relocate(self):
        env = fixture(states.M_RUN_PUNLOAD_DIRECT)
        env["PUnloadDirectDone"] = True
        row(env, "KeepPunch", 3)
        row(env, "LoadPunch", 8, "1")
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_drag_keep_move_routes_at_every_entry_point(self):
        cases = [(states.M_IDLE, "Trigger"), (states.M_RUN_PUNLOAD_DIRECT, "PUnloadDirectDone"),
                 (states.M_RUN_DUNLOAD, "DUnloadDone"), (states.M_RUN_DKEEP, "DKeepDone"),
                 (states.M_RUN_DLOAD, "DLoadDone")]
        for phase, done in cases:
            with self.subTest(phase=phase):
                env = fixture(phase)
                env[done] = True
                if phase in (states.M_RUN_DUNLOAD, states.M_RUN_DKEEP, states.M_RUN_DLOAD):
                    env["PrimaryIsPunch"] = False
                row(env, "KeepPunch", 3)
                env["Retain_KeepPunchList"][3, 10] = "1"
                env["Retain_KeepPunchListNew"][3, 6] = "200"
                self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_unchanged_drag_keep_stays_in_keep_phase(self):
        env = fixture()
        env["Trigger"] = True
        row(env, "KeepPunch", 3)
        env["Retain_KeepPunchList"][3, 10] = "1"
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PKEEP)

    def test_missing_drag_target_routes_to_relocate_for_validation(self):
        env = fixture()
        env["Trigger"] = True
        row(env, "KeepPunch", 3)
        env["Retain_KeepPunchList"][3, 10] = "1"
        env["Retain_KeepPunchListNew"][3, 6] = ""
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_direct_keep_move_without_drag_uses_keeping(self):
        env = fixture()
        env["Trigger"] = True
        row(env, "KeepPunch", 3)
        env["Retain_KeepPunchListNew"][3, 6] = "200"
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PKEEP)

    def test_no_shared_punch_uses_legacy_drag_sequence(self):
        env = fixture()
        env["Trigger"] = True
        row(env, "UnloadPunch", 2, "1")
        row(env, "LoadPunch", 4, "1")
        row(env, "LoadPunch", 9, "0")
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PDRAGGING)
        env["PDraggingDone"] = True
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PDRAGGING_LOAD)
        env["PDraggingLoadDone"] = True
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PLOAD)

    def test_die_completion_then_relocate(self):
        for phase, done in ((states.M_RUN_DUNLOAD, "DUnloadDone"),
                            (states.M_RUN_DKEEP, "DKeepDone"),
                            (states.M_RUN_DLOAD, "DLoadDone")):
            with self.subTest(phase=phase):
                env = fixture(phase)
                env["PrimaryIsPunch"] = False
                env[done] = True
                row(env, "KeepPunch", 3)
                row(env, "LoadPunch", 8, "1")
                self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_relocate_done_skips_keeping_and_runs_direct_load(self):
        env = fixture(states.M_RUN_PRELOCATE)
        env["PRelocateDone"] = True
        row(env, "KeepPunch", 3)
        row(env, "LoadPunch", 8, "0")
        result = step(env)
        self.assertEqual(result["CurrentPhase"], states.M_RUN_PLOAD)
        self.assertFalse(result["Error"])

    def test_relocate_done_rejects_pending_drag_and_latches_error(self):
        for name in ("LoadPunch", "UnloadPunch"):
            with self.subTest(name=name):
                env = fixture(states.M_RUN_PRELOCATE)
                env["PRelocateDone"] = True
                row(env, name, 5, "1")
                result = step(env)
                self.assertTrue(result["Error"])
                self.assertEqual(result["CurrentPhase"], states.M_RUN_PRELOCATE)
                env["PRelocateDone"] = False
                env["Trigger"] = True
                result = step(env)
                self.assertTrue(result["Error"])
                self.assertFalse(result["PRelocateStartCmd"])
                env["Cycle_Force_Stop"] = True
                result = step(env)
                self.assertFalse(result["Error"])
                self.assertEqual(result["CurrentPhase"], states.M_IDLE)

    def test_relocate_done_continues_to_pending_die(self):
        env = fixture(states.M_RUN_PRELOCATE)
        env["PRelocateDone"] = True
        row(env, "KeepPunch")
        row(env, "UnloadDie")
        result = step(env)
        self.assertTrue(result["PrimaryDone"])
        self.assertEqual(result["CurrentPhase"], states.M_RUN_DUNLOAD)

    def test_relocate_done_without_remaining_work_finishes(self):
        env = fixture(states.M_RUN_PRELOCATE)
        env["PRelocateDone"] = True
        row(env, "KeepPunch")
        self.assertEqual(step(env)["CurrentPhase"], states.M_DONE)

    def test_rotation_change_routes_both_modes_at_every_entry_point(self):
        cases = [(states.M_IDLE, "Trigger"),
                 (states.M_RUN_PUNLOAD_DIRECT, "PUnloadDirectDone"),
                 (states.M_RUN_DUNLOAD, "DUnloadDone"),
                 (states.M_RUN_DKEEP, "DKeepDone"),
                 (states.M_RUN_DLOAD, "DLoadDone")]
        for phase, done in cases:
            for drawer in ("1", "4"):
                for old, new in (("0", "1"), ("1", "0")):
                    with self.subTest(phase=phase, drawer=drawer, old=old, new=new):
                        env = fixture(phase)
                        env[done] = True
                        if phase in (states.M_RUN_DUNLOAD, states.M_RUN_DKEEP, states.M_RUN_DLOAD):
                            env["PrimaryIsPunch"] = False
                        row(env, "KeepPunch", 3)
                        env["Retain_KeepPunchList"][3, 10] = drawer
                        env["Retain_KeepPunchList"][3, 8] = old
                        env["Retain_KeepPunchListNew"][3, 8] = new
                        result = step(env)
                        self.assertEqual(result["CurrentPhase"], states.M_RUN_PRELOCATE)
                        self.assertFalse(result["PKeepStartCmd"])

    def test_same_orientation_keeps_existing_routing(self):
        for drawer in ("1", "4"):
            for rotation in ("0", "1"):
                with self.subTest(drawer=drawer, rotation=rotation):
                    env = fixture()
                    env["Trigger"] = True
                    row(env, "KeepPunch")
                    env["Retain_KeepPunchList"][1, 10] = drawer
                    env["Retain_KeepPunchList"][1, 8] = rotation
                    env["Retain_KeepPunchListNew"][1, 8] = rotation
                    self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PKEEP)

    def test_unknown_rotation_routes_to_relocate_for_validation(self):
        for old, new in (("", ""), ("", "0"), ("1", ""), ("2", "2")):
            with self.subTest(old=old, new=new):
                env = fixture()
                env["Trigger"] = True
                row(env, "KeepPunch")
                env["Retain_KeepPunchList"][1, 8] = old
                env["Retain_KeepPunchListNew"][1, 8] = new
                self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_direct_unload_takes_priority_before_rotation(self):
        env = fixture()
        env["Trigger"] = True
        row(env, "KeepPunch", 3)
        env["Retain_KeepPunchListNew"][3, 8] = "1"
        row(env, "UnloadPunch", 5, "0")
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PUNLOAD_DIRECT)
        env["PUnloadDirectDone"] = True
        self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)

    def test_relocate_done_with_pending_rotation_latches_error(self):
        env = fixture(states.M_RUN_PRELOCATE)
        env["PRelocateDone"] = True
        row(env, "KeepPunch")
        env["Retain_KeepPunchListNew"][1, 8] = "1"
        row(env, "LoadPunch", 2, "0")
        result = step(env)
        self.assertTrue(result["Error"])
        self.assertEqual(result["ErrorText"], "Relocate done with pending rotation")
        self.assertEqual(result["CurrentPhase"], states.M_RUN_PRELOCATE)
        self.assertFalse(result["PLoadStartCmd"])
        env["PRelocateDone"] = False
        env["Trigger"] = True
        result = step(env)
        self.assertTrue(result["Error"])
        self.assertFalse(result["PRelocateStartCmd"])
        env["Cycle_Force_Stop"] = True
        self.assertFalse(step(env)["Error"])

    def test_relocate_done_after_rotation_continues_to_direct_load(self):
        env = fixture(states.M_RUN_PRELOCATE)
        env["PRelocateDone"] = True
        row(env, "KeepPunch")
        env["Retain_KeepPunchList"][1, 8] = "1"
        env["Retain_KeepPunchListNew"][1, 8] = "1"
        row(env, "LoadPunch", 2, "0")
        result = step(env)
        self.assertFalse(result["Error"])
        self.assertEqual(result["CurrentPhase"], states.M_RUN_PLOAD)

    def test_punchchanger_v16_rotation_lists_route_to_relocate(self):
        for drawer in (1, 4):
            with self.subTest(drawer=drawer):
                changer_env = changer.fixture()
                changer.punch(changer_env, 1, drawer, 1, "0", target_rot="1")
                changer_result = changer.RUN(changer_env)
                self.assertFalse(changer_result["Error"])
                env = fixture()
                env["Trigger"] = True
                for name in ("Retain_KeepPunchList", "Retain_KeepPunchListNew",
                             "Retain_UnloadPunchList", "Retain_LoadPunchList"):
                    env[name] = changer_env[name]
                self.assertEqual(step(env)["CurrentPhase"], states.M_RUN_PRELOCATE)


if __name__ == "__main__":
    unittest.main()
