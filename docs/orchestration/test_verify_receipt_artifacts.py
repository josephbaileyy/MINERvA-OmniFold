#!/usr/bin/env python3
"""Arms for `verify_receipt_artifacts.py`, each in the direction the guard acts.

WHY THIS FILE EXISTS. The instrument shipped with a self-test and a historical-cases arm but no
suite, and it went FAIL-OPEN when the canonical checkout moved on 2026-08-25: `REPO_PREFIXES` was a
one-element tuple naming the old checkout, so an absolute path under the new one was never
normalised, never matched `AREA`, and was silently not checked. Nothing failed. The defect was found
by reading the constant, not by anything going red -- which is the signature of a missing arm.

WHAT AN ARM MEANS HERE. Every requirement gets one arm that FIRES on bad input and one that stays
SILENT on good input, plus the opposite-direction arm where that is meaningful. An arm that only
ever passes is not evidence: `test_negative_control_*` restores the pre-repair behaviour and asserts
the firing arms GO RED, so this suite can be shown to be capable of failing.

Run: python3 -m unittest discover -s docs/orchestration -p 'test_verify_receipt_artifacts.py'
"""
import copy
import importlib.util
import inspect
import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))


def _load():
    spec = importlib.util.spec_from_file_location(
        "vra_under_test", os.path.join(HERE, "verify_receipt_artifacts.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


V = _load()

# ---- ONE whole-corpus collection, shared (D02 steps A and B, DIR-OK-CI-SPEED-ORDER-1220, infra-247).
# Measured 2026-12-20 on FLEET slot 1 (pytest --durations): one whole-corpus scan costs ~27.5 s, and this file ran 14:
# six on identical inputs (test_scan_of_the_real_corpus_is_clean, the three main() calls in test_exit_codes,
# test_real_corpus_matches_the_pinned_unresolved_inventory, test_the_real_corpus_counts_thirty_three_exemptions) and
# eight that differ only in EXEMPT_BARE (_findings_without). Since step B the checker splits the scan into
# collect() (classify every citation, NO pins) and apply(collected, pins), and the pins are a pure filter in apply(). So
# the memo sits on V.collect: every scan_full() at the committed pins, AND every pin-removal scan, applies its pins to
# ONE collection.
# The memo serves a call only when rev is None and the module is PRISTINE: every attribute is the very object it was
# at load. So a test that patches what collect() reads (normalise, EXT/PATHLIKE, resolving_path_citation,
# HISTORICAL_REPO_PREFIXES) always gets a real collection. Left out of that identity check: collect itself (patched
# here); EXEMPT_BARE, which collect() never reads (only apply(), is_exempt and self_test name it -- MemoGuards pins
# that); and UNRESOLVED_COUNT/UNRESOLVED_SHA256, which only main() reads, after the scan. The module's one mutable
# global, _PREFIX_CACHE, is a memo of repo_prefixes(root); NegativeControl restores it, and MemoGuards pins that it is
# still the only one. LiveCrossCheck keeps one REAL collection per pin-removal test class (the director's condition).
_REAL_COLLECT = V.collect
_NOT_IDENTITY_CHECKED = frozenset({"collect", "EXEMPT_BARE", "UNRESOLVED_COUNT", "UNRESOLVED_SHA256"})
_PRISTINE = {k: v for k, v in vars(V).items() if k not in _NOT_IDENTITY_CHECKED}
_MEMO = {}


def _pristine():
    now = {k: v for k, v in vars(V).items() if k not in _NOT_IDENTITY_CHECKED}
    return now.keys() == _PRISTINE.keys() and all(now[k] is v for k, v in _PRISTINE.items())


def _memo_collect(rev=None, root=None):
    if rev is not None or not _pristine():
        return _REAL_COLLECT(rev=rev, root=root)
    if root not in _MEMO:
        _MEMO[root] = _REAL_COLLECT(rev=None, root=root)
    return copy.deepcopy(_MEMO[root])   # callers may mutate their result; the memo must not see it


def setUpModule():
    V.collect = _memo_collect


def tearDownModule():
    V.collect = _REAL_COLLECT


# The checker's own functions as loaded, BEFORE setUpModule swaps collect for the memo.
_FUNCS = {k: v for k, v in vars(V).items() if inspect.isfunction(v) and v.__module__ == V.__name__}


def _code_names(code):
    """Global and attribute names a function's CODE uses (docstrings and comments excluded), nested functions included."""
    names = set(code.co_names)
    for const in code.co_consts:
        if inspect.iscode(const):
            names |= _code_names(const)
    return names


def _names_in(*globals_):
    """The checker's functions whose code names any of `globals_`."""
    return sorted(k for k, fn in _FUNCS.items() if _code_names(fn.__code__) & set(globals_))


class MemoGuards(unittest.TestCase):
    """The memo's safety argument, as arms that can fail. No real scan: a counting stub stands in for collect."""

    def setUp(self):
        global _REAL_COLLECT
        self.saved_real, self.saved_memo = _REAL_COLLECT, dict(_MEMO)
        self.calls = []
        _REAL_COLLECT = lambda rev=None, root=None: self.calls.append((rev, root)) or {"n_receipts": 1, "per_receipt": [
            ("r.json", "d" * 64, [("a.npz", False)], [("x.out", "MISSING", "dir/x.out")])]}
        _MEMO.clear()

    def tearDown(self):
        global _REAL_COLLECT
        _REAL_COLLECT = self.saved_real
        _MEMO.clear()
        _MEMO.update(self.saved_memo)

    def test_a_pristine_module_collects_once(self):
        a, b = V.scan_full(root=REPO), V.scan_full(root=REPO)
        self.assertEqual(1, len(self.calls))
        self.assertEqual(a, b)
        c = V.collect(root=REPO)
        c["per_receipt"].append("mutated by a caller")
        self.assertEqual(1, len(V.collect(root=REPO)["per_receipt"]), "a caller's mutation reached the memo")

    def test_a_pin_removal_is_served_from_the_memo_and_still_filters(self):
        pin = ("r.json", "d" * 64, "x.out")
        saved = V.EXEMPT_BARE
        try:
            V.EXEMPT_BARE = frozenset(saved | {pin})
            exempted = V.scan_full(root=REPO)
            V.EXEMPT_BARE = saved
            plain = V.scan_full(root=REPO)
        finally:
            V.EXEMPT_BARE = saved
        self.assertEqual(1, len(self.calls))
        self.assertEqual(1, len(exempted["findings"]))       # only the named artifact
        self.assertEqual(2, len(plain["findings"]))          # the named artifact and the MISSING bare citation
        self.assertEqual({"EXEMPT": 1}, exempted["bare_states"])

    def test_a_patched_input_bypasses_the_memo(self):
        V.collect(root=REPO)
        saved = V.normalise
        try:
            V.normalise = lambda p, root=None: p
            V.collect(root=REPO)
        finally:
            V.normalise = saved
        self.assertEqual(2, len(self.calls), "a patched normalise was served from the memo")

    def test_a_rev_collection_is_never_memoised(self):
        V.collect(rev="HEAD", root=REPO)
        V.collect(rev="HEAD", root=REPO)
        self.assertEqual(2, len(self.calls))

    def test_the_pins_read_after_the_scan_do_not_bypass_it(self):
        V.collect(root=REPO)
        saved = V.UNRESOLVED_SHA256
        try:
            V.UNRESOLVED_SHA256 = "0" * 64
            V.collect(root=REPO)
        finally:
            V.UNRESOLVED_SHA256 = saved
        self.assertEqual(1, len(self.calls))

    def test_only_main_reads_the_unresolved_pins(self):
        self.assertEqual(["main"], _names_in("UNRESOLVED_COUNT", "UNRESOLVED_SHA256"))

    def test_collect_reads_no_pin(self):
        """EXEMPT_BARE may leave the identity check only while collect() and what it calls never name it."""
        self.assertEqual(["apply", "is_exempt", "self_test"], _names_in("EXEMPT_BARE"))
        self.assertEqual(["self_test"], _names_in("is_exempt"))
        self.assertIn("collect", _FUNCS, "the guard must inspect the REAL collect, not the memo")
        self.assertFalse(_code_names(_FUNCS["collect"].__code__) & {"EXEMPT_BARE", "is_exempt", "apply"})

    def test_prefix_cache_is_the_only_mutable_global(self):
        mutable = sorted(k for k, v in vars(V).items()
                         if not k.startswith("__") and isinstance(v, (dict, list, set, bytearray)))
        self.assertEqual(["_PREFIX_CACHE"], mutable, "a new mutable global: decide whether the memo must compare it")


OLD_CHECKOUT = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/"
AREA = "docs/orchestration/state/"
LEAF = "PROBE_OBJECT.npz"
REL = AREA + LEAF


def receipt(*paths):
    """A receipt naming these artifact paths, in the shape a real one uses."""
    return json.dumps({"artifacts": [{"path": p} for p in paths]})


class Normalisation(unittest.TestCase):
    """The prefix set is DERIVED, and the derivation is what the repair is."""

    def test_current_checkout_normalises(self):
        """FIRES on the defect: an absolute path under the CURRENT checkout must go repo-relative.

        This is the arm the shipped instrument failed. It is written against `repo_root()` rather
        than a literal, so it keeps testing the live checkout after the next redesignation instead
        of pinning today's answer.
        """
        absolute = os.path.join(V.repo_root(), REL)
        self.assertEqual(V.normalise(absolute), REL)

    def test_historical_checkout_still_normalises(self):
        """REGRESSION: receipts already committed name the old checkout. Repairing the new path
        must not stop checking the old one."""
        self.assertEqual(V.normalise(OLD_CHECKOUT + REL), REL)

    def test_unlisted_checkout_normalises_via_marker(self):
        """A checkout nobody enumerated -- a worktree, a fresh clone, the next move -- still
        normalises. The point of the repair is to stop maintaining a list that rots silently."""
        self.assertEqual(V.normalise("/some/unlisted/clone/" + REL), REL)

    def test_relative_path_is_untouched(self):
        """SILENT on good input: an already-relative path is returned unchanged."""
        self.assertEqual(V.normalise(REL), REL)

    def test_absolute_path_outside_the_area_is_untouched(self):
        """OPPOSITE DIRECTION. The marker fallback must not drag in paths that are not in the
        deliverable area. A cluster product stays absolute, so `named_artifacts` drops it -- which
        is the behaviour the instrument's docstring justifies at length (349 of 351 named paths are
        cluster products that are not supposed to be in git)."""
        product = "/pscratch/sd/j/josephrb/k0r2/runs/somewhere/unified_throw_cov_5d.root"
        self.assertEqual(V.normalise(product), product)
        self.assertTrue(V.normalise(product).startswith("/"))

    def test_marker_does_not_match_a_lookalike_directory(self):
        """OPPOSITE DIRECTION. `.../not-docs/orchestration/state/` is a different directory and the
        marker must not treat it as the deliverable area."""
        look = "/x/not-docs/orchestration/state/" + LEAF
        self.assertTrue(V.normalise(look).startswith("/"),
                        "a lookalike directory was normalised into the checked area")

    def test_longest_prefix_wins(self):
        """Prefixes are sorted longest-first, so a nested checkout is not stripped by a shorter
        prefix that also matches."""
        prefixes = V.repo_prefixes()
        self.assertEqual(list(prefixes), sorted(prefixes, key=len, reverse=True))


class Extraction(unittest.TestCase):
    """`named_artifacts` is where normalisation has its effect."""

    def test_current_checkout_path_is_extracted(self):
        """FIRES: the whole point. Before the repair this returned an empty set."""
        absolute = os.path.join(V.repo_root(), REL)
        self.assertIn(REL, V.named_artifacts(receipt(absolute)))

    def test_historical_checkout_path_is_extracted(self):
        self.assertIn(REL, V.named_artifacts(receipt(OLD_CHECKOUT + REL)))

    def test_cluster_product_is_not_extracted(self):
        """SILENT on good input: the deliverable-area scoping is preserved."""
        product = "/pscratch/sd/j/josephrb/k0r2/runs/x/unified_throw_cov_5d.root"
        self.assertEqual(V.named_artifacts(receipt(product)), set())

    def test_non_artifact_extension_is_not_extracted(self):
        """SILENT: a .md path in the area is not a deliverable artifact."""
        self.assertEqual(V.named_artifacts(receipt(AREA + "notes.md")), set())


class FurtherExtension(unittest.TestCase):
    """2026-12-08 (#1845): an artifact extension followed by a further extension names a DIFFERENT file."""

    def test_a_log_txt_is_not_a_log(self):
        """SILENT: the staging tables' tracked htar log, `...log.txt`, is not an untracked `.log`."""
        self.assertEqual(V.named_artifacts(receipt(AREA + "x/logs/htar-f0b.log.txt")), set())
        self.assertEqual(V.bare_citations(json.dumps({"s": "htar-f0b.log.txt"})), set())

    def test_sidecars_are_not_the_artifact(self):
        for t in ("nuwro.root.par", "W.npz.done", "interim.npz.manifest.json", "a.root.partial.host.1"):
            self.assertEqual(V.bare_citations(json.dumps({"s": t})), set(), t)

    def test_the_artifact_itself_still_fires(self):
        """FIRES: a plain name, a name at a sentence end, and a name before a comma are still citations."""
        self.assertIn(AREA + "x/logs/htar-f0b.log", V.named_artifacts(receipt(AREA + "x/logs/htar-f0b.log")))
        self.assertEqual(V.bare_citations(json.dumps({"s": "see run.out. Then W.npz, done"})), {"run.out", "W.npz"})

    def test_negative_control_the_old_pattern_reads_the_prefix(self):
        """Prove the arms above can fail: with the old trailing `\\b` alone, `htar-f0b.log.txt` yields `htar-f0b.log`."""
        saved = V.PATHLIKE
        try:
            V.PATHLIKE = re.compile(r"(?<![%\w./\-])[\w./\-]+(?:" + "|".join(re.escape(e) for e in V.EXT) + r")\b")
            self.assertEqual(V.bare_citations(json.dumps({"s": "htar-f0b.log.txt"})), {"htar-f0b.log"})
            self.assertIn(AREA + "x/logs/htar-f0b.log", V.named_artifacts(receipt(AREA + "x/logs/htar-f0b.log.txt")))
        finally:
            V.PATHLIKE = saved
        self.assertEqual(V.bare_citations(json.dumps({"s": "htar-f0b.log.txt"})), set())


class SelfTestAndHistory(unittest.TestCase):
    """The instrument's own controls must survive the repair."""

    def test_self_test_control_still_fires(self):
        self.assertTrue(V.self_test(REPO)["control_fires"])

    def test_scan_of_the_real_corpus_is_clean(self):
        """The repair must not invent findings on the committed corpus. Measured before the change:
        0 missing. If this goes red, the marker fallback is over-broad."""
        findings, n_receipts, _ = V.scan(root=REPO)
        self.assertGreater(n_receipts, 0, "no receipts scanned -- the fixture, not the corpus")
        self.assertEqual(findings, [], "repair introduced false positives on the real corpus")


class NegativeControl(unittest.TestCase):
    """Prove this suite can fail. Restore the pre-repair behaviour; the firing arms must go RED."""

    def test_negative_control_prerepair_normalise_breaks_the_firing_arms(self):
        saved_hist = V.HISTORICAL_REPO_PREFIXES
        saved_norm = V.normalise
        saved_cache = dict(V._PREFIX_CACHE)
        try:
            def prerepair(p, root=None):
                for pref in (OLD_CHECKOUT,):
                    if p.startswith(pref):
                        return p[len(pref):]
                return p
            V.normalise = prerepair
            absolute = os.path.join(V.repo_root(), REL)

            self.assertNotEqual(prerepair(absolute), REL,
                                "pre-repair normalise already handled the current checkout -- "
                                "then there was no defect and this whole repair is unmotivated")
            self.assertEqual(V.named_artifacts(receipt(absolute)), set(),
                             "pre-repair extraction should MISS the current-checkout path")
            self.assertEqual(prerepair(OLD_CHECKOUT + REL), REL,
                             "pre-repair did handle the historical prefix")
        finally:
            V.normalise = saved_norm
            V.HISTORICAL_REPO_PREFIXES = saved_hist
            V._PREFIX_CACHE.clear()
            V._PREFIX_CACHE.update(saved_cache)

    def test_suite_is_restored_after_the_negative_control(self):
        """The control mutates module state; if teardown leaked, this arm catches it rather than
        letting a later run report a phantom pass."""
        absolute = os.path.join(V.repo_root(), REL)
        self.assertEqual(V.normalise(absolute), REL)



class BareCitationsAndLogEvidence(unittest.TestCase):
    """KNOWN_ISSUES 48: .out/.err/.log evidence and bare-filename citations must be RESOLVED, and a
    citation that cannot be resolved gets its own non-green state, never a silent green."""

    RCPT = AREA + "probe-receipt.json"
    COMPANION = AREA + "probe-receipt"

    def _classify(self, name, body, tracked):
        dirs = {os.path.dirname(t) for t in tracked}
        return V.classify_bare(self.RCPT, name, json.dumps(body), set(tracked), dirs)

    def test_log_extensions_are_artifacts(self):
        """FIRES: a deliverable-area .out/.err/.log path is extracted (it was not before)."""
        for ext in (".out", ".err", ".log"):
            self.assertIn(AREA + "x" + ext, V.named_artifacts(receipt(AREA + "x" + ext)))

    def test_bare_citation_found_in_the_companion_dir_is_TRACKED(self):
        """SILENT on good input."""
        state, where = self._classify("centring_n50.out", {"evidence": {"centring_n50.out": {}}},
                                      {self.COMPANION + "/centring_n50.out"})
        self.assertEqual(("TRACKED", self.COMPANION + "/centring_n50.out"), (state, where))

    def test_bare_citation_absent_from_a_tracked_companion_dir_is_MISSING(self):
        """FIRES on the real trap: the evidence dir is tracked (its .py are) but the .out is not."""
        state, _ = self._classify("centring_n50.out", {"evidence": {"centring_n50.out": {}}},
                                  {self.COMPANION + "/centring.py"})
        self.assertEqual("MISSING", state)

    def test_bare_citation_in_a_declared_run_dir_in_the_area_resolves(self):
        body = {"out_dir": AREA + "run-7", "log": "train_1_0.err"}
        self.assertEqual("TRACKED", self._classify("train_1_0.err", body,
                                                   {AREA + "run-7/train_1_0.err"})[0])
        self.assertEqual("MISSING", self._classify("train_1_0.err", body,
                                                   {AREA + "run-7/other.json"})[0])

    def test_bare_citation_under_an_off_repo_run_dir_is_OFF_AREA_not_green_not_missing(self):
        body = {"run_root": "/pscratch/sd/j/josephrb/k0r2/runs/x", "log": "a.out"}
        self.assertEqual("OFF-AREA", self._classify("a.out", body, set())[0])

    def test_bare_citation_also_cited_with_a_path_is_BY_PATH(self):
        body = {"a": "GATE5_REPLICA_WEIGHTS.npz", "b": "/pscratch/x/GATE5_REPLICA_WEIGHTS.npz"}
        self.assertEqual("BY-PATH", self._classify("GATE5_REPLICA_WEIGHTS.npz", body, set())[0])

    def test_BY_PATH_is_tested_before_MISSING_when_the_full_path_resolves(self):
        """SILENT on good input (2026-11-02): the receipt's own directory is tracked and lacks the
        file, but the same receipt cites it by a cluster path. That is not the trap."""
        body = {"label": "P5 (read as RE-1's k1_p5_rerun.npz)",
                "path": "/pscratch/sd/j/josephrb/gencmp-e2a1-20261102/inputs/re1/out/5d/k1_p5_rerun.npz"}
        self.assertEqual(("BY-PATH", body["path"]),
                         self._classify("k1_p5_rerun.npz", body, {self.COMPANION + "/V.ok"}))

    def test_a_checkout_path_outside_the_area_resolves(self):
        """X's V0 record shape: a staged input named bare and by its cluster-checkout path, which
        normalises to a repo path outside the deliverable area."""
        body = {"inputs": {"of_inputs_5d.npz": "sha"},
                "pinned": "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"}
        self.assertEqual("BY-PATH", self._classify("of_inputs_5d.npz", body,
                                                   {self.COMPANION + "/v0.log"})[0])

    def test_a_tracked_relative_path_citation_resolves(self):
        body = {"a": "x.npz", "b": "sub/x.npz"}
        self.assertEqual("BY-PATH", self._classify("x.npz", body,
                                                   {self.COMPANION + "/y.json", AREA + "sub/x.npz"})[0])

    def test_no_full_path_citation_is_still_MISSING(self):
        """FIRES: bare only, in a tracked directory that lacks it."""
        body = {"products": {"xcov_b1_j101.npz": "sha"}}
        self.assertEqual("MISSING", self._classify("xcov_b1_j101.npz", body,
                                                   {self.COMPANION + "/lane_1_13.json"})[0])

    def test_a_full_path_citation_that_does_not_resolve_is_still_MISSING(self):
        """FIRES: a path into the deliverable area that git does not carry is the trap itself, and
        a relative path that matches nothing tracked locates nothing."""
        for other in (AREA + "probe-receipt/x.npz", V.repo_root() + "/" + AREA + "elsewhere/x.npz",
                      "run-3/x.npz"):
            body = {"a": "x.npz", "b": other}
            self.assertEqual("MISSING", self._classify("x.npz", body, {self.COMPANION + "/y.json"})[0],
                             other)

    def test_negative_control_MISSING_first_refuses_the_real_shapes(self):
        """The suite can fail: with the resolving-path test removed, both real shapes go MISSING."""
        saved = V.resolving_path_citation
        try:
            V.resolving_path_citation = lambda *a, **k: None
            body = {"label": "k1_p5_rerun.npz", "path": "/pscratch/x/k1_p5_rerun.npz"}
            self.assertEqual("MISSING", self._classify("k1_p5_rerun.npz", body, {self.COMPANION + "/V.ok"})[0])
        finally:
            V.resolving_path_citation = saved
        self.assertEqual("BY-PATH", self._classify("k1_p5_rerun.npz", body, {self.COMPANION + "/V.ok"})[0])

    def test_a_slurm_filename_pattern_is_not_a_citation(self):
        """SILENT on a pattern: `%x_%j.out` names no file, so no tail of it is a bare citation."""
        for t in ("/pscratch/x/%x_%j.out", "--error=/p/a1/slurm-%j.err", "boot5dG_%a_%A.out", "s-%5j.log"):
            self.assertEqual(set(), V.bare_citations(json.dumps({"o": t})), t)

    def test_a_real_log_beside_a_pattern_is_still_a_citation(self):
        """FIRES on the real thing: the resolved name of the same job is still extracted and checked."""
        body = {"pattern": "slurm-%j.out", "stdout": "slurm-59655414.out"}
        self.assertEqual({"slurm-59655414.out"}, V.bare_citations(json.dumps(body)))
        self.assertEqual("MISSING", self._classify("slurm-59655414.out", body,
                                                   {self.COMPANION + "/centring.py"})[0])

    def test_an_unlocatable_bare_citation_is_UNRESOLVED(self):
        """FIRES in the new direction: nothing resolves it, and it is not silently dropped."""
        self.assertEqual(("UNRESOLVED", None),
                         self._classify("lost.err", {"x": "lost.err"}, {AREA + "other.json"}))

    def test_the_flat_state_dir_never_makes_a_citation_MISSING(self):
        """OPPOSITE DIRECTION: state/ always holds tracked files, so its being tracked is not
        evidence that a bare name belongs there. Otherwise every cluster log would read MISSING."""
        state, _ = V.classify_bare(AREA + "flat.json", "cluster.log", json.dumps({"x": "cluster.log"}),
                                   {AREA + "flat.json"}, {AREA.rstrip("/")})
        self.assertEqual("UNRESOLVED", state)

    def test_real_corpus_matches_the_pinned_unresolved_inventory(self):
        r = V.scan_full(root=REPO)
        self.assertEqual([], r["findings"])
        self.assertEqual(V.UNRESOLVED_COUNT, len(r["unresolved"]))
        self.assertEqual(V.UNRESOLVED_SHA256, r["unresolved_sha256"])

    def test_the_historical_bare_out_case_now_FIRES(self):
        """e7aea2c9^ is the commit before the nine dropped .out files were recovered."""
        if not V._run(["git", "rev-parse", "--verify", "--quiet", "e7aea2c9^"], REPO).strip():
            self.skipTest("history not available in this clone")
        f, _, _ = V.scan(rev="e7aea2c9^", root=REPO)
        hits = sorted(x["artifact"] for x in f if x["artifact"].startswith(
            AREA + "gate5-cstat-spec-measurements-20260814/") and x["artifact"].endswith(".out"))
        self.assertEqual(9, len(hits), hits)

    def test_exit_codes(self):
        """0 on the pinned set; 3 under --strict; 3 when the pinned set is wrong."""
        import contextlib
        import io
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(0, V.main([]))
            self.assertEqual(3, V.main(["--strict"]))
            saved = V.UNRESOLVED_SHA256
            try:
                V.UNRESOLVED_SHA256 = "0" * 64
                self.assertEqual(3, V.main([]))
            finally:
                V.UNRESOLVED_SHA256 = saved

    def test_negative_control_the_old_extension_list_misses_log_evidence(self):
        saved_ext, saved_re = V.EXT, V.PATHLIKE
        try:
            V.EXT = (".npz", ".npy", ".h5", ".hdf5", ".root", ".pkl", ".parquet")
            V.PATHLIKE = V.re.compile(r"[\w./\-]+(?:" + "|".join(V.re.escape(e) for e in V.EXT)
                                      + r")\b")
            self.assertEqual(set(), V.named_artifacts(receipt(AREA + "x.out")))
            self.assertEqual(set(), V.bare_citations(json.dumps({"e": "centring_n50.out"})))
        finally:
            V.EXT, V.PATHLIKE = saved_ext, saved_re
        self.assertEqual({"centring_n50.out"}, V.bare_citations(json.dumps({"e": "centring_n50.out"})))


G2R = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-cov2d/g2r/"
ENVTEST_PIN = (G2R + "envtest/envtest.json",
               "c4a0720d3a12265403d22e273e219d4594b03ba0a592afe671618ed72cbf0272", "runConfig.out")
PREPARE_PATH = G2R + "prepare/g2r_prepare.json"
PREPARE_SHA = "d72facde6b73e854620bce58780928307fcb1fa9b3e921e94f03cbe6ec9ac1dc"
PREPARE_TOKENS = tuple(f"runEventLoopOmniFold_{pl}_universes_full.root"
                       for pl in ("1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"))
PREPARE_PINS = frozenset((PREPARE_PATH, PREPARE_SHA, t) for t in PREPARE_TOKENS)
# The director's two later rulings, recorded beside EXEMPT_BARE in verify_receipt_artifacts.py: EVW2D's run.json names its
# deliberately untracked 1.18 GB product (2026-11-26, cc7c35d4); CENTER2D's run/center2d.json names a fetched input kept
# off the repository by the retention rule (2026-11-28, be7aef6e). Each product's digest is pinned in a committed SHA256SUMS.
EVW2D_PIN = ('docs/orchestration/state/2d-closeout/evw2d-20261124/receipts/run-20261126/post/out/run.json',
             '445482fe642a36b1330214bd019deb6938047d932009cc2c3110aa5b192f4ade', 'weights.npz')
# 2026-12-08, proposed with the PATHLIKE fix for the director's ruling (#1845): EVW2D mutation campaign 10 quotes a
# unittest line naming the fixture file "a.root" in a deleted temp dir.
MC10_PIN = ('docs/orchestration/state/2d-closeout/evw2d-20261124/receipts/mutation-campaign10.json',
            'f9e732db6453eb48a5e69c82cce479136d1df45ec74b9334200572fa3523a1ce', 'a.root')
CENTER2D_PIN = ('docs/orchestration/state/measurement-paper/5d-community-20261024/fd/center2d-v2-20261128/run/center2d.json',
                'b90070e12e544cc160ef8b9e44c21052f331b1e074f926e44a59543977684344', 'cov2d_Q_205.npz')

# 2026-12-08, the director's rulings (b) and second on the ENSEMBLE pilot package: limitation-resolver's rows for members
# 5-7 (committed verbatim) and the converter's output name five cluster products under the pilot's $PW, at pinned bytes.
PILOT_DIR = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-20261208/"
PILOT_TOKENS = ("cal_GENIE_2_12_10_CV_s1220000.npz", "nominal_a0_s800000.npz", "L-5D-PV_e_closure_nuwro.npz",
                "L-5D-PV_e_nuwro.npz", ".union.npz")
PILOT_PINS = frozenset(
    (PILOT_DIR + rel, digest, tok)
    for rel, digest in (("lr/lr-members.json", "e0d1f7d37f4004474ce2fe197e6ae7a43b2d6ef0ef8d92e67e0c67633c4eff9a"),
                        ("tables/lr-members.json", "82867f79fe8c5c72f4752911585bd03de2791d1e39f3357280b66c8d74eb430c"))
    for tok in PILOT_TOKENS)
# 2026-12-09, the director's ruling on the final same-code pilot's member table (make_final_tables.py): it copies the
# pilot's attempts, so two of the same cluster-product tokens recur, pinned at the table's bytes.
FINAL_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/repilot-lr-20261209/tables/"
     "final-members.json", "1bcae8add003afb0840f095a27251bcef9951334749876ddd0730a6fcc78ef97", tok)
    for tok in ("L-5D-PV_e_nuwro.npz", ".union.npz"))
