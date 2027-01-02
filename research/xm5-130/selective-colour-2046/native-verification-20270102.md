# Independent native Linux validation of #2046

Exact upstream PR head: 5f586e7451e346054570deef11433b97ed46daf9.
Pop!_OS x86_64, Ryzen 5 3600, Rust nightly-2026-10-10.
No camera, firmware image, private photo or hardware changes.

- Unmodified PR: 130 XP5 imaging library tests passed, one ignored (14.19 s including compile; tests 0.25 s).
- With the attached test-only/doc patch: 131 XP5 imaging tests passed, one ignored; shared imaging 69 passed, one ignored. Strict Clippy --tests -- -D warnings, rustfmt and git diff --check passed; existing workspace and dependency notices remain.
- New regression uses the PR's quarter-strength synthetic row 4 and compares the original swapped boundary word (347,286) to canonical (286,347) over five luma values and all 128x128 even chroma bins: 81,920 samples. It verifies identical rendered YCbCr values, unchanged chroma and neutral bin, nonincreasing nonnegative luma, and a nontrivial difference from the original equal-row profile.
- Negative control reinstates only the previous bound/row sorting implementation: the new targeted test fails at Y=32,Cb=0,Cr=26 (swapped [0,0,26] versus canonical [1,0,26]). Restoring the PR implementation passes the targeted test again. This is a host synthetic test, not camera-colour calibration.
- The public SelectiveColour.rows field comment still describes each row travelling with its own bound; the patch corrects the documentation. No runtime edits beyond the upstream author's PR.
- Prior Blood permutation checks and Python register fixture were independently reviewed by three Pop local models. Codex final review confirmed the source association, fixture, negative control and scope. X-H2S physical evidence reported by the author is not X-M5 physical evidence; actual X-M5 REALA ACE accuracy remains unverified.

Reproduce on exact PR head: apply native-output-regression.patch then run
`cargo +nightly-2026-10-10 test --locked -p fujimod-emulator-xp5-imaging --lib`
and `cargo +nightly-2026-10-10 test --locked -p fujimod-emulator-imaging --lib`.
