#!/usr/bin/env python3
"""Tests for fd_ct_check_v2.py against the REAL fd_ct_period_inputs.py (copied from this checkout into a temporary
nd-unfolding with stub s5p_mc_truth_pred.py / s5p_numerics.py; no ROOT, no NERSC). Fixtures are producer-shaped:
every NPZ_KEYS array, the patch tool's two added keys, the tool's receipt body (eavail139_patch.py patch_npz), the bkg
dump's four members. Only fdc's ROOT readers (merged_data_pot, flux_data_pot) and its pins (FLUX, MP1_ZERO) are set
per case; a round trip runs fd_ct_period_inputs' own `unfold` on the receipt.
"""
import copy
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import fd_ct_check_v2 as g  # noqa: E402

REPO = Path(os.environ.get("GLUE_REPO_ROOT") or subprocess.run(            # the mutant runner's copy sets it
    ["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip())
FDC_SRC = REPO / "nd-unfolding" / "fd_ct_period_inputs.py"
TRUTH_STUB = r'''
import hashlib, json, sys
a = sys.argv
npz, want, out = a[a.index("--npz") + 1], a[a.index("--expect-npz-sha256") + 1], a[a.index("--out") + 1]
got = hashlib.sha256(open(npz, "rb").read()).hexdigest()
if got != want:
    sys.exit(9)
open(out, "w").write(json.dumps({"npz": npz, "sha": got}))
'''
NUMERICS_STUB = r'''
import json, sys
def parse_pairs(text):
    return [tuple(None if x == "-" else int(x) for x in p.split(":")) for p in text.split(",")]
def product_name(tag, b, j, seed=None):
    return f"{tag}_b{'-' if b is None else b}_j{'-' if j is None else j}.npz"
if __name__ == "__main__":
    a = sys.argv
    out, tag = a[a.index("--out") + 1], a[a.index("--tag") + 1]
    pairs = [x for x in a if x.startswith("--pairs=")][0].split("=", 1)[1]
    import os
    for b, j in parse_pairs(pairs):
        open(os.path.join(out, product_name(tag, b, j)), "w").write(json.dumps(a))
'''


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def ident(p):
    st = os.stat(p)
    return {"ino": st.st_ino, "dev": st.st_dev, "size": st.st_size, "mtime_ns": st.st_mtime_ns, "ctime_ns": st.st_ctime_ns,
            "atime_ns": st.st_atime_ns}


def lateral(n=6, seed=0):
    rng = np.random.default_rng(seed)
    d = {"axes": np.array(["eavail", "q3", "W"]), "MCgen": rng.random((n, 5)).astype(np.float32),
         "MCreco": rng.random((n, 5)).astype(np.float32), "measured": rng.random((n, 5)).astype(np.float32),
         "pass_reco": np.ones(n, bool), "pass_truth": np.ones(n, bool), "w_truth": rng.random(n),
         "w_reco": rng.random(n), "measured_weights": np.ones(n), "denom_nd": rng.random((2, 2, 2, 2, 2)),
         "flux": np.full(3, 0.5), "data_pot": np.float64(2.0), "n_nucleons": np.float64(1e30), "nedges": np.int64(5)}
    for i in range(5):
        d[f"edges_{i}"] = np.linspace(0, 1, 3)
    return d


def patched_of(src, src_sha):
    d = dict(src)
    mc = src["MCgen"].copy(); mc[:, 2] = np.nextafter(mc[:, 2], np.float32(2))
    d.update(MCgen=mc, denom_nd=src["denom_nd"] * 1.0001, eavail_pion_mass_mev=np.float64(139.57),
             eavail139_source_sha256=np.array(src_sha))
    return d


class Rig:
    def __init__(self, period="PA", src_over=None):
        self._td = tempfile.TemporaryDirectory(prefix="glue-")
        t = self.t = Path(self._td.name).resolve()        # no symlinked component (macOS /var -> /private/var)
        self.period = period
        nd = self.nd = t / "nd-unfolding"; nd.mkdir()
        shutil.copy2(FDC_SRC, nd / "fd_ct_period_inputs.py")
        (nd / "s5p_mc_truth_pred.py").write_text(TRUTH_STUB)
        (nd / "s5p_numerics.py").write_text(NUMERICS_STUB)
        b5 = t / "fd-ct-5b-20261030"; (b5 / "dumps").mkdir(parents=True); (b5 / "merged").mkdir()
        self.merged = b5 / "merged" / f"runEventLoopOmniFold_5D_{period}_zero.root"
        self.merged.write_bytes(b"merge-" + period.encode())
        (self.merged.with_name(self.merged.name + ".json")).write_text(json.dumps(
            {"period": period, "out": str(self.merged), "out_sha256": sha(self.merged)}))
        self.flux = t / f"flux_{period}.root"; self.flux.write_bytes(b"flux")
        self.src_arrays = dict(lateral(), **(src_over or {}))
        self.source = b5 / "dumps" / f"lat_{period}.npz"; np.savez(self.source, **self.src_arrays)
        self.nn = b5 / "dumps" / f"nn_{period}.npz"; shutil.copy2(self.source, self.nn)
        self.bkg = b5 / "dumps" / f"lat_{period}_bkg.npz"
        self.write_bkg(self.bkg, sha(self.source), self.merged)
        p_out = t / "eav139-b3-p" / "b5" / "out"; p_out.mkdir(parents=True)
        self.patched = p_out / f"b5_{period}_v2.npz"
        self.receipt_body = self.write_patch(self.patched, self.source, self.merged, self.src_arrays)
        self.pins = {}
        if period == "ALL":
            mp1 = t / "mp1" / "s1"; (mp1 / "lateral").mkdir(parents=True); (mp1 / "merged").mkdir()
            self.z_source = mp1 / "lateral" / "lat_zero.npz"; shutil.copy2(self.source, self.z_source)
            self.z_bkg = mp1 / "lateral" / "lat_zero_bkg.npz"
            self.write_bkg(self.z_bkg, sha(self.z_source), mp1 / "merged" / "other.root")   # its own meta
            self.z_merged = mp1 / "merged" / "runEventLoopOmniFold_5D_MEFHC_zero.root"
            self.z_merged.write_bytes(b"merge-mp1-zero")
            z_out = t / "eav139-b3-p" / "mp1" / "out"; z_out.mkdir(parents=True)
            self.z_patched = z_out / "mp1_zero_v2.npz"
            self.z_body = self.write_patch(self.z_patched, self.z_source, self.z_merged, self.src_arrays)
        self.out = t / "check" / f"check_{period}.json"
        self.truth = t / "check" / f"truth_{period}.npz"

    @staticmethod
    def write_bkg(path, npz_sha, omnifile):
        np.savez(path, bkg_reco=np.arange(4, dtype=np.float32), bkg_w=np.ones(4), bkg_nd=np.ones((2, 2)),
                 meta=np.array(json.dumps({"npz_sha256": npz_sha, "omnifile": str(omnifile)})))

    @staticmethod
    def write_patch(patched, source, merged, arrays, body_over=None):
        np.savez(patched, **patched_of(arrays, sha(source)))
        body = {"mode": "npz", "rows": "current", "full_phase_space": False, "source": str(source),
                "source_sha256": sha(source), "omnifile": str(merged),
                "attempts": [{"omnifile": str(merged), "c_null": "pass"}], "omnifile_bytes": merged.stat().st_size,
                "out": str(patched), "out_sha256": sha(patched), "c_null": list(g.C_NULL),
                "reads": [{"path": str(source), "opener": "O_NOATIME", "before": ident(source), "after": ident(source)},
                          {"path": str(merged), "opener": "TFile", "before": ident(merged), "after": ident(merged)}],
                "changed": ["MCgen[:, eavail]", "denom_nd"], "rows_signal": 6}
        body.update(body_over or {})
        g.receipt_of(patched).write_text(json.dumps(body, indent=1))
        return body

    def rewrite_receipt(self, which="period", **over):
        p, base = (self.patched, self.receipt_body) if which == "period" else (self.z_patched, self.z_body)
        body = copy.deepcopy(base); body.update(over)
        g.receipt_of(p).write_text(json.dumps(body, indent=1))

    def argv(self, **over):
        a = {"--nd-dir": self.nd, "--period": self.period, "--merged": self.merged, "--flux": self.flux,
             "--nn-npz": self.nn, "--source": self.source, "--lat-bkg": self.bkg, "--patched": self.patched,
             "--truth-out": self.truth, "--out": self.out, "--merged-sha256": sha(self.merged),
             "--nn-sha256": sha(self.nn), "--source-sha256": sha(self.source), "--lat-bkg-sha256": sha(self.bkg),
             "--patch-receipt-sha256": sha(g.receipt_of(self.patched))}
        if self.period == "ALL":
            a.update({"--mp1-zero-patched": self.z_patched, "--mp1-zero-source": self.z_source,
                      "--mp1-zero-merged": self.z_merged, "--mp1-lat-bkg": self.z_bkg,
                      "--mp1-zero-receipt-sha256": sha(g.receipt_of(self.z_patched)),
                      "--mp1-zero-merged-sha256": sha(self.z_merged)})
        a.update(over)
        out = []
        for k, v in a.items():
            if v is not None:
                out += [k, str(v)]
        return out

    def fdc(self, m_pot=2.0, f_pot=2.0):
        """Import THIS rig's copy of the real module and set only its ROOT readers and pins."""
        sys.modules.pop("fd_ct_period_inputs", None)
        sys.path.insert(0, str(self.nd))
        import fd_ct_period_inputs as fdc
        sys.path.remove(str(self.nd))
        assert Path(fdc.__file__).resolve() == (self.nd / "fd_ct_period_inputs.py").resolve()
        nan = float("nan")                              # a reader handed the wrong file sees nothing usable
        fdc.merged_data_pot = lambda p, _m=self.merged: m_pot if Path(p) == _m else nan
        fdc.flux_data_pot = lambda p, _f=self.flux: f_pot if Path(p) == _f else nan
        fdc.FLUX = dict(fdc.FLUX, **{self.period: sha(self.flux)})
        if self.period == "ALL":
            fdc.MP1_ZERO = dict(fdc.MP1_ZERO, lat_npz=sha(self.z_source), lat_bkg=sha(self.z_bkg))
        return fdc

    def run(self, m_pot=2.0, f_pot=2.0, **over):
        self.fdc(m_pot, f_pot)
        return g.main(self.argv(**over))


class Case(unittest.TestCase):
    def rig(self, period="PA"):
        r = Rig(period)
        self.addCleanup(r._td.cleanup)
        return r

    def main_rc(self, argv, escape_is_failure=()):
        """g.main. Only a test ABOUT an escaping input error turns THAT error class into a failure (codex r3/r4:
        any other exception stays an ERROR, which the mutation runner never counts as a kill)."""
        try:
            return g.main(argv)
        except escape_is_failure as e:
            raise self.failureException(f"the input error escaped instead of refusing: {e!r}") from None

    def refuses(self, r, code=5, escape_is_failure=(), **kw):
        try:
            rc = r.run(**kw)
        except escape_is_failure as e:
            raise self.failureException(f"the input error escaped instead of refusing: {e!r}") from None
        self.assertEqual(rc, code)
        self.assertFalse(r.out.exists(), "a refused check published a receipt")


class TestClean(Case):
    def test_a_clean_period_checks_and_round_trips_through_run_unfold(self):
        r = self.rig()
        self.assertEqual(r.run(), 0)
        rec = json.loads(r.out.read_text())
        self.assertEqual((rec["schema"], rec["period"]), ("fd-ct-5b-inputs/1", "PA"))
        self.assertEqual(rec["files"]["lat_npz"], [str(r.patched), sha(r.patched)])
        self.assertEqual(rec["files"]["lat_bkg"], [str(r.bkg), sha(r.bkg)])
        self.assertEqual(rec["files"]["nn_npz"], [str(r.nn), sha(r.nn)])
        self.assertEqual(rec["eavail139"]["c_null"], g.C_NULL)
        self.assertTrue(all(rec["nn_npz_equals_lat_npz"].values()))
        self.assertEqual(rec["bkg_reco_dtype"], "float32")
        self.assertEqual(json.loads(r.truth.read_text())["sha"], sha(r.patched))        # truth ran on the patched npz
        fdc = r.fdc()
        u = r.t / "unfold"; u.mkdir()
        args = fdc.build_args(["unfold", "--period", "PA", "--receipt", str(r.out), "--pairs=-:-", "--tag", "t",
                               "--out", str(u)])
        self.assertEqual(fdc.run_unfold(args), 0)                                      # unmodified run_unfold
        argv = json.loads((u / "t_b-_j-.npz").read_text())
        self.assertEqual(argv[argv.index("--npz") + 1], str(r.patched))
        self.assertEqual(argv[argv.index("--expect-npz-sha256") + 1], sha(r.patched))
        self.assertEqual(argv[argv.index("--bkg") + 1], str(r.bkg))

    def test_a_clean_all_checks_against_two_independent_patches(self):
        r = self.rig("ALL")
        self.assertEqual(r.run(), 0)
        rec = json.loads(r.out.read_text())
        self.assertTrue(all(rec["all_vs_mp1_zero"]["lat_npz"].values()))
        self.assertTrue(all(rec["all_vs_mp1_zero"]["lat_bkg"].values()))
        self.assertEqual(rec["eavail139"]["mp1_zero_patch_sha256"], sha(r.z_patched))
        self.assertEqual(rec["all_vs_mp1_zero"].get("mp1_zero_patch_receipt"),
                         [str(g.receipt_of(r.z_patched)), sha(g.receipt_of(r.z_patched))])


class TestUsage(Case):
    def test_mp1_arguments_only_for_all(self):
        r = self.rig()
        self.assertEqual(r.run(**{"--mp1-zero-patched": r.patched}), 2)
        a = self.rig("ALL")
        self.assertEqual(a.run(**{"--mp1-lat-bkg": None}), 2)

    def test_role_paths_are_derived_from_the_period(self):
        r = self.rig()
        other = r.t / "eav139-b3-p" / "b5" / "out" / "b5_PB_v2.npz"
        shutil.copy2(r.patched, other); shutil.copy2(g.receipt_of(r.patched), g.receipt_of(other))
        self.assertEqual(r.run(**{"--patched": other}), 2)
        self.assertEqual(r.run(**{"--source": r.nn}), 2)

    def test_output_aliases_refuse(self):
        r = self.rig()
        self.assertEqual(r.run(**{"--truth-out": r.out}), 2)
        self.assertEqual(r.run(**{"--out": r.patched}), 2)

    def test_a_stale_partial_refuses(self):
        r = self.rig()
        r.out.parent.mkdir(parents=True); r.out.with_name(r.out.name + ".partial").write_text("x")
        self.assertEqual(r.run(), 3)

    def test_a_dangling_partial_symlink_refuses(self):
        r = self.rig()
        r.out.parent.mkdir(parents=True)
        os.symlink(r.t / "nowhere", r.out.with_name(r.out.name + ".partial"))
        self.assertEqual(r.run(), 3)
        self.assertFalse((r.t / "nowhere").exists())

    def test_a_difference_report_partial_linked_to_an_input_refuses(self):
        r = self.rig()
        r.out.parent.mkdir(parents=True)
        before = sha(r.bkg)
        os.symlink(r.bkg, r.out.with_name(r.out.name + ".all-vs-mp1-zero.json.partial"))
        self.assertEqual(r.run(), 2)                                   # an alias of an input
        self.assertEqual(sha(r.bkg), before)

    def test_a_dangling_difference_report_partial_refuses(self):
        r = self.rig()
        r.out.parent.mkdir(parents=True)
        os.symlink(r.t / "nowhere", r.out.with_name(r.out.name + ".all-vs-mp1-zero.json.partial"))
        self.assertEqual(r.run(), 3)

    def test_missing_output_parents_are_created(self):
        r = self.rig()
        self.assertFalse(r.out.parent.exists())
        self.assertEqual(r.run(), 0)


class TestR1(Case):
    def test_a_receipt_not_at_its_pin_refuses(self):
        r = self.rig()
        self.refuses(r, **{"--patch-receipt-sha256": "0" * 64})

    def test_an_edited_receipt_refuses(self):
        r = self.rig()
        pin = sha(g.receipt_of(r.patched))
        g.receipt_of(r.patched).write_text(g.receipt_of(r.patched).read_text() + " ")
        self.refuses(r, **{"--patch-receipt-sha256": pin})

    def test_a_non_object_receipt_refuses(self):
        r = self.rig()
        g.receipt_of(r.patched).write_text("[]")
        self.refuses(r)

    def test_malformed_json_is_a_refusal(self):
        r = self.rig()
        g.receipt_of(r.patched).write_text("{not json")
        self.refuses(r, escape_is_failure=json.JSONDecodeError)


class TestR2(Case):
    def test_mode_must_be_npz(self):
        r = self.rig(); r.rewrite_receipt(mode="detector"); self.refuses(r)

    def test_c_null_must_be_the_exact_list(self):
        for bad in (["MCgen"], "x", [0], g.C_NULL[:-1], g.C_NULL[::-1]):
            r = self.rig(); r.rewrite_receipt(c_null=bad); self.refuses(r)

    def test_source_path_must_match(self):
        r = self.rig(); r.rewrite_receipt(source=str(r.nn)); self.refuses(r)

    def test_source_sha_must_match(self):
        r = self.rig(); r.rewrite_receipt(source_sha256="a" * 64); self.refuses(r)

    def test_omnifile_must_be_the_merge(self):
        r = self.rig(); r.rewrite_receipt(omnifile=str(r.flux)); self.refuses(r)

    def test_the_merge_must_be_at_its_pin(self):
        r = self.rig(); self.refuses(r, code=4, **{"--merged-sha256": "b" * 64})

    def test_attempts_need_one_final_pass_on_the_merge(self):
        bad = [[], [{"omnifile": "x", "c_null": "pass"}],
               [{"omnifile": "MERGE", "c_null": "pass"}, {"omnifile": "MERGE", "c_null": "pass"}],
               [{"omnifile": "MERGE", "c_null": "pass"}, {"omnifile": "y", "refused": "z"}], "pass"]
        for att in bad:
            r = self.rig()
            att = json.loads(json.dumps(att).replace("MERGE", str(r.merged).replace("\\", "\\\\")))
            r.rewrite_receipt(attempts=att); self.refuses(r)

    def test_a_refused_attempt_before_the_pass_is_fine(self):
        r = self.rig()
        r.rewrite_receipt(attempts=[{"omnifile": "/other.root", "refused": "C-NULL"},
                                    {"omnifile": str(r.merged), "c_null": "pass"}])
        self.assertEqual(r.run(**{"--patch-receipt-sha256": sha(g.receipt_of(r.patched))}), 0)

    def test_a_merge_replaced_after_p_refuses(self):
        """the same bytes at the same path, but another inode (a restore): P's recorded read is not of this file"""
        r = self.rig()
        tmp = r.merged.with_name("tmp.root"); shutil.copy2(r.merged, tmp); os.replace(tmp, r.merged)
        j = json.loads(r.merged.with_name(r.merged.name + ".json").read_text())
        self.assertEqual(sha(r.merged), j["out_sha256"])                              # the same bytes
        self.assertNotEqual(os.stat(r.merged).st_ino, r.receipt_body["reads"][1]["before"]["ino"])
        self.refuses(r)

    def test_another_device_number_is_not_a_refusal(self):
        """codex r3: st_dev is per client mount; P's node and 2f's may number the same file's device differently"""
        r = self.rig()
        rows = [dict(x, before=dict(x["before"], dev=x["before"]["dev"] + 1), after=dict(x["after"], dev=x["after"]["dev"] + 1))
                for x in r.receipt_body["reads"]]
        r.rewrite_receipt(reads=rows)
        self.assertEqual(r.run(), 0)

    def test_a_merge_replaced_during_the_check_refuses(self):
        """codex r3: the merge R2 hashed must still be that inode when the receipt is written"""
        r = self.rig()
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        orig = fdc.merged_data_pot

        def swap(p, _o=orig, _m=r.merged):
            tmp = _m.with_name("tmp.root"); shutil.copy2(_m, tmp); os.replace(tmp, _m)
            return _o(p)
        fdc.merged_data_pot = swap
        self.assertEqual(self.main_rc(r.argv()), 5)
        self.assertFalse(r.out.exists())

    def test_a_relative_input_path_is_checked_where_it_is(self):
        """codex r4: a relative --nn-npz under the working directory passes the link guard"""
        r = self.rig()
        here = os.getcwd()
        os.chdir(r.t)
        try:
            self.assertEqual(r.run(**{"--nn-npz": r.nn.relative_to(r.t)}), 0)
        finally:
            os.chdir(here)

    def test_a_non_regular_merge_receipt_refuses(self):
        """codex r4: a FIFO at the merge's receipt path is refused by the guard, never opened"""
        import errno, threading, time as _t
        r = self.rig()
        j = r.merged.with_name(r.merged.name + ".json")
        body = j.read_bytes()
        os.unlink(j); os.mkfifo(j)

        def feed():                       # only if a reader opens it (an unguarded run), so the test never hangs
            end = _t.time() + 3
            while _t.time() < end:
                try:
                    fd = os.open(j, os.O_WRONLY | os.O_NONBLOCK)
                except OSError as e:
                    if e.errno != errno.ENXIO:
                        return
                    _t.sleep(0.05)
                    continue
                os.write(fd, body); os.close(fd)
                return
        t = threading.Thread(target=feed, daemon=True); t.start()
        self.refuses(r)
        t.join(4)

    def test_a_symlinked_input_refuses(self):
        """codex r3: nn_PA.npz as a link to the very same bytes: every hash would pass, the link itself refuses"""
        r = self.rig()
        os.unlink(r.nn); os.symlink(r.source, r.nn)
        self.refuses(r)

    def test_an_input_through_a_symlinked_directory_refuses(self):
        r = self.rig()
        d = r.source.parent; real = d.with_name("dumps-real"); os.rename(d, real); os.symlink(real, d)
        self.refuses(r)

    def test_a_receipt_without_a_read_of_the_merge_refuses(self):
        r = self.rig(); r.rewrite_receipt(reads=r.receipt_body["reads"][:1]); self.refuses(r)

    def test_omnifile_bytes_must_be_the_merge_size(self):
        r = self.rig(); r.rewrite_receipt(omnifile_bytes=1); self.refuses(r)

    def test_out_must_name_the_patched_file(self):
        r = self.rig(); r.rewrite_receipt(out=str(r.source)); self.refuses(r)

    def test_out_sha_must_be_the_file_now(self):
        r = self.rig(); r.rewrite_receipt(out_sha256="c" * 64); self.refuses(r)

    def test_a_patched_file_changed_after_its_receipt_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); d["w_truth"] = d["w_truth"] + 1
        np.savez(r.patched, **d)
        self.refuses(r)

    # the receipt pins above are recomputed by argv() from the edited receipt, so only R2 can refuse these


class TestR3(Case):
    def test_the_bkg_must_be_at_its_pin(self):
        r = self.rig(); self.refuses(r, code=4, **{"--lat-bkg-sha256": "d" * 64})

    def test_meta_npz_sha_must_be_the_source(self):
        r = self.rig(); r.write_bkg(r.bkg, "e" * 64, r.merged); self.refuses(r)

    def test_meta_omnifile_must_be_the_merge(self):
        r = self.rig(); r.write_bkg(r.bkg, sha(r.source), r.flux); self.refuses(r)

    def test_a_meta_only_bkg_refuses(self):
        r = self.rig()
        np.savez(r.bkg, meta=np.array(json.dumps({"npz_sha256": sha(r.source), "omnifile": str(r.merged)})))
        self.refuses(r, escape_is_failure=KeyError)              # the missing bkg_reco is an input error

    def test_a_multi_element_meta_refuses(self):
        r = self.rig()
        np.savez(r.bkg, bkg_reco=np.zeros(2, np.float32), bkg_w=np.ones(2), bkg_nd=np.ones(2),
                 meta=np.array(["{}", "{}"]))
        self.refuses(r, escape_is_failure=json.JSONDecodeError)


class TestR4(Case):
    def test_nn_must_be_at_its_pin(self):
        r = self.rig(); self.refuses(r, code=4, **{"--nn-sha256": "f" * 64})

    def test_the_source_file_must_be_at_its_pin(self):
        r = self.rig()
        d = dict(r.src_arrays); d["w_reco"] = d["w_reco"] + 1
        np.savez(r.source, **d)                                  # the receipt still names the old pin
        self.refuses(r, code=4, **{"--source-sha256": r.receipt_body["source_sha256"]})

    def test_nn_differing_from_lat_refuses(self):
        r = self.rig()
        d = dict(r.src_arrays); d["measured"] = d["measured"] + 1
        np.savez(r.nn, **d)
        self.refuses(r)

    def test_a_patched_npz_missing_a_key_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); del d["measured_weights"]
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)

    def test_a_patched_npz_with_an_extra_key_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); d["extra"] = np.zeros(1)
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)


