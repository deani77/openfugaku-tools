"""Synthetic X-M5 live-view layout policy. No firmware, camera or emulator I/O."""
from __future__ import annotations

import argparse
from dataclasses import dataclass, replace
from html import escape
import re
from typing import Literal

BODY = "xm5"
FIRMWARE = "1.30"
# Fixture dimensions only, not measured LCD hardware pixel geometry.
SIZES = {"landscape": (720, 480), "portrait": (480, 720)}
CORE = ("mode", "battery", "remaining", "shutter", "aperture", "iso", "ev", "focus")
OPTIONAL = ("profile", "film", "wb", "focal_length")
LABELS = dict(zip(CORE + OPTIONAL, (
    "MODE", "BATTERY", "SHOTS", "SHUTTER", "APERTURE", "ISO", "EV", "FOCUS",
    "PROFILE", "FILM", "WB", "LENS",
), strict=True))
MAX_AGE_MS = 250  # synthetic policy budget, not a measured camera timing


@dataclass(frozen=True)
class Rect:
    x: int
    y: int
    w: int
    h: int

    def inside(self, w: int, h: int) -> bool:
        return (all(type(v) is int for v in (self.x, self.y, self.w, self.h))
                and self.x >= 0 and self.y >= 0 and self.w > 0 and self.h > 0
                and self.x + self.w <= w and self.y + self.h <= h)

    def intersects(self, other: Rect) -> bool:
        return (self.x < other.x + other.w and other.x < self.x + self.w
                and self.y < other.y + other.h and other.y < self.y + self.h)


@dataclass(frozen=True)
class Observation:
    body: str
    firmware: str
    menu_mode: str
    context: str
    orientation: str
    size: tuple[int, int]
    ready: bool
    stock_compositing_verified: bool
    warning_state: str
    focus_assist_state: str
    busy: bool
    touch_controls_active: bool
    captured_ms: int
    protected_regions: tuple[Rect, ...]
    values: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Cell:
    key: str
    label: str
    value: str
    rect: Rect


@dataclass(frozen=True)
class Layout:
    owner: Literal["stock", "simple"]
    size: tuple[int, int]
    reason: str
    cells: tuple[Cell, ...] = ()
    omitted: tuple[str, ...] = ()


@dataclass(frozen=True)
class Update:
    kind: Literal["none", "full", "cells"]
    regions: tuple[Rect, ...] = ()


def _display(key: str, value: str) -> str:
    if key == "remaining":
        return f"{value} shots"
    if key == "iso":
        return f"ISO {value}"
    if key == "ev":
        return f"EV {value}"
    if key == "film":
        return f"FS {value}"
    if key == "wb":
        return f"WB {value}"
    return value


def _row(keys: tuple[str, ...], y: int, w: int, values: dict[str, str]) -> tuple[Cell, ...]:
    gap, margin, height = 6, 12, 26
    # Eight pixels per glyph conservatively budgets our 12px monospace mock.
    widths = [8 * len(_display(key, values[key])) + 12 for key in keys]
    spare = w - 2 * margin - gap * (len(keys) - 1) - sum(widths)
    if spare < 0:
        raise ValueError("text exceeds single-line budget")
    each, remainder = divmod(spare, len(keys))
    cells = []
    x = margin
    for index, (key, minimum) in enumerate(zip(keys, widths, strict=True)):
        width = minimum + each + (1 if index < remainder else 0)
        cells.append(Cell(key, LABELS[key], values[key], Rect(x, y, width, height)))
        x += width + gap
    return tuple(cells)


def _text_ok(value: object) -> bool:
    return (type(value) is str and bool(value.strip()) and len(value) <= 28
            and all(32 <= ord(c) <= 126 for c in value))


