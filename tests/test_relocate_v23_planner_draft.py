"""Isolated planner draft checks; not CODESYS, PLC, or machine validation."""

import re
import random
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tests"))
from test_v21_rotation_planner import Matrix, Tool, compile_st_subset, fixture

source = (ROOT / "DRAFT_v23_Punch_Relocate.txt").read_text()
fragment = source.split("(* BEGIN V23 CLEARANCE EXPANSION *)")[1]
fragment = fragment.split("(* END V23 CLEARANCE EXPANSION *)")[0]
fragment = re.sub(r"\(\*.*?\*\)", "", fragment, flags=re.S)
scope = {"MIN": min, "MAX": max, "INT_TO_LREAL": float}
exec(compile_st_subset(fragment), scope)
full_fragment = source.split("(* V20 physical operation planning. *)", 1)[1]
full_fragment = full_fragment.split("      IF NOT VValid THEN\n        PlanValid := FALSE", 1)[0]
full_fragment = re.sub(r"\(\*.*?\*\)", "", full_fragment, flags=re.S)
full_scope = {"MIN": min, "MAX": max, "ABS": abs, "INT_TO_LREAL": float}
exec(compile_st_subset(full_fragment), full_scope)


def expand(positions, operations, lower=0, upper=1000, direct=()):
    env = {
        "VValid": True, "VLower": lower, "VUpper": upper,
        "VOpCount": len(operations), "CValid": [False] * 3,
        "CCount": [0] * 3, "CChain": Matrix(2, 30, 0),
    }
    for name in ("VOpKind", "VOpTool", "VOpZ", "VOpInsertZ",
                 "CBaseKind", "CBaseTool", "CBaseZ"):
        env[name] = [0] * 91
    for name in ("VSimPresent", "VOldPresent", "VDirect", "VWidth",
                 "VOldZ", "VSimLeft", "VSimRight", "CTestLeft", "CTestRight"):
        env[name] = [0] * 31
    for i, pos in enumerate(positions, 1):
        env["VOldPresent"][i] = True
        env["VOldZ"][i] = pos
        env["VWidth"][i] = 100
        env["VDirect"][i] = i in direct
    for i, (kind, tool, z) in enumerate(operations, 1):
        env["VOpKind"][i], env["VOpTool"][i], env["VOpZ"][i] = kind, tool, z
    env.update(scope["preflight"](env))
    result = [(env["VOpKind"][i], env["VOpTool"][i],
               env["VOpZ"][i], env["VOpInsertZ"][i])
              for i in range(1, env["VOpCount"] + 1)]
    return env, result


