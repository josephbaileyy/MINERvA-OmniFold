#!/usr/bin/env python3
"""Rigorous many-throw unified systematic covariance vs the block-sum (prepub #1).

The block-sum cov assumes the unfolding responds LINEARLY to each band, so
C_total = sum_b C_b. The decisive test is a TRUE unified throw: shift ALL bands
together per universe, re-unfold, and build the covariance directly. In the linear
regime C_unified == C_blocksum exactly; the difference is the unfolding's nonlinear
cross-band term.

The 2026-06-04 ratio-product proxy was artifact-prone because it multiplied BINNED
spectrum ratios (low-w_cv tail events compounded -> 25x inflation). This driver
avoids that by composing weights at the PER-EVENT level and RE-UNFOLDING each throw
(the proper construction a multi-band event-loop universe would produce, for the
reweight/vertical systematics):

    throw j:  g_b ~ N(0,1) per +-1sigma knob band b;  u ~ U{0..Nflux-1}
    rho_b(g) = rho_plus**g (g>=0), rho_minus**(-g) (g<0)
    w_truth^(j) = w_truth * prod_b rho_b(g_b) * (wt_flux_u/w_truth)
    (same for w_reco and the truth-denom weights), clipped per event for positivity
    x_j = OmniFold-reunfold(w^(j))   [compare_unified_throw._xsec_for_weights]

Reads the per-event bank produced for the superposition probe (bank_uthrow/): cv.npz
(MCgen/MCreco/measured/pass_*/w_*/td_*/edges/flux/...) + per-band absolute universe
weights sig_<band>_{t,r}_<idx>.npy, td_<band>_<idx>.npy, flux as 100 universes.

Two phases (throws array-parallelise; combine aggregates):
  # one array task -> a slab of throws
  python unified_throw_cov.py --throws 8 --throw-offset 0 --seed 1000 \
      --bank bank_uthrow --iters 5 --out uthrow_slab_0.npz
  # after all slabs land
  python unified_throw_cov.py --combine 'uthrow_slab_*.npz' --bank bank_uthrow \
      --iters 5 --out-root uq_4d/unified_throw_cov.root
"""
import argparse
import glob
import hashlib
import os
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

# OI-136 REPAIR, 2026-08-22, authorized by Joseph's ruling 18 (DECISION-20260822-joseph-b1-lift-and-clause-c.md)
# and required by REVIEW-CONTRACT-20260822-k0-execution-integrity.md B-1. THE IMPORT ROOT IS DERIVED
# FROM THIS FILE, never from the hardcoded cluster root that used to stand here. An absolute
# `insert(0, ...)` executes THAT tree's modules whichever checkout launched this entrypoint, and
# PYTHONPATH cannot outrank position 0 -- so deployment parity can report every pinned file CURRENT
# while the interpreter imports a different file entirely. That is OI-136's measured cause on run
# 57266000_0 (3 h 08 m of A100 against a tree 211 commits behind).
# NO ABSOLUTE FALLBACK, deliberately: a fallback is the hardcode wearing a flag, and it would restore
# the defect silently on the one tree where it matters. Same idiom and the same reason as the OI-136
# pilot repair at `uq_fps/corrected/test_fps_corrected_uq.py`, `tests/test_p4_repair.py:14` and
# `pet/combine_cstat_bkgsub_100rep.py:78`.
# THIS FILE IS A MODULE, NOT AN ENTRYPOINT, AND IT IS IN THE REPAIR SET FOR THAT REASON.
# `unified_throw_cov_5d.py` imports it AFTER its own rooted insert; leaving this one hardcoded
# would keep the transitive rooted-import defect open (Joseph, ruling 18). `parents[1]` is the
# repository root seen from `nd-unfolding/`, because the inserts cover both source trees.
_REPO = str(Path(__file__).resolve().parents[1])
for _p in (f"{_REPO}/2d-unfolding", f"{_REPO}/nd-unfolding"):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# THE DATA ROOT IS A SEPARATE OBJECT AND KEEPS ITS ABSOLUTE VALUE (ruling 17's two-root design).
# `_REPO` above is the immutable clean execution tree; the products these defaults name are gigabytes
# of gitignored inputs that a clean checkout does not and must not contain, so repointing them at the
# derived root would make every default name a file that is not there. Nothing below is imported or
# executed -- these are argparse defaults and data paths only, and every launcher on the k=0 path
# passes them explicitly from `${MNV_DATA_ROOT}`.
_DATA_ROOT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold"

import flux_universe
import seed_offset_policy
from compare_unified_throw import _xsec_for_weights


def _sha256_array(a) -> str:
    """Digest an array by its bytes AND its shape/dtype.

    ⚠ CONVENTION MATCHED DELIBERATELY to `z_receipt.sha256_array`, not reinvented: shape and dtype
    are folded in because two different arrays can share a byte buffer, so a reshaped view would
    digest identically otherwise. `z_receipt` is NOT imported here -- it is Z-specific and this is
    a shared production module -- so the convention is duplicated rather than the dependency.
    A digest written under one convention and compared under another is a silent mismatch.
    """
    a = np.ascontiguousarray(a)
    h = hashlib.sha256()
    h.update(f"{a.dtype.str}|{a.shape}|".encode())
    h.update(a.tobytes())
    return h.hexdigest()
from uq_math import (interpolate_asymmetric_ratio, joint_throw_covariance,
                     mat_covariance)

# +-1sigma reweight knobs (idx 0 = -1sigma, idx 1 = +1sigma).
# Flux is handled separately as a 100-universe set.
KNOB_BANDS = ["2p2h", "CCQEPauliSupViaKF", "FrAbs_pi", "FrElas_N", "HighQ2",
              "LowQ2", "MaCCQE", "MaRES", "MFP_N", "MvRES", "Rvn2pi", "Rvp2pi"]
RHO_CLIP = (1e-2, 1e2)     # per-event ratio clip (positivity / tail guard)
EXPECTED_FLUX_UNIVERSES = 100


def _opt(bank, name):
    p = os.path.join(bank, name)
    return np.load(p).astype(np.float64) if os.path.exists(p) else None


def _load_bank(bank):
    """Return (d, bands, n_flux) WITHOUT loading any weight arrays into memory.
    d is the cv dict for _xsec_for_weights; bands = available knob names; n_flux =
    number of available flux universes. Weight arrays are loaded lazily (the full
    set is ~80 GB in float64 -- never hold them all)."""
    cv = np.load(os.path.join(bank, "cv.npz"))
    d = {k: cv[k] for k in cv.files}
    nedges = sum(1 for k in cv.files if k.startswith("edges_"))
    d["edges"] = [cv[f"edges_{i}"] for i in range(nedges)]
    missing_knob_files = []
    for b in KNOB_BANDS:
        for idx in (0, 1):
            for stem in (f"sig_{b}_t_{idx}", f"sig_{b}_r_{idx}", f"td_{b}_{idx}"):
                if not os.path.exists(os.path.join(bank, f"{stem}.npy")):
                    missing_knob_files.append(f"{stem}.npy")
    if missing_knob_files:
        raise RuntimeError(f"[FAIL] incomplete knob bank: missing {missing_knob_files}")
    bands = list(KNOB_BANDS)

    def flux_ids(prefix):
        out = set()
        for path in glob.glob(os.path.join(bank, f"{prefix}*.npy")):
            suffix = os.path.basename(path)[len(prefix):-4]
            if suffix.isdigit():
                out.add(int(suffix))
        return out

    flux_sets = [flux_ids(p) for p in ("sig_flux_t_", "sig_flux_r_", "td_flux_")]
    if not flux_sets[0] or not (flux_sets[0] == flux_sets[1] == flux_sets[2]):
        raise RuntimeError(f"[FAIL] incomplete/mismatched flux bank IDs: {flux_sets}")
    expected_flux = set(range(EXPECTED_FLUX_UNIVERSES))
    if flux_sets[0] != expected_flux:
        raise RuntimeError(f"[FAIL] flux bank must contain exactly "
                           f"{EXPECTED_FLUX_UNIVERSES} universes: "
                           f"missing={sorted(expected_flux-flux_sets[0])}, "
                           f"extra={sorted(flux_sets[0]-expected_flux)}")
    n_flux = len(expected_flux)
    print(f"[bank] {len(bands)} knob bands, {n_flux} flux universes, "
          f"{d['MCgen'].shape[0]} events, edges {[len(e)-1 for e in d['edges']]}")
    return d, bands, n_flux


# ------------------------------------------- INCOMPLETE OUTPUTS ARE UNSELECTABLE BY CONSTRUCTION --
# JOSEPH, 2026-09-11, authorizing this bounded repair: *"incomplete outputs must never match the
# consumer's input selection. Preserve atomic publication of completed products, and test
# interrupted writes, stale temporary files, and successful completion."*
#
# THE DEFECT THIS REPLACES. `_atomic_savez` used to name its temp `<product>.<random>.tmp.npz`, so
# `block5d_knobs.npz.abc.tmp.npz` MATCHED `--block-slabs 'block5d_*.npz'` and the throw equivalent
# matched the throw glob. Its `except` branch unlinks it, but a WALL-CLOCK KILL runs no handler, so
# an interrupted write left a file the combine would select and try to `np.load`.
# AND THE KILL PATH IS LIVE AT THE REAL LIMITS, not only at artificially short ones: the block arm's
# 12 h ceiling is only 1.39x its observed MAXIMUM of 8.6389 h.
# POPULATION AND FILTER, because a ratio without them is not a measurement: `sacct -X -D` allocation
# rows with `JobName == uthrow5d_block`, re-measured 2026-09-11 over three chunked windows (NERSC
# refuses a span wider than 30 days) covering 2026-06-25 to 2026-09-11 -- 77 rows all-states, 63
# COMPLETED. Max `ElapsedRaw` 31 100 s = 8.6389 h, and 12 / 8.6389 = 1.39. Both figures confirmed
# independently here.
# ⚠ A "RUNTIME SPREAD" FIGURE WAS WITHDRAWN FROM THIS COMMENT AND IS NOT REPLACED. It read "over 74
# tasks, with a 7.7x runtime spread"; the task count came from a sweep that collapsed array indices,
# and 7.7x turns out to be max/MEAN computed from a mean that has since been withdrawn. The word
# "spread" is the actual trouble -- it does not say which statistic: max/min over COMPLETED is
# 13.2x on the population above, so two defensible readings differ by 1.7x. One unreconciled number
# is not repaired by adding a second, so the clause is gone. The ceiling ratio carries the point on
# its own: an 8.64 h observation under a 12 h wall is a real chance of being killed.
#
# TWO INDEPENDENT GUARANTEES, EITHER OF WHICH SUFFICES, because one naming rule with one failure
# mode is a single point of failure for a property Joseph stated absolutely:
#
#   (1) THE LEADING DOT, and the claim is SCOPED to the idioms it actually covers. `glob.glob` and
#       every shell glob refuse to match a leading `.` unless the PATTERN begins with one, so an
#       incomplete write is invisible to `*.npz`, `block5d_*.npz`, `*.np[yz]` and even a bare `*`
#       under BOTH -- a property, not a list of today's patterns.
#       ⚠ NOT TRUE OF `pathlib`, MEASURED: `Path().glob('*')` and `Path().iterdir()` DO return the
#       dotfile. `Path().glob('*.npz')` does not, so only a SUFFIXLESS pathlib pattern or a raw
#       directory walk reaches it -- and that is exactly the hole guarantee (2) is here to close.
#       Not live: no production module under `nd-unfolding/` selects slabs via
#       `Path().glob/rglob/iterdir` or `os.scandir` (measured: zero). Written down because the
#       universal form of this sentence would send a future consumer to the one idiom it excludes.
#   (2) THE NON-NPZ SUFFIX. A consumer that bypasses globbing -- `os.listdir` or `Path().iterdir()`
#       plus `endswith(".npz")` -- is covered by `.partial`, which no npz reader will accept
#       either. This is the guarantee that carries the pathlib and directory-walk cases.
#
# ⚠ NEITHER GUARANTEE CAN BE MUTATION-TESTED ALONE, and that is worth writing down because it
# reads as a weak test if you do not know it. Reverting ONLY the prefix leaves `.partial`, which
# still fails `*.npz`; reverting ONLY the suffix leaves the leading dot, which still fails every
# glob. A one-constant mutation therefore MISSES and invites the conclusion that the coverage test
# is powerless. It is not -- the two guarantees are independently sufficient BY DESIGN, so a power
# control has to revert BOTH, which is what the pre-repair-naming arm does. Measured: one-constant
# MISSED, both-constant DETECTED.
#
# WHAT IS DELIBERATELY UNCHANGED: `os.replace(tmp, path)` below, in the SAME directory, so
# publication of a COMPLETED product stays atomic. Same-directory is what makes it same-DEVICE, and
# `os.replace` is atomic only within one filesystem -- so relocating the temp to a sibling temp
# directory, the obvious alternative fix, would have stopped being atomic the moment that directory
# sat on another device, silently and only where it mattered. Proven rather than asserted: the
# same-device arm captures the temp path mid-write and compares `st_dev`. A repair that made incomplete writes
# unselectable by breaking the rename would trade a silent wrong answer for a lost product; the
# successful-completion arm of the test suite exists to catch exactly that.
INCOMPLETE_PREFIX = ".mnv-incomplete."
INCOMPLETE_SUFFIX = ".partial"

