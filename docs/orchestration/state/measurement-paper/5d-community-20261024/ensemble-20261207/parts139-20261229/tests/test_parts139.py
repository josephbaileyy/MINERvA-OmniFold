"""Tests of parts139-20261229 (local; no NERSC, no ROOT, no real event; needs numpy and the tag producer-abdc88c5-ki113).
    python3 -B tests/test_parts139.py [-v]

Made from boot139-20261226's tests. The login script runs for real on a fake pscratch with stub Slurm commands and a real sparse clone of this repository at the
producer commit; the job then runs from the files it wrote: the real entry program and drivers, with only the events and the fit replaced (fake_driver.py)."""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np

PKG = Path(__file__).resolve().parents[1]


def load(name, p):
    spec = importlib.util.spec_from_file_location(name, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


MK = load("mk_parts139", PKG / "mk_parts139.py")
CK = load("check139", PKG / "check139.py")
UN = load("unpack139", PKG / "unpack139.py")
sys.path.insert(0, str(PKG.parents[6] / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

P = "/pscratch/sd/j/josephrb"
TOKEN = "ACK-COV2D-T1"
GIT = shutil.which("git")
MK_C = "1a08792570e688c0ff428a5d0c57848559b49531"
OLD = 1500000000                       # an access time that a plain read would move


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def fake_bin(d, name, body):
    (d / "bin").mkdir(exist_ok=True)
    (d / "bin" / name).write_text("#!/bin/bash\n" + body + "\n")
    (d / "bin" / name).chmod(0o755)


def subst(text, *edits):
    for a, b in edits:
        assert text.count(a) == 1, (text.count(a), a)
        text = text.replace(a, b)
    return text


class Lines(unittest.TestCase):
    def test_the_lines_are_boot139s_with_the_named_arguments_changed(self):
        new = [ln.split("\t") for ln in MK.tasks().splitlines()]
        old = (MK.BOOT / "tasks-139.tsv").read_text().splitlines()[0].split("\t")
        self.assertEqual((len(new), len({n[0] for n in new}), {n[1] for n in new}), (65, 65, {"entry_parts.py"}))
        plain = [n for n in new if n[2] == "--vary"]
        self.assertEqual(len(plain), 61)
        for n in plain:
            allowed = {"--bootstrap-seeds", "--out", "--pseudo-seed"} - {old[i - 1] for i in range(2, len(old)) if old[i] in n}
            self.assertEqual({old[i - 1] for i in range(2, len(old)) if old[i] != n[i + 2]}, allowed)
        for n in new:
            for k in ("--npz", "--bkg", "--expect-npz-sha256", "--expect-bkg-sha256", "--truth", "--amplitude"):
                self.assertEqual(n[n.index(k) + 1], old[old.index(k) + 1])

    def test_the_products(self):
        rows = CK.expected(MK.tasks())
        names = [str(p).removeprefix("@PW@/") for _, p, _ in rows]
        want = ["out/control/boot_b819001.npz"] + [f"out/819000/rounding/round_b-_j{j}.npz" for j in range(819901, 819921)]
        want += [f"out/{p}/{x}/boot_b{b}.npz" for p, last in ((819000, 819100), (819200, 819250)) for x in ("data", "simulation") for b in range(p + 1, last + 1)]
        self.assertEqual((names, len(names)), (want, 321))
        self.assertEqual(names, UN.names())
        for n, (_, _, w) in zip(names, rows, strict=True):
            part = n.split("/")[-2]
            self.assertEqual(w["varied_streams"], {"control": ["data", "simulation", "background"], "data": ["data", "background"], "simulation": ["simulation"], "rounding": None}[part])
            self.assertEqual((w["pseudo_seed"], w["truth"], w["amplitude"], w["iters"], w["estimator_seed"]), (819200 if "819200/" in n else 819000, "nominal", 0.0, 5, 42))
            self.assertEqual((w.get("jitter_mode"), w.get("coords")), ("edge_safe", "float64") if part == "rounding" else (None, None))
            self.assertEqual((w["bootstrap_seed"], w.get("jitter_seed")), (None, int(n[-10:-4])) if part == "rounding" else (int(n[-10:-4]), None))

    def test_the_fetchs_pattern_is_these_names_and_no_other(self):
        self.assertIn(f"NAME='{MK.SAFE}'\n", (PKG / "fetch_remote.sh").read_text())
        some = [f"out/{d}/{f}{b}.npz" for d in ("control", "819000/data", "819000/simulation", "819000/rounding", "819200/data", "819200/simulation", "819200/rounding") for f in ("boot_b", "round_b-_j")
                for b in range(818900, 820000)]
        self.assertEqual({x for x in some if re.fullmatch(MK.SAFE, x)}, set(UN.names()))

    def test_the_products_go_into_this_runs_own_closed_folder(self):
        self.assertEqual(str(UN.CLOSED), "/home/agent/ibu-chi-data/parts139-closed")
        self.assertEqual(re.findall(r"(?m)^(?:CLOSEDROOT|OUTROOT)=.*$", (PKG / "connect_parts139.sh").read_text()),
                         ["OUTROOT=/Users/josephbailey/ibu-chi-data/parts139", "CLOSEDROOT=/home/agent/ibu-chi-data/parts139-closed"])

    def test_the_unpacker_refuses_another_task_list(self):
        lines = (PKG / "tasks-139.tsv").read_text().splitlines(keepends=True)
        for text in ("".join(lines[:-1]), "".join(lines).replace("819246:819250", "819246:819249"), "".join([*lines[:-1], lines[-2]]), "".join(lines).replace(",-:819920", "")):
            with tempfile.TemporaryDirectory() as d, mock.patch.object(UN, "HERE", Path(d)):
                (Path(d) / "tasks-139.tsv").write_text(text)
                self.assertRaises(UN.Refused, UN.names)

    def test_a_used_or_foreign_seed_stops(self):
        self.assertGreater(MK.seeds_unused(), 1000)
        for g, j in (((819050, 50), MK.ROUNDING), ((816000, 50), MK.ROUNDING), ((819200, 50), range(799990, 800010)), ((819200, 50), range(819090, 819110)), ((819980, 50), MK.ROUNDING)):
            with mock.patch.object(MK, "GROUPS", [(819000, 100), g]), mock.patch.object(MK, "ROUNDING", j), self.assertRaises(SystemExit):
                MK.seeds_unused()

    def test_a_rounding_seed_of_an_older_list_stops(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.object(MK, "STATE", Path(d)):
            (Path(d) / "s5p").mkdir()
            for pairs, bad in (("-:819900,3:819921", False), ("-:819900,3:819905", True), ("819920:1", True)):
                (Path(d) / "s5p/old.tsv").write_text(f"x\ty.py\t--pairs={pairs}\n")
                if bad:
                    self.assertRaises(SystemExit, MK.seeds_unused)
                else:
                    self.assertGreater(MK.seeds_unused(), 0)

    def test_another_boot139_stops(self):
        for name in MK.BASE:
            with mock.patch.dict(MK.BASE, {name: "0" * 64}), self.assertRaises(SystemExit):
                MK.generate()

    def test_the_wrapper_is_the_tested_one(self):
        """part_replica.py is main's; its own tests are beside it."""
        self.assertEqual(sha(MK.PROGRAMS["part_replica.py"] / "part_replica.py"), "c4ae3c04e98694a7888485b3fcc5774950f39499a8b15b11469e80b9511d831f")


class Remote(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        """The stored product of the control, made by the plain way: s5e_candidate.py of the producer commit, without this package's programs."""
        cls.st = Path(tempfile.mkdtemp()).resolve()
        cls.addClassCleanup(shutil.rmtree, cls.st)
        names = subprocess.run([GIT, "-C", MK.REPO, "ls-tree", "--name-only", MK_C, "nd-unfolding/"], capture_output=True, text=True, check=True).stdout.split()
        tar = subprocess.run([GIT, "-C", MK.REPO, "archive", MK_C, "2d-unfolding/unfold_2d_omnifold_unbinned.py", *[n for n in names if n.endswith(".py")]], capture_output=True, check=True).stdout
        tarfile.open(fileobj=io.BytesIO(tar)).extractall(cls.st, filter="data")
        for n, t in (("npz", "a"), ("bkg", "b")):
            (cls.st / n).write_text(t)
        row = (MK.BOOT / "tasks-139.tsv").read_text().splitlines()[0].split("\t")[2:]
        for k, v in (("--npz", cls.st / "npz"), ("--bkg", cls.st / "bkg"), ("--bootstrap-seeds", "819001:819001"), ("--out", cls.st / "o")):
            row[row.index(k) + 1] = str(v)
        r = subprocess.run([sys.executable, "-B", str(PKG / "tests/fake_driver.py"), str(cls.st / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(cls.st), "--inventory", str(cls.st / "i"), "--label", "t:stored", "--",
                            str(cls.st / "nd-unfolding/s5e_candidate.py"), *row], capture_output=True, text=True, env={**os.environ, "SLURM_CPUS_PER_TASK": "32"})
        assert r.returncode == 0, r.stdout + r.stderr
        cls.stored = cls.st / "o/boot_b819001.npz"

    def setUp(self):
        self.d = Path(tempfile.mkdtemp()).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.ps, self.pkg, self.root = self.d / "ps", self.d / "pkg", self.d / "root"
        for x in (self.ps, self.pkg, self.root):
            x.mkdir()
        sc = "echo \"JobId=777 JobName=parts139 Account=${T_ACC:-m5425} TimeLimit=05:00:00 QOS=${T_QOS:-regular_1} NumNodes=1-1 JobState=PENDING Reason=JobHeldUser x\""
        for n, b in {"squeue": 'printf "%s" "${SQ:-}"', "sacct": 'printf "%s" "${SA:-}"', "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
                     "lfs": 'echo "      /pscratch 19283522952  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
                     "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo "${SBOUT:-777}"', "scancel": 'echo "scancel $*" >> "$T/calls"',
                     "scontrol": f'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit "${{REL:-0}}"; fi; {sc}',
                     # the clone shares this repository's objects; every other git call is the real one
                     "git": f'[ "$3" = clone ] && set -- "$1" "$2" clone --shared "${{@:4}}"; exec {GIT} "$@"',
                     "srun": 'while [[ $1 == --* ]]; do [[ $1 == --cpus-per-task=* ]] && export SLURM_CPUS_PER_TASK=${1#*=}; shift; done; exec "$@"',
                     "sleep": "exec /usr/bin/sleep 0.2", "conda": '[ -z "${NOCONDA:-}" ] && echo "conda() { :; }"',
                     "python3": f'case "$*" in *mnv_guarded_run.py*) exec {sys.executable} -B {PKG}/tests/fake_driver.py "$@" ;; '
                                f'*"numpy, lightgbm, ROOT"*) echo "${{ENVV:-python 3.11.14 numpy 1.26.4 lightgbm 4.6.0}}"; exit "${{NOLIB:-0}}" ;; esac; exec {sys.executable} "$@"'}.items():
            fake_bin(self.d, n, b)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0), shape=np.array([1, 1, 2, 3, 1]))
        (self.root / "npz").write_text("a")
        (self.root / "bkg").write_text("b")
        self.gen = MK.generate()
        self.head = subst(MK.edit("submit_head.sh").decode(), (f"\nP={P}\n", f"\nP={self.ps}\n"),
                          ("\nURL=https://github.com/josephbaileyy/MINERvA-OmniFold\n", f"\nURL={MK.REPO}\n"))
        self.gen["job.sh"] = subst((PKG / "job.sh").read_text(), ("^/pscratch/sd/j/josephrb/", f"^{self.ps}/"),
                                   ("\nENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n", f"\nENVP={sys.prefix}\n"),
                                   ("\nCONDA=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n", f"\nCONDA={self.d}/bin/conda\n")).encode()
        shutil.copy(self.stored, self.root / "boot_b819001.npz")
        self.inputs = [self.root / n for n in ("npz", "bkg", "data_b-_j-.npz", "boot_b819001.npz")]
        self.gen["INPUTS-S139.sha256"] = "".join(f"{sha(p)}  {p}\n" for p in self.inputs).encode()
        old = [ln.split("  ")[1] for ln in (PKG / "INPUTS-S139.sha256").read_text().splitlines()]
        self.gen["tasks-139.tsv"] = (PKG / "tasks-139.tsv").read_text().replace(old[0], str(self.root / "npz")).replace(old[1], str(self.root / "bkg")).encode()
        self.age()

    def age(self):
        for p in self.inputs:
            os.utime(p, (OLD, p.stat().st_mtime))

    def moved(self):
        return [p.name for p in self.inputs if p.stat().st_atime != OLD]

    def sh(self, src, *argv, text=True, **env):
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        return subprocess.run(["bash", "-s", *argv], input=src if text else src.encode(), capture_output=True, text=text, timeout=300,
                              env={**clean, "PATH": f"{self.d}/bin:{os.environ['PATH']}", "T": str(self.d), **env})

    def submit(self, edit=(), **env):
        src = MK.submit(self.gen, self.head.encode(), MK.edit("submit_tail.sh")).decode()
        return self.sh(subst(src, *edit), "submit", **env)

    def calls(self):
        return (self.d / "calls").read_text().splitlines() if (self.d / "calls").exists() else []

    def pw(self):
        got, = self.ps.iterdir()
        self.assertRegex(got.name, r"^parts139-\d{8}T\d{6}Z$")
        return got

    def clear(self):
        for x in self.ps.iterdir():
            shutil.rmtree(x)
        (self.d / "calls").unlink(missing_ok=True)

    def again(self, pw):
        for x in ("tmp", "status", "inventory", "out"):
            shutil.rmtree(pw / x)
        for x in ("products.sha256", "products.tar", "products.tar.sha256"):
            (pw / x).unlink(missing_ok=True)

    def job(self, pw, **env):
        r = self.sh((pw / "job.sh").read_text(), str(pw), SLURM_JOB_ID="777", **env)
        (pw / "logs/job-777.out").write_text(r.stdout)
        (pw / "logs/job-777.err").write_text(r.stderr)
        return r

    def fetch(self, pw, **env):
        r = self.sh(subst((PKG / "fetch_remote.sh").read_text(), (f"\nP={P}\n", f"\nP={self.ps}\n")), "fetch", pw.name, text=False, **env)
        return r.returncode, r.stdout, r.stderr.decode()

    def unpack(self, tar, log):
        closed = self.d / "closed"
        shutil.rmtree(closed, ignore_errors=True)
        f = closed / "fetch-20261227T010203Z"
        closed.mkdir(mode=0o700)
        f.mkdir(mode=0o700)
        (f / "s.out").write_bytes(tar)
        (self.d / "s.err").write_text(log)
        with mock.patch("sys.stdout", io.StringIO()) as out:
            rc = UN.main([f.name, str(self.d / "s.err")], closed)
        return rc, out.getvalue(), f / "unpacked"

    def test_submit_job_fetch_and_unpack(self):
        r = self.submit()
        self.assertEqual((r.returncode, r.stderr), (0, ""), r.stdout[-2500:])
        pw = self.pw()
        c = self.calls()
        self.assertEqual((len(c), c[1]), (2, "release 777"))
        for w in ("--hold", "-A m5425", "-C cpu", "-N 1", "-q regular", "-t 05:00:00", "-J parts139", f"{pw}/job.sh {pw}"):
            self.assertIn(w, c[0])
        self.assertIn("777|parts139|PENDING\nSUBMITTED job=777 ", r.stdout)
        self.assertEqual([p for p in self.inputs if f"\n{p}: OK\n" in r.stdout], self.inputs)
        n = int(re.search(r"clone files=(\d+)", r.stdout).group(1))
        self.assertLess(n, 700)
        self.assertEqual((n, (pw / "code/docs").exists()), (sum(1 for _ in (pw / "code").rglob("*")) + 1, False))
        r = self.job(pw)
        self.assertEqual(r.returncode, 0, r.stdout[-3000:] + r.stderr[-1500:])
        self.assertIn("PRODUCTS 321 of 321 pass\nPACKED\nPARTS139 rc=0 ", r.stdout)
        self.assertEqual(len(re.findall(r"(?m)^TASK \S+ rc=0 seconds=\d+$", r.stdout)), 65)
        self.assertIn("\nCONTROL passes\n", r.stdout)
        self.assertNotRegex(r.stdout, r"EXTRA|BAD|0\.123456|0\.654321")
        self.assertEqual(self.moved(), [], "an input's access time moved")
        rows = (pw / "products.sha256").read_text().splitlines()
        self.assertEqual({ln[66:] for ln in rows}, set(UN.names()))
        # two pseudo-experiments with the same true cross section; all products differ
        got = {n: np.load(pw / n) for n in UN.names()}
        self.assertEqual((len({z["xtrue_flat"].tobytes() for z in got.values()}), len({z["xsec_flat"].tobytes() for z in got.values()})), (1, 321))
        metas = {n: json.loads(str(z["meta"])) for n, z in got.items()}
        self.assertEqual(len({(n.split("/")[1], json.dumps([m["experiment"], m["split_key"]], sort_keys=True)) for n, m in metas.items() if "control" not in n}), 2)
        self.assertEqual(len({json.dumps([m["experiment"], m["split_key"]], sort_keys=True) for m in metas.values()}), 2)
        self.assertEqual(metas["out/819000/data/boot_b819001.npz"]["code_sha256"]["varied_streams"], ["data", "background"])
        self.assertEqual(metas["out/819000/rounding/round_b-_j819901.npz"]["coords"], "float64")
        self.assertEqual(got["out/control/boot_b819001.npz"]["xsec_flat"].tobytes(), np.load(self.stored)["xsec_flat"].tobytes())
        for f in ("entry_parts.py", "boot_parts.py", "noatime139.py", "part_replica.py"):
            self.assertIn("\n%s  %s\n" % (sha(pw / "code/nd-unfolding" / f), f), r.stdout)
        # the refinement numbers exist in the steps' own output; the fetch must not carry them
        self.assertIn("0.123456", (pw / "logs/task-data_819001.out").read_text())
        rc, tar, log = self.fetch(pw)
        self.assertEqual(rc, 0, log[-800:])
        self.assertNotRegex(log, r"0\.123456|0\.654321|last lines|NO PRODUCTS")
        self.assertIn("\nSENT 321 products\nend=", log)
        print(f"\nMEASURED files and folders in the job's folder: {sum(1 for _ in pw.rglob('*')) + 1}, of them in the clone: {n}")
        rc, out, to = self.unpack(tar, log)
        self.assertEqual((rc, out), (0, f"321 products and products.sha256 in {to}\n"))
        self.assertEqual({ln[66:]: sha(to / ln[66:]) for ln in rows}, {ln[66:]: ln[:64] for ln in rows})
        for change in ("sum", "list", "extra", "short"):
            with self.subTest(change):
                buf = io.BytesIO()
                with tarfile.open(fileobj=io.BytesIO(tar)) as a, tarfile.open(fileobj=buf, mode="w", format=tarfile.USTAR_FORMAT) as b:
                    ms = a.getmembers()
                    for k, m in enumerate(ms[:-1] if change == "short" else ms):
                        body = a.extractfile(m).read()
                        if (change, k) == ("sum", 5):
                            body = body[:-1] + b"!"
                        if (change, k) == ("list", 0):           # the same rows in another order: only the list's own sum can tell
                            body = b"".join(body.splitlines(keepends=True)[::-1])
                        m.size = len(body)
                        b.addfile(m, io.BytesIO(body))
                    if change == "extra":
                        b.addfile(tarfile.TarInfo("out/819000/data/boot_b819101.npz"), io.BytesIO(b""))
                self.assertEqual(self.unpack(buf.getvalue(), log)[0], 1)
                self.assertFalse(to.exists())
        r = self.submit()                                # the job has ended, so only its folder can stop a second one
        self.assertEqual((r.returncode, "has already started" in r.stdout, len(self.calls())), (2, True, 2), r.stdout[-600:])
        # nothing is sent while the job runs, or if a product, the list or the job's verdict is not right
        good, tar0 = (pw / "logs/job-777.out").read_text(), (pw / "products.tar").read_bytes()
        for why, do, undo, env in (("has not ended", None, None, {"SQ": "777\n"}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text(good.replace("CONTROL passes", "CONTROL x")), lambda: (pw / "logs/job-777.out").write_text(good), {}),
                                   ("the archive is not at its sum", lambda: (pw / "products.tar").write_bytes(tar0 + b"!"), lambda: (pw / "products.tar").write_bytes(tar0), {}),
                                   ("not at its sum", lambda: (pw / rows[3][66:]).write_bytes(b"!"), None, {}),
                                   ("exactly the 321 names", lambda: (pw / "products.sha256").write_text("\n".join(rows[1:]) + "\n"), None, {}),
                                   ("exactly the 321 names", lambda: (pw / "products.sha256").write_text("\n".join([rows[0], *rows[:-1]]) + "\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("CONTROL passes\nPRODUCTS 321 of 321 pass\nPARTS139 rc=9 end=x\n"), None, {}),
                                   ("did not pass", lambda: (pw / "logs/job-777.out").write_text("CONTROL passes\nPRODUCTS 320 of 321 pass\nPARTS139 rc=1 end=x\n"), None, {})):
            with self.subTest(why):
                if do:
                    do()
                rc, tar, log = self.fetch(pw, **env)
                self.assertEqual((rc, tar, "NO PRODUCTS SENT" in log), (4, b"", True), log[-600:])
                self.assertIn(why, log)
                if undo:
                    undo()

    def test_what_the_job_reports_when_something_is_wrong(self):
        self.assertEqual(self.submit().returncode, 0)
        pw = self.pw()
        for change, rc, words in (("fail:data_819006", 1, ["TASK data_819006 rc=7 ", "PRODUCTS 316 of 321 pass"]), ("nan:rounding_819901", 3, ["not finite", "PRODUCTS 316 of 321 pass"]),
                                  ("drift:control", 3, ["CONTROL all three streams together don't repeat the stored product", "PRODUCTS 321 of 321 pass"])):
            with self.subTest(change):
                r = self.job(pw, CHANGE=change)
                self.assertEqual(r.returncode, rc, r.stdout[-2500:] + r.stderr[-800:])
                for w in words:
                    self.assertIn(w, r.stdout)
                self.assertFalse((pw / "products.tar").exists())
                frc, tar, log = self.fetch(pw)
                self.assertEqual((frc, tar), (4, b""))
                if change.startswith("fail"):
                    self.assertIn("data_819006, last lines of its error output\nmade-up failure\n", log)
                self.again(pw)
        for env in ({"NOCONDA": "1"}, {"NOLIB": "1"}, {"ENVV": "python 3.11.14 numpy 1.26.4 lightgbm 4.7.0"}):
            r = self.job(pw, **env)
            self.assertEqual((r.returncode, "TASK" in r.stdout), (2, False))
            self.again(pw)
        for where in ("code/nd-unfolding/s5n_pseudo.py", "code/nd-unfolding/boot_parts.py", "code/nd-unfolding/one_more.py", "tasks-139.tsv"):
            with self.subTest(where):
                was = (pw / where).read_bytes() if (pw / where).exists() else None
                with (pw / where).open("a") as f:
                    f.write("#\n")
                r = self.job(pw)
                self.assertEqual((r.returncode, "STOP" in r.stdout, "TASK" in r.stdout), (2, True, False), r.stdout)
                (pw / where).write_bytes(was) if was is not None else (pw / where).unlink()
                self.again(pw)
        with (self.root / "boot_b819001.npz").open("ab") as f:
            f.write(b"!")
        r = self.job(pw)
        self.assertEqual((r.returncode, "\nCONTROL the stored product is not the pinned file\n" in r.stdout), (3, True), r.stdout[-900:])
        self.again(pw)
        np.savez(self.root / "data_b-_j-.npz", xsec_flat=np.arange(6.0) + 1, shape=np.array([1, 1, 2, 3, 1]))
        r = self.job(pw)
        self.assertEqual((r.returncode, "BAD v2's central is not the pinned file" in r.stdout), (3, True), r.stdout[-900:])

    def test_the_real_import_guard_accepts_the_added_programs(self):
        """The producer commit's own mnv_guarded_run.py, not a stand-in, starts entry_parts.py and lets it import everything, for both kinds of line."""
        self.assertEqual(self.submit().returncode, 0)
        w = self.pw() / "code"
        for args, words, code, mod in ((["--vary", "data", "--candidate", "X", "--", "--bootstrap-seeds", "1:1"], "usage: s5e_candidate.py --candidate {B0,R}", 2, "part_replica.py"),
                                       (["--rounding", "--pairs=-:1"], "the following arguments are required", 2, "s5p_numerics.py"), (["--rounding", "--pairs=1:-"], "usage: --rounding with", 2, "noatime139.py"), (["--rounding"], "usage: --rounding with", 2, "noatime139.py"),
                                       (["--rounding", "--pairs=-:1,2:3"], "usage: --rounding with", 2, "noatime139.py"), (["--vary", "all", "--bootstrap-seeds", "1:1"], "usage: boot_parts.py", 2, "boot_parts.py")):
            with self.subTest(args):
                inv = self.d / "inv"
                inv.unlink(missing_ok=True)
                r = subprocess.run([sys.executable, "-B", str(w / "nd-unfolding/mnv_guarded_run.py"), "--expect-root", str(w), "--inventory", str(inv), "--label", "t", "--",
                                    str(w / "nd-unfolding/entry_parts.py"), *args], capture_output=True, text=True, cwd=w, timeout=120)
                self.assertEqual((r.returncode, words in r.stderr), (code, True), r.stderr[-1500:])
                self.assertIn(f"nd-unfolding/{mod}", inv.read_text())

    def test_a_product_that_names_other_code_or_settings_fails(self):
        rows = {str(p).split("/")[-2]: (p, w) for _, p, w in CK.expected(MK.tasks().replace("@PW@", str(self.d)))}
        code = {Path(f).name: h for h, f in (ln.split("  ") for ln in (PKG / "code.sha256").read_text().splitlines())}
        for part, own in (("data", ("boot_parts.py", "part_replica.py")), ("rounding", ("s5p_numerics.py",))):
            p, want = rows[part]
            names = ("s5n_pseudo.py", "s5e_candidate.py", *own)
            streams = {"varied_streams": want["varied_streams"]} if part == "data" else {}
            good = {k: v for k, v in want.items() if k != "varied_streams"} | {"code_sha256": {"candidate": "R", "candidate_refine_override": {}, **streams, **{n: code[n] for n in names}}}
            p.parent.mkdir(parents=True)

            def verdict(meta, x=(1.0, 2.0), shape=(2,), p=p, want=want, **more):
                np.savez(p, xsec_flat=np.array(x), shape=np.array(shape), meta=json.dumps(meta), **{"xtrue_flat": np.array([1.0, 2.0]), **more})
                return CK.problem(p, want, code, (2,))
            self.assertIsNone(verdict(good))
            for k in want:
                if k != "varied_streams":
                    self.assertIn(k, verdict(dict(good, **{k: "x"})))
                    self.assertIn(k, verdict({a: b for a, b in good.items() if a != k}))
            c = good["code_sha256"]
            for other in (["simulation"], ["data", "simulation", "background"], ["data"]):
                self.assertIn("varied_streams", verdict(dict(good, code_sha256=dict(c, varied_streams=other))))
            self.assertIn("candidate", verdict(dict(good, code_sha256=dict(c, candidate="B0"))))
            for n in names:
                self.assertIn("other code", verdict(dict(good, code_sha256=dict(c, **{n: "0" * 64}))))
            for n in names[1:]:
                self.assertIn(n, verdict(dict(good, code_sha256={k: v for k, v in c.items() if k != n})))
            self.assertIn("finite", verdict(good, (1.0,)))
            self.assertIn("xtrue_flat", verdict(good, xtrue_flat=np.array([1.0, np.nan])))
            self.assertIn("not v2's central's", verdict(good, shape=(1, 2)))

    def test_the_control(self):
        def put(p, x, t=1.0):
            p.parent.mkdir(parents=True, exist_ok=True)
            np.savez(p, xsec_flat=np.array([x]), xtrue_flat=np.array([t]))
        c, a, b, s = self.d / "out/control/boot_b819001.npz", self.d / "out/819000/data/boot_b819001.npz", self.d / "out/819000/simulation/boot_b819001.npz", self.d / "s.npz"
        for x, y, z, w, t, word in ((1, 2, 3, 1, 1, None), (1, 2, 3, 1.5, 1, "repeat"), (1, 1, 3, 1, 1, "part alone"), (1, 2, 1, 1, 1, "part alone"), (1, 2, 2, 1, 1, "part alone"), (1, 2, 3, 1, 5, "another true")):
            put(c, x), put(a, y, float(t)), put(b, z), put(s, w)
            got = CK.control(self.d, s)
            self.assertTrue(got is None if word is None else word in got, (word, got))

    def test_each_refusal_comes_before_any_job(self):
        cases = [({"SQ": "5 parts139 PENDING\n"}, "is queued or running"), ({"SA": "9|cov2d_x|RUNNING\n"}, "cov2d job is unended"),
                 ({"USED": "10091"}, "half the m5425 balance"), ({"FILES": "9999000"}, "the scratch room"), ({"SBATCH_QOS": "x"}, "Slurm input variable")]
        for env, why in cases:
            with self.subTest(why):
                r = self.submit(**env)
                self.assertEqual((r.returncode, why in r.stdout, self.calls(), list(self.ps.iterdir())), (2, True, [], []), r.stdout[-600:])

    def test_a_changed_input_code_tag_or_cap_stops_before_any_job(self):
        (self.root / "bkg").write_text("c")
        r = self.submit()
        self.assertEqual((r.returncode, "not the pinned file" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        (self.root / "bkg").unlink()
        r = self.submit()
        self.assertEqual((r.returncode, "is missing" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
        self.clear()
        (self.root / "bkg").write_text("b")
        for edit, why in ((("INODE_CAP=700 ", "INODE_CAP=100 "), "over 100"), (("TAG=producer-abdc88c5-ki113", "TAG=no-such-tag"), "has no tag"),
                          (("for f in entry_parts.py", "echo x > \"$W/new.txt\"; for f in entry_parts.py"), "by more than the four programs")):
            r = self.submit(edit=[edit])
            self.assertEqual((r.returncode, why in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.clear()
        for a, b in ((b"8ebe0277", b"8ebe0278"), (sha(PKG / "entry_parts.py")[:12].encode(), b"0" * 12)):
            was = self.gen["code.sha256"]
            self.gen["code.sha256"] = MK.once(was, a, b)
            r = self.submit()
            self.assertEqual((r.returncode, "not the pinned one" in r.stdout, self.calls()), (2, True, []), r.stdout[-600:])
            self.gen["code.sha256"] = was
            self.clear()

    def test_a_job_that_reads_back_wrong_is_cancelled(self):
        for env in ({"T_ACC": "m3246"}, {"T_QOS": "debug"}, {"REL": "1"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel 777", False), r.stdout[-600:])
            self.clear()

    def test_a_job_that_sbatch_did_not_number_is_cancelled_by_name(self):
        for env in ({"SBFAIL": "1"}, {"SBOUT": "x"}):
            r = self.submit(**env)
            self.assertEqual((r.returncode, self.calls()[-1], "SUBMITTED" in r.stdout), (2, "scancel -u josephrb -n parts139", False), r.stdout[-600:])
            self.clear()

    def test_the_fetch_refuses_other_names(self):
        src = (PKG / "fetch_remote.sh").read_text()
        for bad in (("fetch",), ("fetch", "../x"), ("submit", "parts139-20261222T010203Z"), ("fetch", "boot139-20261222T010203Z")):
            self.assertEqual(self.sh(src, *bad).returncode, 2)


class Generated(unittest.TestCase):
    def test_generated_files_match_and_nothing_deletes(self):
        r = subprocess.run([sys.executable, "-B", str(PKG / "mk_parts139.py"), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        own = "".join((PKG / f).read_text() for f in ("job.sh", "fetch_remote.sh", "submit_remote.sh"))
        self.assertIsNone(re.search(r"(?m)^[^#]*\b(rm|rmdir|mv|chmod)\b", own))

    def test_the_estimator_files_are_small139s(self):
        small = ((PKG.parent / "small139-20261222") / "code.sha256").read_text()
        self.assertTrue((PKG / "code.sha256").read_text().startswith(small))
        self.assertEqual((PKG / "code.sha256").read_text().removeprefix(small).count("\n"), 4)


class Launcher(unittest.TestCase):
    NAME = "connect_parts139.sh"

    def setUp(self):
        self.d = Path(fts.mkdtemp("parts139-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("submit_remote.sh", "fetch_remote.sh"):
            shutil.copy(PKG / f, self.pkg)
        (self.d / "closed").mkdir(mode=0o700)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", CLOSEDROOT=f"{self.d}/closed", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; echo log >&2; exit ${{T_RC:-0}}')

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        pw = "parts139-20261222T010203Z"
        cases = [(3, "0" * 64, TOKEN, "submit"), (2, self.sha, "nope", "submit"), (3, self.sha, "ACK-COV2D-T2", "submit"),
                 (0, self.sha, TOKEN, "submit", "--check-only"), (0, self.sha, TOKEN, "fetch", pw, "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit", "x"), ("fetch",), ("fetch", "../x"), ("fetch", "boot139" + pw[8:]), ("debug",)))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "submit", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").symlink_to("nowhere")
        for m in (("submit",), ("fetch", pw)):
            r = self.go(self.sha, TOKEN, *m)
            self.assertEqual((r.returncode, "NERSC-STOP exists" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.d / "closed").chmod(0o750)
        r = self.go(self.sha, TOKEN, "fetch", pw)
        self.assertEqual((r.returncode, "the closed folder" in r.stdout), (3, True))
        (self.d / "closed").rmdir()
        self.assertEqual(self.go(self.sha, TOKEN, "fetch", pw).returncode, 3)
        (self.pkg / "submit_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "submit").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_each_mode_sends_its_own_script_once_and_only_a_fetch_writes_into_the_closed_folder(self):
        for mode, f in (("submit", PKG / "submit_remote.sh"), ("fetch parts139-20261222T010203Z", PKG / "fetch_remote.sh")):
            (self.d / "ssh.log").unlink(missing_ok=True)
            r = self.go(self.sha, TOKEN, *mode.split(), T_RC="2")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            log = (self.d / "ssh.log").read_text().splitlines()
            self.assertEqual((len(log), log[0].endswith(f"bash -s {mode}")), (1, True))
            self.assertEqual((self.d / "stdin").read_bytes(), f.read_bytes())
            out, = (self.d / "out").glob(mode.split()[0] + "-*")
            closed = list((self.d / "closed").rglob("s.out"))
            self.assertEqual((out / "s.err").read_text(), "log\n")
            self.assertEqual(((out / "s.out").exists(), len(closed)), (mode == "submit", int(mode != "submit")))
        self.assertEqual(closed[0].read_text(), "remote\n")
        self.assertEqual(closed[0].parent.stat().st_mode & 0o777, 0o700)


if __name__ == "__main__":
    unittest.main()
