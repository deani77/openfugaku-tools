# X-M5 lightweight live-view readiness — host research

The next Simple mode feature is a small, readable shooting display:
exactly two slim, single-line strips: mode, battery, card count and optional
profile/film/WB/lens across the top, exposure and focus across the bottom.
On narrow displays, optional values are dropped in configured priority order
when space is insufficient; essentials are never dropped. Full mode always delegates to stock.
The model chooses placement and a possible redraw region; it does **not**
measure CPU speed or change camera behavior.

## Avoid duplicating existing functionality

Stock X-M5 [display customization](https://app.fujifilm-dsc.com/en/manual/x-m5/about_this_camera/display/)
already lets users choose indicators via DISP/BACK and display setup.
Fujimod [HUD layout](https://fujimod.com/docs/manual/hud-layout/) and
[performance options](https://fujimod.com/docs/manual/performance/) already
exist for supported bodies, and [X-E5 #1851](https://github.com/openfugaku/openfugaku-tools/pull/1851)
implements a different live view and orientation-aware interface.
Reuse established runtime components when possible; do not port its
addresses or duplicate the X-M5 stock settings. This independent host
prototype adds an explicit **fail-to-stock** policy, collision checks,
and synthetic dirty-region witnesses. No hardware timing claims.

## Layout and failure contract

The synthetic fixture uses 720×480 and 480×720 logical canvases, not a measured
camera LCD coordinate system. Eight essential values remain:
shooting mode, battery, remaining shots, shutter, aperture, ISO, exposure
compensation and focus mode. Select only the optional indicators that matter; the layout reports omissions.
The focus region and other reported stock graphics are protected geometry:
if the proposed layout would cover any of them, return control to stock.

Always fall back for warnings (including card, temperature, lens, low battery, focus failure or unknown state), busy/storing,
focus magnification or peaking, active touch controls, movie, playback,
menus, incompatible identity/geometry, stale observation, absent essential
data, or unverified stock compositing. Only conservative fixture value formats
are supported; unknown formats, zero remaining shots and zero/invalid battery
readings delegate to stock even if reported warning state is clear. The native adapter must prove warnings
and focus aids stay visible; this model asserts nothing about actual guest
rendering. Full mode and fallback pass ownership to stock; the preview uses
a label instead of claiming to reproduce stock displays.

When an eligible layout is unchanged, the model requests no overlay redraw.
A changed value marks its cell; orientation, layout or ownership changes
request a full redraw. This is a synthetic dirty-region policy only.
No background image, lens data, files or camera settings are accessed.

## Try from this folder

    python -m unittest -v
    python hud_model.py > landscape.svg
    python hud_model.py --orientation portrait > portrait.svg
    python hud_model.py --mode full
    python hud_model.py --warning

Use py on Windows. SVGs are transient synthetic previews, not photographs or
screenshots; keep them outside the repository. If using PowerShell, save output
with UTF-8 encoding.

Future acceptance: stock X-M5 parity before any runtime hook; verify exact
guest geometry, orientation, real font metrics/locales, touch and focus aids,
warning/status presentation, movie/playback transitions, no stock setting
changes, and frame cadence via controlled emulator runs. Actual performance
requires measured guest timings and eventual community hardware validation.
No physical firmware installation.
