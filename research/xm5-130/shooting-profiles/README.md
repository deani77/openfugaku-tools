# X-M5 Simple mode photography profiles (host research)

A possible **one-tap shooting profile** in the proposed Simple menu:
Landscape, Portrait, Golden Hour, Blue Hour, Street, Night. Full menu remains
stock. This is a Python simulator of the proposed selection/restore contract.
It contains no device adapters, firmware addresses, SD updater, real camera
writes or claim of improved image quality.

## Reuse and scope

- Stock X-M5 [AUTO scene modes](https://app.fujifilm-dsc.com/en/manual/x-m5/taking_photo/shooting_mode/)
  already cover portraits, landscapes, sunset and night, among others.
  Use those today rather than duplicating scene recognition. The new idea
  is a reversible, explicit combination of film look and exposure
  targets within P/A, preserving the photographer's control.
- Stock [Auto ISO](https://app.fujifilm-dsc.com/en/manual/x-m5/taking_photo/iso/)
  provides three banks. Minimum shutter speed is a target, not a guarantee
  when ISO reaches the maximum. No bank is overwritten by this prototype.
- Existing [Fujimod recipe library](https://fujimod.com/docs/manual/edit-save-custom-setting/)
  and SDK `crates/fuji-ptp/src/recipe.rs` already model semantic looks;
  companion recipe editing is in `apps/companion/core/src/recipes/fields.rs`.
  Reuse those when the X-M5 adapter is verified. Do not invent a new persistent
  recipe schema or infer real property codes from this Python model.
- The menu work is on branch `research/xm5-menu-readiness`, and
  [X-E5 interface #1851](https://github.com/openfugaku/openfugaku-tools/pull/1851)
  is an existing simple/full implementation; no rendering engine is copied.

## Initial, uncalibrated combinations

| Profile | Film look | White balance | ISO max | Handheld min shutter target | Aperture advice |
|---|---|---|---:|---:|---|
| Landscape | Velvia | Daylight | 3200 | 1/80 | f/5.6–8 |
| Portrait | Astia | Auto ambience | 3200 | 1/125 | f/2.8 if available |
| Golden Hour | Nostalgic Neg. | Daylight, R+1 B−1 | 3200 | 1/125 | f/5.6 |
| Blue Hour | Reala Ace | Daylight | 6400 | 1/125 | f/5.6 or wider |
| Street | Classic Chrome | Auto ambience | 3200 | 1/250 | f/5.6 |
| Night | Eterna | Auto ambience | 6400 | 1/125 | wide if available |

All propose a transient Auto ISO mode, DR100 (base ISO 160),
conservative tonal adjustments and neutral
colour. Highlight/shadow integers represent twice the displayed values.
These are starting points, not calibrated recipes, and do not replace the
owner's C1–C4. For longer lenses, the verified lens-specific minimum shutter
recommendation raises the target, e.g. 1/250 rather than 1/125 for 75 mm.
Aperture and focus are advice only: the lens ring, physical mode dial and
existing MF/AF mode remain under user control. No scene recognition or
guarantee of exposure/sharpness is claimed.

## Contract

The synthetic profile list exposes only eligible choices in Simple mode; it
is empty in Full mode. The synthetic plan requires P/A still Simple mode, verified live identity and
exact current values/capabilities, verified transient support (not persistent
AUTO1–3 edits), no active custom auto-save, film dial allowing selection, and
DR priority off. The model refuses the entire selection when any requirement
is unavailable. In S/M, AUTO or C1–C4, it does not move the dial or silently
override shutter/exposure. The real implementation has not established that
the camera exposes transient Auto ISO settings; if absent, use stock banks
read-only or leave exposure recommendations advisory rather than writing them.

The synthetic application returns a new immutable state; a changed revision,
capability, mode, or previous value invalidates the planned selection. Restore
requires the exact synthetic post-selection state and refuses new edits.
A synthetic ProfileSession preserves one original baseline across repeated
profile selections, and restores it only if no external edit was observed.
If an external edit is detected, no automatic restoration is attempted; recovery requires a new explicit decision. This is not a claim of atomic device writes. A real adapter must have an
explicit transaction/readback/rollback protocol before applying anything.

Run (Windows: use py):

    python -m unittest -v
    python profile_model.py
    python profile_model.py golden-hour --lens-floor 80
    python profile_model.py blue-hour --lens-floor 250
    python profile_model.py portrait --menu-mode full

Synthetic capabilities are invented fixtures, not observed X-M5 support.
Future gates: verify stock emulator menu parity, then test exact transient
capabilities against stock guest, no custom slot or AUTO bank changes, loss
of availability, interrupted writes, readback of every field, compensation
and original settings after rollback, and representative images in multiple
lighting conditions. No physical firmware installation.
