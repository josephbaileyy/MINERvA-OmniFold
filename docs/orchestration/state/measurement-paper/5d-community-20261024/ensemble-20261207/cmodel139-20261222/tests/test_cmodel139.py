#!/usr/bin/env python3
"""Tests of cmodel139-20261222 (local; no NERSC, no unfold product; needs numpy).   python3 -B tests/test_cmodel139.py [-v]

The products are synthetic trees from the builder's own test fixture (nd-unfolding/pv-ladder/test_cmodel5d.py), one with
the 135 config's provenance and one with the 139 config's. The remote script runs on them with only its paths rewritten."""
import base64
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

HERE = Path(__file__).resolve().parent
PKG = HERE.parent
REPO = PKG.parents[6]
sys.path[:0] = [str(PKG), str(REPO / "docs/orchestration/fleet-power")]
import build_cmodel139 as W  # noqa: E402
import fleet_test_support as fts  # noqa: E402
import strip_fetch as ST  # noqa: E402
import test_cmodel5d as TB  # noqa: E402

TOKEN = "ACK-COV2D-T1"
sha = W.sha


def tree(root, which, **kw):
    """The builder's synthetic tree, with that definition's config and ratio digests in its metas."""
    cfg, prep = {"135": (W.PVL / "config.json", W.PVL / "prep-SHA256SUMS"), "139": (W.CONFIG139, W.PREP139)}[which]
    real = TB.B.provenance_refs
    with mock.patch.object(TB.B, "provenance_refs", lambda c, t, p: real(cfg, t, prep)):
        return TB.Tree(root, **kw)


def block(s, n, raw):
    b = base64.b64encode(raw).decode()
    lines = "\n".join(b[i:i + 120] for i in range(0, len(b), 120))
    return f"== FILE {s} {n} sha256={sha(raw)} bytes={len(raw)}\n{lines}\n== END {s} {n}\n"


class Case(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)

    def world(self, central=None, **kw):
        """files, rows, and W pointed at synthetic pins: a real 135 readout built from the synthetic 135 tree."""
        t5, t9 = tree(self.d / "t135", "135"), tree(self.d / "t139", "139", seed=6, **kw)
        files = {("135", p.name): p.read_bytes() for p in (t5.root / "products").iterdir()}
        files |= {("139", p.name): p.read_bytes() for p in (t9.root / "products").iterdir()}
        files["139", W.CENTRAL] = central(t9) if central else t9.p5.read_bytes()
        (self.d / "ref").mkdir()
        with mock.patch.object(W.B.build, "__defaults__", (t5.expect,)):
            ref = W.B.build(W.args(t5.root / "products", t5.p5, W.PVL / "config.json", W.PVL / "prep-SHA256SUMS", self.d / "ref"))
        path = self.d / "ref/cmodel_5d.json"
        rows = {k: sha(v) for k, v in files.items()}
        for name, v in dict(READOUT135=path, READOUT135_SHA=sha(path.read_bytes()), P5_135=t5.p5, file_rows=lambda: rows).items():
            p = mock.patch.object(W, name, v)
            p.start()
            self.addCleanup(p.stop)
        p = mock.patch.object(W.B.build, "__defaults__", (t5.expect,))
        p.start()
        self.addCleanup(p.stop)
        self.ref = ref
        return files

    def run_main(self, files, end="end=x rc=0\n", text=None, tag="a"):
        f = self.d / f"s-{tag}.out.txt"
        f.write_text(text if text is not None else "host=x\n" + "".join(block(*k, v) for k, v in files.items()) + end)
        out = self.d / f"out-{tag}"
        log = io.StringIO()
        with contextlib.redirect_stdout(log):
            rc = W.main(["--fetch", str(f), "--work", str(self.d / f"work-{tag}"), "--out", str(out)])
        if rc == 2:
            self.assertFalse(out.exists(), "a refused build left an output")
        return rc, log.getvalue(), out