def _essential_ok(values: dict[str, str]) -> bool:
    """Conservative fixture display formats; unknown real formats delegate to stock."""
    if values["mode"] not in ("P", "A", "S", "M", "AUTO", "C1", "C2", "C3", "C4"):
        return False
    if values["focus"] not in ("MF", "AF-S", "AF-C"):
        return False
    battery = re.fullmatch(r"(\d{1,3})%", values["battery"])
    remaining = re.fullmatch(r"(\d{1,5})\+?", values["remaining"])
    if not battery or not 1 <= int(battery[1]) <= 100:
        return False
    if not remaining or int(remaining[1]) == 0:
        return False
    if not re.fullmatch(r"1/[1-9]\d{0,5}|[1-9]\d?(?:\.\d+)?s|0\.\d+s", values["shutter"]):
        return False
    if not re.fullmatch(r"f/[1-9]\d?(?:\.\d+)?", values["aperture"]):
        return False
    if not re.fullmatch(r"(?:AUTO )?[1-9]\d{1,5}", values["iso"]):
        return False
    if not re.fullmatch(r"[+-]?\d(?:\.\d{1,2})?", values["ev"]):
        return False
    return True


def layout(observation: Observation, optional: tuple[str, ...], now_ms: int) -> Layout:
    """Fail back to stock on uncertainty. Render only a verified clear still display."""
    s = observation
    stock = lambda reason: Layout("stock", s.size, reason)
    if (s.body, s.firmware) != (BODY, FIRMWARE):
        return stock("identity")
    if s.menu_mode != "simple" or s.context != "still-live-view":
        return stock("mode or context")
    if s.ready is not True or s.stock_compositing_verified is not True:
        return stock("stock compositing unverified")
    if (s.warning_state != "clear" or s.focus_assist_state != "normal"
            or s.busy is not False or s.touch_controls_active is not False):
        return stock("warning, busy, assist, or touch")
    if (type(now_ms) is not int or type(s.captured_ms) is not int
            or s.captured_ms < 0 or not 0 <= now_ms - s.captured_ms <= MAX_AGE_MS):
        return stock("stale or invalid observation")
    if (type(s.orientation) is not str or s.orientation not in SIZES
            or type(s.size) is not tuple or any(type(v) is not int for v in s.size)
            or s.size != SIZES[s.orientation]):
        return stock("unsupported geometry")
    w, h = s.size
    if (type(s.protected_regions) is not tuple or not s.protected_regions
            or any(not isinstance(r, Rect) or not r.inside(w, h)
                   for r in s.protected_regions)):
        return stock("unknown protected content")
    if (type(optional) is not tuple or any(k not in OPTIONAL for k in optional)
            or len(set(optional)) != len(optional)):
        return stock("invalid optional configuration")
    if type(s.values) is not tuple:
        return stock("invalid observation")
    values: dict[str, str] = {}
    for pair in s.values:
        if (type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not str
                or pair[0] in values or not _text_ok(pair[1])):
            return stock("invalid observation")
        values[pair[0]] = pair[1]
    if any(k not in values for k in CORE):
        return stock("missing essential value")
    if not _essential_ok(values):
        return stock("unknown or inconsistent essential reading")
    # Exactly two single-line strips. Optional items are ranked in user order;
    # omit a missing or oversize optional value rather than hiding an essential.
    included: tuple[str, ...] = ()
    try:
        _row(CORE[:3], 12, w, values)
        bottom = _row(CORE[3:], h - 38, w, values)
        for key in optional:
            if key not in values:
                continue
            try:
                _row((CORE[0], *included, key, *CORE[1:3]), 12, w, values)
            except ValueError:
                continue
            included += (key,)
        cells = _row((CORE[0], *included, *CORE[1:3]), 12, w, values) + bottom
    except ValueError:
        return stock("text or layout capacity")
    for index, cell in enumerate(cells):
        if not cell.rect.inside(w, h):
            return stock("out of bounds")
        if any(cell.rect.intersects(r) for r in s.protected_regions):
            return stock("would cover protected content")
        if any(cell.rect.intersects(previous.rect) for previous in cells[:index]):
            return stock("cell overlap")
    return Layout("simple", s.size, "", cells, tuple(k for k in optional if k not in included))


