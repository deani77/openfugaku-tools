from dataclasses import replace
import unittest
import xml.etree.ElementTree as ET

from hud_model import CORE, OPTIONAL, Rect, SIZES, MAX_AGE_MS, fixture, layout, update, to_svg


class HudTests(unittest.TestCase):
    def setUp(self):
        self.state = fixture()
        self.optional = ("profile", "film")
        self.base = layout(self.state, self.optional, 10)

    def test_essentials_always_present(self):
        for direction in SIZES:
            for optional in ((), self.optional, OPTIONAL):
                state = fixture(direction)
                result = layout(state, optional, 10)
                self.assertEqual(result.owner, "simple")
                self.assertEqual(set(c.key for c in result.cells) | set(result.omitted), set(CORE) | set(optional))
                self.assertTrue(set(CORE).issubset(c.key for c in result.cells))

    def test_two_single_line_strips_in_both_orientations(self):
        for direction in SIZES:
            state = fixture(direction)
            result = layout(state, OPTIONAL, 10)
            top = [c for c in result.cells if c.rect.y == 12]
            bottom = [c for c in result.cells if c.rect.y == state.size[1]-38]
            self.assertTrue(set(CORE[:3]).issubset(c.key for c in top))
            self.assertEqual([c.key for c in bottom], list(CORE[3:]))
            self.assertEqual(len(top)+len(bottom), len(result.cells))
            self.assertEqual({c.rect.h for c in result.cells}, {26})
            svg = to_svg(result, state)
            self.assertIn("86%", svg)
            self.assertIn("1240 shots", svg)
            self.assertIn("ISO 400", svg)

    def test_optional_overflow_does_not_drop_bottom_or_later_fit(self):
        state = fixture("portrait")
        state = replace(state, values=tuple((k,"X"*28 if k=="film" else v)
                                           for k,v in state.values))
        result = layout(state, ("profile", "film", "focal_length"), 10)
        self.assertEqual(result.owner, "simple")
        self.assertEqual(result.omitted, ("film",))
        self.assertIn("focal_length", [c.key for c in result.cells])
        self.assertEqual([c.key for c in result.cells if c.rect.y==state.size[1]-38],
                         list(CORE[3:]))

    def test_optional_fit_prioritizes_core(self):
        state = fixture("portrait")
        all_values = layout(state, OPTIONAL, 10)
        self.assertEqual(all_values.owner, "simple")
        self.assertTrue(all_values.omitted)
        self.assertEqual(set(c.key for c in all_values.cells) | set(all_values.omitted),
                         set(CORE) | set(OPTIONAL))
        self.assertTrue(set(CORE).issubset(c.key for c in all_values.cells))

    def test_both_orientations_nonoverlapping(self):
        for direction in SIZES:
            state = fixture(direction)
            result = layout(state, OPTIONAL, 10)
            self.assertEqual(result.owner, "simple")
            for i, cell in enumerate(result.cells):
                self.assertTrue(cell.rect.inside(*state.size))
                self.assertFalse(any(cell.rect.intersects(x.rect) for x in result.cells[:i]))
                self.assertFalse(any(cell.rect.intersects(r) for r in state.protected_regions))

    def test_full_movie_playback_menu_bypass(self):
        for changes in (dict(menu_mode="full"), dict(context="movie"),
                        dict(context="playback"), dict(context="menu"),
                        dict(body="xe5"), dict(firmware="1.31")):
            with self.subTest(changes=changes):
                self.assertEqual(layout(replace(self.state, **changes), (), 10).owner, "stock")

    def test_warn_or_unknown_bypass(self):
        for changes in (dict(warning_state="active"), dict(warning_state="unknown"),
                        dict(focus_assist_state="magnified"), dict(focus_assist_state="peaking"),
                        dict(focus_assist_state="unknown"), dict(busy=True),
                        dict(touch_controls_active=True), dict(ready=False),
                        dict(stock_compositing_verified=False), dict(busy=None)):
            with self.subTest(changes=changes):
                self.assertEqual(layout(replace(self.state, **changes), (), 10).owner, "stock")

    def test_invalid_or_stale_timestamp(self):
        for now in (-1, 9, 10+MAX_AGE_MS+1, True):
            self.assertEqual(layout(self.state, (), now).owner, "stock")
        self.assertEqual(layout(self.state, (), 10+MAX_AGE_MS).owner, "simple")

    def test_bad_geometry(self):
        for changes in (dict(size=(1920,1080)), dict(size=(720.0,480.0)), dict(orientation=[]), dict(orientation="unknown"),
                        dict(protected_regions=()), dict(protected_regions=(Rect(-1,0,10,10),)),
                        dict(protected_regions=(Rect(0,0,0,10),))):
            self.assertEqual(layout(replace(self.state, **changes), (), 10).owner, "stock")

    def test_core_cannot_hide(self):
        self.assertEqual(set(c.key for c in layout(self.state, (), 10).cells), set(CORE))

    def test_missing_core_retains_stock(self):
        for key in CORE:
            s = replace(self.state, values=tuple((k,v) for k,v in self.state.values if k != key))
            self.assertEqual(layout(s, (), 10).owner, "stock")

    def test_optional_missing_omitted(self):
        s = replace(self.state, values=tuple((k,v) for k,v in self.state.values if k != "profile"))
        result = layout(s, self.optional, 10)
        self.assertEqual(result.owner, "simple")
        self.assertEqual(set(c.key for c in result.cells), set(CORE) | {"film"})

    def test_duplicate_or_unknown_optional(self):
        for optional in (("profile","profile"), ("warning",), ("shutter",)):
            self.assertEqual(layout(self.state, optional, 10).owner, "stock")

    def test_oversize_value_retains_stock(self):
        s = replace(self.state, values=tuple((k,"1234567890123456789012345678" if k=="shutter" else v)
                                           for k,v in self.state.values))
        self.assertEqual(layout(s, (), 10).owner, "stock")

    def test_invalid_values(self):
        for bad in ("", "    ", "\n", None, 4):
            s = replace(self.state, values=tuple((k,bad if k=="iso" else v) for k,v in self.state.values))
            self.assertEqual(layout(s, (), 10).owner, "stock")
        s = replace(self.state, values=self.state.values+self.state.values[:1])
        self.assertEqual(layout(s, (), 10).owner, "stock")

    def test_invalid_essential_formats_and_contradictory_warnings(self):
        for key, bad in (("shutter","?"), ("iso","AUTO"), ("aperture","---"),
                         ("mode","?"), ("ev","?"), ("battery","101%"),
                         ("battery","0%"), ("remaining","0")):
            with self.subTest(key=key, bad=bad):
                s = replace(self.state, values=tuple((k,bad if k==key else v)
                                                    for k,v in self.state.values))
                self.assertEqual(layout(s, (), 10).owner, "stock")

    def test_unknown_focus_mode_refuses(self):
        s = replace(self.state, values=tuple((k,"?" if k=="focus" else v) for k,v in self.state.values))
        self.assertEqual(layout(s, (), 10).owner, "stock")

    def test_protected_overlap_refuses(self):
        r = self.base.cells[0].rect
        self.assertEqual(layout(replace(self.state, protected_regions=(r,)), self.optional, 10).owner,
                         "stock")

    def test_same_frame_no_dirty_regions(self):
        self.assertEqual(update(self.base, self.base).kind, "none")

    def test_one_changed_value_one_region(self):
        s = replace(self.state, values=tuple((k,"800" if k=="iso" else v)
                                           for k,v in self.state.values))
        result = update(self.base, layout(s, self.optional, 10))
        self.assertEqual(result.kind, "cells")
        self.assertEqual(result.regions, tuple(c.rect for c in self.base.cells if c.key=="iso"))

    def test_warning_transition_requests_full_redraw(self):
        warning = layout(replace(self.state, warning_state="active"), self.optional, 10)
        self.assertEqual(update(self.base, warning).kind, "full")
        self.assertEqual(update(warning, self.base).kind, "full")

    def test_orientation_and_optional_change_full_redraw(self):
        rotated = layout(fixture("portrait"), self.optional, 10)
        without = layout(self.state, (), 10)
        self.assertEqual(update(self.base, rotated).kind, "full")
        self.assertEqual(update(self.base, without).kind, "full")

    def test_svg_valid_and_escaped(self):
        s = replace(self.state, values=tuple((k,"A&B" if k=="profile" else v)
                                           for k,v in self.state.values))
        svg = to_svg(layout(s, self.optional, 10), s)
        self.assertIn("A&amp;B", svg)
        self.assertIn("SYNTHETIC HOST PREVIEW", svg)
        ET.fromstring(svg)

    def test_stock_preview_no_synthetic_cells(self):
        result = layout(replace(self.state, warning_state="active"), self.optional, 10)
        self.assertFalse(result.cells)
        self.assertIn("STOCK DISPLAY", to_svg(result, self.state))


if __name__ == "__main__":
    unittest.main()
