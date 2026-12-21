"""Selected Die_Loading clamp states; not a PLC or machine test."""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "Die_Loading.txt").read_text()


class Names:
    def __getattr__(self, value):
        return value


def run_state(name, env):
    match = re.search(
        r"^\s*DLoad_SH_SubState\." + name +
        r":\s*\n(.*?)(?=^\s*DLoad_SH_SubState\.\w+:|^\s{6}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"Missing state {name}")
    fragment = re.sub(r"\(\*.*?\*\)|//[^\n]*", "", match.group(1), flags=re.S)
    fragment = re.sub(r"\bEND_IF\s*$", "END_IF;", fragment, flags=re.M)
    fragment = fragment.replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    fragment = fragment.replace("ClampOn_Timer.IN", "ClampOn_Timer.IN_")
    scope = {}
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


class DieClampTests(unittest.TestCase):
    def fixture(self, state, timer, upper, lower):
        return {
            "DLoad_SH_SubState": Names(), "DLoad_SH_SubStates": state,
            "ClampOff_Timer": SimpleNamespace(IN_=False, Q=timer),
            "ClampOn_Timer": SimpleNamespace(IN_=False, Q=timer),
            "Fmsc_PLC_IO": SimpleNamespace(
                Press_Upper_Clamp_Ok=upper, Press_Lower_Clamp_Ok=lower,
                Press_Upper_ClampOn=True, Press_Lower_ClampOn=True),
        }

    def test_release_requires_elapsed_timer_and_both_feedbacks_false(self):
        name = "DLD_L17_PRESS_CLAMP_OFF_CMD"
        for timer, upper, lower in ((False, False, False), (True, True, False),
                                    (True, False, True), (True, False, False)):
            with self.subTest(timer=timer, upper=upper, lower=lower):
                env = self.fixture(name, timer, upper, lower)
                run_state(name, env)
                self.assertFalse(env["Fmsc_PLC_IO"].Press_Upper_ClampOn)
                self.assertFalse(env["Fmsc_PLC_IO"].Press_Lower_ClampOn)
                self.assertEqual(env["DLoad_SH_SubStates"],
                                 "DLD_L17_DR_INSERT_TO_PRESS_REQ"
                                 if timer and not upper and not lower else name)

    def test_close_waits_for_timer_then_both_feedbacks_true(self):
        command = "DLD_L17_PRESS_CLAMP_ON_CMD"
        for timer in (False, True):
            env = self.fixture(command, timer, False, False)
            run_state(command, env)
            self.assertTrue(env["Fmsc_PLC_IO"].Press_Upper_ClampOn)
            self.assertTrue(env["Fmsc_PLC_IO"].Press_Lower_ClampOn)
            self.assertEqual(env["DLoad_SH_SubStates"],
                             "DLD_L17_WAIT_CLAMP_OK" if timer else command)
        name = "DLD_L17_WAIT_CLAMP_OK"
        for upper, lower in ((True, False), (False, True), (True, True)):
            with self.subTest(upper=upper, lower=lower):
                env = self.fixture(name, True, upper, lower)
                run_state(name, env)
                self.assertEqual(env["DLoad_SH_SubStates"],
                                 "DLD_L17_PIN1_INSIDE_CMD" if upper and lower else name)


if __name__ == "__main__":
    unittest.main()
