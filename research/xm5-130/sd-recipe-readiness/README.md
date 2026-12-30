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
