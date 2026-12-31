"""PC-only photography profile planner; no camera, emulator, or storage I/O."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
import json
from types import MappingProxyType

Scalar = str | int
Pairs = tuple[tuple[str, Scalar], ...]
Allowed = tuple[tuple[str, tuple[Scalar, ...]], ...]

BODY = "xm5"
FIRMWARE = "1.30"


@dataclass(frozen=True)
class Profile:
    name: str
    film: str
    wb: str
    red: int
    blue: int
    highlight_half_steps: int
    shadow_half_steps: int
    color: int
    iso_max: int
    shutter_floor: int
    aperture_hint: str
    focus_hint: str


PROFILES = MappingProxyType({
    "landscape": Profile("Landscape", "Velvia", "DAYLIGHT", 0, 0, -2, 0, 0,
                         3200, 80, "f/5.6–f/8", "Focus on the main landscape plane"),
    "portrait": Profile("Portrait", "Astia", "AUTO AMBIENCE PRIORITY", 0, 0, -2, -2, 0,
                        3200, 125, "f/2.8 if available", "Focus on the nearest eye"),
    "golden-hour": Profile("Golden Hour", "Nostalgic Neg.", "DAYLIGHT", 1, -1, -2, 0, 0,
                            3200, 125, "f/5.6", "Check the subject against backlight"),
    "blue-hour": Profile("Blue Hour", "REALA ACE", "DAYLIGHT", 0, 0, -2, -2, 0,
                          6400, 125, "f/5.6 or wider", "Check focus on lit details"),
    "street": Profile("Street", "Classic Chrome", "AUTO AMBIENCE PRIORITY", 0, 0, 0, 0, 0,
                      3200, 250, "f/5.6", "Focus on the intended subject"),
    "night": Profile("Night", "Eterna", "AUTO AMBIENCE PRIORITY", 0, 0, -2, -2, 0,
                      6400, 125, "Wide aperture if available", "Check focus on contrast edges"),
})

# Logical host values only, NOT camera wire codes or a FujiMod recipe file.
# Half steps use the SDK's semantic convention, not raw property values.
WRITABLE = (
    "film_simulation", "white_balance", "wb_red", "wb_blue",
    "highlight_half_steps", "shadow_half_steps", "color", "dynamic_range",
    "iso_mode", "auto_iso_base", "auto_iso_max", "auto_iso_min_shutter_denominator",
)


@dataclass(frozen=True)
class State:
    body: str
    firmware: str
    menu_mode: str
    context: str
    dial: str
    focus_mode: str
    ready: bool
    transient_settings_verified: bool
    custom_auto_update_off: bool
    film_dial_allows_selection: bool
    dr_priority_off: bool
    lens_shutter_floor: int | None
    revision: int
    values: Pairs
    allowed: Allowed


@dataclass(frozen=True)
class Change:
    key: str
    before: Scalar
    after: Scalar


@dataclass(frozen=True)
class Plan:
    profile_id: str
    before: State
    changes: tuple[Change, ...]
    aperture_hint: str
    focus_hint: str


def _scalar(value: object) -> bool:
    return type(value) in (int, str)


def _same(a: object, b: object) -> bool:
    return type(a) is type(b) and a == b


def _pairs(pairs: Pairs | Allowed, *, capabilities: bool = False) -> dict:
    if type(pairs) is not tuple:
        raise ValueError("observation must be immutable")
    result = {}
    for row in pairs:
        if type(row) is not tuple or len(row) != 2:
            raise ValueError("invalid observation row")
        key, value = row
        if type(key) is not str or not key or key in result:
            raise ValueError("invalid or duplicate observation field")
        if capabilities:
            if type(value) is not tuple or not all(_scalar(v) for v in value):
                raise ValueError(f"invalid capability field: {key}")
        elif not _scalar(value):
            raise ValueError(f"invalid observation value: {key}")
        result[key] = value
    return result


def _eligible(state: State) -> None:
    if (state.body, state.firmware) != (BODY, FIRMWARE):
        raise ValueError("unverified camera identity")
    if state.menu_mode != "simple" or state.context != "still":
        raise ValueError("profiles require simple still menu")
    # A/P can use an Auto ISO minimum target. Do not move a physical mode dial
    # or override a photographer's explicit S/M shutter control.
    if state.dial not in ("P", "A"):
        raise ValueError("select P or A manually; mode dial is preserved")
    if (state.ready is not True or state.transient_settings_verified is not True
            or state.custom_auto_update_off is not True
            or state.film_dial_allows_selection is not True
            or state.dr_priority_off is not True):
        raise ValueError("unverified/transient setting or stock mode conflict")
    if type(state.revision) is not int or state.revision < 0:
        raise ValueError("invalid observation revision")
    if type(state.lens_shutter_floor) is not int or not 1 <= state.lens_shutter_floor <= 4000:
        raise ValueError("missing verified lens shutter recommendation")
    if state.focus_mode not in ("MF", "AF-S", "AF-C"):
        raise ValueError("unknown focus mode")


def make_plan(profile_id: str, state: State) -> Plan:
    """Plan one explicit selection, or refuse it as a whole."""
    _eligible(state)
    if not isinstance(profile_id, str) or profile_id not in PROFILES:
        raise ValueError("unknown photography profile")
    p = PROFILES[profile_id]
    values = _pairs(state.values)
    allowed = _pairs(state.allowed, capabilities=True)
    floor = max(p.shutter_floor, state.lens_shutter_floor)
    want: Pairs = tuple(zip(WRITABLE, (
        p.film, p.wb, p.red, p.blue, p.highlight_half_steps,
        p.shadow_half_steps, p.color, "DR100", "AUTO", 160, p.iso_max, floor,
    ), strict=True))
    changes = []
    for key, after in want:
        if key not in values or not _scalar(values[key]) or key not in allowed:
            raise ValueError(f"missing verified field: {key}")
        if not any(_same(values[key], v) for v in allowed[key]):
            raise ValueError(f"unverified current value: {key}")
        if not any(_same(after, v) for v in allowed[key]):
            raise ValueError(f"unsupported target value: {key}")
        if not _same(values[key], after):
            changes.append(Change(key, values[key], after))
    return Plan(profile_id, state, tuple(changes), p.aperture_hint, p.focus_hint)


def available_profiles(state: State) -> tuple[str, ...]:
    """Choices that this exact synthetic observation can support in Simple."""
    choices = []
    for key in PROFILES:
        try:
            make_plan(key, state)
        except ValueError:
            continue
        choices.append(key)
    return tuple(choices)


def simulate_apply(plan: Plan, current: State) -> State:
    """Pure synthetic transaction, not a device application API."""
    # Validate both observations and compare generated plans, including scalar types.
    original = make_plan(plan.profile_id, plan.before)
    canonical = make_plan(plan.profile_id, current)
    if (current != plan.before or plan != original or plan != canonical
            or any(not _scalar(c.before) or not _scalar(c.after)
                   for c in plan.changes)):
        raise ValueError("stale or altered profile plan")
    after = {c.key: c.after for c in canonical.changes}
    # Keep all other values, including the modelled C slots and ISO banks.
    return replace(current, revision=current.revision + 1, values=tuple(
        (key, after.get(key, value)) for key, value in current.values))


def simulate_restore(plan: Plan, current: State) -> State:
    """Restore only the exact synthetic applied observation; no clobbering edits."""
    expected = simulate_apply(plan, plan.before)
    _eligible(current)
    _pairs(current.values)
    _pairs(current.allowed, capabilities=True)
    if current != expected:
        raise ValueError("state changed since profile; no automatic restore")
    return replace(plan.before, revision=current.revision + 1)


class ProfileSession:
    """Synthetic selection session with a single original baseline."""
    def __init__(self, initial: State) -> None:
        _eligible(initial)
        _pairs(initial.values)
        _pairs(initial.allowed, capabilities=True)
        self._baseline = initial
        self._current = initial
        self._closed = False

    @property
    def current(self) -> State:
        return self._current

    def _require_current(self, observed: State) -> None:
        _eligible(observed)
        _pairs(observed.values)
        _pairs(observed.allowed, capabilities=True)
        if self._closed or observed != self._current:
            raise ValueError("selection session no longer matches observed state")

    def select(self, profile_id: str, observed: State) -> State:
        self._require_current(observed)
        self._current = simulate_apply(make_plan(profile_id, observed), observed)
        return self._current

    def exit(self, observed: State) -> State:
        self._require_current(observed)
        self._current = replace(self._baseline, revision=observed.revision + 1)
        self._closed = True
        return self._current


def demo_state(lens_floor: int, mode: str = "simple") -> State:
    """Invented capabilities and values for host tests, not camera readback."""
    values: Pairs = tuple(zip(WRITABLE, (
        "Provia", "DAYLIGHT", 0, 0, 0, 0, 0, "DR100", "FIXED", 160, 3200, 80,
    ), strict=True)) + (("C1", "unchanged"), ("C2", "unchanged"),
                       ("C3", "unchanged"), ("C4", "unchanged"),
                       ("AUTO1", "unchanged"), ("AUTO2", "unchanged"),
                       ("AUTO3", "unchanged"), ("image_quality", "RAW"))
    allowed: Allowed = (
        ("film_simulation", tuple(sorted({p.film for p in PROFILES.values()} | {"Provia"}))),
        ("white_balance", ("DAYLIGHT", "AUTO AMBIENCE PRIORITY")),
        ("wb_red", (-1, 0, 1)), ("wb_blue", (-1, 0, 1)),
        ("highlight_half_steps", (-2, 0)), ("shadow_half_steps", (-2, 0)),
        ("color", (0,)), ("dynamic_range", ("DR100",)), ("iso_mode", ("FIXED", "AUTO")),
        ("auto_iso_base", (160,)), ("auto_iso_max", (3200, 6400)),
        ("auto_iso_min_shutter_denominator", (60, 80, 125, 250, 500)),
    )
    return State(BODY, FIRMWARE, mode, "still", "A", "MF", True, True,
                 True, True, True, lens_floor, 0, values, allowed)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", nargs="?", choices=tuple(PROFILES))
    parser.add_argument("--lens-floor", type=int, default=80)
    parser.add_argument("--menu-mode", choices=("simple", "full"), default="simple")
    args = parser.parse_args()
    state = demo_state(args.lens_floor, args.menu_mode)
    if args.profile is None:
        print(json.dumps({"scope": "synthetic Simple menu profile list",
                          "choices": [PROFILES[k].name for k in available_profiles(state)]},
                         indent=2))
        return
    try:
        plan = make_plan(args.profile, state)
        applied = simulate_apply(plan, state)
        restored = simulate_restore(plan, applied)
    except ValueError as exc:
        parser.exit(2, f"HOST SIMULATION refused: {exc}\n")
    print(json.dumps({
        "scope": "synthetic host simulation, no camera connection",
        "profile": PROFILES[args.profile].name,
        "settings": {k: v for k, v in applied.values if k in WRITABLE},
        "changed": [c.key for c in plan.changes],
        "aperture_advice": plan.aperture_hint,
        "focus_advice": plan.focus_hint,
        "focus_mode_preserved": applied.focus_mode,
        "stock_values_restored": restored.values == state.values,
        "auto_iso_min_is_target_not_guarantee": True,
    }, indent=2, ensure_ascii=True))


if __name__ == "__main__":
    main()
