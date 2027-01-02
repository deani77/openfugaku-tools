# Film-page counter: reject explicit non-row focus (#2100)

Reviewed exact PR 56fc8b1993b8b1ef993321ce5e9e2c818912dace on Linux x86_64, Node 26.13.1. Firmware-free host tool only; no X-M5 guest or camera test.

The public Python MenuScreen declares focus rows/tabs/fields. menu_model supplies rows by default and preserves a selected_item for non-tab cursor observations, including fields. The checker originally rejects only tabs, so an explicit field-focused synthetic capture with otherwise consistent cursor, statuses and counter returns status 0. It is not evidence of an actual X-M5 wrongly observed page. Require rows when focus is present; preserve omitted focus for the documented compact JSONL form. Unknown and null explicit focus are invalid. This does not certify that a given row-focused snapshot is a film picker.

- Baseline PR 5/5 existing tests. With only new regression, 5/6 (fields returned 0 instead of 2).
- Candidate 6/6 focused tests, 27/27 all scripts/ci tests after using cached exact locked dependencies. TypeScript policy, strict scripts/ci type check, targeted format/lint and diff check passed.
- Separate synthetic observations built with the actual Python menu_model: 14 row-focused accepted, 14 field-focused and 14 tab-focused rejected, 42/42 expected classifications.
- Local Qwen, Gemma4 and Granite returned advisory reviews. They confused before/after output or null/undefined semantics; Codex independently checked the actual test results and rejected those inaccuracies. Explicit null satisfies !== undefined && !== 'rows'; omitted parameter does not. Evidence approved for this scope.
- Pop 5-minute GPU mean 26.80%; Qwen 14.61s, Gemma4 37.18s, Granite 16.22s. GPU sampled 56.16°C during review and 61.25°C afterward, not peak; models unloaded/API stopped.

Apply candidate.diff against the reviewed head.
