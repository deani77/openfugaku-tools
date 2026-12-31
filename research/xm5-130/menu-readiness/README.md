# X-M5 1.30 lightweight menu readiness (host only)

This is a reversible, synthetic prototype of a **configurable shortcut
overlay** for still photography, not camera firmware, an emulator device, a
native menu implementation, or a speed improvement. No stock setting is
changed, hidden permanently, or removed. Movie, playback, unknown states and
invalid profiles use stock menus.

## Reuse instead of duplicating

- The X-M5 already provides [My Menu](https://app.fujifilm-dsc.com/en/manual/x-m5/shortcuts/my_menu/)
  and [Quick Menu](https://app.fujifilm-dsc.com/en/manual/x-m5/shortcuts/quick_menu/).
  Prefer these for actual stock-camera use today.
- [Fujimod Hide Features](https://fujimod.com/docs/manual/hide-features/) and
  Menu Style exist on supported older cameras, not verified on X-M5.
- [X-E5 interface PR #1851](https://github.com/openfugaku/openfugaku-tools/pull/1851)
  already implements a simple/full menu, so do not clone the rendering engine
  or its firmware addresses. Its reports of delayed/discarded keys and
  incorrect page selection inform our independent X-M5 acceptance model.
  It is not an X-M5 port.
- The X-M5 stock manual's photo and AF/MF categories are the source for logical
  names, not runtime ordinals. Names in this folder are abbreviated host labels.

## What is different

A versioned host profile can select Simple (customizable daily shortcuts) or
Full (unmodified stock menus) and order a small allowlist of everyday shortcuts.
The real stock menu must remain accessible via All settings and Back.
The model filters unavailable items using caller observations, does not infer
availability from menu labels, and requests a logical target at most once.
A caller must confirm the exact target with its request sequence before the
deadline. Wrong pages, invalid time, context change, or a timeout return control
to stock without retries. This is a model of the proposed adapter contract,
not proof that the actual firmware supports that contract.

Run from this directory with Python 3:

    python -m unittest -v
    python menu_model.py profile.json
    python menu_model.py profile.json --select tone
    python menu_model.py profile.json --select tone --timeout
    python menu_model.py profile.json --menu-mode full

On Windows use py in place of python if needed. Set menu_mode in profile.json
to simple or full to persist the host preference; --menu-mode overrides for a
single run. All settings is a temporary bypass, not a preference change. The
stock adapter for changing mode from the camera menu is intentionally not yet
implemented. The default list groups
recipe, focus, photo and setup entries; edit the items array to choose and
reorder the visible subset. All settings cannot be removed from the overlay.
No profile file is written to a camera or SD card.

## Later stock-emulator acceptance gates

1. Establish stock 1.30 menu traversal in still, movie, and playback; confirm
   all logical targets, availability, locale, AF/MF and film dial conditions.
2. Verify the native observation and routing API against exact stock screen
   transitions. This prototype intentionally contains no firmware IDs, addresses,
   key injection, timing claims, or implementation hooks.
3. Test fast key sequences, delayed/stale acknowledgements, unknown modes,
   disabled items, cancellations, card/lens/temperature warnings, and context
   changes. Prove every stock menu remains accessible, every setting stays
   unchanged when browsing, and power-off/recording/storage are unaffected.
4. Only after stock parity, investigate a reversible emulator-only overlay.
   Physical installation requires a separate review and explicit authorization.

No camera, firmware image or emulator is needed for the host tests.
