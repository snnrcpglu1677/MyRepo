"""Sequential integration at planner/list level, with explicitly mocked workers.

The changer and state-machine ST bodies and selected loading/relocate planner
ST fragments execute. Worker completion, motion, and record writes are models,
not the actual FB scan cycles or a safety simulation.
"""
import unittest

import test_punchchanger_v16_rotation as changer
import test_state_machine_v4 as machine
import test_punch_loading_v8 as loading
from test_v21_rotation_planner import Matrix, Tool
import test_relocate_v23_planner_draft as relocate


PROGRAMS = [
    [("A", 100, "0"), ("B", 300, "0"), ("C", 500, "0")],
    [("A", 100, "0"), ("B", 300, "0"), ("C", 500, "0"), ("D", 400, "0")],
    [("A", 500, "0"), ("B", 300, "0"), ("C", 100, "0"), ("D", 400, "1")],
]


def new_changer():
    env = changer.fixture()
    for drawer, name in ((1, "A"), (4, "B"), (2, "C"), (8, "D")):
        env["pDrawerName"][drawer] = name
        env["PunchLength"][drawer, 1] = 100
        env["PunchPosition"][drawer, 1] = -100
    return env


def submit(env, program):
    env["PFields"] = Matrix(15, 12)
    for row, (name, pos, rotation) in enumerate(program, 1):
        for col, value in ((3, name), (6, str(pos)), (7, "100"),
                           (8, rotation), (9, "0")):
            env["PFields"][row, col] = value
    result = changer.RUN(env)
    if result["Error"]:
        raise AssertionError(result.get("ErrorText"))
    return result


def phase(env):
    state = machine.fixture()
    state["Trigger"] = True
    for name in ("Retain_KeepPunchList", "Retain_KeepPunchListNew",
                 "Retain_UnloadPunchList", "Retain_LoadPunchList"):
        state[name] = env[name]
    return machine.step(state)["CurrentPhase"]


def mock_completed_loads(env):
    """Model successful workers; this does not execute or validate worker ST."""
    for line in range(1, 16):
        record = env["Retain_LoadPunchList"]
        if not record[line, 3]:
            continue
        row, drawer, slot = (int(record[line, col]) for col in (12, 10, 11))
        if env["PFields_Old"][row, 3]:
            raise AssertionError("physical row is occupied")
        for col in range(1, 13):
            env["PFields_Old"][row, col] = record[line, col]
        env["PunchUsed"][drawer, slot] = True


def plan_direct_load(env, line):
    test = loading.fixture()
    for name in ("Retain_LoadPunchList", "Retain_ATCLoadPunchList",
                 "PFields", "PFields_Old", "PunchUsed", "PunchHoleOffset"):
        test[name] = env[name]
    test["Current_PunchIndex"] = line
    loading.plan(test)
    if test["LoadError"]:
        raise AssertionError(test.get("ClearanceErrorText"))
    return test


def plan_relocation(env):
    tools, rotating = [], []
    matched = env["NewMatchedToOld"]
    for old in range(1, 16):
        record = env["PFields_Old"]
        if not record[old, 3]:
            continue
        target = next((i for i in range(1, 16) if matched[i] == old), None)
        if target is None:
            new_z = None
        else:
            new_z = float(env["PFields"][target, 6])
        tools.append(Tool(record[old, 3], int(record[old, 10]), int(record[old, 11]),
                          float(record[old, 7]), float(record[old, 6]), new_z))
        if target is not None and record[old, 8] != env["PFields"][target, 8]:
            rotating.append(len(tools))
    plan, operations = relocate.RelocateExpansionDraftTests().full_plan(tools, rotating)
    if not plan["VValid"]:
        raise AssertionError("relocate physical planner rejected program")
    return tools, operations


