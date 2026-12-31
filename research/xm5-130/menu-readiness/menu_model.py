"""Host-only menu shortcut contract; no camera, firmware, or emulator I/O."""
from __future__ import annotations

import argparse
from dataclasses import dataclass
import json
from pathlib import Path
from types import MappingProxyType

BODY = "xm5"
FIRMWARE = "1.30"
SCHEMA = 1
GROUPS = ("Recipes", "Focus", "Photo", "Setup")
# Logical identifiers, NOT firmware menu numbers or addresses.
ITEMS = MappingProxyType({
    "custom-settings": ("Recipes", "Custom settings"),
    "film-simulation": ("Recipes", "Film simulation"),
    "white-balance": ("Recipes", "White balance"),
    "tone": ("Recipes", "Tone"),
    "af-mode": ("Focus", "AF mode"),
    "face-eye": ("Focus", "Face / eye detection"),
    "mf-assist": ("Focus", "MF assist"),
    "focus-check": ("Focus", "Focus check"),
    "image-size": ("Photo", "Image size"),
    "image-quality": ("Photo", "Image quality"),
    "raw-recording": ("Photo", "RAW recording"),
    "dynamic-range": ("Photo", "Dynamic range"),
    "focus-lever": ("Setup", "Focus lever"),
    "quick-menu": ("Setup", "Quick menu"),
    "performance": ("Setup", "Performance"),
})
DEFAULT_IDS = tuple(ITEMS)
ALL_SETTINGS = "all-settings"
MAX_PROFILE_BYTES = 8192
MAX_ITEMS = len(ITEMS)
MENU_MODES = ("simple", "full")


@dataclass(frozen=True)
class Profile:
    menu_mode: str
    items: tuple[str, ...]


def _unique_object(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON field")
        result[key] = value
    return result


def parse_profile(raw: bytes) -> Profile:
    """All-or-nothing validation; missing/unknown values never silently map."""
    if len(raw) > MAX_PROFILE_BYTES:
        raise ValueError("profile too large")
    obj = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique_object)
    if not isinstance(obj, dict) or set(obj) != {"schema", "body", "firmware", "menu_mode", "items"}:
        raise ValueError("invalid profile fields")
    if type(obj["schema"]) is not int or obj["schema"] != SCHEMA:
        raise ValueError("invalid profile schema")
    if obj["body"] != BODY or obj["firmware"] != FIRMWARE:
        raise ValueError("unsupported camera identity")
    mode = obj["menu_mode"]
    if mode not in MENU_MODES:
        raise ValueError("invalid menu mode")
    rows = obj["items"]
    if not isinstance(rows, list) or not 1 <= len(rows) <= MAX_ITEMS:
        raise ValueError("invalid shortcut list")
    if any(not isinstance(row, str) or row not in ITEMS for row in rows):
        raise ValueError("unknown shortcut")
    if len(set(rows)) != len(rows):
        raise ValueError("duplicate shortcut")
    return Profile(mode, tuple(rows))


@dataclass(frozen=True)
class StockState:
    """Adapter observation (synthetic in this research model)."""
    body: str
    firmware: str
    context: str
    ready: bool
    available: frozenset[str]


@dataclass(frozen=True)
class Request:
    sequence: int
    target: str
    deadline_ms: int


