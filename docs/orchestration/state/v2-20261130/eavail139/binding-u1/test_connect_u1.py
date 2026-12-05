#!/usr/bin/env python3
"""Harness for the filled U-A connect (eavail139_u1_connect_ua.sh), on binding 3's harness (test_connect_b3p.py,
imported and re-targeted). The shared gates are exercised again here on the U script (the submit happy path, the iris
and quota gates, a remote sha mismatch); the cases below cover what U changes: the historical-pin worktrees (deploy
and job script), the ROOT fill, the lane families, and the fetch of the U products with their evidence.
"""
import hashlib
import io
import json
import os
import subprocess
import sys
import tarfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "binding3"))
import test_connect_b3p as h  # noqa: E402

UB = "docs/orchestration/state/v2-20261130/eavail139/binding-u1"
ROOT = "/pscratch/sd/j/josephrb/eav139-u1a"
NAME = "eav139_u1a"
CFGS = [f"config-ua-lane{k}" for k in range(8)]
FAMS = [f"lane{k}" for k in range(8)]
CFG0 = json.loads((HERE / "config-ua-lane0.json").read_text())
HISTS = {}
for c in CFGS:
    HISTS.update(json.loads((HERE / f"{c}.json").read_text())["hist_pins"])

# the harness's stub serves remote sha256 of deploy-<sha8>/ paths from git at that pin (binding 3's served one pin)
OLD = '''        if p.startswith(root + "/deploy-hist/"):
            rel = p[len(root + "/deploy-hist/"):]
            data = subprocess.run(["git", "-C", clone, "show", f"{hist}:{rel}"], capture_output=True, check=True).stdout'''
NEW = '''        hp = [(d, v) for d, v in json.loads(os.environ["STUB_HISTS"]).items() if p.startswith(d + "/")]
        if hp:
            rel = p[len(hp[0][0]) + 1:]
            data = subprocess.run(["git", "-C", clone, "show", f"{hp[0][1]}:{rel}"], capture_output=True, check=True).stdout'''
assert h.STUB.count(OLD) == 1
h.STUB = h.STUB.replace(OLD, NEW)
h.B, h.ROOT, h.NAME, h.CFGS, h.FAMS = UB, ROOT, NAME, CFGS, FAMS
h.SPARSE = [UB + "/", "docs/orchestration/state/v2-20261130/eavail139/binding3/", "nd-unfolding/*.py",
            "2d-unfolding/unfold_2d_omnifold_unbinned.py"]
setUpModule, tearDownModule = h.setUpModule, h.tearDownModule


class URig(h.Rig):
    def env(self):
        env = super().env()
        env["STUB_HISTS"] = json.dumps(HISTS)
        return env

    def run(self, *args):
        env = self.env()
        p = subprocess.run(["bash", str(self.clone / UB / "eavail139_u1_connect_ua.sh"), *args],
                           capture_output=True, text=True, env=env)
        return p.returncode, p.stdout + p.stderr


def sha(b):
    return hashlib.sha256(b).hexdigest()


