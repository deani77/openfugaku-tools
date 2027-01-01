# XP5 deferred mod placement: #2096 (Pop research, 2 Jan 2027)

Review of [upstream #2096](https://github.com/openfugaku/openfugaku-tools/pull/2096) at exact head `11ca36d740c7377c09b8c6985eecb6e6252df91e`; source blob `77655b2cde973b91cd2259710579572526619c72` for `crates/emulator-boot/src/mod_loader.rs`. Fork main at `396670eb664d8539b246ac10b4bc18f1fe68a1b3` remains unchanged. This is **research only**; no mod is installed or built for a camera.

## Finding

The PR moves XP5 mod placement from power-on to the first scheduler boundary at which the manifest's readiness word holds. The static startup-reservation and discovery-callee preflight still executes before runs. After readiness, `advance` checks permissions, stock hook words and all zeroed reservations before placing the payload, then attaches at the same boundary. The existing attach checks and hook-write rollback remain. EXR II and application callsites also move the static preflight outside the loop. Upstream's other change is X-H2S 7.30 overlay verification, not an X-M5 configuration.

Upstream reports X-H2S 7.30 and X-T5 4.31 emulator tests, 257 tests before rebase and focused mod-loader tests after it. No X-M5 run is reported. At the exact revision, the X-M5 1.30 catalog explicitly records mod-memory, mod-build, mod-effect and stock SD boot as not-run, mod-target stale, boot_rom null. This is a useful shared loader improvement but does not establish X-M5 mod compatibility. Do not borrow another body's readiness word, reservations, hook sites or overlay layout.

## Test candidate

The PR's own `placement_waits_for_the_ready_flag` covers the success path and static preflight errors. `candidate-tests.diff` adds three test-only cases on top of the exact PR head:
1. Guest still occupies the *second* reservation at readiness, or the second stock hook differs: refusal before any payload/hook write.
2. Second hook write fails after placement: rollback the first hook, keep the payload as documented, report not attached.
3. After a successful attach, the next boundary does not re-place payload or reset mutable guest data.

The existing `a_refused_attach_writes_nothing` tests a previously placed payload, not the first delayed placement path. This candidate adds coverage, not a proven fix. No production source changed on the fork.

## Local verification and limits

- Exact pinned source checked via Git blob hash. Static assertions checked placement order and all three changed runtime callsites.
- Exact candidate patch applied cleanly to the pinned file and reproduced the generated candidate byte-for-byte.
- Blood standalone abstract model: 64 readiness/permission/stock-word/arena/final-attach combinations, three tests pass, zero lint findings, native Blood build/run OK. This model does not execute Rust, real emulation, MMU logic, or camera firmware.
- Pop has no Rust compiler. The proposed Rust tests have not yet compiled or run. Do not claim their success. No firmware, private images or physical camera data were used.
- Windows follow-up: fetch the exact PR head separately, apply the test patch, independently run `cargo test -p fujimod-emulator-boot mod_loader`, the relevant boot/CLI tests, rustfmt and clippy; inspect latest upstream first. Codex final review is required before any decision to post upstream. Later X-M5-specific emulator verification requires confirmed X-M5 target facts and a native emulator. No physical-camera tests authorized.

## Independent local model review

Qwen, Gemma4 and Granite each received the same source and patch, without seeing each other's conclusions. Five-minute GPU mean 27.92%. Qwen and Granite reached the 1600-token output limit; Gemma4 returned a positive candidate review but misstated the occupancy check (it remains in `place`) and overlooked the occupancy candidate. Qwen conflated initial exclusion checks with dynamic zero-memory checks. Granite incorrectly called the appended TOML section invalid and overlooked the actual nonempty startup/callee-stub assertions in the upstream test. Independent Python `tomllib` parsing verifies the X-H2S configuration at the pinned blob and the source test explicitly checks both exclusions. None of the advisory outputs is final approval.
