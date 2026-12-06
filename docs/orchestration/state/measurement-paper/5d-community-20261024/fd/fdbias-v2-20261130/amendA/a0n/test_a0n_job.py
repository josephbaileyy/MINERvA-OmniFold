#!/usr/bin/env python3
"""Tests of a0n_job.py, the A0-N batch driver (local, synthetic; no NERSC, no real product).

End to end, the driver runs as a subprocess on a synthetic of_inputs npz (the real schema, `axes` an object array as
nn_dump_inputs.py:101 writes it) and synthetic products of six truths (nominal x3, W1 x2, W2, A7_mnvtune x2, the fine
A7_genie_cv with its own rho npz, closure_nuwro) made with the producers' helpers, against a replay copy whose input pin
is the synthetic npz's. Cases: all PASS; a canary FAIL and a canary refusal STOP after the canaries; a full-phase FAIL
completes as `fail`; a missing product; an undeclared fine-rho read trips the fence (fence-stop); the self-wall.
In process: the TOCTOU bracket and the header scan of load_inputs_bracketed; plan(). In a subprocess (an audit hook
cannot be removed): the fence's read, write and listdir rules, and a FORKED child that proves the hook live and then
trips it on an undeclared open (director, addition 3).
The driver under test is A0N_JOB_PATH (default: beside this file), so mutants can run against a copy.
Run: python3 -I -B test_a0n_job.py
"""
import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
JOB = Path(os.environ.get("A0N_JOB_PATH", HERE / "a0n_job.py"))
REPO = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                           check=True).stdout.strip())
ROWS = 200_000


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


J = load("a0n_job_under_test", JOB)
RC = load("recompute", JOB.parent / "recompute.py")
P = RC.producers(REPO)
import s5p_stage1_inspect as S  # noqa: E402  (on sys.path through producers)

REPLAY = json.loads((HERE / "replay.json").read_text())
SK = P["s5c_pseudo"].split_key_for


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def code_for(truth):
    e = REPLAY["truths"][truth]
    c = {f: [d for d in REPLAY["code_versions"][f] if d not in REPLAY["code_refused"].get(f, [])][0]
         for f in e["required_code"]}
    if e["kind"] == "s5n":
        c.update(candidate="R", candidate_refine_override={"n_estimators": 400, "num_leaves": 31})
    return c


def synthetic_npz(path, rng, axes_dtype=object, extra=None):
    edges = [np.asarray(S.FINE[ax], float) for ax in S.AXES]
    shape = tuple(len(e) - 1 for e in edges)
    gen = np.empty((ROWS, 5), np.float32)
    for k, e in enumerate(edges):
        gen[:, k] = rng.uniform(e[0], min(e[-1], e[-2] + (e[-2] - e[-3])), ROWS).astype(np.float32)
    gen[:300] = -9999.0
    reco = gen + rng.normal(0, 0.05, gen.shape).astype(np.float32)
    arrays = {"MCgen": gen, "MCreco": reco, "measured": reco[:1000], "pass_reco": rng.random(ROWS) > 0.2,
              "pass_truth": rng.random(ROWS) > 0.05, "w_truth": rng.uniform(0.5, 1.5, ROWS).astype(np.float32),
              "w_reco": rng.uniform(0.5, 1.5, ROWS).astype(np.float32), "measured_weights": np.ones(1000),
              "denom_nd": np.full(shape, 7.0), "flux": np.full(shape[0], 1e-8), "data_pot": np.float64(1e20),
              "n_nucleons": np.float64(3e30), "nedges": np.int64(len(edges)),
              "axes": np.array(list(S.AXES[2:]), dtype=axes_dtype)}
    for i, e in enumerate(edges):
        arrays["edges_%d" % i] = e
    arrays.update(extra or {})
    np.savez(path, **arrays)