# 2026-12-09, the pilot-c --gres=none fix (submitted for the director's approval with its shas): the smoke's copy of the
# pilot's lr-members.json (m7 in wave 1) carries the same two tokens, pinned at the table's bytes.
SMOKE_LR_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/pilot-c-20261209/tables/"
     "smoke-lr-members.json", "1f779951fb8c3959779b7ace3226d0b592c2b9adfc85f80510bcffb81485b930", tok)
    for tok in ("L-5D-PV_e_nuwro.npz", ".union.npz"))
# 2026-12-10, the FINAL-MEMBERS job (director-bailey's approval of limitation-resolver's submission with its sha, on the
# LL5D and final-members precedent): the final smoke's table carries the side-file glob's tail ".union.npz" (C-REPEAT's
# bitwise pattern), pinned at the table's bytes only.
SMOKE_FINAL_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/tables/"
     "smoke-final.json", "a179bbdf124afddcb44a505f34a2d7abc834fe3a69183c77142b2ec5dcbe0dbf", tok)
    for tok in (".union.npz",))


# 2026-12-11, the model-spread (B) job (limitation-resolver's submission with its shas, on the FINAL-MEMBERS smoke
# precedent; director-bailey approved them 2026-12-11): the job's member table and its smoke table carry the side-file glob's
# tail ".union.npz" (C-REPEAT's bitwise pattern), pinned at each table's bytes only.
MS_DIR = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/model-spread-b-20261211/tables/"
MS_PINS = frozenset(
    (MS_DIR + rel, digest, ".union.npz")
    for rel, digest in (("model-spread.json", "1f44bad2111ca4dcad62f51e388e26cda225bc58de7d5d4a1ec3f299f0a46784"),
                        ("smoke-ms.json", "93d9d74da7b946fcaec3b6fdbaaaa3985ceee8417fc45005f8e27390a090000b")))