#: The PRE-REPAIR temp name, which is glob-VISIBLE and therefore still excluded and reported.
#:
#: ⚠ I FIRST JUSTIFIED THIS BY SAYING A LEGACY TEMP IS "A REACHABLE INPUT TODAY", AND THEN MEASURED
#: IT: `find` over `uq_5d/` and `bank_uthrow_5d/` on 2026-09-11 returns ZERO files of either naming
#: era. So that justification was false as written -- my unchecked claim leaned toward the argument
#: I was making. The predicate is KEPT on the narrower and still-true ground: the pscratch tree runs
#: a divergent local main, so an UNREPAIRED checkout can still create one, and a leftover would then
#: be selectable by an unrepaired consumer. Defence against a reachable-in-principle state, not a
#: response to an observed population. Keeping the two spellings distinct is what lets a consumer
#: say which era a leftover came from.
LEGACY_IN_PROGRESS_SUFFIX = ".tmp.npz"


def incomplete_name(product_basename, token):
    """The single source of the unselectable temp name. One spelling, derived by every consumer."""
    return f"{INCOMPLETE_PREFIX}{product_basename}.{token}{INCOMPLETE_SUFFIX}"


def is_incomplete_write(name):
    """True for a temp of EITHER era. The operand is a basename, never a full path."""
    base = os.path.basename(name)
    return (base.startswith(INCOMPLETE_PREFIX) and base.endswith(INCOMPLETE_SUFFIX)) or \
        base.endswith(LEGACY_IN_PROGRESS_SUFFIX)


class ScanBlind(RuntimeError):
    """The incomplete-write scan could not look. Distinct from "looked and found nothing".

    A CHECK THAT COULD NOT RUN IS NOT A CHECK THAT PASSED. `find_incomplete_writes` used to
    `return []` on `OSError`, which made an unreadable directory indistinguishable from a clean one
    -- demonstrated with `chmod 000`, and the reason this is a class rather than a log line.
    """


def incomplete_write_scan_dirs(pattern):
    """The directories a slab pattern actually selects from, EXPANDED.

    ⚠ `os.path.dirname(pattern)` IS NOT A DIRECTORY WHEN THE PATTERN HAS A WILDCARD IN ITS
    DIRECTORY COMPONENT. For `.../ns_*/block5d_*.npz` it is the unopenable literal `.../ns_*`, so
    the old scan hit `OSError`, returned `[]`, and `check_slab_population` PASSED with an
    incomplete write sitting in the very directory it selected from. Measured before fixing.
    LATENT TODAY -- all 18 launcher patterns across the three glob-bearing flags have fixed
    directory components -- and repaired anyway, because "no current caller does this" is a
    property of today's callers and not of the function.
    """
    directory = os.path.dirname(pattern) or "."
    if any(ch in directory for ch in "*?["):
        # No match means the pattern selects nothing at all; the population check's MISSING arm is
        # what reports that, so an empty list here is correct rather than blind.
        return sorted(d for d in glob.glob(directory) if os.path.isdir(d))
    return [directory]


def find_incomplete_writes(directory):
    """Every incomplete write in a directory, found by a DIRECTED scan.

    ⚠ DIRECTED, BECAUSE THE REPAIR MADE THEM GLOB-INVISIBLE. Before it, an in-progress temp turned
    up in the consumer's own glob -- which was the defect, and also, accidentally, how it got
    reported. Relying on that would mean the diagnostic only worked while the defect existed. So
    the scan is explicit and the report is deliberate.

    RAISES `ScanBlind` RATHER THAN RETURNING `[]` when the directory cannot be read. The empty list
    was a could-not-look reported as a clean result, one layer below the name-based guarantee.
    NOTE WHAT THIS DOES AND DOES NOT AFFECT: Joseph's primary guarantee is that an incomplete write
    is never SELECTED, and that rests on the NAME, so it was never touched by this. What was
    degraded is the OPERATOR REPORT -- nobody was told a task had died. That is what is repaired.
    """
    try:
        entries = os.listdir(directory or ".")
    except OSError as exc:
        raise ScanBlind(
            f"cannot scan {directory!r} for incomplete writes ({exc}). This is NOT 'no incomplete "
            f"writes': it is a check that could not look, and returning an empty list here would "
            f"report a directory nobody could read as a clean one.") from exc
    return sorted(n for n in entries if is_incomplete_write(n))


def find_incomplete_writes_for_pattern(pattern):
    """`find_incomplete_writes` over every directory a pattern selects from.

    Returns ``(names, scanned_dirs)``. Propagates `ScanBlind`: if ANY selected directory is
    unreadable the answer is unknown, not empty.
    """
    found, scanned = [], []
    for directory in incomplete_write_scan_dirs(pattern):
        scanned.append(directory)
        found.extend(os.path.join(directory, n) for n in find_incomplete_writes(directory))
    return sorted(found), scanned


def _atomic_savez(path, **arrays):
    """Replace a slab only after the compressed NPZ has closed successfully.

    The temp is named so that an interrupted write CANNOT be selected as an input; see
    `INCOMPLETE_PREFIX`. Publication of a completed product is unchanged: one `os.replace` within
    the destination directory.

    ⚠⚠ THE ARRAYS ARE WRITTEN THROUGH THE OPEN HANDLE, NOT BY NAME, AND THIS IS THE WHOLE REASON
    THE OLD TEMP NAME ENDED IN `.npz`. `np.savez_compressed(<path not ending in .npz>)` APPENDS
    `.npz` to what you asked for -- measured: asking for `x.partial` produces `x.partial.npz`. So
    renaming the temp to `.partial` while still passing a NAME silently wrote the arrays to a
    fourth filename and `os.replace` then published the EMPTY placeholder `NamedTemporaryFile` had
    created. Every reader got `EOFError: No data left in file`.
    That regression was caught by the successful-completion arm of this repair's own test suite, on
    its first run, which is precisely the failure Joseph named that arm for: a change that makes
    incomplete writes unselectable by breaking publication. A file OBJECT gets no suffix appended,
    measured in the same probe, so the name on disk is the name we chose.
    """
    path = os.path.abspath(os.fspath(path))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle = tempfile.NamedTemporaryFile(
        prefix=f"{INCOMPLETE_PREFIX}{os.path.basename(path)}.", suffix=INCOMPLETE_SUFFIX,
        dir=os.path.dirname(path), delete=False)
    tmp = handle.name
    try:
        with handle:
            np.savez_compressed(handle, **arrays)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(tmp, path)
    # `BaseException`, widened from `Exception` with this repair and inside its subject: a SIGINT
    # mid-write IS an interrupted write, and under `Exception` it left the temp behind. SIGKILL
    # still bypasses every handler -- that case is covered by the NAME, not by cleanup, which is
    # the point of the repair.
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


# ------------------------------------------------------------------ CV SUPPORT, PERSISTED ----
#: The support predicate's own text, stamped beside the mask. A consumer comparing an observed
#: support against a declared one (`z_build_path.classify_support_change`) is comparing two boolean
#: arrays; without the PREDICATE that produced each, two masks of equal shape that disagree are
#: indistinguishable from one mask under two definitions. That is the distinction
#: `classify_support_change` is named for and it cannot make it from the arrays alone.
CV_SUPPORT_PREDICATE = "x_cv > 0"


def cv_support_report(x_cv):
    """Characterize the reported-bin support of a CV cross-section vector, AND its complement.

    ⚠ THIS DOES NOT CHANGE THE SUPPORT. `rep = x_cv > 0` is unchanged and still selects the
    reported bins; redefining it would change `nrep`, the covariance dimension and every
    downstream consumer, which is a criterion change and not what this function is.

    WHAT IT ADDS is that the complement becomes READABLE. Under a strictly-positive predicate a
    GENUINELY ZERO bin and a bin that was never in the binning are the same absence: both are
    simply not in `base`, at no index, under no name. Joseph's ruling -- *"a pinned-zero inflation
    bin is not a null operand"* -- names exactly that line, and the defect is not the threshold, it
    is that the excluded set was computed and then thrown away. So the mask, the counts, and the
    two disjoint reasons a bin can be out of support are all reported here, from ONE place.

    Zero and negative are split deliberately. A zero is a physically meaningful pinned bin; a
    NEGATIVE CV cross section is an arithmetic fault in the extraction. One count carrying both
    would have two meanings and no way to tell which -- the same reason
    `eavailW_covariance.check_projection_support` keeps declared exclusions off the defect ledger.

    Parameters
    ----------
    x_cv : array_like
        Raveled CV cross section over every bin of the binning, before any masking.

    Returns
    -------
    dict
        ``mask`` is a bool array index-aligned to ``x_cv``; ``n_total``, ``n_support``,
        ``n_zero`` and ``n_negative`` are ints; ``zero_indices`` and ``negative_indices`` are
        int arrays. ``n_support + n_zero + n_negative == n_total`` always holds.
    """
    x = np.asarray(x_cv, dtype=float).ravel(order="C")
    if not np.all(np.isfinite(x)):
        raise SystemExit(f"[FAIL] CV cross section has {int((~np.isfinite(x)).sum())} "
                         f"non-finite bin(s); the support mask would be meaningless")
    mask = x > 0
    zero = np.nonzero(x == 0.0)[0]
    negative = np.nonzero(x < 0.0)[0]
    return {"mask": mask, "n_total": int(x.size), "n_support": int(mask.sum()),
            "n_zero": int(zero.size), "n_negative": int(negative.size),
            "zero_indices": zero, "negative_indices": negative,
            "predicate": CV_SUPPORT_PREDICATE}