def update(previous: Layout, current: Layout) -> Update:
    """Synthetic dirty-region contract, not measured runtime optimization."""
    if previous == current:
        return Update("none")
    # Any ownership, geometry or cell identity transition redraws the full canvas.
    if (previous.owner != current.owner or previous.size != current.size
            or tuple((c.key, c.rect) for c in previous.cells)
            != tuple((c.key, c.rect) for c in current.cells)):
        return Update("full")
    if current.owner == "stock":
        return Update("none")  # stock renderer owns output
    regions = tuple(b.rect for a, b in zip(previous.cells, current.cells, strict=True) if a != b)
    return Update("cells", regions) if regions else Update("none")


def fixture(orientation: str = "landscape") -> Observation:
    w, h = SIZES[orientation]
    return Observation(
        BODY, FIRMWARE, "simple", "still-live-view", orientation, (w, h),
        True, True, "clear", "normal", False, False, 10,
        (Rect(w // 2 - 50, h // 2 - 40, 100, 80),),
        tuple(zip(CORE + OPTIONAL, (
            "A", "86%", "1240", "1/250", "f/5.6", "400", "+0.3", "MF",
            "Golden Hour", "Nostalgic Neg.", "Daylight", "25mm",
        ), strict=True)),
    )


def to_svg(result: Layout, observation: Observation) -> str:
    """A labeled synthetic diagram, not a camera screenshot or image renderer."""
    w, h = SIZES.get(observation.orientation, SIZES["landscape"]) if type(observation.orientation) is str else SIZES["landscape"]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h+22}" viewBox="0 0 {w} {h+22}">',
        '<defs><linearGradient id="bg" x2="0" y2="1"><stop stop-color="#294955"/>'
        '<stop offset="1" stop-color="#162e3c"/></linearGradient></defs>',
        f'<rect width="{w}" height="{h}" fill="url(#bg)"/>',
    ]
    if result.owner == "stock":
        parts.append(f'<text x="{w//2}" y="{h//2}" text-anchor="middle" '
                     f'font-family="sans-serif" font-size="17" fill="white">'
                     f'STOCK DISPLAY: {escape(result.reason)}</text>')
    else:
        for r in observation.protected_regions:
            parts.append(f'<rect x="{r.x}" y="{r.y}" width="{r.w}" height="{r.h}" '
                         'fill="none" stroke="#b9d6dd" stroke-dasharray="4 5"/>')
        for c in result.cells:
            r = c.rect
            parts.append(f'<rect x="{r.x}" y="{r.y}" width="{r.w}" height="{r.h}" '
                         'rx="4" fill="#0c2029" fill-opacity="0.86"/>')
            parts.append(f'<text x="{r.x+r.w//2}" y="{r.y+18}" text-anchor="middle" '
                         f'font-family="monospace" font-size="12" fill="white">'
                         f'{escape(_display(c.key, c.value))}</text>')
    parts.append(f'<rect x="0" y="{h}" width="{w}" height="22" fill="#162e3c"/>')
    parts.append(f'<text x="{w//2}" y="{h+15}" text-anchor="middle" '
                 'font-family="sans-serif" font-size="11" fill="#a8c8d1">'
                 'SYNTHETIC HOST PREVIEW - NOT CAMERA OUTPUT</text>')
    return "\n".join(parts + ["</svg>"])


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--orientation", choices=tuple(SIZES), default="landscape")
    parser.add_argument("--mode", choices=("simple", "full"), default="simple")
    parser.add_argument("--warning", action="store_true")
    parser.add_argument("--optional", choices=OPTIONAL, nargs="*", default=["profile", "film"])
    args = parser.parse_args()
    state = replace(fixture(args.orientation), menu_mode=args.mode,
                    warning_state="active" if args.warning else "clear")
    print(to_svg(layout(state, tuple(args.optional), 10), state))


if __name__ == "__main__":
    main()
