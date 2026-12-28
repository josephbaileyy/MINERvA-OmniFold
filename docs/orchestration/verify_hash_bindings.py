#!/usr/bin/env python3
"""Verify every file-hash binding recorded in any receipt against the checkout.

WHY THIS EXISTS. Gate receipts freeze code by sha256: Gate-2's canonical runtime
receipt binds `fullevent_fps_dataloader.py` and `gate2_target_runtime.py`, the
Gate-3 and Gate-4 launch-code gates each bind a launcher/driver/validator/test
set. Those freezes are the evidence that a gate passed against specific code, and
an ordinary-looking refactor can silently void them.

On 2026-07-28 a repo-root de-rooting refactor (commit 2732304) did exactly that,
breaking six bindings at once -- including both Gate-4 entry points and the
Gate-2 dataloader -- while every test still passed. Nothing in the suite noticed,
because the edits were behaviourally inert on Perlmutter (the derived root equals
the old literal there). Only the hashes changed. Run this before and after any
sweeping edit.

PATH REMAPPING. Receipts written on Perlmutter record absolute
`/pscratch/sd/j/josephrb/MINERvA-OmniFold/...` paths. A naive existence check
skips those, which is how the Gate-2 dataloader binding was missed on a first
pass. Absolute paths under the known Perlmutter root are therefore remapped onto
the local checkout before hashing.

SHELL PINS. Receipts are not the only place code is frozen by hash. Launchers and
final-writers carry their own `EXPECTED_<ROLE>_SHA=` constants and abort on
mismatch, and until 2026-07-31 nothing walked them -- so when b3751cc and f6a9e8e
rewrote `gate2_target_runtime.py` and `fullevent_fps_dataloader.py`, the pins in
`run_gate2_target_validator.sh` went stale silently and made that route
unrunnable. The receipt-backed Gate-4 pair broke in the same commits and was
loud, because this file already covered it. Shell pins are now collected from the
comparison sites themselves, which is the only place the pin is unambiguously
tied to the file it pins (the constant names do not map to the variable names --
`EXPECTED_BASE_G2_VAL_SHA` guards `$BASE_G2_VALIDATOR`).

A stale pin is not repaired by editing the hash. The constant records what the
gate ran against; moving it to match the working tree converts the guard into a
no-op and destroys the evidence. Re-issue the owning gate and record the move.

FIELD PINS (OI-96, added 2026-08-17). A hash binding freezes CONTENT. It cannot
freeze a POINTER, and the canonical-nominal designation is a pointer: promotion
there moves no bytes, so the safety argument is entirely that the receipts naming
the protected artifacts keep naming them. That was enforced by
`check_canonical_designation.py`'s WHOLE-FILE occurrence count of the namespace --
a proxy for pinning a path field, and MEASURED WRONG IN BOTH DIRECTIONS by mutating
the receipt and running that guard:

    repoint `products/canonical_baseline/path` to a SIBLING inside the same
    protected directory   -> count stays 2, guard SILENT   <- the BEN-133 repoint
                                                              class it exists for
    delete the prose sentence at :245
                          -> count falls to 1, guard RED   <- a legitimate edit

Silent on the defect, loud on the innocent edit. So this file now also checks 44
declared FIELD values across the 22 RECORD-FROZEN JSON receipts, derived by
`state/regen_canonical_namespace_field_pins.py` and stored in
`state/canonical-namespace-field-pins-20260817.json`. A repoint is loud; prose is
invisible to them.

These pin the VALUE OF A FIELD, not the bytes of an artifact -- most targets are
cluster products under /pscratch and are absent from any checkout, so a digest pin
cannot run here at all. Green means the receipts still POINT where they pointed. It
says NOTHING about whether the artifacts changed, exactly as BEN-325 says of the
count this replaces.

Exit 0 if every resolvable binding matches, 1 otherwise.
"""
import argparse
import ast
import glob
import hashlib
import importlib.util
import json
import os
import re
import subprocess
import sys

PERLMUTTER_ROOT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/"

# Bindings known to have drifted before 2026-07-28 and deliberately not "fixed":
# these receipts record what ran at submit time, and rewriting their hashes would
# falsify history. Listed so real regressions stay visible above the noise.
#
# EXACT AND SOURCE-QUALIFIED (AUDIT-FINDINGS-20260731 J11; DECISION-20260804-B4-STEP3-RECEIPTS D3).
# Each entry is `(bound path, source receipt, expected sha256)`, so a NEW receipt drifting on the
# same file is not silently exempted, and an entry that no longer drifts FAILS the run: a red that
# silently disappears is as invisible as a new one, and a dead exemption would pre-waive the next
# binding to reach its path. The three path-only entries `wakerctl.py`, `test_wakerctl.py` and
# `gate2_queue_hedge_controller.sh` were pruned on 2026-09-23 because no live binding names them
# any more (their receipts left the checkout at the 2026-08-20 compaction).
KNOWN_PREEXISTING = {
    # CHARTER WIDENED, deliberately and once (2026-12-21; director ruling on the reissue PR, KI113 repo option (a)):
    # this list's charter above is drift from before 2026-07-28. This entry is later, but it has the same
    # submit-time-provenance shape. REISSUE.json is item4_reissue.py's own output and records the release npz it
    # replaced, at 94679d6d. Joseph's 2026-12-21 decision installed the reissue (9921a88a) at that path
    # (branch ne/ki113-reissue-repo-20261221), so the binding added by KI113-GUARDS-1221 now reports exactly the change
    # it was added to surface. Rewriting REISSUE.json would falsify what it read. Exact and source-qualified (D3).
    ("docs/analysis-note/release-package-20260922/covariance_eavailW.npz",
     "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/"
     "rebuild/out-20261221/reissue-prepared/REISSUE.json",
     "94679d6dcdf1ff25af739354a12b69b95f8bf110bda1eb0c60ffffde983009e8"),
    ("nd-unfolding/pet/sbatch_dump_g2_mefhc.sh",
     "docs/orchestration/state/g2-dump-submit-20260719.json",
     "324a40811669355bdd219d2b5f7988a80cea22e585cbab2e8d98f2bf178fc46e"),
    # KNOWN_ISSUES #33, 2026-09-23 (Joseph: "if something needs to be fixed, fix it now"): these
    # readers now take `step1_class_ratio_target` with a legacy fallback. The RUN receipts below
    # record the bytes those runs executed and are not edited; `git show` recovers them.
    ("nd-unfolding/pet/gate6_floor_statistics.py",
     "docs/orchestration/state/gate6-floor-replication-partial-56863958.json",
     "637ee33d2c36270ae084e17ebb8696f081f77bd7f9f6712738764a989904b7cc"),
    ("nd-unfolding/pet/evaluate_annealed_nominal_reproduction.py",
     "docs/orchestration/state/annealed-nominal-error-56563092.json",
     "077e43620fcfb1c12401b41e60f32e184ab0290b67a89bc55def0bfed2735149"),
    # KNOWN_ISSUES #84, 2026-10-05: the MC-bootstrap replicas now divide by the central value's
    # completeness, which changes this file's bytes. Neither pin is edited. The receipt records
    # the bytes that produced the negweight products (`git show` recovers them). The Gate-2
    # launcher guard keeps refusing a re-run, because its premise -- u2d unchanged since the
    # hedge submission -- no longer holds; re-pinning it is that gate owner's decision.
    ("2d-unfolding/unfold_2d_omnifold_unbinned.py",
     "docs/orchestration/state/negweight-hpss-durability-20260821.json",
     "8ebe0277ee4c277f6f697712a901b14d6ba24ed5dcadfc3c66b29276acf81b5e"),
    ("2d-unfolding/unfold_2d_omnifold_unbinned.py",
     "nd-unfolding/pet/run_gate2_target_validator.sh",
     "8ebe0277ee4c277f6f697712a901b14d6ba24ed5dcadfc3c66b29276acf81b5e"),
    # v1-provenance pin, deliberately not re-pinned for v2 (EAVAIL139 D2/(b)); re-pin only by that record's
    # owner. (The director, 2026-11-30.) The PET P3F launcher's built-source guard keeps refusing a launch,
    # because the event loop now writes v2's E_avail (139.57) and its marker. r10's config records the v1 MP-2
    # dump script. Both shas equal the v1 bytes at V1_PROVENANCE_REV (test_eavail139_sites.py checks this).
    ("MINERvA101/MINERvA-101-Cross-Section/runEventLoopOmniFold.cpp",
     "nd-unfolding/pet/sbatch_p3f_pet_fullevent_evloop_array.sh",
     "57792e42fe3f5a663016f94b91a5631fc50349135c92b35a08eaefcb85812be3"),
    ("measurement-paper/phase1/mp2/mp2_s1_dump.py",
     "docs/orchestration/state/measurement-scoping/r10/config.json",
     "22129d9aebaa023a856bdb4eac268c240f23c3d3f72761b513b9178eabead28e"),
}

# Minimum EXPECTED_*_SHA guards the shell collector must still resolve to files in
# the checkout. Raise it when launchers add pins; lowering it needs the same
# justification as deleting a guard, because that is what it does.
#
# COUNT ONLY PINS ON TRACKED FILES. This host resolves 17, but 5 of those are pins
# on artifacts that are NOT in git -- G2_FPS_MEFHC_P12.npz twice and the compiled
# MINERvA101/opt/bin/runEventLoopOmniFold three times -- which localize() resolves
# here only because this scratch checkout happens to hold them. A fresh clone, or
# this one after a scratch purge, resolves 12. Setting the floor to the observed 17
# would therefore make the guard fail on any checkout without a 9.9 GB dump and a
# built binary, and the obvious way out of THAT is lowering the floor, which is the
# one move the docstring forbids. 12 is the count every checkout can honour.
# Was 10, which was likewise exactly the tracked count before
# sbatch_powered_closure.sh started pinning its driver and preflight in the one-line
# idiom collect_shell can actually see (2026-08-05).
# Raised 12 -> 13 on 2026-08-06: the concurrent session's `sbatch_b1_niter4_scan48.sh`
# (committed in 82968d4) pins `closure_b1_rate_injection.py`, a tracked source file that
# every checkout holds, so the tracked count grew by one and
# test_powered_closure_preflight.py::test_pin_floor_covers_these_pins went red on
# `13 != 12`. Raising to match is what that test prescribes; verified locally that the
# verifier still resolves 13 and reports ALL BINDINGS INTACT rather than going BLIND.
# Raised 13 -> 15 on 2026-08-07: `sbatch_powered_closure_budget_probe.sh` (the D2 under-fitting
# probe) pins BOTH `closure_powered_truth_reweight.py` and `preflight_powered_closure.py` in the
# one-line idiom collect_shell can see, and both are tracked source files every checkout holds, so
# the tracked count grew by exactly two. Counted before raising, by running the collector over the
# same three globs the test uses against `git ls-files`: 15, itemised. Raising to match is what the
# test prescribes; the direction that is forbidden is lowering it to make a red test pass, which
# would be deleting a guard.
# Raised 15 -> 20 on 2026-09-23 (AUDIT-FINDINGS-20260731 J12/J13): `_VAR_DEF` now accepts a
# trailing `# comment`, which walks the three P3F -> domain -> base validator pins in
# `sbatch_p3f_pet_fullevent_evloop_array.sh:59-61` (+3), and `merge_g2_gate1_mefhc.sh` now pins the
# two validators it executes (+2). All five match the checkout. Counted, not argued: 20 tracked.
SHELL_PIN_FLOOR = 20

# J12: `EXPECTED_*_SHA` constants DEFINED in a walked shell script that no comparison line pairs
# to a file. Exact, keyed `(script, NAME)`: a new entry means a pin nothing here can see go stale;
# a vanished entry means the declaration is out of date.
#
# Every entry below is compared through a two-line temporary (`gs="$(sha_of "$X")"`, then
# `[[ "$gs" == "$EXPECTED_..." ]]` on a later line) or exported to a child job, which the one-line
# pairing rule cannot see. All bind untracked data products except the two powered-closure
# PRODUCER pins, which bind the tracked `G2_FPS_MEFHC_P12_RECEIPT.json` (matching, 2026-09-23).
SHELL_UNWALKED_PINS = {
    ("nd-unfolding/pet/sbatch_annealed_shape_validation.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_fullevent_diagnostic_extract.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_fullevent_diagnostic_xsec_resume.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_p5a_fullevent_nominal_extract.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_p5a_fullevent_nominal_extract.sh", "EXPECTED_WEIGHTS_SHA"),
    ("nd-unfolding/pet/sbatch_pet_fullevent_ml_ensemble.sh", "EXPECTED_TARGET_SHA"),
    ("nd-unfolding/pet/sbatch_pet_fullevent_nominal_annealed.sh", "EXPECTED_TARGET_SHA"),
    ("nd-unfolding/pet/sbatch_powered_closure.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_powered_closure.sh", "EXPECTED_PRODUCER_SHA"),
    ("nd-unfolding/pet/sbatch_powered_closure_budget_probe.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/sbatch_powered_closure_budget_probe.sh", "EXPECTED_PRODUCER_SHA"),
    ("nd-unfolding/pet/sbatch_powered_closure_stability_repeat.sh", "EXPECTED_INPUTS_SHA"),
    ("nd-unfolding/pet/submit_gate5_extraction_n50.sh", "EXPECTED_INPUT_SHA"),
    ("nd-unfolding/pet/submit_gate5_extraction_r2_n50.sh", "EXPECTED_INPUT_SHA"),
}

# J14: floor for 64-hex pin constants in *.py resolved to TRACKED files, same device as
# SHELL_PIN_FLOOR. Count them with collect_python over py_files() against the tracked set.
# 3 on 2026-09-23: `validate_g2_gate1_pairs.py:85-91` pins the base and domain validators and the
# G2 production launcher (a fourth pin, on the compiled binary, is untracked). All three match.
PY_PIN_FLOOR = 3


def py_files(root):
    """Python sources the pin collector walks: the same three trees as the shell collector."""
    return (glob.glob(os.path.join(root, "docs/**/*.py"), recursive=True)
            + glob.glob(os.path.join(root, "nd-unfolding/**/*.py"), recursive=True)
            + glob.glob(os.path.join(root, "2d-unfolding/**/*.py"), recursive=True))


# Exact live receipt-binding inventory at the post-freeze compaction boundary.
# Historical receipts retired from the checkout remain recoverable at annotated tag
# `evidence/prepublication-2026-08-20-0b329e8a`; they must not force their redundant
# bindings to remain live forever. The former scalar floor (140) could detect a large
# collapse but was deliberately blind to gradual erosion. This identity check is
# stronger: it hashes every unique, resolvable (checkout-relative path, expected sha256)
# pair after the same localization and deduplication used by the verifier.
#
# Canonical serialization is UTF-8, sorted lexicographically, one
# `<path>\t<sha256>\n` record per unique binding. Any added, removed, or repointed live
# binding therefore requires an explicit count+digest update in the same reviewed
# commit. No second inventory file is added to the repository.
#: OI-143a. A JSON that declares this top-level key is a TEST FIXTURE and its bindings are held out
#: of the PRODUCTION verdict. `std_component_manifest.B1_E.json` pins a digest that is DELIBERATELY
#: DEAD -- its own `_fixture` block says `"must_be": "REJECTED by the B1 completeness check"` and
#: `tests/test_p4_repair.py` lists B1_E in MUST_REJECT -- so on the cluster, where the bound artifact
#: exists, this gate reported a deliberate negative control as provenance drift. Updating that digest
#: would have silently broken the control.
#: WHY A SEMANTIC DESIGNATION AND NOT `tests/fixtures/**`. Measured: 12 JSONs live under
#: nd-unfolding/tests/fixtures/ and 11 of them self-declare. A blanket path exclusion would
#: therefore ALSO have dropped one file that makes no such claim, untested and invisibly. A fixture
#: has to SAY it is one.
#: HELD OUT IS NOT UNCHECKED: `fixture_integrity` below pins the set and each file's own sha256, so a
#: fixture still cannot be edited silently -- what it no longer does is assert that the world matches
#: a digest it exists to contradict.
NEGATIVE_CONTROL_MARKER = "_fixture"