# 2026-12-20, MS139 PR 2 (limitation-resolver; DIR-OK-MS139-PR2-GATES-1220): make_ms139.py's two tables derive
# their rows from the model-spread (B) table through make_ms.py, so each carries the same ".union.npz" glob tail,
# pinned at its bytes.
MS139_DIR = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/"
             "model-spread-139-20261218/tables/")
MS139_PINS = frozenset(
    (MS139_DIR + rel, digest, ".union.npz")
    for rel, digest in (("model-spread-139.json", "da036e67966053c9ef37b23cb3ab9113152b575c83a8b18c9afbbd84317a5dd1"),
                        ("smoke-ms139.json", "b623928e9ab3da1de7366afc477f30bf66ab7008dd67ac01e326baab9f740233")))
# 2026-12-20, DIR-OK-EXEMPT-BARE-REVAL-1220 (ibu-chi's submission with its sha): the m5/m6/m7 re-validation table is
# final-members.json's three rows unchanged, so it carries the final table's two tokens, pinned at its bytes. Re-pinned
# (DIR-RULING-F0-ROLE-1220, for the director's OK): the table adds m4e, F0 row 4's expectation member.
# Re-pinned again (DIR-RULING-M4E-HYPOTHESIS-ROOT-1220, for the director's R3 OK): m4e's hypothesis on F0's base {W}.
REVAL_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/tables/"
     "reval-members.json", "6d61ca9b23b7859b4868da9434d16f20a7ff5c170cff2dbdadaa9e3f5f28c3f8", tok)
    for tok in ("L-5D-PV_e_nuwro.npz", ".union.npz"))
