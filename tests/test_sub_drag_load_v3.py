"""Selected V3 ST state simulations, not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] /
          "v3_Punch_Relocate_SubDragLoad.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def execute(fragment, env):
    scope = {"ABS": abs, "TO_LREAL": float}
    fragment = re.sub(r";[ \t]+(?=[A-Za-z_]\w*\s*:=)", ";\n", fragment)
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def state(name, env):
    source = re.sub(r"\(\*.*?\*\)", "", SOURCE, flags=re.S)
    match = re.search(
        r"^\s*PRelocate_SH_SubDrLoad_SubState\." + name +
        r":\s*\n(.*?)(?=^\s*PRelocate_SH_SubDrLoad_SubState\.\w+:|^\s{4}ELSE\s*$)",
        source, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    execute(match.group(1), env)


def fixture():
    axes = {name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                                  AxisTravelRequestAbs=False,
                                  AxisAutoSetVelocity=0,
                                  AxisAutoAccelerationRamp=0,
                                  AxisAutoDecelerationRamp=0)
            for name in ("ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z", "ATC_W")}
    dr = [0] * 19
    dr[8], dr[13], dr[14], dr[17], dr[18] = 80, 13, 14, 17, 18
    return {"arAxes": axes, "EN_Axes": Names(), "Eps": 0.01,
            "PRelocate_SH_SubDrLoad_SubState": Names(),
            "PRelocate_WH_SubDrLoad_SubState": Names(),
            "PRelocate_RotArm_SubDrLoad_SubState": Names(),
            "Retain_DRParameters": dr, "Retain_DXParameters": [0, 0, 0, 30, 40],
            "Retain_ZParameters": [0, 100, 0, 0, 0, 0, 0, 0, 800, 0, 0, 1100],
            "pDrawerParam5": [0, 0, 55], "pDrawerParam9": [0, 0, 99],
            "Drawer": 2}


class LoadTests(unittest.TestCase):
    def test_safety_and_rotation_pickup_targets(self):
        env = fixture()
        axes = env["arAxes"]
        state("SH_ROT_TO_SAFE_REQ", env)
        self.assertEqual((axes["ATC_DX"].TargetPos, axes["ATC_DR"].TargetPos,
                          axes["ATC_Z"].TargetPos), (30, 80, 800))
        self.assertTrue(all(axes[name].AxisTravelRequestAbs
                            for name in ("ATC_DX", "ATC_DR", "ATC_Z")))
        state("SH_ROT_TO_PICKUP_REQ", env)
        self.assertEqual((axes["ATC_DX"].TargetPos, axes["ATC_DR"].TargetPos,
                          axes["ATC_Z"].TargetPos), (99, 55, 1100))
        state("SH_DX_TO_SAFE_REQ", env)
        self.assertEqual(axes["ATC_DX"].TargetPos, 30)

    def test_stop_and_error_cancel_requests_and_restore_active_ramps(self):
        commanded = set(re.findall(
            r"arAxes\[EN_Axes\.(ATC_\w+)\]\.AxisTravelRequestAbs := TRUE", SOURCE))
        self.assertEqual(commanded, {"ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z", "ATC_W"})
        for action in ("stop", "error"):
            with self.subTest(action=action):
                env = fixture()
                state("SH_ROT_Z_DR_TO_ARM_REQ", env)
                dr = env["arAxes"]["ATC_DR"]
                self.assertEqual((dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp), (17, 18))
                for axis in env["arAxes"].values():
                    axis.AxisTravelRequestAbs = True
                env.update(Active=True, Done=True, Error=True)
                if action == "stop":
                    fragment = SOURCE.split("IF Stop THEN", 1)[1].split("\nEND_IF;", 1)[0]
                else:
                    fragment = SOURCE.split("IF Error AND Active THEN", 1)[1].split("\nEND_IF;", 1)[0]
                execute(fragment, env)
                self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))
                self.assertEqual((dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp), (13, 14))
                self.assertFalse(env["Active"])
                self.assertFalse(env["Done"])
                if action == "stop":
                    self.assertFalse(env["Error"])
                    self.assertEqual(env["SH_State"], "SH_IDLE")

    def test_idle_stop_does_not_change_dr_ramps(self):
        env = fixture()
        env["Active"] = False
        dr = env["arAxes"]["ATC_DR"]
        dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp = 7, 8
        fragment = SOURCE.split("IF Stop THEN", 1)[1].split("\nEND_IF;", 1)[0]
        execute(fragment, env)
        self.assertEqual((dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp), (7, 8))


if __name__ == "__main__":
    unittest.main()