def fetch_scenario(rig, tamper=None, steps_outputs=None, extra=None, elapsed=3000, copy_src=True, rc=0,
                   copy_atime=False, copy_no_ident=False):
    """per lane: steps.json (every step ended; each rerun's outputs and their shas), preflight.json, SHA256SUMS over
    out/'s top-level files, the copy-fu stage receipt, and the products under out/<step>/."""
    members, lines = {}, ["[b3] python 3.11.14"]
    for cfg, lane in zip(CFGS, FAMS):
        c = json.loads((rig.clone / UB / f"{cfg}.json").read_text())
        log, prods = [], {}
        for st in c["steps"]:
            e = {"step": st["name"], "kind": st["kind"], "start": "t0", "end": "t1"}
            if st["kind"] == "rerun":
                if rc is not None:
                    e["rc"] = rc
                outs = {}
                for p in st["outputs"]:
                    data = f"product {p}".encode()
                    prods["./" + os.path.relpath(p, ROOT)] = data
                    outs[p] = sha(data)
                e["outputs"] = steps_outputs(outs) if steps_outputs and lane == "lane0" else outs
            if st["kind"] == "tool":
                a = st["argv"]
                rec = {"dst": a[a.index("--dst") + 1], "sha256": a[a.index("--sha256") + 1], "mode": "copy"}
                if copy_src:
                    rec["src"] = a[a.index("--src") + 1]
                rec["atime_changed"] = []
                ident = {"ino": 11, "dev": 7, "size": 6396, "mtime_ns": 1, "ctime_ns": 2}
                rec["reads"] = [{"path": a[a.index("--src") + 1], "opener": "O_NOATIME fd", "atime_changed": copy_atime,
                                 "before": dict(ident, atime_ns=3), "after": dict(ident, atime_ns=3)}]
                if copy_no_ident:
                    rec["reads"] = [{"opener": "O_NOATIME fd", "atime_changed": False}]
                members["./" + os.path.relpath(st["receipt"], ROOT)] = json.dumps(rec).encode()
            log.append(e)
        fm = {f"./{lane}/out/steps.json": json.dumps(log).encode(),
              f"./{lane}/out/preflight.json": json.dumps({"job": "12345"}).encode()}
        rows = "".join(f"{sha(v)}  {k.rsplit('/', 1)[1]}\n" for k, v in sorted(fm.items()))
        members.update(fm)
        members[f"./{lane}/out/SHA256SUMS"] = rows.encode()
        members[f"./driver-{cfg}.log"] = b"RESULT ok\n"
        members.update(prods)
        lines.append(f"RESULT ok {' '.join(x['name'] for x in c['steps'])}  <{cfg}>")
    if tamper:
        members[tamper] = b"tampered"
    members.update(extra or {})
    tar = rig.t / "out.tar"
    h.make_tar(tar, members)
    lines.append("[b3] all drivers done, exit 0")
    return {"job_row": f"12345|{NAME}|COMPLETED|0:0|{elapsed}|billing=256,cpu=256,mem=487802M,node=1|regular_1|m3246|100G\n",
            "steps_rows": "12345.batch|100G|120G|3000\n", "job_out": "\n".join(lines) + "\n", "tar": str(tar)}


class Case(unittest.TestCase):
    def make(self, *a, **kw):
        r = URig(*a, **kw)
        self.addCleanup(r.cleanup)
        return r


