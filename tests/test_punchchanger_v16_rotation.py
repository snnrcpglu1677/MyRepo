"""V16 Structured Text subset tests; not a CODESYS or machine validation."""
import inspect
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

import test_v21_rotation_planner as support


SOURCE = (Path(__file__).resolve().parents[1] / "v16_PunchChanger.txt").read_text()


def build_runner():
    compiler = inspect.getsource(support.compile_st_subset)
    compiler = compiler.replace(
        'if s in ("END_IF;", "END_FOR;"):',
        'if s in ("END_IF;", "END_FOR;", "END_WHILE;"):',
    ).replace(
        'expected = "if" if s == "END_IF;" else "for"',
        'expected = {"END_IF;": "if", "END_FOR;": "for", "END_WHILE;": "while"}[s]',
    ).replace(
        'elif s.startswith("FOR "):',
        '''elif s.startswith("WHILE "):
            result = "while " + expression(s[6:-3]) + ":"
            control.append(["while"])
        elif s == ";":
            result = "pass"
        elif s.startswith("FOR "):''',
    )
    namespace = {"re": re, "expression": support.expression}
    exec(compiler, namespace)
    body = SOURCE[SOURCE.index("(* Abort:"):]
    body = re.sub(r"\(\*.*?\*\)", "", body, flags=re.S)
    body = re.sub(r"//[^\n]*", "", body)
    scope = {
        "ABS": abs, "MAX": max, "LEN": len,
        "MID": lambda value, n, start: value[start - 1:start - 1 + n],
        "STRING_TO_REAL": float, "STRING_TO_LREAL": float,
        "STRING_TO_INT": int, "REAL_TO_LREAL": float,
        "INT_TO_STRING": str, "REAL_TO_STRING": str,
        "CONCAT": lambda a, b: a + b,
        "PPackageState": SimpleNamespace(INVALID=0, PARTIAL_CHANGE=1),
        "PNextActionHint": SimpleNamespace(INVALID_ABORT=0, NO_ACTION=1, ACTION_REQUIRED=2),
        "PIndexStatus": SimpleNamespace(SAME=0, DIFF=1),
    }
    exec(namespace["compile_st_subset"](body), scope)
    return scope["preflight"]


RUN = build_runner()


def fixture():
    env = {"Abbort": False, "Unload": False, "Trigger": True}
    declarations = SOURCE[:SOURCE.index("(* ============================================================ *)")]
    for name in re.findall(r"^\s*(\w+)\s*:\s*ARRAY\s*\[\s*1\.\.15\s*\]", declarations, re.M | re.I):
        env[name] = [0] * 16
    for name in ("usedSlot", "usedSlotOld", "PunchUsed"):
        env[name] = support.Matrix(16, 15, False)
    for name in ("PunchLength", "PunchPosition", "PunchHorn", "PunchHoleOffset"):
        env[name] = support.Matrix(16, 15, 0)
    for name in ("PFields", "PFields_Old", "Retain_UnloadPunchList",
                 "Retain_ATCUnloadPunchList", "Retain_LoadPunchList",
                 "Retain_ATCLoadPunchList", "Retain_KeepPunchList",
                 "Retain_KeepPunchListNew", "Retain_RelocatePunchList"):
        env[name] = support.Matrix(15, 12)
    env["SPunchDrawerNo"] = [0] * 21
    env["SPunchIndex"] = [0] * 21
    env["pDrawerName"] = [""] * 17
    env["pDrawerName"][1] = "A"
    env["pDrawerName"][4] = "B"
    env["eps"] = .001
    return env


def punch(env, row, drawer, slot, rot, z="100", target_rot=None):
    name = env["pDrawerName"][drawer]
    for col, value in ((3, name), (6, z), (7, "40"), (8, rot),
                       (9, "0"), (10, str(drawer)), (11, str(slot))):
        env["PFields_Old"][row, col] = value
    env["PunchLength"][drawer, slot] = 40
    env["PunchUsed"][drawer, slot] = True
    if target_rot is not None:
        for col, value in ((3, name), (6, z), (7, "40"),
                           (8, target_rot), (9, "0")):
            env["PFields"][row, col] = value


