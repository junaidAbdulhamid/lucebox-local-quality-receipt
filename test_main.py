import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from main import compare

ROOT = Path(__file__).resolve().parent

class ReceiptTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "demo.json").read_text())

    def test_demo(self):
        result = compare(self.data)
        self.assertEqual(result["matched"], 3)
        self.assertEqual(result["counts"], {"preserved": 1, "fixed": 1, "regression": 1, "both_wrong": 0, "excluded": 2})
        self.assertEqual((result["baseline_correct_matched"], result["candidate_correct_matched"]), (2,2))
        self.assertEqual(result["median_matched_latency_delta_ms"], -100)
        self.assertEqual(result["verdict"], "HOLD")

    def test_revision_exclusion(self):
        self.assertEqual(compare(self.data)["rows"][3]["reasons"], ["candidate:revision_mismatch"])

    def test_cloud_exclusion(self):
        self.assertEqual(compare(self.data)["rows"][4]["reasons"], ["candidate:not_local"])

    def test_missing(self):
        self.data["candidate"]["records"].pop(0)
        self.assertIn("candidate:missing", compare(self.data)["rows"][0]["reasons"])

    def test_no_pairs(self):
        self.data["candidate"]["records"] = []
        r = compare(self.data)
        self.assertEqual(r["matched"], 0)
        self.assertIsNone(r["median_matched_latency_delta_ms"])

    def test_valid_pass(self):
        for run in ("baseline", "candidate"):
            for record, case in zip(self.data[run]["records"], self.data["cases"]):
                record.update(output=case["expected"], revision=case["revision"], route="local")
        self.assertEqual(compare(self.data)["verdict"], "PASS")

    def test_exact_case_sensitive(self):
        self.data["candidate"]["records"][0]["output"] = "the paper atlas"
        self.assertEqual(compare(self.data)["rows"][0]["status"], "regression")

    def test_both_wrong(self):
        self.data["candidate"]["records"][1]["output"] = ""
        self.assertEqual(compare(self.data)["rows"][1]["status"], "both_wrong")

    def test_duplicate_case(self):
        self.data["cases"].append(copy.deepcopy(self.data["cases"][0]))
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_duplicate_record(self):
        self.data["candidate"]["records"].append(copy.deepcopy(self.data["candidate"]["records"][0]))
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_unknown_record(self):
        self.data["candidate"]["records"][0]["id"] = "other"
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_latency_invalid(self):
        for val in (True, -1, 1.1, None, 10**9 + 1):
            with self.subTest(val=val):
                self.data["candidate"]["records"][0]["latency_ms"] = val
                with self.assertRaises(ValueError):
                    compare(self.data)

    def test_invalid_route(self):
        self.data["candidate"]["records"][0]["route"] = "unknown"
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_strict_fields(self):
        self.data["cases"][0]["extra"] = 1
        with self.assertRaises(ValueError):
            compare(self.data)

    def test_cli(self):
        p = subprocess.run([sys.executable, str(ROOT/"main.py"), str(ROOT/"demo.json")], capture_output=True, text=True)
        self.assertEqual(p.returncode, 1)
        self.assertEqual(json.loads(p.stdout), compare(self.data))

    def test_surrogate_release_cli(self):
        self.data["candidate"]["release"] = chr(0xd800)
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"fixture.json"
            path.write_text(json.dumps(self.data))
            p = subprocess.run([sys.executable, str(ROOT/"main.py"), str(path)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1)
            self.assertEqual(json.loads(p.stdout)["candidate_release"], chr(0xd800))
            self.assertEqual(p.stderr, "")

    def test_deeply_nested_cli(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"bad.json"
            path.write_text("[" * 10000 + "]" * 10000)
            p = subprocess.run([sys.executable, str(ROOT/"main.py"), str(path)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn("Invalid input:", p.stderr)
            self.assertEqual(p.stdout, "")

    def test_invalid_cli(self):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"bad.json"
            path.write_text('{"cases":[],"cases":[]}')
            p = subprocess.run([sys.executable, str(ROOT/"main.py"), str(path)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 2)
            self.assertIn("duplicate JSON key", p.stderr)
            self.assertEqual(p.stdout, "")

if __name__ == "__main__":
    unittest.main()
