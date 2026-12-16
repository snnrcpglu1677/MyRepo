"""Selected V4 ST state simulations; not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] /
          "v4_Punch_Relocate_SubDragUnload.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def state(name, env):
    source = re.sub(r"\(\*.*?\*\)", "", SOURCE, flags=re.S)
    match = re.search(
        r"^\s*PRelocate_SH_SubDrUnLoad_SubState\." + name +
        r":\s*\n(.*?)(?=^\s*PRelocate_SH_SubDrUnLoad_SubState\.\w+:|^\s{4}ELSE\s*$)",
        source, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    scope = {"ABS": abs, "TO_LREAL": float}
    exec(compile_st_subset(match.group(1)), scope)
    env.update(scope["preflight"](env))


class PreDragTests(unittest.TestCase):
    def test_pre_drag_precedes_both_branches_and_moves_only_dr(self):
        for rotation, next_state in ((False, "SH_WAIT_WH_READY"),
                                     (True, "SH_ROT_Z_TO_ARM_REQ")):
            with self.subTest(rotation=rotation):
                axes = {name: SimpleNamespace(ActualPos=60.0, TargetPos=70.0,
                                              AxisTravelRequestAbs=False)
                        for name in ("ATC_DR", "ATC_DX", "ATC_Z")}
                io = SimpleNamespace(Shuttle_Pin2_Outside=False,
                                     Shuttle_Pin2_Move_Outside_Valve=True)
                env = {"arAxes": axes, "EN_Axes": Names(), "Fmsc_PLC_IO": io,
                       "PRelocate_SH_SubDrUnLoad_SubState": Names(),
                       "SH_State": "SH_WAIT_PIN2_OUTSIDE", "RotNeeded": rotation,
                       "Drawer": 2, "pDrawerParam3": [0, 0, 40], "Eps": 0.01}
                state("SH_WAIT_PIN2_OUTSIDE", env)
                self.assertEqual(env["SH_State"], "SH_WAIT_PIN2_OUTSIDE")
                io.Shuttle_Pin2_Outside = True
                state("SH_WAIT_PIN2_OUTSIDE", env)
                self.assertFalse(io.Shuttle_Pin2_Move_Outside_Valve)
                self.assertEqual(env["SH_State"], "SH_DR_DRAG_PRE_REQ")
                state(env["SH_State"], env)
                self.assertEqual(env["SH_State"], "SH_DR_DRAG_PRE_WAIT")
                self.assertEqual(axes["ATC_DR"].TargetPos, 40)
                self.assertTrue(axes["ATC_DR"].AxisTravelRequestAbs)
                for name in ("ATC_DX", "ATC_Z"):
                    self.assertEqual(axes[name].TargetPos, 70)
                    self.assertFalse(axes[name].AxisTravelRequestAbs)
                state(env["SH_State"], env)
                self.assertEqual(env["SH_State"], "SH_DR_DRAG_PRE_WAIT")
                axes["ATC_DR"].ActualPos = 40
                state(env["SH_State"], env)
                self.assertFalse(axes["ATC_DR"].AxisTravelRequestAbs)
                self.assertEqual(env["SH_State"], next_state)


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
