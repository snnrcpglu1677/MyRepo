"""Selected Die_Loading ST simulations; not CODESYS or machine validation."""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import Matrix, compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "Die_Loading.txt").read_text()


def compile_fragment(text, extra=None):
    text = re.sub(r"\(\*.*?\*\)|//[^\n]*", "", text, flags=re.S)
    text = re.sub(r"\bEND_IF\s*$", "END_IF;", text, flags=re.M)
    scope = {"ABS": abs, "MIN": min, "MAX": max, "REAL_TO_LREAL": float,
             "INT_TO_LREAL": float, "TO_LREAL": float, "STRING_TO_LREAL": float,
             "STRING_TO_INT": int, "INT_TO_STRING": str, "LREAL_TO_STRING": str}
    if extra:
        scope.update(extra)
    exec(compile_st_subset(text), scope)
    return scope["preflight"]


class Names:
    def __getattr__(self, value):
        return value


def fixture(positions):
    old, wanted, load, atc = (Matrix(15, 12) for _ in range(4))
    used = Matrix(20, 15, False)
    for row, position in enumerate(positions, 1):
        for col, value in ((3, f"die{row}"), (6, str(position)), (7, "100"),
                           (10, str(row)), (11, "1")):
            old[row, col] = value
        used[row, 1] = True
    for col, value in ((3, "new"), (6, "500"), (7, "100"), (12, "15")):
        load[1, col] = value
        wanted[15, col] = value
    atc[1, 2], atc[1, 3] = "20", "1"
    z = [0] * 20
    z[1], z[2], z[9], z[18], z[19] = 100, 30, 0, 1000, 0
    io = SimpleNamespace(Shuttle_Pin1_Inside=True, Shuttle_Pin2_Inside=True,
                         Shuttle_Pin1_Outside=False, Shuttle_Pin2_Outside=False,
                         Press_Upper_Clamp_Ok=True, Press_Lower_Clamp_Ok=True)
    axes = {name: SimpleNamespace(ActualPos=0.0, TargetPos=0.0,
                                  AxisTravelRequestAbs=False, AxisAutoSetVelocity=0.0)
            for name in ("ATC_DX", "ATC_DR", "ATC_Z")}
    env = {"Phase": 1, "Current_DieIndex": 1, "DFields_Old": old,
           "DFields": wanted, "Retain_LoadDieList": load, "Retain_ATCLoadDieList": atc,
           "DieUsed": used, "Retain_ZParameters": z, "Retain_DXParameters": [0, 0, 0, 0, 40],
           "Retain_DRParameters": [0, 100, 25, 0, 0, 0, 10],
           "Retain_GeneralParameters": [0, 0, 0, .5, .5],
           "DDrawerParam3": [0] + [33] * 20, "DDrawerParam5": [0] + [55] * 20,
           "DDrawerParam6": [0] + [66] * 20, "DDrawerParam7": [0] + [77] * 20,
           "Fmsc_PLC_IO": io, "EN_Axes": Names(), "arAxes": axes, "WH_Eps": .01,
           "ShiftClampOffTimer": SimpleNamespace(Q=False), "ShiftClampOnTimer": SimpleNamespace(Q=False),
           "Pin1_On_Timer": SimpleNamespace(IN=False, Q=False),
           "Die_Searching_Reqeust": False, "Die_Searching_Ok": False,
           "Reset": False, "General_Stop": False,
           "LoadSnapshot": [""] * 13, "ATCSnapshot": [""] * 13,
           "InventorySnapshot": Matrix(15, 12), "Chain": Matrix(2, 15, 0),
           "ValidSide": [False] * 3, "CountSide": [0] * 3,
           "LoadError": False, "Current_Die_Count": 5, "LoadedDieCount": 1,
           "CompletedCount": 0, "LoadCompleted": [False] * 16,
           "DLoad_WH_SubState": Names(), "DLoad_SH_SubState": Names(),
           "Shuttle_States": Names(), "WareHouse_States": Names(),
           "LoadBusy": True, "LoadDone": False, "initiated": True, "TargetCommitted": False}
    for name in ("Present", "Center", "Width", "TempLeft", "TempRight", "ShiftRow",
                 "InventoryDrawer", "InventorySlot"):
        env[name] = [0] * 16
    for name in ("SnapshotDrawer3", "SnapshotDrawer5", "SnapshotDrawer6", "SnapshotDrawer7"):
        env[name] = [0] * 21
    return env


class DieClearanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        controller = SOURCE.split("IF (Current_DieIndex < 1)", 1)[1]
        controller = "IF (Current_DieIndex < 1)" + controller.split(
            "\nIF initiated AND LoadError THEN", 1)[0].rstrip()
        assert controller.endswith("END_IF;")
        cls.controller = staticmethod(compile_fragment(controller[:-len("END_IF;")]))
        commit = SOURCE.split("DLoad_SH_SubState.DLD_L17_DONE:", 1)[1].split(
            "\n      ELSE\n        DLoad_SH_SubStates :=", 1)[0]
        cls.commit = staticmethod(compile_fragment(commit))
        startup = SOURCE.split("StartupAbort := StartupPending;", 1)[1].split(
            "(* PAUSE: freeze states", 1)[0]
        cls.startup = staticmethod(compile_fragment("StartupAbort := StartupPending;" + startup))

    def test_insertion_side_exact_clearance_and_offset(self):
        for positions, offset, expected in (([], 0, 500), ([400], 0, 502),
                                            ([600], 0, 498), ([395], 0, 500),
                                            ([605], 10, 510)):
            with self.subTest(positions=positions, offset=offset):
                env = fixture(positions)
                env["Retain_ZParameters"][19] = offset
                env.update(self.controller(env))
                self.assertFalse(env["LoadError"])
                self.assertEqual(env["InsertCenter"], expected)
                self.assertEqual(env["ShiftCount"], 0)

    def test_chain_open_commit_restore(self):
        env = fixture([300, 400, 600, 700, 800])
        io, axes, shifts = env["Fmsc_PLC_IO"], env["arAxes"], []

        def scan_to_phase(end_phase):
            for _ in range(500):
                env["ShiftClampOffTimer"].Q = env.get("ShiftState") == 60
                env["ShiftClampOnTimer"].Q = env.get("ShiftState") == 100
                old_state = env.get("ShiftState")
                env.update(self.controller(env))
                self.assertFalse(env["LoadError"], env.get("ClearanceErrorText"))
                if old_state == 80 and env["ShiftState"] == 81:
                    shifts.append((env["ShiftActiveRow"], env["ShiftTargetZ"]))
                for axis in axes.values():
                    if axis.AxisTravelRequestAbs:
                        axis.ActualPos = axis.TargetPos
                for pin in (1, 2):
                    if getattr(io, f"Shuttle_Pin{pin}_Move_Outside_Valve", False):
                        setattr(io, f"Shuttle_Pin{pin}_Inside", False)
                        setattr(io, f"Shuttle_Pin{pin}_Outside", True)
                    if getattr(io, f"Shuttle_Pin{pin}_Move_Inside_Valve", False):
                        setattr(io, f"Shuttle_Pin{pin}_Inside", True)
                        setattr(io, f"Shuttle_Pin{pin}_Outside", False)
                if hasattr(io, "Press_Upper_ClampOn"):
                    io.Press_Upper_Clamp_Ok = io.Press_Upper_ClampOn
                    io.Press_Lower_Clamp_Ok = io.Press_Lower_ClampOn
                if env["Phase"] == end_phase:
                    return
            self.fail(f"Phase {end_phase} not reached")

        scan_to_phase(3)
        self.assertEqual(shifts, [(1, 295), (2, 395)])
        self.assertEqual(env["InsertCenter"], 498)
        env["DieUsed"][20, 1] = True
        env.update(self.commit(env))
        self.assertEqual((env["Phase"], env["Current_Die_Count"], env["LoadDone"]), (4, 6, False))
        scan_to_phase(5)
        self.assertEqual(shifts, [(1, 295), (2, 395), (2, 400), (1, 300)])
        env.update(self.commit(env))
        self.assertTrue(env["LoadDone"])
        self.assertEqual(env["Current_Die_Count"], 6)
        self.assertEqual(float(env["DFields_Old"][1, 6]), 300)
        self.assertEqual(float(env["DFields_Old"][2, 6]), 400)
        self.assertEqual(env["DFields_Old"][15, 6], "500")

    def test_parameter_change_stops_before_next_shift_state(self):
        env = fixture([300, 400, 600, 700, 800])
        env.update(self.controller(env))
        env["DDrawerParam5"][1] += 1
        env.update(self.controller(env))
        self.assertTrue(env["LoadError"])
        self.assertFalse(env["arAxes"]["ATC_DX"].AxisTravelRequestAbs)

    def test_feedback_loss_stops_an_active_neighbor_slide(self):
        env = fixture([300, 400, 600, 700, 800])
        env.update(self.controller(env))
        env["ShiftState"] = 81
        axis = env["arAxes"]["ATC_Z"]
        axis.AxisTravelRequestAbs = True
        env.update(self.controller(env))
        self.assertTrue(env["LoadError"])
        self.assertFalse(axis.AxisTravelRequestAbs)
        self.assertEqual(env["DFields_Old"][1, 6], "300")

    def test_relative_dr_resume_preserves_absolute_target(self):
        state = "DLD_L17_DR_INSERT_TO_PRESS_WAIT"
        section = SOURCE.split(f"DLoad_SH_SubState.{state}:", 1)[1]
        section = re.split(r"^\s*DLoad_SH_SubState\.\w+:", section,
                           maxsplit=1, flags=re.M)[0]
        run = compile_fragment(section)
        axis = SimpleNamespace(ActualPos=2, TargetPos=42, AxisTravelRequestAbs=False)
        env = {"arAxes": {"ATC_DR": axis}, "EN_Axes": Names(), "WH_Eps": .01,
               "DLoad_SH_SubState": Names(), "DLoad_SH_SubStates": state,
               "Retain_DRParameters": [0, 100], "InsertCenter": 498, "TargetCenter": 500}
        env.update(run(env))
        self.assertTrue(axis.AxisTravelRequestAbs)
        self.assertEqual(axis.TargetPos, 42)
        self.assertEqual(env["DLoad_SH_SubStates"], state)

    def test_final_slide_requires_feedback_and_restores_speed(self):
        state = "DLD_CLEAR_FINAL_SLIDE_WAIT"
        section = SOURCE.split(f"DLoad_SH_SubState.{state}:", 1)[1]
        section = re.split(r"^\s*DLoad_SH_SubState\.\w+:", section,
                           maxsplit=1, flags=re.M)[0]
        run = compile_fragment(section)
        for feedback_ok, at_target in ((True, False), (True, True), (False, False)):
            with self.subTest(feedback_ok=feedback_ok, at_target=at_target):
                axis = SimpleNamespace(ActualPos=500 if at_target else 499, TargetPos=500,
                                       AxisTravelRequestAbs=True, AxisAutoSetVelocity=30)
                io = SimpleNamespace(Shuttle_Pin1_Outside=feedback_ok, Shuttle_Pin2_Outside=True,
                                     Press_Upper_Clamp_Ok=False, Press_Lower_Clamp_Ok=False)
                env = {"arAxes": {"ATC_Z": axis}, "EN_Axes": Names(), "WH_Eps": .01,
                       "Fmsc_PLC_IO": io, "TargetCenter": 500, "Retain_ZParameters": [0, 100],
                       "DLoad_SH_SubState": Names(), "DLoad_SH_SubStates": state,
                       "LoadError": False}
                env.update(run(env))
                self.assertEqual(env["LoadError"], not feedback_ok)
                self.assertEqual(axis.AxisTravelRequestAbs, feedback_ok and not at_target)
                if at_target or not feedback_ok:
                    self.assertEqual(axis.AxisAutoSetVelocity, 100)
                if feedback_ok and at_target:
                    self.assertEqual(env["DLoad_SH_SubStates"], "DLD_L17_PIN2_INSIDE_CMD")

    def test_restart_cancels_retained_cycle(self):
        axes = {name: SimpleNamespace(AxisTravelRequestAbs=True, AxisAutoSetVelocity=1)
                for name in ("ATC_R", "ATC_X", "ATC_DX", "ATC_DR", "ATC_Z")}
        env = {"StartupPending": True, "Abort_Cycle": False, "General_Stop": False,
               "initiated": True, "LoadStartCmd": True, "LoadError": False,
               "Current_DieIndex": 1, "Current_DieLoaded": True,
               "LastInitializedDie": 1, "Phase": 0, "ShiftState": 0,
               "Local_Shuttle_State": 1, "Local_WareHouse_State": 1,
               "arAxes": axes, "EN_Axes": Names(), "DLoad_WH_SubState": Names(),
               "DLoad_SH_SubState": Names(), "Retain_DRParameters": [0, 100],
               "Retain_ZParameters": [0, 120]}
        env.update(self.startup(env))
        self.assertTrue(env["LoadError"])
        self.assertTrue(env["General_Stop"])
        self.assertTrue(env["lastStartCmd"])
        self.assertFalse(env["initiated"])
        self.assertEqual((env["Current_DieIndex"], env["LastInitializedDie"]), (0, 0))
        self.assertTrue(all(not axis.AxisTravelRequestAbs for axis in axes.values()))


if __name__ == "__main__":
    unittest.main()
