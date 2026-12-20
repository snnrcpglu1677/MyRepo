"""Operation trace simulations; not a CODESYS, PLC, or machine test."""

import unittest
from pathlib import Path
from unittest.mock import patch

import test_punch_loading_v8 as loading
import test_punch_keeping_v12 as keeping


ROOT = Path(__file__).resolve().parents[1]
LOAD_SOURCE = (ROOT / "v9_Punch_Loading.txt").read_text()
KEEP_SOURCE = (ROOT / "v13_Punch_Keeping.txt").read_text()


def trace(env):
    env.update(
        TraceOpKind=[0] * 33,
        TraceOpTool=[0] * 33,
        TraceOpZ=[0] * 33,
        TraceOpDrawer=[0] * 33,
        TraceOpSlot=[0] * 33,
        TraceOpMethod=[0] * 33,
        TraceMainMode=0,
        TraceOpCount=0,
        TraceOpIndex=0,
        TraceOpStatus=0,
        TraceRow=0,
    )
    return env


def operations(env):
    return [
        (env["TraceOpKind"][i], env["TraceOpTool"][i], env["TraceOpZ"][i])
        for i in range(1, env["TraceOpCount"] + 1)
    ]


class LoadingV9Regression(loading.ClearancePlanningTests, loading.ClearanceMotionTests):
    @classmethod
    def setUpClass(cls):
        fixture = loading.fixture
        cls.patches = [
            patch.object(loading, "SOURCE", LOAD_SOURCE),
            patch.object(loading, "fixture", lambda *args, **kwargs: trace(fixture(*args, **kwargs))),
        ]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.patches):
            p.stop()


class KeepingV13Regression(keeping.DraftClearancePlannerTests):
    @classmethod
    def setUpClass(cls):
        runtime = keeping.runtime
        cls.patches = [
            patch.object(keeping, "SOURCE", KEEP_SOURCE),
            patch.object(keeping, "runtime", lambda *args, **kwargs: trace(runtime(*args, **kwargs))),
        ]
        for p in cls.patches:
            p.start()

    @classmethod
    def tearDownClass(cls):
        for p in reversed(cls.patches):
            p.stop()


