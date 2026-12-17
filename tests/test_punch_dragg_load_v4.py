"""Selected V4 ST states; not CODESYS or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "v4_Punch_DraggLoad.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def state(name, env):
    match = re.search(
        r"^[ \t]*PDraggLoad_SH_SubState\." + name
        + r":[ \t]*\n(.*?)(?=^[ \t]*PDraggLoad_SH_SubState\.\w+:|^ {6}ELSE[ \t]*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(f"State not found: {name}")
    fragment = match.group(1).replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    scope = {"TO_LREAL": float, "STRING_TO_INT": int}
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def fixture():
    io = SimpleNamespace(Press_Upper_ClampOn=True, Press_Lower_ClampOn=True,
                         Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False,
                         Rotation_Arm_Punch_Lock_Valve=True,
                         Rotation_Arm_Punch_Unlock_Valve=False,
                         Punch_Locked_on_Rotation_Arm=False)
    axes = {
        axis: SimpleNamespace(AxisTravelRequestAbs=False, TargetPos=0,
                              AxisAutoAccelerationRamp=0, AxisAutoDecelerationRamp=0,
                              AxisAutoSetVelocity=0)
        for axis in ("ATC_DR", "ATC_Z")
    }
    atc = Matrix(15, 12)
    atc[1, 2] = "2"
    return {
        "Fmsc_PLC_IO": io, "FMSC_PLC_IO": io, "arAxes": axes, "EN_Axes": Names(),
        "PDraggLoad_SH_SubState": Names(), "Current_PunchIndex": 1,
        "Retain_ATCDragLoadPunchList": atc, "Retain_ZParameters": [0] * 11 + [110],
        "pDrawerParam5": [0, 0, 55],
        "Retain_DRParameters": [0] * 13 + [13, 14, 0, 0, 17, 18],
        "ClampOff_Timer": SimpleNamespace(IN_=False, Q=False),
    }


class DragLoadTests(unittest.TestCase):
    def test_l13_waits_for_both_clamps_and_punch_unlock(self):
        for upper, lower, locked in ((True, False, False), (False, True, False),
                                     (False, False, True), (False, False, False)):
            with self.subTest(upper=upper, lower=lower, locked=locked):
                env = fixture()
                env["PDraggLoad_SH_SubStates"] = "PDLD_L13_DR_Z_TO_ROT_PICKPOS_REQ"
                io = env["Fmsc_PLC_IO"]
                io.Press_Upper_Clamp_Ok, io.Press_Lower_Clamp_Ok = upper, lower
                io.Punch_Locked_on_Rotation_Arm = locked
                state("PDLD_L13_DR_Z_TO_ROT_PICKPOS_REQ", env)
                self.assertFalse(io.Press_Upper_ClampOn)
                self.assertFalse(io.Press_Lower_ClampOn)
                self.assertFalse(io.Rotation_Arm_Punch_Lock_Valve)
                self.assertTrue(io.Rotation_Arm_Punch_Unlock_Valve)
                ready = not (upper or lower or locked)
                dr, z = env["arAxes"]["ATC_DR"], env["arAxes"]["ATC_Z"]
                self.assertEqual(dr.AxisTravelRequestAbs, ready)
                self.assertEqual(z.AxisTravelRequestAbs, ready)
                self.assertEqual(env["PDraggLoad_SH_SubStates"],
                                 "PDLD_L13_DR_Z_TO_ROT_PICKPOS_WAIT" if ready
                                 else "PDLD_L13_DR_Z_TO_ROT_PICKPOS_REQ")
                if ready:
                    self.assertEqual((dr.TargetPos, z.TargetPos), (55, 110))
                    self.assertEqual((dr.AxisAutoAccelerationRamp,
                                      dr.AxisAutoDecelerationRamp), (17, 18))

    def test_l16_requires_upper_sensor_off_timer_and_unlock(self):
        for timer, upper, locked, advance in (
            (False, False, False, False), (True, True, False, False),
            (True, False, True, False), (True, False, False, True),
        ):
            with self.subTest(timer=timer, upper=upper, locked=locked):
                env = fixture()
                env["PDraggLoad_SH_SubStates"] = "PDLD_L16_PRESS_CLAMP_OFF_CMD"
                env["ClampOff_Timer"].Q = timer
                env["Fmsc_PLC_IO"].Press_Upper_Clamp_Ok = upper
                env["Fmsc_PLC_IO"].Punch_Locked_on_Rotation_Arm = locked
                state("PDLD_L16_PRESS_CLAMP_OFF_CMD", env)
                self.assertFalse(env["Fmsc_PLC_IO"].Press_Upper_ClampOn)
                self.assertEqual(env["PDraggLoad_SH_SubStates"],
                                 "PDLD_L16_Z_DR_TO_PRESS_LOADPOS_REQ" if advance
                                 else "PDLD_L16_PRESS_CLAMP_OFF_CMD")
                self.assertEqual(env["ClampOff_Timer"].IN_, not advance)

    def test_last_punch_completion_restores_dr_ramps(self):
        env = fixture()
        load, old = Matrix(15, 12), Matrix(15, 12)
        load[1, 12], load[1, 8], load[1, 3] = "1", "1", "punch"
        env.update(RotationCycleRequested=True, RotArm_ReadyForLoad=True,
                   Retain_DragLoadPunchList=load, PFields_Old=old,
                   PhysicalRotation="1", DragLoadPunchCount=1, Current_Punch_Count=0,
                   PDraggLoad_WH_SubState=Names(), PDraggLoad_RotArm_SubState=Names())
        dr = env["arAxes"]["ATC_DR"]
        dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp = 17, 18
        state("PDLD_L17_DONE", env)
        self.assertTrue(env["LoadDone"])
        self.assertEqual((dr.AxisAutoAccelerationRamp, dr.AxisAutoDecelerationRamp),
                         (13, 14))


if __name__ == "__main__":
    unittest.main()
