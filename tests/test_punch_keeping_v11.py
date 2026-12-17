"""Selected V11 ST states and interruptions; not PLC or machine validation."""

import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "v11_Punch_Keeping.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


def execute(fragment, env):
    fragment = re.sub(r"\(\*.*?\*\)", "", fragment, flags=re.S)
    fragment = fragment.replace("ClampOff_Timer.IN", "ClampOff_Timer.IN_")
    scope = {"TO_LREAL": float}
    exec(compile_st_subset(fragment), scope)
    env.update(scope["preflight"](env))


def state(name, env):
    match = re.search(
        r"^\s*PKeep_SH_SubState\." + name
        + r":\s*\n(.*?)(?=^\s*PKeep_SH_SubState\.\w+:|^\s{8}ELSE\s*$)",
        SOURCE, re.M | re.S,
    )
    if not match:
        raise ValueError(name)
    execute(match.group(1), env)


def fixture():
    axes = {name: SimpleNamespace(ActualPos=100, TargetPos=0,
                                  AxisTravelRequestAbs=False)
            for name in ("ATC_DX", "ATC_DR", "ATC_Z")}
    env = {"arAxes": axes, "EN_Axes": Names(), "PKeep_SH_SubState": Names(),
           "Shuttle_States": Names(), "Retain_DXParameters": [0, 0, 0, 30, 40],
           "Retain_DRParameters": [0, 0, 0, 0, 4, 5],
           "ClampOff_Timer": SimpleNamespace(IN_=True),
           "Abort_Cycle": False, "Reset": False, "AutoRunEnable": True,
           "KeepStartCmd": True, "initiated": True}
    for name in (
        "PunchActive PunchDone PunchBuffered KeepOldIndex KeepNewIndex "
        "KeepWidth KeepOldZ KeepCurrentZ KeepNewZ KeepBufferZ OldRangeStart "
        "OldRangeEnd CurrentRangeStart CurrentRangeEnd NewRangeStart NewRangeEnd "
        "SweepStart SweepEnd MoveTypeCandidate TargetBlocked SweepBlocked "
        "DirectCandidateIndex PickPlaceCandidateIndex BlockedCandidateIndex "
        "IsKeepRow ObstacleActive ObstacleStart ObstacleEnd"
    ).split():
        env[name] = [1] * 16
    return env


class PunchKeepingTests(unittest.TestCase):
    def test_all_safety_states_use_dx3(self):
        for name in ("PKSH_PREP_DX_SAFE_REQ", "PKSH_DSLIDE_DX_SAFE_REQ",
                     "PKSH_PNP_DX_PICKSAFE_REQ", "PKSH_PNP_DX_SAFE_REQ",
                     "PKSH_BUF_DX_SAFE_BUFFER_REQ", "PKSH_BUF_DX_SAFE_REQ"):
            with self.subTest(state=name):
                env = fixture()
                state(name, env)
                self.assertEqual(env["arAxes"]["ATC_DX"].TargetPos, 30)
                self.assertTrue(env["arAxes"]["ATC_DX"].AxisTravelRequestAbs)

    def test_pick_place_and_buffer_distances(self):
        for name, target in (("PKSH_PNP_DR_RETRACT_REQ", 95),
                             ("PKSH_PNP_DR_INSERT_REQ", 105),
                             ("PKSH_BUF_DR_RETRACT_REQ", 96),
                             ("PKSH_BUF_DR_INSERT_REQ", 104)):
            with self.subTest(state=name):
                env = fixture()
                state(name, env)
                self.assertEqual(env["arAxes"]["ATC_DR"].TargetPos, target)
                self.assertTrue(env["arAxes"]["ATC_DR"].AxisTravelRequestAbs)

    def test_interrupt_stops_active_axes_and_waits_in_idle(self):
        commanded = set(re.findall(
            r"arAxes\[EN_Axes\.(ATC_\w+)\]\.AxisTravelRequestAbs := TRUE", SOURCE))
        self.assertEqual(commanded, {"ATC_DX", "ATC_DR", "ATC_Z"})
        fragment = SOURCE.split("IF Abort_Cycle OR Reset OR (initiated AND NOT AutoRunEnable) THEN", 1)[1]
        fragment = fragment.split("\n(* START *)", 1)[0].rsplit("END_IF;", 1)[0]
        for reason in ("Abort_Cycle", "Reset", "pause"):
            with self.subTest(reason=reason):
                env = fixture()
                env["AutoRunEnable"] = reason != "pause"
                if reason != "pause":
                    env[reason] = True
                for axis in env["arAxes"].values():
                    axis.AxisTravelRequestAbs = True
                execute(fragment, env)
                self.assertTrue(all(not axis.AxisTravelRequestAbs
                                    for axis in env["arAxes"].values()))
                self.assertFalse(env["initiated"])
                self.assertFalse(env["KeepBusy"])
                self.assertEqual(env["Local_Shuttle_State"], "SH_IDLE")
                self.assertEqual(env["PKeep_SH_SubStates"], "PKSH_IDLE")
                self.assertTrue(env["lastStartCmd"])

    def test_idle_interrupt_does_not_cancel_other_workers(self):
        fragment = SOURCE.split("IF Abort_Cycle OR Reset OR (initiated AND NOT AutoRunEnable) THEN", 1)[1]
        fragment = fragment.split("\n(* START *)", 1)[0].rsplit("END_IF;", 1)[0]
        env = fixture()
        env["initiated"] = False
        env["Reset"] = True
        for axis in env["arAxes"].values():
            axis.AxisTravelRequestAbs = True
        execute(fragment, env)
        self.assertTrue(all(axis.AxisTravelRequestAbs for axis in env["arAxes"].values()))

    def test_start_requires_a_new_edge_and_auto_enable(self):
        self.assertIn("IF risingStart AND (NOT initiated) AND AutoRunEnable THEN", SOURCE)
        self.assertIn("lastStartCmd := KeepStartCmd;\n  RETURN;\nEND_IF;", SOURCE)


if __name__ == "__main__":
    unittest.main()
