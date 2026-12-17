"""V21 planner ST-subset simulation, not CODESYS or machine validation.

Run from the repository root: python3 -m unittest discover -s tests -v
"""
import random
import re
import unittest
from dataclasses import dataclass
from pathlib import Path


def expression(text):
    text = text.replace("<>", "!=")
    text = re.sub(r"(?<![<>!=])=(?!=)", "==", text)
    for st, py in (("AND", "and"), ("OR", "or"), ("NOT", "not"),
                   ("TRUE", "True"), ("FALSE", "False")):
        text = re.sub(r"\b" + st + r"\b", py, text, flags=re.I)
    return text


def compile_st_subset(text):
    output = ["def preflight(env):", "  globals().update(env)"]
    for name in sorted(set(re.findall(r"^\s*(\w+)\s*:=", text, flags=re.M))):
        output.append(f"  {name} = env.get('{name}', 0)")
    indent = 1
    pending = ""
    control = []
    case_number = 0
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        pending = (pending + " " + line).strip()
        if not (pending.endswith(";") or pending.endswith(" THEN") or
                pending.endswith(" DO") or pending.endswith(" OF") or
                pending.endswith(":") or pending == "ELSE"):
            continue
        s, pending = pending, ""
        if s in ("END_IF;", "END_FOR;"):
            expected = "if" if s == "END_IF;" else "for"
            assert control.pop()[0] == expected
            indent -= 1
            continue
        if s == "END_CASE;":
            kind, _, started = control.pop()
            assert kind == "case" and started
            indent -= 1
            continue
        if s.startswith("CASE ") and s.endswith(" OF"):
            case_number += 1
            name = f"__case_{case_number}"
            output.append("  " * indent + name + " = " + expression(s[5:-3]))
            control.append(["case", name, False])
            continue
        if re.fullmatch(r"\d+(?:\s*,\s*\d+)*:", s):
            assert control and control[-1][0] == "case"
            case = control[-1]
            if case[2]:
                indent -= 1
            prefix = "elif" if case[2] else "if"
            case[2] = True
            values = tuple(int(x.strip()) for x in s[:-1].split(","))
            output.append("  " * indent + f"{prefix} {case[1]} in {values!r}:")
            indent += 1
            continue
        if s.startswith("ELSIF "):
            assert control and control[-1][0] == "if"
            indent -= 1
            result = "elif " + expression(s[6:-5]) + ":"
        elif s == "ELSE":
            indent -= 1
            result = "else:"
        elif s.startswith("IF "):
            result = "if " + expression(s[3:-5]) + ":"
            control.append(["if"])
        elif s.startswith("FOR "):
            m = re.fullmatch(r"FOR\s+(\w+)\s*:=\s*(.*?)\s+TO\s+(.*?)(?:\s+BY\s+(-?\d+))?\s+DO", s)
            if not m:
                raise ValueError(s)
            var, start, end, step = m.groups()
            step = int(step or "1")
            result = f"for {var} in range({expression(start)}, ({expression(end)}) + ({1 if step > 0 else -1}), {step}):"
            control.append(["for"])
        elif s == "EXIT;":
            result = "break"
        elif s == "RETURN;":
            result = "return locals()"
        else:
            if ":=" not in s:
                raise ValueError(s)
            lhs, rhs = s[:-1].split(":=", 1)
            result = lhs.strip() + " = " + expression(rhs.strip())
        output.append("  " * indent + result)
        if result.endswith(":"):
            indent += 1
    if pending or indent != 1 or control:
        raise ValueError((pending, indent, control))
    output.append("  return locals()")
    return "\n".join(output)


class Matrix:
    def __init__(self, rows, columns, default=""):
        self.values = [[default for _ in range(columns + 1)] for _ in range(rows + 1)]

    def __getitem__(self, key):
        i, j = key
        return self.values[i][j]

    def __setitem__(self, key, value):
        i, j = key
        self.values[i][j] = value


@dataclass(frozen=True)
class Tool:
    identity: str
    drawer: int
    slot: int
    width: float
    old_z: float | None
    new_z: float | None

    @property
    def direct(self):
        return self.drawer in (4, 8, 12, 16)

    def interval(self, z):
        return z - self.width / 2, z + self.width / 2


def fixture(tools, stored, lower=0, upper=1000):
    env = {"VLower": lower, "VUpper": upper, "VGap": 0, "VEps": .01,
           "VStored": Matrix(16, 15, False)}
    for name in ("VOldPresent", "VFinalPresent", "VDirect", "VSelected",
                 "VSlide", "VSlidePending", "VSlideSimPresent",
                 "VIncoming", "VMovingDirect", "VSimPresent", "VProcessed"):
        env[name] = [False] * 31
    for name in ("VDrawer", "VSlot", "VWidth", "VOldZ", "VFinalZ", "VSimLeft",
                 "VSimRight", "VSlideSimLeft", "VSlideSimRight",
                 "VFinalLeft", "VFinalRight"):
        env[name] = [0] * 31
    for name in ("VOpKind", "VOpTool", "VOpZ"):
        env[name] = [0] * 46
    env["VSlideOrder"] = [0] * 31
    for d, s in stored:
        env["VStored"][d, s] = True
    for i, t in enumerate(tools, 1):
        env["VDrawer"][i], env["VSlot"][i], env["VWidth"][i] = t.drawer, t.slot, t.width
        env["VDirect"][i] = t.direct
        if t.old_z is not None:
            env["VOldPresent"][i], env["VOldZ"][i] = True, t.old_z
        if t.new_z is not None:
            env["VFinalPresent"][i], env["VFinalZ"][i] = True, t.new_z
    return env