#: The self-declaring fixtures, pinned by count and by a digest over (path, sha256) pairs.
#: Counted by running the collector, not assumed.
#: MOVED 11 -> 12 ON 2026-08-21, DELIBERATELY, WITH THE REASON. `REFERENCE_real_manifest.json` now
#: self-declares. It was the ONLY JSON in packet_b1_adversarial/ that did not, and as a direct result
#: it was the file this gate resolved a binding through -- reporting MISMATCH on the 42.3 GB
#: `std_final5_candidate.root` off a `candidate_sha256` that all twelve fixtures there share for
#: historical reasons. Declaring it brings it under the SEMANTIC rule rather than widening the rule to
#: a path.
#: WHY THIS COSTS NO COVERAGE, measured on the cluster before acting rather than argued: the
#: artifact's on-disk sha256 is `950f8cb1...` and FIVE non-fixture files bind it at exactly that value
#: -- two committed receipts under state/ plus the three production manifests beside the artifact. The
#: production chain was already correct and self-consistent; the gate was reporting a FALSE POSITIVE
#: by consulting a test fixture as though it were a receipt.
#: WHY NOT INSTEAD REFRESH THE FIXTURE'S FIELD: no test reads it, so the sole effect would be to green
#: a check -- the OI-123 hazard -- and it would erase that the fixture records the state before
#: retraction-index row 72's documented authorized rewrite.
#: SAFE BECAUSE AN EXISTING PASSING TEST ALREADY PROVES IT: `B1_K` is the MUST_ACCEPT variant and it
#: already carries a `_fixture` block, so the accept path demonstrably tolerates the key. 129/129 in
#: tests/test_p4_repair.py after the change.
FIXTURE_COUNT = 12
FIXTURE_SET_SHA256 = "36355204b4b82fa4f901740b75667ee1efd0152864067196f17e23e3ed52a1e1"

