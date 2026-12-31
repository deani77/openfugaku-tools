import json
import unittest

from menu_model import (
    ALL_SETTINGS, BODY, FIRMWARE, ITEMS, DEFAULT_IDS, Request, ShortcutMenu,
    StockState, demo, parse_profile, MAX_PROFILE_BYTES,
)


def profile(items=DEFAULT_IDS, **changes):
    return json.dumps(dict(schema=1, body=BODY, firmware=FIRMWARE,
                           items=list(items), menu_mode="simple") | changes).encode()


def state(**changes):
    return StockState(**(dict(body=BODY, firmware=FIRMWARE, context="still",
                             ready=True, available=frozenset(ITEMS)) | changes))


class ProfileTests(unittest.TestCase):
    def test_order(self):
        self.assertEqual(parse_profile(profile(("mf-assist", "film-simulation"))).items,
                         ("mf-assist", "film-simulation"))

    def test_exact_profile_size_boundary(self):
        raw = profile()
        raw += b" " * (MAX_PROFILE_BYTES - len(raw))
        self.assertEqual(parse_profile(raw).items, DEFAULT_IDS)
        with self.assertRaises(ValueError):
            parse_profile(raw + b" ")

    def test_invalid_profiles_fail_closed(self):
        invalid = [b"", b"{}", b"[]", b"\xff", b" " * (MAX_PROFILE_BYTES + 1),
                   profile(schema=True), profile(schema=2), profile(body="xe5"),
                   profile(firmware="1.31"), profile(extra=0), profile(()),
                   profile(menu_mode="hidden"), profile(menu_mode=[]),
                   profile(("bad",)), profile((ALL_SETTINGS,)),
                   profile(("tone", "tone")), profile((1,)), profile(({},)),
                   b'{"schema":1,"schema":1,"body":"xm5","firmware":"1.30","items":["tone"]}']
        for raw in invalid:
            with self.subTest(raw=raw[:80]):
                with self.assertRaises((ValueError, RecursionError)):
                    parse_profile(raw)
                menu = ShortcutMenu(raw)
                menu.observe(state(), 0)
                menu.open()
                self.assertEqual(menu.view, "stock")
                self.assertEqual(menu.rows(), ())


