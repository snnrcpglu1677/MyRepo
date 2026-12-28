"""Source-fragment checks for Pin1 searching handshake, not PLC validation."""
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

from test_v21_rotation_planner import compile_st_subset


ROOT = Path(__file__).resolve().parents[1]
SOURCES = (
    "v9_Punch_Loading.txt", "v7_Punch_Unloading.txt",
    "v4_Punch_DraggLoad.txt", "v8_Punch_DraggUnload.txt",
    "v13_Punch_Keeping.txt", "v23_Punch_Relocate.txt",
    "v3_Punch_Relocate_SubDragLoad.txt", "v4_Punch_Relocate_SubDragUnload.txt",
    "v4_Punch_Relocate_SubDraggKeep.txt", "v3_Punch_SubDraggDirectRotation.txt",
    "Die_Loading.txt", "Die_Unloading.txt", "v3_Die_Keeping.txt",
)


class Names:
    def __getattr__(self, value):
        return value


def fragments():
    for filename in SOURCES:
        source = (ROOT / filename).read_text()
        pattern = (
            r"(?m)^[ \t]*(\w+)\.(\w+):[ \t]*\n"
            r"[ \t]*Pin1_On_Timer\.IN := NOT Fmsc_PLC_IO\.Shuttle_Pin1_Outside;"
        )
        for match in re.finditer(pattern, source):
            enum, name = match.groups()
            rest = source[match.end():]
            end = re.search(r"(?m)^[ \t]*" + enum + r"\.\w+:", rest)
            if not end:
                raise AssertionError((filename, name))
            yield filename, enum, name, source[match.start():match.end() + end.start()]
        if filename == "Die_Loading.txt":
            body = source.split("\n  50:\n", 1)[1].split("\n  60:\n", 1)[0]
            yield filename, None, "ShiftState50", body


class Pin1SearchTests(unittest.TestCase):
    def test_timeout_and_acknowledgement_for_every_wait_state(self):
        cases = list(fragments())
        self.assertEqual(len(cases), 25)
        for filename, enum, name, fragment in cases:
            with self.subTest(file=filename, state=name):
                tool = "Die" if filename.startswith(("Die_", "v3_Die")) else "Punch"
                request = f"{tool}_Searching_Reqeust"
                ok = f"{tool}_Searching_Ok"
                if enum:
                    fragment = fragment.split("\n", 1)[1]
                    state_match = re.search(r"(\w+)\s*:=\s*" + enum + r"\.(\w+);", fragment)
                    self.assertIsNotNone(state_match, (filename, name))
                    statevar, next_state = state_match.groups()
                else:
                    statevar, next_state = "ShiftState", 60
                scope = {}
                exec(compile_st_subset(fragment), scope)
                run = scope["preflight"]
                env = {
                    "Pin1_On_Timer": SimpleNamespace(IN=False, Q=False),
                    "Fmsc_PLC_IO": SimpleNamespace(Shuttle_Pin1_Outside=False),
                    request: False, ok: False, statevar: name if enum else 50,
                    "Reset": False, "General_Stop": False,
                    "LoadError": False, "UnloadError": False, "KeepError": False,
                    "RelocateError": False,
                }
                if enum:
                    env[enum] = Names()
                env["Fmsc_PLC_IO"].Shuttle_Pin1_Outside = True
                env["Pin1_On_Timer"].Q = True
                env.update(run(env))
                self.assertFalse(env[request], "a late sensor must not trigger a new request")
                self.assertEqual(env[statevar], name if enum else 50)
                env["Pin1_On_Timer"].Q = False
                env["Fmsc_PLC_IO"].Shuttle_Pin1_Outside = False
                env.update(run(env))
                self.assertFalse(env[request])
                self.assertTrue(env["Pin1_On_Timer"].IN)

                env["Pin1_On_Timer"].Q = True
                env.update(run(env))
                self.assertTrue(env[request])
                self.assertEqual(env[statevar], name if enum else 50)

                env[ok] = True
                env.update(run(env))
                self.assertTrue(env[request], "OK without Pin1 confirmation must not release")

                env[ok] = False
                env["Pin1_On_Timer"].Q = False
                env["Fmsc_PLC_IO"].Shuttle_Pin1_Outside = True
                env.update(run(env))
                self.assertTrue(env[request], "sensor alone must not release an active request")
                self.assertEqual(env[statevar], name if enum else 50)

                env[ok] = True
                env.update(run(env))
                self.assertFalse(env[request])
                self.assertEqual(env[statevar], next_state)
                self.assertFalse(env["Pin1_On_Timer"].IN)
                if "AND NOT Reset AND NOT General_Stop" in fragment:
                    for flag in ("Reset", "General_Stop"):
                        env[statevar] = name if enum else 50
                        env[flag] = True
                        env.update(run(env))
                        self.assertEqual(env[statevar], name if enum else 50)
                        env[flag] = False

    def test_all_functions_declare_local_handshake_and_timer(self):
        for filename in SOURCES:
            with self.subTest(file=filename):
                source = (ROOT / filename).read_text()
                tool = "Die" if filename.startswith(("Die_", "v3_Die")) else "Punch"
                self.assertRegex(source, rf"(?s)VAR_INPUT.*?\b{tool}_Searching_Ok\s*:\s*BOOL;.*?END_VAR")
                self.assertRegex(source, rf"(?s)VAR_OUTPUT.*?\b{tool}_Searching_Reqeust\s*:\s*BOOL.*?END_VAR")
                self.assertIn("Pin1_On_Timer : TON;", source)
                self.assertIn("Pin1_On_Timer(PT := TO_TIME(3000));", source)


if __name__ == "__main__":
    unittest.main()