def apply_model(env, tools, operations):
    """Apply planner operations to modeled inventory, not worker FBs."""
    rows = {env["PFields_Old"][r, 3]: r for r in range(1, 16)
            if env["PFields_Old"][r, 3]}
    for kind, tool, z, insert in operations:
        t = tools[tool - 1]
        row = rows[t.identity]
        if kind in (2, 3):
            if not env["PunchUsed"][t.drawer, t.slot]:
                raise AssertionError("unload absent punch")
            env["PunchUsed"][t.drawer, t.slot] = False
            for col in range(1, 13):
                env["PFields_Old"][row, col] = ""
        else:
            if kind == 4:
                if env["PunchUsed"][t.drawer, t.slot]:
                    raise AssertionError("load already present punch")
                env["PunchUsed"][t.drawer, t.slot] = True
                target = next(i for i in range(1, 16)
                              if env["PFields"][i, 3] == t.identity)
                for col in range(1, 13):
                    env["PFields_Old"][row, col] = env["PFields"][target, col]
                env["PFields_Old"][row, 10] = str(t.drawer)
                env["PFields_Old"][row, 11] = str(t.slot)
            env["PFields_Old"][row, 6] = str(z)
            if kind == 7:
                target = next(i for i in range(1, 16)
                              if env["PFields"][i, 3] == t.identity)
                env["PFields_Old"][row, 8] = env["PFields"][target, 8]
    # Model final row remapping by the parent FB; no PLC commit code is executed.
    final = Matrix(15, 12)
    for row in range(1, 16):
        name = env["PFields"][row, 3]
        if not name:
            continue
        physical_row = rows[name]
        if env["PFields_Old"][physical_row, 3] != name:
            raise AssertionError("modeled final punch is absent")
        for col in range(1, 13):
            final[row, col] = env["PFields_Old"][physical_row, col]
        final[row, 6] = env["PFields"][row, 6]
    env["PFields_Old"] = final


class SuccessivePrograms(unittest.TestCase):
    def test_empty_press_then_direct_clearance_then_swap_and_rotation(self):
        env = new_changer()
        submit(env, PROGRAMS[0])
        self.assertEqual(phase(env), machine.states.M_RUN_PDRAGGING_LOAD)
        self.assertEqual([env["Retain_LoadPunchList"][i, 3] for i in range(1, 4)],
                         ["A", "C", "B"])
        mock_completed_loads(env)

        submit(env, PROGRAMS[1])
        self.assertEqual(phase(env), machine.states.M_RUN_PKEEP)
        self.assertEqual(env["Retain_LoadPunchList"][1, 3], "D")
        direct = plan_direct_load(env, 1)
        self.assertEqual(direct["ClearanceInsertZ"], 398)
        self.assertEqual(direct["ClearanceShiftCount"], 1)
        self.assertEqual(env["PFields_Old"][direct["ClearanceShiftRow"][1], 3], "B")
        mock_completed_loads(env)

        submit(env, PROGRAMS[2])
        self.assertEqual(phase(env), machine.states.M_RUN_PRELOCATE)
        tools, operations = plan_relocation(env)
        self.assertEqual([(k, tools[i - 1].identity, z, insert)
                          for k, i, z, insert in operations], [
            (1, "B", 600, 602), (1, "D", 700, 702),
            (2, "A", 0, 0), (2, "C", 0, 0),
            (4, "A", 500, 500), (4, "C", 100, 100),
            (5, "B", 300, 300), (8, "B", 295, 295),
            (7, "D", 400, 398), (9, "B", 300, 300),
        ])
        kinds = [op[0] for op in operations]
        self.assertIn(2, kinds)
        self.assertIn(4, kinds)
        self.assertIn(7, kinds)
        rotation = next(op for op in operations if op[0] == 7)
        self.assertEqual(tools[rotation[1] - 1].identity, "D")
        self.assertEqual((rotation[2], rotation[3]), (400, 398))
        self.assertIn(8, kinds)
        self.assertIn(9, kinds)
        apply_model(env, tools, operations)
        self.assertEqual({env["PFields_Old"][i, 3]:
                          (float(env["PFields_Old"][i, 6]), env["PFields_Old"][i, 8])
                          for i in range(1, 5)},
                         {name: (z, rot) for name, z, rot in PROGRAMS[2]})
        repeat = submit(env, PROGRAMS[2])
        self.assertEqual(repeat["NextActionHint"], 1)

        submit(env, [("B", 300, "0"), ("C", 100, "0"), ("D", 400, "1")])
        self.assertEqual(phase(env), machine.states.M_RUN_PRELOCATE)
        tools, operations = plan_relocation(env)
        self.assertIn((3, "A"), [(kind, tools[i - 1].identity)
                                 for kind, i, _, _ in operations])
        apply_model(env, tools, operations)
        self.assertFalse(env["PunchUsed"][1, 1])
        self.assertEqual([env["PFields_Old"][i, 3] for i in range(1, 4)], ["B", "C", "D"])


if __name__ == "__main__":
    unittest.main()