class ShortcutMenu:
    """Pure state machine: emits at most one logical route request per selection."""
    def __init__(self, profile: bytes, *, timeout_ms: int = 1000) -> None:
        if type(timeout_ms) is not int or timeout_ms <= 0:
            raise ValueError("invalid timeout")
        self.timeout_ms = timeout_ms
        self.valid = True
        try:
            parsed = parse_profile(profile)
            self.items = parsed.items
            self.menu_mode = parsed.menu_mode
        except (ValueError, RecursionError):
            self.items = ()
            self.valid = False
            self.menu_mode = "full"
        self.stock: StockState | None = None
        self.pending: Request | None = None
        self.sequence = 0
        self.view = "stock"
        self.now_ms = 0

    def _eligible(self) -> bool:
        s = self.stock
        return bool(self.valid and self.menu_mode == "simple" and s and s.body == BODY and s.firmware == FIRMWARE
                    and s.context == "still" and s.ready)

    def _time(self, now_ms: int) -> bool:
        if type(now_ms) is not int or now_ms < self.now_ms:
            self.fallback()
            return False
        self.now_ms = now_ms
        if self.pending and now_ms >= self.pending.deadline_ms:
            self.fallback()
            return False
        return True

    def observe(self, state: StockState, now_ms: int) -> None:
        previous = self.stock
        self.stock = state
        if not self._time(now_ms) or not self._eligible():
            self.fallback()
        elif previous != state and self.pending:
            # Context or availability changed mid-route; never replay a key.
            self.fallback()

    def set_menu_mode(self, mode: str) -> None:
        """Explicit user choice; cancel pending navigation on either mode switch."""
        if mode not in MENU_MODES:
            raise ValueError("invalid menu mode")
        self.fallback()
        self.menu_mode = mode if self.valid else "full"

    def open(self) -> None:
        if self.pending:
            return
        self.view = "shortcuts" if self._eligible() else "stock"

    def fallback(self) -> None:
        self.pending = None
        self.view = "stock"

    def rows(self) -> tuple[tuple[str, str, str], ...]:
        if self.view != "shortcuts" or not self._eligible():
            return ()
        assert self.stock is not None
        return tuple((key, *ITEMS[key]) for key in self.items
                     if key in self.stock.available) + (
                         (ALL_SETTINGS, "Setup", "All settings (stock)"),)

    def choose(self, target: str, now_ms: int) -> Request | None:
        if not self._time(now_ms):
            return None
        if target == ALL_SETTINGS:
            self.fallback()
            return None
        if self.pending or target not in {row[0] for row in self.rows()}:
            return None
        self.sequence += 1
        self.pending = Request(self.sequence, target, now_ms + self.timeout_ms)
        self.view = "waiting"
        return self.pending

    def acknowledge(self, sequence: int, actual_target: str, now_ms: int) -> bool:
        if not self._time(now_ms) or self.pending is None:
            return False
        if type(sequence) is not int or sequence != self.pending.sequence:
            return False
        if actual_target != self.pending.target or not self._eligible():
            self.fallback()
            return False
        self.fallback()  # hand back to the stock page, not a synthetic choice dialog
        return True

    def tick(self, now_ms: int) -> None:
        self._time(now_ms)


def demo(profile: bytes, target: str | None, *, timeout: bool = False,
         menu_mode: str | None = None) -> str:
    menu = ShortcutMenu(profile)
    menu.observe(StockState(BODY, FIRMWARE, "still", True, frozenset(ITEMS)), 0)
    if menu_mode is not None:
        menu.set_menu_mode(menu_mode)
    menu.open()
    lines = ["HOST SIMULATION — no camera or emulator connection",
             f"Menu preference: {menu.menu_mode}"]
    for key, group, label in menu.rows():
        lines.append(f"{group:8} | {label} [{key}]")
    if not menu.rows():
        lines.append("Stock menu only")
    if target is not None:
        request = menu.choose(target, 1)
        if request:
            if timeout:
                menu.tick(request.deadline_ms)
                lines.append("No confirmation; returned to stock (no retry)")
            else:
                accepted = menu.acknowledge(request.sequence, target, 2)
                lines.append(f"Synthetic page confirmed: {accepted}")
        else:
            lines.append("No route request emitted")
        lines.append(f"Final view: {menu.view}")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    parser.add_argument("--select")
    parser.add_argument("--menu-mode", choices=MENU_MODES)
    parser.add_argument("--timeout", action="store_true")
    args = parser.parse_args()
    try:
        with args.profile.open("rb") as file:
            raw = file.read(MAX_PROFILE_BYTES + 1)
    except OSError:
        raw = b""
    print(demo(raw, args.select, timeout=args.timeout, menu_mode=args.menu_mode))


if __name__ == "__main__":
    main()
