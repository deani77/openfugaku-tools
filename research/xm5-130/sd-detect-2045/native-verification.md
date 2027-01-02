# Native X-M5 SD-detect test on Pop (2027-01-02)

Current upstream main `028b5e303755fb63337f70bd469e0edf1ea8d50f` was independently checked in a clean isolated worktree. The exact 15-line test-only patch adds the X-M5 1.30 assertion to `crates/emulator-xp5-board/src/boot.rs`: first SD host at 0xff9b0000 has GPIO port 11, pin 12, active_high false; second host at 0xff9b4000 has no detect_gpio.

- 158 native XP5 board library tests passed, zero failed/ignored, including the added X-M5 test (13.71 seconds test execution; build + tests 68.24 seconds).
- Strict Clippy with tests and warnings denied passed (38.30 seconds); rustfmt and git diff --check clean.
- Ryzen 5 3600/RTX 2060 SUPER, pinned nightly 2026-10-10; sampled CPU reached 73.5 °C, GPU 40.94 °C, minimum available RAM 10,966 MiB, no swaps in build process. No firmware, actual camera, or guest SD hotplug validation.
- Prior fork Blood 96 cases and 14 catalog tests remain advisory; native board suite now validates actual Rust. Prior Qwen/Gemma4/Granite outputs reviewed against source and test evidence; Codex approved this test-only result.

The standalone current-main topic commit is local `059591884eeaca4961fb2063372567a516e4ffde`. GitHub rejected push because the fork is behind and the token lacks workflow scope for upstream workflow changes; the topic branch was confirmed absent on the remote. No workflow file or fork main was changed. Existing fork-only research branch remains the evidence location.