# 2026-12-21, KI113-GUARDS-1221 (guard 2): KI-113 item (4)'s item4_cz.json keys its replica digests by the 100 bare
# fetched-input names res_boot_1..100.npz (deliberately untracked), pinned at the receipt's bytes. Exactly 100.
KI113_RB_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/setA-completeness-20261212/"
     "rebuild/out-20261221/item4_cz.json", "9b39659c4179bda9d9591c1163fe3203c56e3fe9e1bf7414daab66ccf624a397",
     f"res_boot_{k}.npz")
    for k in range(1, 101))
# 2026-12-22, PERIODS-PARTS-1222 (eav139's submission with its sha, the director's OK): the run periods' part file names
# the three centrals' cluster products, pinned at the file's bytes.
PERIODS139_PART_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/"
     "parts/periods139.json", "fa82ebdcc0a16ee88c4739a20ca0040328e4abe47d35bee2046a4f34dd7878e0", tok)
    for tok in ("5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz"))
# 2026-12-22, the same ruling's other half (eav139's submission with its sha): the rerun's part file names its 30 replicas'
# cluster products, pinned at the file's bytes. Exactly 30.
PERIODS139R_PART_PINS = frozenset(
    ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/verify-arrays-20261211/"
     "parts/periods139r.json", "a7dc677c5ce5ff8fafe535685eeaac4742ccb7d30a274293c59407f793a14c0e", f"5b_P{p}_b{b}_j-.npz")
    for p, first in (("A", 1001), ("B", 2001), ("C", 3001)) for b in range(first, first + 10))
