# #2058: X-M5 isolation from the XP5 top-LCD changes

Upstream PR: https://github.com/openfugaku/openfugaku-tools/pull/2058
Exact tested head: 7b2814c7863732b79819a92173ea795875876840
Pop!_OS Linux x86_64, Rust nightly-2026-10-10; pinned Unicorn e9e4219a9c394018a017fe7fe7348bf32d53cc1b.
No camera, firmware image, private data, or hardware changes.

Unmodified head: 25 memory-LCD, 158 XP5 board, 116 XP5 I/O library tests passed (299 total; 0 failed, 0 ignored; 63 s build, 13.65 s board test execution). Candidate patch: 25 memory-LCD, 159 board, 117 I/O tests passed + 75 independent catalog tests (41 library and 34 integration; 376 total; no failures or ignored). Strict Clippy for the three emulator crates, rustfmt and git diff --check passed; existing workspace/dependency notices remain.

The two additional tests:
- The resolved X-M5 1.30 catalog exposes two input-capture banks; neither declares a top-LCD panel. In an isolated real board-device graph, their native dependencies exclude the GPIO device, their diagnostics have no panel or panel_events, and each checkpoint has only its bank child and round-trips unchanged. Changing GPIO11.3 to function 3, then advancing both captures at 33,333,334 ns, establishes no capture deadline or host GIC IRQ. This is an isolated host graph, not a stock guest boot or physical X-M5 test.
- A synthetic legacy outer panel checkpoint encodes the prior panel-options map (without address_bits) instead of the new (options, events) tuple, using current child state. Restore is refused and leaves the current checkpoint byte-identical. This shows the changed outer state is safely rejected; it is not a test of an entire archived GFX100 II session, and it does not establish whether full cross-build compatibility is required.

Recommendation: retain the X-M5 no-panel isolation test and explicitly document the legacy panel checkpoint schema change if old GFX100 II saved sessions are expected to be reusable. No runtime edits.

Reproduce: apply native-regressions.patch to the exact PR head, then:
```sh
cargo +nightly-2026-10-10 test --locked -p fujimod-emulator-xp5-io -p fujimod-emulator-xp5-board -p fujimod-emulator-parts-memory-lcd --lib
cargo +nightly-2026-10-10 test --locked -p fujimod-catalog --tests
cargo +nightly-2026-10-10 clippy --locked -p fujimod-emulator-xp5-io -p fujimod-emulator-xp5-board -p fujimod-emulator-parts-memory-lcd --tests -- -D warnings
```
