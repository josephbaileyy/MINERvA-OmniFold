#!/usr/bin/env python3
"""The T1 readout job from its first command to its report, on lists of the real form.

The readout job 63818826 stopped at the manifest: members.json maps all 222 rows of the queue, the main list has 202, and
no test had used lists of that form. Here the three commands are taken from sbatch_fs4_t1.sh itself and run in the job's
order, each by its program's main().

REAL (committed): the commands; the queue's files, held to fs4_t1_queue.sha256; the run's members.json (its 222 rows, 44
members and their digests); the grid, the 153 functionals and the 16 cells; every pinned file the readout reads but one;
the staged roots; the bound code's digests and the LightGBM record.

MADE UP: every product, sidecar, edges set and sigma replica, written with the writers' meta layouts of
test_fs4t1_readout.py and test_fs4_readout.py, at the real relative paths; T0's manifest and readout, by T0's own programs
from made-up products. So these differ from the real run: the /pscratch roots (a temporary folder), members.json's INDEX
and role file digests, and the committed sums of step (iii), FD-STAB and s5e's C3 and the sigma receipt, which must name
the made-up files. The arrays are smooth factors, chosen so that every gate passes: a verdict here says nothing about C1.

    OMP_NUM_THREADS=1 python3 -B -W ignore -m unittest -v nd-unfolding/tests/test_fs4t1_whole_readout.py
"""
import functools
import io
import json
import os
import re
import shlex
import sys
import tempfile
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
ND = HERE.parent
REPO = ND.parent
for p in (str(ND), str(HERE)):
    if p not in sys.path:
        sys.path.insert(0, p)
import estimator_stability_analyze as esa  # noqa: E402
import fs4_manifest as M  # noqa: E402
import fs4_readout as R  # noqa: E402
import fs4_t0_entry as T0E  # noqa: E402
import fs4_t1_queue as Q  # noqa: E402
import fs4t1_manifest as T  # noqa: E402
import fs4t1_readout as Rd  # noqa: E402
import s5e_analyze_candidate as sac  # noqa: E402
import test_fs4_readout as T0T  # noqa: E402
import test_fs4t1_readout as TT  # noqa: E402

ENSEMBLE = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
REAL_MEMBERS = ENSEMBLE / "fs4-t1-fleet-20261220/receipts/fetch-main-20261224T051751Z/root/members.json"
REAL_T0 = ENSEMBLE / "fs4-t0-fleet-20261214/receipts/fetch-full-20261220T062512Z/root/read"
JOB = ND / "sbatch_fs4_t1.sh"
MAINS = {"nd-unfolding/fs4_t1_queue.py": Q, "nd-unfolding/fs4t1_manifest.py": T, "nd-unfolding/fs4t1_readout.py": Rd}


def job_commands(root: Path, t0_root: Path, which: str) -> list:
    """The readout's commands as the job runs them: [(program, argv), ...]."""
    text = JOB.read_text()
    block = re.search(r'\( cd "\$D" && (.*?) \) > "\$L/readout\.log" 2>&1\n', text, re.S)
    if block is None or 'R="$OUT/read"; mkdir -p "$R"\n' not in text:
        raise AssertionError("sbatch_fs4_t1.sh's readout block is not of the form this test knows")
    s = block.group(1).replace("\\\n", " ")
    for var, value in (("$R", f"{root}/read"), ("$ARG", which), ("$T0OUT", str(t0_root)), ("$OUT", str(root))):
        s = s.replace(var, value)
    if "$" in s:
        raise AssertionError(f"a variable of the job's block is not set: {s}")
    out = []
    for part in s.split(" && "):
        words = shlex.split(part)
        if words[0] != "python3" or words[1] not in MAINS:
            raise AssertionError(f"not a command of the readout: {words[:2]}")
        out.append((words[1], words[2:]))
    return out


def s_array(B, jitter, amp=0.05):
    """T0T.s_array with one factor per jitter for the whole grid: an integral over many cells keeps it."""
    x = T0T.X0 * (1.03 if B == "B0" else 1.0)
    return x if jitter is None else x * (1.0 + 4 * amp * np.cos((jitter + 1) * 0.37))