# 2026-12-23, V2-EXEMPT-1223: 14 records of version 2's run name untracked input files without a folder. The names are taken
# from the committed list of those files here, and are written out in the checker: the two must agree.
V2_DIR = "docs/orchestration/state/v2-5d-20261222/"
V2_RECORDS = {
    "fd/gencmp-e/rerun1/chain/chdefs/nopl/readout/fd_g_followup_readout.json":
        ("284569092af3e1887c80b47be684abae803453af6c6d1de14e826c24da0c8112", "replicas"),
    "fd/gencmp-e/rerun1/chain/chdefs/with/readout/fd_g_followup_readout.json":
        ("6f17db498e30809c6cc3ae97f9380acf17df5560b2ba226c36c2b74580be4b82", "replicas"),
    "fd/readout/fd_g_followup_readout.json":
        ("bf96bab9bd0306f5938e412bc07b9cf75ebed5d75d4a496a42e428aa145a7120", "replicas"),
    "fd/with-cpl/readout/fd_g_followup_readout.json":
        ("83cbe7f05f2a33f882a727caf20029ea4a313462628db947d3efa7df32d001db", "replicas"),
    "fd/with-vf/readout/vf-nopl-E/fd_g_followup_readout.json":
        ("ea20c91bf7884726564a43b5afb10dcc976c558c08e5a381d16c1af3e2b56a09", "replicas"),
    "fd/with-vf/readout/vf-with-E/fd_g_followup_readout.json":
        ("67589852262a1474cb0538ab58fa712b0503156fefd765378e883ae73ec5e7cf", "replicas"),
    "fd/with-cpl/block/cpl_block.json":
        ("b435cc86cc940b044d5533a66199d421e671a8fe1b1d7154a86e343958fd00e5", "playlist"),
    "fd/with-cpl/data-product/fd_data_product_cpl.json":
        ("9f40bf2cd01c30864f4046f6a58d5530e6f26ec902a1b994cb5d7e4f414387b9", "playlist"),
    "fd/with-cpl/deposit-candidate/deposit.json":
        ("cc88074cb3096098937ac3b8e282d38aec3a627f19ae994985d65d8cff3c76fa", "playlist"),
    "fd/with-cpl/table/fd_cpl_table.json":
        ("1be8c12e5d00d0c5e8f3c4124b128c8637e8907ffbc704725dacd2cfbabe4e11", "playlist"),
    "fd/with-vf/data-product/fd_data_product_vf.json":
        ("c1b18eeffdaa08d9383d93e746319b8ea507a474091148d6b50250d9223038f2", "playlist"),
    "fd/with-vf/deposit-candidate/deposit.json":
        ("01e3c8005154b7b06e3d49269d9f768ed6cad63b1e5f9d4dc70ee60bcc7832bc", "playlist"),
    "run-inputs/5a.json":
        ("d6eb6f8b2bc4339eb8b38052d9fba51be0af9ea701385190db983fd8cd5ca154", "playlist"),
    "s1/readout/s1_assembly.json":
        ("5f0667c7004e3279865d50c272cfb333c93d9c61764c54787308ada4701a0445", "members"),
}
# 2026-12-27: the same records of the run with the new covariance, at their new bytes.
V2_OWN_DIR = "docs/orchestration/state/v2-5d-own-weights-20261227/"
V2_OWN_RECORDS = {
    "fd/gencmp-e/rerun1/chain/chdefs/nopl/readout/fd_g_followup_readout.json":
        ("1b4bfe86b5a5dc8525fa25689dd55f963562dc29e052c230e1c678c01a983806", "replicas"),
    "fd/gencmp-e/rerun1/chain/chdefs/with/readout/fd_g_followup_readout.json":
        ("adb36a6e475c660bdaa24e85e7a0ad51f5a3977aacdeea114c71b6738e7a189e", "replicas"),
    "fd/readout/fd_g_followup_readout.json":
        ("32e06072bbeb312b9c8cba7bfc4cc157e06550757db26a7122749f86ba0d2d50", "replicas"),
    "fd/with-cpl/readout/fd_g_followup_readout.json":
        ("aa82f6ada28c19fde43e6a06e90f27564ae976ccc32b6536e94a48475bb9e940", "replicas"),
    "fd/with-vf/readout/vf-nopl-E/fd_g_followup_readout.json":
        ("41e8bc5bf0a9dadd346b2771db18c939f232e09a354aec8e1e16896fd82a8baa", "replicas"),
    "fd/with-vf/readout/vf-with-E/fd_g_followup_readout.json":
        ("ae0d55eea41a4f013f9dd84fb4d8c3bdefab99009e5e020a423f8edc67c88964", "replicas"),
    "fd/with-cpl/block/cpl_block.json":
        ("e5fa7d838bc6c7c836e18d65945dc085a7ddb54cbbbc99c2d2581ca415084c9e", "playlist"),
    "fd/with-cpl/data-product/fd_data_product_cpl.json":
        ("50308175bd79ca050298f9146a85a1fd2a44108b1e684ae3eee8a853e2b80ccc", "playlist"),
    "fd/with-cpl/deposit-candidate/deposit.json":
        ("e6a2a591b80ddcc0998528d3e79e7b3d33878e54a1f297cdd9ed4c09cca49fb0", "playlist"),
    "fd/with-cpl/table/fd_cpl_table.json":
        ("dd6fc79116f7d6b090928043a5fd2e8b2a1dd6ecc1b58ac8f6dadefc2aa1323c", "playlist"),
    "fd/with-vf/data-product/fd_data_product_vf.json":
        ("a72401959aec3d5e81586671235e4acb650c6cc29ab48d624895a2cadd4b690e", "playlist"),
    "fd/with-vf/deposit-candidate/deposit.json":
        ("1584a6002db31c65fcc5a8cd2ff141ed3f26592d3cb1b18ba39900e07e62caf1", "playlist"),
    "run-inputs/5a.json":
        ("18f3f235d405dfaf399521e6c9b264cceb17f9e8e610026d74fe665f91453332", "playlist"),
    "s1/readout/s1_assembly.json":
        ("d47169f53193bf06afa9432cf8b2841e38efb0bbc0971bded8b1985760ab1870", "members"),
}