def z_namespace_contract(args, arm, declared_dir, product=None):
    """Z-precursor namespace contract, enforced HERE rather than by a launcher-side CLI call.

    ⚠ THE IMPORT IS LAZY AND THAT IS DELIBERATE. `z_precursor` imports this module back (for
    `code_provenance` and `IN_PROGRESS_SUFFIX`), so a top-level import either way is a cycle. It is
    also a hard requirement that this module stay importable on a tree without `z_precursor`: it is
    the shared nd-general driver and the 4D path has nothing to do with Z.

    RETURNS `None` WHEN THE NAMESPACE IS UNSET, which is the pre-existing behaviour preserved
    exactly. Every archive reproduction path keeps working and this contract is inert for it -- a
    guard that fired on those runs would make them refuse themselves.

    `product` IS THE PATH THIS INVOCATION WILL WRITE, and it is the operand the campaign ownership
    predicate binds to a task identity (`z_precursor` section (h)). Passing the DIRECTORY alone was
    enough while the predicate was "is this directory empty"; it is not enough for "does this task
    own this file", which is the whole point of the 2026-09-13 repair. Read with `getattr` at the
    call sites for the same reason `do_combine`'s other flags are: the tests build namespaces by
    hand, and the campaign refuses an absent product rather than assuming one.
    """
    if arm is None:
        return None
    import z_precursor

    return z_precursor.enforce_namespace_contract(
        arm, os.environ.get("MNV_DATA_ROOT", "."), declared_dir,
        code_root=os.environ.get("MNV_CODE_ROOT"),
        product=product,
        bank=getattr(args, "bank", None),
        estimator_seed=getattr(args, "estimator_seed", None),
        draw_seed=getattr(args, "draw_seed", None))


def z_record_completion(contract, product):
    """Close a campaign task's claim, AFTER the product is published. Inert without a campaign.

    One spelling, called from all three producers. `None` for an unset namespace and for the
    content-addressed `dump` arm, whose contract carries no campaign -- see
    `z_precursor.enforce_namespace_contract`.
    """
    if not contract or contract.get("campaign") is None:
        return None
    import z_precursor

    receipt = z_precursor.record_task_completion(contract, product=product)
    print(f"[z-campaign] task {contract['task_id']} of arm {contract['arm']!r} COMPLETE: "
          f"{contract['receipt']} (product sha256 {receipt['product']['sha256']})", flush=True)
    return receipt


def check_slab_population(pattern, expected_names, label):
    """Exact FILE-IDENTITY validation of a slab glob: both directions, names not counts.

    ⚠ WHAT THIS COVERS AND WHAT IT DOES NOT, measured against this file's own guards rather than
    assumed. A SHORT arm is ALREADY refused: the 20 flux block tasks tile 0-99 exactly, so a
    missing task leaves `expected_flux_ids` short at `:462` and a missing knob task leaves the knob
    inventory short at `:453`; a missing throw slab leaves `--expected-throws` short at `:407`. I
    measured all three refusing. So "a short arm combines silently" is FALSE of this producer and
    is not the defect this adds.

    WHAT IS UNCOVERED, and it is the one I measured PASSING: a COMPLETE set of slabs from a
    DIFFERENT campaign. Every content check is satisfied by any inventory-complete population at the
    same seed, so a glob resolving into a foreign namespace combines silently and the covariance is
    built from another run's endpoints. The content is right; the POPULATION is not the one this run
    produced. Identities are the only thing that can tell those apart, which is Joseph's point --
    *"expected identities and coverage, not merely file counts"* -- and a count cannot: the foreign
    population I measured had the RIGHT count.

    BOTH DIRECTIONS, because a one-directional check waves the other through:
      * MISSING -- a declared file the glob did not find;
      * UNDECLARED -- a file the glob DID find that was never declared, which is the stale/extra
        case and the one a count of a complete-but-foreign set cannot see.

    Parameters
    ----------
    pattern : str
        The glob actually passed to `--combine` / `--block-slabs`.
    expected_names : sequence of str
        Exact expected BASENAMES. No globs, no ranges: a range expression here would be a second
        implementation of the arm's task layout, and the two could disagree.
    label : str
        Named in the refusal so a failure says which arm.

    Returns
    -------
    dict
        ``{"label", "n_expected", "n_found", "names"}`` on success.

    Raises
    ------
    SystemExit
        On any missing or undeclared member, with the offending names.
    """
    declared = [str(n).strip() for n in expected_names if str(n).strip()]
    if not declared:
        raise SystemExit(f"[FAIL] {label}: an EMPTY expected-file declaration is not a "
                         f"declaration. Every name would be undeclared and every absence "
                         f"invisible, so the check would pass on any population including none.")
    if len(set(declared)) != len(declared):
        dupes = sorted({n for n in declared if declared.count(n) > 1})
        raise SystemExit(f"[FAIL] {label}: the expected-file declaration repeats {dupes}; a "
                         f"declaration that names a file twice cannot be compared as a set")
    for name in declared:
        if os.path.basename(name) != name or any(c in name for c in "*?["):
            raise SystemExit(f"[FAIL] {label}: expected-file entry {name!r} is not a plain "
                             f"basename. A glob or a path here would make the declaration match "
                             f"whatever is present, which is the absence of a declaration.")
    # AN INCOMPLETE WRITE IS REPORTED SEPARATELY, NOT AS AN UNDECLARED MEMBER -- ONE REFUSAL, ONE
    # MEANING. They call for opposite actions: re-run the producing task, versus find out whose
    # files these are.
    #
    # THE SCAN IS DIRECTED, NOT TAKEN FROM THE GLOB, AND THAT IS THE REPAIR'S CONSEQUENCE. Post
    # repair an incomplete write is glob-INVISIBLE by construction, so reading it out of `matched`
    # would report nothing -- a diagnostic that worked only while the defect existed. A LEGACY temp
    # (pre-repair, `.tmp.npz`) is still glob-visible and is still caught, which is why both eras are
    # scanned and why the era is named in the message: it tells the reader whether they are looking
    # at today's kill or at a leftover from June.
    matched = [os.path.basename(p) for p in glob.glob(pattern)]
    try:
        incomplete_paths, scanned = find_incomplete_writes_for_pattern(pattern)
    except ScanBlind as exc:
        raise SystemExit(
            f"[FAIL] {label}: {exc}\n"
            f"  glob: {pattern}\n"
            f"  Refusing rather than proceeding: an unreadable slab directory could be hiding an "
            f"incomplete write, and this check exists to tell the operator a task died.") from exc
    incomplete = [os.path.basename(p) for p in incomplete_paths]
    if incomplete:
        legacy = [n for n in incomplete if n.endswith(LEGACY_IN_PROGRESS_SUFFIX)]
        raise SystemExit(
            f"[FAIL] {label}: {len(incomplete)} INCOMPLETE write(s) in the slab directory: "
            f"{incomplete[:6]}{' ...' if len(incomplete) > 6 else ''}\n"
            f"  glob: {pattern}\n"
            f"  era: {len(legacy)} pre-repair (`{LEGACY_IN_PROGRESS_SUFFIX}`, glob-VISIBLE and "
            f"therefore selectable by an unrepaired consumer), "
            f"{len(incomplete) - len(legacy)} post-repair "
            f"(`{INCOMPLETE_PREFIX}...{INCOMPLETE_SUFFIX}`, glob-invisible by construction).\n"
            f"  These are `_atomic_savez` temporaries, not stale foreign files: a producer was "
            f"killed mid-write and a wall-clock kill runs no cleanup handler. Re-run the producing "
            f"task; do not delete the declared products.")
    found = set(matched)
    want = set(declared)
    missing, undeclared = sorted(want - found), sorted(found - want)
    if missing or undeclared:
        raise SystemExit(
            f"[FAIL] {label}: the slab population is not the declared one.\n"
            f"  glob: {pattern}\n"
            f"  MISSING ({len(missing)}): {missing[:12]}{' ...' if len(missing) > 12 else ''}\n"
            f"  UNDECLARED ({len(undeclared)}): {undeclared[:12]}"
            f"{' ...' if len(undeclared) > 12 else ''}\n"
            f"  An UNDECLARED member is a stale or foreign file: this producer's content checks "
            f"are satisfied by ANY inventory-complete population at the matching seed, so a glob "
            f"resolving into another campaign's namespace passes all of them. The count can be "
            f"exactly right and the population still wrong.")
    return {"label": label, "n_expected": len(want), "n_found": len(found),
            "names": sorted(want)}


def _bank_cv_digest(bank):
    """SHA-256 of the bank's `cv.npz`, or ``UNAVAILABLE``. Same reason as `code_provenance`."""
    try:
        return hashlib.sha256(Path(bank, "cv.npz").read_bytes()).hexdigest()
    except OSError:
        return "UNAVAILABLE"


def code_provenance():
    """The executing tree's revision and this producer's own file digest.

    NOT A GATE, deliberately. Every field has an explicit ``UNAVAILABLE`` value rather than a
    fallback or an omission, because a MISSING key is indistinguishable from a key nobody could
    compute -- the `fixed_seed_null_checked` lesson at `:554`, one object over. Refusing on
    ``UNAVAILABLE`` belongs to the receipt gate (`z_precursor.check_receipt`), which is a
    different subject from stamping: a producer that refused to run because git was absent would
    make provenance a scheduler dependency.
    """
    unavailable = "UNAVAILABLE"
    try:
        revision = subprocess.run(["git", "-C", _REPO, "rev-parse", "HEAD"],
                                  stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  check=True).stdout.decode().strip() or unavailable
    except (OSError, subprocess.CalledProcessError):
        revision = unavailable
    try:
        digest = hashlib.sha256(Path(__file__).resolve().read_bytes()).hexdigest()
    except OSError:
        digest = unavailable
    return {"code_revision": revision, "producer_file": os.path.basename(__file__),
            "producer_sha256": digest}


def _ratio(rho, label, invalid_policy="error"):
    """Validate a banked universe/CV ratio with an explicit invalid-value policy."""
    rho = np.asarray(rho, dtype=np.float64)
    bad = ~np.isfinite(rho) | (rho <= 0.0)
    if np.any(bad):
        msg = f"{label}: {int(bad.sum())}/{rho.size} ratios are non-finite or <=0"
        if invalid_policy == "error":
            raise ValueError(msg)
        print(f"[ratio][WARN] {msg}; explicitly replacing with neutral ratio 1", flush=True)
        rho = rho.copy()
        rho[bad] = 1.0
    clipped = (rho < RHO_CLIP[0]) | (rho > RHO_CLIP[1])
    if np.any(clipped):
        print(f"[ratio][WARN] {label}: clipping {int(clipped.sum())}/{rho.size} "
              f"ratios to {RHO_CLIP}", flush=True)
    return np.clip(rho, *RHO_CLIP)


def _knob_ratios(bank, bands, invalid_policy):
    """Load both asymmetric endpoints for every knob and event-weight view."""
    ratios = {}
    for b in bands:
        ratios[b] = {}
        for view, stem in (("t", "sig_{b}_t_{idx}.npy"),
                           ("r", "sig_{b}_r_{idx}.npy"),
                           ("td", "td_{b}_{idx}.npy")):
            minus = _ratio(_opt(bank, stem.format(b=b, idx=0)),
                           f"{b}:{view}:-1", invalid_policy).astype(np.float32)
            plus = _ratio(_opt(bank, stem.format(b=b, idx=1)),
                          f"{b}:{view}:+1", invalid_policy).astype(np.float32)
            ratios[b][view] = (plus, minus)
    return ratios