class RotationTests(unittest.TestCase):
    def test_both_directions_and_both_transport_modes(self):
        for drawer in (1, 4):
            for old, new in (("0", "1"), ("1", "0")):
                with self.subTest(drawer=drawer, old=old, new=new):
                    env = fixture()
                    punch(env, 1, drawer, 1, old, target_rot=new)
                    result = RUN(env)
                    self.assertFalse(result["Error"])
                    self.assertEqual(env["Retain_KeepPunchList"][1, 8], old)
                    self.assertEqual(env["Retain_KeepPunchListNew"][1, 8], new)
                    self.assertEqual(env["Retain_RelocatePunchList"][1, 8], old)
                    self.assertEqual(result["NextActionHint"], 2)
                    self.assertEqual(env["Retain_UnloadPunchList"][1, 3], "")
                    self.assertEqual(env["Retain_LoadPunchList"][1, 3], "")
                    self.assertEqual(env["PFields_Old"][1, 8], old)

    def test_matching_direction_preferred_over_first_old_record(self):
        env = fixture()
        punch(env, 1, 4, 1, "0", target_rot="1")
        punch(env, 2, 4, 2, "1", z="200", target_rot="0")
        result = RUN(env)
        self.assertFalse(result["Error"])
        self.assertEqual(env["NewMatchedToOld"][1:3], [2, 1])

    def test_drag_slot_order_can_override_orientation_preference(self):
        env = fixture()
        punch(env, 1, 1, 1, "1", z="100", target_rot="1")
        punch(env, 2, 1, 2, "0", z="200", target_rot="0")
        env["PFields"][1, 6] = "200"
        env["PFields"][2, 6] = "100"
        result = RUN(env)
        self.assertFalse(result["Error"])
        self.assertEqual(env["NewMatchedToOld"][1:3], [2, 1])
        self.assertEqual(env["Retain_RelocatePunchList"][1, 3], "A")
        self.assertEqual(env["Retain_RelocatePunchList"][2, 3], "A")

    def test_combined_drag_keep_and_load_can_have_different_target_rotations(self):
        env = fixture()
        punch(env, 1, 1, 4, "0", z="100", target_rot="1")
        env["PunchLength"][1, 3] = 40
        for col, value in ((3, "A"), (6, "200"), (7, "40"),
                           (8, "0"), (9, "0")):
            env["PFields"][2, col] = value
        result = RUN(env)
        self.assertFalse(result["Error"])
        self.assertEqual(env["NewMatchedToOld"][1:3], [0, 1])
        self.assertEqual(env["Retain_LoadPunchList"][1, 8], "1")
        self.assertEqual(env["Retain_LoadPunchList"][1, 11], "3")
        self.assertEqual(env["Retain_KeepPunchList"][1, 8], "0")
        self.assertEqual(env["Retain_KeepPunchListNew"][1, 8], "0")

    def test_different_horn_does_not_match_old_punch(self):
        env = fixture()
        punch(env, 1, 4, 1, "0", target_rot="1")
        env["PFields"][1, 9] = "1"
        env["PunchLength"][4, 2] = 40
        env["PunchHorn"][4, 2] = 1
        result = RUN(env)
        self.assertFalse(result["Error"])
        self.assertEqual(env["Retain_KeepPunchList"][1, 3], "")
        self.assertEqual(env["Retain_UnloadPunchList"][1, 11], "1")
        self.assertEqual(env["Retain_LoadPunchList"][1, 11], "2")

    def test_atc_unload_rotation_matches_physical_row_on_both_paths(self):
        for unload in (False, True):
            for old in ("0", "1"):
                with self.subTest(unload=unload, old=old):
                    env = fixture()
                    env["Unload"] = unload
                    env["Trigger"] = not unload
                    punch(env, 3, 1, 1, old)
                    result = RUN(env)
                    self.assertFalse(result["Error"])
                    self.assertEqual(env["Retain_UnloadPunchList"][1, 8], old)
                    self.assertEqual(env["Retain_ATCUnloadPunchList"][1, 8], old)
                    self.assertEqual(env["Retain_ATCUnloadPunchList"][1, 12], "3")

    def test_sorted_unloads_keep_rotation_with_source_row(self):
        for unload in (False, True):
            with self.subTest(unload=unload):
                env = fixture()
                env["Unload"] = unload
                env["Trigger"] = not unload
                punch(env, 1, 4, 1, "1")
                punch(env, 3, 1, 1, "0")
                result = RUN(env)
                self.assertFalse(result["Error"])
                self.assertEqual(
                    [(env["Retain_ATCUnloadPunchList"][i, 12],
                      env["Retain_ATCUnloadPunchList"][i, 8]) for i in (1, 2)],
                    [("3", "0"), ("1", "1")],
                )

    def test_unknown_physical_or_requested_rotation_is_rejected(self):
        for unload, old, new in ((True, "", None), (False, "", "0"),
                                 (False, "0", ""), (False, "0", "2")):
            with self.subTest(unload=unload, old=old, new=new):
                env = fixture()
                env["Unload"] = unload
                env["Trigger"] = not unload
                punch(env, 1, 4, 1, old, target_rot=new)
                result = RUN(env)
                self.assertTrue(result["Error"])
                self.assertFalse(result["ValidityFlag"])

    def test_same_orientation_at_same_position_requires_no_action(self):
        env = fixture()
        punch(env, 1, 1, 1, "1", target_rot="1")
        result = RUN(env)
        self.assertFalse(result["Error"])
        self.assertEqual(result["NextActionHint"], 1)
        self.assertEqual(env["Retain_RelocatePunchList"][1, 3], "")


if __name__ == "__main__":
    unittest.main()