def _v2_files(folder=V2_DIR):
    """{file: (sha256, number of records that name it)} of the folder's untracked-inputs.tsv."""
    with open(os.path.join(REPO, folder, "untracked-inputs.tsv"), encoding="utf-8") as fh:
        rows = [ln.rstrip("\n").split("\t") for ln in fh if not ln.startswith("#")]
    assert rows[0] == ["file", "sha256", "records_that_name_it", "path"]
    return {r[0]: (r[1], int(r[2])) for r in rows[1:]}


def _v2_tokens(kind, folder=V2_DIR):
    return {f for f in _v2_files(folder) if {"replicas": f.startswith("data_b"), "playlist": f == "playlist_term.npz",
                                      "members": f != "playlist_term.npz"}[kind]}


V2_PINS = frozenset((V2_DIR + rel, digest, tok) for rel, (digest, kind) in V2_RECORDS.items() for tok in _v2_tokens(kind))
V2_OWN_PINS = frozenset((V2_OWN_DIR + rel, digest, tok) for rel, (digest, kind) in V2_OWN_RECORDS.items()
                        for tok in _v2_tokens(kind, V2_OWN_DIR))
V2_OWN_SECOND_PIN = (V2_OWN_DIR + "without-scaling/fd/with-vf/data-product/fd_data_product_vf.json",
                     "a58fe2a071d1295ee795cb1a5ef7b84751eacb418b514c15cfb5d17aebe6a6a8", "playlist_term.npz")
# 2026-12-28: the correlation scan's two control values at rho = 0; both inputs are tracked in other folders.
RHO0_139_PINS = frozenset(
    ("docs/orchestration/state/v2-5d-own-weights-scan-20261227/rho-scan/" + rel, digest, tok)
    for rel, digest in (("rho0.json", "f17e7e08237b4c4bd92de080b02a0e1d4ca3107869fe576915335c6e78be9b63"),
                        ("rho0-without-scaling.json", "70097c2de7ae905eca150afef5b13ec6ca72c9e5567c6e6de12588c4951a20c4"))
    for tok in ("projection.npz", "release.root"))


def _read(path):
    with open(os.path.join(REPO, path), encoding="utf-8") as fh:
        return fh.read()


def _findings_without(pins):
    """scan_full's findings with only `pins` removed from EXEMPT_BARE (every other pin kept)."""
    saved = V.EXEMPT_BARE
    try:
        V.EXEMPT_BARE = frozenset(saved - set(pins))
        return V.scan_full(root=REPO)["findings"]
    finally:
        V.EXEMPT_BARE = saved


class PinnedExemptionInventory(unittest.TestCase):
    """EXEMPT_BARE holds exactly the director's rulings: 2026-11-13's two (#1139's one envtest pin and the
    prepare receipt's 12), 2026-11-26's EVW2D product, 2026-11-28's CENTER2D input, 2026-12-08's EVW2D
    mutation-campaign-10 fixture name (proposed with the PATHLIKE fix), 2026-12-08's ENSEMBLE pilot rulings
    (5 tokens x 2 files), 2026-12-09's final-pilot table (2 tokens), 2026-12-09's pilot-c smoke table (2 tokens) and
    2026-12-10's FINAL-MEMBERS smoke table (1 token), 2026-12-11's model-spread (B) tables (1 token x 2 files) and
    2026-12-20's MS139 tables (1 token x 2 files) and 2026-12-20's re-validation table (DIR-OK-EXEMPT-BARE-REVAL-1220,
    2 tokens) and 2026-12-21's KI-113 item (4) replica names (KI113-GUARDS-1221, 100 tokens x 1 file) and
    2026-12-22's run periods' part files (PERIODS-PARTS-1222, 3 tokens and 30 tokens) and 2026-12-23's records of version
    2's run (V2-EXEMPT-1223, 312 triples in 14 files) and 2026-12-27's same records with the new covariance (312 more, and 1 in its second set)
    and 2026-12-28's two control values of the correlation scan (2 tokens x 2 files).
    Any other triple, or a missing one, fails here."""

    def test_exactly_seven_hundred_ninety_nine_pins(self):
        self.assertEqual(799, len(V.EXEMPT_BARE))

    def test_the_pins_are_exactly_the_rulings(self):
        self.assertEqual({ENVTEST_PIN, EVW2D_PIN, CENTER2D_PIN, MC10_PIN} | PREPARE_PINS | PILOT_PINS | FINAL_PINS
                         | SMOKE_LR_PINS | SMOKE_FINAL_PINS | MS_PINS | MS139_PINS | REVAL_PINS | KI113_RB_PINS
                         | PERIODS139_PART_PINS | PERIODS139R_PART_PINS | V2_PINS | V2_OWN_PINS | {V2_OWN_SECOND_PIN} | RHO0_139_PINS,
                         set(V.EXEMPT_BARE))

    def test_the_final_table_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(FINAL_PINS))
        self.assertEqual([".union.npz", "L-5D-PV_e_nuwro.npz"], missing)

    def test_the_smoke_lr_table_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(SMOKE_LR_PINS))
        self.assertEqual([".union.npz", "L-5D-PV_e_nuwro.npz"], missing)

    def test_the_smoke_final_table_pin_is_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(SMOKE_FINAL_PINS))
        self.assertEqual([".union.npz"], missing)

    def test_the_model_spread_table_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(MS_PINS))
        self.assertEqual([".union.npz", ".union.npz"], missing)

    def test_the_reval_table_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(REVAL_PINS))
        self.assertEqual([".union.npz", "L-5D-PV_e_nuwro.npz"], missing)

    def test_the_ms139_table_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(MS139_PINS))
        self.assertEqual([".union.npz", ".union.npz"], missing)

    def test_the_ki113_item4_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(KI113_RB_PINS))
        self.assertEqual(sorted(f"res_boot_{k}.npz" for k in range(1, 101)), missing)

    def test_the_periods_part_file_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(PERIODS139_PART_PINS))
        self.assertEqual(["5b_PA_b-_j-.npz", "5b_PB_b-_j-.npz", "5b_PC_b-_j-.npz"], missing)

    def test_the_periods_reruns_part_file_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(PERIODS139R_PART_PINS))
        self.assertEqual(30, len(missing))
        self.assertEqual(sorted(tok for _, _, tok in PERIODS139R_PART_PINS), missing)

    def test_the_real_corpus_counts_seven_hundred_ninety_nine_exemptions_and_no_finding(self):
        r = V.scan_full(root=REPO)
        self.assertEqual([], r["findings"])
        self.assertEqual(799, r["bare_states"].get("EXEMPT"))
        self.assertEqual(0, r["bare_states"].get("MISSING", 0))

    def test_the_rho0_control_pins_are_needed_and_sufficient(self):
        missing = sorted(f["artifact"].rsplit("/", 1)[-1] for f in _findings_without(RHO0_139_PINS))
        self.assertEqual(["projection.npz", "projection.npz", "release.root", "release.root"], missing)

    def test_the_self_test_reports_the_exemptions_narrow(self):
        self.assertTrue(V.self_test(REPO)["exemptions_narrow"])