#: MOVED 117 -> 118 ON 2026-08-21, DELIBERATELY, WITH THE REASON AND WITH THE DELTA NAMED.
#: The negweight durability step added ONE live binding, and it is the only row that changed:
#:
#:     2d-unfolding/HANDOFF_bkg_negweight/hpss_recover_negweight.sh
#:       e989051b7ff95bc0620f253e35ab5b8adf613d26c1adcdb403bad48e4b3bd970
#:
#: bound by `recovery.route_sha256` beside its `recovery.route` sibling in
#: state/negweight-hpss-durability-20260821.json. It is the committed HPSS recovery route, pinned
#: at the revision that was actually executed and power-tested, so the pin is the point of the
#: receipt rather than incidental to it.
#: THIS IS NOT THE FORBIDDEN MOVE, and the distinction is the one this message itself draws.
#: Bumping "merely to make this pass" is forbidden because it makes the gate agree with whatever
#: happens to be in the tree -- the OI-143b shape, where the count moved because untracked scratch
#: receipts resolve differently per checkout and NOTHING was reviewed. Here the delta was
#: enumerated before the constant moved (one row, printed above), the new binding VERIFIES rather
#: than mismatching, and it arrives with the receipt that owns it.
#: AND IT IS POWER-TESTED, so it is not a pin that cannot fail: changing one hex digit of
#: `route_sha256` makes this file report
#:   MISMATCH 2d-unfolding/HANDOFF_bkg_negweight/hpss_recover_negweight.sh ... rc 1
#: measured before the bump, not argued.
#: NOTE FOR ANYONE READING THIS ON THE CLUSTER: that checkout resolves untracked scratch receipts
#: and read 119 against the old 117 (OI-143b). It will now read 120 against 118. The divergence is
#: pre-existing and per-tree; this change does not create it and does not fix it.
#: MOVED 118 -> 119 ON 2026-08-22, DELIBERATELY, WITH THE REASON AND WITH THE DELTA NAMED.
#: PR-06 committed the P3S standard lateral packet, which added ONE live binding:
#:
#:     nd-unfolding/active_universe_5d/standard/candidate/std_component_manifest.json
#:       269232245870632884d6e589ac8d7aa9ba7fb4e07d0860e077cbd98fe6de04b5
#:
#: bound by `component_manifest_sha256` beside its `component_manifest` sibling in
#: candidate/p4_standard_validation.json. Both files arrive in the same commit, and the pin is the
#: point of that receipt: it is what lets a later reader tell the validated component manifest from
#: a substituted one after the 42.3 GB candidate itself is purged.
#: THE DELTA WAS ENUMERATED BEFORE THE CONSTANT MOVED, and enumerating it took bisection rather
#: than a read, which is worth recording: each of the three new candidate JSONs is CLEAN ON ITS OWN
#: (rc=0, ALL BINDINGS INTACT) and the count moves only when p4_standard_validation.json and
#: std_component_manifest.json are BOTH present. The binding is a PAIR -- a sha256 in one file
#: naming a path satisfied by another -- so "which file added it" has no single-file answer, and a
#: one-at-a-time check would have concluded that nothing did.
#: AND IT IS POWER-TESTED, so it is not a pin that cannot fail: flipping the last hex digit of
#: `component_manifest_sha256` makes this file report
#:   MISMATCH nd-unfolding/active_universe_5d/standard/candidate/std_component_manifest.json  rc 1
#: measured before the bump, then reverted, not argued.
#: THE OTHER HALF OF PR-06 MOVED NOTHING: the three updated evidence/*.json are clean on their own
#: (rc=0), which was checked separately so that one change could not be credited to the other.
#: CLUSTER NOTE, carried forward and re-based: that checkout resolves untracked scratch receipts and
#: read 120 against 118. It will now read 122 against 120. Pre-existing and per-tree; unchanged here.
#: 119 -> 120: `docs/orchestration/control-plane/campaign-origin.json` pins the ONE repository whose
#: refs namespace holds the R5 campaign queue, and it repeats the ruling record and that record's
#: sha256 so the pinned origin and the campaign key are demonstrably the same campaign's. That pair
#: has exactly the shape this collector harvests, so the pin's own claim about the ruling record is
#: now verified here rather than only inside campaignctl.
#: THE DELTA WAS ENUMERATED BEFORE THE CONSTANT MOVED, and it is one row and only one row:
#:   ADDED   docs/orchestration/DECISION-20260902-joseph-rules-cause7-cause3-and-the-stop.md
#:           0836139b1c9a057c194a81a94d45c9f979209a9ac293d4bc8434e6b43fc1a064
#:   REMOVED (none)
#: measured by recomputing `receipt_inventory` with the new file EXCLUDED, which reproduces
#: 119 / 09301df6 exactly -- so nothing else in this commit moved the inventory, and the new file is
#: the whole cause.
#: AND IT IS POWER-TESTED: flipping the last hex digit of the pin's `ruling_record_sha256` makes this
#: file report
#:   MISMATCH docs/orchestration/DECISION-20260902-joseph-rules-cause7-cause3-and-the-stop.md
#: and *** BINDINGS BROKEN ***, measured before the bump and then reverted, not argued.
#: 120 -> 120, digest 0b29b654 -> 23f68f4b (2026-09-23, ISSUE-55). This is a REPOINT, not an addition.
#: The pinned g1 validator `nd-unfolding/pet/validate_gate5_training_artifacts.py` was re-issued to fix
#: its dead "SystemExit:" fatal token, and its LIVE pin in
#: `state/DIVERGENCE-MANIFEST-20260818-cstat-data-only.json` (`pinned_module.sha256`) moved with it:
#:   REPOINTED nd-unfolding/pet/validate_gate5_training_artifacts.py
#:             1aea6f96fef54d0298d885998d5556f326fb273eba7aabbaf44dc4b922c59067
#:          -> 27801a97eb342cee30d3bc8c6a1ab0bca1e63c3e9100bbaa2afc611bdd200c38
#: The delta was enumerated before the constant moved. Swapping that one row back to its old want
#: reproduces 120 / 0b29b654 exactly. Power-tested: flipping the manifest pin's last hex digit makes
#: this file report `MISMATCH nd-unfolding/pet/validate_gate5_training_artifacts.py`. That was
#: measured, then reverted.
#: 120 -> 121, digest 23f68f4b -> 298eceb4 (2026-09-23, ISSUE-48). One binding was ADDED:
#:   ADDED   docs/orchestration/state/step1-traj-ihedge-56525829.salloc.log
#:           e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855
#: The widened verify_receipt_artifacts.py (.log now in scope) found this 0-byte log. It is cited,
#: with its sha256, by state/step1-ihedge-launch-56525829.json, and git had never carried it. It is
#: now force-added, byte-identical to the cluster copy (0 bytes, the empty-file sha256, measured on
#: Perlmutter). Excluding that one row reproduces 120 / 23f68f4b exactly.
#: 121 -> 121, DIGEST 298eceb4 -> f447426d ON 2026-09-23: the Gate-4 launch-code re-issue
#: (p3f-pet-gate4-launch-code-gate-20260923.json supersedes 20260813, retired in place) for
#: KNOWN_ISSUES rows 28/38/33, under Joseph's 2026-09-23 ruling ("if something needs to be fixed,
#: fix it now"). The delta was enumerated before the constant moved, and it is FOUR REPOINTS, nothing
#: added or removed:
#:   omnifold_nn/omnifold/omnifold.py                3a2022b0 -> 3d95aae2
#:   nd-unfolding/pet/train_fullevent_nominal.py     91144bee -> ba939bd2
#:   nd-unfolding/pet/validate_pet_nominal_gate4.py  6d04a366 -> 8719b701
#:   nd-unfolding/pet/annealed_estimator.py          fdf6556c -> f6717968
#: Reconstructing the inventory with 20260813 at its pre-retirement bytes and 20260923 absent
#: reproduces 121 / 298eceb4 exactly. Power-tested: flipping the last hex of the successor's engine
#: pin makes this file report MISMATCH omnifold_nn/omnifold/omnifold.py, rc 1; then restored.
#: 121 -> 122, digest f447426d -> f5fc1a9e (2026-09-25, OI-190, the s5c campaign). One binding was
#: ADDED, by the campaign's frozen contract state/s5c/contract.json (identities.partition_scan):
#:   ADDED   docs/orchestration/state/s5c/b1/partition_scan_2.json
#:           7b49b52daec6d40171a9d82d6cfbb10f34130b96e2df43393555f5f5262a39c2
#: It pins the development-MC scan from which the contract's joint partition J was chosen. The delta
#: was enumerated before the constant moved: deleting that one entry reproduces 121 / f447426d
#: exactly (rc 0). Power-tested: flipping the pin's last hex digit makes this file report
#: `MISMATCH docs/orchestration/state/s5c/b1/partition_scan_2.json`, rc 1; then restored.
#: 122 -> 123, digest f5fc1a9e -> 334f670d (2026-09-26, OI-193, the s5p campaign). One binding was
#: ADDED, by contract amendment 1 state/s5p/contract-amendment-1-use-case-and-targets.json
#: (stage1_receipt) and the campaign state's receipts list, which pin the same (path, sha256):
#:   ADDED   docs/orchestration/state/s5p/stage1/stage1_inspect.json
#:           def4c67cfb59f5ae917f86d2745416b172be6aca3764eba11f3d116db4621d9d
#: It pins the Stage-1 inspection from which the amendment's targets and reporting definitions were
#: frozen. The delta was enumerated before the constant moved: removing both entries reproduces
#: 122 / f5fc1a9e exactly (rc 0). Power-tested: flipping the pin's last hex digit makes this file
#: report `MISMATCH docs/orchestration/state/s5p/stage1/stage1_inspect.json`, rc 1; then restored.
#: 123 -> 124, digest 334f670d -> 4a6b7e21 (2026-09-27, OI-193, the s5p campaign). One binding was
#: ADDED, by contract amendment 4 state/s5p/contract-amendment-4-stage2-decisions.json (stage2_receipt)
#: and the campaign state's receipts list, which pin the same (path, sha256):
#:   ADDED   docs/orchestration/state/s5p/stage2/stage2_receipt.json
#:           0daa7cd8a677a38a9a489d033f5052e5a78d05b52abc3e968228131d462c2846
#: It pins the Stage-2 receipt the amendment's decisions were applied to. Removing both entries
#: reproduces 123 / 334f670d exactly; flipping the pin's last hex digit makes this file report
#: `MISMATCH docs/orchestration/state/s5p/stage2/stage2_receipt.json`, rc 1; then restored.
#: 124 -> 125, digest 4a6b7e21 -> cd584788 (2026-09-27, OI-193, the s5p campaign). One binding was
#: ADDED, by the flux-repair receipts state/s5p/gen5d/gen5d-fluxfix.json and gen5d-fluxfix-2.json
#: (KNOWN_ISSUES 83), which both pin the GiBUU jobcard they read for its flux convention:
#:   ADDED   3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job
#:           d00a622c0f732a6089aae9e4b7c0cceb500a1b3133a53142462f01dc7cefeb63
#: Removing both receipts reproduces 124 / 4a6b7e21 exactly; flipping the pin's last hex digit in
#: gen5d-fluxfix.json makes this file report `MISMATCH 3d-unfolding/genie/work_gibuu/gibuu_mefhc_numu.job`,
#: rc 1; then restored (sha256 6325a4e9... re-measured).
#: 125 -> 127, digest cd584788 -> e6313052 (2026-09-27, OI-193, the s5p campaign). Two bindings were
#: ADDED, by the campaign state's receipts list state/s5p/campaign-state.json, which pins the two flux-repair
#: receipts it cites:
#:   ADDED   docs/orchestration/state/s5p/gen5d/gen5d-fluxfix.json
#:           6325a4e948bf2c9f38b7e68ecf42aa8f724f9ae0ea8c0fc95f6e904c0e790260
#:   ADDED   docs/orchestration/state/s5p/gen5d/gen5d-fluxfix-2.json
#:           48a6b024248f1a347e8ab1709c8d9e4b1f099bae79c1e10f68c1aab10741d7b1
#: Removing both entries reproduces 125 / cd584788 exactly; flipping the second pin's last hex digit
#: makes this file report `MISMATCH docs/orchestration/state/s5p/gen5d/gen5d-fluxfix-2.json`, rc 1;
#: then restored (cmp).
#: 127 -> 132, digest e6313052 -> aca9a776 (2026-10-03, GBDT evidence synthesis).
#: The raw-product inventory newly binds five existing historical truth definitions:
#: s5e/w2-genie-mec-over-cv-eavailW.json, s5e/w3-nuwro-over-genie-pt-pz-eavail.json,
#: s5n/eavail-ratio-{gibuu,nuwro}-over-genie.json, and
#: s5p/ratios/d5-nuwro-over-genie-q3-given-eavail-w.json (under orchestration/state).
#: Excluding the synthesis package reproduces 127 / e6313052 exactly; no prior binding
#: was removed or repointed. Exact added rows and the negative-control result are in
#: nd-unfolding/gbdt_model_dependence/build_evidence.json.
#: MERGE 2026-10-05 (integration of pet-direct-token-comparison, PR #3's base): that branch moved the inventory
#: 120 -> 128 on its own line of history, independently of main's 120 -> 132 above. Its changelog follows verbatim;
#: the merged constant below was measured on the merged tree and its delta enumerated (see the line after the log).
#: 120 -> 121: the PET optimizer diagnostic guard pins its new script.
#: Removing that receipt reproduces the prior 120-row digest exactly; see
#: nd-unfolding/pet/direct_token_comparison/execution_runs/20260915-optimizer/binding-inventory-delta.json.
#: 121 -> 122: the amended PET execution receipt binds its continuation grant.
#: Exact added binding and unchanged prior inventory are recorded in
#: nd-unfolding/pet/direct_token_comparison/local_validation/20260915-amended/binding-inventory-delta.json.
#: 122 -> 123: the amended PET execution receipt binds the 2026-09-16 gate-scope
#: decision that makes the variable stress case recorded rather than gating. Exact
#: added binding and unchanged prior inventory are recorded in
#: nd-unfolding/pet/direct_token_comparison/local_validation/20260916-stress-scope/binding-inventory-delta.json.
#: 123 -> 124: the amended PET execution receipt binds the frozen full-matrix
#: launcher by digest, so an unbound launcher cannot run the 24-job campaign.
#: The count then stayed at 124 while the digest moved, because the launcher's
#: storage-meter defect that killed 58396676_0 was repaired and re-bound: a
#: CHANGED binding, not an added one. Both deltas are recorded in
#: nd-unfolding/pet/direct_token_comparison/local_validation/20260916-full-matrix/.
#: 124 -> 125: the receipt binds the durable matrix closeout launcher, so the
#: scheduler-dependency route that verifies and reduces the matrix after this
#: session ends cannot run from unbound bytes. Delta recorded in
#: nd-unfolding/pet/direct_token_comparison/local_validation/20260916-full-matrix/binding-inventory-delta-closeout.json.
#: 125 -> 126: the receipt binds the bounded inference-benchmark launcher, so the
#: post-matrix cost measurement cannot run from unbound bytes. Delta recorded in
#: nd-unfolding/pet/direct_token_comparison/local_validation/20260917-matrix/binding-inventory-delta-inference.json.
#: 132 -> 140, digest aca9a776 -> 082b1a62 (2026-10-05, PET integration merge of pet-direct-token-comparison).
#: The delta was enumerated before the constant moved, by dumping receipt_inventory() rows on origin/main
#: (132), the branch tip 7090fcc1 (128) and the merged tree (140): merged = main's 132 + 8 branch-only ADDED
#: bindings, all the comparison study's own pins, and NOTHING removed from main:
#:   ADDED   nd-unfolding/pet/configuration_comparison/characterize_eavail_endpoint.py   011bc18b
#:   ADDED   nd-unfolding/pet/direct_token_comparison/BEN_COMPARISON_AUTHORIZATION-20260915.md 5fce2195
#:   ADDED   nd-unfolding/pet/direct_token_comparison/STRESS_SCOPE_AUTHORIZATION-20260916.md  09cebb72
#:   ADDED   nd-unfolding/pet/direct_token_comparison/VALIDATION_CRITERIA-20260918.json      abccd88b
#:   ADDED   nd-unfolding/pet/direct_token_comparison/optimizer_diagnostic.py                b4b5761a
#:   ADDED   nd-unfolding/pet/direct_token_comparison/sbatch_full_matrix.sh                  bd628d28
#:   ADDED   nd-unfolding/pet/direct_token_comparison/sbatch_inference_benchmark.sh          7cec619d
#:   ADDED   nd-unfolding/pet/direct_token_comparison/sbatch_matrix_closeout.sh              68103810
#: The branch's five older pins of files main had already repointed (annealed_estimator.py, train_fullevent_nominal.py,
#: validate_gate5_training_artifacts.py, validate_pet_nominal_gate4.py, omnifold.py; ISSUE-55 and the 2026-09-23
#: Gate-4 re-issue above) are superseded by main's repointed values, as the merge keeps main's receipts.
#: MERGE 2026-10-05 (integration of pet-final-design-20260925, PR #4): that branch moved the inventory 128 -> 130 on
#: its own line of history. Its entry, verbatim:
#:   128 -> 130: the PET final-design study's bank build receipt binds its builder
#:   (build_banks.py) and the predecessor's frozen C config (b2e4-M-K10-s1.json); receipt
#:   nd-unfolding/pet/final_design/banks/BUILD_RECEIPT-58880785.json (2 added, 0 removed).
#: 140 -> 142, digest 082b1a62 -> e835c705 (2026-10-05, PET integration merge of pet-final-design-20260925, PR #4).
#: Enumerated before the constant moved (receipt_inventory() rows on the post-PR-#3 tree, the branch tip and the
#: merged tree): exactly the final-design study's two declared additions, nothing removed:
#:   ADDED   nd-unfolding/pet/final_design/banks/build_banks.py                                 6f43cb08
#:   ADDED   nd-unfolding/pet/improvement_campaign/phase_b/pet/configs/b2e4-M-K10-s1.json        0afffb7d
#: 142 -> 144, digest e835c705 -> f9dab8dd (2026-10-06, the \uqPaper producer). Enumerated before the constant
#: moved (receipt_inventory() rows on origin/main 2c9939fe and on the branch): exactly the two CSV inputs that
#: docs/orchestration/state/uqpaper-median-20261006/paper_median.json declares, nothing removed:
#:   ADDED   2d-unfolding/minerva_paper_anc/bin_mapping.txt                                      d21a41eb
#:   ADDED   2d-unfolding/minerva_paper_anc/data_result_ptpl_2D_minerva_inclusive_6GeV.txt       02153e7a
#: 144 -> 148, digest f9dab8dd -> 1b610bb3 (2026-10-11, the XR/SB1 evidence integration). The SB1 run had tracked
#: its JSON receipts with a `.txt` suffix and XR had held three receipts off the tree, both to keep them out of this
#: inventory. Integration renamed the 27 SB1 files to `.json` (bytes unchanged) and tracked the four XR receipts
#: recovered from Perlmutter at their recorded sha256. Enumerated before the constant moved (receipt_inventory()
#: rows on origin/main ced3a8db and on the integration tree): four ADDED, nothing removed or repointed, all OK:
#:   ADDED   docs/orchestration/AUTHORIZATION-20261010-sb1.md                                    3beec1da
#:   ADDED   docs/orchestration/AUTHORIZATION-20261010-xr.md                                     d368967b
#:   ADDED   docs/orchestration/AUTHORIZATION-20261011-xr-recovery.md                            25deb61b
#:   ADDED   setup_salloc_env.sh                                                                 ea3c6998
#: Power-tested before the bump: one flipped hex digit in each binding's receipt gives MISMATCH, rc 1. Delta and
#: controls: docs/orchestration/state/next-preparation-20261009/xr-sb1-integration/logs/binding-delta.txt.
#: 148 -> 149, digest 1b610bb3 -> 6a3787ea (2026-10-12, the XR Linux integration, REPORT sec. 10 item 1). The
#: admission record was recovered read-only from Perlmutter at its recorded sha256 6b7660f4 and tracked as
#: state/next-preparation-20261009/xr-linux/results/outroot/admission.json. Enumerated before the constant moved
#: (gate run with and without the file on the integration tree): one ADDED, nothing removed or repointed, OK:
#:   ADDED   docs/orchestration/AUTHORIZATION-20261011-xr-linux.md                               0c547f6e
#: Power-tested before the bump: one flipped hex digit in that receipt's authorization sha256 gives MISMATCH, rc 1.
#: 149 -> 150, digest 6a3787ea -> f1736989 (2026-10-12, the 2D C04+X01-repaired covariance, VL175). The record's
#: per-cell sigma vectors (state/2d-closeout/c04-repair/products/sigma_abs_205_repaired.json) pin their cell-order
#: operand. Enumerated before the constant moved (receipt_inventory() rows on origin/main 3921dec4 and on the
#: branch): one ADDED, nothing removed or repointed, OK:
#:   ADDED   docs/orchestration/state/next-preparation-20261009/two-d-path/operands/remote_reduce.json 2ecfc243
#: Power-tested before the bump: one flipped hex digit in that receipt's cell_order sha256 gives MISMATCH, rc 1.
#: 150 -> 151, digest f1736989 -> 914c11e8 (2026-10-13, the 2D closeout Stage C pilot package). The package
#: manifest (state/2d-closeout/stageC/pilot/manifest.json) pins the helper the pilot jobs import. Enumerated before
#: the constant moved (receipt_inventory() rows with and without the stageC package on the branch): one ADDED,
#: nothing removed or repointed, OK:
#:   ADDED   unbinned_unfolding/python/omnifold.py                                               e9623412
#: Power-tested before the bump: one flipped hex digit in that manifest's helper sha256 gives MISMATCH, rc 1.
#: Delta and controls: docs/orchestration/state/2d-closeout/stageC/pilot/evidence/binding-delta.txt.
#: 151 -> 157, digest 914c11e8 -> 9abec558 (2026-10-24, the R10 declaration). Its config
#: (state/measurement-scoping/r10/config.json) pins the D-ID driver, config, tables and results, and the two modules
#: the extraction imports. Enumerated before the constant moved (receipt_inventory() rows with and without that config
#: on the branch): six ADDED, nothing removed or repointed, all OK:
#:   ADDED   docs/orchestration/state/next-preparation-20261009/d-id/config.json                aebd8c8e
#:   ADDED   docs/orchestration/state/next-preparation-20261009/d-id/did.py                     d918c816
#:   ADDED   docs/orchestration/state/next-preparation-20261009/d-id/outputs/results.json       2234c0c0
#:   ADDED   docs/orchestration/state/next-preparation-20261009/d-id/outputs/tables.npz         2aab2270
#:   ADDED   measurement-paper/phase1/mp2/mp2_s1_dump.py                                         22129d9a
#:   ADDED   nd-unfolding/pet/event_identity.py                                                  b921abf0
#: Power-tested before the bump: one flipped hex digit in that config's did.py sha256 gives MISMATCH, rc 1.
#: Delta and controls: docs/orchestration/state/measurement-scoping/r10/binding-delta.txt.
#: 157 -> 158, digest 9abec558 -> e718853b (2026-11-05, the B4 dry-run receipts under FD-STAB A1). The DTN pins record
#: (state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/pins/pins-check.json) pins the inventory it read.
#: Enumerated before the constant moved (receipt_inventory() rows with and without that receipts directory on the
#: branch): one ADDED, nothing removed or repointed, OK:
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/s1/PRESERVE-INVENTORY.sha256 cde96ca7
#: Power-tested before the bump: one flipped hex digit in that record's inventory sha256 gives MISMATCH, rc 1.
#: Delta and controls: docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-stab-a1r/binding-delta.txt.
#: 158 -> 161, digest e718853b -> 2ba0b27d (2026-11-05, the REF-G1 code). Its config (nd-unfolding/ref_g1/config.json)
#: pins the bound declaration, the preconditions listing and the H2 definition. Enumerated before the constant moved
#: (receipt_inventory() rows with and without that config on the branch): three ADDED, nothing removed or repointed,
#: all OK:
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/REF-G1-DECLARATION.md 1ea76a3b
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/preconditions/listing.json 3bff2239
#:   ADDED   nd-unfolding/pv-ladder/readouts/h2_definition.json                                     b6790761
#: Power-tested before the bump: one flipped hex digit in each of the three pins gives MISMATCH, rc 1.
#: Delta and controls: docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/code/binding-delta.txt.
#: 161 -> 166, digest 2ba0b27d -> 6a2ac974 (2026-11-06, the 1B gate-D pre-check attribution). Its record
#: (state/measurement-paper/5d-community-20261024/fd/receipts-1b/precheck-attribution/attribution.json) pins the five
#: committed readouts it assembles. Enumerated before the constant moved (receipt_inventory() rows with and without
#: that record on the branch): five ADDED, nothing removed or repointed, all OK:
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/diag/diag.json 6fd6669e
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/inv/i0/i0.json 9a4142d3
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/inv/i2/i2.json a9d3dc9c
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/stage2/run/score/gate-d.json e1838c0a
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/staged/stage0/readout.json 05be73ee
#: Power-tested after the bump: one flipped hex digit in each of the five pins gives MISMATCH on that path, rc 1.
#: Delta and controls: docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-1b/precheck-attribution/binding-delta.txt.
#: 166 -> 167, digest 6a2ac974 -> 18818a17 (2026-11-09, the s5e A3 rounding-shift extraction, PR #1008; the
#: director's ruling (a), after the 107233af precedent). Its record
#: (state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json, written on the cluster) pins the
#: producer it ran. Enumerated before the constant moved (receipt_inventory() rows with and without that record on the
#: branch): one ADDED, nothing removed or repointed, OK:
#:   ADDED   nd-unfolding/s5e_analyze_candidate.py cc00829e
#: Power-tested after the bump: one flipped hex digit in that pin gives MISMATCH on that path, rc 1.
#: Delta and controls: docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/binding-delta.txt.
#: 167 -> 169, digest 18818a17 -> a9f3a844 (2026-11-09, the V-HALF read, PR #1009; the director's ruling, as in
#: PR #1008). Its record
#: (state/2d-closeout/valid-region-20261107/v-half/receipts/read/readout.json, v_half.py's output) pins the two inputs
#: it checked, H1 and H2. Enumerated before the constant moved (receipt_inventory() rows with and without that record on
#: the branch): two ADDED, nothing removed or repointed, both OK:
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-prr/read/cluster/readout.json 9238f22b
#:   ADDED   docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-cpl/readout/fd_f0b_readout.json 5f542830
#: Power-tested after the bump: one flipped hex digit in each of the two pins gives MISMATCH on that path, rc 1.
#: Delta and controls: docs/orchestration/state/2d-closeout/valid-region-20261107/v-half/receipts/read/binding-delta.txt.
#: 169 -> 180, digest a9f3a844 -> 04ee3c68 (2026-11-26, the V_F Phase 2 recomputes; the director's ruling of
#: 2026-11-26, as in PRs #1008/#1009). Each V_F copy under
#: state/measurement-paper/5d-community-20261024/fd/with-vf/p2/ pins, in its vf_patch, the committed OLD readout it
#: recomputes. Enumerated before the constant moved (receipt_inventory() rows with and without fd/with-vf/p2/ and
#: fd/receipts-vf/ on the branch): eleven ADDED, nothing removed or repointed, all OK: the readouts of vatlas, eav, e2,
#: gch, gdefs, gnat, gover, cr, xk, rsnregrade and rsn.
#: Power-tested before the bump: one flipped hex digit in each of the eleven pins gives MISMATCH on that path, rc 1.
#: Delta and controls: docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-vf/p2/binding-delta.txt.
#: 180 -> 181, digest 04ee3c68 -> 4231194a (2026-11-29, Fig. 2's covariance bars and log p∥; the director's ruling of
#: 2026-11-29, as in PRs #1008/#1009). Its record
#: (state/2d-closeout/stageF/methods/note-fig2bars-20261129/runs/r4.json, compose_fig2_r4.py's output) pins, in the p∥
#: figure's x_axis provenance, the file it read Fig. 19's log range and ticks from. Enumerated before the constant
#: moved (receipt_inventory() rows with and without that record on the branch): one ADDED, nothing removed or
#: repointed, OK:
#:   ADDED   docs/orchestration/state/2d-closeout/stageF/methods/note-fig18-20261121/tools/compose_fig18.py 63a9dee0
#: So a later edit to Fig. 19's tick source surfaces here. Power-tested: one flipped hex digit in the pin gives MISMATCH
#: on that path, rc 1. Delta and controls: docs/orchestration/state/2d-closeout/stageF/methods/note-fig2bars-20261129/
#: runs/binding-delta.txt.
#: 181 -> 186, digest 4231194a -> 6df115a1 (2026-12-02, the Tune v1 integral receipt for audit C1 #9; the director's
#: ruling (a) of 2026-12-02, as in PRs #1008/#1009). Its record
#: (state/note-audit-20261202/tunev1-integral/out/tunev1_integral.json, tunev1_integral.py's output) pins every input
#: it read. Enumerated before the constant moved (receipt_inventory() rows with and without that record on the
#: branch): five ADDED, nothing removed or repointed, all OK. Its other two inputs, bin_mapping.txt and the data table,
#: were already bound (144 above):
#:   ADDED   2d-unfolding/minerva_paper_anc/README                                               715fd56e
#:   ADDED   2d-unfolding/minerva_paper_anc/model_ptpl_minerva_inclusive_6GeV_MINERvA_Tune_v1.txt 22231752
#:   ADDED   2d-unfolding/model_comp_report.txt                                                  8e3a0bc3
#:   ADDED   docs/orchestration/state/ibu-chi2-20261123/edges/root_axis.out                      8e74fe14
#:   ADDED   docs/orchestration/state/ibu-chi2-20261123/regenA4/out/a4b/e/compose_fig2_pubratio.json bc7cd7ce
#: Power-tested after the bump: one appended byte in each of the five inputs gives MISMATCH on that path, rc 1.
#: Delta and controls: docs/orchestration/state/note-audit-20261202/tunev1-integral/binding-delta.txt.
#: 186 -> 191, digest 6df115a1 -> 64c22aeb (2026-12-08, the ENSEMBLE pilot package for members 1-7; the director's
#: ruling (a), received 14:17Z, as in PRs #1008/#1009). Its table
#: (state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/tables/pilot-members.json,
#: b8d23312..., make_pilot_tables.py's output) pins the fence the wrapper reads and the four members' committed
#: references. Enumerated before the constant moved (receipt_inventory() rows over that table): five ADDED, nothing
#: removed or repointed, all OK:
#:   ADDED   .../fd/rpd-reco/p0e1-20261126/production-config.ready.json       f92d034d
#:   ADDED   .../s1/readout/s1_assembly/S1_2p2h_0.npz                         6f2d72b5
#:   ADDED   .../s1/readout/s1_assembly/S1_Flux_0.npz                         17e87273
#:   ADDED   .../s1/readout/s1_assembly/S1_MinosEfficiency_0.npz              cddecf18
#:   ADDED   .../s1/readout/s1_assembly/data_b1_j101.npz                      95a9f09c
#: Power-tested before the bump: one flipped hex digit in each of the five pins gives MISMATCH on that path, rc 1.
#: Delta and controls: .../ensemble-20261207/pilot-20261208/binding-delta.txt.
#: 191 -> 192, digest 64c22aeb -> 7e601e9a (2026-12-08, the same package; the director's second ruling of
#: 2026-12-08). make_lr_tables.py's output (pilot-20261208/tables/lr-members.json, 82867f79...) pins its input, the rows
#: limitation-resolver wrote for members 5-7, committed verbatim. One ADDED, nothing removed or repointed, OK:
#:   ADDED   .../ensemble-20261207/pilot-20261208/lr/lr-members.json                   e0d1f7d3
#: Power-tested before the bump: one flipped hex digit in that pin gives MISMATCH on that path, rc 1
#: (.../pilot-20261208/binding-delta.txt).
#: 192 -> 193, digest 7e601e9a -> 25cf6433 (2026-12-09, the m5-m7 re-pilot package of the director's decision (A);
#: the director accepted this handling 2026-12-09). make_repilot.py's tables/repilot-table.json carries the pilot's
#: table step and fence only, and pins where they came from (`from`: pilot-20261208/tables/pilot-members.json). Enumerated
#: before the constant moved (receipt_inventory() rows with and without repilot-lr-20261209/ on the branch): one ADDED,
#: nothing removed or repointed, OK:
#:   ADDED   .../ensemble-20261207/pilot-20261208/tables/pilot-members.json             b44f4c93
#: Power-tested before the bump: one flipped hex digit in that pin gives MISMATCH on that path, rc 1
#: (.../repilot-lr-20261209/binding-delta.txt).
#: 193 -> 194, digest 25cf6433 -> b225ea9c (2026-12-09, the final same-code pilot's member table, the director's
#: roster ruling of 2026-12-09). make_final_tables.py's repilot-lr-20261209/tables/final-members.json pins where it
#: came from (`from`: pilot-20261208/tables/lr-members.json). Enumerated before the constant moved (receipt_inventory()
#: rows with and without final-members.json on the branch): one ADDED, nothing removed or repointed, OK:
#:   ADDED   .../ensemble-20261207/pilot-20261208/tables/lr-members.json                82867f79
#: Power-tested at the bump: one flipped hex digit in that pin gives MISMATCH on that path, rc 1
#: (.../repilot-lr-20261209/binding-delta-final.txt).
#: 194 -> 205, digest b225ea9c -> af10353b (2026-12-09, the ENSEMBLE §8 lateral re-dump package; its delta ACCEPTED by the
#: director 2026-12-09 as 192 -> 203, re-counted on main's 194 when it merged second, as the director ruled). Its table
#: (.../ensemble-20261207/lateral-redump-20261209/tables/latredump.json, make_latredump_tables.py's output) pins the
#: frozen roster and the ten committed lateral references the re-unfolds must reproduce (C-BIND). The fence row it
#: also pins is already inventoried (the pilot's). Enumerated with and without that table (receipt_inventory()):
#: 11 ADDED, nothing removed or repointed, all OK:
#:   ADDED   .../release-finegrid-20261207/RELEASE-MANIFEST.tsv                              c4b08f33
#:   ADDED   .../s1/readout/s1_assembly/lat_{BeamAngleX,BeamAngleY,MuonResolution,Muon_Energy_MINERvA,Muon_Energy_MINOS}_{0,1}_b-_j-.npz
#:           2e9613f9 a0045ee1 5d6cc270 90e212a3 960c807c ad166a54 31f12699 6ce24a9d 6c7587e0 c255b855
#: Its dumper pin is at the producer commit, so it carries `revision` and is routed to the revision-pinned set
#: (test_hash_bindings.py REVIEWED_REVISION_PINNED). Power-tested before the bump: one flipped hex digit in each of the
#: twelve tracked pins gives MISMATCH on that path, rc 1. Delta and controls: .../lateral-redump-20261209/binding-delta.txt.
#: 205 -> 378, digest af10353b -> 1dc0ad7b (2026-12-10, the ENSEMBLE §7 item 1 (A) array package, class universes;
#: PENDING the director's ruling at its PR:head). Its table (.../ensemble-20261207/arrays-a-20261210/tables/
#: arrays-a-universes.json, make_arrays_a_tables.py's output) pins the frozen roster, the fence and the 175 committed
#: universe references the members must reproduce (C-BIND); its plan.json pins pilot-c's submit verdict, the TL basis.
#: Enumerated with and without the package's JSON (receipt_inventory(), arrays-a-20261210/binding_delta.py): 173 ADDED
#: (172 references .../s1/readout/s1_assembly/S1_<universe>.npz, 3 already inventoried by the pilot; and
#: .../pilot-c-run-20261209/submit-verdict-20261210.txt 59a2479f), nothing removed or repointed, all OK.
#: Power-tested before the bump: every 64-hex pin in the package flipped in memory gives MISMATCH on each of its 178
#: tracked paths and on nothing else, rc 1 (binding_power.py). Delta and controls: .../arrays-a-20261210/binding-delta.txt.
#: 378 -> 383, digest 1dc0ad7b -> 29965727 (2026-12-10, the fix study step (iv) T0 fix after job 62963719, merged
#: after #2008; first measured alone as 205 -> 210, af10353b -> 870a29e5, ACCEPTED by the director 2026-12-10T21:49:35Z;
#: the union is the director's instruction at the #2008 merge). Its ratio-relocation.json maps the generator F nulls' fine ratios to cov2d's staged
#: copies, holding each F-null hypothesis file at its pin and the map to cov2d's stage receipt. Enumerated with and
#: without that file (receipt_inventory()): 5 ADDED, nothing removed or repointed, all OK:
#:   ADDED   .../step4/t0-run/stage-nullsF-20261210/run-20261210T210614Z/s.out              181fbe54
#:   ADDED   .../s5p/ratios/nullsF/null-{genie_cv,genie_mec,gibuu_cv,nuwro_cv}-F.json   8c37f545 9033c952 0080495c 9297a698
#: Power-tested before the bump: one flipped hex digit in each of the five pins gives MISMATCH on that path, rc 1.
#: Delta and controls: .../fix-study-20261209/step4/t0-fix/binding-delta.txt and binding-delta-union.txt.
#: 383 -> 463, digest 29965727 -> b4c8f1ca (2026-12-11, the (A) array package's widening to class seeds; PENDING the
#: director's ruling at its PR:head). Its table (.../ensemble-20261207/arrays-a-20261210/tables/arrays-a-seeds.json,
#: make_arrays_a_tables.py --class seeds) pins the frozen roster and the fence (both already inventoried) and the 80
#: committed C_seed references the members must reproduce (C-BIND). Enumerated with and without the package's JSON
#: (receipt_inventory(), arrays-a-20261210/binding_delta.py): against main's constant, 80 ADDED, nothing removed or
#: repointed, all OK:
#:   ADDED   .../s1/readout/s1_assembly/S1seed{45,48,51,54}_b{1..20}_j{101..120}.npz (one j per b: b + 100)
#: Power-tested before the bump: every 64-hex pin in the package flipped in memory gives MISMATCH on each of its 258
#: tracked paths (178 universes + 80 seeds) and on nothing else, rc 1 (binding_power.py). Delta and controls:
#: .../arrays-a-20261210/binding-delta.txt (its seeds section, appended).
#: 463 -> 464, digest b4c8f1ca -> 0077cba6 (2026-12-11, the model spread (B) package; APPROVED by director-bailey
#: 2026-12-11, count taken from merged main after #2084). Enumerated with and without the package's JSON
#: (receipt_inventory(), arrays-a-20261210/binding_delta.py): 1 ADDED, the class table's `from` pin
#: .../repilot-lr-20261209/tables/final-members.json 1bcae8ad; nothing removed or repointed, all OK. Power-tested on the
#: merged tree (binding_power.py): every 64-hex pin in the package flipped in memory gives MISMATCH on each of its 3
#: tracked paths and on nothing else, rc 1. Delta and controls: .../ensemble-20261207/model-spread-b-20261211/binding-delta.txt.
#: 464 -> 467, digest 0077cba6 -> b2d5a1e2 (2026-12-12, the (A) array package's DEF 139 production mode, class
#: universes139; PENDING the director's ruling at its PR:head; first written as 463 -> 466 (cc5210a7) on main before
#: the model spread (B) bump, re-derived on the merged tree). Its table (.../arrays-a-20261210/tables/
#: arrays-a-universes139.json, make_arrays_a_tables.py --class universes139) pins the frozen ensemble-roster/1, the
#: anchor roster, the DEF 139 input manifest and the fence (already inventoried). The merged inventory less these 3 rows
#: is exactly main's 464 (digest 0077cba6): 3 ADDED, nothing removed or repointed, all OK:
#:   ADDED   .../arrays-a-20261210/tables/rosters/universes-139.tsv                         095dd813
#:   ADDED   .../arrays-a-20261210/tables/rosters/anchors-139.tsv                           a293b146
#:   ADDED   .../ensemble-20261207/inputs-139-20261211/inputs-139.json                      527d9cd2
#: Power-tested (binding_power.py): every 64-hex pin in the package flipped in memory gives MISMATCH on each of its
#: tracked paths and on nothing else, rc 1. Delta and controls: .../arrays-a-20261210/binding-delta.txt (its
#: universes139 section and the merge note under it).
#: 467 -> 470, digest b2d5a1e2 -> 378516f6 (2026-12-12, the order 3 binding's inputs.json; PENDING the director's ruling
#: at its PR:head; first written as 464 -> 467 (636b2f79d) before universes139 (#2097) took 464 -> 467, re-derived on the
#: merged tree). The job reads only staged copies; inputs.json names each input's digest and the records it came from.
#: Enumerated with and without the package's JSON (receipt_inventory(), arrays-a-20261210/binding_delta.py): 3 ADDED,
#: nothing removed or repointed, all OK:
#:   ADDED   3d-unfolding/genie/setup_nuwro.sh 15007d6f; .../s5p/gen5d/gen5d-build.json 0652b2bc;
#:           .../eavail139/scoping-order3/hpss/receipts/hpss-20261206d/hpss-stdout.txt c92af40d
#: Power-tested (binding_power.py): every 64-hex pin in the package flipped in memory gives MISMATCH on each of its 5
#: tracked paths and on nothing else, rc 1. Delta and controls: .../eavail139/binding-order3/binding-delta.txt.
#: 470 -> 474, digest 378516f6 -> ca8e69ea (2026-12-12, ens-build: the LL5D re-pin's plan.json binds what RS5 needs;
#: PENDING the director's ruling at its PR:head). Enumerated with and without ll5d-launch-20261209's JSON
#: (arrays-a-20261210/binding_delta.py): 4 ADDED, nothing removed or repointed, all OK:
#:   ADDED   DECISION-20261210-director-ll5d-a3-a2-launch-conditions.md 0e200e03 (a3_binding);
#:           .../ll5d-repin-fixed-20261212/plan-basis-validation.md 0179b53f (sets.validation.basis);
#:           .../ll5d-repin-fixed-20261212/rs4-records/main-pilot-run.rec d9e2a25d, c-repeat.rec 7b272f7d (ll5d_pilot_part)
#: Power-tested (binding_power.py): every 64-hex pin in the package flipped in memory gives MISMATCH on each of its 4
#: tracked paths and on nothing else, rc 1. Delta and controls: .../ll5d-repin-fixed-20261212/binding-delta.txt.
#: 474 -> 474, digest ca8e69ea -> 69fdbb33 (2026-12-12, ens-build: the read ll5d-repin-r1's fixes add plan.json's
#: check_concurrency, so plan-basis-validation.md gains its basis row; PENDING the director's ruling at its PR:head).
#: Enumerated with and without ll5d-launch-20261209's JSON (arrays-a-20261210/binding_delta.py): against 470 without,
#: the same 4 ADDED, all OK; against the constant, one REPOINTED: plan-basis-validation.md 0179b53f -> b6a70219.
#: Power-tested (binding_power.py): MISMATCH on each of its 4 tracked paths and on nothing else, rc 1. Delta and
#: controls: .../ll5d-repin-fixed-20261212/binding-delta.txt (its second section).
#: (on the arrays-a branch, against main's 470) 470 -> 471, digest 378516f6 -> cdc99f56 (2026-12-12, the (A) array package's seeds as KI-113 fix validations, the
#: director's ruling (5); PENDING the director's ruling at its PR:head). The regenerated seeds table
#: (.../arrays-a-20261210/tables/arrays-a-seeds.json) pins the committed fix record its members run on. The inventory
#: less this row is exactly main's 470 (digest 378516f6): 1 ADDED, nothing removed or repointed, all OK:
#:   ADDED   .../arrays-a-20261210/fix-files-ki113.json 47e312ba
#: Power-tested (binding_power.py): every 64-hex pin in the package flipped in memory gives MISMATCH on each of its
#: 262 tracked paths (261 before) and on nothing else, rc 1. Delta and controls: .../arrays-a-20261210/binding-delta.txt
#: (its seeds-fixval section).
#: 474 -> 474, digest 69fdbb33 -> bab81e50 (2026-12-12, ens-build: the director's set-new scope ruling adds plan.json's
#: repeat_time_limit, so plan-basis-validation.md gains its row). Against 470 without, the same 4 ADDED, all OK;
#: against the constant, one REPOINTED: plan-basis-validation.md b6a70219 -> f3843916. Power-tested: MISMATCH on each
#: of its 4 tracked paths and on nothing else, rc 1 (binding-delta.txt, its third section).
#: 474 -> 474, digest bab81e50 -> 13a1ca30 (2026-12-12, ens-build: route cbind's check is cbind-check, and the
#: director's ruling records the m3246_g balance from cov2d's status pass in the plan basis). Against 470 without, the
#: same 4 ADDED, all OK; against the constant, one REPOINTED: plan-basis-validation.md f3843916 -> bf437d79.
#: Power-tested: MISMATCH on each of its 4 tracked paths and on nothing else, rc 1 (binding-delta.txt, its fourth
#: section).
#: 474 -> 475, digest 13a1ca30 -> 38c531f2 (2026-12-12, ens-build: the director's ruling (B) takes ens_ll5d_cbind.py
#: out of CODE_FILES and binds its allowed digests in plan.json's cbind_allow, each row with its committed read).
#: Against 470 without, 5 ADDED, all OK: the 4 above plus .../fixval-20261212/reads/cbind-read-2-delta/dispositions.txt
#: e13b65aa (cbind_allow[0].read). Power-tested: MISMATCH on each of its 5 tracked paths and on nothing else, rc 1
#: (binding-delta.txt, its fifth section).
#: 475 -> 476, digest 38c531f2 -> e25c140b (2026-12-13, ens-build: the director's FOLD puts #2140's ens_ll5d_cbind.py
#: digest 4b5dc7a6 into plan.json's cbind_allow, with its read). Against 470 without, 6 ADDED, all OK: the 5 above plus
#: .../fixval-20261212/reads/cbind-control-read-1/dispositions.txt 2a4d3683 (cbind_allow[1].read). Power-tested:
#: MISMATCH on each of its 6 tracked paths and on nothing else, rc 1 (binding-delta.txt, its sixth section).
#: 476 -> 477, digest e25c140b -> ec238ee1 (2026-12-13, merging main 0f3aa74f into arrays-a): the merged inventory less
#: the arrays-a row is exactly main's 476 (digest e25c140b); 1 ADDED (fix-files-ki113.json 47e312ba), nothing removed
#: or repointed.
#: (superseded below) 475 -> 477, digest 1d37cc87 -> 90150b4d (2026-12-12, ibu-chi: the arrays-a cresp135 table, C_resp's DEF 135
#: validation, stacked on the arrays-a fixval branch). The table pins 4 paths; 2 were already bound (the fence and
#: RELEASE-MANIFEST.tsv), 2 are ADDED, nothing removed or repointed:
#:   ADDED   phase1/mp1/s1-receipts/verify/mp1s1_zero_b-_j-.npz f1d5178a (the member's C-BIND reference)
#:   ADDED   .../tapestage-20261212/receipts/fetch-20261212T042344Z/s.out b34842b7 (the staged dumps' receipt)
#: 477 -> 479, digest ec238ee1 -> a25709ca (2026-12-13, ibu-chi: merging the arrays-a fixval tip 4db977fc into the
#: cresp135 branch): the merged inventory less the 2 cresp135 rows above is exactly the fixval tip's 477 (digest
#: ec238ee1); nothing removed or repointed.
#: (superseded below) 477 -> 493, digest ec238ee1 -> b2fa852e (2026-12-13, eav139: the F0 rows 1-4 gates package's member table,
#: f0-20261213/gates/tables/f0-members.json, records each source it is generated from and each repo read by sha256).
#: Against 477 without, 16 ADDED, all OK, nothing removed or repointed: the task tables (cand-assess, tasks-0c,
#: pv-ladder tasks/config/prep-SHA256SUMS, s3r-f4, s3r-f4b, s3v-f4), the stage tables (f0-references, f0-read-set,
#: f0-inplace), SHA256SUMS.f0b, prot.txt, the threads evidence w_truth_meta.json, and the reads
#: eavail-ratio-gibuu-over-genie-fluxfix.json and null-mnvtune_v1-J.json. Power-tested: MISMATCH on each of the 23
#: tracked paths the package pins and on nothing else, rc 1 (f0-20261213/gates/binding-delta.txt).
#: 479 -> 495, digest a25709ca -> 74dfe4ac (2026-12-13, eav139: merging main into the F0 gates branch): the merged
#: inventory less the F0 gates' 16 rows above is exactly main's 479 (digest a25709ca); nothing removed or repointed.
#: 495 -> 497, digest 74dfe4ac -> 62c91d56 (2026-12-14, ens-build: the RS5 binding; plan.json's validation_pass names
#: RS5's class verdict ll5d-launch-run-20261213/class-verdict.json 646450be, and the verdict names its committed fetch
#: fetch-20261213T203715Z/s.out 74acedc3). The inventory less those 2 rows is exactly main's 495 (digest 74dfe4ac);
#: nothing removed or repointed. Power-tested: MISMATCH on each tracked path each dir pins (7 and 1) and on nothing else,
#: rc 1 (ll5d-repin-fixed-20261212/binding-delta.txt, its seventh section).
#: 497 -> 499, digest 62c91d56 -> 6503cd43 (2026-12-14, ens-build: the LL5D plan-fields PR; plan.json binds
#: sets.rerun.basis ll5d-launch-run-20261213/plan-basis-rerun.md 6bac06ea and sets.new.basis plan-basis-new.md
#: 675afa35). The inventory less those 2 rows is exactly main's 497 (digest 62c91d56); nothing removed or repointed.
#: Power-tested: MISMATCH on each of the 9 tracked paths the package pins and on nothing else, rc 1
#: (ll5d-repin-fixed-20261212/binding-delta.txt, its eighth section).
#: 499 -> 508, digest 6503cd43 -> bcbc77ec (2026-12-14, ibu-chi: arrays-a class cresp139, C_resp's DEF 139 array;
#: re-measured at the merge of main b5fe55b1). Against main's 499, 9 ADDED, all OK, nothing removed or repointed, each
#: bound by tables/arrays-a-cresp139.json (lane 5's also by plan.json, the class's TL basis): the class's DEF 139 roster
#: tables/rosters/cresp-139.tsv, the U-B fetch's npz.manifest.txt and its 7 lanes' out/lane<N>/out/steps.json.
#: 508 -> 509, digest bcbc77ec -> 931fde3b (2026-12-15, ibu-chi: laterals139 stage 1). Against main's 508, 1 ADDED, OK,
#: nothing removed or repointed: laterals139-rebind-20261215/tables/rebind139.json binds binding-u1's
#: eavail139_bkg_rebind.py at 2398410e (the blob U-B executed). The inventory less the rows that table sources is
#: exactly main's 508 (digest bcbc77ec); its other tracked pair (the fence f92d034d) was already a row.
#: 509 -> 510, digest 931fde3b -> e2a430d0 (2026-12-16, ibu-chi: the laterals139/periods139 classes). Against main's
#: 509, 1 ADDED, OK, nothing removed or repointed: arrays-a-20261210/plan.json's laterals139 basis binds §8 run 3's
#: committed fetch lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out at daa66887 (its main-run.json holds the
#: 10 lateral step times the class's time limits come from). periods139's basis is pilot-c's verdict, already a row.
#: 510 -> 513, digest e2a430d0 -> fa787a8d (2026-12-17, ibu-chi: the laterals139 landing). Against main's 510, 3 ADDED,
#: all OK, nothing removed or repointed, each bound by the new tables/arrays-a-laterals139.json: its DEF 139 roster
#: tables/rosters/laterals-139.tsv 33ecb0d8, its input manifest inputs-139-rebind.json 13d9e603 (built from stage 1's
#: committed fetch e4fff987), and the rebind table laterals139-rebind-20261215/tables/rebind139.json e5b6dce5. The
#: inventory less the rows the 12 added files source is exactly main's 510 (digest e2a430d0). Power-tested: MISMATCH on
#: each of the 278 tracked paths the package pins and on nothing else, rc 1 (arrays-a-20261210/binding-delta.txt,
#: its laterals139 section).
#: 513 -> 516, digest fa787a8d -> 6543654c (2026-12-17, limitation-resolver: the 2k config-139.json). Against main's
#: 513, 3 ADDED, all OK, nothing removed or repointed, each a source the config generator records:
#: refree-leg-20261210/rosters/anchor-139.tsv b8c2a75d, binding-u1 fetch-ua npz.manifest.txt b4c08b1e, and order 3's
#: rev-11 receipt fetch-r11-20261217T182447Z/out/order3-receipt.json.txt 51bd9dcd. The inventory without binding-2k's
#: JSON is exactly main's 513 (digest fa787a8d). Power-tested: MISMATCH on each of the 5 tracked paths the package
#: pins and on nothing else, rc 1 (binding-2k/binding-delta.txt).
#: 516 -> 519, digest 6543654c -> aa79986e (2026-12-18, ens-build: the LL5D set-new binding). plan.json's
#: rerun_class_pass names the rerun's class verdict ll5d-launch-run-20261217/class-verdict.json a2bfeb1f, the verdict
#: names its two committed fetches (fetch-20261216T034144Z/s.out eab1bbf0, its --supplement
#: fetch-20261217T182611Z/s.out a6a5d9a9), and sets.new.basis plan-basis-new.md is REPOINTED 675afa35 -> ae837eaf
#: (its "Measured 2026-12-17" section). Against main's 516, 3 ADDED, all OK, 1 REPOINTED, nothing removed. The
#: inventory less the 3 added rows, with plan-basis-new.md at 675afa35, is exactly main's 516 (digest 6543654c).
#: Power-tested: MISMATCH on each tracked path each dir pins (10 and 2) and on nothing else, rc 1
#: (ll5d-repin-fixed-20261212/binding-delta.txt, its ninth section).
#: 519 -> 523, digest aa79986e -> daa76da8 (2026-12-18, ibu-chi: the periods139 landing, merged over ens-build's 519).
#: Against main's 519, 4 ADDED, all OK, nothing removed or repointed, each bound by the new
#: tables/arrays-a-periods139.json: its rosters tables/rosters/periods-139.tsv 77e037c9 and periods-anchor-139.tsv
#: 9b7f4e9e, its validation (P's committed p-only
#: fetch final-members-20261210/p-only-run/fetch-20261217T235701Z/s.out 150bdd41), and U-B lane 0's steps.json
#: a2122326 (the anchor's). The inventory less the rows the 37 added files source is exactly main's 519 (digest
#: aa79986e). Power-tested: MISMATCH on each of the 282 tracked paths the package pins and on nothing else, rc 1
#: (arrays-a-20261210/binding-delta.txt, its periods139 section).
#: 523 -> 524, digest daa76da8 -> 0bc7adac (2026-12-18, note-exec: Q13, the Fig. 8 ratio panel; re-measured at the
#: merge of main 164f8fb4, superseding Q13's earlier measurements 516 -> 517 / d0e8e836 on main e32cf894 and
#: 519 -> 520 / 50ab2134 on main ca2a3e1d). Against main's 523, 1 ADDED, OK, nothing removed or repointed:
#: note-q13-fig8-20261216/fig8_ratio_data.json binds its input re1/run2/f/new/f_redraw3d.log at d6a6fafb (check_sec4's
#: Q2_LOG_SHA; the producer refuses any other bytes). No other receipt sources that row. The inventory less that
#: receipt's pairs is exactly main's 523 (digest daa76da8).
#: 524 -> 525, digest 0bc7adac -> 6cb288f2 (2026-12-18, eav139: F0 step-4 PARAMS, DIR-RULING-F0-FETCH-REGEX-1218).
#: Against main's 524, 1 ADDED, OK, nothing removed or repointed: f0-20261213/step4-20261218/params.json
#: (f0-step4-params/2) binds its smoke_verdict packsmoke-verdict.json at 5d9ab19d (f0_gates.load_params refuses any
#: other bytes). The inventory without step4-20261218/ is exactly main's 524 (digest 0bc7adac). Power-tested: MISMATCH
#: on the one tracked path the dir pins and on nothing else, rc 1 (step4-20261218/binding-delta.txt).
#: 525 -> 527, digest 6cb288f2 -> 24cfb4a5 (2026-12-19, ibu-chi: the seeds139 landing, DIR-GO "the build_seeds139 table
#: PR (M'')"). Against main's 525, 2 ADDED, OK, nothing removed or repointed, both bound by the new
#: tables/arrays-a-seeds139.json: its roster tables/rosters/seeds-139.tsv (ba62ffbb) and its validation, the committed
#: read-only re-fetch of the seeds135 production PW, arrays-a-run-20261211/fetch-20261219T185937Z/s.out (e669a308).
#: The inventory without the 82 files the landing adds is exactly main's 525 (digest 6cb288f2)
#: (arrays-a-20261210/binding-delta.txt, its seeds139 section).
#: 527 -> 528, digest 24cfb4a5 -> ec982226 (2026-12-20, limitation-resolver: MS139 PR 2, DIR-RULING-MS135-E08-CLEAR-1220).
#: Against main's 527, 1 ADDED, OK, nothing removed or repointed: the 139 class table's `from` pin,
#: model-spread-b-20261211/tables/model-spread.json (1f44bad2). Power-tested rc 1, 3/3 pinned, 0 missed
#: (model-spread-139-20261218/binding-delta.txt).
#: 528 -> 529, digest ec982226 -> ac32edb8 (2026-12-21, note-exec: KI-113 item (4), KI113-GUARDS-1221 guard 1).
#: Against main's 528, 1 ADDED, OK, nothing removed or repointed: setA-completeness-20261212/rebuild/out-20261221/
#: reissue-prepared/REISSUE.json (item4_reissue.py's own output) binds the shipped release
#: docs/analysis-note/release-package-20260922/covariance_eavailW.npz at 94679d6d, the file its PREPARED, NOT PUBLISHED
#: candidate replaces. Meant: a change to the release file surfaces here. Power-tested (out-20261221/binding-delta.txt).
#: 529 -> 531, digest ac32edb8 -> d30c3bfe (2026-12-22, ibu-chi: the setA139 landing, SETA-ACCEPT-1222). Against main's
#: 529, 2 ADDED, OK, nothing removed or repointed, both bound by the new tables/arrays-a-setA139.json: its roster
#: tables/rosters/setA-139.tsv (93f799d3) and its validation, the setA fix validation's production fetch
#: arrays-a-run-20261211/fetch-20261222T052153Z/s.out (b63e5b2b). The inventory without the 52 files the landing adds is
#: exactly main's 529 (digest ac32edb8). Power-tested: MISMATCH on each when its pin is flipped, rc 1
#: (arrays-a-20261210/binding-delta.txt, its setA139 section).
#: 531 -> 538, digest d30c3bfe -> 73c25907 (2026-12-22, limitation-resolver: two label findings redone at DEF 139;
#: re-measured at the merge of main 0801f47e, superseding this change's earlier measurement 529 -> 536 / 13527eee).
#: Against main's 531, 7 ADDED, all OK, nothing removed or repointed, all bound by the new gencmpH139-20261222/readout/
#: recheck139.json: the four committed 135 arrays and the two 135 records its controls reproduce, and s5c/contract.json
#: (the cell list). The inventory without that folder is exactly main's 531 (digest d30c3bfe). Power-tested: MISMATCH on
#: each of the 7 and on nothing else, rc 1 (gencmpH139-20261222/readout/binding-delta.txt).
#: 538 -> 539, digest 73c25907 -> 2315bb17 (2026-12-22, ibu-chi: class periodsfix, PERIODFIX-WRAPPER-1222; re-measured
#: at the merge of main 732d6871, superseding this change's earlier 531 -> 532 / 2931ee0f). Against main's 538, 1 ADDED,
#: OK, nothing removed or repointed: the new tables/arrays-a-periodsfix.json binds the staging receipt
#: p139fix-stage-20261222/receipts/stage-20261222T060818Z/s.out.txt at 3591e889, which gives its reference's and inputs'
#: staged digests. The inventory without the files the class adds is exactly main's 538 (digest 73c25907). Power-tested:
#: that pin flipped gives MISMATCH on that path, rc 1 (arrays-a-20261210/binding-delta.txt, last section).
#: 539 -> 543, digest 2315bb17 -> af381536 (2026-12-22, ibu-chi: the tables of setA139b2, b3 and b4; re-measured at the
#: merge of #2581, superseding this change's earlier 538 -> 542 / dae87b4e). Against #2581's 539, 4 ADDED, all OK, nothing
#: removed or repointed: the three frozen rosters tables/rosters/setA-139-b2.tsv (f08c1a38), -b3.tsv (2200ed5c),
#: -b4.tsv (e4994f14) and tables/setA-139-argv-template.json (1ced96c4). The inventory without the 3 tables is exactly
#: 539 (digest 2315bb17). Power-tested: MISMATCH on each of the 4 when its pin is flipped, rc 1
#: (arrays-a-20261210/binding-delta.txt, last section).
#: 543 -> 544, digest af381536 -> 04b1f64e (2026-12-22, infra-247: the v2 chain's base profile; re-measured at the merge of
#: main 9a61ac61, after #2581 and #2611). 1 ADDED, OK, nothing removed or repointed, bound by the new
#: nd-unfolding/profiles/v1.json, which holds v1's own pins: fd/receipts-ref-g1/a1-read/readout.json (4db170d3).
#: The inventory without that folder is exactly main's 543 (digest af381536). Power-tested: MISMATCH when its pin is
#: flipped, rc 1 (state/v2-chain-repoint-20261222/binding-delta.txt).
#: 544 -> 545, digest 04b1f64e -> 3aebe0d2 (2026-12-22, ibu-chi: periods139r's table; re-measured at the merge of main
#: 10544e1d, after #2595 and #2637). 1 ADDED, OK, nothing removed or repointed: the new tables/arrays-a-periods139r.json binds
#: periodsfix's production fetch, arrays-a-run-20261211/periodsfix-fetch-20261222T135445Z/s.out, at 2766306f. The inventory
#: without the table is exactly main's 544 (digest 04b1f64e). Power-tested: that pin flipped gives MISMATCH on that path, rc 1
#: (arrays-a-20261210/binding-delta.txt, last section).
#: 545 -> 549, digest 3aebe0d2 -> 44c5c915 (2026-12-22, eav139: the run periods' class join). 4 ADDED, all OK, nothing
#: removed or repointed, bound by the new arrays-a-run-20261211/class-join-139-20261222/periods-join-spec.json: the two
#: parts' reports (7f1c760e, 26b3ea57) and their part files parts/periods139.json (fa82ebdc) and periods139r.json (a7dc677c).
#: The inventory without that folder is exactly main's 545 (digest 3aebe0d2). Power-tested: MISMATCH on each of the 4 when
#: its pin is flipped, rc 1 (that folder's binding-delta.txt).
#: 549 -> 553, digest 44c5c915 -> 50b92308 (2026-12-23, eav139: set A's class join). 4 ADDED, all OK, nothing removed or
#: repointed, bound by the new arrays-a-run-20261211/class-join-139-20261222/setA-join-spec.json: the four batches' reports
#: (6deefcfa, 55b824f7, abdb2977, 130b6fc4). Its four rosters were bound before. The inventory without that spec is exactly
#: main's 549 (digest 44c5c915). Power-tested: MISMATCH on each of the 4 when its pin is flipped, rc 1 (that folder's
#: binding-delta.txt, last section).
#: 553 -> 557, digest 50b92308 -> d0f49c85 (2026-12-23, infra-247: version 2's run, #2738). 4 ADDED, all OK, nothing removed or
#: repointed: the three generator comparisons fd/gencmp/readout/ch.json (d18752ea), defs.json (80d5c5ed) and native.json
#: (e08833f8) of v2-5d-20261222/, which the last step's own readouts bind, and v2-profile-20261222/product_notes.json
#: (fa2437c2), which nd-unfolding/profiles/v2.json binds. The inventory without the run's 262 files is exactly main's 553
#: (digest 50b92308). Power-tested: MISMATCH on each of the 4 when its pin is flipped, rc 1
#: (state/v2-5d-20261222/binding-delta.txt).
#: 557 -> 561, digest d0f49c85 -> b8768274 (2026-12-23, coverage-139: LL5D-139's input files and pins). 4 ADDED, all OK, nothing
#: removed or repointed: inputs139.json (db28d2ea), manifest139.txt (2004a72b) and weights139.json (bf6942bf) of
#: ll5d139-launch-20261223/inputs/, which nd-unfolding/ensemble/ll5d139/world139.json binds, and cmodel139-20261222's shift vectors
#: (473206c8), which pins139.json beside it binds. The inventory without the branch's four JSON files is exactly main's 557
#: (digest d0f49c85). Power-tested: MISMATCH on each of the 4 when its pin is flipped, rc 1 (that folder's binding-delta.txt).
#: 561 -> 561, digest b8768274 -> 751dd979 (2026-12-23, coverage-139: LL5D-139's two clip files). 1 REPOINTED, OK, nothing added or
#: removed: inputs139.json of ll5d139-launch-20261223/inputs/ (db28d2ea -> 951fe3f2), which world139.json binds: it has two new
#: entries. With the old value in that row the inventory is exactly main's (digest b8768274). Power-tested: MISMATCH on it when its
#: pin is flipped, rc 1 (that folder's binding-delta.txt, last section).
#: 561 -> 562, digest 751dd979 -> 9d2bf1f6 (2026-12-24, bias-plan: the uncertainties for step 1 of the larger-tree test). 1 ADDED, OK,
#: nothing removed or repointed: version 2's projection.json (e673fd94), which nd-unfolding/larger_trees/spectra_sigma.json names as
#: its source. The inventory without that file is exactly main's 561 (digest 751dd979). Power-tested: MISMATCH on it when its pin is
#: flipped, rc 1.
#: 562 -> 564, digest 9d2bf1f6 -> ac692488 (2026-12-24, review: the run list of the comparison with and without W, #2829). 2 ADDED, both
#: OK, nothing removed or repointed: cells/L-5D-PV.json (d1486ea4) and w-study-20261223/sigma-stat-J109.json (65ffeaa0), which
#: nd-unfolding/pv-ladder/w_study_runs.json binds as inputs. The inventory without that file is exactly main's 562 (digest 9d2bf1f6).
#: Power-tested: MISMATCH on each of the 2 when its pin is flipped, rc 1.
#: 564 -> 569, digest ac692488 -> ec2ad48d (2026-12-24, ibu-chi: REF-G1-139's code). 5 ADDED, all OK, nothing removed or repointed,
#: bound by the new nd-unfolding/ref_g1_139/config.json: the declaration (bcad6b52; config-replay135.json binds it too), the listing
#: listing-139.json (56db62c8), and three class verdicts: the central value's (ab499e1a), set A's (fbcb7349) and the
#: universes' (cdf1f1b3). The inventory without that folder and the listing is exactly main's 564 (digest ac692488).
#: Power-tested: MISMATCH on each of the 5 when its pin is flipped, rc 1
#: (state/v2-20261130/ref-g1-139-20261222/code/binding-delta.txt).
#: 569 -> 570, digest ec2ad48d -> a325fab1 (2026-12-24, note-exec: the joint test's matrix V at 139.57 MeV). 1 ADDED, OK, nothing
#: removed or repointed: the cell list inputs/cells139.json (24dc3b4c), which the new joint139-20261223/frozen/pilot-design.json names.
#: The inventory without that file is exactly main's 569 (digest ec2ad48d). Power-tested: MISMATCH on it when its pin is flipped, rc 1.
#: 570 -> 572, digest a325fab1 -> d0d03be4 (2026-12-25, tier3-design: a reading of the closure study at 139.57 MeV). 2 ADDED,
#: both OK, nothing removed or repointed: version 2's cpl_block.npz (49d031a7) and vf_block.npz (c3261d16), which the new
#: closure139-20261222/prior-tilt-result-20261224/result.json names as inputs. The inventory without that file is exactly main's
#: 570 (digest a325fab1). Power-tested: MISMATCH on each of the 2 when its pin is flipped, rc 1.
#: 572 -> 577, digest d0d03be4 -> 3f338de5 (2026-12-25, note-exec: the design of the joint test at 139.57 MeV). 5 ADDED, all OK,
#: nothing removed or repointed: shifts-genie_cv.npz (0ee74bfe), shifts-genie_mec.npz (87a11593), shifts-gibuu_cv.npz (3f326a54),
#: shifts-mnvtune_v1.npz (37970928), shifts-nuwro_cv.npz (af2c8dc4). The inventory without the new files is exactly the one before
#: (digest d0d03be4). Power-tested: MISMATCH on each of them when its pin is changed, rc 1.
#: 577 -> 578, digest 3f338de5 -> ef210a9e (2026-12-25, tier3-design: a reading of the closure study at 139.57 MeV). 1 ADDED,
#: OK, nothing removed or repointed: the list half-80.sha256 (33a2954b), which the new
#: closure139-20261222/generators-result-20261225/result.json names as an input. The inventory without that file is
#: exactly main's 577 (digest 3f338de5). Power-tested: MISMATCH when its pin is flipped, rc 1.
#: 578 -> 581, digest ef210a9e -> 791ea1f6 (2026-12-26, ibu-chi: the pins of REF-G1-139 after its replay). 3 ADDED, all OK,
#: nothing removed or repointed: replay/replay.json (91908ee0), and the model-spread unfoldings' class-verify.json.txt (6c9d369b)
#: and class-manifest.tsv (fd34f7ce), which nd-unfolding/ref_g1_139/config.json now names (they were null). The inventory with
#: main's config.json is exactly main's 578 (digest ef210a9e). Power-tested: MISMATCH on each of the 3 when its pin is flipped, rc 1.
#: 581 -> 584, digest 791ea1f6 -> 456e0dcd (2026-12-27, ens-build: version 2's run with the new covariance). 3 ADDED, all OK, nothing removed or
#: repointed; the list is in state/v2-5d-own-weights-20261227/binding-delta.txt. The inventory without that folder is exactly main's 581
#: (digest 791ea1f6). Power-tested: MISMATCH on each added file when its pin is flipped, rc 1.
#: 584 -> 589, digest 456e0dcd -> 4cc2fc81 (2026-12-27, ibu-chi: REF-G1-139's units with the missed events' own weights). 5 ADDED, all OK,
#: nothing removed: amendment 1 (4d999aea), the two lists of OmniFold's new runs (7be5525b, add22a0a), and their checks (89d203e2, 7311beec), which
#: nd-unfolding/ref_g1_139/config.json now names. 1 REPOINTED, the listing with the 167 new products (56db62c8 to 65e7f6b5).
#: Power-tested: MISMATCH on each of the 6 when its pin is flipped, rc 1.
#: 589 -> 593, digest 4cc2fc81 -> 86076f34 (2026-12-28, note-exec: the sources of the constants for the packed per-event weights
#: (weights-check-20261228)). 4 ADDED, all OK, nothing removed or repointed: minos_rescaled.npz (8912376e),
#: sorted_NuEConstraint_FHC_RHC_IMD.txt (e38ad7d2), fd_ct_5b_periods.json (9d468ca3), vf_block.npz (910a17fa). The inventory without
#: the new files is exactly the one before (digest 4cc2fc81). Power-tested: MISMATCH on each of them when its pin is changed, rc 1.
RECEIPT_BINDING_COUNT = 593
RECEIPT_BINDING_SHA256 = "86076f344ea3b2766505c033c74b1f2bd354f551540e0e48dbf816512a461c64"


