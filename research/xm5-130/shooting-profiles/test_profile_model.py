from dataclasses import replace
import unittest

from profile_model import (
    BODY, FIRMWARE, PROFILES, WRITABLE, Change, demo_state, make_plan,
    simulate_apply, simulate_restore, available_profiles, ProfileSession,
)


class ProfileTests(unittest.TestCase):
    def test_switch_profiles_and_restore_original_baseline(self):
        initial = demo_state(250)
        session = ProfileSession(initial)
        first = session.select("golden-hour", initial)
        second = session.select("blue-hour", first)
        third = session.select("portrait", second)
        self.assertEqual(dict(third.values)["film_simulation"], "Astia")
        self.assertEqual(dict(third.values)["auto_iso_min_shutter_denominator"], 250)
        result = session.exit(third)
        self.assertEqual(result, replace(initial, revision=4))
        with self.assertRaises(ValueError):
            session.select("night", result)

    def test_switch_with_external_edit_refuses(self):
        initial = demo_state(80)
        session = ProfileSession(initial)
        active = session.select("night", initial)
        edited = replace(active, revision=active.revision + 1)
        with self.assertRaises(ValueError):
            session.select("portrait", edited)
        with self.assertRaises(ValueError):
            session.exit(edited)
        self.assertEqual(session.current, active)

    def test_switch_with_unsupported_profile_keeps_active(self):
        initial = demo_state(80)
        session = ProfileSession(initial)
        active = session.select("night", initial)
        with self.assertRaises(ValueError):
            session.select("unknown", active)
        self.assertEqual(session.current, active)
        self.assertEqual(session.exit(active).values, initial.values)

    def test_selectable_profiles_only_in_simple(self):
        state = demo_state(80)
        self.assertEqual(available_profiles(state), tuple(PROFILES))
        self.assertEqual(available_profiles(replace(state, menu_mode="full")), ())
        self.assertEqual(available_profiles(replace(state, context="movie")), ())

    def test_selectable_profile_filters_unavailable_film(self):
        state = demo_state(80)
        allowed = tuple((k, ("Provia", "Astia") if k=="film_simulation" else v)
                        for k,v in state.allowed)
        self.assertEqual(available_profiles(replace(state, allowed=allowed)), ("portrait",))

    def test_altered_scalar_type_refused(self):
        source = demo_state(80)
        plan = make_plan("golden-hour", source)
        changes = tuple(replace(c, after=True) if c.key=="wb_red" else c
                        for c in plan.changes)
        with self.assertRaisesRegex(ValueError, "stale or altered"):
            simulate_apply(replace(plan, changes=changes), source)

    def test_restore_rejects_bool_alias(self):
        source = demo_state(80)
        plan = make_plan("golden-hour", source)
        result = simulate_apply(plan, source)
        altered = tuple((k, True if k=="wb_red" else v) for k,v in result.values)
        with self.assertRaises(ValueError):
            simulate_restore(plan, replace(result, values=altered))

    def test_six_profiles(self):
        self.assertEqual(tuple(PROFILES), ("landscape", "portrait", "golden-hour",
                                           "blue-hour", "street", "night"))

    def test_each_profile_is_deterministic_and_reversible(self):
        for key in PROFILES:
            for floor in (60, 80, 250):
                with self.subTest(profile=key, lens_floor=floor):
                    source = demo_state(floor)
                    plan = make_plan(key, source)
                    self.assertEqual(plan, make_plan(key, source))
                    result = simulate_apply(plan, source)
                    self.assertEqual(result.revision, source.revision + 1)
                    self.assertEqual(simulate_restore(plan, result),
                                     replace(source, revision=source.revision + 2))
                    self.assertEqual(source, demo_state(floor))

    def test_expected_lens_floor(self):
        for floor in (60, 80, 250):
            for key, p in PROFILES.items():
                result = simulate_apply(make_plan(key, demo_state(floor)), demo_state(floor))
                self.assertEqual(dict(result.values)["auto_iso_min_shutter_denominator"],
                                 max(p.shutter_floor, floor))

    def test_expected_look_and_exposure(self):
        for key, p in PROFILES.items():
            result = simulate_apply(make_plan(key, demo_state(80)), demo_state(80))
            values = dict(result.values)
            self.assertEqual(values["film_simulation"], p.film)
            self.assertEqual(values["white_balance"], p.wb)
            self.assertEqual(values["wb_red"], p.red)
            self.assertEqual(values["wb_blue"], p.blue)
            self.assertEqual(values["highlight_half_steps"], p.highlight_half_steps)
            self.assertEqual(values["shadow_half_steps"], p.shadow_half_steps)
            self.assertEqual(values["iso_mode"], "AUTO")
            self.assertEqual(values["auto_iso_base"], 160)
            self.assertEqual(values["auto_iso_max"], p.iso_max)
            self.assertEqual(values["dynamic_range"], "DR100")

    def test_protected_settings_and_manual_focus(self):
        source = demo_state(250)
        for key in PROFILES:
            result = simulate_apply(make_plan(key, source), source)
            self.assertEqual({k:v for k,v in result.values if k not in WRITABLE},
                             {k:v for k,v in source.values if k not in WRITABLE})
            self.assertEqual(result.focus_mode, "MF")
            self.assertEqual(result.dial, "A")

    def test_other_focus_modes_are_preserved(self):
        for mode in ("AF-S", "AF-C"):
            source = replace(demo_state(80), focus_mode=mode)
            result = simulate_apply(make_plan("portrait", source), source)
            self.assertEqual(result.focus_mode, mode)

    def test_program_mode(self):
        source = replace(demo_state(80), dial="P")
        self.assertEqual(simulate_apply(make_plan("street", source), source).dial, "P")

    def test_wrong_context_and_dial_refused(self):
        for changes in (dict(body="xe5"), dict(firmware="1.31"), dict(menu_mode="full"),
                        dict(context="movie"), dict(context="playback"),
                        dict(dial="M"), dict(dial="S"), dict(dial="AUTO"), dict(dial="C1"),
                        dict(focus_mode="unknown")):
            with self.subTest(changes=changes):
                with self.assertRaises(ValueError):
                    make_plan("portrait", replace(demo_state(80), **changes))

    def test_unverified_guards(self):
        for key in ("ready", "transient_settings_verified", "custom_auto_update_off",
                    "film_dial_allows_selection", "dr_priority_off"):
            for value in (False, None, 1):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(ValueError):
                        make_plan("portrait", replace(demo_state(80), **{key: value}))

    def test_unknown_lens_and_bad_revision(self):
        for changes in (dict(lens_shutter_floor=None), dict(lens_shutter_floor=0),
                        dict(lens_shutter_floor=True), dict(lens_shutter_floor="250"), dict(lens_shutter_floor=4001),
                        dict(revision=-1), dict(revision=True)):
            with self.assertRaises(ValueError):
                make_plan("street", replace(demo_state(80), **changes))

    def test_unsupported_exact_shutter_does_not_substitute(self):
        with self.assertRaisesRegex(ValueError, "unsupported target"):
            make_plan("street", demo_state(333))

    def test_missing_observed_fields(self):
        source = demo_state(80)
        for key in WRITABLE:
            with self.subTest(key=key):
                absent = replace(source, values=tuple(row for row in source.values if row[0]!=key))
                with self.assertRaisesRegex(ValueError, "missing verified field"):
                    make_plan("night", absent)

    def test_missing_capability(self):
        source = demo_state(80)
        for key in WRITABLE:
            absent = replace(source, allowed=tuple(row for row in source.allowed if row[0]!=key))
            with self.assertRaises(ValueError):
                make_plan("night", absent)

    def test_unsupported_film(self):
        source = demo_state(80)
        allowed = tuple((k, ("Provia",) if k=="film_simulation" else v) for k,v in source.allowed)
        with self.assertRaisesRegex(ValueError, "unsupported target"):
            make_plan("portrait", replace(source, allowed=allowed))

    def test_unknown_profile(self):
        with self.assertRaises(ValueError):
            make_plan("sports", demo_state(80))

    def test_no_boolean_value_alias(self):
        source = demo_state(80)
        values = tuple((k, False if k=="wb_red" else v) for k,v in source.values)
        with self.assertRaises(ValueError):
            make_plan("portrait", replace(source, values=values))

    def test_duplicate_fields_refused(self):
        source = demo_state(80)
        with self.assertRaises(ValueError):
            make_plan("portrait", replace(source, values=source.values+source.values[:1]))
        with self.assertRaises(ValueError):
            make_plan("portrait", replace(source, allowed=source.allowed+source.allowed[:1]))

    def test_stale_plan_refused(self):
        source = demo_state(80)
        plan = make_plan("portrait", source)
        with self.assertRaisesRegex(ValueError, "stale"):
            simulate_apply(plan, replace(source, revision=1))
        with self.assertRaises(ValueError):
            simulate_apply(plan, replace(source, menu_mode="full"))

    def test_altered_plan_refused(self):
        source = demo_state(80)
        plan = make_plan("portrait", source)
        amended = replace(plan, changes=plan.changes+(Change("C1","unchanged","changed"),))
        with self.assertRaisesRegex(ValueError, "stale or altered"):
            simulate_apply(amended, source)

    def test_restore_refuses_changed_protected_slot(self):
        source = demo_state(80)
        plan = make_plan("portrait", source)
        result = simulate_apply(plan, source)
        edited = replace(result, values=tuple(
            (k, "user edit" if k=="C1" else v) for k,v in result.values))
        with self.assertRaisesRegex(ValueError, "state changed"):
            simulate_restore(plan, edited)
        self.assertEqual(dict(edited.values)["C1"], "user edit")

    def test_restore_never_clobbers_new_edit(self):
        source = demo_state(80)
        plan = make_plan("portrait", source)
        result = simulate_apply(plan, source)
        with self.assertRaisesRegex(ValueError, "state changed"):
            simulate_restore(plan, replace(result, revision=result.revision+1))

    def test_duplicate_application_refused(self):
        source = demo_state(80)
        plan = make_plan("portrait", source)
        result = simulate_apply(plan, source)
        with self.assertRaises(ValueError):
            simulate_apply(plan, result)


if __name__ == "__main__":
    unittest.main()
