# #2096 Python binding CI reproduction and fix

Exact upstream PR head `11ca36d740c7377c09b8c6985eecb6e6252df91e`; [failing CI](https://github.com/openfugaku/openfugaku-tools/actions/runs/53211157134). Clippy, Rust doc tests and Python tests fail E0061 in `bindings/python/emulator/src/board/xp5.rs:118`. Rust test shards were green. The fourth call site retained the obsolete empty third parameter; other three call sites use the new two-argument method.

On Pop!_OS x86_64, pinned Rust nightly 2026-10-10 (1.101.0-nightly), a detached exact PR checkout, public Unicorn submodule at `e9e4219a9c394018a017fe7fe7348bf32d53cc1b`:
- Original: `cargo check --locked -p fujimod-python-emulator` exits 101 with E0061 at the same exact source line.
- Apply only `python-binding-fix.diff`: identical command passes (exit 0).
- `cargo clippy --locked -p fujimod-python-emulator -- -D warnings` passes. Workspace metadata and future incompatibility advisories remain; no Clippy errors. Both edited Rust files pass rustfmt check.
- Apply `candidate-tests.diff` from the parent research directory as well: `cargo test --locked -p fujimod-emulator-boot --lib --features xp5-startup mod_loader` passes 9/9 (including three new firmware-free deferred placement regressions), 232 tests filtered out.
- All three local models ran; their advisory findings were independently checked against actual source and compile/test outputs. The Python old protected argument was empty and the code had no startup exclusion list; the change is strictly a signature correction, not new memory-layout or hook behavior.

Full Python extension build/whole workspace CI not rerun. No X-M5 guest/hardware run or firmware modification. The test patch and signature patch apply separately on top of the exact PR head. These are fork-only research records; not a merge or upstream PR.