FIELD_PIN_FILE = "docs/orchestration/state/canonical-namespace-field-pins-20260817.json"

# Minimum FIELD pins that must resolve. Same device as the two floors above and for the
# same reason: the pin file is DATA, so a truncation, a bad merge, or a regeneration that
# parsed nothing yields `pins: []`, and a loop over an empty list reports success. Zero
# pins is the state this check exists to make impossible, not a quiet pass.
#
# BELOW the current count on purpose, like RECEIPT_BINDING_FLOOR and unlike
# SHELL_PIN_FLOOR: field pins legitimately SHRINK when a receipt leaves the RECORD-FROZEN
# inventory, and an exact floor would go red on a lane doing the documented right thing,
# whose only remedy would be lowering it. 44 resolve today across 22 receipts; 30 leaves
# room for real retirements while a collector that has gone blind resolves ~0 and trips it.
FIELD_PIN_FLOOR = 30


FIELD_PIN_GENERATOR = "docs/orchestration/state/regen_canonical_namespace_field_pins.py"
# Minimum RECORD-FROZEN JSON entries the coverage parse must find. Without this, a
# reformat of that INVENTORY makes the regex match nothing, the "uncovered receipts" set
# is empty, and the coverage check reports success by seeing no receipts at all -- the
# same shape as the two collector floors above, in the guard that was added to fix that
# shape. 22 parse today; 15 leaves room for legitimate retirement.
FROZEN_JSON_FLOOR = 15