class TestR5All(Case):
    def test_all_with_a_source_that_is_not_mp1_zero_refuses(self):
        """lat_ALL with the same arrays as MP-1 lat_zero but other bytes (compressed): every other check would pass,
        so only the premise (:280, lat_ALL = MP1_ZERO["lat_npz"]) refuses."""
        r = self.rig("ALL")
        np.savez_compressed(r.source, **r.src_arrays)
        shutil.copy2(r.source, r.nn)
        r.write_bkg(r.bkg, sha(r.source), r.merged)
        r.receipt_body = r.write_patch(r.patched, r.source, r.merged, r.src_arrays)
        self.assertNotEqual(sha(r.source), sha(r.z_source))
        self.refuses(r)

    def test_all_citing_its_own_receipt_as_mp1_zeros_refuses(self):
        r = self.rig("ALL")
        self.assertEqual(r.run(**{"--mp1-zero-patched": r.patched,
                                  "--mp1-zero-receipt-sha256": sha(g.receipt_of(r.patched))}), 2)

    def test_mp1_zero_receipt_must_be_at_its_pin(self):
        r = self.rig("ALL"); self.refuses(r, **{"--mp1-zero-receipt-sha256": "0" * 64})

    def test_mp1_zero_receipt_goes_through_r2(self):
        for over in ({"c_null": ["MCgen"]}, {"mode": "detector"}, {"omnifile": "/x.root"}, {"out_sha256": "1" * 64}):
            r = self.rig("ALL"); r.rewrite_receipt("zero", **over); self.refuses(r)

    def test_mp1_zero_source_sha_is_fdcs_pin_not_the_argument(self):
        """the zero receipt's source sha must be fdc.MP1_ZERO["lat_npz"], not whatever the receipt claims: a zero
        receipt naming another source sha refuses although lat_zero.npz itself is at the pin"""
        r = self.rig("ALL"); r.rewrite_receipt("zero", source_sha256="e" * 64); self.refuses(r)

    def test_mp1_zero_source_changed_refuses(self):
        r = self.rig("ALL")
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        np.savez(r.z_source, **dict(r.src_arrays, n_nucleons=np.float64(3e30)))     # the receipts still name the pin
        self.assertEqual(self.main_rc(r.argv()), 4)

    def test_mp1_zero_source_missing_refuses(self):
        r = self.rig("ALL")
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        os.unlink(r.z_source)
        self.assertEqual(self.main_rc(r.argv(), escape_is_failure=FileNotFoundError), 5)

    def test_a_key_set_only_bkg_difference_is_named(self):
        r = self.rig("ALL")
        np.savez(r.z_bkg, bkg_reco=np.arange(4, dtype=np.float32), bkg_w=np.ones(4), bkg_nd=np.ones((2, 2)),
                 meta=np.array("{}"), aux=np.zeros(1))
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        fdc.MP1_ZERO = dict(fdc.MP1_ZERO, lat_bkg=sha(r.z_bkg))
        self.assertEqual(self.main_rc(r.argv()), 5)
        dp = r.out.with_name(r.out.name + ".all-vs-mp1-zero.json")
        self.assertTrue(dp.is_file(), "no reported difference file")
        self.assertEqual(json.loads(dp.read_text())["bkg"].get("_keys_only_in"), {"ALL": [], "MP-1 zero": ["aux"]})

    def test_mp1_lat_bkg_must_be_at_fdcs_pin(self):
        r = self.rig("ALL")
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        fdc.MP1_ZERO = dict(fdc.MP1_ZERO, lat_bkg="2" * 64)
        self.assertEqual(self.main_rc(r.argv()), 4)

    def test_differing_patches_refuse_and_report_counts(self):
        r = self.rig("ALL")
        d = patched_of(r.src_arrays, sha(r.z_source)); d["MCgen"] = d["MCgen"].copy(); d["MCgen"][[1, 4], 2] += 1
        np.savez(r.z_patched, **d); r.rewrite_receipt("zero", out_sha256=sha(r.z_patched))
        self.refuses(r)
        dp = r.out.with_name(r.out.name + ".all-vs-mp1-zero.json")
        self.assertTrue(dp.is_file(), "no reported difference file")
        diff = json.loads(dp.read_text())
        self.assertEqual(diff["result"], "ALL-VS-MP1-ZERO-DIFFERS")
        self.assertEqual(diff["npz"], {"MCgen": {"rows_differing": 2, "rows": 6}})
        self.assertNotIn(str(r.t), json.dumps(diff))                                    # path-free

    def test_an_empty_equal_array_does_not_break_the_report(self):
        """Grok r2: equal empty `measured` arrays (shape (0, 5)) beside a real MCgen difference"""
        r = Rig("ALL", src_over={"measured": np.zeros((0, 5), np.float32)}); self.addCleanup(r._td.cleanup)
        d = patched_of(r.src_arrays, sha(r.z_source)); d["MCgen"] = d["MCgen"].copy(); d["MCgen"][2, 2] += 1
        np.savez(r.z_patched, **d); r.rewrite_receipt("zero", out_sha256=sha(r.z_patched))
        self.refuses(r)
        dp = r.out.with_name(r.out.name + ".all-vs-mp1-zero.json")
        self.assertTrue(dp.is_file(), "no reported difference file")
        self.assertEqual(json.loads(dp.read_text())["npz"], {"MCgen": {"rows_differing": 1, "rows": 6}})

    def test_differing_bkgs_refuse(self):
        r = self.rig("ALL")
        np.savez(r.z_bkg, bkg_reco=np.arange(4, dtype=np.float32) + 1, bkg_w=np.ones(4), bkg_nd=np.ones((2, 2)),
                 meta=np.array("{}"))
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        fdc.MP1_ZERO = dict(fdc.MP1_ZERO, lat_bkg=sha(r.z_bkg))
        self.assertEqual(self.main_rc(r.argv()), 5)
        dp = r.out.with_name(r.out.name + ".all-vs-mp1-zero.json")
        self.assertTrue(dp.is_file(), "no reported difference file")
        diff = json.loads(dp.read_text())
        self.assertEqual(diff["bkg"], {"bkg_reco": {"rows_differing": 4, "rows": 4}})


