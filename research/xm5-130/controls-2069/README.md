# #2069 XP5 control mapping review (Pop 2027-01-02)

Exact upstream PR https://github.com/openfugaku/openfugaku-tools/pull/2069 head f456e092448c603bc3737412caca69c64a6de06b.

Native host tests on Linux, pinned nightly-2026-10-10, cached locked deps and exact local Unicorn e9e4219a: 40 catalog-wiring +39 parts-controls +66 sensor-input +158 XP5-board = 303 passed, no failed/ignored (build 67 s). Board tests include X-H2S rear/front direction and X-M5 ladder/aperture controls. No guest boot, firmware or physical camera testing. No full upstream CI claim.

An independent Node 26 test called actual drawings/chordViews/markup with the public catalog: all 1,234 physical control references covered; 34 SD and 34 firmware-update chords resolve and 102 held-action highlights exactly once. X-M5, X-T5, X-T50, X-H2S combined DISP/BACK Bluetooth ID; X-H2 and X-S20 separate DISP/BACK ID. On a disposable copy only, restoring the former X-H2S rear drawing ID while retaining the PR catalog fails the firmware-only assertion specifically on X-H2S (empty chord). No current bug demonstrated. Added test-only candidate.diff for all documented firmware-update combinations in existing Vite suite; direct equivalent Node checks executed in check.mjs; Vite itself blocked by unavailable offline set-cookie-parser dependency, no full web-suite claim. TypeScript policy, formatting and git diff --check passed.

X-S20 service chord cannot be represented by this helper on upstream main 028b5e30 (focus_stick.up artwork absent); current service guide uses separate PowerComboKeys, so no user-facing service guide failure established. Unrelated to #2069, no runtime modification proposed.

Local advisory Gemma4/Granite passed; Qwen incorrectly treated the deliberately restored old drawing as current code. Final Codex assessment approves narrow test and evidence: current PR passes, precisely scoped negative control fails. No assertion of new production defect or hardware behavior. 5m GPU mean 27.31%, Qwen/Gemma/Granite elapsed 5.06/18.55/4.27s. Models unloaded/API off. No >500 MB downloads.