class PinnedExemption(unittest.TestCase):
    """EXEMPT_BARE (the director's ruling on #1139, 2026-11-13) exempts one token in one receipt at one
    sha256. FIRES: the same token anywhere else, or in that receipt at any other bytes, is still
    classified, and is MISSING where the receipt's directory is tracked. SILENT: the pinned bytes.
    Bound to its own triple explicitly, not by the sort order of EXEMPT_BARE."""

    PATH, SHA, TOKEN = ENVTEST_PIN

    def setUp(self):
        self.text = _read(self.PATH)
        self.tracked = {os.path.dirname(self.PATH) + "/README.md"}
        self.dirs = {os.path.dirname(self.PATH)}

    def test_its_pin_is_in_the_inventory(self):
        self.assertIn(ENVTEST_PIN, V.EXEMPT_BARE)
        self.assertEqual(1, sum(1 for p, _, _ in V.EXEMPT_BARE if p == self.PATH))

    def test_the_committed_receipt_has_the_pinned_bytes_and_is_exempt(self):
        self.assertEqual(self.SHA, V.hashlib.sha256(self.text.encode("utf-8")).hexdigest())
        self.assertIn(self.TOKEN, V.bare_citations(self.text))
        self.assertTrue(V.is_exempt(self.PATH, self.TOKEN, self.text))

    def test_the_same_token_in_another_receipt_is_still_MISSING(self):
        other = os.path.dirname(self.PATH) + "/other.json"
        self.assertFalse(V.is_exempt(other, self.TOKEN, self.text))
        self.assertEqual("MISSING",
                         V.classify_bare(other, self.TOKEN, self.text, self.tracked, self.dirs)[0])

    def test_this_receipt_at_another_sha_is_still_MISSING(self):
        changed = self.text.replace('"verdict": "PASS"', '"verdict": "STOP"')
        self.assertNotEqual(changed, self.text)
        self.assertFalse(V.is_exempt(self.PATH, self.TOKEN, changed))
        self.assertEqual("MISSING",
                         V.classify_bare(self.PATH, self.TOKEN, changed, self.tracked, self.dirs)[0])

    def test_another_token_in_the_pinned_receipt_is_not_exempt(self):
        self.assertFalse(V.is_exempt(self.PATH, "runConfig.err", self.text))
        for t in PREPARE_TOKENS:
            self.assertFalse(V.is_exempt(self.PATH, t, self.text))

    def test_negative_control_without_the_pin_the_receipt_is_MISSING(self):
        hits = _findings_without({ENVTEST_PIN})
        self.assertEqual(1, len([x for x in hits if x["receipt"] == self.PATH]), hits)
        self.assertEqual(1, len(hits), hits)


class PinnedLaterExemptions(unittest.TestCase):
    """The 2026-11-26 (EVW2D) and 2026-11-28 (CENTER2D) pins each exempt exactly one token in one receipt: without
    either one, the scan reports exactly one finding, in that receipt."""

    def test_negative_control_without_each_pin_its_receipt_is_MISSING(self):
        for pin in (EVW2D_PIN, CENTER2D_PIN):
            hits = _findings_without({pin})
            self.assertEqual(1, len(hits), (pin[2], hits))
            self.assertEqual(pin[0], hits[0]["receipt"], hits)

    def test_each_pin_is_bound_to_its_receipt_bytes(self):
        for pin in (EVW2D_PIN, CENTER2D_PIN):
            self.assertTrue(V.is_exempt(pin[0], pin[2], _read(pin[0])))
            self.assertFalse(V.is_exempt(pin[0], pin[2], _read(pin[0]) + " "))

class PinnedPrepareExemption(unittest.TestCase):
    """The director's ruling on the G2R prepare receipt (2026-11-13): 12 P5 per-playlist input file names,
    written by g2r_prepare.py run() into blocks/map.blocks, are exempt in that one record at its one
    sha256. FIRES: the same names in another receipt, or this path at other bytes, are MISSING."""

    def setUp(self):
        self.text = _read(PREPARE_PATH)
        self.tracked = {os.path.dirname(PREPARE_PATH) + "/README.md"}
        self.dirs = {os.path.dirname(PREPARE_PATH)}

    def test_its_twelve_pins_are_in_the_inventory(self):
        self.assertEqual(12, len(PREPARE_PINS))
        self.assertLessEqual(PREPARE_PINS, set(V.EXEMPT_BARE))
        self.assertEqual(PREPARE_PINS, {p for p in V.EXEMPT_BARE if p[0] == PREPARE_PATH})

    def test_the_committed_record_has_the_pinned_bytes_and_all_twelve_are_exempt(self):
        self.assertEqual(PREPARE_SHA, V.hashlib.sha256(self.text.encode("utf-8")).hexdigest())
        self.assertEqual(set(PREPARE_TOKENS), set(V.bare_citations(self.text)))
        for t in PREPARE_TOKENS:
            self.assertTrue(V.is_exempt(PREPARE_PATH, t, self.text), t)

    def test_the_same_names_in_another_receipt_are_still_MISSING(self):
        other = os.path.dirname(PREPARE_PATH) + "/other.json"
        for t in PREPARE_TOKENS:
            self.assertFalse(V.is_exempt(other, t, self.text), t)
            self.assertEqual("MISSING",
                             V.classify_bare(other, t, self.text, self.tracked, self.dirs)[0], t)

    def test_this_path_at_other_bytes_is_still_MISSING(self):
        changed = self.text.replace('"verdict": "PASS"', '"verdict": "STOP"')
        self.assertNotEqual(changed, self.text)
        for t in PREPARE_TOKENS:
            self.assertFalse(V.is_exempt(PREPARE_PATH, t, changed), t)
            self.assertEqual("MISSING",
                             V.classify_bare(PREPARE_PATH, t, changed, self.tracked, self.dirs)[0], t)

    def test_other_tokens_in_this_record_are_not_exempt(self):
        for t in ("runEventLoopOmniFold_1H_universes_full.root",
                  "runEventLoopOmniFold_MEFHC_universes_full.root", "runConfig.out"):
            self.assertFalse(V.is_exempt(PREPARE_PATH, t, self.text), t)

    def test_negative_control_without_the_twelve_pins_the_record_is_MISSING(self):
        hits = _findings_without(PREPARE_PINS)
        self.assertEqual(12, len([x for x in hits if x["receipt"] == PREPARE_PATH]), hits)
        self.assertEqual(12, len(hits), hits)