class World:
    """The made-up products under the real names, below one temporary folder."""

    def __init__(self, base: Path, patch):
        self.base = base
        self.contract = json.loads((REPO / R.S5C_CONTRACT).read_text())
        self.U, names = esa.functionals(self.contract)
        self.names = list(names)
        k = np.arange(self.U.shape[1])
        roots, real = T0E.opened_roots(T0E.roots(REPO)), R.readout_staged(REPO)
        first = {n: next(p for p in sorted(real["digest"]) if real["digest"][p] and p.startswith(v + "/"))
                 for n, v in roots.items()}
        x0 = np.round(1.0 + 0.1 * np.sin(k), 3)
        patch(T0T, NCELL=len(k), K=k, X0=x0, G=np.round(np.cos(0.2 * k) + 1.5, 2), s_array=s_array, BANK=roots["bank"],
              DET=roots["detector_dir"], RATIOS=roots["ratios"], PINNED=[first["bank"], first["detector_dir"]])
        patch(TT, K=k, X0=x0, O3=Rd.o3_record(REPO), member_digest=lambda digest: digest)
        self.t0()
        self.step3_and_t1(patch)
        self.sigma(patch)
        # the committed sums of the made-up files, by absolute path (the job's --repo stays this checkout)
        sums = {n: str(self.base / "repo" / getattr(M, n)) for n in ("FD_SUMS", "C3_INVENTORY", "C3_F0B")}
        patch(M, FD_ROOT=str(self.base / "fd"), **sums)

    def t0(self):
        T0T.build_template(self.base)
        f = T0T.Fx.__new__(T0T.Fx)
        f.base = self.base
        f.root, f.repo, f.fd, f.c3 = (self.base / d for d in ("root", "repo", "fd", "c3"))
        man = f.manifest()
        if man["verdict"] != "BUILT":
            raise AssertionError(man["refusals"][:3])
        self.t0_root = f.root
        read = f.root / "read"
        read.mkdir()
        (read / "fs4-manifest-full.json").write_text(json.dumps(man))
        with redirect_stdout(io.StringIO()) as out:
            rc = R.main(["t0", "--manifest", str(read / "fs4-manifest-full.json"), "--repo", str(REPO), "--out",
                         str(read / "fs4-readout-full.json")])
        if rc != 0:
            raise AssertionError(out.getvalue())

    def step3_and_t1(self, patch):
        self.root, step3 = self.base / "t1", self.base / "step3"
        queue = self.base / "queue"
        Q.write(Q.build(REPO, Q.ROOT), queue)
        want = dict(reversed(line.split()) for line in (ND / Q.SUMS).read_text().splitlines())
        got = {p.name: M.sha256_bytes(p.read_bytes()) for p in queue.iterdir()}
        if got != want:
            raise AssertionError("the queue built here is not the committed one")
        self.queue = {n: [line.split("\t") for line in (queue / n).read_text().splitlines()]
                      for n in ("products.tsv", "run.tsv", "job-fallback.tsv")}
        self.root.mkdir()
        (self.root / "run.tsv").write_bytes((queue / "run.tsv").read_bytes())
        (self.root / "products.tsv").write_text((queue / "products.tsv").read_text().replace(T.STEP3_ROOT, str(step3)))

        self.members = json.loads(REAL_MEMBERS.read_text())
        real_edges = T.STEP3_EDGES
        for digest, e in self.members["members"].items():
            if e["reused_from"] is not None:
                if (e["reused_from"], e["edges"]) != (real_edges, real_edges):
                    raise AssertionError("the real members.json reuses another set than step (iii)'s")
                e.update(reused_from=str(step3 / "edges"), edges=str(step3 / "edges"))
            e["index_sha256"], e["role_files"] = self.write_set(digest, e)
        (self.root / "members.json").write_text(json.dumps(self.members))
        s = next(e for e in self.members["members"].values() if e["reused_from"])
        for seed in T.CREDIT_SEEDS:
            TT.save_with_sidecar(step3 / T.step3_rel(seed), TT.s_arrays("R", seed), TT.step3_meta(seed, s["index_sha256"]))
        TT.write_sums(self.base)
        sums = self.base / "repo" / T.STEP3_SUMS
        patch(T, STEP3_ROOT=str(step3), STEP3_EDGES=str(step3 / "edges"), STEP3_SUMS=str(sums),
              STEP3_SUMS_SHA256=M.sha256_bytes(sums.read_bytes()))
        self.fallback_ids = {row[0] for row in self.queue["job-fallback.tsv"]}
        for cols in self.queue["products.tsv"]:
            if cols[4] not in self.fallback_ids:
                self.product(*cols)

    def set_dir(self, e: dict) -> Path:
        return Path(T.edges_dir(self.root, e["edges"]))

    def write_set(self, digest: str, e: dict) -> tuple:
        d, key = self.set_dir(e), e["keys"][0]
        d.mkdir(parents=True)
        esig, files, roles = e["keys"] == ["E_sig"], {}, {}
        for r in T.LOOP_ROLES if esig else T.EDGE_ROLES:
            body = json.dumps({"edges": [[0.0, 1.0]] * 5, "member": digest, "role": r}).encode()
            (d / f"E1_{r}.json").write_bytes(body)
            files[r] = M.sha256_bytes(body)
            roles[r] = {"file": f"E1_{r}.json", "sha256": files[r], "reference": {"sha256_float64": e["sim"][r]}}
        index = {"schema": T.INDEX_SCHEMA, "variant": T.INDEX_VARIANT, "inputs": TT.member_inputs(key.replace("_", "-", 1)),
                 "sets": {"E1": {**T.EDGE_SET_PARAMS, "roles": roles}}}
        if e["reused_from"] is None:
            index.update(member=digest, sim=e["sim"], obs=e["obs"])
        if esig:
            index["roles_not_fitted"] = {"ref": T.ESIG_REF}
        data = json.dumps(index).encode()
        (d / "INDEX.json").write_bytes(data)
        return M.sha256_bytes(data), files

    def product(self, cell, family, name, role, task_id, rel, reuses) -> Path:
        """One product of the queue's list, as the entry writes it."""
        B, digest = T.CELLS[cell][1], self.members["rows"][task_id]
        e = self.members["members"][digest]
        sha, seed = e["index_sha256"], None
        if family == "S":
            seed = None if name == "base" else int(name[1:])
            arrays, meta = TT.s_arrays(B, seed), T0T.s_meta(B, seed)
        elif family == "B":
            arrays, meta = {"xsec_flat": T0T.closure_array(B, name), "xtrue_flat": T0T.X0}, T0T.closure_meta(B, name)
        elif family == "E":
            arrays, meta = {"xsec_flat": T0T.X0, "xtrue_flat": T0T.X0}, T0T.closure_meta(B, "nominal", signal_only=True)
        else:
            arrays, meta = {"xsec_flat": TT.c3_t1_array(B, int(name[1:])), "xtrue_flat": T0T.X0}, T0T.c3_meta(B, int(name[1:]))
        meta.update(slurm_job="63800001", pilot_fb=TT.pilot_fb(seed, sha), pfb_s=TT.pfb_s(seed),
                    fs4=TT.fs4_t1(cell, B, family, digest, str(self.set_dir(e)), sha, family == "E", task_id, seed))
        if role == "witness":  # step (iii)'s base again: another job and other timings
            meta.update(seconds_unfold=377.5)
            meta["refinement"]["seconds"] = 9.5
            meta["pilot_fb"]["gate_seconds"] = 160.0
        TT.save_with_sidecar(self.root / rel, arrays, meta)
        return self.root / rel

    def sigma(self, patch):
        amendment = R.read_pinned(REPO, Rd.AMENDMENT3, Rd.AMENDMENT3_SHA256)
        first, last = amendment["development"]["K5"]["bootstrap_seeds"]
        d = self.base / "sigma"
        for b in range(first, last + 1):
            T0T.save(d / f"boot_b{b}.npz", {"xsec_flat": T0T.X0 * (1.0 + 0.01 * np.sin(1.7 * b))}, {"boot": b})
        sig, reps = sac.sigma_from(d, self.U, first, last)
        receipt = {**json.loads((REPO / R.SIGMA_RECEIPT).read_text()),
                   "sigma_rel_pct": (100 * sig / np.abs(reps.mean(0))).tolist()}
        read = R.read_pinned
        patch(R, read_pinned=lambda repo, rel, sha: receipt if rel == R.SIGMA_RECEIPT else read(repo, rel, sha))
        patch(Rd, t1=functools.partial(Rd.t1, sigma_dir=str(d)))


