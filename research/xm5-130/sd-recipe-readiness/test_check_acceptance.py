import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from check_acceptance import (
    BANKS, FIELDS, MAX_REPORT_BYTES, check_acceptance, expected_looks, load_report,
)


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.paths = sorted((Path(__file__).parent / "fixtures").glob("*.JSN"))
        self.expected = expected_looks(self.paths)
        library = [
            {"filename": filename, "name": doc["name"]}
            for filename, doc in self.expected.items()
        ]
        banks = {
            bank: {**self.expected[self.paths[i].name], "name": bank}
            for i, bank in enumerate(BANKS)
        }
        self.report = {
            "schema": 1, "firmware": "xm5-130", "origin": "synthetic",
            "library": library, "library_reopened": copy.deepcopy(library),
            "slots_before": banks, "slots_after_reopen": copy.deepcopy(banks),
            "observations": [
                {
                    "filename": filename, "selected_name": doc["name"],
                    "settings": {field: doc[field] for field in FIELDS},
                    "unsupported_fields": [], "slots_after": copy.deepcopy(banks),
                }
                for filename, doc in self.expected.items()
            ],
        }

    def check(self):
        return check_acceptance(self.expected, self.report)

    def test_all_eight_and_banks_preserved(self):
        self.assertEqual(self.check(), [])

    def test_wrong_selected_name_is_mismatch(self):
        self.report["observations"][4]["selected_name"] = "wrong"
        self.assertIn("LOOK05.JSN: selected name differs", self.check())

    def test_missing_zero_or_boolean_is_not_zero(self):
        obs = self.report["observations"][0]
        obs["settings"]["sharpness"] = False
        self.assertIn("LOOK01.JSN: sharpness differs", self.check())
        del obs["settings"]["sharpness"]
        self.assertIn("LOOK01.JSN: sharpness missing", self.check())

    def test_unsupported_not_a_pass_and_overlap_invalid(self):
        obs = self.report["observations"][0]
        del obs["settings"]["sharpness"]
        obs["unsupported_fields"] = ["sharpness"]
        self.assertIn("LOOK01.JSN: sharpness explicitly unsupported", self.check())
        obs["settings"]["sharpness"] = 0
        with self.assertRaisesRegex(ValueError, "both observed and unsupported"):
            self.check()

    def test_half_step_comparison(self):
        self.report["observations"][7]["settings"]["highlight"] = -1
        self.assertIn("LOOK08.JSN: highlight differs", self.check())

    def test_transient_bank_change_detected_even_if_restored(self):
        self.report["observations"][2]["slots_after"]["C4"]["name"] = "overwritten"
        self.assertIn("LOOK03.JSN: C4 changed", self.check())

    def test_reopen_bank_change_detected(self):
        self.report["slots_after_reopen"]["C2"]["sharpness"] = 1
        self.assertIn("after reopen: C2 changed", self.check())

    def test_missing_bank_and_field_rejected(self):
        del self.report["slots_before"]["C3"]["sharpness"]
        with self.assertRaisesRegex(ValueError, "incomplete C3"):
            self.check()

    def test_partial_and_duplicate_observations_rejected(self):
        missing = self.report["observations"].pop()
        with self.assertRaisesRegex(ValueError, "missing one or more"):
            self.check()
        self.report["observations"].append(self.report["observations"][0])
        with self.assertRaisesRegex(ValueError, "duplicate observation"):
            self.check()
        self.report["observations"][-1] = missing
        self.assertEqual(self.check(), [])

    def test_duplicate_or_missing_library_entries_rejected(self):
        self.report["library"].append(self.report["library"][0])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            self.check()
        self.report["library"].pop()
        self.report["library_reopened"].pop()
        with self.assertRaisesRegex(ValueError, "reopened library"):
            self.check()

    def test_invalid_bank_values_rejected_even_if_equal(self):
        self.report["slots_before"]["C1"]["sharpness"] = False
        with self.assertRaisesRegex(ValueError, "incomplete C1"):
            self.check()

    def test_emulator_origin_requires_exact_commit_not_proof(self):
        self.report["origin"] = "emulator"
        with self.assertRaisesRegex(ValueError, "exact source commit"):
            self.check()
        self.report["emulator_commit"] = "a" * 40
        self.assertEqual(self.check(), [])

    def test_wrong_firmware_rejected(self):
        self.report["firmware"] = "xt5-432"
        with self.assertRaisesRegex(ValueError, "X-M5"):
            self.check()

    def test_expected_file_set_and_unknown_fields_rejected(self):
        with self.assertRaisesRegex(ValueError, "exactly LOOK01"):
            expected_looks(self.paths[:7])
        with tempfile.TemporaryDirectory() as directory:
            other = Path(directory) / "LOOK01.JSN"
            doc = json.loads(self.paths[0].read_text())
            doc["unknown_setting"] = 1
            other.write_text(json.dumps(doc))
            with self.assertRaisesRegex(ValueError, "unexpected fixture fields"):
                expected_looks([other, *self.paths[1:]])

    def test_duplicate_nonfinite_and_oversized_report_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            for data in (
                b'{"schema":1,"schema":1}', b'{"number":NaN}',
                b'{"number":1e999}', b" " * (MAX_REPORT_BYTES + 1),
            ):
                path.write_bytes(data)
                with self.assertRaises(ValueError):
                    load_report(path)

    def test_cli_pass_and_mismatch_leave_report_untouched(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "report.json"
            runner = Path(__file__).with_name("check_acceptance.py")
            for changed, code in ((False, 0), (True, 1)):
                if changed:
                    self.report["observations"][0]["settings"]["sharpness"] = 1
                path.write_text(json.dumps(self.report), encoding="utf-8")
                before = path.read_bytes()
                result = subprocess.run(
                    [sys.executable, "-B", str(runner), "--report", str(path),
                     *map(str, self.paths)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertIn("SYNTHETIC", result.stdout)
                self.assertEqual(path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
