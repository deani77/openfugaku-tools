# #2108: same-document manual navigation

Reviewed openfugaku/openfugaku-tools PR #2108 at f853e0fba5f60f7f6e6b82ef5750eb7e28557022. Exact ManualFeature.tsx blob 91f47b564b1d0013d4f454de1e6674ad8423a3ea; exact manual.generated.json blob e2fff1dc14fcf60f20fafe7a5f0abd48fca032e8.

The isolated Solid OtherCameras component reads location.hash once at onSettled. A same-document search anchor (for example, when X-E5 is remembered and a manual page has no body query) does not re-mount it. CLARITY is omitted from the X-E5 view of the actual grain-effect-and-clarity catalog page. A plain same-page link changes the hash but leaves the hidden section absent. A malformed percent escape also raises URIError on mount.

Candidate: re-read the hash on hashchange, safely tolerate malformed escape sequences, and remove the listener on cleanup. Normal initial deep links and the explicit Show button remain supported.

## Evidence

Linux, cached Solid 2.0.0-rc.20 with its matching web runtime and compiler rc.21, real Chromium (Brave), no package downloads. Exact component compiled and mounted using the actual Solid runtime with public fixture from the exact catalog. A simple ManualEntry stub renders the actual section anchor, and a plain search-result anchor reproduces the same-document navigation: not full app, SSR, full search, WebKit or camera testing.

Original 3/6; candidate 6/6. Same-document navigation confirmed by a persistent JS variable. Initial deep link, explicit Show button, and cleanup are controls. Candidate history Back hides the section again; Forward opens it again. Malformed hash produced two page errors before and none after. Listener count mount/unmount/remount/unmount = 1/0/1/0.

## Reproduce

Run inside a disposable directory. Provide a local checkout at the exact PR revision. `python3 prepare.py /path/to/checkout` validates both source blobs and extracts the tested component/fixture. Link the installed Solid and @solidjs/web packages into local node_modules, set PNPM_VIRTUAL_STORE to the cached pnpm .pnpm directory, and run `node compile.cjs`. Set PLAYWRIGHT_MODULE to the installed Playwright module path (or make it resolvable normally), CHROMIUM_EXECUTABLE to a local Chromium executable, then `node test.cjs`. Browser uses a temporary loopback server and does not access the public site.

candidate.diff is an example patch for the exact PR head, not a change to the fork's main. browser-results.jsonl contains observed browser results.

Verified exact manual-routes.ts path /docs/manual/grain-effect-and-clarity/. Source manual-search.ts builds href = page path + #section.anchor; ManualSearch.tsx uses a plain anchor; restoreManualCamera reads remembered choice without setting URL query.

## Independent local review

All three local models completed and supported the candidate (five-minute GPU mean 33.43%). Final verification corrected Qwen's statement that the original registered a hashchange listener: it did not. Granite incorrectly claimed the original navigation changed document context; the original same_document flag was true. Gemma's reference to vulnerabilities was too strong: this is a navigation/robustness bug, not a demonstrated security vulnerability. The exact component, browser evidence, successful portable rerun and listener cleanup support the narrow candidate. Full-site tests remain unrun.
