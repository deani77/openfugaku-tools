# X-T50 native panel fallback — PR #2079

Exact reviewed PR: a461afa62248fe2fa272e1764d0e046d4c522b0e.
Host-only reproduction, Linux x86_64, Node 26.13.1, pnpm 12.18.0. No firmware, physical camera, or guest execution.

The new X-T50 panel declares 28 runtime input IDs. The native adapter falls back to defaultLayout unless all are wired or the body is in SHOWS_UNWIRED. X-T50 is not listed on the PR head; nativePanel('xt50', [], actual X-T50 controls) returns an empty layout rather than the five-root-node hand-arranged panel. This tests a synthetic incomplete session, not the contents of a real X-T50 session. The narrow candidate adds xt50 to the existing allowlist and an analogous X-T30 II style regression. No new inputs are wired by this change.

Verification:
- Actual Vite+ test runner on PR with regression only: 7 passed, 1 failed (expected X-T50 layout, received []).
- Candidate native desktop GUI: 9/9; shared UI: 164/164 (173 total), no failures.
- Final formatted candidate focused panel suite: 8/8. TypeScript source policy, targeted format and git diff --check passed.
- Full affected typecheck and type-aware lint blocked by missing generated fujimod SDK declaration/build artifacts; not claimed passing. No full native desktop build or screenshot.
- Three independent local advisory reviews agreed with the narrow selection fix; Codex verified the actual failing/passing tests and approved evidence only, not a merge or physical behavior claim.
- Pop 5-minute GPU mean 25.79%; Qwen 12.62s, Gemma4 21.55s, Granite 4.35s. All models unloaded and localhost API stopped after review. Sampled during review GPU 55.81°C and CPU 52.1°C (not peak).

Apply candidate.diff only against reviewed revision. Shared panel renderer is unchanged.