class PinnedV2Exemptions(unittest.TestCase):
    """V2-EXEMPT-1223: 312 triples in 14 records of version 2's run. The planted errors go through the checker's own scan,
    in a small repository that holds one record of each kind at its real path and bytes."""

    DIR, RECORDS, PINS = V2_DIR, V2_RECORDS, V2_PINS
    KINDS = {"replicas": ("fd/readout/fd_g_followup_readout.json", 20),
             "playlist": ("fd/with-vf/deposit-candidate/deposit.json", 1), "members": ("s1/readout/s1_assembly.json", 185)}

    def scan(self, edit=None, pins=None):
        with tempfile.TemporaryDirectory(prefix="vra-v2-") as d:
            root = os.path.realpath(d)
            for rel, _ in self.KINDS.values():
                text = _read(self.DIR + rel)
                if edit and edit[0] == rel:
                    self.assertNotEqual(text, edit[1](text))
                    text = edit[1](text)
                os.makedirs(os.path.dirname(os.path.join(root, self.DIR + rel)))
                with open(os.path.join(root, self.DIR + rel), "w", encoding="utf-8") as fh:
                    fh.write(text)
            beside = self.DIR + "s1/readout/s1_assembly/"           # its 100 flux universes are committed there: names only here
            os.makedirs(os.path.join(root, beside))
            for name in os.listdir(os.path.join(REPO, beside)):
                open(os.path.join(root, beside + name), "w").close()
            for a in (["init", "-q"], ["add", "-A", "-f"]):
                subprocess.run(["git", "-C", root] + a, check=True, capture_output=True)
            found = V.apply(_REAL_COLLECT(root=root), V.EXEMPT_BARE if pins is None else frozenset(pins))["findings"]
        return sorted((f["receipt"][len(self.DIR):], f["artifact"].rsplit("/", 1)[-1]) for f in found
                      if f["artifact"].endswith(".npz"))

    def test_120_and_7_and_185_make_312(self):
        n = {k: sum(len(_v2_tokens(k, self.DIR)) for _, kind in self.RECORDS.values() if kind == k) for k in self.KINDS}
        self.assertEqual({"replicas": 120, "playlist": 7, "members": 185}, n)
        self.assertEqual((312, 14, 186), (len(self.PINS), len(self.RECORDS), len(_v2_files(self.DIR))))
        self.assertEqual(312, sum(count for _, count in _v2_files(self.DIR).values()))

    def test_every_file_has_the_sha256_on_record(self):
        rec = json.loads(_read(self.DIR + "s1/readout/s1_assembly.json"))["meta"]["inputs_sha256"]
        rec["playlist_term.npz"] = json.loads(_read(self.DIR + "run-inputs/audit-inputs.json"))["playlist_npz"]["sha256"]
        for name, (digest, _) in _v2_files(self.DIR).items():
            self.assertEqual(rec[name], digest, name)

    def test_the_pins_are_needed_and_sufficient(self):
        found = {(f["receipt"], f["artifact"].rsplit("/", 1)[-1]) for f in _findings_without(self.PINS)}
        self.assertEqual({(r, t) for r, _, t in self.PINS}, found)

    def test_the_unchanged_records_pass(self):
        self.assertEqual([], self.scan())

    def test_a_changed_byte_in_a_record_drops_all_its_exemptions(self):
        for rel, n in self.KINDS.values():
            found = self.scan(edit=(rel, lambda text: text + "\n"))
            self.assertEqual((n, {rel}), (len(found), {r for r, _ in found}))

    def test_a_new_missing_name_is_found(self):
        for rel, n in self.KINDS.values():
            found = self.scan(edit=(rel, lambda text: text.rstrip()[:-1] + ', "new": "data_b21_j121.npz"}'))
            self.assertIn((rel, "data_b21_j121.npz"), found)
            self.assertEqual(n + 1, len(found))

    def test_one_exemption_too_few_is_found(self):
        for kind, (rel, _) in self.KINDS.items():
            pin = (self.DIR + rel, self.RECORDS[rel][0], sorted(_v2_tokens(kind, self.DIR))[0])
            self.assertIn(pin, V.EXEMPT_BARE)
            self.assertEqual([(rel, pin[2])], self.scan(pins=V.EXEMPT_BARE - {pin}))


class PinnedV2OwnWeightsExemptions(PinnedV2Exemptions):
    """The same for the run with the new covariance (27 December 2026)."""

    DIR, RECORDS, PINS = V2_OWN_DIR, V2_OWN_RECORDS, V2_OWN_PINS

    def test_the_second_sets_record_holds_only_at_its_bytes(self):
        path, _, token = V2_OWN_SECOND_PIN
        text = _read(path)
        self.assertTrue(V.is_exempt(path, token, text))
        self.assertFalse(V.is_exempt(path, token, text + " "))
        self.assertFalse(V.is_exempt(path, "data_b1_j101.npz", text))


def _live_findings_without(pins):
    """The same question as _findings_without, answered by a FRESH collection (the real collect(), never the memo)."""
    return V.apply(_REAL_COLLECT(root=REPO), frozenset(V.EXEMPT_BARE - set(pins)))["findings"]


class LiveCrossCheck(unittest.TestCase):
    """One REAL collection per pin-removal test class (the director's condition for step B): the memo-derived findings
    must equal a fresh scan's, pin set by pin set. ~27.5 s each. If one goes red, the memo or apply() is wrong, not the
    pins."""

    def check(self, pins):
        derived = _findings_without(pins)
        self.assertTrue(derived, "a pin-removal that removes nothing proves nothing")
        self.assertEqual(_live_findings_without(pins), derived)

    def test_PinnedExemptionInventory_final_table_pins(self):
        self.check(FINAL_PINS)

    def test_PinnedExemption_envtest_pin(self):
        self.check({ENVTEST_PIN})

    def test_PinnedLaterExemptions_evw2d_pin(self):
        self.check({EVW2D_PIN})

    def test_PinnedPrepareExemption_twelve_pins(self):
        self.check(PREPARE_PINS)



class ListingScope(unittest.TestCase):
    """D02 listing scope (the director, 2026-12-20): collect() lists the deliverable area only (an explicit pathspec),
    and asks an off-area path git by path (cat-file), so a tracked name nobody cites is never read. A synthetic repo:
    a receipt in AREA/pkg/ cites lib/tool.out (tracked, off the area) and lib/gone.out (absent); outside/never.out is
    tracked and cited by nothing."""

    def setUp(self):
        self.d = tempfile.mkdtemp(prefix="vra-scope-")
        self.root = r = os.path.realpath(self.d)
        files = {V.AREA + "pkg/probe.py": "x\n", "lib/tool.out": "t\n", "outside/never.out": "n\n",
                 V.AREA + "pkg/r.json": json.dumps({"evidence": {"tool.out": {}, "gone.out": {}},
                                                    "cited": ["lib/tool.out", "lib/gone.out"]})}
        for rel, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(r, rel)), exist_ok=True)
            with open(os.path.join(r, rel), "w") as fh:
                fh.write(text)
        g = ["git", "-C", r, "-c", "user.email=t@t", "-c", "user.name=t"]
        for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "fixture"]):
            subprocess.run(g + a, check=True, capture_output=True)

    def tearDown(self):
        shutil.rmtree(self.d)

    WANT = [("gone.out", "MISSING", V.AREA + "pkg/gone.out"), ("tool.out", "BY-PATH", "lib/tool.out")]

    def _bare(self, rev=None):
        c = V.collect(rev=rev, root=self.root)
        self.assertEqual(1, c["n_receipts"])
        return c["per_receipt"][0][3]

    def test_an_off_area_relative_citation_still_resolves_in_both_modes(self):
        self.assertEqual(self.WANT, self._bare())
        self.assertEqual(self.WANT, self._bare(rev="HEAD"))

    def test_the_off_area_lookup_is_what_resolves_it(self):
        with mock.patch.object(V, "_tracked_among", lambda paths, rev, root: set()):
            self.assertEqual("MISSING", dict((n, s) for n, s, _ in self._bare())["tool.out"])

    def test_git_lists_the_area_only_and_never_sees_an_uncited_name(self):
        real, seen = subprocess.run, []

        def rec(args, *a, **k):
            r = real(args, *a, **k)
            seen.append((list(args), k.get("input") or b"", r.stdout or b""))
            return r
        for rev in (None, "HEAD"):
            with mock.patch.object(V.subprocess, "run", rec):
                self.assertEqual(self.WANT, self._bare(rev))
        listings = [a for a, _, _ in seen if "ls-files" in a or "ls-tree" in a]
        self.assertEqual(2, len(listings), seen)
        self.assertTrue(all(a[-2:] == ["--", V.AREA] for a in listings), listings)
        asked = b"".join(i for a, i, _ in seen if "cat-file" in a)
        self.assertIn(b":lib/tool.out\n", asked)
        for a, i, o in seen:
            blob = " ".join(a).encode() + (i if isinstance(i, bytes) else i.encode()) + (
                o if isinstance(o, bytes) else o.encode())
            self.assertNotIn(b"outside/", blob, a)

    def test_self_test_asks_one_path(self):
        real, seen = subprocess.run, []
        with mock.patch.object(V.subprocess, "run", lambda args, *a, **k: seen.append(list(args)) or real(args, *a, **k)):
            self.assertTrue(V.self_test(self.root)["and_is_untracked"])
        self.assertEqual([], [a for a in seen if "ls-files" in a or "ls-tree" in a])


if __name__ == "__main__":
    unittest.main()
