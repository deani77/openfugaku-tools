"""Plan and summarize stock X-M5 AF model measurements; never runs firmware."""
from __future__ import annotations

import argparse
from collections import Counter
import json
import math
from pathlib import Path
import re
from statistics import median

FIRMWARE = "xm5-130"
FIRMWARE_SHA256 = "0ee53160737b770ca9927b11885140228df1142d2694ba2e8e32b127f205c03c"
LENS = "xf18-55-lens"
TRAVEL = 4000
TOLERANCE = 40  # 1% of virtual travel; research threshold, not camera specification
HOLD_MS = 6000
STEP_MS = 100
TIMES = tuple(range(0, HOLD_MS + 1, STEP_MS))
STABLE_SAMPLES = 3
MAX_REPORT_BYTES = 2 * 1024 * 1024
STATES = {"idle", "searching", "locked", "failed", "tracking", "unknown"}
SETTINGS = {
    "exposure_mode": "P", "focus_area": "single_point_center",
    "pre_af": False, "face_eye": False, "subject_detection": False,
    "performance": "boost",
}


def plan() -> dict:
    """Declarative plan, not a native camera description or action script."""
    trials = []
    for repeat in range(1, 4):
        for mode in ("AF-S", "AF-C"):
            for ev in (0, -3):
                for percent in (25, 50, 75):
                    target = TRAVEL * percent // 100
                    # Avoid rewarding a trial which begins already in focus.
                    initial = 3000 if percent == 25 else 1000
                    trials.append({
                        "id": f"{mode}-EV{ev:+d}-P{percent}-R{repeat}",
                        "mode": mode, "picture_ev": ev,
                        "picture_focus": f"{percent}%",
                        "target_position": target,
                        "precondition_position": initial,
                        "repeat": repeat,
                    })
    return {
        "schema": 1, "firmware": FIRMWARE, "firmware_sha256": FIRMWARE_SHA256,
        "lens": LENS, "engine": "unicorn", "picture": "bars",
        "travel_units": [0, TRAVEL], "focal_mm": 18, "hold_ms": HOLD_MS,
        "sample_step_ms": STEP_MS, "tolerance_units": TOLERANCE,
        "stable_samples": STABLE_SAMPLES, "settings": SETTINGS.copy(),
        "trials": trials,
    }


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def exact_int(value) -> bool:
    return type(value) is int


def same_scalar(left, right) -> bool:
    return type(left) is type(right) and left == right


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(text):
    raise ValueError(f"invalid JSON constant: {text}")


def finite_float(text):
    value = float(text)
    require(math.isfinite(value), "non-finite JSON number")
    return value


def read_report(path: Path):
    require(not path.is_symlink() and path.is_file(), "report must be a regular file")
    with path.open("rb") as handle:
        raw = handle.read(MAX_REPORT_BYTES + 1)
    require(len(raw) <= MAX_REPORT_BYTES, "report exceeds host size cap")
    return json.loads(raw.decode("utf-8"), object_pairs_hook=unique_object,
                      parse_constant=reject_constant, parse_float=finite_float)


def analyze_trial(spec: dict, trial: dict) -> dict:
    label = spec["id"]
    for key in ("mode", "picture_ev", "picture_focus", "target_position"):
        require(same_scalar(trial.get(key), spec[key]), f"{label}: {key} mismatch")
    require(trial.get("ready_verified") is True and trial.get("s1_verified") is True,
            f"{label}: missing shooting readiness or half-press evidence")
    settings = trial.get("settings")
    require(isinstance(settings, dict) and all(
        same_scalar(settings.get(key), value) for key, value in SETTINGS.items()
    ), f"{label}: stock settings not verified")
    require(trial.get("focus_mode_verified") == spec["mode"],
            f"{label}: focus mode not verified")
    require(isinstance(trial.get("evidence_id"), str) and trial["evidence_id"].strip(),
            f"{label}: missing evidence reference")
    exposure = trial.get("exposure_before")
    require(isinstance(exposure, dict) and all(
        exact_int(exposure.get(key)) and exposure[key] > 0
        for key in ("shutter_us", "iso", "aperture_tenths")
    ) and same_scalar(exposure.get("focal_mm"), 18),
            f"{label}: missing exposure or fixed 18mm model zoom evidence")
    samples = trial.get("samples")
    require(isinstance(samples, list) and len(samples) == len(TIMES),
            f"{label}: incomplete guest-time samples")
    target = spec["target_position"]
    errors, states = [], []
    for time, sample in zip(TIMES, samples):
        require(isinstance(sample, dict), f"{label}: invalid sample")
        require(same_scalar(sample.get("elapsed_guest_ms"), time),
                f"{label}: expected sample {time} guest ms")
        position = sample.get("position")
        require(exact_int(position) and 0 <= position <= TRAVEL,
                f"{label}: invalid model position")
        state = sample.get("af_state")
        require(isinstance(state, str) and state in STATES,
                f"{label}: invalid AF state")
        require(spec["mode"] != "AF-S" or state != "tracking",
                f"{label}: AF-S evidence reports AF-C tracking")
        errors.append(abs(position - target))
        states.append(state)
    require(abs(samples[0]["position"] - spec["precondition_position"]) <= TOLERANCE,
            f"{label}: starting position not preconditioned")
    require(states[0] != "locked", f"{label}: stale locked indicator at half-press")
    good = [error <= TOLERANCE for error in errors]
    convergence = next(
        (TIMES[i] for i in range(len(good) - STABLE_SAMPLES + 1)
         if all(good[i:i + STABLE_SAMPLES])),
        None,
    )
    stable_end = all(good[-STABLE_SAMPLES:])
    # A guest indication is not the same thing as proximity of model positions.
    any_false_lock = any(state == "locked" and not inside
                         for state, inside in zip(states, good))
    first_correct_lock = next(
        (time for time, state, inside in zip(TIMES, states, good)
         if state == "locked" and inside), None
    ) if spec["mode"] == "AF-S" else None
    if spec["mode"] == "AF-C":
        outcome = "converged" if stable_end else "miss"
    elif states[-1] == "unknown":
        outcome = "unverified"
    elif states[-1] == "locked" and not good[-1]:
        outcome = "false_lock"
    elif states[-1] == "locked" and stable_end:
        outcome = "correct_lock"
    else:
        outcome = "miss"
    return {
        "id": label, "mode": spec["mode"], "picture_ev": spec["picture_ev"],
        "target_position": target, "final_position": samples[-1]["position"],
        "exposure_before": {key: exposure[key] for key in
                            ("shutter_us", "iso", "aperture_tenths", "focal_mm")},
        "final_error_units": errors[-1],
        "final_error_percent_travel": errors[-1] * 100 / TRAVEL,
        "first_stable_in_tolerance_ms": convergence,
        "first_observed_correct_lock_ms": first_correct_lock,
        "any_observed_false_lock": any_false_lock if spec["mode"] == "AF-S" else None,
        "outcome": outcome,
    }


