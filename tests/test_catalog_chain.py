"""Verify chained catalog mapping and stop at the reported planning failure."""
import contextlib
import io
import unittest

import run_catalog_chain


class CatalogChainTests(unittest.TestCase):
    def test_chain_preserves_inventory_and_stops_on_blocked_relocation(self):
        output = io.StringIO()
        with contextlib.redirect_stdout(output):
            run_catalog_chain.run()
        report = output.getvalue()
        for program in range(1, 6):
            self.assertIn(f"PROGRAM {program}: TAMAMLANDI", report)
        self.assertIn("PROGRAM 6: ENGELLENDİ: Punch relocate", report)
        self.assertNotIn("PROGRAM 6: TAMAMLANDI", report)
        self.assertIn("horn 1, çekmece 4/slot 7", report)
        self.assertIn("horn 2, çekmece 4/slot 8", report)
        self.assertIn("horn 0, çekmece 4/slot 5", report)
        self.assertIn("çekmece 2/slot 4", report)
        self.assertIn("geçici Drag unload edilir", report)
        self.assertIn("geçici yer başlangıcı: 960", report)
        self.assertIn("Direct yöntemle Z=450 konumundan sökülür", report)


if __name__ == "__main__":
    unittest.main()