class World:
    """A temporary job world: inputs, products, a fine rho, the replay and readset copies, and NS."""

    def __init__(self, root):
        self.root = Path(root)
        rng = np.random.default_rng(20261206)
        self.ns = self.root / "ns"
        (self.ns / "tmp").mkdir(parents=True)
        data = self.root / "data"
        data.mkdir()
        self.npz = data / "of_inputs_5d.npz"
        synthetic_npz(self.npz, rng)
        inputs = P["s5c_unfold"].load_inputs(self.npz)
        names = P["pvl_lib"].npz_axes(np.load(self.npz, allow_pickle=True))
        self.replay = json.loads(json.dumps(REPLAY))
        self.replay["input_npz_sha256"] = sha(self.npz)
        E = self.replay["truths"]
        # the fine A7: a committed fine ratio with its rho npz rewritten to a synthetic one (and its pins updated)
        fine = json.loads((REPO / E["A7_genie_cv"]["source"]).read_text())
        cells = [len(e) - 1 for e in fine["fine_edges"]]
        self.rho = data / "rho-genie_cv-F.npz"
        np.savez(self.rho, rho=rng.uniform(0.5, 1.5, int(np.prod(cells))))
        fine["rho_npz"] = {"path": str(self.rho), "sha256": sha(self.rho)}
        hyp = self.ns / "tmp" / "null-genie_cv-F.json"          # under NS/tmp: a fenced read prefix
        hyp.write_text(json.dumps(fine))
        E["A7_genie_cv"] = dict(E["A7_genie_cv"], source=str(hyp), hypothesis_sha256=sha(hyp))
        self.rows = [("-", "inputs", "noatime", str(self.npz), sha(self.npz)),
                     ("A7_genie_cv", "fine-rho", "plain", str(self.rho), sha(self.rho))]
        plan = [("nominal", [800000, 800001, 800002]), ("W1", [803000, 803001]), ("W2", [804000]),
                ("A7_mnvtune", [970000, 970001]), ("A7_genie_cv", [970000]), ("closure_nuwro", [None])]
        self.paths = {}
        for truth, seeds in plan:
            e = E[truth]
            ratio = RC.load_ratio(REPO, e)
            r = RC.r_for(P, inputs, e, ratio, names)
            for seed in seeds:
                if seed is None:
                    x = P["pvl_lib"].closure_inputs(inputs, r)[1].ravel()
                    meta = {"closure": True, "ratio_sha256": e["ratio_sha256"]}
                    path = data / "L-5D-PV_e_closure_nuwro.npz"
                else:
                    x = P["s5n_pseudo"].true_xsec(inputs, P["s5c_pseudo"].half_mask(ROWS, SK(seed)), r).ravel()
                    meta = {"pseudo_seed": seed, "split_key": SK(seed)}
                    if e["kind"] == "s5n":
                        meta.update(truth=e["truth"], amplitude=e["amplitude"],
                                    eavail_ratio_sha256=e["eavail_ratio_sha256"])
                    else:
                        meta.update(hypothesis={"sha256": e["hypothesis_sha256"]})
                    path = data / ("%s_s%d.npz" % (truth, seed))
                meta.update(input_npz_sha256=self.replay["input_npz_sha256"], code_sha256=code_for(truth))
                self.write_product(path, x, meta)
                self.paths[(truth, seed)] = path
                self.rows.append((truth, "product", "plain", str(path), None))

    @staticmethod
    def write_product(path, x, meta):
        np.savez(path, xtrue_flat=np.asarray(x, float), meta=json.dumps(meta), xsec_flat=np.zeros(3))

    def tamper(self, key, bump_bin=None, meta_patch=None):
        with np.load(self.paths[key], allow_pickle=False) as z:
            x, meta = np.array(z["xtrue_flat"]), json.loads(str(z["meta"]))
        if bump_bin is not None:
            i = int(np.flatnonzero(x > 0)[bump_bin])
            x[i] *= 1 + 1e-6
        meta.update(meta_patch or {})
        self.write_product(self.paths[key], x, meta)

    def run(self, wall=600.0, drop_roles=(), drop_paths=()):
        rp, rs = self.root / "replay.json", self.root / "readset-job.tsv"
        rp.write_text(json.dumps(self.replay))
        lines = ["truth\trole\tread_mode\tpath\tsha256"]
        for t, role, mode, path, pin in self.rows:
            if role in drop_roles or path in drop_paths:
                continue
            pin = pin if pin else (sha(path) if os.path.exists(path) else "0" * 64)
            lines.append("\t".join((t, role, mode, path, pin)))
        rs.write_text("\n".join(lines) + "\n")
        env = {"PATH": "/usr/bin:/bin", "HOME": str(self.root)}
        p = subprocess.run([sys.executable, "-I", "-B", str(JOB), "--deploy", str(REPO), "--ns", str(self.ns),
                            "--replay", str(rp), "--readset", str(rs), "--wall-s", str(wall)],
                           capture_output=True, text=True, env=env, cwd=str(REPO), timeout=900)
        out = self.ns / "out"
        rows = [json.loads(l) for l in (out / "a0n-recompute.jsonl").read_text().splitlines()] \
            if (out / "a0n-recompute.jsonl").exists() else []
        return p, rows