def _pin_rules(root):
    """Load the GENERATOR's rules rather than re-implementing them.

    The first version of the coverage check below re-implemented "does this receipt carry a
    namespace path" as a regex over the raw file, and immediately produced FIVE false
    positives on receipts whose only occurrence is a SENTENCE -- the prose-versus-field
    confusion this whole check exists to fix, reproduced inside it within the hour. Two
    predicates for one concept is exactly what `OI-65` (lane A's) is about; importing makes
    divergence impossible instead of merely unlikely.
    """
    path = os.path.join(root, FIELD_PIN_GENERATOR)
    spec = importlib.util.spec_from_file_location("_cnfp", path)
    if spec is None or spec.loader is None:
        return None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def check_field_pins(root):
    """Verify each declared FIELD value still reads as declared. Returns (ok, bad, missing).

    Three distinguishable failures, kept separate because they need different remedies:
      MISMATCH      the field moved -- a repoint. Do NOT regenerate the pin file to match.
      UNRESOLVED    the pointer no longer exists in the receipt (a rename or a deletion).
      NO RECEIPT    the receipt itself is gone.
    A pointer that resolves to a non-string is UNRESOLVED, not a silent skip: `if the key is
    present, check it` is the vacuous form (PB2), and absence is what this check is about.
    """
    pin_path = os.path.join(root, FIELD_PIN_FILE)
    try:
        doc = json.load(open(pin_path))
    except (OSError, json.JSONDecodeError) as e:
        return 0, [(FIELD_PIN_FILE, "", f"pin file unreadable: {e}", "")], 0
    ok, bad, missing = 0, [], 0
    for pin in doc.get("pins", []):
        rel, ptr, want = pin.get("receipt"), pin.get("pointer"), pin.get("expected")
        full = os.path.join(root, rel or "")
        if not rel or not os.path.isfile(full):
            bad.append((rel, "", "NO RECEIPT", want))
            continue
        try:
            node = json.load(open(full))
        except (OSError, json.JSONDecodeError) as e:
            bad.append((rel, "", f"receipt unreadable: {e}", want))
            continue
        cur = node
        for key in ptr or []:
            try:
                cur = cur[key]
            except (KeyError, IndexError, TypeError):
                cur = None
                break
        loc = "/".join(str(x) for x in (ptr or []))
        if not isinstance(cur, str):
            bad.append((rel, loc, "UNRESOLVED", want))
            missing += 1
        elif cur != want:
            bad.append((rel, loc, cur, want))
        else:
            ok += 1
    return ok, bad, missing


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 22), b""):
            h.update(b)
    return h.hexdigest()


