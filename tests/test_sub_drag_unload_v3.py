"""Selected ST stop branch simulation; not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] /
          "v3_Punch_Relocate_SubDragUnload.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


class StopTests(unittest.TestCase):
    def test_stop_clears_all_commanded_axes_and_resets_states(self):
        fragment = SOURCE.split("IF Stop THEN", 1)[1].split("\nEND_IF;", 1)[0]
        scope = {}
        exec(compile_st_subset(fragment), scope)
        commanded = set(re.findall(
            r"arAxes\[EN_Axes\.(ATC_\w+)\]\.AxisTravelRequestAbs := TRUE", SOURCE))
        self.assertEqual(commanded, {"ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z", "ATC_W"})
        for active in (True, False):
            with self.subTest(active=active):
                axes = {name: SimpleNamespace(AxisTravelRequestAbs=True,
                                               AxisAutoSetVelocity=12)
                        for name in commanded}
                env = {"arAxes": axes, "EN_Axes": Names(), "Active": active,
                       "Retain_ZParameters": [0, 100],
                       "PRelocate_WH_SubDrUnLoad_SubState": Names(),
                       "PRelocate_SH_SubDrUnLoad_SubState": Names(),
                       "PRelocate_RotArm_SubDrUnLoad_SubState": Names()}
                result = scope["preflight"](env)
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in axes.values()))
                self.assertEqual(axes["ATC_Z"].AxisAutoSetVelocity, 100 if active else 12)
                self.assertFalse(result["Active"])
                self.assertFalse(result["Done"])
                self.assertFalse(result["Error"])
                self.assertEqual(result["SH_State"], "SH_IDLE")
                self.assertEqual(result["WH_State"], "WH_IDLE")
                self.assertEqual(result["ROT_State"], "ROT_IDLE")


if __name__ == "__main__":
    unittest.main()