class MenuTests(unittest.TestCase):
    def setUp(self):
        self.menu = ShortcutMenu(profile(), timeout_ms=100)
        self.menu.observe(state(), 0)
        self.menu.open()

    def test_full_mode_bypasses_overlay(self):
        m = ShortcutMenu(profile(menu_mode="full"))
        m.observe(state(), 0)
        m.open()
        self.assertEqual(m.view, "stock")
        self.assertEqual(m.rows(), ())
        self.assertIsNone(m.choose("tone", 1))

    def test_mode_switch_is_reversible_and_cancels_request(self):
        r = self.menu.choose("tone", 1)
        self.menu.set_menu_mode("full")
        self.menu.open()
        self.assertEqual(self.menu.view, "stock")
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 2))
        self.menu.set_menu_mode("simple")
        self.menu.open()
        self.assertEqual(self.menu.view, "shortcuts")
        self.assertEqual(self.menu.rows()[-1][0], ALL_SETTINGS)

    def test_all_settings_is_temporary_not_preference(self):
        self.menu.choose(ALL_SETTINGS, 1)
        self.assertEqual(self.menu.menu_mode, "simple")
        self.menu.open()
        self.assertEqual(self.menu.view, "shortcuts")

    def test_invalid_profile_cannot_enable_simple(self):
        m = ShortcutMenu(b"{}")
        m.observe(state(), 0)
        m.set_menu_mode("simple")
        m.open()
        self.assertEqual(m.menu_mode, "full")
        self.assertEqual(m.view, "stock")

    def test_demo_explicit_full_mode(self):
        output = demo(profile(), "tone", menu_mode="full")
        self.assertIn("Menu preference: full", output)
        self.assertIn("Stock menu only", output)
        self.assertIn("No route request emitted", output)

    def test_all_settings_is_always_last(self):
        self.assertEqual(self.menu.rows()[-1][0], ALL_SETTINGS)
        self.assertEqual(len(self.menu.rows()), len(DEFAULT_IDS) + 1)

    def test_all_settings_remains_with_empty_availability(self):
        self.menu.observe(state(available=frozenset()), 1)
        self.assertEqual([row[0] for row in self.menu.rows()], [ALL_SETTINGS])

    def test_user_order(self):
        m = ShortcutMenu(profile(("focus-check", "film-simulation")))
        m.observe(state(), 0)
        m.open()
        self.assertEqual([row[0] for row in m.rows()],
                         ["focus-check", "film-simulation", ALL_SETTINGS])

    def test_unavailable_not_routed(self):
        self.menu.observe(state(available=frozenset({"tone"})), 1)
        self.assertIsNone(self.menu.choose("mf-assist", 2))
        self.assertEqual(self.menu.choose("tone", 3).target, "tone")

    def test_all_settings_fallback(self):
        self.assertIsNone(self.menu.choose(ALL_SETTINGS, 1))
        self.assertEqual(self.menu.view, "stock")

    def test_other_contexts_bypass(self):
        for change in (dict(context="movie"), dict(context="playback"),
                       dict(context="unknown"), dict(ready=False),
                       dict(body="xe5"), dict(firmware="1.31")):
            with self.subTest(change=change):
                self.menu.observe(state(**change), 1)
                self.menu.open()
                self.assertEqual(self.menu.view, "stock")
                self.assertIsNone(self.menu.choose("tone", 1))

    def test_one_request_while_waiting(self):
        r = self.menu.choose("tone", 1)
        self.assertEqual(r, Request(1, "tone", 101))
        for _ in range(20):
            self.menu.open()
            self.assertIsNone(self.menu.choose("tone", 2))
            self.assertEqual(self.menu.pending, r)
        self.assertTrue(self.menu.acknowledge(r.sequence, "tone", 3))
        self.assertEqual(self.menu.view, "stock")
        self.assertIsNone(self.menu.pending)

    def test_boolean_sequence_does_not_acknowledge(self):
        r = self.menu.choose("tone", 1)
        self.assertFalse(self.menu.acknowledge(True, "tone", 2))
        self.assertEqual(self.menu.pending, r)
        self.assertTrue(self.menu.acknowledge(r.sequence, "tone", 3))

    def test_duplicate_ack_ignored(self):
        r = self.menu.choose("tone", 1)
        self.assertTrue(self.menu.acknowledge(r.sequence, "tone", 2))
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 3))

    def test_all_settings_cancels_wait(self):
        r = self.menu.choose("tone", 1)
        self.assertIsNone(self.menu.choose(ALL_SETTINGS, 2))
        self.assertEqual(self.menu.view, "stock")
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 3))

    def test_wrong_page_fallback(self):
        r = self.menu.choose("tone", 1)
        self.assertFalse(self.menu.acknowledge(r.sequence, "af-mode", 2))
        self.assertEqual(self.menu.view, "stock")

    def test_stale_ack_cannot_complete_new_request(self):
        old = self.menu.choose("tone", 1)
        self.menu.fallback()
        self.menu.open()
        new = self.menu.choose("tone", 2)
        self.assertNotEqual(old.sequence, new.sequence)
        self.assertFalse(self.menu.acknowledge(old.sequence, "tone", 3))
        self.assertEqual(self.menu.pending, new)
        self.assertTrue(self.menu.acknowledge(new.sequence, "tone", 4))

    def test_timeout_and_late_ack(self):
        r = self.menu.choose("tone", 1)
        self.menu.tick(r.deadline_ms)
        self.assertEqual(self.menu.view, "stock")
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 102))
        self.assertIsNone(self.menu.pending)

    def test_confirmation_at_deadline_fails(self):
        r = self.menu.choose("tone", 1)
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", r.deadline_ms))
        self.assertEqual(self.menu.view, "stock")

    def test_availability_change_cancels(self):
        r = self.menu.choose("tone", 1)
        self.menu.observe(state(available=frozenset({"af-mode"})), 2)
        self.assertIsNone(self.menu.pending)
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 3))

    def test_same_timestamp_mode_change_cancels(self):
        r = self.menu.choose("tone", 1)
        self.menu.observe(state(context="movie"), 1)
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 1))
        self.assertEqual(self.menu.view, "stock")

    def test_camera_mode_change_cancels(self):
        r = self.menu.choose("tone", 1)
        self.menu.observe(state(context="movie"), 2)
        self.assertEqual(self.menu.view, "stock")
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 3))

    def test_back_cancels(self):
        r = self.menu.choose("tone", 1)
        self.menu.fallback()
        self.assertFalse(self.menu.acknowledge(r.sequence, "tone", 2))
        self.assertIsNone(self.menu.pending)

    def test_stock_on_time_regression(self):
        self.menu.choose("tone", 5)
        self.menu.tick(4)
        self.assertEqual(self.menu.view, "stock")

    def test_demo_success_and_timeout(self):
        self.assertIn("Synthetic page confirmed: True", demo(profile(), "tone"))
        self.assertIn("no retry", demo(profile(), "tone", timeout=True))
        self.assertIn("Stock menu only", demo(b"{}", None))

    def test_default_profile_is_reversible(self):
        self.assertEqual(parse_profile(profile()).items, DEFAULT_IDS)
        self.menu.fallback()
        self.menu.open()
        self.assertEqual([row[0] for row in self.menu.rows()],
                         [*DEFAULT_IDS, ALL_SETTINGS])


if __name__ == "__main__":
    unittest.main()