class RelocateExpansionDraftTests(unittest.TestCase):
    def full_plan(self, tools, rotating=()):
        env = fixture(tools, set())
        env["VRotationNeeded"] = [False] * 31
        for i in rotating:
            env["VRotationNeeded"][i] = True
        env["CValid"], env["CCount"] = [False] * 3, [0] * 3
        env["CChain"] = Matrix(2, 30, 0)
        for name in ("VOpKind", "VOpTool", "VOpZ", "VOpInsertZ",
                     "CBaseKind", "CBaseTool", "CBaseZ"):
            env[name] = [0] * 91
        env["CTestLeft"], env["CTestRight"] = [0] * 31, [0] * 31
        env.update(full_scope["preflight"](env))
        ops = [(env["VOpKind"][i], env["VOpTool"][i],
                env["VOpZ"][i], env["VOpInsertZ"][i])
               for i in range(1, env["VOpCount"] + 1)]
        return env, ops

    def test_existing_planner_and_expansion_together_for_direct_rotation(self):
        tools = [Tool("source", 4, 1, 100, 300, 300),
                 Tool("left", 1, 1, 100, 200, 200),
                 Tool("right", 2, 1, 100, 400, 400)]
        env, ops = self.full_plan(tools, rotating=(1,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(10, 2, 195, 195), (7, 1, 300, 298), (11, 2, 200, 200)])

    def test_full_planner_randomized_physical_sequences(self):
        rng = random.Random(23)
        accepted = 0
        for _ in range(500):
            count = rng.randint(1, 5)
            old = rng.sample(range(100, 901, 100), count)
            new = rng.sample(range(100, 901, 100), count)
            drawers = rng.sample([1, 2, 3, 4, 5, 8, 12], count)
            tools = [Tool(str(i), drawers[i], 1, 100, old[i], new[i])
                     for i in range(count)]
            rotating = [i + 1 for i in range(count) if rng.choice((True, False))]
            env, ops = self.full_plan(tools, rotating)
            if not env["VValid"]:
                self.assertEqual(ops, [])
                continue
            accepted += 1
            present = {i + 1: value for i, value in enumerate(old)}
            for kind, i, target, insert in ops:
                tool = tools[i - 1]
                if kind in (2, 3):
                    self.assertIn(i, present)
                    del present[i]
                    continue
                if kind in (8, 9, 10, 11):
                    self.assertIn(i, present)
                    self.assertAlmostEqual(abs(target - present[i]), 5)
                    left = min(target, present[i]) - tool.width / 2
                    right = max(target, present[i]) + tool.width / 2
                elif kind in (1, 5, 7) and tool.direct:
                    self.assertIn(i, present)
                    self.assertIn(round(insert - target), (-2, 0, 2))
                    left = min(insert, target) - tool.width / 2
                    right = max(insert, target) + tool.width / 2
                else:
                    left, right = tool.interval(target)
                self.assertGreaterEqual(left, 0)
                self.assertLessEqual(right, 1000)
                for other, pos in present.items():
                    if other != i:
                        other_left, other_right = tools[other - 1].interval(pos)
                        self.assertFalse(left < other_right and right > other_left,
                                         (tools, ops, kind, i, other))
                present[i] = target
            self.assertEqual(present, {i + 1: value for i, value in enumerate(new)})
        self.assertGreater(accepted, 50)

    def test_source_forces_other_side(self):
        env, ops = expand([300, 400, 600, 700], [(5, 1, 500)], direct=(1, 3))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(10, 4, 705, 705), (8, 3, 605, 605),
                               (5, 1, 500, 502), (9, 3, 600, 600),
                               (11, 4, 700, 700)])

    def test_no_neighbors_and_one_sided_neighbors(self):
        for positions, insert in (([100], 500), ([100, 400], 502), ([100, 600], 498)):
            with self.subTest(positions=positions):
                env, ops = expand(positions, [(5, 1, 500)], direct=(1,))
                self.assertTrue(env["VValid"])
                self.assertEqual(ops, [(5, 1, 500, insert)])

    def test_unavailable_both_sides(self):
        env, _ = expand([300, 400, 600], [(5, 1, 500)],
                        lower=200, upper=650, direct=(1,))
        self.assertFalse(env["VValid"])

    def test_later_operation_sees_earlier_final_position(self):
        env, ops = expand([100, 400, 800], [(5, 1, 500), (5, 3, 600)],
                          direct=(1, 3))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops[0], (5, 1, 500, 502))
        self.assertEqual(ops[1], (5, 3, 600, 602))

    def test_capacity_limit_for_expanded_operations(self):
        operations = [(7, 1, 500)] * 30
        env, ops = expand([100, 400, 600], operations, direct=(1,))
        self.assertTrue(env["VValid"])
        self.assertEqual(len(ops), 90)
        env, _ = expand([100, 400, 600], operations + [(7, 1, 500)], direct=(1,))
        self.assertFalse(env["VValid"])

    def test_buffer_and_rotation_operations_receive_offsets(self):
        for kind in (1, 5, 7):
            with self.subTest(kind=kind):
                env, ops = expand([100, 400], [(kind, 1, 500)], direct=(1,))
                self.assertTrue(env["VValid"])
                self.assertEqual(ops, [(kind, 1, 500, 502)])

    def test_exact_five_gap_requires_no_offset(self):
        env, ops = expand([100, 395], [(5, 1, 500)], direct=(1,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(5, 1, 500, 500)])


if __name__ == "__main__":
    unittest.main()
