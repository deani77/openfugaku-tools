import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from af_benchmark import FIRMWARE_SHA256, SETTINGS, TIMES, plan, summarize, read_report


class AFBenchmark(unittest.TestCase):
    def setUp(self):
        self.plan = plan()
        self.report = {
            "schema": 1, "firmware": "xm5-130", "firmware_sha256": FIRMWARE_SHA256,
            "lens": "xf18-55-lens", "engine": "unicorn", "picture": "bars",
            "stock": True, "origin": "synthetic", "travel_units": [0, 4000], "trials": [],
        }
        for spec in self.plan["trials"]:
            self.report["trials"].append({
                "id": spec["id"], "mode": spec["mode"], "picture_ev": spec["picture_ev"],
                "picture_focus": spec["picture_focus"], "target_position": spec["target_position"],
                "ready_verified": True, "s1_verified": True, "settings": SETTINGS.copy(),
                "focus_mode_verified": spec["mode"], "evidence_id": spec["id"],
                "exposure_before": {"shutter_us": 8000, "iso": 160, "aperture_tenths": 56, "focal_mm": 18},
                "samples": [
                    {"elapsed_guest_ms": t,
                     "position": spec["precondition_position"] if t < 500 else spec["target_position"],
                     "af_state": "searching" if t < 500 else (
                         "locked" if spec["mode"] == "AF-S" else "tracking")}
                    for t in TIMES
                ],
            })

    def test_balanced_matrix_36_trials(self):
        trials = self.plan["trials"]
        self.assertEqual(len(trials), 36)
        self.assertEqual(len({trial["id"] for trial in trials}), 36)
        self.assertEqual({trial["target_position"] for trial in trials}, {1000, 2000, 3000})
        for mode in ("AF-S", "AF-C"):
            for ev in (0, -3):
                self.assertEqual(sum(t["mode"] == mode and t["picture_ev"] == ev for t in trials), 9)

    def test_complete_synthetic_report(self):
        result = summarize(self.report)
        self.assertEqual(result["trial_count"], 36)
        self.assertEqual(result["origin"], "synthetic")
        first = result["trials"][0]
        self.assertEqual(first["outcome"], "correct_lock")
        self.assertEqual(first["first_stable_in_tolerance_ms"], 500)
        self.assertEqual(first["first_observed_correct_lock_ms"], 500)
        self.assertEqual(first["final_error_units"], 0)
        afc = next(t for t in result["trials"] if t["mode"] == "AF-C")
        self.assertEqual(afc["outcome"], "converged")
        self.assertIsNone(afc["first_observed_correct_lock_ms"])

    def test_false_lock_and_miss_preserved(self):
        trial = self.report["trials"][0]
        for sample in trial["samples"][5:]:
            sample["position"] = trial["target_position"] + 400
        result = summarize(self.report)
        self.assertEqual(result["trials"][0]["outcome"], "false_lock")
        self.assertTrue(result["trials"][0]["any_observed_false_lock"])
        self.assertEqual(result["groups"][0]["outcomes"]["false_lock"], 1)
        for sample in trial["samples"][5:]:
            sample["af_state"] = "failed"
        self.assertEqual(summarize(self.report)["trials"][0]["outcome"], "miss")

    def test_unverified_indicator_not_correct_lock(self):
        self.report["trials"][0]["samples"][-1]["af_state"] = "unknown"
        result = summarize(self.report)["trials"][0]
        self.assertEqual(result["outcome"], "unverified")
        self.assertEqual(result["final_error_units"], 0)

    def test_transient_convergence_is_not_stable_end(self):
        trial = self.report["trials"][0]
        trial["samples"][-2]["position"] = trial["target_position"] + 41
        outcome = summarize(self.report)["trials"][0]
        self.assertEqual(outcome["first_stable_in_tolerance_ms"], 500)
        self.assertEqual(outcome["outcome"], "miss")

    def test_precondition_not_already_focused(self):
        trial = self.report["trials"][0]
        trial["samples"][0]["position"] = trial["target_position"]
        with self.assertRaisesRegex(ValueError, "preconditioned"):
            summarize(self.report)

    def test_stale_lock_refused(self):
        self.report["trials"][0]["samples"][0]["af_state"] = "locked"
        with self.assertRaisesRegex(ValueError, "stale locked"):
            summarize(self.report)

    def test_missing_or_duplicate_trial_refused(self):
        saved = self.report["trials"].pop()
        with self.assertRaisesRegex(ValueError, "missing one"):
            summarize(self.report)
        self.report["trials"].append(copy.deepcopy(self.report["trials"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate trial"):
            summarize(self.report)
        self.report["trials"][-1] = saved
        self.assertEqual(summarize(self.report)["trial_count"], 36)

    def test_wrong_sample_time_missing_sample_and_bool_refused(self):
        samples = self.report["trials"][0]["samples"]
        samples[2]["elapsed_guest_ms"] = 201
        with self.assertRaisesRegex(ValueError, "expected sample"):
            summarize(self.report)
        samples[2]["elapsed_guest_ms"] = 200
        samples[2]["position"] = True
        with self.assertRaisesRegex(ValueError, "invalid model position"):
            summarize(self.report)
        samples.pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            summarize(self.report)

    def test_mode_and_settings_must_be_verified(self):
        trial = self.report["trials"][0]
        trial["settings"]["pre_af"] = 0
        with self.assertRaisesRegex(ValueError, "stock settings"):
            summarize(self.report)
        trial["settings"]["pre_af"] = False
        trial["focus_mode_verified"] = "AF-C"
        with self.assertRaisesRegex(ValueError, "focus mode"):
            summarize(self.report)

    def test_bool_numeric_and_wrong_target_rejected(self):
        trial = self.report["trials"][0]
        trial["picture_ev"] = False
        with self.assertRaisesRegex(ValueError, "picture_ev"):
            summarize(self.report)
        trial["picture_ev"] = 0
        trial["target_position"] = 2000
        with self.assertRaisesRegex(ValueError, "target_position"):
            summarize(self.report)

    def test_commit_provenance_and_duplicate_evidence_refused(self):
        self.report["origin"] = "emulator"
        with self.assertRaisesRegex(ValueError, "exact source commit"):
            summarize(self.report)
        self.report["emulator_commit"] = "a" * 40
        self.report["trials"][1]["evidence_id"] = self.report["trials"][0]["evidence_id"]
        with self.assertRaisesRegex(ValueError, "reused evidence"):
            summarize(self.report)

    def test_lens_range_and_exposure_qualified(self):
        self.report["travel_units"] = [0, 3900]
        with self.assertRaisesRegex(ValueError, "lens travel"):
            summarize(self.report)
        self.report["travel_units"] = [0, 4000]
        self.report["trials"][0]["exposure_before"]["focal_mm"] = 55
        with self.assertRaisesRegex(ValueError, "fixed 18mm"):
            summarize(self.report)
        self.report["trials"][0]["exposure_before"]["focal_mm"] = 18
        self.report["trials"][0]["exposure_before"]["iso"] = True
        with self.assertRaisesRegex(ValueError, "exposure"):
            summarize(self.report)

    def test_not_stock_or_wrong_firmware_refused(self):
        self.report["stock"] = False
        with self.assertRaisesRegex(ValueError, "invalid stock"):
            summarize(self.report)
        self.report["stock"] = True
        self.report["firmware_sha256"] = "a" * 64
        with self.assertRaisesRegex(ValueError, "firmware_sha256"):
            summarize(self.report)

    def test_bad_json_duplicate_nonfinite(self):
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "r.json"
            for raw in ('{"x":1,"x":2}', '{"x":NaN}', '{"x":1e999}'):
                p.write_text(raw, encoding="utf-8")
                with self.assertRaises(ValueError):
                    read_report(p)

    def test_cli_plan_and_summary_are_read_only(self):
        script = Path(__file__).with_name("af_benchmark.py")
        planned = subprocess.run([sys.executable, "-B", str(script), "plan"],
                                 capture_output=True, text=True, check=True)
        self.assertEqual(len(json.loads(planned.stdout)["trials"]), 36)
        with tempfile.TemporaryDirectory() as directory:
            p = Path(directory) / "data.json"
            p.write_text(json.dumps(self.report), encoding="utf-8")
            before = p.read_bytes()
            run = subprocess.run([sys.executable, "-B", str(script), "summarize", str(p)],
                                 capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(run.stdout)["origin"], "synthetic")
            self.assertEqual(p.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