def result_of(p):
    res = [l for l in p.stdout.splitlines() if l.startswith("RESULT ")]
    return res[0].split()[1] if len(res) == 1 else ("NO-SINGLE-RESULT", p.stdout[-2000:], p.stderr[-3000:])


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.w = World(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def test_all_pass(self):
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "ok", p.stderr[-3000:])
        prods = [r for r in rows if r["row"] == "product"]
        self.assertEqual(len(prods), 10)
        self.assertTrue(all(r["verdict"] == "PASS" for r in prods), prods)
        self.assertEqual({r["group"] for r in prods if r["phase"] == "full" and r["truth"] == "nominal"},
                         {"nominal-a", "nominal-b"})
        self.assertEqual({r["truth"] for r in prods if r["phase"] == "canary"},
                         {"nominal", "W1", "W2", "A7_mnvtune", "A7_genie_cv", "closure_nuwro"})
        self.assertEqual(min(r["seed"] for r in prods if r["phase"] == "canary" and r["truth"] == "nominal"), 800000)
        truths = {r["truth"]: r["verdict"] for r in rows if r["row"] == "truth"}
        self.assertEqual(set(truths.values()), {"PASS"})
        out = self.w.ns / "out"
        pre = json.loads((out / "preflight.json").read_text())
        self.assertEqual(pre["start_method"], "fork")
        self.assertEqual(set(pre["threads_env"].values()), {"1"})
        self.assertEqual(pre["inputs"]["objects"], ["axes"])
        self.assertEqual((out / "fence-trips.log").read_text(), "")
        at = json.loads((out / "atime.json").read_text())
        self.assertIn(str(self.w.rho), at["before_ns"])
        for line in (out / "SHA256SUMS").read_text().splitlines():
            want, name = line.split("  ", 1)
            self.assertEqual(sha(out / name), want, name)
        self.assertNotIn("xsec_flat", (out / "a0n-recompute.jsonl").read_text())

    def test_canary_fail_stops_after_canaries(self):
        self.w.tamper(("nominal", 800000), bump_bin=50)
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "canary-stop")
        self.assertTrue(any(l.startswith("[STOP] canary nominal: FAIL") for l in p.stdout.splitlines()), p.stdout)
        prods = [r for r in rows if r["row"] == "product"]
        self.assertEqual({r["phase"] for r in prods}, {"canary"})
        self.assertEqual(len(prods), 6)

    def test_canary_refusal_stops(self):
        self.w.tamper(("W1", 803000), meta_patch={"pseudo_seed": 803001, "split_key": SK(803001)})
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "canary-stop")
        self.assertTrue(any(l.startswith("[STOP] canary W1: REFUSED") for l in p.stdout.splitlines()), p.stdout)

    def test_full_phase_fail_completes(self):
        self.w.tamper(("nominal", 800002), bump_bin=50)
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "fail")
        truths = {r["truth"]: r["verdict"] for r in rows if r["row"] == "truth"}
        self.assertEqual(truths["nominal"], "FAIL")
        self.assertEqual(truths["W1"], "PASS")
        bad = [r for r in rows if r["row"] == "product" and r["verdict"] != "PASS"]
        self.assertEqual([(r["truth"], r["seed"], r["verdict"]) for r in bad], [("nominal", 800002, "FAIL")])
        self.assertFalse([l for l in p.stdout.splitlines() if l.startswith("[STOP]")])

    def test_missing_product_fails_its_truth(self):
        self.w.paths[("W1", 803001)].unlink()
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "fail")
        miss = [r for r in rows if r["row"] == "product" and r["verdict"] == "MISSING"]
        self.assertEqual([(r["truth"], r["seed"]) for r in miss], [("W1", 803001)])

    def test_undeclared_fine_rho_trips_the_fence(self):
        p, rows = self.w.run(drop_roles=("fine-rho",))
        self.assertEqual(result_of(p), "fence-stop")
        stops = [l for l in p.stdout.splitlines() if l.startswith("[STOP] fence:")]
        self.assertTrue(stops and all(str(self.w.rho) in l for l in stops), p.stdout)
        self.assertIn(str(self.w.rho), (self.w.ns / "out" / "fence-trips.log").read_text())

    def test_self_wall_stops(self):
        p, rows = self.w.run(wall=0.001)
        self.assertEqual(result_of(p), "wall-stop")
        self.assertIn("[STOP] wall:", p.stdout)

    def test_strict_row_is_read_strict(self):
        if getattr(os, "O_NOATIME", 0):
            self.skipTest("O_NOATIME exists here: strict-A would succeed")
        for i, row in enumerate(self.w.rows):
            if row[0] == "closure_nuwro":
                self.w.rows[i] = (row[0], row[1], "strict-A", row[3], row[4])
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "canary-stop")
        self.assertTrue(any(l.startswith("[STOP] canary closure_nuwro: REFUSED strict-A") for l in p.stdout.splitlines()),
                        p.stdout)

    def test_inputs_pin_mismatch_refuses_before_any_product(self):
        self.w.replay["input_npz_sha256"] = "0" * 64
        self.w.rows[0] = self.w.rows[0][:4] + ("0" * 64,)
        p, rows = self.w.run()
        self.assertEqual(result_of(p), "refused")
        self.assertIn("[STOP] preflight:", p.stdout)
        self.assertEqual([r for r in rows if r["row"] == "product"], [])


