"""Selected V8 ST state; not PLC or machine validation."""

import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


SOURCE = (Path(__file__).resolve().parents[1] / "v8_Punch_DraggUnload.txt").read_text()


class Names:
    def __getattr__(self, name):
        return name


class DragUnloadTests(unittest.TestCase):
    def test_u28_clamp_requires_timer_and_both_sensors(self):
        fragment = SOURCE.split(
            "PDraggUnload_SH_SubState.PUNLDRG_U28_PRESS_CLAMP_ON_CMD:", 1
        )[1].split(
            "PDraggUnload_SH_SubState.PUNLDRG_U28_PRESS_CLAMP_ON_DONE:", 1
        )[0]
        fragment = fragment.replace(
            "(* Rotated punch: press clamp RA'ya tesliminden sonra kapanir *)", ""
        ).replace("ClampOn_Timer.IN", "ClampOn_Timer.IN_")
        for timer, upper, lower, advance in (
            (False, True, True, False), (True, False, True, False),
            (True, True, False, False), (True, True, True, True),
        ):
            with self.subTest(timer=timer, upper=upper, lower=lower):
                io = SimpleNamespace(Press_Upper_ClampOn=False,
                                     Press_Lower_ClampOn=False,
                                     Press_Upper_Clamp_Ok=upper,
                                     Press_Lower_Clamp_Ok=lower)
                env = {"Fmsc_PLC_IO": io, "ClampOn_Timer": SimpleNamespace(IN_=False, Q=timer),
                       "PDraggUnload_SH_SubState": Names(),
                       "PDraggUnload_SH_SubStates": "PUNLDRG_U28_PRESS_CLAMP_ON_CMD"}
                scope = {}
                exec(compile_st_subset(fragment), scope)
                env.update(scope["preflight"](env))
                self.assertTrue(io.Press_Upper_ClampOn)
                self.assertTrue(io.Press_Lower_ClampOn)
                self.assertTrue(env["ClampOn_Timer"].IN_)
                self.assertEqual(env["PDraggUnload_SH_SubStates"],
                                 "PUNLDRG_U28_PRESS_CLAMP_ON_DONE" if advance
                                 else "PUNLDRG_U28_PRESS_CLAMP_ON_CMD")


if __name__ == "__main__":
    unittest.main()
