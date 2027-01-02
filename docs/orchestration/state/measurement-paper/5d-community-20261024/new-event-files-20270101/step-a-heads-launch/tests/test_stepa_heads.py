#!/usr/bin/env python3
"""Tests of step-a-heads-launch (local; no NERSC, nothing from MINERvA).   python3 -B tests/test_stepa_heads.py
The read runs for real on made-up event files. That part needs uproot: HEADS_PY names a python that has it, otherwise this one is used; without uproot it is skipped."""
import hashlib
import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
REPO = Path(__file__).resolve().parents[8]
STEPA = PKG.parent / "step-a"
TOKEN = "ACK-COV2D-T1"
PY = os.environ.get("HEADS_PY", sys.executable)
OWN = None if "HEADS_CACHE" in os.environ else tempfile.TemporaryDirectory(dir="/dev/shm")
CACHE = Path(os.environ.get("HEADS_CACHE") or OWN.name)                 # the made-up event files, each kind once; the fault program shares them between its runs
UPROOT = subprocess.run([PY, "-I", "-c", "import uproot"], capture_output=True).returncode == 0

spec = importlib.util.spec_from_file_location("mk_connect", PKG / "mk_connect.py")
MK = importlib.util.module_from_spec(spec)
spec.loader.exec_module(MK)
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

MAKE = """
import json, sys
import numpy as np, uproot
for path, trees in json.load(open(sys.argv[1])):
    with uproot.recreate(path) as f:
        for name, (rows, columns) in trees.items():
            f.mktree(name, {c: t for c, t in columns.items()})
            if rows:
                f[name].extend({c: np.zeros(rows, t) for c, t in columns.items()})
"""


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def wanted():
    """What the real table code and the real list ask for, read here in another way than in the program."""
    columns = json.loads((STEPA / "columns.json").read_text())
    code = [x.split("//")[0] for x in (STEPA / "StepATables.h").read_text().splitlines()]
    own = {w for x in code for w in re.findall(r'"([A-Za-z_0-9]+)"', x) if re.search(r'Get[A-Za-z]+[(]"' + w + '"', x) and w not in ("Meta", "POT_Used", "STEPA_NOATIME")}
    ev, mc = {"ev_run", "ev_subrun", "ev_gate"}, {"mc_run", "mc_subrun", "mc_nthEvtInFile"}
    assert ev | mc <= own
    return {"data": {"MasterAnaDev": set(columns["data"]["MasterAnaDev"]) | own - mc, "Meta": {"POT_Used"}},
            "mc": {"MasterAnaDev": set(columns["mc"]["MasterAnaDev"]) | own - ev, "Truth": set(columns["mc"]["Truth"]) | mc, "Meta": {"POT_Used"}}}


