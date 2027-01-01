# PR #2046: XP5 selective-colour review (Pop research)

Upstream: https://github.com/openfugaku/openfugaku-tools/pull/2046
Reviewed head: `5f586e7451e346054570deef11433b97ed46daf9` (parent `a84cff76f6e389926244feba9a97f9cddfe1ecce`).
This branch preserves the exact upstream author's source change on a fork-only research branch, plus isolated research evidence. The original PR parent, fork main and current upstream main had identical imaging_colour.rs blobs (66edbcc67f84aa8753fc7653b0c5bfcea7e90c10); the tested PR result has blob bc70dae57a, so the source can be applied without a conflict. The full PR history is 80 commits behind upstream at the time of this review. It is not a proposed upstream contribution or firmware update.

## Scope and results

- Blood 0.0.30: check, test (3 fresh test functions, all passing), lint (zero findings), native executable build and run pass. The permutation test evaluates all 720 unique orders of the six hue boundaries and independently checks the old versus new row association. It also checks the actual regression's unequal and equal row cases, duplicate boundaries, out-of-range boundaries, and short arrays. Blood is an independent test abstraction, not the Rust emulator.
- Python 3 register-fixture oracle extracts the actual 42-word fixture and 65-entry angle table from the pinned Rust source. It reproduces all 20 existing reference vectors, checks 81,920 synthetic luma/chroma samples, and matches the old and new paths for every sample with the original equal-row fixture. The artificially unequal-row fixture produces 26,571 changed synthetic luma values; output luma remains in range and the neutral bin remains unchanged. Seven malformed register configurations are refused under both interpretations.
- The author reports X-H2S 7.30 physical-camera evidence for REALA ACE (median dE00 red 1.17 → 0.37, yellow 2.00 → 0.26 using their separate stage model). This is not our physical-camera evidence and cannot establish X-M5 accuracy.
- Upstream required CI reports success at the reviewed head. Pop does not have the native Rust compiler installed; the full Rust crate test has **not** been independently run here.

## Reproduce

From the branch root with Python 3 and Blood 0.0.30 available:

```sh
python3 research/xm5-130/selective-colour-2046/verify-register-fixture.py crates/emulator-xp5-imaging/src/imaging_colour.rs
cd research/xm5-130/selective-colour-2046/blood
blood check
BLOOD_NO_VERDICT_CACHE=1 blood test
blood lint
blood build
blood run
```

## Review findings and next gates

The changed code sorts boundary values separately and preserves the decoded row order. The original equal-row profile cannot distinguish these two interpretations; the new fixture can. The public `SelectiveColour.rows` field doc still says “each row with its own boundary,” which is inconsistent with the new behavior. Correct that stale documentation if this branch is later developed further.

The fix is shared across XP5 bodies and changes behavior whenever out-of-order boundaries accompany distinct rows. The demonstrated X-H2S profile is a good lead, not proof that all XP5 cameras or film profiles follow the same row-order rule.

Monday: independently rerun the Rust imaging crate tests on Windows, check the upstream head and current main, then inspect X-M5 REALA ACE traces/neutral RAW conversions when native emulator and camera reference data are available. Keep on fork; Codex makes the final recommendation. No physical camera changes.

## Pop local-review workflow

Five-minute GPU occupancy averaged 30.62% before inference. All three local models returned a final review with the tuned profiles: Qwen 4B (reasoning off, 21.88 s), Gemma 4 E4B (reasoning on, 36.57 s), Granite 3B (reasoning off, 17.53 s). The models recognized the intended boundary-sort/row-preservation change; Gemma additionally identified the cross-body assumption. Their proposed test wording included inconsistencies, including treating X-H2S evidence as X-M5 evidence and misstating the old row ordering. They also missed the stale public field documentation. These are advisory reviews, not sign-off. The independent Blood and Python tests above are the acceptance evidence for the extracted logic; Windows and Codex final approval are still pending. No model output was automatically applied to the source.
