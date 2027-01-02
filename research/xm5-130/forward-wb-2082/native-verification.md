# XP5 forward white-balance gains: firmware-free review of PR #2082

Upstream: https://github.com/openfugaku/openfugaku-tools/pull/2082
Exact tested head: `861ec5fd8a9790ad21458087117baf082f2c704b`.
Pop!_OS x86-64, project-pinned Rust nightly 2026-10-10; 2 January 2027.

## Scope and findings

The shared XP5 imaging path applies green/red/blue 15-bit register gains only to card RAWs, preserving the recorded-still response. A zero channel selects the established X-T5 fallback. X-M5 1.30 has no `picture_calibration` entry in this tree; the neutral calibration test therefore matters to its shared path. The X-T50 1.32 calibration gain is 0.56 in this revision. The author's five-film measured chroma reduction is X-T50-only; we did not reproduce those physical reference results.

## Native validation

- `cargo test --locked -p fujimod-emulator-xp5-imaging --lib` on unmodified PR: 132 passed, 1 ignored.
- With the test-only patch `wb-full-frame-regression.diff`: 133 passed, 1 ignored.
- The added 24x12 gradient RAW test compares the whole 576-byte YCbCr422 frame under neutral and test shading calibration:
  - a zero channel, including reserved-bit-only fields, returns the byte-identical fallback;
  - the valid reference shifts the developed frame;
  - masked reserved bits and doubling all gains leave the result byte-identical;
  - fixed X-T5 daylight register gains reproduce the absent-register fallback.
- `cargo clippy --locked -p fujimod-emulator-xp5-imaging --tests -- -D warnings`, rustfmt and git diff --check passed. Dependency future-incompatibility advisory only.

The patch is based exclusively on the exact PR head, not on fork main. Apply it to a disposable checkout of that revision before running tests. No firmware file, camera, guest, real RAW calibration, or Windows verification was needed for these host-only claims.

- Additional unmodified shared `fujimod-emulator-imaging` library suite: 69 passed, 1 ignored.
- All three independent local advisory reviews completed; five-minute GPU mean 34.85%, model server stopped afterward. Codex independently inspected the actual code and both native test runs. Rejected false hex/channel arithmetic, claims that existing parser tests omit zero/masked fields, and the claim that calibrated and neutral output should match each other. Verified full-frame equivalence within each calibration, not across them.
- Final determination: the tested PR passes; no new runtime defect reproduced. The test-only patch is useful extra coverage, not a claimed fix or physical X-M5 validation.