class Build(Case):
    def test_builds_139_and_replays_135(self):
        rc, log, out = self.run_main(self.world())
        self.assertEqual(rc, 0, log)
        rec, z = json.loads((out / "cmodel_5d_139.json").read_text()), np.load(out / "cmodel_5d_139.npz")
        self.assertEqual(rec["npz_sha256"], sha((out / "cmodel_5d_139.npz").read_bytes()))
        self.assertEqual(W.B.B2.matrix_sha256(z["C_model"]), rec["matrix_sha256"]["C_model"])
        self.assertNotEqual(rec["matrix_sha256"], self.ref["matrix_sha256"])
        self.assertEqual(rec["replay_135"]["matrix_sha256"], self.ref["matrix_sha256"])
        self.assertEqual(rec["definition"]["mass_pi_pm_gev"], 0.13957)
        self.assertEqual(rec["inputs"]["config_sha256"], W.CONFIG139_SHA)
        self.assertNotIn("P5", rec["form"])
        for k in ("gibuu", "step_adjacent"):
            self.assertIn("not re-measured at 139", rec["labels"][k])
        self.assertIn("equals the central bit for bit: True", log)
        pub = (out / "public.txt").read_text()
        self.assertIn(sha((out / "cmodel_5d_139.json").read_bytes()), pub)
        self.assertEqual([ln for ln in pub.splitlines() if re.search(r"\d\.\d", ln)], [], "a value in the public file")
        for v in (*rec["x"], *rec["sqrt_diag"], *rec["h"], rec["positive_control"]["base27"]["slope"]):
            self.assertNotIn(repr(v), pub + log)

    def test_outputs_inside_a_git_checkout_refuse(self):
        files = self.world()
        (self.d / "repo/.git").mkdir(parents=True)
        f = self.d / "s"
        f.write_text("host=x\n" + "".join(block(*k, v) for k, v in files.items()) + "end=x rc=0\n")
        for work, o in ((self.d / "repo/w", self.d / "o"), (self.d / "w", self.d / "repo/a/o")):
            with contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(W.main(["--fetch", str(f), "--work", str(work), "--out", str(o)]), 2)
            self.assertIn("public repository", log.getvalue())
            self.assertFalse(work.exists() or o.exists())

    def test_one_bit_off_the_central_stops(self):
        def off(t):
            x = np.load(t.p5)["xsec_flat"].copy()
            x[777] = np.nextafter(x[777], 2)
            np.savez(self.d / "c.npz", xsec_flat=x)
            return (self.d / "c.npz").read_bytes()
        rc, log, _ = self.run_main(self.world(central=off))
        self.assertEqual(rc, 2)
        self.assertIn("STOP", log)

    def test_a_failed_positive_control_is_labelled_and_exits_1(self):
        rc, log, out = self.run_main(self.world(shift_of=lambda b: np.abs(b)))
        self.assertEqual(rc, 1, log)
        self.assertIn("not evidence", json.loads((out / "cmodel_5d_139.json").read_text())["labels"]["positive_control"])

    def test_a_135_product_in_the_139_folder_refuses_on_provenance(self):
        files = self.world()
        files["139", "L-5D-PV_e_gibuu.npz"] = files["135", "L-5D-PV_e_gibuu.npz"]
        W.file_rows()["139", "L-5D-PV_e_gibuu.npz"] = sha(files["139", "L-5D-PV_e_gibuu.npz"])   # its pin follows it
        rc, log, _ = self.run_main(files)
        self.assertEqual(rc, 2)
        self.assertIn("input_npz_sha256", log)

    def test_a_replay_that_differs_refuses(self):
        files = self.world()
        ref = json.loads(W.READOUT135.read_text())
        ref["matrix_sha256"]["C_abs"] = "0" * 64
        W.READOUT135.write_text(json.dumps(ref))
        with mock.patch.object(W, "READOUT135_SHA", sha(W.READOUT135.read_bytes())):
            rc, log, _ = self.run_main(files)
        self.assertEqual(rc, 2)
        self.assertIn("replay differs", log)

    def test_a_fetch_that_is_not_the_pinned_set_refuses(self):
        files = self.world()
        k = ("139", "L-5D-PV_e_nuwro.npz")
        cases = {"missing": {q: v for q, v in files.items() if q != k}, "extra": files | {("139", "x.npz"): b"x"},
                 "swapped": files | {k: files["139", "L-5D-PV_e_gibuu.npz"]}}
        for tag, f in cases.items():
            with self.subTest(tag):
                self.assertEqual(self.run_main(f, tag=tag)[0], 2)
        body = "".join(block(*q, v) for q, v in files.items())
        for tag, text in {"twice": body + block(*k, files[k]) + "end=x rc=0\n", "rc3": body + "end=x rc=3\n",
                          "error": body + "FETCH-ERROR x\nend=x rc=0\n", "cut": body}.items():
            with self.subTest(tag):
                self.assertEqual(self.run_main(files, text=text, tag=tag)[0], 2)