# OI-127. Role-name prefixes whose UNPAIRED hash plausibly freezes repo CODE rather than a
# data product or a content digest of the receipt itself. This BOUNDS the reported subset; it
# does NOT adjudicate membership, and it is deliberately never used to guess a path. Inferring
# `loader_ -> .../fullevent_fps_dataloader.py` inside the checker would make the guard assert a
# target THE RECEIPT NEVER NAMED and then compare rigorously against the wrong file, which is
# BEN-312 exactly. If a role key is ever to be resolved, the mapping must be declared
# RECEIPT-SIDE and reviewed, never inferred here.
CODE_ROLE_PREFIXES = ("launcher_", "validator_", "script_", "engine_net_", "driver_",
                      "loader_", "preflight_", "runner_", "tool_", "generator_",
                      "module_", "reconciler_", "wrapper_", "adopter_")


def collect(obj, src, out, unpaired=None, revision_pinned=None):
    """Harvest (path, sha256) pairs from the two shapes receipts actually use.

    A PAIR THAT CARRIES A `revision` IS NOT A WORKTREE BINDING and is routed away from `out`.
    `{path, revision, sha256}` pins the digest of a file AT A GIT REVISION -- its readers
    fetch it with `git show <revision>:<path>` and never touch the working tree -- so the
    digest is a property of an immutable git object and comparing it against the checkout is
    a category error. Left in, it would report MISMATCH every time the live file legitimately
    moved on: the first record of this shape to arrive bound `VALIDATION_LEDGER.md`, which
    takes 74 commits in 60 days, so the gate would have gone red daily and for no actionable
    reason -- the OI-123 hazard, a check that cries wolf until nobody reads it.

    THIS NARROWS THE COLLECTOR, so it was measured before it was written rather than argued:
    the tree today contains ZERO pairs carrying a `revision`, and the tracked inventory is 120
    with them counted and 120 with them excluded. Existing coverage loses nothing; every past
    `ALL BINDINGS INTACT` means exactly what it meant. What changes is only what a FUTURE
    revision-pinned record does.
    (Superseded 2026-09-23: "ZERO" was true at `ab341cc4` only. `f71ad116`, a minute later, added
    12 revision-pinned pairs in the Sep-09 talk's measurement tables. Those pairs are now
    reviewed and verified at their own revision by `test_hash_bindings.py`'s
    `test_every_revision_pinned_pair_verifies_at_its_revision`.)

    They are counted and PRINTED rather than dropped, for the reason `unpaired` exists: a
    collector that quietly stops seeing a shape reports ALL BINDINGS INTACT and is indis-
    tinguishable from one that looked.

    OI-127 / BEN-322. A `<role>_sha256` whose dict carries no `<role>`/`<role>_path`/
    `<role>_file` sibling -- and a dict carrying `sha256` with no `path`/`file`/`script` --
    is BOUND TO NOTHING, and it was in NEITHER accounting cell. It never entered `pairs`, so
    it could not be counted as "unresolvable" either: that cell counts only pairs this
    function DID harvest whose path then failed to localize. A reader asking *did it account
    for everything it saw?* got a ledger that balanced while the Gate-5 implementation pins
    were invisible to it. They are now recorded in `unpaired` and PRINTED.

    Purely additive: `out` is unchanged, so `RECEIPT_BINDING_COUNT`/`_SHA256` and every past
    `ALL BINDINGS INTACT` mean exactly what they meant. This is the before/after baseline any
    later widening of this collector needs -- it is NOT that widening, and it is not a fix.
    """
    if isinstance(obj, dict):
        pinned = isinstance(obj.get("revision"), str)
        sink = out if not pinned else (revision_pinned
                                       if revision_pinned is not None else [])
        p = obj.get("path") or obj.get("file") or obj.get("script")
        s = obj.get("sha256") or obj.get("sha")
        if isinstance(s, str) and len(s) == 64:
            if isinstance(p, str):
                sink.append((p, s, src))
            elif unpaired is not None and not pinned:
                unpaired.append(("sha256" if isinstance(obj.get("sha256"), str) else "sha",
                                 src))
        for k, v in obj.items():
            if k.endswith("_sha256") and isinstance(v, str) and len(v) == 64:
                base = k[:-len("_sha256")]
                for cand in (base, base + "_path", base + "_file"):
                    if isinstance(obj.get(cand), str):
                        sink.append((obj[cand], v, src))
                        break
                else:
                    if unpaired is not None and not pinned:
                        unpaired.append((k, src))
        for v in obj.values():
            collect(v, src, out, unpaired, revision_pinned)
    elif isinstance(obj, list):
        for v in obj:
            collect(v, src, out, unpaired, revision_pinned)


