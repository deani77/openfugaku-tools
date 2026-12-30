"""Read-only host evidence check for an eventual X-M5 SD recipe runtime.

The report is a normalized research artifact, not a firmware protocol.
A passing synthetic report demonstrates the checker, not camera support.
"""
from __future__ import annotations

import argparse
import json
import math
import re
from pathlib import Path

from stage_recipes import reject_constant, unique_object, validate_library

FIXTURE_NAMES = tuple(f"LOOK{i:02}.JSN" for i in range(1, 9))
BANKS = ("C1", "C2", "C3", "C4")
FIELDS = (
    "film_simulation", "dynamic_range", "white_balance",
    "white_balance_red", "white_balance_blue", "highlight", "shadow",
    "color", "sharpness", "high_iso_nr",
)
MAX_REPORT_BYTES = 1024 * 1024
TEXT_FIELDS = {"name", "film_simulation", "dynamic_range", "white_balance"}


def finite_float(text: str) -> float:
    value = float(text)
    if not math.isfinite(value):
        raise ValueError("non-finite JSON number")
    return value


def read_json(data: bytes):
    return json.loads(
        data.decode("utf-8"), object_pairs_hook=unique_object,
        parse_constant=reject_constant, parse_float=finite_float,
    )


def load_report(path: Path) -> dict:
    if path.is_symlink() or not path.is_file():
        raise ValueError("report must be a regular file")
    with path.open("rb") as source:
        data = source.read(MAX_REPORT_BYTES + 1)
    if len(data) > MAX_REPORT_BYTES:
        raise ValueError("report exceeds host size cap")
    return read_json(data)


def same_value(left, right) -> bool:
    """JSON equality, allowing numeric int/float equivalence but not bool/int."""
    if type(left) is bool or type(right) is bool:
        return type(left) is type(right) and left == right
    if isinstance(left, (int, float)) and isinstance(right, (int, float)):
        return left == right
    if type(left) is not type(right):
        return False
    if isinstance(left, dict):
        return left.keys() == right.keys() and all(
            same_value(left[key], right[key]) for key in left
        )
    if isinstance(left, list):
        return len(left) == len(right) and all(
            same_value(a, b) for a, b in zip(left, right)
        )
    return left == right


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def valid_setting(key, value) -> bool:
    if key in TEXT_FIELDS:
        return isinstance(value, str) and bool(value.strip())
    return type(value) in (int, float) and (
        type(value) is int or math.isfinite(value)
    )


def expected_looks(paths: list[Path]) -> dict:
    data = validate_library(paths)
    require(set(data) == set(FIXTURE_NAMES), "use exactly LOOK01.JSN through LOOK08.JSN")
    docs = {name: read_json(blob) for name, blob in data.items()}
    for filename, doc in docs.items():
        require(all(key in doc and valid_setting(key, doc[key]) for key in ("name", *FIELDS)),
                f"{filename}: missing fixture setting")
        # These are the exact known fixtures. Reject extra setting fields rather
        # than silently implying the checker validates arbitrary recipe documents.
        require(set(doc) == {"name", *FIELDS}, f"{filename}: unexpected fixture fields")
    require(len({doc["name"] for doc in docs.values()}) == len(docs),
            "fixture display names must be distinct")
    return docs


def check_library(entries, expected: dict, label: str) -> None:
    require(isinstance(entries, list), f"{label}: expected a list")
    actual = {}
    for entry in entries:
        require(isinstance(entry, dict) and set(entry) == {"filename", "name"},
                f"{label}: invalid entry")
        filename, name = entry["filename"], entry["name"]
        require(isinstance(filename, str) and isinstance(name, str),
                f"{label}: invalid filename or name")
        require(filename not in actual, f"{label}: duplicate {filename}")
        actual[filename] = name
    require(actual == {filename: doc["name"] for filename, doc in expected.items()},
            f"{label}: names or filenames do not match staged fixtures")


def check_banks(banks, label: str) -> None:
    require(isinstance(banks, dict) and set(banks) == set(BANKS),
            f"{label}: require C1-C4")
    for name, settings in banks.items():
        require(isinstance(settings, dict) and all(
            key in settings and valid_setting(key, settings[key]) for key in ("name", *FIELDS)
        ), f"{label}: incomplete {name} evidence")


def check_acceptance(expected: dict, report: dict) -> list[str]:
    """Return evidence mismatches; malformed evidence raises ValueError."""
    require(isinstance(report, dict), "report must be an object")
    require(type(report.get("schema")) is int and report["schema"] == 1,
            "unsupported report schema")
    require(report.get("firmware") == "xm5-130", "expected X-M5 1.30")
    require(report.get("origin") in ("synthetic", "emulator"),
            "declare evidence origin")
    if report["origin"] == "emulator":
        commit = report.get("emulator_commit")
        require(isinstance(commit, str) and re.fullmatch(r"[0-9a-f]{40}", commit) is not None,
                "emulator evidence must identify its exact source commit")
    check_library(report.get("library"), expected, "initial library")
    check_library(report.get("library_reopened"), expected, "reopened library")
    before = report.get("slots_before")
    check_banks(before, "before")
    observations = report.get("observations")
    require(isinstance(observations, list), "observations must be a list")
    issues = []
    seen = set()
    for observation in observations:
        require(isinstance(observation, dict), "invalid observation")
        filename = observation.get("filename")
        require(isinstance(filename, str) and filename in expected,
                "unknown observed recipe")
        require(filename not in seen, f"duplicate observation: {filename}")
        seen.add(filename)
        recipe = expected[filename]
        if observation.get("selected_name") != recipe["name"]:
            issues.append(f"{filename}: selected name differs")
        actual = observation.get("settings")
        unsupported = observation.get("unsupported_fields")
        require(isinstance(actual, dict), f"{filename}: settings must be an object")
        require(isinstance(unsupported, list)
                and all(isinstance(key, str) and key in FIELDS for key in unsupported)
                and len(set(unsupported)) == len(unsupported),
                f"{filename}: invalid unsupported fields")
        require(not (set(actual) & set(unsupported)),
                f"{filename}: field both observed and unsupported")
        for key in FIELDS:
            if key in unsupported:
                issues.append(f"{filename}: {key} explicitly unsupported")
            elif key not in actual:
                issues.append(f"{filename}: {key} missing")
            elif not same_value(recipe[key], actual[key]):
                issues.append(f"{filename}: {key} differs")
        after = observation.get("slots_after")
        check_banks(after, f"{filename}: after")
        for bank in BANKS:
            if not same_value(before[bank], after[bank]):
                issues.append(f"{filename}: {bank} changed")
    require(seen == set(expected), "missing one or more recipe observations")
    reopened = report.get("slots_after_reopen")
    check_banks(reopened, "after reopen")
    for bank in BANKS:
        if not same_value(before[bank], reopened[bank]):
            issues.append(f"after reopen: {bank} changed")
    return issues


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("recipes", type=Path, nargs="+")
    args = parser.parse_args()
    try:
        expected = expected_looks(args.recipes)
        report = load_report(args.report)
        issues = check_acceptance(expected, report)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"INVALID EVIDENCE: {exc}")
        return 2
    origin = report["origin"]
    if issues:
        print(f"INCOMPLETE OR MISMATCHED {origin.upper()} EVIDENCE")
        for issue in issues:
            print(issue)
        return 1
    print(f"PASS: {origin.upper()} evidence is internally consistent for eight looks.")
    print("This checker does not authenticate captures or establish firmware readiness.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