SOURCE = (Path(__file__).resolve().parents[1] / "v22_Punch_Relocate.txt").read_text()
fragment = SOURCE.split("(* V20 physical operation planning. *)", 1)[1]
fragment = fragment.split("      IF NOT VValid THEN\n        PlanValid := FALSE", 1)[0]
fragment = re.sub(r"\(\*.*?\*\)", "", fragment, flags=re.S)
scope = {"MAX": max, "MIN": min, "ABS": abs}
exec(compile_st_subset(fragment), scope)
run = scope["preflight"]


def plan(tools, rotating=(), stored=()):
    env = fixture(tools, set(stored))
    env["VRotationNeeded"] = [False] * 31
    for i in rotating:
        env["VRotationNeeded"][i] = True
    env.update(run(env))
    return env, [(env["VOpKind"][i], env["VOpTool"][i])
                 for i in range(1, env["VOpCount"] + 1)]


class RotationPlanTests(unittest.TestCase):
    def test_three_drag_punches_swap_with_shared_drawer_and_rotation(self):
        tools = [Tool("A", 1, 3, 255, 150, None),
                 Tool("B", 2, 4, 200, 400, 700),
                 Tool("C", 1, 4, 255, 650, 400)]
        env, ops = plan(tools, rotating=(3,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(3, 1), (2, 2), (2, 3), (4, 2), (4, 3)])
        self.assertEqual([env["VOpZ"][i] for i in (4, 5)], [700, 400])

    def test_drag_rotation_without_drawer_cycle(self):
        for old, new in ((300, 300), (300, 400), (400, 300)):
            with self.subTest(old=old, new=new):
                env, ops = plan([Tool("A", 1, 1, 40, old, new)], rotating=(1,))
                self.assertTrue(env["VValid"])
                self.assertEqual(ops, [(7, 1)])

    def test_unchanged_rotation_does_not_create_rotation_operation(self):
        env, ops = plan([Tool("A", 1, 1, 40, 300, 300)])
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [])
        env, ops = plan([Tool("A", 1, 1, 40, 300, 400)])
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(6, 1)])

    def test_drag_rotation_blocker_temporarily_unloaded(self):
        tools = [Tool("A", 1, 1, 40, 100, 100),
                 Tool("B", 2, 1, 40, 300, 300)]
        env, ops = plan(tools, rotating=(2,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(2, 1), (7, 2), (4, 1)])

    def test_direct_stationary_rotation_no_buffer(self):
        env, ops = plan([Tool("D", 4, 1, 40, 300, 300)], rotating=(1,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(7, 1)])

    def test_direct_moving_rotation_after_buffer(self):
        env, ops = plan([Tool("D", 4, 1, 40, 300, 400)], rotating=(1,))
        self.assertTrue(env["VValid"])
        self.assertEqual(ops, [(1, 1), (7, 1)])

    def test_blocked_drag_sweep_still_uses_unload_load(self):
        tools = [Tool("A", 1, 1, 40, 200, 400),
                 Tool("B", 2, 1, 40, 400, 200)]
        env, ops = plan(tools, rotating=(1,))
        self.assertTrue(env["VValid"])
        self.assertIn((2, 1), ops)
        self.assertIn((4, 1), ops)
        self.assertNotIn((7, 1), ops)

    def test_plans_preserve_drag_access_and_rotation_direction(self):
        rng = random.Random(21)
        for _ in range(500):
            count = rng.randint(1, 4)
            old = rng.sample([100, 250, 400, 550], count)
            new = rng.sample([100, 250, 400, 550], count)
            drawers = rng.sample([1, 2, 3, 4], count)
            tools = [Tool(str(i), drawers[i], 1, 40, old[i], new[i])
                     for i in range(count)]
            rotating = {i + 1 for i in range(count) if rng.choice((True, False))}
            env, ops = plan(tools, rotating=rotating)
            if not env["VValid"]:
                continue
            present = {i + 1: old[i] for i in range(count)}
            changed = set()
            temporarily_unloaded = set()
            for n, (kind, i) in enumerate(ops, 1):
                tool = tools[i - 1]
                target = env["VOpZ"][n]
                if kind in (2, 3):
                    self.assertFalse(any(j != i and z < present[i] for j, z in present.items()),
                                     (tools, rotating, ops))
                    present.pop(i)
                    temporarily_unloaded.add(i)
                elif kind == 4:
                    self.assertFalse(any(z < target + 20 for z in present.values()), (tools, rotating, ops))
                    present[i] = target
                    if i in rotating:
                        changed.add(i)
                else:
                    if kind == 7 and not tool.direct:
                        right = max(present[i], target) + 20
                        self.assertFalse(any(j != i and z - 20 < right
                                             for j, z in present.items()),
                                         (tools, rotating, ops))
                    present[i] = target
                    if kind == 7:
                        self.assertIn(i, rotating)
                        changed.add(i)
                items = list(present.items())
                for pos, (j, z) in enumerate(items):
                    for other, zz in items[pos + 1:]:
                        self.assertGreaterEqual(abs(z - zz), 40, (tools, rotating, ops, j, other))
            self.assertEqual(present, {i + 1: new[i] for i in range(count)})
            self.assertEqual(changed, rotating)


if __name__ == "__main__":
    unittest.main()