class Bracket(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.npz = Path(self.t.name) / "in.npz"
        synthetic_npz(self.npz, np.random.default_rng(7))
        self.pin = sha(self.npz)

    def tearDown(self):
        self.t.cleanup()

    def fake(self, during=None):
        class U:
            @staticmethod
            def load_inputs(f):
                out = P["s5c_unfold"].load_inputs(f)
                if during:
                    during()
                return out
        return {"s5c_unfold": U, "pvl_lib": P["pvl_lib"]}

    def test_happy_path(self):
        inputs, names, rec = J.load_inputs_bracketed(P, str(self.npz), self.pin, False)
        self.assertEqual(rec["objects"], ["axes"])
        self.assertEqual(names, tuple(P["pvl_lib"].npz_axes(np.load(self.npz, allow_pickle=True))))
        self.assertEqual(inputs["MCgen"].shape[0], ROWS)

    def test_pin_refuses_before_load(self):
        def boom(f):
            raise AssertionError("loaded before the pin")
        Pf = {"s5c_unfold": type("U", (), {"load_inputs": staticmethod(boom)}), "pvl_lib": P["pvl_lib"]}
        with self.assertRaisesRegex(J.Refusal, "is not the pin"):
            J.load_inputs_bracketed(Pf, str(self.npz), "0" * 64, False)

    def test_append_during_load_refuses(self):
        def grow():
            with open(self.npz, "ab") as f:
                f.write(b"\0")
        with self.assertRaisesRegex(J.Refusal, "changed during"):
            J.load_inputs_bracketed(self.fake(grow), str(self.npz), self.pin, False)

    def test_touch_during_load_refuses(self):
        st = os.stat(self.npz)
        with self.assertRaisesRegex(J.Refusal, "changed during"):
            J.load_inputs_bracketed(self.fake(lambda: os.utime(self.npz, ns=(st.st_atime_ns, st.st_mtime_ns + 1))),
                                    str(self.npz), self.pin, False)

    def test_chmod_during_load_refuses(self):                 # ctime only: the director's ctime_ns field
        with self.assertRaisesRegex(J.Refusal, "changed during"):
            J.load_inputs_bracketed(self.fake(lambda: os.chmod(self.npz, 0o400)), str(self.npz), self.pin, False)

    def test_replace_during_load_refuses(self):
        other = Path(self.t.name) / "other.npz"
        shutil.copyfile(self.npz, other)
        with self.assertRaisesRegex(J.Refusal, "changed during"):
            J.load_inputs_bracketed(self.fake(lambda: os.replace(other, self.npz)), str(self.npz), self.pin, False)

    def test_replace_between_lstat_and_open_refuses(self):
        other = Path(self.t.name) / "other2.npz"
        synthetic_npz(other, np.random.default_rng(8))
        real_open = os.open
        done = []

        def swap_then_open(path, *a, **k):
            if os.fspath(path) == str(self.npz) and not done:
                done.append(1)
                os.replace(other, self.npz)
            return real_open(path, *a, **k)
        from unittest import mock
        with mock.patch.object(J.os, "open", swap_then_open):
            with self.assertRaisesRegex(J.Refusal, "fstat differs"):
                J.load_inputs_bracketed(P, str(self.npz), self.pin, False)

    def test_hard_link_refuses(self):
        os.link(self.npz, Path(self.t.name) / "link.npz")
        with self.assertRaisesRegex(J.Refusal, "one link"):
            J.load_inputs_bracketed(P, str(self.npz), self.pin, False)

    def test_hard_link_made_during_load_refuses(self):
        with self.assertRaisesRegex(J.Refusal, "changed during"):
            J.load_inputs_bracketed(self.fake(lambda: os.link(self.npz, Path(self.t.name) / "l2.npz")),
                                    str(self.npz), self.pin, False)

    def test_symlink_refuses(self):
        s = Path(self.t.name) / "sym.npz"
        s.symlink_to(self.npz)
        with self.assertRaises((J.Refusal, OSError)):
            J.load_inputs_bracketed(P, str(s), self.pin, False)

    def test_extra_object_member_refuses(self):
        bad = Path(self.t.name) / "bad.npz"
        synthetic_npz(bad, np.random.default_rng(7), extra={"junk": np.array([{"a": 1}], dtype=object)})
        with self.assertRaisesRegex(J.Refusal, "object-dtype members beyond axes"):
            J.load_inputs_bracketed(P, str(bad), sha(bad), False)

    def test_object_input_member_refuses(self):
        bad = Path(self.t.name) / "bad2.npz"
        synthetic_npz(bad, np.random.default_rng(7), extra={"w_truth": np.array([1.0, 2.0], dtype=object)})
        with self.assertRaisesRegex(J.Refusal, "object-dtype members beyond axes"):
            J.load_inputs_bracketed(P, str(bad), sha(bad), False)

    def test_missing_member_refuses(self):
        bad = Path(self.t.name) / "bad3.npz"
        with np.load(self.npz, allow_pickle=True) as z:
            arrays = {k: z[k] for k in z.files if k != "flux"}
        np.savez(bad, **arrays)
        with self.assertRaisesRegex(J.Refusal, "lack"):
            J.load_inputs_bracketed(P, str(bad), sha(bad), False)

    def test_require_noatime(self):
        if getattr(os, "O_NOATIME", 0):
            self.skipTest("O_NOATIME exists here")
        with self.assertRaisesRegex(J.Refusal, "O_NOATIME"):
            J.load_inputs_bracketed(P, str(self.npz), self.pin, True)

    def test_unicode_axes_accepted(self):                     # no object member at all is also within the rule
        u = Path(self.t.name) / "u.npz"
        synthetic_npz(u, np.random.default_rng(7), axes_dtype=None)
        _, _, rec = J.load_inputs_bracketed(P, str(u), sha(u), False)
        self.assertEqual(rec["objects"], [])


class Plan(unittest.TestCase):
    def rows(self, seeds, inputs_pin=None):
        r = [{"truth": "-", "role": "inputs", "read_mode": "noatime", "path": "/x/in.npz",
              "sha256": inputs_pin or REPLAY["input_npz_sha256"]}]
        r += [{"truth": "W1", "role": "product", "read_mode": "plain", "path": "/x/W1_s%d.npz" % s, "sha256": "a" * 64}
              for s in seeds]
        return r

    def test_canary_is_first_and_rest_grouped(self):
        canary, full, inp, rho = J.plan(self.rows([803000, 803001, 803002]), REPLAY, RC)
        self.assertEqual(canary["W1"]["path"], "/x/W1_s803000.npz")
        self.assertEqual([(g, len(r)) for g, r in full], [("W1", 2)])

    def test_nominal_splits_in_two(self):
        rows = self.rows([])
        rows += [{"truth": "nominal", "role": "product", "read_mode": "plain", "path": "/x/n_s%d.npz" % s,
                  "sha256": "a" * 64} for s in range(800000, 800040)]
        canary, full, _, _ = J.plan(rows, REPLAY, RC)
        self.assertEqual([(g, len(r)) for g, r in full], [("nominal-a", 20), ("nominal-b", 19)])
        self.assertEqual(canary["nominal"]["path"], "/x/n_s800000.npz")

    def test_unsorted_seeds_refuse(self):
        with self.assertRaises(J.Refusal):
            J.plan(self.rows([803001, 803000]), REPLAY, RC)

    def test_duplicate_seed_refuses(self):
        with self.assertRaises(J.Refusal):
            J.plan(self.rows([803000, 803000]), REPLAY, RC)

    def test_inputs_pin_must_be_replays(self):
        with self.assertRaises(J.Refusal):
            J.plan(self.rows([803000], inputs_pin="0" * 64), REPLAY, RC)

    def test_unknown_role_refuses(self):
        r = self.rows([803000]) + [{"truth": "-", "role": "bank", "read_mode": "plain", "path": "/b", "sha256": "0"}]
        with self.assertRaises(J.Refusal):
            J.plan(r, REPLAY, RC)

    def test_unknown_truth_refuses(self):
        r = self.rows([]) + [{"truth": "q3", "role": "product", "read_mode": "plain", "path": "/q_s1.npz", "sha256": "0"}]
        with self.assertRaises(J.Refusal):
            J.plan(r, REPLAY, RC)


FENCE_SCRIPT = textwrap.dedent("""
    import importlib.util, json, multiprocessing as mp, os, sys
    spec = importlib.util.spec_from_file_location("j", sys.argv[1]); J = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(J)
    d = sys.argv[2]; ok_read = os.path.join(d, "ok.txt"); bad = os.path.join(d, "bad.txt"); w = os.path.join(d, "w")
    trip = os.open(os.path.join(w, "trips.log"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    out = {}
    def tries(name, fn):
        try:
            fn(); out[name] = "allowed"
        except PermissionError as e:
            out[name] = "fence" if "A0-N fence" in str(e) else "other:" + str(e)
    pre = J.fence_live()
    sys.addaudithook(J.Fence([ok_read, "/dev/null"], [os.path.join(d, "ro"), sys.prefix, sys.base_prefix], [w], trip))
    out["live_parent"] = J.fence_live(); out["live_before_install"] = pre
    tries("read_declared", lambda: open(ok_read).read())
    tries("read_undeclared", lambda: open(bad).read())
    tries("write_declared_read", lambda: open(ok_read, "a"))
    tries("write_read_prefix", lambda: open(os.path.join(d, "ro", "x"), "w"))
    tries("os_open_write_read_prefix", lambda: os.open(os.path.join(d, "ro", "y"), os.O_WRONLY | os.O_CREAT))
    tries("write_prefix", lambda: open(os.path.join(w, "ok"), "w").close())
    tries("listdir_undeclared", lambda: os.listdir(d))
    tries("scandir_undeclared", lambda: list(os.scandir(d)))
    tries("listdir_read_prefix", lambda: os.listdir(os.path.join(d, "ro")))
    def child():
        if not J.fence_live():
            os._exit(5)
        try:
            open(bad).read()
        except PermissionError:
            os._exit(7)
        os._exit(0)
    mp.set_start_method("fork")
    p = mp.Process(target=child); p.start(); p.join(60)
    out["child_exitcode"] = p.exitcode; out["child_pid"] = p.pid
    os.close(trip)
    print(json.dumps(out))
""")


CHILD_SCRIPT = textwrap.dedent("""
    import importlib.util, os, sys
    spec = importlib.util.spec_from_file_location("j", sys.argv[1]); J = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(J)
    trip = os.open(sys.argv[2], os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    J.run_group({"trip_fd": trip}, "W1", "W1", [], sys.argv[3])   # no fence installed in this process
""")


class FenceTests(unittest.TestCase):
    def test_child_without_a_live_fence_refuses_to_run(self):
        with tempfile.TemporaryDirectory() as d:
            s, trip, part = Path(d, "child.py"), Path(d, "trips.log"), Path(d, "part.json")
            s.write_text(CHILD_SCRIPT)
            p = subprocess.run([sys.executable, "-I", "-B", str(s), str(JOB), str(trip), str(part)],
                               capture_output=True, text=True, timeout=120)
            self.assertEqual(p.returncode, 3, p.stderr)
            self.assertIn("[STOP] fence: not live in child W1", trip.read_text())
            self.assertFalse(part.exists())

    def test_fence_rules_and_forked_child(self):
        with tempfile.TemporaryDirectory() as d:
            d = os.path.realpath(d)
            for n in ("ok.txt", "bad.txt"):
                Path(d, n).write_text("x")
            os.mkdir(os.path.join(d, "ro"))
            os.mkdir(os.path.join(d, "w"))
            s = Path(d, "fence_script.py")
            s.write_text(FENCE_SCRIPT)
            p = subprocess.run([sys.executable, "-I", "-B", str(s), str(JOB), d], capture_output=True, text=True,
                               timeout=120)
            self.assertEqual(p.returncode, 0, p.stderr)
            out = json.loads(p.stdout.strip().splitlines()[-1])
            self.assertFalse(out["live_before_install"])
            self.assertTrue(out["live_parent"])
            self.assertEqual(out["read_declared"], "allowed")
            self.assertEqual(out["read_undeclared"], "fence")
            self.assertEqual(out["write_declared_read"], "fence")
            self.assertEqual(out["write_read_prefix"], "fence")
            self.assertEqual(out["os_open_write_read_prefix"], "fence")
            self.assertEqual(out["write_prefix"], "allowed")
            self.assertEqual(out["listdir_undeclared"], "fence")
            self.assertEqual(out["scandir_undeclared"], "fence")
            self.assertEqual(out["listdir_read_prefix"], "allowed")
            self.assertEqual(out["child_exitcode"], 7)            # live in the child, and its undeclared open tripped
            trips = Path(d, "w", "trips.log").read_text()
            self.assertIn("pid %d" % out["child_pid"], trips)
            self.assertIn(os.path.join(d, "bad.txt"), trips)


if __name__ == "__main__":
    unittest.main(verbosity=2)
