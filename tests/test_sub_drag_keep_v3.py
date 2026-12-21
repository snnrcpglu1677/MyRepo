"""Selected V3 ST stop and safety states; not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] /
          "v4_Punch_Relocate_SubDraggKeep.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def execute(fragment, env):
    scope = {"TO_LREAL": float}
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


class KeepTests(unittest.TestCase):
    def test_safety_uses_dx3(self):
        fragment = SOURCE.split("Punch_Relocate_SH_SubDrKeep_SubState.SH_DX_TO_SAFE_REQ:", 1)[1]
        fragment = fragment.split("Punch_Relocate_SH_SubDrKeep_SubState.SH_DX_TO_SAFE_WAIT:", 1)[0]
        dx = SimpleNamespace(TargetPos=0, AxisTravelRequestAbs=False)
        env = {"arAxes": {"ATC_DX": dx}, "EN_Axes": Names(),
               "Retain_DXParameters": [0, 0, 0, 30, 40],
               "Punch_Relocate_SH_SubDrKeep_SubState": Names()}
        execute(fragment, env)
        self.assertEqual(dx.TargetPos, 30)
        self.assertTrue(dx.AxisTravelRequestAbs)
        self.assertEqual(env["SH_State"], "SH_DX_TO_SAFE_WAIT")

    def test_stop_clears_all_commanded_axes_and_resets_states(self):
        commanded = set(re.findall(
            r"arAxes\[EN_Axes\.(ATC_\w+)\]\.AxisTravelRequestAbs := TRUE", SOURCE))
        self.assertEqual(commanded, {"ATC_DX", "ATC_DR", "ATC_Z", "ATC_W"})
        fragment = SOURCE.split("IF Stop THEN", 1)[1].split("\nEND_IF;", 1)[0]
        for active in (True, False):
            with self.subTest(active=active):
                axes = {name: SimpleNamespace(AxisTravelRequestAbs=True,
                                               AxisAutoSetVelocity=12)
                        for name in commanded}
                env = {"arAxes": axes, "EN_Axes": Names(), "Active": active,
                       "ClearanceShift": False,
                       "Retain_ZParameters": [0, 100],
                       "Punch_Relocate_SH_SubDrKeep_SubState": Names(),
                       "PRelocate_RotArm_SubDrKeep_SubState": Names()}
                execute(fragment, env)
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in axes.values()))
                self.assertEqual(axes["ATC_Z"].AxisAutoSetVelocity, 100 if active else 12)
                self.assertFalse(env["Active"])
                self.assertFalse(env["Done"])
                self.assertFalse(env["Error"])
                self.assertEqual(env["SH_State"], "SH_IDLE")
                self.assertEqual(env["ROT_State"], "ROT_IDLE")


if __name__ == "__main__":
    unittest.main()