class OperationTraceTests(unittest.TestCase):
    def load_plan(self, neighbors, **kwargs):
        env = trace(loading.fixture(neighbors, **kwargs))
        with patch.object(loading, "SOURCE", LOAD_SOURCE):
            loading.plan(env)
        return env

    def keep_plan(self, positions):
        env = trace(keeping.runtime(positions))
        with patch.object(keeping, "SOURCE", KEEP_SOURCE):
            for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                         "PKSH_CLEAR_ANALYZE_TARGET", "PKSH_CLEAR_START_SHIFT"):
                keeping.state(name, env)
        return env

    def test_loading_complete_plan_order_and_physical_z(self):
        env = self.load_plan([
            (300, 100, 1, 1), (400, 100, 4, 2),
            (600, 100, 4, 3), (700, 100, 4, 4), (800, 100, 4, 5),
        ], z_offset=10)
        # All existing positions and the target include the 10 mm Z offset.
        self.assertEqual(operations(env), [
            (1, 1, 305), (1, 2, 405), (2, 15, 508),
            (3, 15, 510), (4, 2, 410), (4, 1, 310),
        ])
        self.assertEqual((env["TraceOpStatus"], env["TraceOpIndex"]), (1, 1))
        self.assertEqual(env["TraceOpMethod"][1:7], [2, 1, 1, 1, 1, 2])
        self.assertEqual(env["TraceOpDrawer"][1:7], [1, 4, 4, 4, 4, 1])
        self.assertEqual(env["TraceMainMode"], 1)

    def test_zero_and_single_side_offset_have_no_neighbor_steps(self):
        for neighbors, expected in (
            ([], [(2, 15, 500)]),
            ([(400, 100, 4, 2)], [(2, 15, 502), (3, 15, 500)]),
            ([(600, 100, 4, 2)], [(2, 15, 498), (3, 15, 500)]),
        ):
            with self.subTest(neighbors=neighbors):
                self.assertEqual(operations(self.load_plan(neighbors)), expected)

    def test_keeping_plan_respects_source_and_uses_physical_positions(self):
        env = self.keep_plan([300, 400, 600, 700])
        self.assertEqual(operations(env), [
            (1, 4, 705), (1, 3, 605), (2, 1, 502),
            (3, 1, 500), (4, 3, 600), (4, 4, 700),
        ])
        self.assertEqual((env["TraceOpStatus"], env["TraceOpIndex"]), (1, 1))
        self.assertEqual(env["TraceMainMode"], 2)

    def test_keeping_buffer_plan_identifies_main_mode(self):
        env = trace(keeping.runtime([300, 400, 600, 700]))
        env["SelectedWasBufferMove"] = True
        env["BufferTargetZ"] = 900
        with patch.object(keeping, "SOURCE", KEEP_SOURCE):
            for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                         "PKSH_CLEAR_ANALYZE_TARGET"):
                keeping.state(name, env)
        self.assertEqual(operations(env), [(2, 1, 900)])
        self.assertEqual(env["TraceMainMode"], 3)

    def test_keeping_drag_neighbor_identity_is_recorded(self):
        env = trace(keeping.runtime([300, 400, 600, 700]))
        env["PFields_Old"][4, 10] = "1"
        env["PunchUsed"][1, 4] = True
        with patch.object(keeping, "SOURCE", KEEP_SOURCE):
            for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                         "PKSH_CLEAR_ANALYZE_TARGET"):
                keeping.state(name, env)
        self.assertFalse(env["KeepError"])
        self.assertEqual(env["TraceOpMethod"][1:7], [2, 1, 1, 1, 1, 2])
        self.assertEqual(env["TraceOpDrawer"][1], 1)
        self.assertEqual(env["TraceOpSlot"][1], 4)

    def test_rejected_plan_does_not_publish_operations(self):
        env = self.load_plan([(400, 100, 4, 2), (600, 100, 4, 3)],
                             lower=350, upper=650)
        self.assertTrue(env["LoadError"])
        self.assertEqual((env["TraceOpStatus"], env["TraceOpCount"]), (0, 0))

    def test_keeping_physical_z_includes_offsets(self):
        env = trace(keeping.runtime([300, 400, 600, 700]))
        env["ZOffset"] = 10
        env["KeepCurrentZ"][1], env["KeepNewZ"][1] = 310, 510
        for slot in range(1, 5):
            env["PunchHoleOffset"][4, slot] = 3
        with patch.object(keeping, "SOURCE", KEEP_SOURCE):
            for name in ("PKSH_CLEAR_INIT", "PKSH_CLEAR_READ_INVENTORY",
                         "PKSH_CLEAR_ANALYZE_TARGET"):
                keeping.state(name, env)
        self.assertEqual(operations(env), [
            (1, 4, 718), (1, 3, 618), (2, 1, 515),
            (3, 1, 513), (4, 3, 613), (4, 4, 713),
        ])

    def test_invalidated_trace_does_not_report_completion(self):
        env = self.load_plan([(400, 100, 4, 2), (600, 100, 4, 3)])
        env.update(TraceOpStatus=3, TraceOpIndex=0, PunchRecordCommitted=True,
                   ClearanceRestoreDone=True)
        with patch.object(loading, "SOURCE", LOAD_SOURCE):
            loading.state("PLD_L17_DONE", env)
        self.assertEqual((env["TraceOpStatus"], env["TraceOpIndex"]), (3, 0))

    def test_loading_trace_matches_actual_shift_requests(self):
        state = loading.state
        fixture = loading.fixture
        reached = []

        def checked(name, env):
            state(name, env)
            if name == "PLD_SHIFT_Z_REQ":
                index = env["TraceOpIndex"]
                actual = env["arAxes"]["ATC_Z"].TargetPos
                self.assertEqual(env["TraceOpZ"][index], actual)
                self.assertEqual(env["TraceOpTool"][index], env["ClearanceCurrentRow"])
                reached.append((env["TraceOpKind"][index], actual))

        with patch.object(loading, "SOURCE", LOAD_SOURCE), \
             patch.object(loading, "fixture", lambda *a, **k: trace(fixture(*a, **k))), \
             patch.object(loading, "state", checked):
            loading.ClearanceMotionTests(
                "test_chain_open_then_reverse_restore_as_complete_scan_sequence"
            ).test_chain_open_then_reverse_restore_as_complete_scan_sequence()
        self.assertEqual(reached, [(1, 295), (1, 395), (4, 400), (4, 300)])

    def test_keeping_trace_matches_actual_pick_place_requests(self):
        state = keeping.state
        runtime = keeping.runtime
        reached = []

        def checked(name, env):
            state(name, env)
            if name in ("PKSH_SHIFT_Z_REQ", "PKSH_PNP_Z_TARGET_REQ",
                        "PKSH_PNP_SLIDE_FINAL_REQ"):
                axis = env["arAxes"]["ATC_Z"]
                if axis.AxisTravelRequestAbs:
                    index = env["TraceOpIndex"]
                    self.assertEqual(env["TraceOpZ"][index], axis.TargetPos)
                    reached.append((env["TraceOpKind"][index], axis.TargetPos))

        with patch.object(keeping, "SOURCE", KEEP_SOURCE), \
             patch.object(keeping, "runtime", lambda *a, **k: trace(runtime(*a, **k))), \
             patch.object(keeping, "state", checked):
            keeping.DraftClearancePlannerTests(
                "test_selected_pick_place_open_insert_restore_sequence"
            ).test_selected_pick_place_open_insert_restore_sequence()
        self.assertEqual(reached, [(1, 705), (1, 605), (2, 502),
                                   (3, 500), (4, 600), (4, 700)])

    def test_loading_index_tracks_open_insert_slide_restore(self):
        env = self.load_plan([(400, 100, 4, 2), (600, 100, 4, 3)])
        with patch.object(loading, "SOURCE", LOAD_SOURCE):
            env["ClearanceShiftCursor"], env["ClearanceRestoring"] = 1, False
            loading.state("PLD_SHIFT_NEXT", env)
            self.assertEqual(env["TraceOpIndex"], 2)
            dr = env["arAxes"]["ATC_DR"]
            env["Retain_DRParameters"] = [0, 100, 10, 0, 4, 5]
            dr.ActualPos = dr.TargetPos
            loading.state("PLD_L17_DR_INSERT_TO_PRESS_WAIT", env)
            self.assertEqual(env["TraceOpIndex"], 3)
            env["PunchRecordCommitted"] = True
            loading.state("PLD_L17_DONE", env)
            self.assertEqual(env["TraceOpIndex"], 4)
            env["ClearanceShiftCursor"], env["ClearanceRestoring"] = 1, True
            loading.state("PLD_SHIFT_NEXT", env)
            env["ClearanceRestoreDone"] = True
            loading.state("PLD_L17_DONE", env)
        self.assertEqual((env["TraceOpStatus"], env["TraceOpIndex"]), (2, 0))

    def test_keeping_index_tracks_open_insert_slide_restore(self):
        env = self.keep_plan([300, 400, 600, 700])
        env["SelectedWasPickPlace"] = True
        with patch.object(keeping, "SOURCE", KEEP_SOURCE):
            keeping.state("PKSH_SHIFT_NEXT", env)
            self.assertEqual(env["TraceOpIndex"], 2)
            keeping.state("PKSH_SHIFT_NEXT", env)
            self.assertEqual(env["TraceOpIndex"], 3)
            keeping.state("PKSH_PNP_SET_DR_NORMAL", env)
            self.assertEqual(env["TraceOpIndex"], 4)
            keeping.state("PKSH_COMMIT_UPDATE_PFIELDS_OLD", env)
            self.assertEqual(env["TraceOpIndex"], 5)
            keeping.state("PKSH_RESTORE_INIT", env)
            keeping.state("PKSH_SHIFT_NEXT", env)
            self.assertEqual(env["TraceOpIndex"], 6)
            keeping.state("PKSH_SHIFT_NEXT", env)
            self.assertEqual(env["TraceOpIndex"], 6)


if __name__ == "__main__":
    unittest.main()