class WholeReadout(unittest.TestCase):
    maxDiff = None

    @classmethod
    def setUpClass(cls):
        stack = ExitStack()
        cls.addClassCleanup(stack.close)
        tmp = stack.enter_context(tempfile.TemporaryDirectory(prefix="fs4t1-whole"))
        cwd = os.getcwd()
        stack.callback(os.chdir, cwd)
        os.chdir(REPO)  # the job's cd "$D", with --repo .

        def patch(module, **kw):
            for name, value in kw.items():
                stack.enter_context(mock.patch.object(module, name, value))
        cls.w = World(Path(tmp).resolve(), patch)

    def job(self, which: str) -> tuple:
        """The job's block: each command in turn, until one fails. (exit code, programs run, output)"""
        ran, out = [], io.StringIO()
        for prog, argv in job_commands(self.w.root, self.w.t0_root, which):
            ran.append(prog.rsplit("/", 1)[1])
            with redirect_stdout(out), redirect_stderr(out):
                rc = MAINS[prog].main(argv)
            if rc:
                break
        return rc, ran, out.getvalue()

    def setUp(self):
        read = self.w.root / "read"
        read.mkdir()  # the job's mkdir; its programs refuse a file that is already there
        self.addCleanup(lambda: ([p.unlink() for p in read.iterdir()], read.rmdir()))

    def read(self, name: str) -> dict:
        return json.loads((self.w.root / "read" / name).read_text())

    def whole(self, which: str) -> tuple:
        rc, ran, out = self.job(which)
        man = self.read(f"fs4t1-manifest-{which}.json")
        self.assertEqual((man["verdict"], man["refusals"], man["missing"]), ("BUILT", [], []))
        self.assertEqual(ran, ["fs4_t1_queue.py", "fs4t1_manifest.py", "fs4t1_readout.py"], out)
        doc = self.read(f"fs4t1-readout-{which}.json")
        self.assertEqual({k: c["problems"][:2] for k, c in doc.get("checks", {}).items() if not c["pass"]}, {})
        self.assertEqual((rc, doc["verdict"], doc["route"]), (0, "G4-PASS", "to G5"), doc.get("why"))
        want = {"S": 52, "B": 18, "C3": 40, "E": 1}
        self.assertEqual(man["counts"], {"T1R": want, "T1B0": want})
        # every table of the report is on the real functionals and is complete
        self.assertEqual(doc["functional_names"], self.w.names)
        self.assertEqual(len(doc["functional_names"]), esa.N_FUNCTIONALS)
        for cell in T.CELLS:
            self.assertEqual(len(doc["b_bkg"][cell]), esa.N_FUNCTIONALS)
            self.assertTrue(np.isfinite(doc["b_bkg"][cell]).all())
        self.assertEqual(sorted(doc["g4"]["c"]["by_name"]), sorted(self.w.names))
        self.assertEqual((doc["g4"]["a"]["n_truths"], doc["g4"]["b"]["n"], len(doc["g4"]["b"]["sigma_files"]),
                          doc["g4"]["c"]["union_22"]["n"]), (17, 40, 100, 22))
        self.assertEqual([doc["g3"]["c"]["reading"]] + [doc["g4"][k]["reading"] for k in "abc"], ["PASS"] * 4)
        return man, doc

    def test_the_real_lists_differ_by_exactly_the_20_fallback_rows(self):
        listed, main = {r[4] for r in self.w.queue["products.tsv"]}, {r[0] for r in self.w.queue["run.tsv"]}
        rows = set(json.loads(REAL_MEMBERS.read_text())["rows"])
        self.assertEqual((len(rows), len(main), rows), (222, 202, listed))
        self.assertEqual((rows - main, len(T.FALLBACK_TASKS)), (set(T.FALLBACK_TASKS), 20))
        self.assertEqual(self.w.fallback_ids, set(T.FALLBACK_TASKS))

    def test_the_main_set_from_the_first_command_to_the_report(self):
        man, doc = self.whole("main")
        self.assertEqual((man["credit"]["source"], man["credit"]["credited"]), ("step3", True), man["credit"].get("why"))
        self.assertEqual(sum(r["origin"] == "credited" for r in man["rows"]), 21)
        self.assertEqual(sum(r["origin"] in ("new", "witness") for r in man["rows"]), 202)

    def test_the_fallback_set_from_the_first_command_to_the_report(self):
        for cols in self.w.queue["products.tsv"]:
            if cols[4] in self.w.fallback_ids:
                p = self.w.product(*cols)
                self.addCleanup(p.unlink)
                self.addCleanup(Path(T.sidecar_of(str(p))).unlink)
        man, _ = self.whole("fallback")
        self.assertEqual((man["credit"]["source"], man["credit"]["credited"]), ("rerun", None))
        self.assertEqual(sum(r["origin"] == "new" for r in man["rows"]), 222)

    def test_without_the_20_names_it_stops_as_the_job_63818826_did(self):
        with mock.patch.object(T, "FALLBACK_TASKS", ()):
            rc, ran, _ = self.job("main")
        man = self.read("fs4t1-manifest-main.json")
        self.assertEqual((rc, ran), (4, ["fs4_t1_queue.py", "fs4t1_manifest.py"]))
        self.assertEqual((man["refusals"], man["missing"]), (
            [f"members.json maps tasks with no product line: {sorted(self.w.fallback_ids)}"], []))
        self.assertFalse((self.w.root / "read" / "fs4t1-readout-main.json").exists())

    def test_the_real_t0_files_are_the_ones_the_readout_accepts(self):
        """T0's manifest and readout as fetched from the run (the job reads them at NERSC)."""
        raw = (REAL_T0 / "fs4-manifest-full.json").read_bytes()
        t0m, t0r = json.loads(raw), json.loads((REAL_T0 / "fs4-readout-full.json").read_text())
        self.assertEqual((t0m["schema"], t0m["mode"], t0m["verdict"]), (M.SCHEMA, "full", "BUILT"))
        self.assertEqual(Rd.premises({"t0_manifest": {"sha256": M.sha256_bytes(raw)}}, t0r), [])
        t1_keys = {(T.T0_OF[r[0]], r[1], r[2]) for r in self.w.queue["products.tsv"]}
        self.assertEqual(t1_keys, {tuple(r["key"]) for r in t0m["rows"]})


if __name__ == "__main__":
    unittest.main()