class TestR6(Case):
    def test_the_merge_receipt_triple(self):
        for over in ({"period": "PB"}, {"out": "/x"}, {"out_sha256": "3" * 64}):
            r = self.rig()
            j = r.merged.with_name(r.merged.name + ".json")
            m = json.loads(j.read_text()); m.update(over); j.write_text(json.dumps(m))
            self.refuses(r)

    def test_the_flux_pin(self):
        r = self.rig()
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        fdc.FLUX = dict(fdc.FLUX, PA="4" * 64)
        self.assertEqual(self.main_rc(r.argv()), 4)

    def test_pot_refusals(self):
        for m_pot, f_pot in ((2.1, 2.0), (2.0, 2.1), (float("nan"), 2.0), (2.0, float("nan")), (0.0, 0.0),
                             (float("inf"), 2.0)):
            r = self.rig(); self.refuses(r, m_pot=m_pot, f_pot=f_pot)

    def test_the_npz_pot_term_alone_refuses(self):
        """the original (and its faithful patch) at 2.1 against a merge and flux file at 2.0: only the npz term"""
        r = Rig("PA", src_over={"data_pot": np.float64(2.1)}); self.addCleanup(r._td.cleanup)
        self.refuses(r)

    def test_a_patched_npz_pot_differing_from_the_original_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); d["data_pot"] = np.float64(2.1)
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)

    def test_a_patched_flux_differing_from_the_original_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); d["flux"] = d["flux"].copy(); d["flux"][0] = 0.6
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)

    def test_the_original_pot_is_the_one_checked(self):
        """codex r2: originals at 2.1, a patch at 2.0 and a merge at 2.0: refused (the original is what :259 reads)"""
        r = Rig("PA", src_over={"data_pot": np.float64(2.1)}); self.addCleanup(r._td.cleanup)
        d = patched_of(r.src_arrays, sha(r.source)); d["data_pot"] = np.float64(2.0)
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)

    def test_root_import_error_is_a_refusal(self):
        r = self.rig()
        fdc = r.fdc()
        r.fdc = lambda m_pot=2.0, f_pot=2.0, _f=fdc: _f
        def no_root(p):
            raise ImportError("No module named 'ROOT'")
        fdc.merged_data_pot = no_root
        self.assertEqual(self.main_rc(r.argv(), escape_is_failure=ImportError), 5)

    def test_a_nan_npz_pot_refuses(self):
        r = self.rig()
        d = patched_of(r.src_arrays, sha(r.source)); d["data_pot"] = np.float64("nan")
        np.savez(r.patched, **d); r.rewrite_receipt(out_sha256=sha(r.patched))
        self.refuses(r)

    def test_a_truth_step_exiting_nonzero_refuses_even_with_its_output(self):
        r = self.rig()
        (r.nd / "s5p_mc_truth_pred.py").write_text(TRUTH_STUB + "sys.exit(9)\n")
        self.refuses(r, code=6)

    def test_a_truth_step_that_writes_nothing_refuses(self):
        r = self.rig()
        (r.nd / "s5p_mc_truth_pred.py").write_text("pass\n")
        self.refuses(r, code=6)


if __name__ == "__main__":
    unittest.main(verbosity=2)
