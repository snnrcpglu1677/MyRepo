"""Execute selected V5 ST states; this is not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "v5_Punch_Loading.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def state(name, env):
    match = re.search(
        r"^\s*PLoad_SH_SubState\." + name
        + r":\s*\n(.*?)(?=^\s*PLoad_SH_SubState\.\w+:|^\s{6}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    scope = {"ABS": abs, "TO_LREAL": float, "TO_INT": int,
             "STRING_TO_INT": int, "STRING_TO_LREAL": float,
             "REAL_TO_LREAL": float}
    fragment = match.group(1).replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def fixture(rotation):
    axes = {name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                                  AxisTravelRequestAbs=False,
                                  AxisAutoSetVelocity=0.0)
            for name in ("ATC_DR", "ATC_DX", "ATC_Z")}
    load = Matrix(15, 12)
    atc = Matrix(15, 5)
    offsets = Matrix(16, 5, 0.0)
    load[1, 8], load[1, 6], load[1, 10], load[1, 11] = rotation, "500", "4", "1"
    atc[1, 2], atc[1, 3] = "4", "1"
    return {"arAxes": axes, "EN_Axes": Names(), "PLoad_SH_SubState": Names(),
            "Shuttle_States": Names(), "Reset": False, "WH_Eps": 0.01,
            "Retain_DRParameters": [0, 100, 10, 0, 0, 20],
            "Retain_DXParameters": [0, 0, 0, 3],
            "Retain_ZParameters": [0] * 19 + [10],
            "Retain_LoadPunchList": load, "Retain_ATCLoadPunchList": atc,
            "PunchHoleOffset": offsets, "PunchUsed": Matrix(16, 5, False),
            "Current_PunchIndex": 1, "RotArm_ReadyForLoad": True,
            "Fmsc_PLC_IO": SimpleNamespace(Rotation_Arm_Punch_Lock_Valve=False,
                                            Rotation_Arm_Punch_Unlock_Valve=False,
                                            Punch_Locked_on_Rotation_Arm=False)}


class DirectLoadingTests(unittest.TestCase):
    def test_insert_requests_wait_for_arm_punch_unlock(self):
        for prefix in ("PLD_L13_DR_INSERT_TO_ROT", "PLD_L17_DR_INSERT_TO_PRESS"):
            with self.subTest(prefix=prefix):
                env = fixture("1")
                env["ClampOff_Timer"] = SimpleNamespace(IN_=True)
                env["PLoad_SH_SubStates"] = prefix + "_REQ"
                io = env["Fmsc_PLC_IO"]
                io.Rotation_Arm_Punch_Lock_Valve = True
                io.Punch_Locked_on_Rotation_Arm = True
                dr = env["arAxes"]["ATC_DR"]
                dr.ActualPos, dr.TargetPos = 100, 33
                state(prefix + "_REQ", env)
                self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
                self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
                self.assertFalse(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.TargetPos, 33)
                self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_REQ")
                io.Punch_Locked_on_Rotation_Arm = False
                state(prefix + "_REQ", env)
                self.assertTrue(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.TargetPos, 120)
                self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_WAIT")

    def test_unrotated_punch_exits_drawer_then_dx_then_z(self):
        env = fixture("0")
        dr, dx, z = (env["arAxes"][name] for name in ("ATC_DR", "ATC_DX", "ATC_Z"))
        dr.ActualPos, dx.ActualPos = 100, 30
        state("PLD_L11_DR_PICK_FROM_WH_REQ", env)
        self.assertEqual(dr.TargetPos, 80)
        dr.ActualPos = 80
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L11_DONE")
        state("PLD_L12_INIT", env)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(dx.TargetPos, 3)
        dx.ActualPos = 3
        state(env["PLoad_SH_SubStates"], env)
        env.update(SH_Z_Done=True, SH_DR_Done=True)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ")
        self.assertFalse(env["SH_Z_Done"])
        self.assertFalse(env["SH_DR_Done"])
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(z.TargetPos, 510)
        self.assertTrue(z.AxisTravelRequestAbs)
        self.assertEqual(dr.TargetPos, 80)

    def test_rotation_path_still_extracts_from_arm_after_l15(self):
        env = fixture("1")
        state("PLD_L12_DONE", env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L13_INIT")
        state("PLD_L15_DONE", env)
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_DR_PICK_FROM_ROTARM_REQ")
        dr = env["arAxes"]["ATC_DR"]
        dr.ActualPos = 100
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(dr.TargetPos, 80)
        dr.ActualPos = 80
        state(env["PLoad_SH_SubStates"], env)
        self.assertEqual(env["PLoad_SH_SubStates"], "PLD_L16_DX_TO_SAFE_REQ")

    def test_rotation_decision_is_made_for_each_punch(self):
        env = fixture("1")
        for rotation, expected in (
            ("1", "PLD_L13_INIT"),
            ("0", "PLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ"),
            ("1", "PLD_L13_INIT"),
        ):
            env["Retain_LoadPunchList"][1, 8] = rotation
            state("PLD_L12_DONE", env)
            self.assertEqual(env["PLoad_SH_SubStates"], expected)

    def test_relative_dr_resume_preserves_target_for_each_motion(self):
        for prefix, target, progress, next_state in (
            ("PLD_L11_DR_PICK_FROM_WH", 80, 90, "PLD_L11_DONE"),
            ("PLD_L13_DR_INSERT_TO_ROT", 120, 110, "PLD_L13_PIN2_INSIDE_CMD"),
            ("PLD_L16_DR_PICK_FROM_ROTARM", 80, 90, "PLD_L16_DX_TO_SAFE_REQ"),
            ("PLD_L17_DR_INSERT_TO_PRESS", 120, 110, "PLD_L17_PIN2_INSIDE_CMD"),
        ):
            with self.subTest(prefix=prefix):
                env = fixture("1")
                env["ClampOff_Timer"] = SimpleNamespace(IN_=True)
                dr = env["arAxes"]["ATC_DR"]
                dr.ActualPos = 100
                state(prefix + "_REQ", env)
                self.assertEqual(dr.TargetPos, target)
                dr.ActualPos, dr.AxisTravelRequestAbs = progress, False
                env["Reset"] = True
                state(prefix + "_WAIT", env)
                self.assertFalse(dr.AxisTravelRequestAbs)
                env["Reset"] = False
                for _ in range(2):
                    state(prefix + "_WAIT", env)
                    self.assertTrue(dr.AxisTravelRequestAbs)
                    self.assertEqual(dr.TargetPos, target)
                    self.assertEqual(env["PLoad_SH_SubStates"], prefix + "_WAIT")
                    dr.AxisTravelRequestAbs = False
                dr.ActualPos = target
                state(prefix + "_WAIT", env)
                self.assertEqual(env["PLoad_SH_SubStates"], next_state)
                self.assertFalse(dr.AxisTravelRequestAbs)
                self.assertEqual(dr.AxisAutoSetVelocity, 100)
                dr.ActualPos = 200
                state(prefix + "_REQ", env)
                self.assertEqual(dr.TargetPos, 180 if target == 80 else 220)


if __name__ == "__main__":
    unittest.main()
