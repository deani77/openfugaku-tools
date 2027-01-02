# XP5 key-ladder host regression, Fujimod PR #2085

- Tested exact upstream PR head `dc1530256a9b224b9f5eb33ebad8e7b3b2411d5c` on Linux x86_64; Rust nightly-2026-10-10, locked offline dependencies and pinned Unicorn. The patch is test-only and applies to that revision, not to current fork main.
- Unmodified PR: XP5 board 158/158, catalog library 41/41, no failures/ignored. Candidate: XP5 board 160/160, including focused panel 16/16; strict Clippy for board library/tests, rustfmt, diff check pass. Existing catalog remains unchanged in candidate.
- `gfx100ii_focus_and_drive_contacts_preserve_latched_positions`: the real compiled switch panel emits declared ADC 12 samples for Fn4 press/release at S/C/M while preserving the selector. ADC 5 emits the four declared DRIVE/DELETE combinations at STILL/MOVIE; releasing returns to latched idle. The starting input is synthetic (all ADC samples 4095). Distinct DRIVE_BUTTON and DELETE names resolve to separate GFX100 II IDs.
- `xm5_legacy_drive_alias_stays_on_combined_button`: legacy DRIVE/DELETE aliases (upper/lower case) still resolve to the combined `drive_delete_button`; new DRIVE_BUTTON, FN4, FN5 and FN6 keys parse but are not present in the actual X-M5 panel mapping. Existing X-M5 board tests also pass.

The results demonstrate host mapping and switch-panel behavior against declared catalog/model values, not a guest firmware, exact physical ADC level or camera test. No runtime changes, no defect reproduced. No private files, firmware, or camera involved.

Reproduce: apply `candidate-tests.diff` to the pinned head, then `cargo +nightly-2026-10-10 test --offline --locked -p fujimod-emulator-xp5-board --lib` and `cargo +nightly-2026-10-10 clippy --offline --locked -p fujimod-emulator-xp5-board --lib --tests -- -D warnings` after provisioning the project's exact toolchain and cached deps. Offline mode requires a prepared cache.

Final evidence review: Qwen and Gemma4 approved scoped host evidence; Granite objected that direct alias/signal assertions were missing, but the actual passing tests contain exactly those assertions. Independent final review approves the specific test evidence (not physical values or whole-workspace compatibility). GPU five-minute mean 25.13%; local review elapsed 6.76/20.88/6.38s. Models unloaded and API stopped.