# A pin is only credible where it is USED, so pairing is read off the comparison
# line rather than from the constant's name. Both hashing idioms in the tree are
# accepted, and the indirection through a temporary (`g=$(sha_of "$BIN"); [[ "$g"
# == ... ]]`) stays on one line in every current site.
_SHA_OF = re.compile(r'(?:sha_of|sha256sum)\s+"\$\{?(\w+)\}?"')
_PIN_USE = re.compile(r'\$\{?(EXPECTED_[A-Z0-9_]*_SHA)\}?')
_PIN_DEF = re.compile(r'^\s*(EXPECTED_[A-Z0-9_]*_SHA)=["\']?([0-9a-f]{64})["\']?\s*$', re.M)
# A trailing `# comment` is allowed (J12): `sbatch_p3f_pet_fullevent_evloop_array.sh:59-61`
# annotates all three validator paths that way, and anchoring on `\s*$` alone dropped them, so the
# P3F -> domain -> base validator pins were defined, used, and never walked.
_VAR_DEF = re.compile(r'^\s*(\w+)=["\']?([^"\'\s|;]+)["\']?(?:\s+#[^\n]*)?\s*$', re.M)


def _expand(value, env, depth=0):
    """Resolve ${REPO}/... style assignments against the script's own constants."""
    if depth > 5:
        return value
    out = re.sub(r'\$\{(\w+)\}|\$(\w+)',
                 lambda m: env.get(m.group(1) or m.group(2), m.group(0)), value)
    return _expand(out, env, depth + 1) if out != value else out


def collect_shell(text, src, out, unwalked=None):
    """Harvest (path, sha256, src) from `EXPECTED_*_SHA` guards in a shell script.

    `unwalked`, if given, receives `(src, NAME)` for every `EXPECTED_*_SHA` DEFINED here that no
    comparison line paired to a file. The shell floor cannot see such a pin -- both sides of its
    ratio come from this parser -- so the definition count is the independent side (J12).
    """
    pins = dict(_PIN_DEF.findall(text))
    if not pins:
        return
    paired = set()
    env = {k: v for k, v in _VAR_DEF.findall(text) if not k.startswith("EXPECTED_")}
    for line in text.splitlines():
        # Deduped, because the guards restate both operands in their failure text
        # (`[[ "$g" == "$EXPECTED_BIN_SHA" ]] || die "drift: $g != $EXPECTED_BIN_SHA"`).
        # Counting raw occurrences reads that as two pins and drops the line, which
        # silently cost the entire evloop launcher family on the first pass -- the
        # collector reported a clean 6 while walking none of them.
        files, used = set(_SHA_OF.findall(line)), set(_PIN_USE.findall(line))
        # One file against one pin is what a real comparison looks like. Anything
        # else is an echo, an argv splat, or a self-comparison of two staged
        # copies -- none of which bind a pin to a file.
        if len(files) != 1 or len(used) != 1 or not used <= set(pins):
            continue
        target = _expand(env.get(next(iter(files)), ""), env)
        if target:
            out.append((target, pins[next(iter(used))], src))
            paired.add(next(iter(used)))
    if unwalked is not None:
        unwalked.extend((src, name) for name in sorted(set(pins) - paired))


# PYTHON PINS (J14). A module-level `NAME = "<64 hex>"` is a pin only where it is COMPARED against
# the digest of a file the source names, so pairing is read off the comparison, as for shell:
#     sha256(repo / "nd-unfolding/pet/x.py") == NAME        (either side, `==` or `!=`)
#     d = sha256(repo / "nd-unfolding/pet/x.py"); ... d != NAME   (one hop, same scope)
# The hashing call is any call whose function name contains `sha`; the path is the LAST string
# literal inside its first argument, which covers `repo / "p"`, `os.path.join(ROOT, "p")`,
# `Path("p")` and a bare `"p"`. A pin compared against a runtime argument or a receipt field names
# no file here and is reported as unwalked, never guessed.
_HEX64 = re.compile(r'^[0-9a-f]{64}$')


def _py_hash_target(node):
    if not isinstance(node, ast.Call) or not node.args:
        return None
    fn = node.func
    name = fn.attr if isinstance(fn, ast.Attribute) else getattr(fn, "id", "")
    if "sha" not in name.lower():
        return None
    lits = [n.value for n in ast.walk(node.args[0])
            if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    lits = [s for s in lits if "/" in s or "." in s]
    return lits[-1] if lits else None


def collect_python(text, src, out, unwalked=None):
    """Harvest (path, sha256, src) from module-level 64-hex constants compared to a file digest."""
    try:
        tree = ast.parse(text)
    except SyntaxError:
        return
    pins = {}
    for node in tree.body:
        targets = (node.targets if isinstance(node, ast.Assign)
                   else [node.target] if isinstance(node, ast.AnnAssign) else [])
        v = getattr(node, "value", None)
        if isinstance(v, ast.Constant) and isinstance(v.value, str) and _HEX64.match(v.value):
            for t in targets:
                if isinstance(t, ast.Name):
                    pins[t.id] = v.value
    if not pins:
        return
    scopes = [tree] + [n for n in ast.walk(tree)
                       if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))]
    paired, seen = set(), set()
    for scope in scopes:
        local = {}
        for n in ast.walk(scope):
            if (isinstance(n, ast.Assign) and len(n.targets) == 1
                    and isinstance(n.targets[0], ast.Name)):
                t = _py_hash_target(n.value)
                if t:
                    local[n.targets[0].id] = t
        for n in ast.walk(scope):
            if not isinstance(n, ast.Compare) or len(n.ops) != 1 \
                    or not isinstance(n.ops[0], (ast.Eq, ast.NotEq)):
                continue
            a, b = n.left, n.comparators[0]
            for pin_side, other in ((a, b), (b, a)):
                if not (isinstance(pin_side, ast.Name) and pin_side.id in pins):
                    continue
                target = _py_hash_target(other)
                if target is None and isinstance(other, ast.Name):
                    target = local.get(other.id)
                if target and (target, pin_side.id) not in seen:
                    seen.add((target, pin_side.id))
                    out.append((target, pins[pin_side.id], src))
                    paired.add(pin_side.id)
    if unwalked is not None:
        unwalked.extend((src, name) for name in sorted(set(pins) - paired))


def localize(p, root):
    if p.startswith(PERLMUTTER_ROOT):
        p = p[len(PERLMUTTER_ROOT):]
    cand = os.path.join(root, p.lstrip("/"))
    return cand if os.path.isfile(cand) else None


def fixture_integrity(root, fixture_files):
    """OI-143a. `(count, digest, problems)` over the SELF-DECLARED fixtures.

    Held out of the production verdict is NOT unchecked. A fixture's whole job can be to carry a
    value the world contradicts -- `std_component_manifest.B1_E.json` pins a deliberately dead
    digest and `test_p4_repair.py` requires it to be REJECTED -- so asserting that its digests match
    live artifacts is exactly wrong. What CAN be asserted is that the fixture set has not changed
    under us: the file list and each file's own sha256. That catches a silent edit, which is the real
    risk once these stop entering the main verdict.
    """
    rows = []
    for rel in sorted(fixture_files):
        h = hashlib.sha256()
        try:
            with open(os.path.join(root, rel), "rb") as fh:
                for chunk in iter(lambda: fh.read(1 << 20), b""):
                    h.update(chunk)
        except OSError as e:
            return len(fixture_files), None, [f"{rel}: unreadable ({e})"]
        rows.append(f"{rel} {h.hexdigest()}")
    digest = hashlib.sha256(("\n".join(rows) + "\n").encode()).hexdigest()
    problems = []
    if len(rows) != FIXTURE_COUNT:
        problems.append(
            f"self-declared fixture count is {len(rows)}, pinned at {FIXTURE_COUNT}. A fixture "
            f"appearing or vanishing changes what the production verdict does NOT cover, so it is "
            f"a deliberate change: update FIXTURE_COUNT/FIXTURE_SET_SHA256 with the reason.")
    if FIXTURE_SET_SHA256 != "PENDING" and digest != FIXTURE_SET_SHA256:
        problems.append(
            f"self-declared fixture set digest is {digest}, pinned {FIXTURE_SET_SHA256}. One of the "
            f"held-out fixtures was EDITED. These are negative controls; an edit is how a control "
            f"stops controlling.")
    return len(rows), digest, problems


