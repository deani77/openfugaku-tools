# X-M5 SD recipe library readiness

Goal: at least eight named recipes selectable on X-M5 1.30 without changing the
four physical custom dial slots or writing a replacement to internal flash.
This is a preparation branch, not firmware. June 2027 is an aspirational target.

Existing Fujimod releases for other cameras already provide an SD library of
up to 255 named recipes. Reuse the existing `FUJIMOD/RECIPES/*.JSN` format
and existing reader when accessible; do not create a new DAT format, stock
updater, parallel runtime library, or unverified camera property mapping.

References:
- https://fujimod.com/releases/0.2.2/
- https://fujimod.com/docs/manual/edit-save-custom-setting/
- `apps/companion/core/src/recipes.rs`: filename rules, offline import/export,
  preservation of documents; `recipes/fields.rs`: companion field choices.
- `crates/qr/README.md`: Fujimod JSON is distinct from stock PTP property
  patches, and QR transfer has a separate size limit.
- `apps/web/src/home/sd-boot-v2/plan.ts`: release-provided recipe assets.
- `crates/fuji-ptp/src/recipe.rs`: typed stock PTP values, not the SD format.

This research helper stages already-prepared Fujimod JSON recipe documents
in a *new local directory* (never an updater DAT or a device operation). It
validates only a conservative transport subset: canonical 8.3 names,
distinct names case-insensitively, strict JSON object, nonempty name and
film_simulation, no duplicate keys, and at most 255 files. It preserves the
original JSON bytes, unknown fields, credits, numeric zero and half-steps.
It does not assert arbitrary fields or recipes are accepted on the X-M5.
The 64 KiB per-file bound is a host-side safety limit for this prototype,
not a claimed Fujimod runtime limit.

## Integration and acceptance criteria

1. Validate eight distinct synthetic recipes and one 255-file boundary
   on the host; rejecting malformed input, duplicate names, and an existing
   output directory must never modify the input or an existing bundle.
2. Once the X-M5 SD runtime is available, mount only an isolated virtual
   SD card with the staged files in the stock-compatible Fujimod path.
3. Verify all eight names are listed; choose presets 1, 4, 5 and 8; compare
   exact readback of supported film, tone, WB and detail settings. Treat
   unknown or unavailable settings as explicit unsupported values, not
   a silent substitution. Leave C1-C4 unchanged unless explicitly selected.
4. Power cycle/reopen the virtual card, verify persistence and recovery when
   a recipe is malformed or the card is absent; no hidden settings writes.
5. Community stock/SD comparison: verify output, repeated boot, rollback,
   and safety before declaring it ready on hardware. No modified firmware is
   to be installed on Deen's physical camera.

The public tooling and recipe interchange exist; the full firmware mod
reader/menu build is not accessible to us. The X-M5 port remains blocked
on that integration and validation. This staging tool is not a camera reader.

## Additional feature backlog

- Autofocus: investigate measurement gating and cadence before adjusting
  behavior (X-T5 lead https://github.com/openfugaku/openfugaku-tools/issues/1913).
  Compare stock and any emulator-only change; community hardware convergence,
  missed focus, lens movement smoothness, video stability and power matter.
- Film simulations: extend shared XP5 colour model with X-M5 calibration;
  coordinate with active `xm5-ram-sd-only` branch.
- Faster response: benchmark repeatable guest boot, menu latency, capture and
  playback; distinguish emulator acceleration from camera acceleration.
- Minimal interface / less unnecessary features: configurable hiding, not
  destructive removal of stock functions or internal firmware changes.
- First prerequisite: reproducible reversible SD-boot runtime and safe
  rollback. Integrate feature modules separately, with stock-first defaults.

## Host acceptance evidence checker

`check_acceptance.py` validates a **normalized host research report**, not a
camera file format or guest implementation. It intentionally covers only the
eight staged LOOK01–LOOK08 fixtures and their ten declared recipe settings.
The report JSON schema is:

- `schema: 1`, `firmware: "xm5-130"`, `origin: "synthetic"` or `"emulator"`.
  Emulator-origin reports must also declare the exact 40-hex `emulator_commit`; this is provenance metadata, not authentication.
- `library` and `library_reopened`: arrays of objects with exact `filename`
  and display `name`, one for each fixture.
- `slots_before`: object keyed C1–C4. Each bank has a normalized settings
  object including name and the ten fixture fields; keep any other captured
  settings too.
- `observations`: eight distinct objects, each with `filename`, `selected_name`,
  normalized `settings`, `unsupported_fields` (explicit list), and `slots_after`
  (complete bank snapshot after that selection).
- `slots_after_reopen`: C1–C4 bank snapshot after virtual-card reopen.

Run in this directory:

    python check_acceptance.py --report evidence.json fixtures/LOOK01.JSN fixtures/LOOK02.JSN fixtures/LOOK03.JSN fixtures/LOOK04.JSN fixtures/LOOK05.JSN fixtures/LOOK06.JSN fixtures/LOOK07.JSN fixtures/LOOK08.JSN

Exit 0 means report values match, 1 means incomplete or mismatched evidence,
2 means malformed evidence. No input file is modified. Missing settings,
unsupported values, unexpected bank changes, wrong names, duplicate entries,
and missing selections are never accepted as a pass. Numeric zero and
fractional tone values are compared without conflating booleans with numbers.
The checker cannot authenticate an observation. The synthetic tests prove only
host-side comparison and rejection behavior; they do not prove runtime recipe
support. A future emulator adapter must supply independently captured normalized
observations and preserve raw evidence separately. No hardware or firmware
writes, no runtime changes, and no upstream submission.

Run the host tests with `python -B -m unittest -v`.
