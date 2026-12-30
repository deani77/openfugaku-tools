"""Stage existing Fujimod recipe files for an isolated future X-M5 test.

This is a host research helper, not the camera runtime or a recipe converter.
"""
from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

MAX_RECIPES = 255
MAX_RECIPE_BYTES = 64 * 1024
CARD_NAME = re.compile(r"[A-Z0-9_-]{1,8}\.JSN\Z")
RESERVED_STEMS = {"CON", "PRN", "AUX", "NUL"} | {f"{p}{i}" for p in ("COM", "LPT") for i in range(1, 10)}


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def reject_constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


def validate_library(paths: list[Path]) -> dict[str, bytes]:
    if not 1 <= len(paths) <= MAX_RECIPES:
        raise ValueError("expected 1 to 255 recipes")
    prepared: dict[str, bytes] = {}
    for path in paths:
        name = path.name.upper()
        if (not path.name.isascii() or not CARD_NAME.fullmatch(name)
                or name.removesuffix(".JSN") in RESERVED_STEMS):
            raise ValueError(f"invalid 8.3 recipe filename: {path.name}")
        if name in prepared:
            raise ValueError(f"duplicate card filename: {name}")
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"not a regular recipe file: {path.name}")
        with path.open("rb") as source:
            data = source.read(MAX_RECIPE_BYTES + 1)
        if len(data) > MAX_RECIPE_BYTES:
            raise ValueError(f"recipe exceeds host size cap: {name}")
        try:
            doc = json.loads(
                data.decode("utf-8"),
                object_pairs_hook=unique_object,
                parse_constant=reject_constant,
            )
        except (UnicodeError, ValueError, RecursionError) as exc:
            raise ValueError(f"invalid JSON recipe: {name}") from exc
        if not isinstance(doc, dict) or not all(
            isinstance(doc.get(key), str) and doc[key].strip()
            for key in ("name", "film_simulation")
        ):
            raise ValueError(f"named film-simulation recipe required: {name}")
        prepared[name] = data
    return prepared


def stage_bundle(paths: list[Path], output: Path) -> Path:
    prepared = validate_library(paths)
    # New destination only. Never merge into an existing card tree.
    output.mkdir(exist_ok=False)
    recipes = output / "FUJIMOD" / "RECIPES"
    recipes.mkdir(parents=True)
    for name, data in prepared.items():
        with (recipes / name).open("xb") as target:
            target.write(data)
    return recipes


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", required=True, type=Path, help="new local staging directory")
    p.add_argument("recipes", nargs="+", type=Path)
    args = p.parse_args()
    print(stage_bundle(args.recipes, args.output))


if __name__ == "__main__":
    main()