@unittest.skipUnless(UPROOT, "no uproot")
class Read(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(dir="/dev/shm")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        self.w = self.d / "stepa-t2"
        self.pkg = Path(f"{self.w}-code/docs/orchestration/state/measurement-paper/5d-community-20261024/new-event-files-20270101/step-a")
        self.pkg.mkdir(parents=True)
        (self.w / "evlogs").mkdir(parents=True)
        for n in ("columns.json", "StepATables.h"):
            shutil.copy(STEPA / n, self.pkg)
        self.log = self.w / "evlogs/old-1L.log"
        self.log.write_text("Opening 4711 files\nCan't find branch ev_gate. Bailing\nCan't find branch ev_gate. Bailing\nCan't find branch 4711\n4711 events, Can't find branch x y\n")
        self.want = wanted()
        self.files = {}

    def file(self, name, sample="data", rows=3, without=(), other=None, no_tree=None):
        trees = {t: [rows, {c: (other or {}).get(f"{t}/{c}", "f8") for c in sorted(cs) if f"{t}/{c}" not in without}] for t, cs in self.want[sample].items() if t != no_tree}
        self.files[name] = (sample, trees)

    def run_it(self, *args, change=None):
        made = {n: CACHE / (hashlib.sha256(json.dumps(t).encode()).hexdigest() + ".root") for n, (_, t) in self.files.items()}
        makers = []
        for p in {p for p in made.values() if not p.exists()}:            # one file takes seconds, so each kind is made once, all at the same time
            trees = next(t for n, (_, t) in self.files.items() if made[n] == p)
            job = self.d / f"{p.stem}.json"
            job.write_text(json.dumps([[str(job.with_suffix(".root")), trees]]))
            makers.append((job, p, subprocess.Popen([PY, "-I", "-c", MAKE, str(job)])))
        for job, p, m in makers:
            self.assertEqual(m.wait(100), 0)
            shutil.move(job.with_suffix(".root"), p)
        for n, p in made.items():
            shutil.copy(p, self.d / f"{n}.root")
        rows = [f"{n}\told\t{s}\t1A\t7\t0\t{self.d}/{n}.root\tA\n" for n, (s, _) in self.files.items()] + ["x\tnew\tdata\t1A\t7\t5\t/pnfs/x.root\tA\n"]
        (self.pkg / "files.tsv").write_text("".join(rows))
        if change:
            change()
        t = (PKG / "read_remote.sh").read_text()
        t = re.sub(r"(?m)^P=.*$", f"P={self.d}", t, count=1)
        t = re.sub(r"(?m)^PY=.*$", f"PY={PY}", t, count=1)
        self.assertEqual(t.count(sha(STEPA / "files.tsv")), 1)
        t = t.replace(sha(STEPA / "files.tsv"), hashlib.sha256("".join(rows).encode()).hexdigest())
        t = t.replace(*getattr(self, "swap", ("", "")), 1) if hasattr(self, "swap") else t
        return subprocess.run(["bash", "-s", *(args or ("read",))], input=t, capture_output=True, text=True, timeout=100)

    def test_the_pins_are_the_package(self):
        t = (PKG / "read_remote.sh").read_text()
        for n in ("files.tsv", "columns.json", "StepATables.h"):
            self.assertIn(f"'{n}': '{sha(STEPA / n)}'", t)

    def test_kinds_are_named_and_counted(self):
        for n in "abc":
            self.file(n)
        self.file("empty", rows=0, without=("MasterAnaDev/ev_gate", "MasterAnaDev/ev_run"))
        self.file("other", other={"MasterAnaDev/n_slices": "i4"})
        self.file("bare", no_tree="Meta")
        self.file("m", "mc")
        self.file("n", "mc", without=("Truth/mc_run",))
        self.file("o", "mc")
        before = {}
        r = self.run_it(change=lambda: before.update({n: os.stat(self.d / f"{n}.root") for n in self.files}))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = r.stdout.splitlines()
        self.assertEqual(out[1:5], ["== THE LOG'S LINE", "Can't find branch ev_gate. Bailing", f"== data: 6 files, {sum(map(len, self.want['data'].values()))} columns asked for, 4 kinds of header",
                                    "   usual names and types the same as in the new files: no; all of them:"])
        self.assertIn("     MasterAnaDev/ev_gate: TLeafD ev_gate", out)
        self.assertIn(f"== mc: 3 files, {sum(map(len, self.want['mc'].values()))} columns asked for, 2 kinds of header", out)
        k = {x.split("e.g. ")[1].split(":")[0]: i for i, x in enumerate(out) if x.startswith("KIND ")}
        self.assertEqual(out[k["a"]], "KIND 3 files, e.g. a: MasterAnaDev rows, Meta rows; 0 columns are not the usual ones")
        self.assertEqual(out[k["empty"]:k["empty"] + 3], ["KIND 1 files, e.g. empty: MasterAnaDev no rows, Meta no rows; 2 columns are not the usual ones",
                                                         "     MasterAnaDev/ev_gate: missing, usual: TLeafD ev_gate", "     MasterAnaDev/ev_run: missing, usual: TLeafD ev_run"])
        self.assertEqual(out[k["other"] + 1], "     MasterAnaDev/n_slices: TLeafI n_slices, usual: TLeafD n_slices")
        self.assertEqual(out[k["bare"]:k["bare"] + 2], ["KIND 1 files, e.g. bare: MasterAnaDev rows, Meta no tree; 1 columns are not the usual ones", "     Meta/POT_Used: missing, usual: TLeafD POT_Used"])
        self.assertEqual(out[k["n"] + 1], "     Truth/mc_run: missing, usual: TLeafD mc_run")
        self.assertEqual(out[-3:-1], ["== NOT READABLE: 0", "== END, 9 files asked for"])
        self.assertNotIn("4711", r.stdout)
        for n, s in before.items():
            self.assertEqual(os.stat(self.d / f"{n}.root").st_atime_ns, s.st_atime_ns)

    def test_a_file_that_cannot_be_read_is_named(self):
        for n in "abcd":
            self.file(n)

        def spoil():
            (self.d / "b.root").unlink()
            (self.d / "b.root").symlink_to(self.d / "a.root")
            (self.d / "c.root").unlink()
            (self.d / "d.root").write_bytes(b"no root file")
        r = self.run_it(change=spoil)
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("== NOT READABLE: 3", r.stdout)
        self.assertEqual([n for n in "abcd" if re.search(rf"(?m)^   {n}: \w+$", r.stdout)], ["b", "c", "d"])
        self.assertIn("== data: 1 files", r.stdout)

    def test_it_reads_nothing_if_something_is_not_as_pinned(self):
        self.file("a")
        for what, f in (("columns.json has another sum", lambda: (self.pkg / "columns.json").write_text("{}")),
                        ("usage", ("read", "x")), ("usage", ("x",))):
            r = self.run_it(*(f if isinstance(f, tuple) else ()), change=None if isinstance(f, tuple) else f)
            self.assertEqual((r.returncode, what in r.stdout, "KIND" in r.stdout), (2, True, False), r.stdout)

    def test_the_same_header_as_the_new_files(self):
        self.file("a")
        usual = {f"{t}/{c}": f"TLeafD {c}" for t, cs in self.want["data"].items() for c in cs}
        text = (PKG / "read_remote.sh").read_text()
        new = re.search(r"'data': '([0-9a-f]{64})', 'mc'", text).group(1)
        self.swap = (new, hashlib.sha256(json.dumps(usual, sort_keys=True).encode()).hexdigest())
        r = self.run_it()
        self.assertIn("   usual names and types the same as in the new files: yes\nKIND".replace("yes\nKIND", "yes"), r.stdout)
        self.assertNotIn("all of them", r.stdout)

    def test_the_table_codes_own_columns_are_asked_for_by_themselves(self):
        """Today the measured list has them all. With a list that lacks them, the columns asked for have to stay the same."""
        self.file("a")
        self.file("m", "mc")
        d = json.loads((self.pkg / "columns.json").read_text())
        for s, tree, c in (("data", "MasterAnaDev", "ev_run"), ("data", "MasterAnaDev", "n_slices"), ("mc", "MasterAnaDev", "n_slices"), ("mc", "MasterAnaDev", "mc_run"), ("mc", "Truth", "mc_run")):
            d[s][tree].remove(c)
        text = json.dumps(d)
        self.swap = (sha(STEPA / "columns.json"), hashlib.sha256(text.encode()).hexdigest())
        r = self.run_it(change=lambda: (self.pkg / "columns.json").write_text(text))
        self.assertEqual(r.returncode, 0, r.stdout)
        for s, n in (("data", 1), ("mc", 1)):
            self.assertIn(f"== {s}: {n} files, {sum(map(len, self.want[s].values()))} columns asked for, 1 kinds of header", r.stdout)
        self.assertEqual(r.stdout.count(" MasterAnaDev/n_slices: TLeafD"), 2)
        self.assertEqual(r.stdout.count(" Truth/mc_run: TLeafD"), 1)

    def test_no_log(self):
        self.file("a")
        self.log.unlink()
        r = self.run_it()
        self.assertEqual((r.returncode, r.stdout.splitlines()[2]), (0, "no log"))


class Launcher(unittest.TestCase):
    NAME = "connect_heads.sh"

    def test_it_is_what_the_generator_makes(self):
        t = (PKG / self.NAME).read_text()
        self.assertEqual(t, MK.make())
        self.assertEqual([no for no in ("submit", "fetch", "$SL", "SL_SHA") if no in t], [])

    def setUp(self):
        self.d = Path(fts.mkdtemp("heads-")).resolve()
        self.addCleanup(shutil.rmtree, self.d)
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        (self.d / "bin").mkdir(exist_ok=True)
        shutil.copy(PKG / "read_remote.sh", self.pkg)
        src = (PKG / self.NAME).read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock", CERT=f"{self.d}/cert.pub",
                         OUTROOT=f"{self.d}/out", CAFF='""', SNAPROOT=f"{self.d}/priv/snap", STOPFILE=f"{self.d}/NERSC-STOP").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda _: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / self.NAME).write_text(src[:b0] + blk + src[b1:])
        self.sha = sha(self.pkg / self.NAME)
        (self.d / "priv").mkdir(mode=0o700)
        (self.d / "window.lock").write_text(f"token={TOKEN}\n")
        for n, body in (("pmset", "echo \"Now drawing from 'AC Power'\""),
                        ("ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || '
                                       'TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"'),
                        ("ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; echo remote; echo log >&2; exit ${{T_RC:-0}}')):
            (self.d / "bin" / n).write_text("#!/bin/bash\n" + body + "\n")
            (self.d / "bin" / n).chmod(0o755)

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.pkg / self.NAME), *args], capture_output=True, text=True, timeout=60,
                              stdin=subprocess.DEVNULL, env={**os.environ, "PATH": f"{self.d}/bin:{os.environ['PATH']}", **env})

    def test_the_gates(self):
        cases = [(3, "0" * 64, TOKEN, "read"), (2, self.sha, "nope", "read"), (3, self.sha, "ACK-COV2D-T2", "read"), (0, self.sha, TOKEN, "read", "--check-only"),
                 *((2, self.sha, TOKEN, *b) for b in ((), ("submit",), ("fetch",), ("read", "x"), ("read", "--check-only", "x")))]
        for rc, *args in cases:
            with self.subTest(args):
                r = self.go(*args)
                self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, TOKEN, "read", T_CERT="1000").returncode, 4)
        (self.d / "NERSC-STOP").symlink_to("nowhere")
        r = self.go(self.sha, TOKEN, "read")
        self.assertEqual((r.returncode, "NERSC-STOP exists" in r.stdout), (3, True))
        (self.d / "NERSC-STOP").unlink()
        (self.pkg / "read_remote.sh").write_text("changed\n")
        self.assertEqual(self.go(self.sha, TOKEN, "read").returncode, 3)
        self.assertFalse((self.d / "ssh.log").exists(), "it connected")

    def test_it_sends_its_script_once(self):
        r = self.go(self.sha, TOKEN, "read", T_RC="3")
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        log = (self.d / "ssh.log").read_text().splitlines()
        self.assertEqual((len(log), log[0].endswith("exec timeout -k 10 900 nice -n 19 bash -s read")), (1, True))
        self.assertEqual((self.d / "stdin").read_bytes(), (PKG / "read_remote.sh").read_bytes())
        out, = (self.d / "out").glob("read-*")
        self.assertEqual(((out / "s.out").read_text(), (out / "s.err").read_text(), (out / "s-rc.txt").read_text()), ("remote\n", "log\n", "3\n"))


if __name__ == "__main__":
    unittest.main()