def _flux_universe(bank, u):
    """Lazy-load the three weight arrays for flux universe u."""
    return (_opt(bank, f"sig_flux_t_{u}.npy"),
            _opt(bank, f"sig_flux_r_{u}.npy"),
            _opt(bank, f"td_flux_{u}.npy"))


def _flux_normalized(slab):
    """True when a slab was produced with per-universe flux normalization (J28).

    Slabs written before the fix carry no stamp; combine refuses them rather than
    folding Phi_CV-normalized flux universes into a fresh adopted covariance.
    rescale_flux_universes.py corrects such a slab in place of a re-throw and
    stamps the result.
    """
    return "flux_normalized" in slab.files and int(slab["flux_normalized"]) == 1


def _flux_ratio_table(args, d, n_flux):
    """Phi_u/Phi_CV per pT bin for every flux universe -- fail-closed (J28).

    A Flux universe reweights the events AND changes the flux integral the xsec
    divides by; applying only the reweights and keeping Phi_CV is the Task #70
    bug. The uthrow banks already carry this table on their own pT grid
    (unified_throw.py --dump writes flux_univ_ratio.npy), so the correction needs
    no re-dump; --flux-universe-file is the fallback. There is no CV fallback.
    """
    if not n_flux:
        return None
    n_pt = len(d["flux"])
    try:
        table = flux_universe.load_banked_flux_ratio_table(args.bank, n_pt, n_flux)
        source = os.path.join(args.bank, flux_universe.BANKED_RATIO_NAME)
    except (RuntimeError, ValueError, OSError) as exc:
        print(f"[bank] no usable banked flux ratio table ({exc});\n"
              f"[bank] rebuilding from {args.flux_universe_file}", flush=True)
        import unfold_2d_omnifold_unbinned as u2d      # ROOT; fallback path only
        table = flux_universe.resolve_flux_ratio_table(
            n_pt=n_pt, n_flux=n_flux, universe_file=args.flux_universe_file,
            pt_edges=d["edges"][0], cv_flux_bins=d["flux"],
            ref_edges=np.asarray(u2d.PT_EDGES, float))
        source = args.flux_universe_file
    spread = float(np.abs(table - 1.0).max())
    print(f"[bank] flux ratio table {table.shape} from {source}: "
          f"max |Phi_u/Phi_CV - 1| = {spread:.4f}")
    return table


def _flux_for_universe(d, table, u):
    """The integrated flux a Flux universe must divide by: Phi_u = Phi_CV * r_u."""
    return np.asarray(d["flux"], float) * table[u]


# Read ONCE at import so every product of one process agrees, and so a mid-run env change cannot
# produce two differently-stamped slabs from the same job.
_OFF_DECLARED, _OFF_VALUE = seed_offset_policy.declared_offset()


def do_throws(args):
    # THE Z NAMESPACE CONTRACT, BEFORE THE BANK LOADS. Campaign membership, exclusive ownership of
    # THIS task's output, the member-axis refusal and the shell/Python layout agreement, enforced
    # in this already-guarded process rather than by a launcher-side CLI call -- see
    # `z_namespace_contract` and ruling 21. The claim is taken here, before 3 h of compute, and the
    # completion record is written at the end, after the last `_atomic_savez` has published.
    z_contract = z_namespace_contract(args, getattr(args, "z_namespace_arm", None),
                                      os.path.dirname(args.out) if args.out else ".",
                                      product=args.out)
    d, bands, n_flux = _load_bank(args.bank)
    edges = d["edges"]
    w_truth, w_reco, td_cv = d["w_truth"], d["w_reco"], d["td_w"]
    ratios = _knob_ratios(args.bank, bands, args.invalid_ratio)
    flux_ratio = _flux_ratio_table(args, d, n_flux)

    xs = []
    metas = []
    for j in range(args.throws):
        gj = args.throw_offset + j
        # THE BIT-REPRODUCIBILITY INVARIANT, AND IT IS NOW CONDITIONAL -- stated here because
        # this is the one place it cannot rot. Seven committed sites cite this line as a
        # BEHAVIOUR claim ("seeds per GLOBAL throw index, so regeneration is bit-reproducible"),
        # four of them in append-only logs that cannot be annotated: VALIDATION_LEDGER.md:1013,
        # ND_OMNIFOLD_RUN_LOG.md:3428, AUTONOMOUS_LOG_20260805.md:407/500/564,
        # notify_uthrow_regen.sh:14, and validate_rescale_identity.py:18 which DEPENDS on it.
        #
        # Before the two-role split the claim was STRUCTURAL: it followed from the code with no
        # precondition a caller could fail to supply. It is now CONTINGENT, holding at
        # --draw-seed 1000, which is what every archived product was built with.
        #
        # WHAT MAKES THAT SAFE RATHER THAN A WEAKENING (lane D's formulation): the contingency
        # cannot be met by accident in either direction. There is no default to inherit, so a
        # reader replaying with a different draw seed has SAID so; and a reader replaying an
        # archived command line that still reads `--seed 1000` gets an argparse error, not a
        # wrong number. The failure is loud and the correct path is bit-identical.
        rng = np.random.default_rng(args.draw_seed + gj)
        g = {b: float(rng.standard_normal()) for b in bands}
        rt = np.ones_like(w_truth); rr = np.ones_like(w_reco); rtd = np.ones_like(td_cv)
        for b in bands:
            rt *= interpolate_asymmetric_ratio(g[b], *ratios[b]["t"])
            rr *= interpolate_asymmetric_ratio(g[b], *ratios[b]["r"])
            rtd *= interpolate_asymmetric_ratio(g[b], *ratios[b]["td"])
        wt_j = w_truth * rt; wr_j = w_reco * rr; wtd_j = td_cv * rtd
        if n_flux:
            u = int(rng.integers(n_flux))
            fwt, fwr, fwtd = _flux_universe(args.bank, u)
            wt_j *= _ratio(fwt, f"Flux:{u}:t", args.invalid_ratio)
            wr_j *= _ratio(fwr, f"Flux:{u}:r", args.invalid_ratio)
            wtd_j *= _ratio(fwtd, f"Flux:{u}:td", args.invalid_ratio)
            # ...and divide by THAT universe's flux integral, not the CV one (J28).
            flux_j = _flux_for_universe(d, flux_ratio, u)
        else:
            u = -1
            flux_j = None
        # Systematic throws all use the SAME estimator seed. ML variation belongs
        # exclusively in C_ML and must not leak into C_syst.
        x = _xsec_for_weights(d, edges, wt_j, wr_j, wtd_j, args.iters, args.estimator_seed,
                              flux=flux_j)
        xs.append(x.ravel(order="C"))
        metas.append((gj, u))
        print(f"[throw {gj}] flux_u={u} sum(x)={x.sum():.4e}", flush=True)
        # save incrementally so a killed job (e.g. interactive alloc expiry) keeps
        # every completed throw rather than losing the whole slab.
        _atomic_savez(args.out, xs=np.array(xs),
                      throws=np.array([m[0] for m in metas]),
                      flux_u=np.array([m[1] for m in metas]),
                      estimator_seed=np.int64(args.estimator_seed),
                      draw_seed=np.int64(args.draw_seed),
                      est_seed_offset_declared=np.int64(_OFF_DECLARED),
                      est_seed_offset=np.int64(_OFF_VALUE),
                      flux_normalized=np.int64(1),
                      bands=np.array(bands, dtype=object))
    print(f"[throws] wrote {args.out}: xs{np.array(xs).shape}")
    # THE COMPLETION RECORD IS LAST, AND THE ORDERING IS THE CONTENT. `_atomic_savez` above has
    # already published the final slab by `os.replace`; this observes the file on disk, digests it
    # and binds it to the campaign. Not in a `finally`: a completion record on the failure path
    # would assert a completion that did not happen, and phase 3 reads these to decide whether the
    # population is COMPLETE rather than merely PRESENT.
    z_record_completion(z_contract, args.out)


def do_blockunits(args):
    """Producer for the block-sum: compute the xsec vector for each assigned
    block universe (both knob endpoints and/or flux index) and save them. Parallelises
    the otherwise-serial 112-unfold block-sum exactly like the throws. Combine
    aggregates these. --block-knobs all|csv ; --block-flux LO-HI (inclusive)."""
    # THE Z NAMESPACE CONTRACT, BEFORE THE BANK LOADS. Campaign membership, exclusive ownership of
    # THIS task's output, the member-axis refusal and the shell/Python layout agreement, enforced
    # in this already-guarded process rather than by a launcher-side CLI call -- see
    # `z_namespace_contract` and ruling 21.
    # ⚠ THIS IS THE ARM WHERE THE COMPOSITION DEFECT WAS MEASURED. Task 0 writes
    # `block5d_knobs.npz` and tasks 1-20 write `block5d_flux_<T>.npz` into the SAME directory, so
    # the old per-invocation freshness predicate refused every task that started after task 0
    # published. Ownership permits the siblings and refuses the things emptiness was standing in
    # for: foreign products, duplicate execution and overwrites.
    z_contract = z_namespace_contract(args, getattr(args, "z_namespace_arm", None),
                                      os.path.dirname(args.out) if args.out else ".",
                                      product=args.out)
    d, bands, n_flux = _load_bank(args.bank)
    edges = d["edges"]
    w_truth, w_reco, td_cv = d["w_truth"], d["w_reco"], d["td_w"]
    flux_ratio = _flux_ratio_table(args, d, n_flux) if args.block_flux else None
    xs, labels, kinds = [], [], []

    knob_list = bands if args.block_knobs == "all" else [b for b in args.block_knobs.split(",") if b in bands]
    for b in knob_list:
        for idx, sign in ((0, "minus"), (1, "plus")):
            wt = w_truth * _ratio(_opt(args.bank, f"sig_{b}_t_{idx}.npy"),
                                  f"{b}:{sign}:t", args.invalid_ratio)
            wr = w_reco * _ratio(_opt(args.bank, f"sig_{b}_r_{idx}.npy"),
                                 f"{b}:{sign}:r", args.invalid_ratio)
            wtd = td_cv * _ratio(_opt(args.bank, f"td_{b}_{idx}.npy"),
                                 f"{b}:{sign}:td", args.invalid_ratio)
            # knob endpoints do not move the flux integral: CV flux is correct here
            x = _xsec_for_weights(d, edges, wt, wr, wtd, args.iters, args.estimator_seed).ravel(order="C")
            xs.append(x); labels.append(f"{b}:{idx}"); kinds.append("knob")
            print(f"[blockunit] knob {b} {sign} done", flush=True)
            _atomic_savez(args.out, xs=np.array(xs), labels=np.array(labels, dtype=object),
                          estimator_seed=np.int64(args.estimator_seed),
                          draw_seed=np.int64(args.draw_seed),
                          est_seed_offset_declared=np.int64(_OFF_DECLARED),
                          est_seed_offset=np.int64(_OFF_VALUE),
                          flux_normalized=np.int64(1),
                          kinds=np.array(kinds, dtype=object))
    if args.block_flux:
        lo, hi = (int(x) for x in args.block_flux.split("-"))
        for u in range(lo, min(hi, n_flux - 1) + 1):
            fwt, fwr, fwtd = _flux_universe(args.bank, u)
            x = _xsec_for_weights(
                d, edges,
                w_truth * _ratio(fwt, f"Flux:{u}:t", args.invalid_ratio),
                w_reco * _ratio(fwr, f"Flux:{u}:r", args.invalid_ratio),
                td_cv * _ratio(fwtd, f"Flux:{u}:td", args.invalid_ratio),
                args.iters, args.estimator_seed,
                flux=_flux_for_universe(d, flux_ratio, u)).ravel(order="C")
            xs.append(x); labels.append(f"flux{u}"); kinds.append("flux")
            print(f"[blockunit] flux {u} done", flush=True)
            _atomic_savez(args.out, xs=np.array(xs), labels=np.array(labels, dtype=object),
                          estimator_seed=np.int64(args.estimator_seed),
                          draw_seed=np.int64(args.draw_seed),
                          est_seed_offset_declared=np.int64(_OFF_DECLARED),
                          est_seed_offset=np.int64(_OFF_VALUE),
                          flux_normalized=np.int64(1),
                          kinds=np.array(kinds, dtype=object))
    print(f"[blockunit] wrote {args.out}: {len(xs)} units")
    # THE COMPLETION RECORD IS LAST. It matters more on this arm than on any other: `_atomic_savez`
    # runs after EVERY unit, so a task killed at the 12 h wall leaves a SHORT slab at the declared
    # name that `np.load` reads without complaint. The presence of the file says nothing about
    # whether the task finished; this record is the only thing that does, and phase 3 requires it.
    z_record_completion(z_contract, args.out)


