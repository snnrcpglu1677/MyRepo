"""Re-run the unchanged Keeping motion and interrupt checks on V12."""

from pathlib import Path
import test_punch_keeping_v11 as baseline


class KeepingV12BaselineTests(baseline.PunchKeepingTests):
    @classmethod
    def setUpClass(cls):
        cls.original_source = baseline.SOURCE
        baseline.SOURCE = (Path(__file__).resolve().parents[1] / "v12_Punch_Keeping.txt").read_text()

    @classmethod
    def tearDownClass(cls):
        baseline.SOURCE = cls.original_source
