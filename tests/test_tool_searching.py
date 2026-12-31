"""Focused ST-fragment checks; these do not replace CODESYS or machine tests."""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "Tool_Searching_v2.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def run_st(fragment, env):
    namespace = {}
    exec(compile_st_subset(fragment), namespace)
    env.update(namespace["preflight"](env))


def state_body(name):
    match = re.search(
        rf"(?ms)^  Tool_Searcing_SubStates\.{name}:\n"
        r"(.*?)(?=^  Tool_Searcing_SubStates\.\w+:|^END_CASE;)",
        SOURCE,
    )
    if not match:
        raise AssertionError(name)
    return match.group(1)


def environment():
    axis = lambda: SimpleNamespace(ActualPos=100.0, AxisTravelRequestAbs=True,
                                   AxisAutoSetVelocity=20.0)
    return {
        "State": "TS_Z_SCAN_POSITIVE_WAIT",
        "Tool_Searcing_SubStates": Names(),
        "EN_Axes": SimpleNamespace(ATC_Z="Z", ATC_DX="DX", ATC_DR="DR"),
        "arAxes": {"Z": axis(), "DX": axis(), "DR": axis()},
        "Fmsc_PLC_IO": SimpleNamespace(Shuttle_Pin1_Inside=False,
                                      Shuttle_Pin1_Move_Inside_Valve=True,
                                      Shuttle_Pin1_Move_Outside_Valve=True),
        "Retain_ZParameters": [0, 100],
        "Retain_GeneralParameters": [0] * 11 + [10],
        "TO_LREAL": float,
        "Abbort": True,
        "Punch_Trig": SimpleNamespace(Q=False),
        "Die_Trig": SimpleNamespace(Q=False),
        "IsPunch": True,
        "Done": True,
        "Error": True,
        "Searcing_Jog_Plus": True,
        "Searcing_Jog_Minus": True,
        **{name: 42.0 for name in
           ("Z_Start", "DX_Pick", "DR_Pick", "Z_Center", "Z_Detect", "Z_Pin1_Target")},
    }


class ToolSearchingTests(unittest.TestCase):
    def test_abort_resets_then_new_pulse_requires_pin1_confirmation(self):
        abort = SOURCE.split("IF Abbort THEN", 1)[1].split(
            "\nPin1_Out_Timer(IN := (State", 1)[0]
        abort = "IF Abbort THEN" + abort
        self.assertIn("Pin1_Out_Timer(IN := FALSE, PT := T#3S);", abort)
        abort = abort.replace("  Pin1_Out_Timer(IN := FALSE, PT := T#3S);\n", "")
        env = environment()
        run_st(abort, env)
        self.assertEqual(env["State"], "TS_IDLE")
        for name in ("IsPunch", "Done", "Error", "Searcing_Jog_Plus",
                     "Searcing_Jog_Minus", "Z_Start", "DX_Pick", "DR_Pick",
                     "Z_Center", "Z_Detect", "Z_Pin1_Target"):
            self.assertFalse(env[name], name)
        self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))
        self.assertFalse(env["Fmsc_PLC_IO"].Shuttle_Pin1_Move_Inside_Valve)
        self.assertFalse(env["Fmsc_PLC_IO"].Shuttle_Pin1_Move_Outside_Valve)

        env["Abbort"] = False
        env["Die_Trig"].Q = True
        for state in ("TS_IDLE", "TS_INIT", "TS_PIN1_INSIDE_CMD"):
            self.assertEqual(env["State"], state)
            run_st(state_body(state), env)
        self.assertEqual(env["State"], "TS_PIN1_INSIDE_WAIT")
        self.assertTrue(env["Fmsc_PLC_IO"].Shuttle_Pin1_Move_Inside_Valve)
        run_st(state_body("TS_PIN1_INSIDE_WAIT"), env)
        self.assertEqual(env["State"], "TS_PIN1_INSIDE_WAIT")
        env["Fmsc_PLC_IO"].Shuttle_Pin1_Inside = True
        run_st(state_body("TS_PIN1_INSIDE_WAIT"), env)
        self.assertEqual(env["State"], "TS_DX_SEARCH_REQ")

    def test_pin1_loss_blocks_dx_dr_requests_and_latches_error(self):
        guard = SOURCE.split("(* Pin1 inside kaybolursa", 1)[1].split("CASE State OF", 1)[0]
        guard = guard.split("*)", 1)[1]
        states = ("TS_DX_SEARCH_REQ", "TS_DX_SEARCH_WAIT", "TS_DR_SEARCH_REQ",
                  "TS_DR_SEARCH_WAIT", "TS_DR_PICK_REQ", "TS_DR_PICK_WAIT",
                  "TS_DX_PICK_REQ", "TS_DX_PICK_WAIT")
        for state in states:
            for inside in (False, True):
                with self.subTest(state=state, inside=inside):
                    env = environment()
                    env["State"] = state
                    env["Fmsc_PLC_IO"].Shuttle_Pin1_Inside = inside
                    run_st(guard, env)
                    self.assertEqual(env["State"], state if inside else "TS_ERROR")
                    for axis in ("DX", "DR"):
                        self.assertEqual(env["arAxes"][axis].AxisTravelRequestAbs, inside)


if __name__ == "__main__":
    unittest.main()