class Pins(unittest.TestCase):
    def test_generated_files_match(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(PKG / "mk_fetch.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_the_real_pins(self):
        for p, s in ((W.READOUT135, W.READOUT135_SHA), (W.CONFIG139, W.CONFIG139_SHA), (W.PREP139, W.PREP139_SHA)):
            W.pinned(p, s)
        rows = W.file_rows()
        self.assertEqual(len(rows), 13)
        e = W.expect139(rows)
        self.assertEqual({k: rows["135", f"{k}.npz"] for k in W.B.EXPECT["products"]}, W.B.EXPECT["products"])
        self.assertFalse(set(e["products"].values()) & set(W.B.EXPECT["products"].values()))
        self.assertEqual(sha(W.P5_135.read_bytes()), W.B.EXPECT["p5"])
        cfg = json.loads(W.CONFIG139.read_text())
        self.assertEqual(cfg["eavail_definition"], {"name": "139", "mass_pi_pm_gev": 0.13957})
        W.B.provenance_refs(W.CONFIG139, W.PVL / "tasks.tsv", W.PREP139)
        self.assertEqual(json.loads(W.READOUT135.read_text())["code_sha256"]["build_cmodel5d.py"], sha((W.PVL / "build_cmodel5d.py").read_bytes()))


class Remote(Case):
    def run_remote(self, change=None, argv=("fetch",)):
        root = self.d / "ps"
        rows = [ln.split("\t") for ln in (PKG / "files.tsv").read_text().splitlines()]
        src = (PKG / "fetch_remote.sh").read_text()
        for i, (_, want, _, path) in enumerate(rows):
            p = root / path[1:]
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b"product %d" % i)
            src = src.replace(want, sha(p.read_bytes()))
        raw = [ln for ln in (PKG / "raw-names.txt").read_text().splitlines() if "/mp3b/" in ln]
        p = root / raw[0][1:]
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"flat")
        (p.parent / "nuwro.root").write_bytes(b"events")
        src = src.replace("/pscratch/sd/j/josephrb", f"{root}/pscratch/sd/j/josephrb")
        if change:
            change(root / rows[0][3][1:])
        before = {q: q.stat().st_mtime_ns for q in root.rglob("*")}
        r = subprocess.run(["bash", "-s", *argv], input=src, capture_output=True, text=True, timeout=120)
        self.assertEqual({q: q.stat().st_mtime_ns for q in root.rglob("*")}, before, "the fetch changed something")
        return r, rows

    def test_prints_every_pinned_file_and_the_raw_names(self):
        r, rows = self.run_remote()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2000:])
        pins = {(s, n): sha(b"product %d" % i) for i, (s, _, n, _) in enumerate(rows)}
        (self.d / "f").write_text(r.stdout)
        (self.d / "w").mkdir()
        W.decode(self.d / "f", self.d / "w", pins)
        self.assertEqual((self.d / "w/products-139" / W.CENTRAL).read_bytes(), b"product 6")
        self.assertRegex(r.stdout, r"(?m)^BESIDE f 6 .*/nuwro\.root$")
        self.assertEqual(len(re.findall(r"^MISSING ", r.stdout, re.M)), 202)

    def test_the_stripped_copy_holds_no_body(self):
        r, rows = self.run_remote()
        full = r.stdout.replace(str(self.d / "ps"), "").encode()
        (self.d / "s.out").write_bytes(full)
        p = subprocess.run([sys.executable, "-I", "-B", str(PKG / "strip_fetch.py"), str(self.d / "s.out"), str(self.d / "pub")],
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        pub = (self.d / "pub").read_text()
        for i in range(len(rows)):
            b = base64.b64encode(b"product %d" % i).decode()
            self.assertIn(b, full.decode())
            self.assertNotIn(b, pub + p.stdout)
        kept = [ln for ln in full.decode().splitlines() if not ST.BODY.fullmatch(ln)]
        self.assertEqual([ln for ln in pub.splitlines()[:-1] if "base64 lines removed" not in ln], kept)
        self.assertEqual(pub.count("[1 base64 lines removed]"), 13)
        self.assertIn(sha(full), pub.splitlines()[-1])

    def test_strip_fails_closed(self):
        body = "QUJD" * 30
        h = f"== FILE 139 a.npz sha256={'0' * 64} bytes=9\n"
        for bad in (body, h + body + "\nnot base64 !\n== END 139 a.npz", h + body + "\n== END 139 b.npz", "x " + body,
                    f"MISSING {body}", h.strip() + " " + body, f"host={body} start=x", "caf\u00e9"):
            (self.d / "in").write_text(bad + "\n")
            with contextlib.redirect_stdout(io.StringIO()) as log:
                self.assertEqual(ST.main([str(self.d / "in"), str(self.d / "o")]), 2, bad[:60])
            self.assertNotIn("QUJD", log.getvalue())
            self.assertFalse((self.d / "o").exists())
        cut = ST.strip((h + body + "\n" + body[:7]).encode())   # a fetch cut inside a body
        self.assertNotIn("QUJD", cut)
        self.assertIn("never closed", cut)

    def test_a_bad_product_is_named_and_not_printed(self):
        def link(p):
            shutil.copy(p, self.d / "t")
            p.unlink()
            p.symlink_to(self.d / "t")
        for name, change in {"changed": lambda p: p.write_bytes(b"other"), "gone": Path.unlink, "link": link,
                             "big": lambda p: p.write_bytes(b"0" * 1048576)}.items():
            with self.subTest(name):
                shutil.rmtree(self.d / "ps", ignore_errors=True)
                r, _ = self.run_remote(change)
                self.assertEqual(r.returncode, 3)
                self.assertIn("FETCH-ERROR 139 L-5D-PV_e_tune_v1.npz", r.stdout)
                self.assertNotIn("== FILE 139 L-5D-PV_e_tune_v1.npz", r.stdout)
                self.assertRegex(r.stdout, r"(?m)^end=\S+ rc=3$")

    def test_usage_and_no_writing_command(self):
        self.assertEqual(self.run_remote(argv=("fetch", "x"))[0].returncode, 2)
        code = "\n".join(ln for ln in (PKG / "remote_head.sh").read_text().splitlines() if not ln.startswith("#"))
        self.assertIsNone(re.search(r"\b(sbatch|srun|salloc|scancel|scontrol|chmod|mv|cp|ln|touch|rm|rmdir|mkdir|git|tee)\b", code))
        self.assertEqual(re.findall(r">(?!&1)[^\n]*", re.sub(r"echo \"[^\"]*\"", "", code)), [])


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("cmodel139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        shutil.copy(PKG / "fetch_remote.sh", self.pkg)
        src = (PKG / "connect_cmodel139.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        self.head, self.tail = src[:b0] + blk, src[b1:]
        self.install()
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; exit ${{T_RC:-0}}')

    def install(self, tail=None):
        (self.pkg / "connect_cmodel139.sh").write_text(self.head + (tail or self.tail))
        self.sha = sha((self.pkg / "connect_cmodel139.sh").read_bytes())

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / "connect_cmodel139.sh"), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def refused(self, rc, *args, **env):
        r = self.go(*args, **env)
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_the_gates(self):
        self.refused(3, "0" * 64, TOKEN, "fetch")
        self.refused(2, self.sha, "nope", "fetch")
        self.refused(3, self.sha, "ACK-COV2D-T2", "fetch")
        self.refused(4, self.sha, TOKEN, "fetch", T_CERT="1000")
        for bad in ((), ("fetch", "x"), ("submit",), ("hook",), ("fetch", "--check-only", "x")):
            with self.subTest(bad):
                self.refused(2, self.sha, TOKEN, *bad)
        self.refused(0, self.sha, TOKEN, "fetch", "--check-only")

    def test_a_changed_remote_script_or_a_tape_path_refuses(self):
        p = self.pkg / "fetch_remote.sh"
        old = sha(p.read_bytes())
        p.write_text(p.read_text() + "# x/.tape/y\n")
        self.refused(3, self.sha, TOKEN, "fetch")
        self.install(self.tail.replace(old, sha(p.read_bytes())))
        self.refused(6, self.sha, TOKEN, "fetch")

    def test_one_connect_sends_the_pinned_script_and_keeps_the_out(self):
        r = self.go(self.sha, TOKEN, "fetch", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual(len(log), 1)
        self.assertTrue(log[0].endswith("saul.nersc.gov exec timeout -k 10 900 nice -n 19 bash -s fetch"), log[0])
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "fetch_remote.sh").read_bytes())
        out = next((self.d / "out").iterdir())
        self.assertRegex(out.name, r"^fetch-\d{8}T\d{6}Z$")
        self.assertNotIn("\nremote\n", r.stdout)


if __name__ == "__main__":
    unittest.main()
