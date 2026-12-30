# X-M5 1.30 stock autofocus benchmark (host preparation)

Goal: collect repeatable stock-emulator focus accuracy, convergence, guest
focus indications and missed-focus counts before any future AF optimization.
This folder does not patch firmware, operate a physical camera, or execute
an emulator. The synthetic tests verify the plan and analysis only.

## Reuse and non-duplication

* [#1259](https://github.com/openfugaku/openfugaku-tools/pull/1259) already
  implemented X-M5 contrast-AF sensor timing/statistics; its two stock runs
  used 25% and 60% travel, not a broad regression matrix.
* [#1777](https://github.com/openfugaku/openfugaku-tools/pull/1777) improved
  shared XP5 frame timing; X-M5 was not tested in its reported matrix.
* [#1872](https://github.com/openfugaku/openfugaku-tools/pull/1872) reports
  X100VI-only AF-S validation of more shared changes. Reuse that work
  after merge; don't infer X-M5 correctness.
* [#1913](https://github.com/openfugaku/openfugaku-tools/issues/1913) was
  **retracted**. The proposed change is a bulk lens-data transfer, not an AF
  fix. Do not adopt or test that patch on any camera.
* Public upstream source at 2ac5ccb1c: CLI help for
  `--picture bars --picture-focus N% --picture-ev STOPS` and scheduled
  press/release actions, `crates/emulator-imaging/src/focus.rs` (model
  focus positions, not physical distance), `catalog/bodies/xm5/controls.json`
  (S1 half-press), and `catalog/parts/xf18-55-lens/part.json`
  (invented lens model, focus travel 0–4000). Do not treat modeled AF
  response as a prediction of real lens/camera speed.

## Fixed baseline

Use identical stock X-M5 1.30 firmware, catalog SHA-256 stored in the plan,
Unicorn engine, the catalog XF18-55 model at verified 18mm, and bars scene. 36 trials:
AF-S and AF-C × EV 0 and -3 × low, middle, high model travel positions
25%, 50%, 75% (1000, 2000, 3000) × 3 repeats. These positions are not
physical subject distances. Static AF-C measures convergence only; moving
subjects, other lenses and separate scene types belong to later scenarios.

For each trial, independently restore or boot a steady stock shooting
session. Verify P, single central AF point, Pre-AF off, face/eye off,
subject detection off, BOOST, and actual AF-S/AF-C through the stock
menu; don't invent a focus selector or assume an invisible setting worked.
Use a separate verified preconditioning focus operation to place the virtual
motor at 3000 before target 1000, otherwise at 1000 (within 40 units).
Release focus, verify no stale lock indicator. Then set the planned
picture/EV/scene target, half-press S1 for 6000 **guest milliseconds** and
record the observed start and samples. Use a single native session per
process to avoid sharing process-wide scene defocus. No S2 exposure
or camera writes are needed. A future native adapter must arrange the
actual guest-time action/snapshot boundaries and obtain lens-position
and firmware-indicator readbacks (do not infer lock from proximity).
Save raw evidence independently; record the actual exposure and model zoom
before each trial so comparable runs can be judged without guessing.

## Host commands and normalized evidence

    python af_benchmark.py plan
    python af_benchmark.py summarize evidence.json
    python -B -m unittest -v

Plan output is JSON, not an executable emulator configuration.
A normalized report has schema 1, firmware "xm5-130",
firmware_sha256 from plan, lens "xf18-55-lens", engine "unicorn",
picture "bars", stock true, measured travel_units [0, 4000], origin
"synthetic" or "emulator", and trials. Emulator-origin reports require exact 40-hex emulator_commit.
This is self-reported provenance, not evidence authentication.

Each trial object contains the plan id, mode, picture_ev, picture_focus,
target_position, ready_verified true, s1_verified true,
focus_mode_verified, a settings object with the plan keys/values,
a unique evidence_id (reference to raw capture kept separately),
exposure_before with shutter_us, iso, aperture_tenths (positive integers)
and focal_mm (18), and samples. Each sample contains elapsed_guest_ms, position (integer model
lens units) and af_state (idle, searching, locked, failed, tracking,
unknown; tracking is AF-C only). Record actual observations on the
0,100,…,6000 ms guest-time grid, not interpolations or wall clock.
Missing samples, wrong inputs, stale initial lock, invalid position,
unverified settings and repeated references reject the report.

Metrics: final absolute error and percent of 4000-unit model travel;
first sample of three consecutive samples within 40 units (one percent;
confirmed at the third sample 200ms later; sampled, not continuous; a
research tolerance not a manufacturer requirement);
stable end; AF-S first **observed** correct lock and false-lock trials.
AF-S correct_lock requires an indicated lock and stable end; false_lock
indicates a final lock outside tolerance, miss covers other verified
failures including final instability, unverified means final indicator
unknown. AF-C converged requires stable end, never reports lock latency.
Group summaries count outcomes and report medians with observation
counts, never silently impute missing locks or convergence. A complete
report can contain misses or false locks: exit 0 means valid evidence,
not passed firmware. Exit 2 means malformed or incomplete evidence.

Only independently captured actual emulator observations may be reported
as measured emulator results. The stock physical camera remains untouched.
No upstream PR until validated and explicitly approved.
