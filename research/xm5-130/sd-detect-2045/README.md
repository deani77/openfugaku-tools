# X-M5 SD detect regression research — PR #2045

Source: https://github.com/openfugaku/openfugaku-tools/pull/2045
PR exact head: `1ad2bf7b978ac4e670f297717d56def215bf85f5`; stacked parent `470a7c449d9447b8e107fa1e38aa5337798d7da5` (#1957 branch). Our fork base `396670eb664d8539b246ac10b4bc18f1fe68a1b3`.

## Findings

- X-H2 5.33 is the changed body. Before #2045 its catalog had no card-detect slot connection; after the PR it declares SD host 0 / GPIO 11.12 active low. Its physical SD socket is labeled slot 2; the host ID is not a physical slot number. CFexpress remains unmodeled.
- X-M5 1.30, X-S20, X-T50 and X-E5 already declare exactly that first-host GPIO. X-M5 catalog evidence already names firmware 1.30, and our fork's X-M5 profile agrees. Host 0 is 0xff9b0000; host 1 is 0xff9b4000. The existing shared resolver attaches detect only when the controller ID matches. A missing or non-single-GPIO connection is an error.
- The author reports X-H2 video success under the new configuration plus other changes; it is not a controlled single-variable experiment, is not physical-camera evidence, and does not prove a new X-M5 fix. No X-M5 firmware or camera was tested.
- The upstream board test covers X-E5, X-S20, X-T50 and X-H2 but does not explicitly assert X-M5 first-host/second-host behavior. Our fork test already covers second-host exclusion for GFX100II. This isolated branch adds a test-only X-M5 assertion using the same existing helper; no runtime code or X-H2 body copied. The stacked #1957/#2045 branch is not merged or cherry-picked. Rust compilation of the new test is pending on Windows.

## Reproducible host results

1. The Blood 0.0.30 model checks 96 resolver combinations and the explicit X-M5 first-host/active-low case. Fresh tests 2/2, check, lint (zero findings), native build and run passed. It is a simplified source-derived abstraction, not emulator execution.
2. Python reads the extracted pinned catalog fixtures, checks both shared SD hosts for all seven profile snapshots (14 checks), rejects four malformed connections, and checks slot absence, synthetic host reassignment, and polarity passthrough. All passed. Fixture entries record original public source blob IDs. No physical card, image, private firmware or user files involved.

From this directory:

```sh
python3 verify-catalog.py
cd blood
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
blood lint
blood build
blood run
```

## Windows follow-up

Recheck current upstream and #2045's exact dependency head; run `cargo test -p fujimod-emulator-xp5-board xm5_sd_detect_is_active_low_and_only_wired_to_first_host` and relevant board tests, formatting and Clippy. If native X-M5 test fails, investigate rather than assuming the modeled second host exists. Only after Windows and Codex review, decide if the added test or an evidence comment is useful upstream. Keep all work on our fork, no automatic PR or comments.

## Local model review

Five-minute GPU mean 30.02%. Qwen 4B (23.16 s), Gemma 4 E4B (37.42 s) and Granite 3B (23.65 s) all produced advisory reviews. Qwen and Granite reached their 1,600-output-token limits. All noted the declared scope and hardware-test limits, but the chained reviews repeatedly treated distinct firmware code addresses as contradictory GPIO evidence and the explicitly unmodeled CFexpress slot as a defect in this narrowly scoped SD PR. Neither is established by the source. The addresses identify separate firmware code observations, not the GPIO itself; the PR explicitly excludes CFexpress. The independently established useful gap is the missing direct X-M5 board-window test. For future Pop tasks, obtain independent initial reviews (no preceding model's verdict in the prompt), then compare them against compiler/test evidence to reduce agreement caused by anchoring. No final approval until Windows and Codex.