def do_combine(args):
    # ⚠ FIRST, BEFORE THE BANK LOADS AND BEFORE THE CV RE-UNFOLD. This block used to sit
    # after the CV execution, so a glob mismatch was reported only after paying for a
    # 5-iteration LightGBM re-unfold over the 5D bank -- the expensive part of a 3 h job --
    # and the comment below claimed it ran "before any content is read", which was true of
    # SLAB content and read as if it were first. It needs nothing but `args`.
    # POPULATION IDENTITY, BEFORE ANY CONTENT IS READ. Declared per arm and checked in both
    # directions; see `check_slab_population` for what the content checks below already cover and
    # for the one case they do not. Both declarations are OPTIONAL, and the flags written into the
    # product say whether each ran -- a required flag would make the two pre-existing `--combine`
    # launchers refuse themselves, and a guard that fires on every correct run is not a guard.
    # THE OPERAND IS CHECKED BEFORE IT IS USED. A declaration with no glob to compare it against
    # used to reach `glob.glob(None)` and die as a TypeError -- a real refusal reported as a crash,
    # which is the wrong diagnosis of a right refusal.
    #
    # READ WITH `getattr`, AND THE DEFAULT IS THE REFUSING DIRECTION. `do_combine` is called
    # programmatically from five places in `tests/test_uq_remediation.py` with a hand-built
    # namespace carrying only the attributes it needs -- it does not carry `invalid_ratio` or
    # `flux_universe_file` either -- so a newly REQUIRED attribute breaks every such caller. This
    # is a fallback, and the reason it is safe is the direction it falls in: absent means UNDECLARED,
    # which writes `*_population_declared = 0` into the product, and `z_precursor.check_receipt`
    # REFUSES 0. A caller that omits the flag cannot silently obtain a validated product.
    # THE Z NAMESPACE CONTRACT, FIRST OF ALL. Freshness, the member-axis refusal and the
    # shell/Python layout agreement, all inside this guarded process. When it returns a plan it
    # ALSO supplies the expected file declarations, which is how the launcher stopped needing a
    # `declare-files` CLI call: the arms' populations come from their own `#SBATCH --array` lines,
    # read here, so there is nothing to pass in and nothing to get wrong on the way.
    arm = getattr(args, "z_namespace_arm", None)
    contract = z_namespace_contract(
        args, arm, os.path.dirname(args.out_root) if args.out_root else ".",
        product=args.out_root)
    expected_throw_files = getattr(args, "expected_throw_files", None)
    expected_block_files = getattr(args, "expected_block_files", None)
    if contract is not None:
        plan = contract["plan"]["arms"]
        # The combine reads TWO other arms' namespaces, so both are verified too -- the whole point
        # of (c) is that the reader and the writers agree, and checking only the arm this process
        # writes would leave exactly the mismatch that started this.
        from path_identity import same_dir
        for role, glob_arg, name in (("run", args.combine, "--combine"),
                                     ("block", args.block_slabs, "--block-slabs")):
            want = plan[role]["dir"]
            got = os.path.dirname(glob_arg or "")
            if not same_dir(got, want):
                raise SystemExit(
                    f"[FAIL] {name} reads {got!r} but arm {role!r} of namespace "
                    f"{contract['plan']['namespace']!r} is {want!r}. This is the (c) defect itself: "
                    f"the reader and the writer disagreeing about where products live, and the "
                    f"glob would MATCH whatever is in the wrong directory rather than fail closed.")
        import z_precursor

        code_root = Path(os.environ.get("MNV_CODE_ROOT") or _REPO)
        if not expected_throw_files:
            expected_throw_files = ",".join(z_precursor.declare_arm_files(
                "run", code_root / z_precursor.ARM_LAUNCHERS["run"]))
        if not expected_block_files:
            expected_block_files = ",".join(z_precursor.declare_arm_files(
                "block", code_root / z_precursor.ARM_LAUNCHERS["block"]))
        # ---- PHASE 3 HAS ALREADY RUN, INSIDE THE CONTRACT AND BEFORE THE COMBINE'S CLAIM --------
        # `z_precursor.verify_task_ownership` requires the exact COMPLETED population of every arm
        # this one consumes (`z_precursor.CONSUMED_ARMS`) before it takes the combine task's
        # `O_EXCL` claim. It is reported here rather than re-run: a second call would re-do the
        # same globs, and calling it from here would also put it AFTER the claim, which is the one
        # ordering that breaks -- refusing a combine submitted while the arrays are still draining
        # is the ordinary case, and a claim burned on that refusal makes every later attempt refuse
        # itself as a duplicate.
        # ⚠ IT IS NOT THE SAME CHECK AS `check_slab_population` BELOW. That one asks whether the
        # glob resolved to the declared FILE IDENTITIES; phase 3 asks whether every declared TASK
        # claimed its output and recorded a completion bound to THIS campaign. A population can be
        # exactly identity-complete while a task is still running or died mid-write: `do_blockunits`
        # publishes after every unit, so a killed task leaves a SHORT slab at the declared name
        # that loads cleanly and passes every content check.
        for role, complete in sorted((contract.get("consumed") or {}).items()):
            print(f"[z-campaign] arm {role!r}: {complete['n_tasks']} task(s) COMPLETE with "
                  f"bindings re-read from disk", flush=True)
    if expected_block_files and not args.block_slabs:
        raise SystemExit("[FAIL] --expected-block-files declares a block population but "
                         "--block-slabs names no glob to compare it against")
    if expected_throw_files and not args.combine:
        raise SystemExit("[FAIL] --expected-throw-files declares a throw population but "
                         "--combine names no glob to compare it against")
    throw_pop = (check_slab_population(args.combine, expected_throw_files.split(","),
                                       "throw slab population")
                 if expected_throw_files else None)
    block_pop = (check_slab_population(args.block_slabs, expected_block_files.split(","),
                                       "block slab population")
                 if expected_block_files else None)
    for pop in (throw_pop, block_pop):
        if pop:
            print(f"[population] {pop['label']}: {pop['n_expected']} declared file(s), "
                  f"exact identity match", flush=True)

    d, bands, n_flux = _load_bank(args.bank)
    edges = d["edges"]
    w_truth, w_reco, td_cv = d["w_truth"], d["w_reco"], d["td_w"]

    # CV xsec (reported-bin mask)
    x_cv = _xsec_for_weights(d, edges, w_truth, w_reco, td_cv, args.iters, args.estimator_seed).ravel(order="C")
    # THE SUPPORT AND ITS COMPLEMENT, FROM ONE PLACE. `rep` is still `x_cv > 0` -- the predicate is
    # unchanged, see `cv_support_report`. What changed is that the excluded set is now an object
    # that reaches the product instead of a local that dies at the end of this function.
    cv_support = cv_support_report(x_cv)
    rep = cv_support["mask"]
    base = x_cv[rep]
    nrep = cv_support["n_support"]
    print(f"[combine] reported bins = {nrep} of {cv_support['n_total']} "
          f"(predicate {cv_support['predicate']}; {cv_support['n_zero']} genuinely zero, "
          f"{cv_support['n_negative']} negative)")
    if cv_support["n_zero"]:
        print(f"[combine] genuinely-zero CV bins EXCLUDED from the support, by index: "
              f"{cv_support['zero_indices'].tolist()}", flush=True)
    # THE GENUINE CV EXECUTIONS, kept as objects. There are at most two and the second exists only
    # under `--null`; today the second is reduced to a scalar norm at `:516` and the first survives
    # only masked, as `base`. Both full vectors are persisted below.
    cv_executions = [x_cv]

    # unified covariance over all throws
    slabs = sorted(glob.glob(args.combine))
    if not slabs:
        raise SystemExit(f"no slabs match {args.combine}")
    slab_rows = []
    throw_ids = []
    slab_seeds = set()
    slab_draw_seeds = set()
    unnormalized = []
    for s in slabs:
        z = np.load(s, allow_pickle=True)
        if "estimator_seed" in z.files:
            slab_seeds.add(int(z["estimator_seed"]))
        if "draw_seed" in z.files:
            slab_draw_seeds.add(int(z["draw_seed"]))
        if not _flux_normalized(z):
            unnormalized.append(s)
        xx = np.asarray(z["xs"], dtype=float)
        ids = np.asarray(z["throws"], dtype=int)
        if xx.ndim != 2 or xx.shape[0] != ids.size or xx.shape[1] != x_cv.size:
            raise SystemExit(f"[FAIL] malformed throw slab {s}: xs={xx.shape}, ids={ids.shape}")
        if not np.all(np.isfinite(xx)):
            raise SystemExit(f"[FAIL] non-finite throw output in {s}")
        slab_rows.append(xx)
        throw_ids.extend(ids.tolist())
    if len(throw_ids) != len(set(throw_ids)):
        raise SystemExit("[FAIL] duplicate throw ids across slabs")
    if not args.expected_throws:
        raise SystemExit("[FAIL] --expected-throws LO-HI is required for combine")
    throw_lo, throw_hi = (int(v) for v in args.expected_throws.split("-", 1))
    expected_throw_ids = set(range(throw_lo, throw_hi + 1))
    got_throw_ids = set(throw_ids)
    if got_throw_ids != expected_throw_ids:
        raise SystemExit(f"[FAIL] throw id mismatch: "
                         f"missing={sorted(expected_throw_ids-got_throw_ids)} "
                         f"extra={sorted(got_throw_ids-expected_throw_ids)}")
    X = np.concatenate(slab_rows, axis=0)[:, rep]
    T = X.shape[0]
    C_uni, mean_shift = joint_throw_covariance(X, base)
    print(f"[combine] {T} throws from {len(slabs)} slabs")
    print(f"[combine] joint-throw mean shift: norm={np.linalg.norm(mean_shift):.4e}, "
          f"max|shift|={np.max(np.abs(mean_shift)):.4e}")

    # block-sum covariance from precomputed block-unit slabs (knobs summed as
    # outer(delta); flux averaged then added). Falls back to inline if no slabs.
    C_block = np.zeros((nrep, nrep))
    bslabs = sorted(glob.glob(args.block_slabs)) if args.block_slabs else []
    if not bslabs:
        raise SystemExit(f"no block-unit slabs match {args.block_slabs}; run --blockunits first")
    flux_x = {}
    knob_x = {}
    # EXPLICIT PER-BAND DONOR BINDING -- WHICH FILE SUPPLIED EACH BAND, RECORDED.
    #
    # ⚠ THIS IS PROVENANCE, NOT A DONOR DECISION, AND THE DISTINCTION IS THE WHOLE POINT. Nothing
    # here chooses or changes which file supplies a band: the glob and the labels inside the slabs
    # decide that exactly as before, and this only WRITES DOWN what they decided. `z_assembly.py`
    # carries no donor binding at all and `z_build_path.py` binds only the C_stat/C_ML block
    # source, so today the answer to "which file supplied MaCCQE's endpoints" is not recoverable
    # from any product -- it is a property of whatever the glob happened to match at run time.
    band_donor = {}
    for s in bslabs:
        z = np.load(s, allow_pickle=True)
        if "estimator_seed" in z.files:
            slab_seeds.add(int(z["estimator_seed"]))
        if "draw_seed" in z.files:
            slab_draw_seeds.add(int(z["draw_seed"]))
        if not _flux_normalized(z):
            unnormalized.append(s)
        xx = np.asarray(z["xs"], dtype=float)
        if xx.ndim != 2 or xx.shape[1] != x_cv.size or not np.all(np.isfinite(xx)):
            raise SystemExit(f"[FAIL] malformed/non-finite block slab {s}: {xx.shape}")
        for x, label, kind in zip(xx, z["labels"], z["kinds"]):
            if str(kind) == "knob":
                band, idx = str(label).rsplit(":", 1)
                if idx not in ("0", "1") or idx in knob_x.setdefault(band, {}):
                    raise SystemExit(f"[FAIL] duplicate/malformed knob endpoint {label}")
                knob_x[band][idx] = x[rep]
                # Keyed per ENDPOINT, not per band: the two endpoints of one band could come from
                # different files and a band-level record would silently name only one of them.
                band_donor[f"{band}:{idx}"] = os.path.basename(s)
            elif str(kind) == "flux":
                text = str(label)
                if not text.startswith("flux") or not text[4:].isdigit():
                    raise SystemExit(f"[FAIL] malformed flux block label {label}")
                flux_id = int(text[4:])
                if flux_id in flux_x:
                    raise SystemExit(f"[FAIL] duplicate flux block universe {flux_id}")
                flux_x[flux_id] = x[rep]
                band_donor[f"flux{flux_id}"] = os.path.basename(s)
            else:
                raise SystemExit(f"[FAIL] unknown block kind {kind}")
    if set(knob_x) != set(bands):
        raise SystemExit(f"[FAIL] knob block inventory mismatch: "
                         f"missing={sorted(set(bands)-set(knob_x))} "
                         f"extra={sorted(set(knob_x)-set(bands))}")
    for band in sorted(knob_x):
        if set(knob_x[band]) != {"0", "1"}:
            raise SystemExit(f"[FAIL] {band} block is missing a +/- endpoint: {sorted(knob_x[band])}")
        C_block += mat_covariance(np.stack([knob_x[band]["0"], knob_x[band]["1"]]))
    expected_flux_ids = set(range(n_flux))
    if set(flux_x) != expected_flux_ids:
        raise SystemExit(f"[FAIL] flux block inventory mismatch: "
                         f"missing={sorted(expected_flux_ids-set(flux_x))} "
                         f"extra={sorted(set(flux_x)-expected_flux_ids)}")
    if flux_x:
        C_flux = mat_covariance(np.asarray([flux_x[u] for u in sorted(flux_x)]))
        C_block += C_flux
        print(f"[block] {len(knob_x)} +/- knobs + flux ({len(flux_x)} univ, "
              f"sqrt-tr={np.sqrt(np.trace(C_flux)):.3e}); MAT mean-centered 1/N")
    else:
        print(f"[block] {len(knob_x)} +/- knobs (no flux units); MAT mean-centered 1/N")

    # F2 guard: every throw/block slab must have been produced at the same
    # estimator seed as this combine (--seed), else C_uni/C_block would mix
    # estimator jitter across slabs. Seed is stamped by do_throws/do_blockunits.
    if slab_seeds and slab_seeds != {int(args.estimator_seed)}:
        raise SystemExit(f"[FAIL] slabs carry estimator seed(s) {sorted(slab_seeds)} != "
                         f"--estimator-seed {args.estimator_seed}; refusing mixed-seed combine")
    # DRAW-seed coherence, new with the two-role split. All slabs of one throw ensemble are
    # drawn from `--draw-seed + global_throw_index`, so two draw seeds in one combine means two
    # different ensembles wearing one set of throw ids -- distinct ids do NOT make them coherent.
    if slab_draw_seeds and slab_draw_seeds != {int(args.draw_seed)}:
        raise SystemExit(f"[FAIL] slabs carry draw seed(s) {sorted(slab_draw_seeds)} != "
                         f"--draw-seed {args.draw_seed}; refusing incoherent-ensemble combine")
    # J28 guard: a slab whose flux universes divided by the CV integral must not
    # be folded into a fresh covariance. Correct it with rescale_flux_universes.py
    # (exact, no re-unfold) or re-throw with the current code.
    if unnormalized:
        raise SystemExit(
            f"[FAIL] {len(unnormalized)} slab(s) carry no per-universe flux "
            f"normalization stamp, e.g. {unnormalized[0]}. They were produced "
            "before the J28 fix, so their Flux universes divided by the CV flux "
            "integral. Run rescale_flux_universes.py over them (exact post-hoc "
            "correction, no re-unfold) or regenerate the throws/blocks.")
    if not slab_seeds:
        raise SystemExit(
            "[FAIL] slabs carry no `estimator_seed` stamp; refusing combine. Slabs written "
            "BEFORE the two-role seed split carry a single ambiguous `seed` key instead, and it "
            "is not readable as an estimator seed because the same integer also drove the throw "
            "draw. MIGRATION: regenerate the throws/blocks with the current code, which stamps "
            "`estimator_seed` and `draw_seed` separately. There is deliberately no fallback that "
            "reads `seed` as the estimator seed -- doing so would let a pre-split slab combine "
            "beside a post-split one whose draw seed differs, which is a silent mixed-estimator "
            "covariance.")

    st_uni = float(np.sqrt(np.trace(C_uni)))
    st_block = float(np.sqrt(np.trace(C_block)))
    # Fixed-seed null: this must be exactly zero (within floating tolerance).
    # No scalar trace correction is applied: the stored covariance itself is the
    # mean-centered, fixed-estimator systematic covariance. ML lives only in C_ML.
    null_norm = None
    if args.null:
        x_cv2_full = _xsec_for_weights(d, edges, w_truth, w_reco, td_cv, args.iters,
                                       args.estimator_seed).ravel(order="C")
        # THE SECOND GENUINE CV EXECUTION IS AN OPERAND, NOT A SCALAR. Before this line it was
        # masked and differenced in one expression, so the only trace it ever ran was `null_norm` --
        # and a norm cannot say WHICH bin moved, nor can it be re-checked under a different support.
        cv_executions.append(x_cv2_full)
        x_cv2 = x_cv2_full[rep]
        null_norm = float(np.linalg.norm(x_cv2 - base))
        tol = 1e-12 * max(float(np.linalg.norm(base)), 1.0)
        print(f"\n[null] fixed-seed ||CV2-CV|| = {null_norm:.3e} (tol={tol:.3e})")
        # ⚠ THE COMPARISON BELOW CAN BE INCAPABLE OF FAILING, AND IT MUST SAY SO WHEN IT IS.
        # The tolerance is NOT TOUCHED here: SPEC §6.4 rules that the replacement bound must be
        # "justified by precision and sensitivity controls established before implementation and
        # not chosen from a favourable production result", and §3.7a's routes to such a bound are
        # all closed, so choosing one here would be precisely the prohibited act. What IS fixed is
        # that a pass with astronomical slack was reported indistinguishably from a real pass.
        #
        # THE MECHANISM, and it is §3.1a: `max(..., 1.0)` clamps the tolerance to an ABSOLUTE 1e-12
        # whenever ||base|| < 1, while `null_norm` is an ABSOLUTE difference norm. This CV vector's
        # norm is order 1e-37 (SPEC §6.4), so the clamp makes the bound roughly 1e25 times the
        # scale it is meant to bound -- and on this null comparison the measured slack is about
        # 1e38. Added 2026-09-18 after a source trace established that the two CV executions are
        # LIKE-FOR-LIKE (identical `_xsec_for_weights` arguments, same seed, same process), so the
        # observed 4.452e-14 relative deviation is genuine within-process nondeterminism that this
        # guard passed without comment.
        #
        # Same pattern as `check_dead_containment.py`'s "inert by declaration, not passing on
        # evidence": an empty or unfalsifiable check reports itself as such rather than green.
        _base_norm = float(np.linalg.norm(base))
        _clamped = _base_norm < 1.0
        _slack = (tol / null_norm) if null_norm > 0 else float("inf")
        if _clamped:
            print(f"[null] ⚠ THIS COMPARISON IS NOT SCALE-RELATIVE AND ITS PASS IS INERT. "
                  f"`max(||base||, 1.0)` clamped the tolerance to an absolute {tol:.1e} because "
                  f"||base|| = {_base_norm:.3e} < 1, so the bound is ~{1.0/_base_norm:.1e} times "
                  f"the scale it should bound. Slack against the observed deviation is "
                  f"{_slack:.2e}x, i.e. this check could not have failed. A non-zero relative "
                  f"deviation here is UNDETECTED, not absent -- the relative ratio is "
                  f"{null_norm/_base_norm:.6e}. SPEC §3.1a names the defect and §6.4 rules the "
                  f"replacement bound, which is NOT chosen here because every route to it is open.")
        if null_norm > tol:
            raise SystemExit("[FAIL] CV re-unfold is non-deterministic at the fixed estimator "
                             "seed; the throws cannot be cleanly separated from C_ML "
                             "(this checks CV determinism only; per-slab seed provenance is "
                             "enforced separately below)")

    # ---------------------------------------------------- CAUSE 4: the re-added jitter print ----
    # SPEC §2.4, and `AUTHORIZATION-20260918-d-resource-required-deliverable-path.md` ruling 6/C4.
    # Recovered LINE FOR LINE from `a0cdc019:232-252`, which §2.4 names as the retired source.
    #
    # ⚠ WHAT THE RETIRED CODE ALSO DID, AND WHAT IS DELIBERATELY *NOT* RE-ADDED. It did not stop at
    # a print. It computed
    #     tr_uni_corr = max(tr_uni - jit_trace, 0.0)
    #     st_uni_corr = float(np.sqrt(tr_uni_corr))
    # and printed a "jitter-corrected unified sqrt-trace" and a "corrected ratio". **That
    # subtraction IS cause 4's defect.** §2.4 condition 4 is "the print is print-only, never
    # subtracted", so the QUANTITY and its PRINT come back and the CORRECTION does not. Anyone
    # diffing this against `a0cdc019` will find those three lines missing; they are missing on
    # purpose and this comment is why.
    #
    # ⚠ AND IT IS BEHIND ITS OWN FLAG, NOT `--null`. The jitter quantity needs a SECOND CV unfold at
    # `estimator_seed + 7` -- a different seed from the null's, which re-runs at the SAME seed. If
    # this rode on `--null` every existing caller's `--null` run would silently acquire another full
    # unfold. `SPEC` §5.8b prices that at `<= 0.5764` CPU task-h, so it is a real cost and it is
    # opt-in.
    jit_trace = None
    jit_operands = None
    # ⚠ `getattr`, NOT `args.jitter_print`. This module is driven programmatically as well as
    # from the CLI: `tests/test_z_precursor.py` builds `args` as a `SimpleNamespace`, and 21 of
    # its cases broke the moment a new attribute was read directly. argparse always supplies the
    # flag for a real run; a constructed namespace need not, and a new opt-in flag must not make
    # existing correct callers fail.
    if getattr(args, "jitter_print", False):
        # CONDITION 3, ENFORCED BY A GUARD RATHER THAN BY A ONE-TIME COMPARISON. The stored
        # covariance content is digested BEFORE the jitter block and required identical after, so
        # the value cannot reach the stored covariance by any path -- including an edit made later
        # that reintroduces the subtraction. §2.4 item 4's own prose assigns the guard to
        # condition 3; `SPEC:1237` was amended to agree on 2026-09-18.
        _pre = {"C_uni": _sha256_array(C_uni), "C_block": _sha256_array(C_block)}
        x_cv_jit = _xsec_for_weights(d, edges, w_truth, w_reco, td_cv, args.iters,
                                     args.estimator_seed + 7).ravel(order="C")
        jit_trace = float(np.sum((x_cv_jit[rep] - base) ** 2))
        print(f"\n[cause4] jitter floor ||x_cv(s+7)-x_cv||^2 = {jit_trace:.6e}  "
              f"(= 2*sum sigma_jit^2); sqrt = {np.sqrt(jit_trace):.6e}")
        print(f"[cause4] PRINT-ONLY. No trace correction is computed or applied; the retired "
              f"`tr_uni - jit_trace` is NOT re-added.")
        # CONDITION 2: the operands are THIS build's own, recorded by content digest.
        jit_operands = {
            "estimator_seed": int(args.estimator_seed),
            "jitter_seed": int(args.estimator_seed) + 7,
            "seed_offset": 7,
            "x_cv_sha256": _sha256_array(x_cv),
            "x_cv_jitter_sha256": _sha256_array(x_cv_jit),
            "jit_trace": jit_trace,
            "sqrt_jit_trace": float(np.sqrt(jit_trace)),
            "single_draw": ("ONE draw. `jit_trace` is a one-sample estimate of a variance -- "
                            "E||x_cv2-x_cv1||^2 = 2*sum_bin sigma_jit^2 -- and a single evaluation "
                            "is one realization, not the expectation. SPEC §6.5 retains the "
                            "single-draw referent deliberately: the defect cause 4 names IS a "
                            "single-draw subtraction, so a multi-draw M would measure something "
                            "the defective construction never did."),
            "print_only": True,
            "condition_3_guard": "covariance content digested before and after; equality required",
        }
        _post = {"C_uni": _sha256_array(C_uni), "C_block": _sha256_array(C_block)}
        if _pre != _post:
            raise SystemExit(
                "[FAIL] cause-4 guard: the stored covariance content CHANGED across the jitter "
                f"block.\n  before {_pre}\n  after  {_post}\n§2.4 condition 3 requires that "
                "adding this print does not change the covariance content, and condition 4 that "
                "the value is never subtracted. One of those has been violated.")
        print("[cause4] condition-3 guard PASSED: covariance content digests identical "
              "across the jitter block.")

    # cross term = unified - block (the nonlinear piece block-sum drops)
    C_cross = C_uni - C_block
    st_cross = float(np.sqrt(abs(np.trace(C_cross))))
    du = np.sqrt(np.clip(np.diag(C_uni), 0, None))
    db = np.sqrt(np.clip(np.diag(C_block), 0, None))
    med_ratio = float(np.median(du[db > 0] / db[db > 0]))
    print("\n===== Unified-throw vs block-sum =====")
    print(f"  sqrt-trace  unified={st_uni:.4e}  block={st_block:.4e}  "
          f"ratio={st_uni/st_block:.3f}")
    print(f"  sqrt-trace cross-term (unified-block) = {st_cross:.4e}  "
          f"({100*st_cross/st_block:.1f}% of block)")
    print(f"  per-bin sigma ratio unified/block: median={med_ratio:.3f}")
    print("  (throws and block endpoints share one estimator seed; the joint covariance is "
          "mean-centered and its mean shift is reported separately. ratio>>1 => the unfolding combines bands NONLINEARLY and "
          "the block-sum underestimates; ratio~1 => block-sum is a good approximation.)")

    if args.out_root:
        import ROOT
        os.makedirs(os.path.dirname(args.out_root) or ".", exist_ok=True)
        fo = ROOT.TFile.Open(args.out_root, "RECREATE")
        for name, M in [("C_unified", C_uni), ("C_blocksum", C_block), ("C_cross", C_cross)]:
            h = ROOT.TH2D(name, name, nrep, 0, nrep, nrep, 0, nrep)
            for i in range(nrep):
                for k in range(nrep):
                    h.SetBinContent(i + 1, k + 1, float(M[i, k]))
            h.Write()
        ROOT.TParameter("double")("sqrt_tr_unified", st_uni).Write()
        ROOT.TParameter("double")("sqrt_tr_block", st_block).Write()
        ROOT.TParameter("double")("joint_mean_shift_norm", float(np.linalg.norm(mean_shift))).Write()
        # NULL-AS-ABSENT, closed 2026-08-11 (quarantine cause 4). `fixed_seed_null_norm` is still
        # written only when the check ran -- a number nobody measured must not be invented -- but
        # `fixed_seed_null_checked` is now written UNCONDITIONALLY beside it. Without that flag, a
        # product built without `--null` carries no null key at all, and a downstream criterion phrased
        # as "the null norm is not large" PASSES ON IT VACUOUSLY: absence is indistinguishable from
        # zero. The flag makes "nobody checked" a readable state rather than an inference from a
        # missing key, so a consumer can fail closed on `checked == 0`.
        ROOT.TParameter("int")("fixed_seed_null_checked", 1 if null_norm is not None else 0).Write()
        if null_norm is not None:
            ROOT.TParameter("double")("fixed_seed_null_norm", null_norm).Write()
        ROOT.TParameter("int")("n_throws", T).Write()
        # ITEM 4. Before the two-role split this writer stamped NO seed at all, so a re-seeded
        # covariance was indistinguishable from the original in its own product (BEN-246): the
        # seed census could not reach the artifact it graded. Both roles are written, separately,
        # because "the seed" is not a well-formed field on this product any more.
        ROOT.TParameter("int")("estimator_seed", int(args.estimator_seed)).Write()
        ROOT.TParameter("int")("draw_seed", int(args.draw_seed)).Write()
        # OFFSET PROVENANCE (lane D, 2026-08-18). The seed alone cannot say whether this product came from a
        # HOOKED launcher: an unhooked leg stamps its BASELINE, indistinguishable from a deliberate k=0
        # anchor member. Two keys, not a sentinel -- declared=0 means nothing can be concluded.
        ROOT.TParameter("int")("est_seed_offset_declared", int(_OFF_DECLARED)).Write()
        ROOT.TParameter("int")("est_seed_offset", int(_OFF_VALUE)).Write()
        hs = ROOT.TH1D("hJointMeanShift", "joint throw mean minus CV", nrep, 0, nrep)
        for i, value in enumerate(mean_shift):
            hs.SetBinContent(i + 1, float(value))
        hs.Write()
        # ---- THE SUPPORT MASK AND THE GENUINE CV EXECUTIONS, IN THE ARTIFACT ------------------
        # `BEN-450`'s repaired shape, transferred from `eavailW_covariance.write_ew_outputs:116-124`
        # WITH its condition rather than only its form: the COUNTS are written UNCONDITIONALLY
        # INCLUDING ZERO, the SET is written as an INDEX-ALIGNED MASK, and `n_cv_executions` is a
        # flag with TWO REACHABLE VALUES (1 without `--null`, 2 with it) rather than a literal 1 on
        # the only path -- which is the vacuous form lane D made us delete from that same writer.
        #
        # ⚠ `hCvSupportMask` IS OVER `n_total` BINS, NOT `nrep`. Every other histogram in this file
        # is `nrep x nrep`, i.e. indexed in the SUPPORT. A mask indexed in the support would be
        # all-ones by construction -- it would be the vacuous flag again, in array form. The mask's
        # whole content is the bins the support does NOT contain, so it must be indexed in the
        # BINNING. Bin i is 1 iff bin i of the binning is in the support.
        n_total = int(cv_support["n_total"])
        ROOT.TParameter("int")("n_cv_bins_total", n_total).Write()
        ROOT.TParameter("int")("n_cv_support", int(cv_support["n_support"])).Write()
        ROOT.TParameter("int")("n_cv_genuine_zero", int(cv_support["n_zero"])).Write()
        ROOT.TParameter("int")("n_cv_negative", int(cv_support["n_negative"])).Write()
        ROOT.TNamed("cv_support_predicate", cv_support["predicate"]).Write()
        hmask = ROOT.TH1I("hCvSupportMask",
                          "1 = CV bin is in the reported support (" + cv_support["predicate"] + ")",
                          n_total, 0, n_total)
        for i in np.nonzero(cv_support["mask"])[0]:
            hmask.SetBinContent(int(i) + 1, 1)
        hmask.Write()
        # The EXECUTIONS themselves, unmasked. `n_cv_executions` says how many of `hCvExecution*`
        # exist, so a consumer reads a count rather than probing for keys.
        ROOT.TParameter("int")("n_cv_executions", len(cv_executions)).Write()
        for k, vector in enumerate(cv_executions):
            he = ROOT.TH1D(f"hCvExecution{k}",
                           f"genuine CV execution {k} over all {n_total} bins, unmasked",
                           n_total, 0, n_total)
            for i, value in enumerate(np.asarray(vector, float).ravel(order="C")):
                he.SetBinContent(i + 1, float(value))
            he.Write()
        # RUN, BANK AND CODE PROVENANCE beside the operand. The seed provenance at `:569-575` above
        # already says WHICH seeds; these say which BANK and which CODE produced the mask, which is
        # what makes the mask re-derivable rather than merely present.
        prov = code_provenance()
        ROOT.TNamed("cv_code_revision", prov["code_revision"]).Write()
        ROOT.TNamed("cv_producer_file", prov["producer_file"]).Write()
        ROOT.TNamed("cv_producer_sha256", prov["producer_sha256"]).Write()
        ROOT.TNamed("cv_bank_path", os.path.abspath(args.bank)).Write()
        ROOT.TNamed("cv_bank_cv_sha256", _bank_cv_digest(args.bank)).Write()
        # POPULATION-VALIDATION FLAGS. Two reachable values each, because both declarations are
        # optional -- same condition as `fixed_seed_null_checked` at `:561` and NOT the vacuous
        # literal-1 form. 0 means the glob's file identities were never declared, so this product
        # cannot say the population was the one its own run produced. `z_precursor.check_receipt`
        # refuses 0 for the precursor; a 4D combine may legitimately carry 0.
        ROOT.TParameter("int")("throw_population_declared", 1 if throw_pop else 0).Write()
        ROOT.TParameter("int")("block_population_declared", 1 if block_pop else 0).Write()
        ROOT.TParameter("int")("n_throw_files_declared",
                               int(throw_pop["n_expected"]) if throw_pop else 0).Write()
        ROOT.TParameter("int")("n_block_files_declared",
                               int(block_pop["n_expected"]) if block_pop else 0).Write()
        # PER-BAND DONOR BINDING, in the artifact. One `TNamed` per endpoint rather than one
        # serialized blob: a blob needs a parser, and a consumer asking "which file supplied
        # MaCCQE:1" should be able to read one key. The COUNT is written beside them so a consumer
        # can tell a truncated set from a complete one -- the same reason the support count is
        # written beside the support mask.
        ROOT.TParameter("int")("n_band_donors", len(band_donor)).Write()
        for endpoint in sorted(band_donor):
            ROOT.TNamed(f"band_donor_{endpoint.replace(':', '_')}",
                        band_donor[endpoint]).Write()
        fo.Close()
        print(f"[combine] wrote {args.out_root}")
        # ---- (f) THE RECEIPT, STRICTLY AFTER `Close()` --------------------------------------
        # AFTER, AND THE ORDERING IS THE CONTENT. `z_precursor.write_receipt` re-opens the file
        # from disk, digests it and refuses if it is absent, empty or unreadable -- a `TFile` is
        # finalized by `Close()` and nothing before this line could have observed that. It is
        # NOT in a `finally`: a receipt emitted on the failure path would assert a completion
        # that did not happen, and there is deliberately no `os._exit` anywhere on this path,
        # because a record written from a bypassed `finally` is the same defect wearing a handler.
        if getattr(args, "z_receipt", None):
            import z_precursor

            z_precursor.write_receipt(
                product=args.out_root, out_path=args.z_receipt, arm="combine",
                namespace=os.environ.get(z_precursor.NAMESPACE_ENV, ""),
                code_root=os.environ.get("MNV_CODE_ROOT"),
                extra=z_precursor.producer_provenance(
                    bank=args.bank,
                    population_declared=",".join(
                        r for r, ok in (("throw", bool(throw_pop)), ("block", bool(block_pop)))
                        if ok)))
            print(f"[combine] receipt written AFTER the product: {args.z_receipt}")
        # AND THE CAMPAIGN'S OWN COMPLETION RECORD, which is a different object from `--z-receipt`
        # even though both describe this file. `--z-receipt` is the path the LAUNCHER names, and it
        # carries the combine's population declarations; this one is keyed by (arm, task id) inside
        # the campaign and is what closes the combine task's claim. Keeping both leaves the
        # launcher's pre-existing contract untouched.
        z_record_completion(contract, args.out_root)
    return {
        "C_unified": C_uni,
        "C_blocksum": C_block,
        "C_cross": C_cross,
        "mean_shift": mean_shift,
        "x_cv_reported": base,
        "throw_ids": np.asarray(throw_ids, dtype=int),
        "fixed_seed_null_norm": null_norm,
        # Same reason as the ROOT stamp above: a consumer of this dict must be able to distinguish
        # "checked and zero" from "not checked", and `None` alone invites `or 0.0`.
        "fixed_seed_null_checked": null_norm is not None,
        # Same reason as the ROOT stamps: an in-process consumer must be able to tell WHICH
        # estimator seed produced this covariance without re-reading the slabs.
        "estimator_seed": int(args.estimator_seed),
        "draw_seed": int(args.draw_seed),
        "est_seed_offset_declared": int(_OFF_DECLARED),
        "est_seed_offset": int(_OFF_VALUE),
        # THE SAME OPERAND THE ROOT FILE CARRIES. An in-process consumer -- and every local
        # integration test -- must read the mask and the executions from the producer rather than
        # rebuild them, or the test's fixture would be derived from the rule it is checking.
        # `cv_support_mask` is index-aligned to the BINNING, not to the support; see the ROOT block.
        "cv_support_mask": cv_support["mask"],
        "cv_support_predicate": cv_support["predicate"],
        "n_cv_bins_total": int(cv_support["n_total"]),
        "n_cv_support": int(cv_support["n_support"]),
        "n_cv_genuine_zero": int(cv_support["n_zero"]),
        "n_cv_negative": int(cv_support["n_negative"]),
        "cv_genuine_zero_indices": cv_support["zero_indices"],
        "cv_negative_indices": cv_support["negative_indices"],
        "cv_executions": [np.asarray(v, float) for v in cv_executions],
        "n_cv_executions": len(cv_executions),
        "bank_path": os.path.abspath(args.bank),
        "bank_cv_sha256": _bank_cv_digest(args.bank),
        "throw_population_declared": bool(throw_pop),
        "block_population_declared": bool(block_pop),
        # PROVENANCE, NOT A DECISION: endpoint label -> the basename that supplied it. Nothing in
        # this function chooses a donor; this records the choice the glob and the labels made.
        "band_donor": dict(band_donor),
        "n_band_donors": len(band_donor),
        "throw_population": throw_pop,
        "block_population": block_pop,
        **code_provenance(),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--bank", default="bank_uthrow")
    ap.add_argument("--flux-universe-file",
                    default=f"{_DATA_ROOT}/2d-unfolding/baseline_flux/"
                            "flux_integral_universes_MEFHC.root",
                    help="ROOT (hFluxCV/hFluxUniv) per-PPFX flux integrals, used to "
                         "divide each Flux universe by its own Phi_u. Only consulted "
                         "when the bank carries no flux_univ_ratio.npy.")
    ap.add_argument("--throws", type=int, default=0, help="number of throws this task")
    ap.add_argument("--throw-offset", type=int, default=0)
    # THE TWO-ROLE SPLIT (gate 1). `--seed` is GONE, not aliased: a single flag setting both
    # roles is the dual-role field under a new name, which is the defect this change exists to
    # remove. Both replacements are REQUIRED with NO default -- a default on either one
    # re-creates a population of call sites that silently inherit it, and four of those were
    # `--combine` launchers where the estimator seed is compared against archived slab stamps.
    #
    # DAY-ONE IDENTITY: pass `--draw-seed 1000 --estimator-seed 1000` to reproduce every
    # pre-split product bit-for-bit. Before the split a single `--seed 1000` drove both roles,
    # so 1000/1000 IS the archive's configuration -- see nd-unfolding/unified_throw_cov.py
    # history and docs/orchestration/SCOPE-20260818-gate1-seed-separation-two-keys.md.
    #
    # INVARIANT, load-bearing and cited from seven places as a BEHAVIOUR claim: the throw draw
    # is `--draw-seed + <global throw index>`, so regeneration is bit-reproducible per throw.
    # Setting `--draw-seed` to anything other than 1000 VOIDS the regenerability of every
    # archived slab and voids validate_rescale_identity.py's premise, which relies on a given
    # global throw index reproducing the same knob draws and flux universe.
    ap.add_argument("--draw-seed", type=int, required=True,
                    help="seed for the SYSTEMATIC THROW DRAW (knob gaussians + flux universe "
                         "choice); the realization for global throw j is --draw-seed + j. "
                         "Pass 1000 to reproduce archived products.")
    ap.add_argument("--jitter-print", action="store_true",
                    help="CAUSE 4 (SPEC §2.4): re-add the retired jitter print. Computes a SECOND "
                         "CV unfold at estimator_seed + 7 and prints "
                         "||x_cv(s+7) - x_cv||^2. PRINT-ONLY -- no trace correction is computed "
                         "or applied, and a guard requires the stored covariance content to be "
                         "unchanged across the block. Opt-in because the extra unfold is a real "
                         "cost (SPEC §5.8b: <= 0.5764 CPU task-h).")
    ap.add_argument("--estimator-seed", type=int, required=True,
                    help="seed for the UNFOLDING ESTIMATOR, held fixed across all throws, "
                         "block units and the CV so that ML variation stays in C_ML and does "
                         "not leak into C_syst. Pass 1000 to reproduce archived products.")
    ap.add_argument("--iters", type=int, default=5)
    ap.add_argument("--out", default="uthrow_slab.npz")
    ap.add_argument("--combine", default=None, help="glob of throw slab npzs to aggregate")
    ap.add_argument("--block-slabs", default=None, help="glob of block-unit slabs (combine)")
    ap.add_argument("--expected-throws", default=None,
                    help="required exact throw-ID range LO-HI for combine")
    # FILE IDENTITIES, a different object from the ID range above. `--expected-throws` is a claim
    # about the throw ids INSIDE the slabs; these are claims about WHICH FILES the glob resolved to.
    # An inventory-complete population from another campaign satisfies the first and fails these.
    ap.add_argument("--expected-throw-files", default=None,
                    help="(combine) comma-separated exact BASENAMES the --combine glob must "
                         "resolve to. Both directions: a missing member and an undeclared "
                         "(stale/foreign) member each refuse. No globs or ranges accepted.")
    ap.add_argument("--expected-block-files", default=None,
                    help="(combine) comma-separated exact BASENAMES the --block-slabs glob must "
                         "resolve to. Same both-direction check as --expected-throw-files.")
    ap.add_argument("--blockunits", action="store_true", help="producer for block-sum units")
    ap.add_argument("--block-knobs", default="all", help="all|csv of knob bands")
    ap.add_argument("--block-flux", default=None, help="flux index range LO-HI (inclusive)")
    ap.add_argument("--null", action="store_true",
                    help="(combine) repeat the CV at the identical seed and require a null result")
    ap.add_argument("--invalid-ratio", choices=("error", "neutral"), default="error",
                    help="policy for zero/non-finite bank ratios; default fails loudly")
    ap.add_argument("--out-root", default=None)
    # THE Z PRECURSOR'S NAMESPACE CONTRACT, ENFORCED IN-PROCESS. Optional, and absent it changes
    # nothing -- every archive reproduction path is untouched. See `z_namespace_contract` and
    # `z_precursor.enforce_namespace_contract` for why this is a flag on the producer rather than a
    # CLI step in the launcher: ruling 21 pins the launchers' python3 invocations, an unclassified
    # one is a violation, and this module is not eligible to be a declared preflight tool.
    ap.add_argument("--z-namespace-arm", default=None, choices=("run", "block", "combine"),
                    help="enforce the Z-precursor namespace contract for this arm: require "
                         "membership of the namespace's campaign and EXCLUSIVE OWNERSHIP of this "
                         "task's output (permitting correctly bound siblings, refusing foreign "
                         "artifacts, duplicate execution and overwrites), refuse a declared "
                         "member-axis offset, require the launcher's path expression to agree "
                         "with z_precursor.ARM_LAYOUT, derive the expected slab populations from "
                         "the arms' own #SBATCH lines, and -- for the combine -- require the "
                         "exact COMPLETED population with its bindings. Freshness itself now "
                         "belongs to `z_precursor.py campaign-init`, which establishes the "
                         "namespace atomically; a per-invocation emptiness check refused every "
                         "array task after the first. Inert unless MNV_Z_PRECURSOR_NS is set.")
    ap.add_argument("--z-receipt", default=None,
                    help="(combine) write a z_precursor run receipt to this path AFTER the ROOT "
                         "file is closed and reopened. Refuses if the product did not land.")
    args = ap.parse_args()
    if args.combine:
        do_combine(args)
    elif args.blockunits:
        do_blockunits(args)
    elif args.throws > 0:
        do_throws(args)
    else:
        ap.error("pass --throws N, --blockunits, or --combine GLOB")


if __name__ == "__main__":
    main()