def summarize(report: dict) -> dict:
    require(isinstance(report, dict), "report must be an object")
    required = {
        "schema": 1, "firmware": FIRMWARE, "firmware_sha256": FIRMWARE_SHA256,
        "lens": LENS, "engine": "unicorn", "picture": "bars", "stock": True,
    }
    for key, expected in required.items():
        require(same_scalar(report.get(key), expected), f"invalid {key}")
    travel = report.get("travel_units")
    require(isinstance(travel, list) and len(travel) == 2
            and same_scalar(travel[0], 0) and same_scalar(travel[1], TRAVEL),
            "invalid measured lens travel")
    origin = report.get("origin")
    require(origin in ("synthetic", "emulator"), "declare evidence origin")
    commit = report.get("emulator_commit")
    if origin == "emulator":
        require(isinstance(commit, str) and re.fullmatch("[0-9a-f]{40}", commit) is not None,
                "emulator evidence requires exact source commit")
    specs = {spec["id"]: spec for spec in plan()["trials"]}
    observations = report.get("trials")
    require(isinstance(observations, list), "trials must be a list")
    results = {}
    evidence_ids = set()
    for trial in observations:
        require(isinstance(trial, dict), "invalid trial")
        name = trial.get("id")
        require(isinstance(name, str) and name in specs, "unknown trial id")
        require(name not in results, f"duplicate trial {name}")
        result = analyze_trial(specs[name], trial)
        ref = trial["evidence_id"]
        require(ref not in evidence_ids, f"{name}: reused evidence reference")
        evidence_ids.add(ref)
        results[name] = result
    require(results.keys() == specs.keys(), "missing one or more planned trials")
    ordered = [results[name] for name in specs]
    groups = []
    for mode in ("AF-S", "AF-C"):
        for ev in (0, -3):
            group = [item for item in ordered if item["mode"] == mode and item["picture_ev"] == ev]
            observed_locks = [item["first_observed_correct_lock_ms"] for item in group
                              if item["first_observed_correct_lock_ms"] is not None]
            convergences = [item["first_stable_in_tolerance_ms"] for item in group
                            if item["first_stable_in_tolerance_ms"] is not None]
            groups.append({
                "mode": mode, "picture_ev": ev, "trials": len(group),
                "outcomes": dict(Counter(item["outcome"] for item in group)),
                "median_final_error_units": median(item["final_error_units"] for item in group),
                "observed_correct_lock_count": len(observed_locks),
                "median_observed_correct_lock_ms": median(observed_locks) if observed_locks else None,
                "observed_stable_convergence_count": len(convergences),
                "median_first_stable_in_tolerance_ms": median(convergences) if convergences else None,
                "false_lock_trials": sum(item["any_observed_false_lock"] is True for item in group)
                    if mode == "AF-S" else None,
            })
    return {
        "origin": origin, "emulator_commit": commit, "trial_count": len(ordered),
        "groups": groups, "trials": ordered,
        "limitation": "Guest-time virtual lens evidence only; not physical camera AF performance.",
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("plan", help="print the fixed host test plan as JSON")
    analyze = sub.add_parser("summarize", help="validate and summarize normalized evidence")
    analyze.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        value = plan() if args.command == "plan" else summarize(read_report(args.report))
    except (OSError, ValueError, RecursionError) as exc:
        print(f"INVALID EVIDENCE: {exc}")
        return 2
    print(json.dumps(value, indent=2, allow_nan=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