class TestSubmit(Case):
    def test_the_filled_root_and_lanes(self):
        r = self.make()
        text = (r.clone / UB / "eavail139_u1_connect_ua.sh").read_text()
        self.assertIn(f"ROOT={ROOT}\n", text)
        self.assertIn('CONFIGS="' + " ".join(f"{c}.json" for c in CFGS) + '"', text)
        p = subprocess.run([sys.executable, "-B", str(r.clone / UB / "fill_connect_u1.py"), "check", "ua",
                            str(r.clone / UB)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)

    def test_happy_submit_adds_each_pin_worktree_and_checks_it_in_the_job_script(self):
        r = self.make()
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        dep = [c for c in r.calls() if "git clone" in c]
        self.assertEqual(len(dep), 1)
        for d, v in HISTS.items():
            self.assertIn(f"{d.rsplit('/', 1)[1]}={v}", dep[0])
        self.assertIn("worktree add -q --detach", dep[0])
        self.assertIn("for e in " + " ".join(FAMS) + "; do", dep[0])
        sb = (r.t / "sbatch-copy").read_text()
        want = " ".join(f"{d.rsplit('/', 1)[1]}={v}" for d, v in sorted(HISTS.items()))
        self.assertIn(f"for h in {want}; do", sb)
        self.assertIn(f"{ROOT}/deploy/{UB}/eavail139_u1_job.py", sb)
        self.assertIn("this job holds 2.50", (r.t / "OUT" / "cpu-balance.txt").read_text())

    def test_a_pin_worktree_code_file_at_another_sha_refuses_before_submission(self):
        k = sorted(x for x in CFG0["code"] if "/deploy-" in x)[0]
        r = self.make({"corrupt_sha": k.split(ROOT + "/", 1)[1]})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("remote digests differ", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))

    def test_a_logged_name_is_never_submitted_again(self):
        r = self.make()
        r.sublog.write_text(f"99999 9000 {NAME}\n")
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 3, out)
        self.assertIn("already in the submission log", out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))

    def test_the_iris_gate_holds_the_u_a_limit(self):
        r = self.make({"iris": h.iris_charged(20000 - 22.5)})          # 2.50 held fits exactly at 22.5 remaining
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        r = self.make({"iris": h.iris_charged(20000 - 22.4)})
        rc, out = r.run("submit", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertFalse(any("sbatch --parsable" in c for c in r.calls()))


class TestFetch(Case):
    def rig(self, **kw):
        r = self.make()
        r.sublog.write_text(f"12345 9000 {NAME}\n")
        r.scen.write_text(json.dumps(fetch_scenario(r, **kw)))
        return r

    def test_happy_fetch_extracts_and_verifies_every_product(self):
        r = self.rig()
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 0, out)
        got = sorted(str(p.relative_to(r.t / "OUT" / "out")) for p in (r.t / "OUT" / "out").rglob("*.npz"))
        want = sorted(os.path.relpath(p, ROOT) for c in CFGS
                      for s in json.loads((HERE / f"{c}.json").read_text())["steps"] if s["kind"] == "rerun"
                      for p in s["outputs"])
        self.assertEqual(got, want)
        self.assertEqual(len(want), 67)                   # 59 unfold products + 8 paired B5 dumps (read u1-r1)

    def test_a_product_not_at_its_recorded_sha_refuses(self):
        s = [x for x in CFG0["steps"] if x["kind"] == "rerun"][0]
        r = self.rig(tamper="./" + os.path.relpath(s["outputs"][0], ROOT))
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("is not fetched at its recorded sha", out)

    def test_steps_json_must_record_exactly_the_outputs(self):
        r = self.rig(steps_outputs=lambda outs: dict(list(outs.items())[1:]))
        rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        self.assertEqual(rc, 7, out)
        self.assertIn("does not record exactly its outputs", out)

    def test_read_u1_r1_fetch_refusals(self):
        s = [x for x in CFG0["steps"] if x["kind"] == "rerun"][0]
        extra_name = "./" + os.path.relpath(os.path.dirname(s["outputs"][0]), ROOT) + "/stray.npz"
        for kw, why in (({"elapsed": 9001}, "within 9000 s on one node"),
                        ({"extra": {extra_name: b"x"}}, "an undeclared product"),
                        ({"copy_src": False}, "stage receipt does not name"),
                        ({"rc": None}, "steps.json records rc None"),
                        ({"copy_atime": True}, "stage receipt does not name"),        # read u1-r2
                        ({"copy_no_ident": True}, "stage receipt does not name")):     # read u1-r3
            r = self.rig(**kw)
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (kw, out))
            self.assertIn(why, out, kw)

    def test_products_only_at_out_step_depth(self):
        for name in ("./lane0/out/stray.npz", "./lane0/stage/x/y.npz", "./lane0/out/a/b/c.npz", "./lane0/out/a/b.txt"):
            r = self.rig(extra={name: b"x"})
            rc, out = r.run("fetch", "12345", str(r.t / "OUT"), r.m)
            self.assertEqual(rc, 7, (name, out))
            self.assertIn("tar member", out)

    def test_the_remote_collection_takes_the_products(self):
        r = self.rig()
        r.run("fetch", "12345", str(r.t / "OUT"), r.m)
        cmd = [c for c in r.calls() if "tar --null" in c][0]
        cmd = cmd[cmd.index("/usr/bin/env -i"):]
        root = r.t / "remote-root"
        for lane in FAMS:
            (root / lane / "out").mkdir(parents=True); (root / lane / "stage").mkdir()
        (root / "lane0" / "out" / "rerun-x").mkdir()
        (root / "lane0" / "out" / "rerun-x" / "p.npz").write_text("x")
        (root / "lane0" / "out" / "rerun-x" / "p.npz.eavail139-partial").write_text("x")
        (root / "lane0" / "out" / "big.npz").write_text("x")
        (root / "elsewhere.npz").write_text("x")              # read u1-r1: a hard link is never collected
        os.link(root / "elsewhere.npz", root / "lane0" / "out" / "rerun-x" / "linked.npz")
        cmd = cmd.replace(ROOT, str(root)).replace("/usr/bin/env -i ", "/usr/bin/env -i COPYFILE_DISABLE=1 ", 1)
        p = subprocess.run(["bash", "-c", cmd], capture_output=True)
        self.assertEqual(p.returncode, 0, p.stderr)
        names = sorted(m.name for m in tarfile.open(fileobj=io.BytesIO(p.stdout)).getmembers())
        self.assertEqual(names, ["./lane0/out/rerun-x/p.npz"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