def tracked_paths(root, candidates=None):
    """Checkout-relative paths git actually tracks at `root`.

    OI-70. The inventory below claims to describe COMMITTED REPOSITORY INVENTORY, but
    `localize()` answers a question about the FILESYSTEM: it resolves any path that
    happens to exist. Those are not the same question, and the gap is not hypothetical.
    Receipts bind data products as well as code, and data products are gitignored
    (`.gitignore` carries a bare `*.npz`), so a bound artifact sitting untracked in a
    working tree silently ADDS a live binding and trips the identity check -- while the
    same commit is green in a clean checkout. Measured 2026-08-20: 320 receipt-bound
    paths are gitignored, so on Perlmutter, where those products actually exist, this
    gate was systematically red for reasons that had nothing to do with any edit.

    Restricting the INVENTORY to tracked paths makes the constant a property of the
    commit rather than of whoever's disk it ran on. It is deliberately not applied to
    verification: an untracked-but-present bound file is still hashed and still reported
    below, so this narrows what counts as inventory without reducing what gets checked.

    Fails closed. A non-repository `--root`, or any git failure, raises rather than
    returning an empty set -- an empty tracked set would silently drop every binding and
    render the inventory 0/e3b0c442..., which is precisely the quiet pass this file
    exists to make impossible.
    """
    if candidates is not None:
        return _tracked_among(root, candidates)
    # The one-argument form lists the whole index. It is kept only for the committed read scripts
    # that call it (binding_delta.py and friends under state/); it prints nothing. main() and new
    # callers pass `candidates` (D02 listing scope, 2026-12-20).
    r = subprocess.run(["git", "-C", root, "ls-files", "-z"],
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(
            f"cannot enumerate tracked files under {root!r} (git exited "
            f"{r.returncode}): {r.stderr.decode('utf-8', 'replace').strip()}. "
            "The receipt-binding inventory is defined over committed content, so it "
            "cannot be computed here; run the verifier inside the checkout.")
    names = [n for n in r.stdout.decode("utf-8", "surrogateescape").split("\0") if n]
    if not names:
        raise RuntimeError(
            f"git reports ZERO tracked files under {root!r}. Refusing to compute an "
            "inventory that would be empty by construction.")
    return set(names)


def _is_repo_relative(rel):
    """True for a normalised path inside the checkout: the only spelling `git ls-files` prints."""
    return (bool(rel) and "\n" not in rel and not rel.startswith("/") and rel != "."
            and rel != ".." and not rel.startswith("../") and os.path.normpath(rel) == rel)


def _tracked_among(root, candidates):
    """The members of `candidates` that git tracks at `root`, asked path by path, with no listing.

    D02 listing scope (director, 2026-12-20): a whole-index listing reads every tracked name,
    read-banned ones included, and the RGS hook cannot see a subprocess. `git cat-file --batch-check`
    on `:<path>` answers from the index for exactly the paths asked. A path counts as tracked when
    its index entry is a blob or a gitlink (commit), which is what `ls-files` lists. A path in any
    other spelling (absolute, `..`, not normalised) can never appear in `ls-files` output, so it is
    untracked here too and is not sent to git (git refuses a path outside the repository).

    Fails closed exactly as the listing does: a git failure raises, and so does an answer with the
    wrong number of lines. If candidates exist but none is tracked, that raises too: the inventory
    would be empty by construction."""
    asked = sorted({c for c in candidates if _is_repo_relative(c)})
    if not asked:
        return set()
    r = subprocess.run(["git", "-C", root, "cat-file", "--batch-check=%(objecttype)"],
                       input="".join(f":{c}\n" for c in asked).encode("utf-8", "surrogateescape"),
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(
            f"cannot enumerate tracked files under {root!r} (git exited "
            f"{r.returncode}): {r.stderr.decode('utf-8', 'replace').strip()}. "
            "The receipt-binding inventory is defined over committed content, so it "
            "cannot be computed here; run the verifier inside the checkout.")
    kinds = r.stdout.decode("utf-8", "surrogateescape").split("\n")[:-1]
    if len(kinds) != len(asked):
        raise RuntimeError(
            f"git answered {len(kinds)} lines for {len(asked)} tracked-path queries under "
            f"{root!r}; refusing to guess which paths are tracked.")
    found = {c for c, k in zip(asked, kinds) if k in ("blob", "commit")}
    if not found:
        raise RuntimeError(
            f"git reports ZERO of {len(asked)} candidate paths tracked under {root!r}. "
            "Refusing to compute an inventory that would be empty by construction.")
    return found


def receipt_candidates(pairs, root):
    """The checkout-relative paths `receipt_inventory` will test for tracking."""
    return {os.path.relpath(lp, root) for p, _w, _s in pairs
            for lp in [localize(p, root)] if lp is not None}


def receipt_inventory(pairs, root, tracked):
    """Return the canonical resolved receipt-binding rows and their digest.

    Only TRACKED bound paths are inventoried; see `tracked_paths` for why.
    """
    rows = sorted({(rel, want)
                   for p, want, _src in pairs
                   for lp in [localize(p, root)] if lp is not None
                   for rel in [os.path.relpath(lp, root)] if rel in tracked})
    payload = "".join(f"{rel}\t{want}\n" for rel, want in rows).encode("utf-8")
    return rows, hashlib.sha256(payload).hexdigest()


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--root", default=os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))
    ap.add_argument("--strict", action="store_true",
                    help="also fail on the known pre-existing drift")
    a = ap.parse_args()

    receipt_pairs = []
    receipt_unpaired = []
    receipt_revision_pinned = []
    fixture_pairs = []
    fixture_files = []
    for f in (glob.glob(os.path.join(a.root, "docs/**/*.json"), recursive=True)
              + glob.glob(os.path.join(a.root, "nd-unfolding/**/*.json"), recursive=True)):
        try:
            doc = json.load(open(f))
        except (json.JSONDecodeError, OSError):
            continue
        rel = os.path.relpath(f, a.root)
        # OI-143a: a SELF-DECLARED fixture's bindings do not enter the production verdict.
        if isinstance(doc, dict) and NEGATIVE_CONTROL_MARKER in doc:
            fixture_files.append(rel)
            collect(doc, rel, fixture_pairs, None)
            continue
        try:
            collect(doc, rel, receipt_pairs, receipt_unpaired, receipt_revision_pinned)
        except OSError:
            continue

    shell_pairs, shell_unwalked = [], []
    for f in (glob.glob(os.path.join(a.root, "docs/**/*.sh"), recursive=True)
              + glob.glob(os.path.join(a.root, "nd-unfolding/**/*.sh"), recursive=True)
              + glob.glob(os.path.join(a.root, "2d-unfolding/**/*.sh"), recursive=True)):
        try:
            collect_shell(open(f).read(), os.path.relpath(f, a.root), shell_pairs,
                          shell_unwalked)
        except OSError:
            continue
    py_pairs, py_unwalked = [], []
    for f in py_files(a.root):
        try:
            collect_python(open(f).read(), os.path.relpath(f, a.root), py_pairs, py_unwalked)
        except (OSError, UnicodeDecodeError):
            continue
    pairs = receipt_pairs + shell_pairs + py_pairs

    seen, ok, new_bad, known_bad, unresolved = set(), 0, [], [], 0
    receipt_resolved = 0
    for p, want, src in pairs:
        lp = localize(p, a.root)
        if lp is None:
            unresolved += 1
            continue
        rel = os.path.relpath(lp, a.root)
        # Receipts that pin the same file to the same hash are deduped as noise,
        # but a shell pin is a SEPARATE remediation site: repairing the receipt
        # leaves the launcher's constant stale, and collapsing them would hide
        # exactly that. Dedupe within a source kind, never across.
        # ...and never across shell SITES either: two launchers pinning the same
        # runner are two constants to edit, so collapsing them hides half the
        # remediation. Receipts still dedupe, where repeats are genuinely noise.
        code_site = src.endswith((".sh", ".py"))
        key = (rel, want, src if code_site else "")
        if key in seen:
            continue
        seen.add(key)
        if not code_site:
            receipt_resolved += 1
        if sha256(lp) == want:
            ok += 1
        elif (rel, src, want) in KNOWN_PREEXISTING:
            known_bad.append((rel, src, want))
        else:
            new_bad.append((rel, want, sha256(lp), src))
    # J11: the expected-red set is EXACT. An exemption that no longer drifts is a dead waiver.
    stale_exemptions = sorted(KNOWN_PREEXISTING - set(known_bad))
    # J12: every DEFINED shell pin must be paired, or be in the declared unwalked set.
    unwalked_now = set(shell_unwalked)
    unwalked_new = sorted(unwalked_now - SHELL_UNWALKED_PINS)
    unwalked_gone = sorted(SHELL_UNWALKED_PINS - unwalked_now)

    # The shell collector parses source rather than reading a schema, so it can go
    # blind if the launchers change idiom -- and a collector that silently matches
    # nothing reports ALL BINDINGS INTACT, which is the failure mode this whole
    # file exists to catch. Resolving zero shell pins is therefore an error, not a
    # quiet zero. The floor is deliberately the count that exists today.
    shell_resolved = sum(1 for p, _, _ in shell_pairs if localize(p, a.root))
    blind = shell_resolved < SHELL_PIN_FLOOR
    py_resolved = sum(1 for p, _, _ in py_pairs if localize(p, a.root))
    py_blind = py_resolved < PY_PIN_FLOOR

    # Identity, not a scalar floor: a floor catches collapse but permits erosion.
    # Derive this from receipt_pairs only; shell pins are separate remediation sites.
    receipt_rows, receipt_digest = receipt_inventory(
        receipt_pairs, a.root,
        tracked_paths(a.root, candidates=receipt_candidates(receipt_pairs, a.root)))
    receipt_inventory_changed = (
        len(receipt_rows) != RECEIPT_BINDING_COUNT
        or receipt_digest != RECEIPT_BINDING_SHA256
    )

    print(f"resolved {ok + len(new_bad) + len(known_bad)} bindings "
          f"({unresolved} unresolvable: data files, off-repo artifacts, binaries)")
    # OI-127, THE THIRD CELL. Neither number above can see a hash that names no file. Role-keyed
    # pins never enter `pairs`, so they were not "resolved" and could not become "unresolvable"
    # either, and the two-cell ledger BALANCED while `gate5-target-array-active-56857232`'s whole
    # `implementation` block was invisible to it. Printed and NOT gated: no floor, no exit-code
    # contribution, nothing about what is verified changes -- so this reclassifies no past
    # `ALL BINDINGS INTACT`. The achievable goal is that the output stop implying a coverage it
    # never had; historical coverage of immutable, largely terminal receipts is UNRECOVERABLE.
    # NOT MEASURED HERE, and left explicit rather than silent: `collect_shell()` was not examined
    # for the same hole, so this cell speaks only for the receipt-side collector.
    _code_unpaired = [(k, s) for k, s in receipt_unpaired if k.startswith(CODE_ROLE_PREFIXES)]
    print(f"  {len(receipt_unpaired)} receipt hash keys are UNPAIRED across "
          f"{len({s for _, s in receipt_unpaired})} receipts -- a `<role>_sha256` with no "
          f"sibling path key, so they name no file, are in NEITHER cell above, and were "
          f"never compared against anything")
    print(f"    {len(_code_unpaired)} of those, across "
          f"{len({s for _, s in _code_unpaired})} receipts, carry a role name that denotes "
          f"repo CODE: {', '.join(sorted({k for k, _ in _code_unpaired}))}")
    print("    this is COVERAGE, not drift: no binding is shown broken. Resolving a role key "
          "needs a RECEIPT-SIDE declared mapping, never one inferred here (BEN-312)")
    # PRINTED EVEN AT ZERO, because the point of the line is that a reader can tell a
    # collector that saw none from one that stopped looking. Same reasoning as `unpaired`.
    print(f"  {len(receipt_revision_pinned)} pair(s) across "
          f"{len({s for _, _, s in receipt_revision_pinned})} receipt(s) carry a `revision` "
          f"and were NOT compared against the worktree: they pin a git object, which "
          f"`git show <revision>:<path>` reads and the checkout cannot contradict")
    print(f"  {ok} OK")
    print(f"  {shell_resolved} of them from EXPECTED_*_SHA guards in *.sh "
          f"({len(shell_pairs)} pins seen, floor {SHELL_PIN_FLOOR}; "
          f"{len(shell_unwalked)} defined but unpaired, declared {len(SHELL_UNWALKED_PINS)})")
    print(f"  {py_resolved} of them from 64-hex pin constants in *.py "
          f"({len(py_pairs)} pins seen, floor {PY_PIN_FLOOR}; {len(py_unwalked)} module-level "
          f"64-hex constants compared to no file digest -- printed, not gated)")
    # These two numbers are DIFFERENT QUESTIONS and may legitimately differ: the first
    # is how many bound files were hashed, the second is how many of those are tracked
    # and therefore inventoried (OI-70). An untracked bound product present on disk is
    # verified but not inventoried, so `verified > inventory` means exactly that -- it is
    # not a discrepancy. Printed with the gap named so nobody reads it as one.
    _untracked_verified = receipt_resolved - len(receipt_rows)
    print(f"  {receipt_resolved} of them from receipt bindings "
          f"(inventory {len(receipt_rows)} tracked, sha256 {receipt_digest}"
          + (f"; {_untracked_verified} verified but untracked, so not inventoried"
             if _untracked_verified else "") + ")")

    field_ok, field_bad, _field_missing = check_field_pins(a.root)
    field_blind = (field_ok + len(field_bad)) < FIELD_PIN_FLOOR

    # COVERAGE, not just correctness. A receipt ADDED to the RECORD-FROZEN inventory and
    # never pinned is invisible to the loop above -- it checks the pins it has, so
    # under-coverage reports as a clean pass. That is BEN-322's shape reproduced inside the
    # guard written to fix it, so it is checked rather than trusted.
    rules = _pin_rules(a.root)
    frozen = rules.frozen_json_receipts(a.root) if rules else []
    try:
        covered = {p.get("receipt") for p in json.load(
            open(os.path.join(a.root, FIELD_PIN_FILE))).get("pins", [])}
    except (OSError, json.JSONDecodeError):
        covered = set()
    # A receipt with NO namespace path FIELD legitimately contributes no pins, so absence
    # from `covered` is a defect only for receipts that DO carry one -- re-derived with the
    # generator's own rule, not with a cheaper proxy.
    uncovered = []
    for rel in frozen:
        full = os.path.join(a.root, rel)
        if rel in covered or not os.path.isfile(full):
            continue
        try:
            if rules.namespace_path_fields(json.load(open(full))):
                uncovered.append(rel)
        except (OSError, json.JSONDecodeError):
            continue
    frozen_blind = len(frozen) < FROZEN_JSON_FLOOR

    print(f"{field_ok} canonical-namespace FIELD pins verified "
          f"(floor {FIELD_PIN_FLOOR}) over {len(covered)} of {len(frozen)} RECORD-FROZEN "
          f"JSON receipts -- these pin a POINTER, not bytes; "
          f"green says the receipts still point where they pointed")
    if frozen_blind:
        print(f"\n*** RECORD-FROZEN INVENTORY PARSE WENT BLIND ***\n"
              f"  parsed {len(frozen)} JSON entries from {DESIGNATION_INVENTORY}, expected\n"
              f"  at least {FROZEN_JSON_FLOOR}. The label or its formatting changed, and an\n"
              f"  empty parse makes the coverage check below pass by seeing nothing.")
    if uncovered:
        print("\n*** RECORD-FROZEN RECEIPTS CARRY NAMESPACE PATHS AND ARE NOT PINNED ***")
        for rel in uncovered:
            print(f"      {rel}")
        print("  Regenerate with state/regen_canonical_namespace_field_pins.py -- this is\n"
              "  the ONE case where regenerating is the correct remedy, because the pin set\n"
              "  grew. It is NOT the remedy for a FIELD PIN mismatch below.")
    if field_blind:
        print(f"\n*** FIELD PIN COLLECTOR WENT BLIND ***\n"
              f"  saw {field_ok + len(field_bad)}, expected at least {FIELD_PIN_FLOOR}.\n"
              f"  The pin file is data: a truncation or a regeneration that parsed nothing\n"
              f"  yields an empty list, and a loop over it reports success. Do NOT lower\n"
              f"  this floor -- regenerate only for a real inventory change (OI-96).")
    for rel, loc, got, want in field_bad:
        print(f"\nFIELD PIN {rel}  {loc}\n  want {want}\n  got  {got}\n"
              f"  A repoint is NOT repaired by regenerating the pin file -- that adopts\n"
              f"  whatever the receipt now says, which is this file's own forbidden move\n"
              f"  one level out. Re-issue the receipt, or justify the move in the commit.")
    if receipt_inventory_changed:
        print(f"\n*** RECEIPT BINDING INVENTORY CHANGED ***\n"
              f"  expected {RECEIPT_BINDING_COUNT} bindings / {RECEIPT_BINDING_SHA256}\n"
              f"  observed {len(receipt_rows)} bindings / {receipt_digest}\n"
              f"  A live binding was added, removed, or repointed, or collect() no longer\n"
              f"  sees its shape. Do not update these constants merely to make this pass;\n"
              f"  inspect the inventory delta and review it with the owning receipt change.\n"
              f"  Pre-freeze retired receipts remain at evidence/prepublication-2026-08-20-0b329e8a.")
    if blind:
        print(f"\n*** SHELL PIN COLLECTOR WENT BLIND ***\n"
              f"  resolved {shell_resolved}, expected at least {SHELL_PIN_FLOOR}.\n"
              f"  Either pins were deleted, or a launcher changed hashing idiom and\n"
              f"  the parser no longer sees its guards. Do NOT lower the floor to\n"
              f"  make this pass -- an unwalked pin is how the Gate-2 pair went stale.")
    if py_blind:
        print(f"\n*** PYTHON PIN COLLECTOR WENT BLIND ***\n"
              f"  resolved {py_resolved}, expected at least {PY_PIN_FLOOR}.\n"
              f"  Either pins were deleted, or a module changed hashing idiom and\n"
              f"  collect_python no longer sees its comparison. Do NOT lower the floor.")
    for src, name in unwalked_new:
        print(f"\nUNWALKED SHELL PIN {name} in {src}\n"
              f"  defined, but no single comparison line pairs it to a file, so nothing here\n"
              f"  can tell when it goes stale. Use the one-line idiom\n"
              f"  `[[ \"$(sha_of \"$VAR\")\" == \"$EXPECTED_X_SHA\" ]]`, or declare it in\n"
              f"  SHELL_UNWALKED_PINS with the reason.")
    for src, name in unwalked_gone:
        print(f"\nDECLARED-UNWALKED SHELL PIN {name} in {src} is no longer unwalked\n"
              f"  (now paired, renamed, or deleted). Remove it from SHELL_UNWALKED_PINS.")
    if known_bad:
        print(f"  {len(known_bad)} known pre-existing drift (submit-time provenance):")
        for rel, src, _want in known_bad:
            print(f"      {rel}  <- {os.path.basename(src)}")
    for rel, src, want in stale_exemptions:
        print(f"\nSTALE EXEMPTION {rel}  <- {src}\n  want {want}\n"
              f"  KNOWN_PREEXISTING waives this drift, and it is no longer observed (the file\n"
              f"  now matches, or no live binding names it). Remove the entry.")
    for rel, want, got, src in new_bad:
        print(f"\nMISMATCH {rel}\n  want {want}\n  got  {got}\n  from {src}")

    failed = (bool(new_bad) or blind or py_blind or receipt_inventory_changed
              or bool(stale_exemptions) or bool(unwalked_new) or bool(unwalked_gone)
              or bool(field_bad) or field_blind
              or bool(uncovered) or frozen_blind
              or (a.strict and bool(known_bad)))
    # OI-143a: what the production verdict deliberately does NOT cover, and its own integrity.
    fx_n, fx_digest, fx_problems = fixture_integrity(a.root, fixture_files)
    print(f"\n{len(fixture_pairs)} binding(s) in {fx_n} SELF-DECLARED fixture(s) held out of the "
          f"production verdict (semantic `{NEGATIVE_CONTROL_MARKER}` marker, not a path rule)")
    print(f"  fixture-set integrity digest: {fx_digest}")
    print("  these pin values the world may CONTRADICT on purpose; their integrity is the set and "
          "each file's own sha256, never a match against a live artifact")
    for pb in fx_problems:
        print(f"  FIXTURE-INTEGRITY FAIL {pb}")
    failed = failed or bool(fx_problems)

    print("\n" + ("*** BINDINGS BROKEN ***" if failed else "ALL BINDINGS INTACT"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
