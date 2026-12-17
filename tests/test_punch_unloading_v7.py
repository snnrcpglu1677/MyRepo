"""Execute selected V7 ST states; this is not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "v7_Punch_Unloading.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def state(name, env):
    match = re.search(
        r"^\s*PUnload_SH_SubState\." + name
        + r":\s*\n(.*?)(?=^\s*PUnload_SH_SubState\.\w+:|^ {6}ELSE[ \t]*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    scope = {"ABS": abs, "TO_LREAL": float, "STRING_TO_INT": int}
    fragment = match.group(1).replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    fragment = fragment.replace("ClampOn_Timer.IN", "ClampOn_Timer.IN_")
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def fixture():
    axes = {
        name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                              AxisTravelRequestAbs=False, AxisAutoSetVelocity=0.0)
        for name in ("ATC_DR", "ATC_DX", "ATC_Z")
    }
    io = SimpleNamespace(
        Press_Upper_ClampOn=False, Press_Lower_ClampOn=False,
        Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False,
        Rotation_Arm_Punch_Lock_Valve=False, Rotation_Arm_Punch_Unlock_Valve=False,
        Punch_Locked_on_Rotation_Arm=False,
        Shuttle_Pin2_Move_Inside_Valve=False, Shuttle_Pin2_Move_Outside_Valve=False,
        Shuttle_Pin2_Inside=False, Shuttle_Pin1_Move_Inside_Valve=False,
        Shuttle_Pin1_Move_Outside_Valve=False, Shuttle_Pin1_Inside=False,
    )
    atc = Matrix(15, 6)
    atc[1, 2] = "2"
    return {
        "arAxes": axes, "EN_Axes": Names(), "PUnload_SH_SubState": Names(),
        "Fmsc_PLC_IO": io, "WH_Eps": 0.01,
        "Retain_DRParameters": [0, 100, 10, 0, 0, 20, 0, 0, 80],
        "Retain_DXParameters": [0, 0, 0, 30, 40],
        "Retain_ZParameters": [0] * 8 + [90, 0, 0, 110],
        "pDrawerParam5": [0, 0, 55],
        "Retain_ATCUnloadPunchList": atc, "Current_PunchIndex": 1,
        "ClampOff_Timer": SimpleNamespace(IN_=False, Q=False),
        "ClampOn_Timer": SimpleNamespace(IN_=False, Q=False),
        "Punch_Lock_Sim": False,
    }


class DirectUnloadingTests(unittest.TestCase):
    def test_clamp_off_requires_timer_and_both_sensors_off(self):
        for elapsed, upper, lower, advance in (
            (False, False, False, False), (True, True, False, False),
            (True, False, True, False), (True, False, False, True),
        ):
            with self.subTest(elapsed=elapsed, upper=upper, lower=lower):
                env = fixture()
                env["PUnload_SH_SubStates"] = "PUNL_U26_PRESS_CLAMP_OFF_CMD"
                env["ClampOff_Timer"].Q = elapsed
                io = env["Fmsc_PLC_IO"]
                io.Press_Upper_ClampOn = io.Press_Lower_ClampOn = True
                io.Press_Upper_Clamp_Ok, io.Press_Lower_Clamp_Ok = upper, lower
                state(env["PUnload_SH_SubStates"], env)
                self.assertFalse(io.Press_Upper_ClampOn)
                self.assertFalse(io.Press_Lower_ClampOn)
                self.assertEqual(env["PUnload_SH_SubStates"],
                                 "PUNL_U26_PRESS_CLAMP_OFF_DONE" if advance
                                 else "PUNL_U26_PRESS_CLAMP_OFF_CMD")

    def test_arm_delivery_unlock_then_pin2_then_lock_then_pin1(self):
        env = fixture()
        io, dr = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_DR"]
        env["PUnload_SH_SubStates"] = "PUNL_U28_DR_INSERT_TO_ROT_REQ"
        io.Punch_Locked_on_Rotation_Arm = True
        io.Rotation_Arm_Punch_Lock_Valve = True
        dr.ActualPos = 100
        state(env["PUnload_SH_SubStates"], env)
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
        self.assertFalse(dr.AxisTravelRequestAbs)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U28_DR_INSERT_TO_ROT_REQ")
        io.Punch_Locked_on_Rotation_Arm = False
        state(env["PUnload_SH_SubStates"], env)
        self.assertEqual(dr.TargetPos, 120)
        self.assertTrue(dr.AxisTravelRequestAbs)
        dr.ActualPos = 120
        state(env["PUnload_SH_SubStates"], env)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U28_PIN2_INSIDE_CMD")
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        state(env["PUnload_SH_SubStates"], env)
        state(env["PUnload_SH_SubStates"], env)
        self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U28_WAIT_PIN2_INSIDE")
        io.Shuttle_Pin2_Inside = True
        state(env["PUnload_SH_SubStates"], env)
        self.assertTrue(io.Rotation_Arm_Punch_Lock_Valve)
        self.assertFalse(io.Rotation_Arm_Punch_Unlock_Valve)
        state(env["PUnload_SH_SubStates"], env)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U28_WAIT_ROT_PUNCH_LOCKED")
        io.Punch_Locked_on_Rotation_Arm = True
        state(env["PUnload_SH_SubStates"], env)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U28_PIN1_INSIDE_CMD")

    def test_press_clamp_on_leaves_transport_pin2_untouched(self):
        env = fixture()
        io, dr = env["Fmsc_PLC_IO"], env["arAxes"]["ATC_DR"]
        dr.ActualPos = dr.TargetPos = 80
        state("PUNL_U27_DR_EXTRACT_WAIT", env)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U27_PRESS_CLAMP_ON_CMD")
        env["ClampOn_Timer"].Q = True
        io.Press_Upper_Clamp_Ok = io.Press_Lower_Clamp_Ok = True
        state(env["PUnload_SH_SubStates"], env)
        self.assertTrue(io.Press_Upper_ClampOn and io.Press_Lower_ClampOn)
        self.assertFalse(io.Shuttle_Pin2_Move_Inside_Valve)
        self.assertEqual(env["PUnload_SH_SubStates"], "PUNL_U27_PRESS_CLAMP_ON_DONE")

    def test_rotation_pickup_and_safety_targets(self):
        env = fixture()
        state("PUNL_U30_DR_Z_TO_ROT_PICKUP_REQ", env)
        self.assertEqual(env["arAxes"]["ATC_DR"].TargetPos, 55)
        self.assertEqual(env["arAxes"]["ATC_Z"].TargetPos, 110)
        state("PUNL_U30_DX_TO_POSTROT_ALIGN_REQ", env)
        self.assertEqual(env["arAxes"]["ATC_DX"].TargetPos, 30)
        state("PUNL_U28_DX_DR_Z_TO_ROT_SAFE_REQ", env)
        self.assertEqual(env["arAxes"]["ATC_DR"].TargetPos, 80)
        self.assertEqual(env["arAxes"]["ATC_DX"].TargetPos, 30)
        self.assertEqual(env["arAxes"]["ATC_Z"].TargetPos, 90)


if __name__ == "__main__":
    unittest.main()
