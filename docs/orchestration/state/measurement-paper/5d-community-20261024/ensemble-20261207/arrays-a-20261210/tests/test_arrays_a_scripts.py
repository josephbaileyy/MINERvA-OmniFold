#!/usr/bin/env python3
"""Tests of the §7 (A) array package's shell side (local; no NERSC): the job script, the login, the launcher, the
fetch, the pins and the whole-file diff against ll5d-launch. Run: python3 -B tests/test_arrays_a_scripts.py [-v]

Ported from ll5d-launch-20261209/test_ll5d_scripts.py onto ibu-chi's scripts at 6decb706 (scripts-vs-ll5d.diff is the
whole difference). Each script runs under bash with fake Slurm, git, iris, lfs, ssh and interpreters; a test asserts
the exit code, the calls the fakes record, the files written and the STOP that fired (a STOP's text names its gate).
Added beyond the port: the login's real debug sbatch line passes the driver's smoke_submit_line_ok (the two halves of
the smoke's binding agree), and the cancel names reach no other lane's job name in the repository.
"""
import contextlib
import hashlib
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import unittest
import unittest.mock
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parent.parent
REPO = PKG_DIR.parents[6]
import importlib.util  # noqa: E402
import unittest.mock  # noqa: E402,F401  (JobScript patches the environment through it)
_fts = importlib.util.spec_from_file_location("fleet_test_support", REPO / "docs/orchestration/fleet-power/fleet_test_support.py")
fts = importlib.util.module_from_spec(_fts)
_fts.loader.exec_module(fts)   # the fleet VM: a private temp base and a checkout with fleet-hosts.txt (Linux only)
sys.path.insert(0, str(PKG_DIR))
import fill_arrays_a_pins as fill  # noqa: E402
import run_arrays_a as ra  # noqa: E402
import make_arrays_a_tables as mt  # noqa: E402  (the rebind classes' producers)

PKG = PKG_DIR.relative_to(REPO).as_posix()
LL5D = PKG_DIR.parent / "ll5d-launch-20261209"
M = "c" * 40
CLS = "universes"
TN = f"arrays-a-{CLS}.json"
PRODUCER = json.loads((PKG_DIR / "tables" / TN).read_text())["producer_commit"]
SETA_PRODUCER = json.loads((PKG_DIR / "tables" / "arrays-a-setA.json").read_text())["producer_commit"]
TS_RE = r"[0-9]{8}T[0-9]{6}Z"
_PLAN = json.loads((PKG_DIR / "plan.json").read_text())
#: committed files the clone at M carries beyond the BOUND block that the login's debug_plan reads (basis, pilot verdict)
#: what the login's debug_plan reads from the clone besides the BOUND files: the gate and every class's basis (cresp139's
#: is U-B's lane 5 steps.json; read-cresp139-1 MAJOR 3)
PLAN_READS = sorted({_PLAN["gates"]["pilot_pass"]["path"], *(c["basis"]["path"] for c in _PLAN["classes"].values())})
NAMES = ("ensarra_first_uni", "ensarra_main_uni", "ensarra_rep_uni")


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


def sums() -> dict:
    return {l.split()[1]: l.split()[0] for l in (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines() if l.strip()}


def bound_rows() -> dict:
    text = (PKG_DIR / "login_arrays_a.sh").read_text()
    return dict(reversed(l.split("  ", 1)) for l in
                text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines())


# --------------------------------------------------------------------------------------------------- the pins

class Pins(unittest.TestCase):
    def test_fill_check_is_clean(self):
        r = subprocess.run([sys.executable, "-B", str(PKG_DIR / "fill_arrays_a_pins.py"), "--check"],
                           capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_a_pending_class_is_unbound_until_its_table_lands(self):
        """setA139 (the director, 2026-12-15: no table before the setA fix validation's PASS is fetched): the pins and
        the driver name the same PENDING set; its table is not bound, so the login stops at "copy the class table"; and
        a PENDING class whose table exists refuses the fill, so it cannot stay unbound once its table lands."""
        self.assertEqual(fill.PENDING, ra.PENDING_TABLES)
        self.assertEqual(set(fill.PENDING) - set(fill.CLASSES), set())
        bound = fill.bound_files()
        for c in fill.CLASSES:
            with self.subTest(cls=c):
                self.assertEqual(f"{PKG}/tables/arrays-a-{c}.json" in bound, c not in fill.PENDING)
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d) / PKG / "tables"
            fake.mkdir(parents=True)
            (fake / "arrays-a-setA139.json").write_text("{}\n")
            # setA139 LANDED (2026-12-22): the rule is tested on it put back
            with unittest.mock.patch.object(fill, "REPO", Path(d)), \
                    unittest.mock.patch.object(fill, "PENDING", ("setA139",)), \
                    contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(fill.main(["--check"]), 1)
            self.assertIn("still PENDING but its table exists", out.getvalue())

    def test_both_validation_classes_survive_the_union_and_are_bound(self):
        """The director (2026-12-13, #2153 after #2154): cresp135 and setA were added on two branches; after the merge
        both must be driver classes, both must be in the pin filler's CLASSES (the same set as the driver's), and both
        committed tables must be bound, each at its tables/SHA256SUMS digest."""
        for cls in ("cresp135", "setA"):
            self.assertIn(cls, ra.CLASSES)
        self.assertEqual(set(fill.CLASSES), set(ra.CLASSES))
        self.assertEqual(len(fill.CLASSES), len(set(fill.CLASSES)))
        rows = bound_rows()
        sums = {ln.split()[1]: ln.split()[0]
                for ln in (PKG_DIR / "tables" / "SHA256SUMS").read_text().splitlines() if ln.strip()}
        for cls in ("cresp135", "setA"):
            name = f"arrays-a-{cls}.json"
            self.assertEqual(rows.get(f"{PKG}/tables/{name}"), sha((PKG_DIR / "tables" / name).read_bytes()), cls)
            self.assertEqual(sums.get(name), rows[f"{PKG}/tables/{name}"], cls)

    def test_the_bound_block_is_the_files_and_covers_the_job(self):
        rows = bound_rows()
        for rel in (f"{PKG}/sbatch_arrays_a.sh", f"{PKG}/run_arrays_a.py", f"{PKG}/cap_arrays_a.py",
                    f"{PKG}/make_arrays_a_tables.py", f"{PKG}/plan.json", f"{PKG}/tables/SHA256SUMS", f"{PKG}/tables/{TN}",
                    ra.PILOT_REL, "nd-unfolding/ensemble/ensemble_data.py", "nd-unfolding/ensemble/ensemble_common.py",
                    "setup_salloc_env.sh"):
            self.assertIn(rel, rows)
        for rel, digest in rows.items():
            self.assertEqual(sha((REPO / rel).read_bytes()), digest, rel)
        # every file the driver hashes as its code (code_files) is bound, so the smoke and the submit run the same
        # code; NIT sent to ibu-chi (6decb706): code_files() also hashes nd-unfolding/ensemble/test_*.py, which the
        # BOUND block leaves out (harmless: the smoke and the submit read the same clone at M)
        self.assertEqual(sorted(f for f in set(ra.code_files(REPO)) - set(rows)
                                if not Path(f).name.startswith("test_")), [])

    def test_no_bound_package_file_or_the_login_trips_the_launchers_tape_scan(self):
        """FINDING F6 BLOCKER (9e168906): the launcher greps every bound package file and the login with its TAPE_RE
        and refuses on a hit, so a message reading "... root's .tape (the ...)" in the driver stops every launch.
        The launcher's own regex, run by grep -E as it runs it."""
        c = (PKG_DIR / "connect_arrays_a.sh").read_text()
        tape_re = re.search(r"^TAPE_RE='([^']*)'$", c, flags=re.M)[1]
        files = [rel for rel in bound_rows() if "/ensemble-20261207/arrays-a-20261210/" in rel]
        self.assertGreater(len(files), 5)
        hits = {}
        for rel in [*files, f"{PKG}/login_arrays_a.sh"]:
            r = subprocess.run(["grep", "-nE", tape_re, str(REPO / rel)], capture_output=True, text=True,
                               stdin=subprocess.DEVNULL)
            self.assertIn(r.returncode, (0, 1), rel)
            if r.returncode == 0:
                hits[rel] = r.stdout[:300]
        self.assertEqual(hits, {})

    def test_the_fill_refuses_a_tape_line_in_a_bound_file_or_the_login(self):
        """3b0b01a1 (ibu-chi's ask after F6): fill AND --check run the launcher's TAPE_RE over every bound package file
        and the login, and exit 1 before writing on a hit. Run on a COPY of the bound package files."""
        with tempfile.TemporaryDirectory() as d:
            copy = Path(d)
            files = fill.bound_files()                       # every bound file: bound_files() re-checks them all
            for f in files:
                (copy / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(REPO / f, copy / f)
            login = (PKG_DIR / "login_arrays_a.sh").read_text()
            real = fill.REPO
            try:
                fill.REPO = copy
                self.assertEqual(fill.tape_hits(login), [])
                drv = copy / PKG / "run_arrays_a.py"
                drv.write_text(drv.read_text() + "# names the staged root's .tape (the blinding rule)\n")
                hits = fill.tape_hits(login)
                self.assertEqual(len(hits), 1, hits)
                self.assertTrue(hits[0].startswith(f"{PKG}/run_arrays_a.py:"), hits)
                drv.write_text((REPO / PKG / "run_arrays_a.py").read_text())
                self.assertEqual(len(fill.tape_hits(login + 'x="/a/.tape/b"\n')), 1)
            finally:
                fill.REPO = real
        before = {p: p.read_bytes() for p in PKG_DIR.glob("*.sh")}
        real_hits = fill.tape_hits
        try:
            fill.tape_hits = lambda text: [f"{PKG}/run_arrays_a.py:1: a hit"]
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(fill.main(["--check"]), 1)
        finally:
            fill.tape_hits = real_hits
        self.assertEqual({p: p.read_bytes() for p in PKG_DIR.glob("*.sh")}, before)   # nothing written

    def test_the_fills_tape_rule_is_the_launchers(self):
        """The fill's Python TAPE_RE and the launcher's ERE (grep -E, as the launcher runs it) agree line by line."""
        tape_re = re.search(r"^TAPE_RE='([^']*)'$", (PKG_DIR / "connect_arrays_a.sh").read_text(), flags=re.M)[1]
        lines = ["root's .tape (the rule)", "``.tape``", "/x/.tape/y", '".tape"', "a=.tape", "a.tape b", ".tape",
                 "x .tape", ".tapes", "the tape", "\t.tape\t", "(.tape/", "foo/.tape", "'.tape'"]
        for line in lines:
            with self.subTest(line=line):
                r = subprocess.run(["grep", "-qE", tape_re], input=line + "\n", text=True, capture_output=True)
                self.assertIn(r.returncode, (0, 1))
                self.assertEqual(r.returncode == 0, bool(fill.TAPE_RE.search(line)), line)

    def test_the_launcher_pins_the_login_and_the_fetch(self):
        c = (PKG_DIR / "connect_arrays_a.sh").read_text()
        self.assertIn(f"SL_SHA={sha((PKG_DIR / 'login_arrays_a.sh').read_bytes())}\n", c)
        self.assertIn(f"SF_SHA={sha((PKG_DIR / 'fetch_arrays_a.sh').read_bytes())}\n", c)

    def test_the_login_names_the_tables_producer(self):
        text = (PKG_DIR / "login_arrays_a.sh").read_text()
        self.assertEqual(re.findall(r"^PRODUCER=([0-9a-f]{40}) ", text, flags=re.M), [PRODUCER])

    def test_the_login_names_the_seeds_tables_producer(self):
        """the seeds run at the KI-113 fix's merge (their table's producer_commit), every other class at PRODUCER"""
        text = (PKG_DIR / "login_arrays_a.sh").read_text()
        seeds = json.loads((PKG_DIR / "tables" / "arrays-a-seeds.json").read_text())["producer_commit"]
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = seeds \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [seeds])
        self.assertNotEqual(seeds, PRODUCER)
        for cls in ("universes", "universes139"):
            self.assertEqual(json.loads((PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_text())["producer_commit"],
                             PRODUCER)
        # cresp135 runs at the producer its C_resp reference's code set hashes to (its table's producer_commit)
        cresp = json.loads((PKG_DIR / "tables" / "arrays-a-cresp135.json").read_text())["producer_commit"]
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = cresp135 \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [cresp])
        self.assertNotIn(cresp, (PRODUCER, seeds))
        c139 = json.loads((PKG_DIR / "tables" / "arrays-a-cresp139.json").read_text())["producer_commit"]
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = cresp139 \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [c139])
        self.assertEqual(c139, cresp)                       # the director, 2026-12-14: cresp135's producer
        # the rebind classes: laterals139 at section 8 run 3's deploy (cresp135's producer), periods139 at the 5B deploy
        # (make_arrays_a_tables.py LAT139_PRODUCER / PER139_PRODUCER; their tables are PENDING)
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = laterals139 \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [mt.LAT139_PRODUCER])
        self.assertEqual(mt.LAT139_PRODUCER, cresp)
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = periods139 \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [mt.PER139_PRODUCER])
        # the run periods' fix validation and its replicas rerun at the seeds' producer too (their tables' producer_commit)
        self.assertEqual(re.findall(r'^if \[\[ "\$CLS" =~ \^periods\(fix\|139r\)\$ \]\]; then PRODUCER=([0-9a-f]{40}); fi$', text,
                                    flags=re.M), [seeds])
        self.assertEqual(json.loads((PKG_DIR / "tables" / "arrays-a-periodsfix.json").read_text())["producer_commit"], seeds)
        # seeds139 at the seeds' producer (C-SAMECODE binds seeds135's executed set; DIR-RULING-SEEDS135-RUN-1218)
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = seeds139 \]; then PRODUCER=([0-9a-f]{40}); fi$', text, flags=re.M),
                         [seeds])
        # set A's batches at setA139's producer, through its tag
        self.assertEqual(re.findall(r'^if \[\[ "\$CLS" =~ \^setA139b\[234\]\$ \]\]; then PRODUCER=([0-9a-f]{40}); PTAG=([a-z0-9-]+); fi$',
                                    text, flags=re.M), [(SETA_PRODUCER, "producer-abdc88c5-ki113")])
        # default, seeds, cresp135, setA, cresp139, setA139, its batches, laterals139, periods139, periods' fix, seeds139
        self.assertEqual(len(re.findall(r"PRODUCER=", text)), 11)

    def test_the_login_names_the_setA_tables_producer_and_its_tag(self):
        """setA (LANE 2) runs at P'', its table's producer_commit, which only the protected tag reaches: the login names
        both, and producer_ki113.py builds exactly that commit (the diff proof is its own check)"""
        text = (PKG_DIR / "login_arrays_a.sh").read_text()
        setA = json.loads((PKG_DIR / "tables" / "arrays-a-setA.json").read_text())["producer_commit"]
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = setA \]; then PRODUCER=([0-9a-f]{40}); PTAG=([a-z0-9-]+); fi$',
                                    text, flags=re.M), [(setA, "producer-abdc88c5-ki113")])
        self.assertIn('[ "$tc" = "$PRODUCER" ] || stop "tag $PTAG is $tc, not $PRODUCER"', text)
        # P'' is built from git objects: in the mutant runner's copy (a fresh index, no history) from the REAL
        # repository it names in ARRAYSA_TABLES_REPO, as test_make_arrays_a_tables does
        real = Path(os.environ.get("ARRAYSA_TABLES_REPO") or REPO)
        built = subprocess.run([sys.executable, "-B", str(real / PKG_DIR.parent.relative_to(REPO) / "fixval-20261212"
                                                          / "producer_ki113.py"), "build"],
                               capture_output=True, text=True, stdin=subprocess.DEVNULL)
        self.assertEqual((built.returncode, built.stdout.strip()), (0, setA))

    def test_the_diff_against_ll5d_is_the_committed_one(self):
        """scripts-vs-ll5d.diff (README "Regenerating") is regenerated here, whole files, and must be byte-equal."""
        out = b""
        for a, b in (("connect_ll5d.sh", "connect_arrays_a.sh"), ("ll5d_login.sh", "login_arrays_a.sh"),
                     ("ll5d_fetch.sh", "fetch_arrays_a.sh"), ("sbatch_ll5d.sh", "sbatch_arrays_a.sh"),
                     ("check_packing.py", "check_packing_arrays_a.py")):
            r = subprocess.run(["diff", "-u", "--label", f"ll5d-launch-20261209/{a}", "--label",
                                f"arrays-a-20261210/{b}", f"ll5d-launch-20261209/{a}", f"arrays-a-20261210/{b}"],
                               cwd=PKG_DIR.parent, capture_output=True, stdin=subprocess.DEVNULL)
            self.assertEqual(r.returncode, 1, a)                 # 1 = they differ; 2 = trouble
            out += r.stdout
        self.assertEqual(out, (PKG_DIR / "scripts-vs-ll5d.diff").read_bytes())


# ------------------------------------------------------------------------------------------------ the job script

class JobScript(unittest.TestCase):
    """sbatch_arrays_a.sh with a fake deploy, git, scontrol and analysis python."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="arraysa-job-")).resolve()
        self.log = self.d / "calls.log"
        self.prod_pw = self.make_pw(f"ensemble-arraysa-{CLS}-20261210T120000Z")
        self.dbg_pw = self.make_pw(f"ensemble-debug-arraysa-{CLS}-20261210T120000Z", marker=True)
        src = (PKG_DIR / "sbatch_arrays_a.sh").read_text()
        old = "PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3 "
        self.assertEqual(src.count(old), 1)
        self.job = self.d / "sbatch_arrays_a.sh"
        self.job.write_text(src.replace(old, f"PY={self.d}/bin/python3 ", 1))
        fake_bin(self.d, "git", f'''echo "git $*" >> {self.log}
case "$3" in rev-parse) if [[ $2 == */wrapper ]]; then echo {M}; else basename "$2" | sed s/producer-//; fi ;;
  status) case "$2" in *"/${{T_UNTRACKED:-none}}"*) case "$*" in *" --untracked-files=all") echo "?? nd-unfolding/x.py" ;; esac ;; esac ;; esac''')
        fake_bin(self.d, "scontrol", f'echo "scontrol $*" >> {self.log}; [ "$1" = show ] && echo "JobId=$3 ExcNodeList=nid1"; exit 0')
        fake_bin(self.d, "hostname", "echo nid1")
        fake_bin(self.d, "python3", f'''if [ "$1" = -I ] && [ "$2" = -c ]; then case "$3" in
  *sitecustomize*) echo "hooks-probe" >> {self.log}; [ -n "${{T_HOOKS:-}}" ] && echo "$T_HOOKS"; exit ${{T_HOOKRC:-0}} ;; esac; fi
if [ "$1" = -c ]; then case "$2" in *ROOT*) echo "root-probe" >> {self.log}; exit ${{T_ROOTRC:-0}} ;; esac
  echo "${{T_PYV:-3.11}}"; exit ${{T_PYRC:-0}}; fi
echo "driver $*" >> {self.log}; echo "dry=${{ENS_DRY_RUN-unset}}" >> {self.log}
for v in PYTHONPATH PYTHONHOME PYTHONSTARTUP PYTHONUSERBASE PYTHONINSPECT PYTHONEXECUTABLE; do echo "drv $v=${{!v-unset}}" >> {self.log}; done
exit ${{T_DRV:-0}}''')

    def make_pw(self, name, marker=False):
        pw = self.d / name
        w = pw / "deploy" / "wrapper"
        (pw / "deploy" / f"producer-{PRODUCER}").mkdir(parents=True)
        w.mkdir(parents=True)
        (pw / "logs").mkdir()
        (w / "MINERvA101" / "opt").mkdir(parents=True)
        (w / "setup_salloc_env.sh").write_text('[ -n "${T_SETUP_DRY:-}" ] && export ENS_DRY_RUN=1\n'
                                               f'echo "setup sees PYTHONPATH=${{PYTHONPATH-unset}}" >> {self.log}\n'
                                               '[ -n "${T_SETUP_PYPATH:-}" ] && export PYTHONPATH=$T_SETUP_PYPATH\n'
                                               '[ -n "${T_SETUP_PYNOEX:-}" ] && PYTHONPATH=$T_SETUP_PYNOEX\n'
                                               '[ -n "${T_SETUP_SHORT:-}" ] && return 0\n'
                                               '[ -n "${T_SETUP_RC:-}" ] && return "$T_SETUP_RC"\n'
                                               f'export CONDA_PREFIX={self.d}\n'
                                               'export MINERVA_PREFIX="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)'
                                               '/MINERvA101/opt"\n')
        (pw / "bound.sha256").write_text(f"{sha((w / 'setup_salloc_env.sh').read_bytes())}  setup_salloc_env.sh\n")
        (pw / "repeat.jobid").write_text("777\n")
        if marker:
            (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        return pw

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, pw, *args, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN"}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", SLURMD_NODENAME="nid1", SLURM_JOB_ID="55")
        e.update(env)
        return subprocess.run(["bash", str(self.job), str(pw), *args], capture_output=True, text=True,
                              env=e, timeout=60, stdin=subprocess.DEVNULL)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def driver_calls(self):
        return [l for l in self.calls().splitlines() if l.startswith("driver")]

    def prod_args(self, which):
        return (M, CLS, which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64)

    def test_refuses_ENS_DRY_RUN_on_every_pass_before_anything_runs(self):
        for v in ("1", "", "0"):
            for pw, args in ((self.dbg_pw, (M, CLS, "debug", "T:" + "1" * 64)),
                             *((self.prod_pw, self.prod_args(p)) for p in ("first", "main", "repeat"))):
                with self.subTest(v=v, which=args[2]):
                    r = self.go(pw, *args, ENS_DRY_RUN=v, SLURM_ARRAY_TASK_ID="0")
                    self.assertEqual(r.returncode, 2)
                    self.assertIn("STOP ENS_DRY_RUN is set in the job's environment", r.stdout)
                    self.assertEqual(self.calls(), "")             # no git, no scontrol, no driver

    def test_refuses_ENS_DRY_RUN_set_by_the_setup_script(self):
        r = self.go(self.dbg_pw, M, CLS, "debug", "T:" + "1" * 64, T_SETUP_DRY="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP ENS_DRY_RUN is set after the environment's setup script", r.stdout)
        self.assertEqual(self.driver_calls(), [])

    def test_the_debug_pass_runs_the_driver_without_plan_or_receipt(self):
        r = self.go(self.dbg_pw, M, CLS, "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        want = (f"driver -I -B {self.dbg_pw}/deploy/wrapper/{PKG}/run_arrays_a.py --pass debug --class {CLS} "
                f"--pw {self.dbg_pw} --wrapper {self.dbg_pw}/deploy/wrapper --producer "
                f"{self.dbg_pw}/deploy/producer-{PRODUCER} --table T:{'1' * 64}")
        self.assertEqual(self.driver_calls(), [want])
        self.assertIn("dry=unset", self.calls())
        # the driver parses that argv (a usage error would be the smoke's first failure)
        a = ra.parse(want.split()[4:])
        self.assertEqual((a.which, a.cls, a.plan, a.debug_receipt), ("debug", CLS, None, None))

    def test_an_untracked_file_in_either_clone_stops_whatever_git_is_configured_to_hide(self):
        """KI 152: status is asked for untracked files, so status.showUntrackedFiles=no cannot hide one"""
        for tree, needle in (("wrapper", "STOP the wrapper is not clean at M"), ("producer-", "is not clean at its commit")):
            with self.subTest(tree):
                self.log.unlink(missing_ok=True)
                r = self.go(self.dbg_pw, M, CLS, "debug", "T:" + "1" * 64, T_UNTRACKED=tree)
                self.assertEqual((r.returncode, self.driver_calls()), (2, []), r.stdout)
                self.assertIn(needle, r.stdout)

    def test_a_production_pass_passes_plan_and_receipt(self):
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(self.prod_pw, *self.prod_args(which), SLURM_ARRAY_TASK_ID="3")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertTrue(drv.endswith(f"--table T:{'1' * 64} --plan P:{'2' * 64} --debug-receipt R:{'3' * 64}"),
                                drv)
                self.assertIn(f"--pass {which} --class {CLS} ", drv)
                self.assertNotIn("--task", drv)                    # the driver reads SLURM_ARRAY_TASK_ID itself
                with unittest.mock.patch.dict(os.environ, {"SLURM_ARRAY_TASK_ID": "3"}):
                    a = ra.parse(drv.split()[4:])
                self.assertEqual(a.task, 3 if which != "first" else None)

    def test_the_seeds_class_runs_every_pass(self):
        dbg = self.make_pw("ensemble-debug-arraysa-seeds-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-seeds-20261210T120000Z")
        r = self.go(dbg, M, "seeds", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class seeds --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "seeds", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="4")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class seeds --pw {prod} ", drv)

    def test_the_setA_class_runs_every_pass(self):
        """LANE 2: the job script admits setA in every pass (its class gate)"""
        dbg = self.make_pw("ensemble-debug-arraysa-setA-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-setA-20261210T120000Z")
        r = self.go(dbg, M, "setA", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class setA --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "setA", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class setA --pw {prod} ", drv)

    def test_the_universes139_class_runs_every_pass(self):
        dbg = self.make_pw("ensemble-debug-arraysa-universes139-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-universes139-20261210T120000Z")
        r = self.go(dbg, M, "universes139", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class universes139 --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "universes139", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="4")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class universes139 --pw {prod} ", drv)

    def test_the_cresp135_class_runs_every_pass(self):
        dbg = self.make_pw("ensemble-debug-arraysa-cresp135-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-cresp135-20261210T120000Z")
        r = self.go(dbg, M, "cresp135", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class cresp135 --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "cresp135", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class cresp135 --pw {prod} ", drv)

    def test_the_cresp139_class_runs_every_pass(self):
        """read-cresp139-1 MAJOR 3: the job script takes cresp139 in every pass"""
        dbg = self.make_pw("ensemble-debug-arraysa-cresp139-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-cresp139-20261210T120000Z")
        r = self.go(dbg, M, "cresp139", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class cresp139 --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "cresp139", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class cresp139 --pw {prod} ", drv)

    def test_the_setA139_class_runs_every_pass(self):
        """setA139 (DIR-RULING-SETA139-SCOPE-20261215 (a)): the job script takes setA139 in every pass"""
        dbg = self.make_pw("ensemble-debug-arraysa-setA139-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-setA139-20261210T120000Z")
        r = self.go(dbg, M, "setA139", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class setA139 --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "setA139", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class setA139 --pw {prod} ", drv)

    def test_the_setA139_batches_run_every_pass(self):
        for cls in ("setA139b2", "setA139b3", "setA139b4"):
            dbg = self.make_pw(f"ensemble-debug-arraysa-{cls}-20261210T120000Z", marker=True)
            prod = self.make_pw(f"ensemble-arraysa-{cls}-20261210T120000Z")
            rest = ("P:" + "2" * 64, "R:" + "3" * 64)
            for which in ("debug", "first", "main", "repeat"):
                with self.subTest(cls=cls, which=which):
                    self.log.unlink(missing_ok=True)
                    pw = dbg if which == "debug" else prod
                    r = self.go(pw, M, cls, which, "T:" + "1" * 64, *(() if which == "debug" else rest),
                                **({} if which == "debug" else {"SLURM_ARRAY_TASK_ID": "0"}))
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    [drv] = self.driver_calls()
                    self.assertIn(f"--pass {which} --class {cls} --pw {pw} ", drv)

    def test_the_seeds139_class_runs_every_pass(self):
        """seeds139 (DIR-RULING-SEEDS135-RUN-1218): the job script takes seeds139 in every pass (read 1 of the seeds139
        package, MINOR 8: SD139-sb-class-dropped had no JobScript case)"""
        dbg = self.make_pw("ensemble-debug-arraysa-seeds139-20261210T120000Z", marker=True)
        prod = self.make_pw("ensemble-arraysa-seeds139-20261210T120000Z")
        r = self.go(dbg, M, "seeds139", "debug", "T:" + "1" * 64)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [drv] = self.driver_calls()
        self.assertIn(f"--pass debug --class seeds139 --pw {dbg} ", drv)
        for which in ("first", "main", "repeat"):
            with self.subTest(which=which):
                self.log.unlink(missing_ok=True)
                r = self.go(prod, M, "seeds139", which, "T:" + "1" * 64, "P:" + "2" * 64, "R:" + "3" * 64,
                            SLURM_ARRAY_TASK_ID="0")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                [drv] = self.driver_calls()
                self.assertIn(f"--pass {which} --class seeds139 --pw {prod} ", drv)

    def test_inherited_python_variables_are_cleared_before_the_setup(self):
        """97cc04d2 (read 1, #9): the six PYTHON* variables never reach the setup or a member from the submitter."""
        names = ("PYTHONPATH", "PYTHONHOME", "PYTHONSTARTUP", "PYTHONUSERBASE", "PYTHONINSPECT", "PYTHONEXECUTABLE")
        r = self.go(self.prod_pw, *self.prod_args("first"), **{n: f"/evil/{n}" for n in names})
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("setup sees PYTHONPATH=unset", self.calls())
        for n in names:
            self.assertIn(f"drv {n}=unset", self.calls())
        self.log.unlink()
        r = self.go(self.prod_pw, *self.prod_args("first"), PYTHONPATH="/evil", T_SETUP_PYPATH="/from/setup")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("drv PYTHONPATH=/from/setup", self.calls())       # what the bound setup sets remains

    def test_empty_pythonpath_elements_are_dropped(self):
        """3b0b01a1 (read 5, #2; read 6): an empty PYTHONPATH element (the working directory) is dropped and logged;
        nothing left unsets it; an unexported value stays unexported."""
        for setup, drv, logged in ((":/a::/b:", "/a:/b", "empty elements dropped -> [/a:/b]"),
                                   ("/a:/b", "/a:/b", None), (":", "unset", "empty elements dropped -> []"),
                                   ("::", "unset", "empty elements dropped -> []")):
            with self.subTest(setup=setup):
                if self.log.exists():
                    self.log.unlink()
                r = self.go(self.prod_pw, *self.prod_args("first"), T_SETUP_PYPATH=setup)
                self.assertEqual(r.returncode, 0, r.stdout[-400:])
                self.assertIn(f"drv PYTHONPATH={drv}", self.calls())
                if logged:
                    self.assertIn(logged, r.stdout)
                else:
                    self.assertNotIn("empty elements dropped", r.stdout)
        self.log.unlink()
        r = self.go(self.prod_pw, *self.prod_args("first"), T_SETUP_PYNOEX=":/c")
        self.assertEqual(r.returncode, 0, r.stdout[-400:])
        self.assertIn("drv PYTHONPATH=unset", self.calls())             # cleaned to /c but never exported
        self.assertIn("empty elements dropped -> [/c]", r.stdout)

    def test_the_driver_rc_is_the_job_rc(self):
        for rc in ("0", "2", "3"):
            with self.subTest(rc=rc):
                self.assertEqual(self.go(self.prod_pw, *self.prod_args("first"), T_DRV=rc).returncode, int(rc))

    def test_the_main_pass_excludes_its_node_from_the_same_repeat_element(self):
        r = self.go(self.prod_pw, *self.prod_args("main"), SLURM_ARRAY_TASK_ID="4")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("scontrol update JobId=777_4 ExcNodeList=nid1", self.calls())
        r = self.go(self.prod_pw, *self.prod_args("main"))          # not an array element
        self.assertEqual(r.returncode, 2)
        (self.prod_pw / "repeat.jobid").unlink()
        self.log.unlink()
        r = self.go(self.prod_pw, *self.prod_args("main"), SLURM_ARRAY_TASK_ID="4")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP no repeat array id", r.stdout)
        self.assertEqual(self.driver_calls(), [])

    def test_refusals(self):
        cases = {
            "M": (self.prod_pw, ("abc", CLS, "first", "T:x", "P:x", "R:x")),
            "class": (self.prod_pw, (M, "spectators", "first", "T:x", "P:x", "R:x")),
            "pass": (self.prod_pw, (M, CLS, "preflight", "T:x", "P:x", "R:x")),
            "debug with a plan": (self.dbg_pw, (M, CLS, "debug", "T:x", "P:x")),
            "production without the receipt": (self.prod_pw, (M, CLS, "first", "T:x", "P:x")),
            "production with one argument more": (self.prod_pw, (*self.prod_args("first"), "X")),
            "debug in a production PW": (self.prod_pw, (M, CLS, "debug", "T:x")),
            "production in a debug PW": (self.dbg_pw, self.prod_args("first")),
        }
        for what, (pw, args) in cases.items():
            with self.subTest(what=what):
                r = self.go(pw, *args)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertEqual(self.driver_calls(), [])
        (self.dbg_pw / "ENS-DEBUG-PW.json").unlink()                # the name alone is not a debug PW
        self.assertEqual(self.go(self.dbg_pw, M, CLS, "debug", "T:x").returncode, 2)
        marked = self.make_pw(f"ensemble-arraysa-{CLS}-20261210T120001Z", marker=True)
        self.assertEqual(self.go(marked, *self.prod_args("first")).returncode, 2)
        linked = self.make_pw(f"ensemble-debug-arraysa-{CLS}-20261210T120002Z")
        (self.d / "m.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (linked / "ENS-DEBUG-PW.json").symlink_to(self.d / "m.json")  # a symlinked marker is not a marker
        self.assertEqual(self.go(linked, M, CLS, "debug", "T:x").returncode, 2)
        self.assertEqual(self.driver_calls(), [])

    def test_the_deploy_gates(self):
        (self.prod_pw / "deploy/wrapper/setup_salloc_env.sh").write_text("changed\n")
        self.assertIn("STOP bound blobs differ", self.go(self.prod_pw, *self.prod_args("first")).stdout)
        (self.dbg_pw / f"deploy/producer-{'e' * 40}").mkdir()
        self.assertIn("not exactly one producer worktree", self.go(self.dbg_pw, M, CLS, "debug", "T:x").stdout)
        pw = self.make_pw(f"ensemble-arraysa-{CLS}-20261210T120003Z")
        for env, why in (({"T_PYV": "3.9"}, "(python 3.9, not 3.11)"), ({"T_ROOTRC": "1"}, "PyROOT does not import")):
            with self.subTest(env=env):
                r = self.go(pw, *self.prod_args("first"), **env)
                self.assertEqual(r.returncode, 2)
                self.assertIn(why, r.stdout)
        self.assertEqual(self.driver_calls(), [])

    def test_a_startup_hook_from_outside_the_environment_stops(self):
        """a799b536 (read 3, #8): any sitecustomize/usercustomize outside sys.prefix, or a user-site .pth import line,
        stops before the driver; so does a hook check that did not run."""
        for env, why in (({"T_HOOKS": "sitecustomize=/home/u/sitecustomize.py"}, "a Python startup hook or user-site .pth outside"),
                         ({"T_HOOKS": "evil.pth: import os"}, "a Python startup hook or user-site .pth outside"),
                         ({"T_HOOKRC": "1"}, "the startup-hook check did not run")):
            with self.subTest(env=env):
                r = self.go(self.prod_pw, *self.prod_args("first"), **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(why, r.stdout)
        self.assertEqual(self.driver_calls(), [])

    def test_the_hook_check_finds_what_it_says(self):
        """The check's own Python, run for real: a sitecustomize on PYTHONPATH outside the prefix is reported, and so
        are a user site's usercustomize and .pth. The interpreter's own installation is the baseline: Debian/Ubuntu's
        /usr/lib/python3.X/sitecustomize.py links to /etc/python3.X/, outside the realpath prefix, so the probe
        reports it (rightly: it runs at every start), while miniconda's reports nothing (D02, 2026-12-14)."""
        src = (PKG_DIR / "sbatch_arrays_a.sh").read_text()
        code = src[src.index("hooks=$(python3 -I -c '") + len("hooks=$(python3 -I -c '"):src.index("') || stop \"the startup-hook check")]
        hook = self.d / "hooks"
        hook.mkdir()
        (hook / "sitecustomize.py").write_text("")
        env = {k: v for k, v in os.environ.items() if not k.startswith("PYTHON")}
        home = self.d / "home"                                   # a user site of our own (HOME is not a PYTHON* var)
        home.mkdir()
        env["HOME"] = str(home)
        run = lambda **e: subprocess.run([sys.executable, "-I", "-c", code], capture_output=True, text=True,
                                         env={**env, **e})
        r = run()
        self.assertEqual(r.returncode, 0, r.stderr)
        base = r.stdout              # the installation's own hooks: at most a sitecustomize, and nothing of this test's
        for line in base.splitlines():
            name, _, where = line.partition("=")
            self.assertEqual(name, "sitecustomize", base)
            self.assertTrue(os.path.isfile(where), base)
            self.assertFalse(os.path.realpath(where).startswith(os.path.realpath(self.d) + os.sep), base)
        # -I drops PYTHONPATH from sys.path: only the probe's own read of it finds the hook (9e168906)
        r = run(PYTHONPATH=str(hook))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, f"sitecustomize={hook / 'sitecustomize.py'}\n")
        us = subprocess.run([sys.executable, "-I", "-c", "import site; print(site.getusersitepackages())"],
                            capture_output=True, text=True, env=env, check=True).stdout.strip()
        self.assertTrue(us.startswith(str(home)), us)
        Path(us).mkdir(parents=True)
        (Path(us) / "usercustomize.py").write_text("")
        (Path(us) / "plain.pth").write_text("/some/dir\n")          # ANY .pth stops now, not only an import line
        r = run()
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout, f"{base}usercustomize={us}/usercustomize.py\nuser-site plain.pth\n")

    def test_the_hook_probe_runs_first(self):
        """9e168906: the startup-hook probe runs before the version and ROOT probes (a hook would run inside them)."""
        r = self.go(self.prod_pw, *self.prod_args("first"))
        self.assertEqual(r.returncode, 0, r.stdout[-400:])
        log = self.log.read_text().splitlines()
        self.assertLess(log.index("hooks-probe"), log.index("root-probe"))

    def test_the_environment_is_the_logins_interpreter_by_running_it(self):
        other = self.d / "other"
        other.mkdir()
        fake_bin(other, "python3", "echo 3.11")
        r = self.go(self.prod_pw, *self.prod_args("first"), PATH=f"{other}/bin:{self.d}/bin:/usr/bin:/bin:/sbin")
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"(python3 is [{other}/bin/python3]", r.stdout)
        for env in ({"T_PYRC": "1"}, {"T_PYV": "Python 3.11.7"}):
            self.assertEqual(self.go(self.prod_pw, *self.prod_args("first"), **env).returncode, 2)
        self.assertEqual(self.driver_calls(), [])

    def test_the_setup_script_must_run_to_its_end(self):
        w = self.prod_pw / "deploy" / "wrapper"
        inherited = dict(MINERVA_PREFIX=f"{w}/MINERvA101/opt", CONDA_PREFIX=str(self.d))
        for what, env in {"stopped early": dict(T_SETUP_SHORT="1"),
                          "stopped early, the values inherited": dict(T_SETUP_SHORT="1", **inherited),
                          "returned 3": dict(T_SETUP_RC="3", **inherited)}.items():
            with self.subTest(what=what):
                r = self.go(self.prod_pw, *self.prod_args("first"), **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("STOP environment did not activate", r.stdout)
        shutil.rmtree(self.prod_pw / "logs")
        (self.prod_pw / "logs").write_text("not a directory\n")
        r = self.go(self.prod_pw, *self.prod_args("first"), **inherited)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertEqual(self.driver_calls(), [])


# ----------------------------------------------------------------------------------------------------- the login

class Login(unittest.TestCase):
    """login_arrays_a.sh with fake git, Slurm, iris, lfs and interpreter; the class table is the committed one."""

    PLAN = json.loads((PKG_DIR / "plan.json").read_text())["classes"][CLS]
    PF = {"preflight": "PASS", "n_tasks": 11, "held_node_h": 19.5, "time_limit": PLAN["time_limit"],
          "repeat_time_limit": PLAN["repeat_time_limit"], "first_time_limit": PLAN["first_time_limit"],
          "array_max_concurrent": 4, "scratch_need_kib": 1000}

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="arraysa-login-")).resolve()
        src = (PKG_DIR / "login_arrays_a.sh").read_text()
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy")):
            self.assertEqual(src.count(old), 1)
            src = src.replace(old, new)
        self.script = self.d / "login.sh"
        self.script.write_text(src)
        (self.d / "ps").mkdir()
        log = self.log = self.d / "calls.log"
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then set -- clone --quiet "${{@: -2:1}}" "${{@: -1}}"; mkdir -p "$4"; (cd {REPO} && tar cf - $(sed -n "s/^[0-9a-f]\\{{64\\}}  //p" "{self.script}") {" ".join(PLAN_READS)}) | (cd "$4" && tar xf -); exit 0; fi
if [ "$1" = --version ]; then echo "${{T_GITV-git version 2.43.0}}"; exit 0; fi
dir=$2; shift 2
case "$1" in
  sparse-checkout) case "$2" in set) cat > "$dir/.cone"; echo "$*" > "$dir/.coneargs" ;; list) cat "$dir/.cone" ;; esac ;;
  config) echo "${{T_IDXSPARSE-false}}" ;;
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) case "$*" in *refs/tags/*) [ -n "${{T_TAG_MISSING:-}}" ] && exit 1; echo "${{T_TAG:-{SETA_PRODUCER}}}"; exit 0 ;; esac
    case "$dir" in */producer-*) [ -n "${{T_PRODHEAD:-}}" ] && {{ echo "$T_PRODHEAD"; exit 0; }} ;; esac
    if [ -f "$dir/.head" ]; then cat "$dir/.head"; else basename "$dir" | sed s/producer-//; fi ;;
  status) case "$dir" in */producer-*) [ -z "${{T_PRODDIRTY:-}}" ] || echo "$T_PRODDIRTY" ;; esac ;;
  worktree) p="${{@: -2:1}}"; mkdir -p "$p"; echo "${{@: -1}}" > "$p/.head" ;;
esac''')
        fake_bin(self.d, "squeue", f'''echo "squeue $*" >> {log}
case "$*" in *" -n "*) [ -n "${{T_RESID:-}}" ] && echo "102 ensarra_main_uni ${{T_RESID_STATE:-PENDING}}"; exit 0 ;; esac
case "$*" in *--start*) echo "1 PENDING Priority 2026-12-11T00:00:00"; exit ${{T_SQS_RC:-0}} ;; esac
env | grep -qE '^(SQUEUE|SACCT|SCANCEL|SCONTROL)_|^SLURM_(CLUSTERS|BITSTR_LEN|TIME_FORMAT)=' && echo "squeue saw a filter" >> {log}
[ -n "${{T_LIVE2:-}}" ] && [ "$(grep -c "^squeue --me" {log})" -ge 2 ] && {{ echo "$T_LIVE2"; exit 0; }}
[ -n "${{T_LIVE:-}}" ] && echo "$T_LIVE"; [ -n "${{T_QUEUED:-}}" ] && echo "1 $T_QUEUED R 1:00 1"; exit ${{T_SQ_RC:-0}}''')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV:-}}" ] && echo "9|cov2d_x|RUNNING"; exit 0')
        fake_bin(self.d, "iris", '[ -n "${T_IRIS+x}" ] && { printf "%b\\n" "$T_IRIS"; exit 0; }\n'
                                'echo "user x y z"; echo "m3246_g x y ${T_USED:-100} ${T_ALLOC:-1000}"')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
id=; case "$*" in *_first_*) id=101;; *_main_*) id=102;; *_rep_*) id=103;; *dbg_*) id=201;; esac
[ -n "${{T_REPFAIL:-}}" ] && [ "$id" = 103 ] && exit 1
name=; q=; tl=; arr=; nn=; why=Priority; dep="(null)"
while [ $# -gt 0 ]; do case "$1" in -J) name=$2; shift ;; -q) q=$2; shift ;; -t) tl=$2; shift ;; -N) nn=$2; shift ;;
  --array=*) arr=${{1#--array=}} ;; --hold) why=JobHeldUser ;; --dependency=*) dep="${{1#--dependency=}}(unfulfilled)" ;;
  esac; shift; done
rec="JobId=$id JobName=$name Account=m3246_g QOS=gpu_$q JobState=PENDING Reason=$why Dependency=$dep NumNodes=$nn TimeLimit=$tl"
[ "${{arr%%[%]*}}" = 0-0 ] && arr="0%${{arr##*%}}"          # Slurm shows a one-element range as its index
[ -n "$arr" ] && rec="$rec ArrayJobId=$id ArrayTaskId=$arr ArrayTaskThrottle=${{arr##*%}}"
echo "$rec" > {self.d}/job.$id
[ "${{T_SLOW:-}}" = "$id" ] && sleep ${{T_SLOWSECS:-30}}
[ "${{T_GARBLE:-}}" = "$id" ] && {{ echo "sbatch: error: Batch job submission failed: Socket timed out"; exit 0; }}
echo $id''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
[ "$1" = release ] && touch {self.d}/released
[ "$1" = show ] && [ -n "${{T_SLOWDIAG:-}}" ] && [ -f {self.d}/released ] && sleep 30
[ "$1" = show ] && [ -f {self.d}/records.$3 ] && {{ cat {self.d}/records.$3; exit 0; }}
if [ "$1" = show ]; then
  rec=$(cat {self.d}/job.$3) || exit 1
  t=${{T_TL:-$(cat {self.d}/tl.$3 2>/dev/null)}}; [ -n "$t" ] && rec=$(sed "s/TimeLimit=[^ ]*/TimeLimit=$t/" <<< "$rec")
  [ -f {self.d}/edit.$3 ] && rec=$(sed -f {self.d}/edit.$3 <<< "$rec")
  echo "$rec"; [ "${{T_SPLIT:-}}" = "$3" ] && echo "$rec"
fi
exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; exit ${{T_SCANCEL_RC:-0}}')
        fake_bin(self.d, "awk", "case \"${T_AWKFAIL:-}:$*\" in 'queue:'*'index(\" \" $0, j)'*|'sacct:'*cov2d*|'cancel:$3 != \"CANCELLED\"'*) "
                                "exit 2 ;; 'quota:'*gsub*|'iris:'*m3246_g*) /usr/bin/awk \"$@\"; exit 2 ;; esac\n"
                                'exec /usr/bin/awk "$@"')
        fake_bin(self.d, "cp", '/bin/cp "$@" || exit $?\n'
                               '[ -n "${T_CPTAMPER:-}" ] && [[ "${@: -1}" == */job/sbatch_arrays_a.sh ]] && echo "# x" >> "${@: -1}"\n'
                               f'[ -n "${{T_TABLETAMPER:-}}" ] && [[ "${{@: -1}}" == */tables/{TN} ]] && echo " " >> "${{@: -1}}"\n'
                               'exit 0')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "fakepy", f'''case "$*" in
  *run_arrays_a.py*) echo "preflight $*" >> {log}; printf '%s\\n' "gates: ok" "$T_PF"; exit ${{T_PREFLIGHT:-0}} ;;
esac
exec {sys.executable} "$@"''')

    def tearDown(self):
        shutil.rmtree(self.d)

    def env(self, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN" and not k.startswith(("SBATCH_", "SLURM_"))}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_PF=json.dumps(self.PF))
        e.update(env)
        return e

    def go(self, *args, **env):
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=self.env(**env),
                              timeout=120, stdin=subprocess.DEVNULL)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def sbatches(self):
        return [l for l in self.calls().splitlines() if l.startswith("sbatch")]

    def clear(self):
        for p in (self.d / "ps").iterdir():
            shutil.rmtree(p)
        if self.log.exists():
            self.log.unlink()

    def pws(self, prefix):
        return sorted(p for p in (self.d / "ps").iterdir() if re.fullmatch(rf"{prefix}{TS_RE}", p.name))

    def receipt(self):
        return f"{self.d}/ps/ensemble-debug-arraysa-{CLS}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"

    def assert_cancelled_by_name(self, names=NAMES):
        for n in names:
            self.assertIn(f"scancel -u josephrb -n {n}\n", self.calls())

    def test_debug_submits_one_job_under_the_debug_qos(self):
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [pw] = self.pws(f"ensemble-debug-arraysa-{CLS}-")
        self.assertTrue(ra.DEBUG_PW.fullmatch(pw.name))
        self.assertTrue(ra.is_debug_pw(pw))                          # the driver's own test of the marker
        [sb] = self.sbatches()
        self.assertIn("-A m3246_g -C gpu --gpus-per-node=4 -N 1 --exclusive --no-requeue -q debug -t 00:30:00 "
                      "-J ensarradbg_uni", sb)
        tsha = sha((PKG_DIR / "tables" / TN).read_bytes())
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {CLS} debug {pw}/tables/{TN}:{tsha}"), sb)
        self.assertEqual((pw / "job/sbatch_arrays_a.sh").read_bytes(), (PKG_DIR / "sbatch_arrays_a.sh").read_bytes())
        self.assertEqual((pw / "tables" / TN).read_bytes(), (PKG_DIR / "tables" / TN).read_bytes())
        self.assertNotIn("preflight", self.calls())
        self.assertIn("squeue -j 201 --start -o %i %T %r %S", self.calls())
        self.assertEqual((pw / "debug.jobid").read_text(), "201\n")
        self.assertEqual((pw / "logs" / "tee.rc").read_text(), "0\n")            # the tee drained (97cc04d2)
        tail = r.stdout.rstrip().splitlines()[-2:]                               # a799b536: published LAST
        self.assertEqual(tail, ["RELAYED tee_rc=0", f"SUBMITTED debug=201 PW={pw} receipt={pw}/debug/debug-run.json"])
        self.assertEqual((pw / "logs/login.log").read_text().rstrip().splitlines()[-1], tail[1])
        # the two halves agree: the driver's sacct gate takes exactly this submit line for this PW, M and table
        d = {"deploy_commit": M, "table": {"sha256": tsha}}
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, d, CLS))
        self.assertFalse(ra.smoke_submit_line_ok(sb, pw, {**d, "deploy_commit": "d" * 40}, CLS))

    def test_submit_runs_the_preflight_then_first_main_and_repeat(self):
        rec = self.receipt()
        r = self.go(M, "submit", CLS, rec)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        [pw] = self.pws(f"ensemble-arraysa-{CLS}-")
        self.assertFalse((pw / "ENS-DEBUG-PW.json").exists())
        calls = self.calls()
        [pf] = [l for l in calls.splitlines() if l.startswith("preflight")]
        psha = sha((PKG_DIR / "plan.json").read_bytes())
        tsha = sha((PKG_DIR / "tables" / TN).read_bytes())
        self.assertIn(f"--pass preflight --class {CLS} --pw {pw} ", pf)
        self.assertIn(f"--table {pw}/tables/{TN}:{tsha} --plan {pw}/deploy/wrapper/{PKG}/plan.json:{psha} "
                      f"--debug-receipt {rec}", pf)
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        p = self.PF
        self.assertIn("--hold", sb[0])
        self.assertIn(f"-q regular -t {p['first_time_limit']} -J ensarra_first_uni", sb[0])
        self.assertIn(f"-q regular -t {p['time_limit']} --array=0-10%4 --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      "-J ensarra_main_uni", sb[1])
        self.assertIn(f"-q regular -t {p['repeat_time_limit']} --array=0-10%4 --dependency=aftercorr:102 "
                      "--kill-on-invalid-dep=yes -J ensarra_rep_uni", sb[2])
        for s, which in zip(sb, ("first", "main", "repeat")):
            self.assertIn(f" {CLS} {which} {pw}/tables/{TN}:{tsha} ", s)
            self.assertTrue(s.endswith(f"plan.json:{psha} {rec}"), s)
        self.assertNotIn("--array", sb[0])
        self.assertLess(calls.index("preflight"), calls.index("sbatch"))
        self.assertLess(calls.index("scontrol release 101"), calls.index("--start"))
        self.assertIn("squeue -j 101,102,103 --start", calls)
        for k, v in (("first", "101"), ("main", "102"), ("repeat", "103")):
            self.assertEqual((pw / f"{k}.jobid").read_text(), v + "\n")

    def test_the_seeds_class_debug_then_submit(self):
        tn = "arrays-a-seeds.json"
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        r = self.go(M, "debug", "seeds")
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws("ensemble-debug-arraysa-seeds-")
        [sb] = self.sbatches()
        self.assertIn("-q debug -t 00:30:00 -J ensarradbg_see", sb)
        # the seeds' producer worktree is the KI-113 fix's merge, the seeds table's producer_commit (not PRODUCER)
        seeds_producer = json.loads((PKG_DIR / "tables" / tn).read_text())["producer_commit"]
        self.assertNotEqual(seeds_producer, PRODUCER)
        self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [seeds_producer])
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} seeds debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertEqual(sorted(p.name for p in (pw / "tables").iterdir()), [tn])         # only the class's table
        self.assertEqual((pw / "tables" / tn).read_bytes(), (PKG_DIR / "tables" / tn).read_bytes())
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, "seeds"))
        self.clear()
        plan = _PLAN["classes"]["seeds"]
        n = -(-ra.CLASSES["seeds"]["n_members"] // plan["members_per_task"])
        pf = {**self.PF, "n_tasks": n, "held_node_h": 9.0, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-seeds-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", "seeds", rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws("ensemble-arraysa-seeds-")
        [pfl] = [l for l in self.calls().splitlines() if l.startswith("preflight")]
        self.assertIn(f"--pass preflight --class seeds --pw {pw} ", pfl)
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        self.assertIn(f"-t {plan['first_time_limit']} -J ensarra_first_see", sb[0])
        self.assertIn(f"-t {plan['time_limit']} --array=0-4%5 --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      "-J ensarra_main_see", sb[1])
        self.assertIn(f"-t {plan['repeat_time_limit']} --array=0-4%5 --dependency=aftercorr:102 "
                      "--kill-on-invalid-dep=yes -J ensarra_rep_see", sb[2])
        for s in sb:
            self.assertIn(f" seeds ", s)
            self.assertIn(f" {pw}/tables/{tn}:{tsha} ", s)
        # a universes receipt is not a seeds receipt
        self.clear()
        r = self.go(M, "submit", "seeds", rec.replace("arraysa-seeds", "arraysa-universes"), T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 2, r.stdout[-400:])
        self.assertEqual(self.sbatches(), [])

    def test_the_setA_class_debug_then_submit(self):
        """LANE 2: setA deploys its producer P'' only through the protected tag (the clone's tag must be P''), then
        submits ONE task with the _set job names; a moved or missing tag stops before any sbatch"""
        cls, tag, tn = "setA", "set", "arrays-a-setA.json"
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        calls = self.calls().splitlines()
        self.assertTrue(any("rev-parse --verify --quiet refs/tags/producer-abdc88c5-ki113^{commit}" in l for l in calls))
        self.assertEqual([l.split()[-1] for l in calls if " worktree add " in l], [SETA_PRODUCER])
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn(f"-q debug -t 00:30:00 -J ensarradbg_{tag}", sb)
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertEqual(sorted(p.name for p in (pw / "tables").iterdir()), [tn])
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))
        for env, want in (({"T_TAG": "e" * 40}, f"tag producer-abdc88c5-ki113 is {'e' * 40}, not {SETA_PRODUCER}"),
                          ({"T_TAG_MISSING": "1"}, "the clone has no tag producer-abdc88c5-ki113")):
            with self.subTest(env=env):
                self.clear()
                r = self.go(M, "debug", cls, **env)
                self.assertEqual(r.returncode, 2, r.stdout[-600:])
                self.assertIn(want, r.stdout)
                self.assertEqual(self.sbatches(), [])
                self.assertFalse([l for l in self.calls().splitlines() if " worktree add " in l])
        self.clear()
        plan = _PLAN["classes"][cls]
        self.assertEqual(ra.CLASSES[cls]["n_members"], 1)
        pf = {**self.PF, "n_tasks": 1, "held_node_h": 1.25, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-{cls}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-arraysa-{cls}-")
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        self.assertIn(f"-t {plan['first_time_limit']} -J ensarra_first_{tag}", sb[0])
        self.assertIn(f"-J ensarra_main_{tag}", sb[1])
        self.assertIn(f"-J ensarra_rep_{tag}", sb[2])
        for s_ in sb:
            self.assertIn(f" {cls} ", s_)
            self.assertIn(f" {pw}/tables/{tn}:{tsha} ", s_)

    def test_the_universes139_class_debug_then_submit(self):
        """ibu-chi 043728639b (universes139, job tag u39): the login's debug and submit forms for the DEF 139 class"""
        cls, tag, tn = "universes139", "u39", "arrays-a-universes139.json"
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn(f"-q debug -t 00:30:00 -J ensarradbg_{tag}", sb)
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertEqual((pw / "tables" / tn).read_bytes(), (PKG_DIR / "tables" / tn).read_bytes())
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))
        self.clear()
        plan = _PLAN["classes"][cls]
        n = -(-ra.CLASSES[cls]["n_members"] // plan["members_per_task"])
        held = 0.75 + n * 1.25 + n * 0.5                     # the plan note's held node-h (first + mains + repeats)
        pf = {**self.PF, "n_tasks": n, "held_node_h": held, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-{cls}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-arraysa-{cls}-")
        [pfl] = [l for l in self.calls().splitlines() if l.startswith("preflight")]
        self.assertIn(f"--pass preflight --class {cls} --pw {pw} ", pfl)
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        arr = f"--array=0-{n - 1}%{plan['array_max_concurrent']}"
        self.assertIn(f"-t {plan['first_time_limit']} -J ensarra_first_{tag}", sb[0])
        self.assertIn(f"-t {plan['time_limit']} {arr} --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      f"-J ensarra_main_{tag}", sb[1])
        self.assertIn(f"-t {plan['repeat_time_limit']} {arr} --dependency=aftercorr:102 "
                      f"--kill-on-invalid-dep=yes -J ensarra_rep_{tag}", sb[2])
        for s in sb:
            self.assertIn(f" {cls} ", s)
            self.assertIn(f" {pw}/tables/{tn}:{tsha} ", s)
        # a universes (DEF 135) receipt is not a universes139 receipt, nor the other way round
        for want_cls, wrong in ((cls, rec.replace(f"arraysa-{cls}-", "arraysa-universes-")),
                                ("universes", rec)):
            with self.subTest(cls=want_cls):
                self.clear()
                r = self.go(M, "submit", want_cls, wrong, T_PF=json.dumps(pf))
                self.assertEqual(r.returncode, 2, r.stdout[-400:])
                self.assertEqual(self.sbatches(), [])

    def test_the_cresp135_class_debug_then_submit(self):
        """cresp135 (C_resp's 135 validation, job tag cre): its own producer worktree, one member, one task"""
        cls, tag, tn = "cresp135", "cre", "arrays-a-cresp135.json"
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn(f"-q debug -t 00:30:00 -J ensarradbg_{tag}", sb)
        producer = json.loads((PKG_DIR / "tables" / tn).read_text())["producer_commit"]
        self.assertNotEqual(producer, PRODUCER)
        self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [producer])
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertEqual(sorted(p.name for p in (pw / "tables").iterdir()), [tn])
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))
        self.clear()
        plan = _PLAN["classes"][cls]
        n = -(-ra.CLASSES[cls]["n_members"] // plan["members_per_task"])
        self.assertEqual(n, 1)
        pf = {**self.PF, "n_tasks": n, "held_node_h": 0.9, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-{cls}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-arraysa-{cls}-")
        self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [producer])
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        self.assertIn(f"-t {plan['first_time_limit']} -J ensarra_first_{tag}", sb[0])
        self.assertIn(f"-t {plan['time_limit']} --array=0-0%1 --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      f"-J ensarra_main_{tag}", sb[1])
        self.assertIn(f"-t {plan['repeat_time_limit']} --array=0-0%1 --dependency=aftercorr:102 "
                      f"--kill-on-invalid-dep=yes -J ensarra_rep_{tag}", sb[2])
        for s in sb:
            self.assertIn(f" {cls} ", s)
        # a seeds receipt is not a cresp135 receipt
        self.clear()
        r = self.go(M, "submit", cls, rec.replace(f"arraysa-{cls}-", "arraysa-seeds-"), T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 2, r.stdout[-400:])
        self.assertEqual(self.sbatches(), [])

    #: DIR-RULING ENSARRA-OVERLAP-1222: the only classes that may be live beside each other, by exact job tag
    OVERLAP = {"cresp139": "c39", "periods139": "p39", "setA139": "a39", "setA139b2": "a39b2", "setA139b3": "a39b3",
               "setA139b4": "a39b4", "periodsfix": "pfx", "periods139r": "p39r"}
    #: the listed classes a login still launches: periods139 is superseded (its tag stays on the list)
    RUNS = {c: t for c, t in OVERLAP.items() if c != "periods139"}

    def live(self, cls, *lines, mode="debug", tail="RUNNING 1:00 1"):
        """One login of <cls> with these live jobs: (the login's result, True if it went past the live-job rule)."""
        self.clear()
        args = (M, mode, cls) if mode == "debug" else (M, mode, cls, self.receipt().replace(
            f"arraysa-{CLS}", f"arraysa-{'setA139b2' if cls in ('setA139b3', 'setA139b4') else cls}"))
        r = self.go(*args, T_USED="999.5", T_LIVE="\n".join(f"{i} {n} {tail}" for i, n in enumerate(lines, 7)))
        self.assertEqual((r.returncode, self.sbatches()), (2, []))            # the balance stops the ones that go on
        past = "sacct" in self.calls()                     # sacct is the very next command after the rule
        self.assertEqual(past, bool(self.pws(f"ensemble-{'debug-' if mode == 'debug' else ''}arraysa-{cls}-")), r.stdout)
        return r, past

    def test_the_overlap_list_is_the_directors(self):
        s = (PKG_DIR / "login_arrays_a.sh").read_text()
        self.assertEqual(re.findall(r"^OVERLAP='([^']*)'$", s, re.M), ["c39 p39 a39 a39b2 a39b3 a39b4 pfx p39r"])
        self.assertEqual({c: ra.job_names(c)["main"].removeprefix("ensarra_main_") for c in self.OVERLAP}, self.OVERLAP)
        # the gate is CALLED twice: before anything is made, and again just before the job names and the first sbatch
        first, second = (m.start() for m in re.finditer(r"^overlap_gate$", s, re.M))
        names = s.index('NAMES=("${J}dbg_$TAG")')
        self.assertLess(first, s.index('\nmkdir "$PW"'))
        self.assertLess(s.index('\nmkdir "$PW"'), second)
        self.assertLess(second, names)
        self.assertLess(names, s.index("$(sbatch "))

    def test_listed_classes_may_be_live_beside_each_other(self):
        for cls, tag in self.RUNS.items():
            others = [f"ensarra_main_{t}" for t in self.OVERLAP.values() if t != tag] + \
                     [f"ensarradbg_{t}" for t in self.OVERLAP.values() if t != tag]
            for mode in ("debug", "submit"):
                with self.subTest(cls=cls, mode=mode):
                    r, past = self.live(cls, *others, mode=mode)
                    self.assertTrue(past, r.stdout)

    def test_a_near_miss_of_the_periods_tags_stops(self):
        """Exact tags only: neither p39 nor p39r matches the other, and nothing else that begins or ends like them."""
        for name in ("pfx2", "pf", "xpfx", "p39r2", "p39rr", "p3", "p39x"):
            with self.subTest(name):
                r, past = self.live("cresp139", f"ensarra_main_{name}")
                self.assertEqual((r.returncode, past), (2, False), r.stdout)
                self.assertIn(f"STOP a live ensarra job's name is not this package's: ensarra_main_{name}\n", r.stdout)
        self.assertTrue(self.live("periods139r", "ensarra_main_p39")[1])               # another class
        r, past = self.live("periods139r", "ensarra_main_p39", "ensarra_main_p39r")
        self.assertFalse(past)
        self.assertIn("STOP a job of this class (periods139r) is queued or running: ensarra_main_p39r\n", r.stdout)

    def test_each_class_deploys_its_own_producer(self):
        """The producer worktree is the class's: its table's producer_commit, or for a class whose table is not on main
        yet (the login goes on to stop at "copy the class table") the one the driver holds its table to."""
        for cls in (c for c in ra.CLASSES if c not in ra.SUPERSEDED):
            f = PKG_DIR / "tables" / ra.table_name(cls)
            want = json.loads(f.read_text())["producer_commit"] if f.exists() else {"periods139r": ra.P139R_PRODUCER}[cls]
            with self.subTest(cls):
                self.clear()
                r = self.go(M, "debug", cls, T_TAG=want)
                self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [want], r.stdout[-400:])
                # the deployed clone is AT it, and the login went on to submit (review of #2638, D13)
                self.assertIn(f"\nproducer {want} porcelain=[] head={want}\n", r.stdout)
                self.assertEqual((r.returncode, len(self.sbatches())), (0, 1), r.stdout[-400:])

    def test_a_producer_clone_at_another_commit_or_not_clean_is_not_submitted(self):
        for env in ({"T_PRODHEAD": "e" * 40}, {"T_PRODDIRTY": " M nd-unfolding/s5p_numerics.py"}):
            with self.subTest(env):
                self.clear()
                r = self.go(M, "debug", "periods139r", T_TAG=ra.P139R_PRODUCER, **env)
                self.assertEqual((r.returncode, self.sbatches()), (2, []), r.stdout[-400:])
                self.assertIn(f"STOP producer {ra.P139R_PRODUCER} is not clean at its commit", r.stdout)

    def test_the_superseded_periods139_is_never_submitted(self):
        """Its 30 replicas ran without the KI-113 fix: debug and submit stop before a command runs or a folder is made."""
        for mode in ("debug", "submit"):
            with self.subTest(mode):
                self.clear()
                args = (M, mode, "periods139") + ((self.receipt().replace(f"arraysa-{CLS}", "arraysa-periods139"),)
                                                  if mode == "submit" else ())
                r = self.go(*args)
                self.assertEqual((r.returncode, self.sbatches()), (2, []), r.stdout)
                self.assertIn("STOP periods139 is superseded by periods139r", r.stdout)
                self.assertNotIn("squeue", self.calls())
                self.assertEqual(self.pws("ensemble-arraysa-periods139-"), [])

    def test_a_live_job_of_the_same_class_stops_in_any_mode(self):
        for cls, tag in self.RUNS.items():
            for name in (f"ensarradbg_{tag}", f"ensarra_first_{tag}", f"ensarra_main_{tag}", f"ensarra_rep_{tag}"):
                for mode in ("debug", "submit"):
                    with self.subTest(cls=cls, name=name, mode=mode):       # and behind an allowed job
                        allowed = "ensarra_main_" + next(t for t in self.OVERLAP.values() if t != tag)
                        r, past = self.live(cls, allowed, name, mode=mode)
                        self.assertEqual((r.returncode, past), (2, False), r.stdout)
                        self.assertIn(f"STOP a job of this class ({cls}) is queued or running: {name}\n", r.stdout)

    def test_tags_are_compared_whole_never_as_prefixes(self):
        """a39 begins a39b2: each may run beside the other, and each still stops on itself."""
        for cls, name, past in (("setA139", "ensarra_main_a39b2", True), ("setA139b2", "ensarra_main_a39", True),
                                ("setA139", "ensarra_main_a39", False), ("setA139b2", "ensarra_main_a39b2", False)):
            with self.subTest(cls=cls, name=name):
                self.assertEqual(self.live(cls, name)[1], past)

    def test_a_live_name_that_is_not_the_packages_stops(self):
        for name in ("ensarra_main_a3", "ensarra_main_a39b5", "ensarra_main_a39b", "ensarra_main_a39x", "ensarra", "ensarra2",
                     "ensarra_other_a39", "ensarradbg_a39_2", "ensarraXdbg_a39",
                     "ensarra_old_ensarra_main_a39"):                       # NAME_RE's own ^ (review of #2560, 4)
            with self.subTest(name):
                r, past = self.live("cresp139", name)
                self.assertEqual((r.returncode, past), (2, False), r.stdout)
                self.assertIn(f"STOP a live ensarra job's name is not this package's: {name}\n", r.stdout)

    def test_a_squeue_line_that_cannot_be_read_stops(self):
        for name, tail in (("ensarra_main_a39 x", "RUNNING 1:00 1"), ("x ensarra_main_a39", "RUNNING 1:00 1"),
                           ("ensarra_main_a39", "RUNNING 1:00")):
            with self.subTest(name + "|" + tail):
                r, past = self.live("cresp139", name, tail=tail)
                self.assertEqual((r.returncode, past), (2, False), r.stdout)
                self.assertIn("STOP a live ensarra job's name is not this package's: (unreadable)\n", r.stdout)

    def test_a_class_off_the_list_overlaps_nothing(self):
        for cls, name, tag in (("cresp139", "ensarra_rep_set", "set"), ("setA139b2", "ensarra_main_u39", "u39"),
                               ("setA", "ensarra_main_a39", "set"), ("seeds139", "ensarra_main_c39", "s39"),
                               ("universes", "ensarra_main_l39", "l39")):
            with self.subTest(cls=cls, name=name):
                r, past = self.live(cls, name)
                self.assertEqual((r.returncode, past), (2, False), r.stdout)
                self.assertIn(f"may not overlap: tag {tag} is not on the list\n", r.stdout)

    def test_another_lanes_job_is_no_ensarra_job(self):
        self.assertTrue(self.live("universes", "cov2d_x", "ensvrfy_a39")[1])

    def test_the_queue_is_read_again_just_before_the_first_sbatch(self):
        """Review of #2560, 1: a job that appears while the deploy is made. Nothing is submitted, and nothing cancelled."""
        rec = self.receipt().replace(f"arraysa-{CLS}", "arraysa-cresp139")
        for args in ((M, "debug", "cresp139"), (M, "submit", "cresp139", rec)):
            for now, why in (("9 ensarra_first_c39 PENDING 1:00 1", "a job of this class (cresp139) is queued or running"),
                             ("9 ensarra_main_set PENDING 1:00 1", "tag set is not on the list"),
                             ("7 ensarra_main_a39 RUNNING 1:00 1\n9 ensarra_main_a39b2 PENDING 1:00 1",
                              "class tag a39b2 went live after the balance check")):
                with self.subTest(mode=args[1], now=now):
                    self.clear()
                    r = self.go(*args, T_LIVE="7 ensarra_main_a39 RUNNING 1:00 1", T_LIVE2=now)
                    self.assertEqual(r.returncode, 2, r.stdout)
                    self.assertIn(why, r.stdout)
                    self.assertIn("rc=0", re.search(r"^balance_node_h=.*$", r.stdout, re.M)[0])     # it got that far
                    self.assertEqual(self.sbatches(), [])
                    self.assertNotIn("scancel", self.calls())
        self.clear()                                       # a class that ended meanwhile is no reason to stop
        self.assertEqual(self.go(M, "debug", "cresp139", T_LIVE="7 ensarra_main_a39 RUNNING 1:00 1", T_LIVE2="8 other R 1:00 1")
                         .returncode, 0)

    def test_the_balance_counts_the_other_live_classes(self):
        """Review of #2560, 2: this launch plus every OTHER live class's plan reservation, each once, is at most half."""
        two = "7 ensarra_main_a39b2 RUNNING 1:00 1\n8 ensarra_rep_a39b2 PENDING 1:00 1\n9 ensarra_main_a39 RUNNING 1:00 1"
        others = sum(_PLAN["classes"][c]["reservation_node_h"] for c in ("setA139b2", "setA139"))
        self.assertEqual(others, 78.0)
        for alloc, rc in (("257.00", 0), ("256.99", 2)):                                   # used 100; (0.5 + 78.0) x 2 = 157
            with self.subTest(alloc=alloc):
                self.clear()
                r = self.go(M, "debug", "cresp139", T_LIVE=two, T_ALLOC=alloc)
                self.assertEqual(r.returncode, rc, r.stdout[-600:])
                self.assertIn(f"this=0.5 live_others=78.00 [a39b2 a39] rc={0 if rc == 0 else 3}", r.stdout)
        self.clear()
        self.assertIn("live_others=0 [] rc=0", self.go(M, "debug", "cresp139").stdout)

    def test_the_balance_counts_the_periods_classes_at_their_plan(self):
        for tags, held in ((["pfx"], 1.5), (["p39r"], 3.75), (["p39r", "p39", "pfx"], 3.75 + 4.0 + 1.5)):
            live = "\n".join(f"{i} ensarra_{k}_{t} RUNNING 1:00 1" for i, (t, k) in enumerate(
                ((t, k) for t in tags for k in ("main", "rep")), 7))                   # two jobs a class, counted once
            with self.subTest(tags=tags):
                self.clear()
                r = self.go(M, "debug", "cresp139", T_LIVE=live)
                self.assertIn(f"this=0.5 live_others={held:.2f} [{' '.join(tags)}] rc=0", r.stdout)

    def test_slurm_query_filters_in_the_environment_are_dropped(self):
        """Review of #2560, 3: SQUEUE_STATES=RUNNING would hide a pending job from squeue."""
        for v in ("SQUEUE_STATES", "SACCT_FORMAT", "SCANCEL_STATE", "SCONTROL_ALL", "SLURM_CLUSTERS",
                  "SLURM_BITSTR_LEN", "SLURM_TIME_FORMAT"):
            with self.subTest(v):
                self.clear()
                r = self.go(M, "debug", "cresp139", **{v: "RUNNING"})
                self.assertEqual(r.returncode, 0, r.stdout[-600:])
                self.assertNotIn("squeue saw a filter", self.calls())
                self.assertIn(f"login env: {v}=[RUNNING] (unset here)", r.stdout)

    def test_a_failure_beside_another_class_cancels_only_this_runs_jobs(self):
        """cresp139 fails at its repeat sbatch while set A's batches are live: only its own ids and exact names."""
        cls = "cresp139"
        self.clear()
        r = self.go(M, "submit", cls, self.receipt().replace(f"arraysa-{CLS}", f"arraysa-{cls}"), T_REPFAIL="1",
                    T_LIVE="7 ensarra_main_a39 RUNNING 1:00 1\n8 ensarra_rep_a39b2 PENDING 1:00 1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP sbatch repeat", r.stdout)
        got = [l for l in self.calls().splitlines() if l.startswith("scancel")]
        self.assertEqual(got, ["scancel 101 102"] + [f"scancel -u josephrb -n ensarra_{k}_c39" for k in ("first", "main", "rep")])
        self.assertIn("-n ensarra_first_c39,ensarra_main_c39,ensarra_rep_c39", self.calls())

    def test_the_cresp139_class_debug_then_submit(self):
        """read-cresp139-1 MAJOR 3: cresp139 (C_resp's DEF 139 array, job tag c39) at cresp135's producer, its
        committed plan through the login's debug_plan, 3 tasks of 4/4/3 members"""
        cls, tag, tn = "cresp139", "c39", "arrays-a-cresp139.json"
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn(f"-q debug -t 00:30:00 -J ensarradbg_{tag}", sb)
        producer = json.loads((PKG_DIR / "tables" / tn).read_text())["producer_commit"]
        self.assertEqual(producer, json.loads((PKG_DIR / "tables" / "arrays-a-cresp135.json").read_text())["producer_commit"])
        self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [producer])
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))
        self.clear()
        plan = _PLAN["classes"][cls]
        n = -(-ra.CLASSES[cls]["n_members"] // plan["members_per_task"])
        self.assertEqual(n, 3)
        pf = {**self.PF, "n_tasks": n, "held_node_h": 2.7, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-{cls}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        self.assertEqual([l.split()[-1] for l in self.calls().splitlines() if " worktree add " in l], [producer])
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        self.assertIn(f"-t {plan['first_time_limit']} -J ensarra_first_{tag}", sb[0])
        self.assertIn(f"-t {plan['time_limit']} --array=0-2%3 --dependency=afterok:101 --kill-on-invalid-dep=yes "
                      f"-J ensarra_main_{tag}", sb[1])
        self.assertIn(f"-t {plan['repeat_time_limit']} --array=0-2%3 --dependency=aftercorr:102 "
                      f"--kill-on-invalid-dep=yes -J ensarra_rep_{tag}", sb[2])
        for s in sb:
            self.assertIn(f" {cls} ", s)
        # a cresp135 receipt is not a cresp139 receipt
        self.clear()
        r = self.go(M, "submit", cls, rec.replace(f"arraysa-{cls}-", "arraysa-cresp135-"), T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 2, r.stdout[-400:])
        self.assertEqual(self.sbatches(), [])

    def test_the_setA139_class_debug_runs_its_committed_table_as_a39(self):
        """setA139 (DIR-RULING-SETA139-SCOPE-20261215 (a); LANDED 2026-12-22 from the setA fix validation's production
        fetch): P'' through the protected tag, as setA; its COMMITTED table (in SHA256SUMS, so the login copies it) runs
        the smoke as ensarradbg_a39 and the submit at --array=0-3%4; with its SHA256SUMS line gone, the login stops."""
        cls, tn = "setA139", "arrays-a-setA139.json"
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = setA139 \]; then PRODUCER=([0-9a-f]{40}); PTAG=([a-z0-9-]+); fi$',
                                    self.script.read_text(), flags=re.M), [(SETA_PRODUCER, "producer-abdc88c5-ki113")])
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        self.assertEqual(json.loads((PKG_DIR / "tables" / tn).read_text())["producer_commit"], SETA_PRODUCER)
        self.assertIn(f"{tsha}  {tn}\n", (PKG_DIR / "tables" / "SHA256SUMS").read_text())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        self.assertNotIn("copy the class table", r.stdout)
        calls = self.calls().splitlines()
        self.assertTrue(any("rev-parse --verify --quiet refs/tags/producer-abdc88c5-ki113^{commit}" in l for l in calls))
        self.assertEqual([l.split()[-1] for l in calls if " worktree add " in l], [SETA_PRODUCER])
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn("-q debug -t 00:30:00 -J ensarradbg_a39", sb)
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))
        self.clear()
        # the rendered submit: 4 tasks at throttle 4 (read 2 MINOR of #2202: asserted at landing)
        plan = _PLAN["classes"][cls]
        pf = {**self.PF, "n_tasks": 4, "held_node_h": 7.25, "time_limit": plan["time_limit"],
              "repeat_time_limit": plan["repeat_time_limit"], "first_time_limit": plan["first_time_limit"],
              "array_max_concurrent": plan["array_max_concurrent"]}
        rec = f"{self.d}/ps/ensemble-debug-arraysa-{cls}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"
        r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        [pw] = self.pws(f"ensemble-arraysa-{cls}-")
        sb = self.sbatches()
        self.assertEqual(len(sb), 3)
        self.assertIn("-t 00:15:00 -J ensarra_first_a39", sb[0])
        self.assertIn("-t 01:15:00 --array=0-3%4 --dependency=afterok:101 --kill-on-invalid-dep=yes -J ensarra_main_a39", sb[1])
        self.assertIn("-t 00:30:00 --array=0-3%4 --dependency=aftercorr:102 --kill-on-invalid-dep=yes -J ensarra_rep_a39", sb[2])
        for s_ in sb:
            self.assertIn(f" {pw}/tables/{tn}:{tsha} ", s_)
        self.clear()
        # the class's sums line dropped in the deploy (SHA256SUMS out of BOUND, as the sums test does): no job
        sums_rel = f"{PKG}/tables/SHA256SUMS"
        lines = self.script.read_text().splitlines(keepends=True)
        kept = [l for l in lines if not l.endswith(f"  {sums_rel}\n")]
        self.assertEqual(len(lines) - len(kept), 1)
        self.script.write_text("".join(kept))
        git = (self.d / "bin" / "git").read_text()
        drop = f"(cd {REPO} && tar cf - {sums_rel}) | (cd \"$4\" && tar xf -); /bin/sed -i '/  {tn}$/d' \"$4/{sums_rel}\""
        (self.d / "bin" / "git").write_text(git.replace("exit 0; fi", f"{drop}; exit 0; fi", 1))
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 2, r.stdout[-600:])
        self.assertIn(f"STOP tables/SHA256SUMS names {tn} not exactly once", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_the_setA139_batches_run_their_committed_tables_on_the_setA_producer(self):
        """setA139b2-b4 (DIR-RULING SETA139-BATCHES-1222; LANDED 2026-12-22): on P'' through its protected tag, each
        COMMITTED table runs the smoke under the batch's own tag, and all three submits, on b2's debug receipt alone, at
        their plan's array; no other suffix is a class"""
        like = lambda c: (f"/pscratch/sd/j/josephrb/ensemble-debug-arraysa-{c}-20261210T120000Z/debug/debug-run.json:"    # noqa: E731
                          + "4" * 64).replace("/pscratch/sd/j/josephrb", str(self.d / "ps"))
        rec = like("setA139b2")
        for cls, array, held in (("setA139b2", "0-39%20", 70.25), ("setA139b3", "0-39%20", 70.25), ("setA139b4", "0-41%20", 73.75)):
            tag, tn, plan = "a39" + cls[-2:], f"arrays-a-{cls}.json", _PLAN["classes"][cls]
            raw = (PKG_DIR / "tables" / tn).read_bytes()
            self.assertEqual(json.loads(raw)["producer_commit"], SETA_PRODUCER)
            pf = {**self.PF, "n_tasks": -(-ra.CLASSES[cls]["n_members"] // plan["members_per_task"]), "held_node_h": held,
                  "time_limit": plan["time_limit"], "repeat_time_limit": plan["repeat_time_limit"],
                  "first_time_limit": plan["first_time_limit"], "array_max_concurrent": plan["array_max_concurrent"]}
            with self.subTest(cls, mode="debug"):
                self.clear()
                r = self.go(M, "debug", cls)
                self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
                calls = self.calls().splitlines()
                self.assertTrue(any("refs/tags/producer-abdc88c5-ki113^{commit}" in l for l in calls))
                self.assertEqual([l.split()[-1] for l in calls if " worktree add " in l], [SETA_PRODUCER])
                [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
                [sb] = self.sbatches()
                self.assertIn(f"-q debug -t 00:30:00 -J ensarradbg_{tag} ", sb)
                self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{sha(raw)}"), sb)
            with self.subTest(cls, mode="submit"):
                self.clear()
                r = self.go(M, "submit", cls, rec, T_PF=json.dumps(pf))
                self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
                [pw] = self.pws(f"ensemble-arraysa-{cls}-")
                sb = self.sbatches()
                self.assertEqual(len(sb), 3)
                self.assertIn(f"-t 00:15:00 -J ensarra_first_{tag} ", sb[0])
                self.assertIn(f"-t 01:15:00 --array={array} --dependency=afterok:101 --kill-on-invalid-dep=yes "
                              f"-J ensarra_main_{tag} ", sb[1])
                self.assertIn(f"-t 00:30:00 --array={array} --dependency=aftercorr:102 --kill-on-invalid-dep=yes "
                              f"-J ensarra_rep_{tag} ", sb[2])
                for s_ in sb:
                    self.assertIn(f" {pw}/tables/{tn}:{sha(raw)} ", s_)
        for cls, r1 in (("setA139", rec), ("setA139b3", like("setA139b3"))):
            with self.subTest(cls, rec=r1):
                self.clear()
                r = self.go(M, "submit", cls, r1)
                self.assertEqual(r.returncode, 2, r.stdout[-400:])
                self.assertIn("the receipt is not <a debug PW", r.stdout)
                self.assertEqual(self.sbatches(), [])
        for cls in ("setA139b1", "setA139b5", "setA139b", "setA139b22"):
            with self.subTest(cls):
                r = self.go(M, "debug", cls)
                self.assertEqual(r.returncode, 2)
                self.assertIn("STOP class must", r.stdout)

    def test_the_seeds139_class_debug_runs_its_committed_table_as_s39(self):
        """seeds139 (DIR-RULING-SEEDS135-RUN-1218; LANDED 2026-12-19 from the seeds135 re-fetch at main 744d1fd7): the
        seeds' producer M', with no tag; its COMMITTED table (in SHA256SUMS, so the login copies it) runs the smoke as
        ensarradbg_s39, never as the seeds' ensarradbg_see"""
        cls, tn = "seeds139", "arrays-a-seeds139.json"
        seeds = json.loads((PKG_DIR / "tables" / "arrays-a-seeds.json").read_text())["producer_commit"]
        self.assertEqual(re.findall(r'^if \[ "\$CLS" = seeds139 \]; then PRODUCER=([0-9a-f]{40}); fi$',
                                    self.script.read_text(), flags=re.M), [seeds])
        tsha = sha((PKG_DIR / "tables" / tn).read_bytes())
        self.assertEqual(json.loads((PKG_DIR / "tables" / tn).read_text())["producer_commit"], seeds)
        self.assertIn(f"{tsha}  {tn}\n", (PKG_DIR / "tables" / "SHA256SUMS").read_text())
        r = self.go(M, "debug", cls)
        self.assertEqual(r.returncode, 0, r.stdout[-600:] + r.stderr)
        self.assertNotIn("copy the class table", r.stdout)
        calls = self.calls().splitlines()
        self.assertFalse(any("refs/tags/" in l for l in calls))
        self.assertEqual([l.split()[-1] for l in calls if " worktree add " in l], [seeds])
        [pw] = self.pws(f"ensemble-debug-arraysa-{cls}-")
        [sb] = self.sbatches()
        self.assertIn("-q debug -t 00:30:00 -J ensarradbg_s39", sb)
        self.assertNotIn("ensarradbg_see", sb)
        self.assertTrue(sb.endswith(f"{pw}/job/sbatch_arrays_a.sh {pw} {M} {cls} debug {pw}/tables/{tn}:{tsha}"), sb)
        self.assertTrue(ra.smoke_submit_line_ok(sb, pw, {"deploy_commit": M, "table": {"sha256": tsha}}, cls))

    def test_only_the_class_line_of_the_sums_is_read_and_it_must_occur_once(self):
        sums_rel = f"{PKG}/tables/SHA256SUMS"
        lines = self.script.read_text().splitlines(keepends=True)
        kept = [l for l in lines if not l.endswith(f"  {sums_rel}\n")]
        self.assertEqual(len(lines) - len(kept), 1)       # out of the BOUND block: the edits below reach the line check
        self.script.write_text("".join(kept))
        git = (self.d / "bin" / "git").read_text()
        uni, see = sums()["arrays-a-universes.json"], sums()["arrays-a-seeds.json"]
        shape = "is not one '<sha256>  <name>' line per table"
        for what, sed, cls, want in (
                ("the class line twice", f"/arrays-a-seeds.json/p", "seeds", shape),
                ("the OTHER class's line twice", f"/arrays-a-universes.json/p", "seeds", shape),
                ("a trailing field", "s/arrays-a-seeds.json$/arrays-a-seeds.json x/", "seeds", shape),
                ("a one-space separator", "s/  arrays-a-seeds.json/ arrays-a-seeds.json/", "seeds", shape),
                ("the class line's digest wrong", f"s/^{see}/{'0' * 64}/", "seeds", "is not tables/SHA256SUMS' arrays-a-seeds.json line"),
                ("no class line", "/arrays-a-seeds.json/d", "seeds", "not exactly once"),
                ("the OTHER class's digest wrong", f"s/^{uni}/{'0' * 64}/", "seeds", None)):
            with self.subTest(what):
                self.clear()
                twice = what.endswith("line twice")
                cmd = (f"sed -n '{sed}' \"$4/{sums_rel}\" >> \"$4/{sums_rel}\"" if twice
                       else f"sed -i.orig -e '{sed}' \"$4/{sums_rel}\"")   # GNU and BSD sed
                copy = f"(cd {REPO} && tar cf - {sums_rel}) | (cd \"$4\" && tar xf -)"   # out of BOUND: not cloned
                (self.d / "bin" / "git").write_text(git.replace("exit 0; fi", f"{copy}; {cmd}; exit 0; fi", 1))
                r = self.go(M, "debug", cls)
                self.assertNotIn("No such file", r.stdout + r.stderr)
                self.assertNotIn("can't open", r.stdout + r.stderr)
                if want is None:
                    self.assertEqual(r.returncode, 0, r.stdout[-600:])
                    self.assertEqual(len(self.sbatches()), 1)
                else:
                    self.assertEqual(r.returncode, 2, r.stdout[-600:])
                    self.assertIn(want, r.stdout)
                    self.assertEqual(self.sbatches(), [])

    def test_the_debug_mode_prices_the_committed_plan_before_sbatch(self):
        """97cc04d2 (read 2, #8): the smoke is never spent at an M whose committed plan could not be submitted."""
        plan_rel = f"{PKG}/plan.json"
        # out of BOUND (below), the plan is not cloned: copy it in, then lower the cap (GNU and BSD sed); before
        # this, the STOP came from the MISSING plan, never from its price
        copy = f"(cd {REPO} && tar cf - {plan_rel}) | (cd \"$4\" && tar xf -)"
        src = (self.d / "bin" / "git").read_text().replace(
            "exit 0; fi", f"{copy}; sed -i.orig 's/\"cap_node_h\": 20.0/\"cap_node_h\": 19.0/' \"$4/{plan_rel}\"; exit 0; fi", 1)
        (self.d / "bin" / "git").write_text(src)
        # take the plan out of the BOUND block (the bound check would refuse the changed plan first)
        lines = self.script.read_text().splitlines(keepends=True)
        kept = [l for l in lines if not l.endswith(f"  {plan_rel}\n")]
        self.assertEqual(len(lines) - len(kept), 1)
        self.script.write_text("".join(kept))
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 2, r.stdout[-400:])
        self.assertIn("STOP the plan committed at M is not submittable", r.stdout)
        self.assertNotIn("No such file", r.stdout + r.stderr)
        self.assertNotIn("not a plain committed file", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_python_variables_in_the_login_are_shown_not_refused(self):
        r = self.go(M, "debug", CLS, PYTHONPATH="/x", PYTHONSTARTUP="/y")
        self.assertEqual(r.returncode, 0, r.stdout[-300:])
        self.assertEqual(len(self.sbatches()), 1)

    def test_one_task_is_a_range_of_one(self):
        r = self.go(M, "submit", CLS, self.receipt(), T_PF=json.dumps({**self.PF, "n_tasks": 1}))
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("--array=0-0%4", self.sbatches()[1])

    def test_a_failed_start_estimate_is_reported_not_a_stop(self):
        r = self.go(M, "debug", CLS, T_SQS_RC="1")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("squeue-start rc=1", r.stdout)

    def test_gates_before_sbatch(self):
        rec = self.receipt()
        cases = {
            "M": ("STOP M is not 40 hex", ("abc", "debug", CLS), {}),
            "mode": ("STOP mode must be debug or submit", (M, "fetch", CLS), {}),
            "class": ("STOP class must be universes, seeds, universes139, cresp135, setA, cresp139, setA139, setA139b2, setA139b3, setA139b4, laterals139, "
                      "periods139, periods139r, periodsfix or seeds139", (M, "debug", "spectators"), {}),
            "debug with a receipt": ("STOP usage: <M> debug <class>", (M, "debug", CLS, rec), {}),
            "submit without one": ("STOP usage: <M> submit", (M, "submit", CLS), {}),
            "a receipt outside a debug PW": ("STOP the receipt is not", (M, "submit", CLS, rec.replace("ensemble-debug-arraysa", "ensemble-arraysa")), {}),
            "a receipt of an ll5d PW": ("STOP the receipt is not", (M, "submit", CLS, rec.replace("ensemble-debug-arraysa-universes", "ensemble-debug-ll5d-rerun")), {}),
            "a receipt not debug-run.json": ("STOP the receipt is not", (M, "submit", CLS, rec.replace("debug-run.json", "x.json")), {}),
            "a receipt with a short sha": ("STOP the receipt is not", (M, "submit", CLS, rec[:-1]), {}),
            "ENS_DRY_RUN in the login": ("STOP ENS_DRY_RUN is set in the login environment", (M, "debug", CLS), {"ENS_DRY_RUN": "1"}),
            "a queued job of the class": ("a job of this class (universes) is queued or running", (M, "debug", CLS),
                                          {"T_QUEUED": "ensarra_main_uni"}),
            "a queued smoke": ("a job of this class (universes) is queued or running", (M, "submit", CLS, rec),
                               {"T_QUEUED": "ensarradbg_uni"}),
            "squeue failed": ("STOP squeue failed", (M, "debug", CLS), {"T_SQ_RC": "1"}),
            "an unended cov2d job": ("a cov2d job is unended", (M, "debug", CLS), {"T_COV": "1"}),
            "other table bytes": ("the class table is not tables/SHA256SUMS", (M, "debug", CLS), {"T_TABLETAMPER": "1"}),
            "the preflight": ("STOP the preflight", (M, "submit", CLS, rec), {"T_PREFLIGHT": "2"}),
            "no preflight line": ("could not read the preflight's plan values", (M, "submit", CLS, rec), {"T_PF": "{}"}),
            "a malformed plan value": ("could not read the preflight's plan values", (M, "submit", CLS, rec),
                                       {"T_PF": json.dumps({**self.PF, "array_max_concurrent": "8; rm -rf /"})}),
            "zero tasks": ("could not read the preflight's plan values", (M, "submit", CLS, rec), {"T_PF": json.dumps({**self.PF, "n_tasks": 0})}),
            "a boolean count": ("could not read the preflight's plan values", (M, "submit", CLS, rec), {"T_PF": json.dumps({**self.PF, "n_tasks": True})}),
            "a fractional concurrency": ("could not read the preflight's plan values", (M, "submit", CLS, rec),
                                         {"T_PF": json.dumps({**self.PF, "array_max_concurrent": 2.5})}),
            "a malformed time limit": ("could not read the preflight's plan values", (M, "submit", CLS, rec),
                                       {"T_PF": json.dumps({**self.PF, "repeat_time_limit": "30:00"})}),
            "no held node-h": ("could not read the preflight's plan values", (M, "submit", CLS, rec),
                               {"T_PF": json.dumps({**self.PF, "held_node_h": 0})}),
            "two preflight lines": ("could not read the preflight's plan values", (M, "submit", CLS, rec),
                                    {"T_PF": json.dumps(self.PF) + "\n" + json.dumps(self.PF)}),
            "iris": ("STOP iris:", (M, "debug", CLS), {"T_USED": "999.5"}),
            "the held node-h above half": ("STOP iris:", (M, "submit", CLS, rec), {"T_ALLOC": "138"}),
            "two m3246_g rows": ("STOP iris:", (M, "submit", CLS, rec),
                                 {"T_IRIS": "m3246_g x y 100 1000\\nm3246_g x y 900 1000"}),
            "no m3246_g row": ("STOP", (M, "submit", CLS, rec), {"T_IRIS": "m3246 x y 100 1000"}),
            "a short row": ("STOP iris:", (M, "submit", CLS, rec), {"T_IRIS": "m3246_g x y 100"}),
            "an exponent": ("STOP iris:", (M, "submit", CLS, rec), {"T_IRIS": "m3246_g x y 1e2 1000"}),
            "a negative used": ("STOP iris:", (M, "submit", CLS, rec), {"T_IRIS": "m3246_g x y -100 1000"}),
            "a NaN": ("STOP iris:", (M, "submit", CLS, rec), {"T_IRIS": "m3246_g x y NaN 1000"}),
            "lfs": ("pscratch headroom", (M, "debug", CLS), {"T_KB": "21474836000"}),
            "the plan's scratch need": ("pscratch headroom", (M, "submit", CLS, rec),
                                        {"T_PF": json.dumps({**self.PF, "scratch_need_kib": 21474836480})}),
            "an SBATCH_ input variable": ("STOP Slurm input variables in the login environment: SBATCH_ARRAY_INX",
                                          (M, "debug", CLS), {"SBATCH_ARRAY_INX": "0-1"}),
            "an SRUN_ input variable": ("STOP Slurm input variables", (M, "debug", CLS), {"SRUN_CPUS_PER_TASK": "1"}),
            "inside a job": ("STOP Slurm input variables in the login environment: SLURM_JOB_ID", (M, "debug", CLS),
                             {"SLURM_JOB_ID": "5"}),
            "a failed queue count": ("STOP could not read the queued jobs", (M, "debug", CLS), {"T_AWKFAIL": "queue"}),
            "a failed sacct read": ("STOP could not read sacct's rows", (M, "debug", CLS), {"T_AWKFAIL": "sacct"}),
            "a failed quota parser": ("STOP could not read the pscratch quota", (M, "debug", CLS), {"T_AWKFAIL": "quota"}),
            "a failed iris parser": ("STOP could not read iris's rows", (M, "debug", CLS), {"T_AWKFAIL": "iris"}),
            "a changed job-script copy": ("STOP the job script copy is not the bound one", (M, "submit", CLS, rec),
                                          {"T_CPTAMPER": "1"}),
        }
        for what, (why, args, env) in cases.items():
            with self.subTest(what=what):
                self.clear()
                r = self.go(*args, **env)
                self.assertEqual(r.returncode, 2, what + r.stdout)
                self.assertIn(why, r.stdout)
                self.assertEqual(self.sbatches(), [])

    def test_held_at_exactly_half_the_balance_passes(self):
        # 19.5 node-h held; balance = alloc - used = 39.0 -> exactly half passes, 0.1 less refuses; in exact decimals
        # (97cc04d2): 39.0000000001 passes, 38.9999999999 refuses
        for used, alloc, rc in (("100", "139.0000000001", 0), ("100.0000000001", "139", 2)):
            with self.subTest(used=used, alloc=alloc):
                self.clear()
                self.assertEqual(self.go(M, "submit", CLS, self.receipt(), T_USED=used, T_ALLOC=alloc).returncode, rc)
        self.clear()
        self.assertEqual(self.go(M, "submit", CLS, self.receipt(), T_USED="100", T_ALLOC="139").returncode, 0)
        self.clear()
        self.assertEqual(self.go(M, "submit", CLS, self.receipt(), T_USED="100.1", T_ALLOC="139").returncode, 2)
        self.assertEqual(self.sbatches(), [])

    def test_the_half_balance_gate_reads_iris_unrounded(self):
        """5821e766 (read 1, F12): balance 38.96 -> half 19.48 < 19.5 held; a %.1f-rounded balance (39.0) admitted it."""
        r = self.go(M, "submit", CLS, self.receipt(), T_USED="100.04", T_ALLOC="139")
        self.assertEqual(r.returncode, 2, r.stdout[-300:])
        self.assertIn("STOP iris:", r.stdout)
        self.assertEqual(self.sbatches(), [])
        for used, alloc in (("x", "139"), ("100", "1e3"), ("-5", "139")):
            with self.subTest(used=used, alloc=alloc):
                self.clear()
                self.assertEqual(self.go(M, "submit", CLS, self.receipt(), T_USED=used, T_ALLOC=alloc).returncode, 2)
                self.assertEqual(self.sbatches(), [])

    def test_the_tables_producer_must_be_the_logins(self):
        self.script.write_text(self.script.read_text().replace(f"\nPRODUCER={PRODUCER} ", f"\nPRODUCER={'e' * 40} ", 1))
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 2)
        self.assertIn(f"the table's producer commit {PRODUCER} is not {'e' * 40}", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_the_login_refuses_before_squeue_when_the_switch_is_set(self):
        r = self.go(M, "debug", CLS, ENS_DRY_RUN="")
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.calls(), "")

    def test_a_late_failure_cancels_every_job(self):
        r = self.go(M, "submit", CLS, self.receipt(), T_REPFAIL="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP sbatch repeat", r.stdout)
        self.assertIn("scancel 101 102", self.calls())
        self.assert_cancelled_by_name()
        [pw] = self.pws(f"ensemble-arraysa-{CLS}-")
        self.assertIn("cancelled ids=[101 102]", (pw / "logs/cancel.txt").read_text())
        self.assertNotIn("scontrol release", self.calls())
        self.clear()
        (self.d / "tl.102").write_text("02:00:00")
        r = self.go(M, "submit", CLS, self.receipt())
        self.assertEqual(r.returncode, 2)
        self.assertIn("STOP job 102's time limit", r.stdout)
        self.assertIn("scancel 101 102 103", self.calls())
        self.assertNotIn("scontrol release", self.calls())
        (self.d / "tl.102").unlink()
        self.clear()
        r = self.go(M, "debug", CLS, T_TL="01:00:00")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 201", self.calls())

    def test_a_TERM_while_the_first_job_is_held_cancels_it(self):
        p = subprocess.Popen(["bash", str(self.script), M, "submit", CLS, self.receipt()], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=self.env(T_SLOW="102"), start_new_session=True,
                             stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 60
        while "_main_" not in self.calls():
            self.assertLess(time.monotonic(), deadline, "the main sbatch never started")
            time.sleep(0.05)
        time.sleep(0.2)
        os.killpg(p.pid, signal.SIGTERM)
        self.assertEqual(p.wait(timeout=60), 2)
        p.stdout.close()
        calls = self.calls()
        self.assertIn("scancel 101\n", calls)
        self.assert_cancelled_by_name()
        self.assertNotIn("scontrol release", calls)
        self.assertNotIn("-J ensarra_rep_uni", calls)
        [pw] = self.pws(f"ensemble-arraysa-{CLS}-")
        self.assertRegex((pw / "logs/cancel.txt").read_text(), r"cancelled ids=\[101\] names=\[ensarra_first_uni ")

    def test_a_failed_scancel_prints_FAILED_not_cancelled(self):
        for what, env in (("a failed scancel", {"T_SCANCEL_RC": "1"}), ("a job still queued", {"T_RESID": "1"}),
                          ("the readback's filter failed", {"T_RESID": "1", "T_AWKFAIL": "cancel"})):
            with self.subTest(what=what):
                self.clear()
                r = self.go(M, "submit", CLS, self.receipt(), T_REPFAIL="1", **env)
                self.assertEqual(r.returncode, 2)
                self.assertIn("CANCEL FAILED", r.stdout)
                self.assertNotIn("cancelled ids", r.stdout)
                [pw] = self.pws(f"ensemble-arraysa-{CLS}-")
                self.assertIn("CANCEL FAILED", (pw / "logs/cancel.txt").read_text())

    def test_a_TERM_before_SUBMITTED_is_published_cancels_even_after_the_release(self):
        """a799b536 (r1 #5): SUBMITTED is published LAST, after the read-backs; a TERM during them (the jobs released,
        DONE not set) cancels every job."""
        p = subprocess.Popen(["bash", str(self.script), M, "submit", CLS, self.receipt()], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=self.env(T_SLOWDIAG="1"), start_new_session=True,
                             stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 60
        while not re.search(r"scontrol release 101\n(.*\n)*scontrol show job 101\n", self.calls()):
            self.assertLess(time.monotonic(), deadline, "the read-backs never started")
            time.sleep(0.05)
        os.killpg(p.pid, signal.SIGTERM)
        self.assertEqual(p.wait(timeout=60), 2)
        out = p.stdout.read().decode()
        p.stdout.close()
        self.assertIn("scancel 101 102 103", self.calls())
        self.assertNotIn("SUBMITTED first=", out)

    def test_a_tee_that_did_not_end_cleanly_is_rc_4_and_leaves_the_jobs(self):
        """a799b536: after SUBMITTED the submit stands; a tee status other than 0 is rc 4, nothing cancelled."""
        fake_bin(self.d, "tee", '/usr/bin/tee "$@"; exit 1')
        r = self.go(M, "submit", CLS, self.receipt())
        self.assertEqual(r.returncode, 4, r.stdout[-400:])
        self.assertIn("RELAYED tee_rc=1", r.stdout)
        self.assertIn("SUBMITTED first=101 main=102 repeat=103", r.stdout)
        self.assertNotIn("scancel", self.calls())
        self.assertIn("scontrol release 101", self.calls())

    def test_a_dead_log_before_SUBMITTED_cancels_everything(self):
        p = subprocess.Popen(["bash", str(self.script), M, "submit", CLS, self.receipt()], stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, env=self.env(T_SLOW="101", T_SLOWSECS="2"),
                             start_new_session=True, stdin=subprocess.DEVNULL)
        deadline = time.monotonic() + 60
        while "_first_" not in self.calls():
            self.assertLess(time.monotonic(), deadline, "the first sbatch never started")
            time.sleep(0.05)
        p.stdout.close()
        self.assertEqual(p.wait(timeout=60), 2)
        self.assertNotIn("scontrol release", self.calls())
        self.assertIn("scancel 101", self.calls())

    def test_a_job_accepted_with_its_id_lost_is_cancelled_by_name(self):
        r = self.go(M, "submit", CLS, self.receipt(), T_GARBLE="102")
        self.assertEqual(r.returncode, 2)
        self.assertIn("scancel 101\n", self.calls())
        self.assert_cancelled_by_name()
        self.clear()
        r = self.go(M, "debug", CLS, T_GARBLE="201")
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("scancel 2", self.calls())
        self.assert_cancelled_by_name(("ensarradbg_uni",))

    def test_the_cancel_names_reach_no_other_lanes_job(self):
        src = (PKG_DIR / "login_arrays_a.sh").read_text()
        [pat] = re.findall(r"^NAME_RE='([^']+)'", src, flags=re.M)
        ours = {n for c in ra.CLASSES for n in ra.job_names(c).values()}
        self.assertEqual(ours, {"ensarradbg_uni", *NAMES, "ensarradbg_see", "ensarra_first_see", "ensarra_main_see",
                                "ensarra_rep_see", "ensarradbg_u39", "ensarra_first_u39", "ensarra_main_u39",
                                "ensarra_rep_u39", "ensarradbg_cre", "ensarra_first_cre", "ensarra_main_cre",
                                "ensarra_rep_cre", "ensarradbg_set", "ensarra_first_set", "ensarra_main_set",
                                "ensarra_rep_set", "ensarradbg_c39", "ensarra_first_c39", "ensarra_main_c39",
                                "ensarra_rep_c39", "ensarradbg_a39", "ensarra_first_a39", "ensarra_main_a39",
                                "ensarra_rep_a39", "ensarradbg_l39", "ensarra_first_l39", "ensarra_main_l39",
                                "ensarra_rep_l39", "ensarradbg_p39", "ensarra_first_p39", "ensarra_main_p39",
                                "ensarra_rep_p39", "ensarradbg_s39", "ensarra_first_s39", "ensarra_main_s39",
                                "ensarra_rep_s39", *(f"ensarra{k}_a39b{i}" for i in (2, 3, 4)
                                                     for k in ("dbg", "_first", "_main", "_rep")),
                                *(f"ensarra{k}_{t}" for t in ("pfx", "p39r") for k in ("dbg", "_first", "_main", "_rep"))})
        self.assertEqual({n for n in ours if re.fullmatch(pat, n)}, ours)
        foreign = {"enspilot_main", "ensrepilot_main", "latredump", "cov2d", "cov2d_writer", "ensll5d_rerun_main",
                   "ensll5ddbg_rerun", "eav139_b2prd", "eav139_b2pil", "ensarra", "ensarra_main", "ensarra_main_un",
                   "ensarra_main_uni2", "xensarra_main_uni", "ensarradbg_spe", "ensarra_main_see2", "ensarra_rep_se",
                   "ensarra_first_seeds", "fs4_t0_full", "ensarra_main_seta", "ensarra_main_set2", "ensarra_main_a39b", "ensarra_main_a39b1",
                   "ensarra_main_a39b5", "ensarradbg_a39b22", "ensarra_main_pfx2", "ensarra_main_p39r2"}
        # FULL-TREE BY DESIGN (D02 listing scope, 2026-12-20): the claim is that no OTHER lane's job name, in any
        # tracked script anywhere, matches this package's cancel pattern, so the listing cannot be narrowed to a
        # path set without narrowing the claim. Names stay in memory: nothing below prints a path, and a failure
        # prints only the colliding job names.
        listed = subprocess.run(["git", "-C", str(REPO), "ls-files", "*.sh"], capture_output=True, text=True,
                                check=True).stdout.split()
        for rel in listed:
            if rel.startswith(PKG + "/"):
                continue
            text = (REPO / rel).read_text(errors="replace")
            foreign |= set(re.findall(r"(?:-J|--job-name[= ])\s*\"?([A-Za-z0-9_]+)", text))
            foreign |= set(re.findall(r"^\s*J=\"?([A-Za-z0-9_]+)", text, flags=re.M))
        self.assertGreater(len(foreign), 50)
        self.assertEqual(sorted(n for n in foreign if re.fullmatch(pat, n)), [])
        self.script.write_text(self.script.read_text().replace("\nJ=ensarra\n", "\nJ=enspilot\n", 1))
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 2)
        self.assertIn("is not this package's", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_each_job_is_read_back_whole(self):
        cases = {
            "an array split in two": ({"T_SPLIT": "102"}, None, "STOP array 102's ArrayTaskIds are [0 0 1 1 "),
            "a plain job in two records": ({"T_SPLIT": "101"}, None, "STOP job 101 has 2 records, not one"),
            "a job with no record": ({}, ("103", "d"), "STOP job 103 shows no record"),
            "an array missing elements": ({}, ("102", "s/ArrayTaskId=[^ ]*/ArrayTaskId=0-9%4/"), "STOP array 102's ArrayTaskId"),
            "another throttle": ({}, ("103", "s/ArrayTaskThrottle=4/ArrayTaskThrottle=5/"), "STOP array 103's throttle"),
            "the two throttles disagree": ({}, ("103", "s/ArrayTaskId=0-10%4/ArrayTaskId=0-10%5/"), "STOP array 103's throttle"),
            "no throttle shown": ({}, ("103", "s/ArrayTaskId=0-10%4 ArrayTaskThrottle=4/ArrayTaskId=0-10/"),
                                  "STOP array 103 shows no throttle"),
            "first is an array": ({}, ("101", "s/$/ ArrayJobId=101 ArrayTaskId=0-1/"), "STOP job 101 is an array"),
            "another QOS": ({}, ("101", "s/QOS=gpu_regular/QOS=gpu_debug/"), "STOP job 101's QOS is not regular"),
            "another name": ({}, ("102", "s/JobName=[^ ]*/JobName=ensarra_rep_uni/"), "STOP job 102 is not ensarra_main_uni"),
            "another account": ({}, ("103", "s/Account=m3246_g/Account=m3246/"), "STOP job 103 is not ensarra_rep_uni"),
            # 5821e766 (read 1, F12): one node, the dependencies read back, the first job held before the release
            "two nodes": ({}, ("102", "s/NumNodes=1/NumNodes=2/"), "STOP job 102 does not ask for exactly one node"),
            "a node range": ({}, ("101", "s/NumNodes=1/NumNodes=1-2/"), "STOP job 101 does not ask for exactly one node"),
            "no node count": ({}, ("103", "s/ NumNodes=1//"), "STOP job 103 does not ask for exactly one node"),
            "main on another job": ({}, ("102", "s/Dependency=[^ ]*/Dependency=afterok:999(unfulfilled)/"),
                                    "STOP job 102's dependency"),
            "main on a longer id": ({}, ("102", "s/afterok:101/afterok:1011/"), "STOP job 102's dependency"),
            "main afterany": ({}, ("102", "s/afterok:/afterany:/"), "STOP job 102's dependency"),
            "main with none": ({}, ("102", "s/Dependency=[^ ]*/Dependency=(null)/"), "STOP job 102's dependency"),
            "main with no field": ({}, ("102", "s/ Dependency=[^ ]*//"), "STOP job 102 shows"),
            "main with two fields": ({}, ("102", "s/$/ Dependency=afterok:101/"), "STOP job 102 shows not exactly one"),
            # 97cc04d2 (read 2): the WHOLE field is that one dependency
            "main with a second dependency": ({}, ("102", "s/Dependency=[^ ]*/Dependency=afterok:101(unfulfilled),afterany:5/"),
                                              "STOP job 102's dependency"),
            "main or-ed": ({}, ("102", "s/Dependency=[^ ]*/Dependency=afterok:101?afterok:7/"), "STOP job 102's dependency"),
            "main failed": ({}, ("102", "s/(unfulfilled)/(failed)/"), "STOP job 102's dependency"),
            "main of another array element": ({}, ("102", "s/afterok:101/afterok:101_3/"), "STOP job 102's dependency"),
            "repeat afterok": ({}, ("103", "s/aftercorr:/afterok:/"), "STOP job 103's dependency"),
            "repeat on the first": ({}, ("103", "s/aftercorr:102/aftercorr:101/"), "STOP job 103's dependency"),
            "the first not held": ({}, ("101", "s/Reason=JobHeldUser/Reason=Priority/"), "STOP the first job 101 is not held"),
            "the first running": ({}, ("101", "s/JobState=PENDING/JobState=RUNNING/"), "STOP the first job 101 is not held"),
        }
        for what, (env, edit, why) in cases.items():
            with self.subTest(what=what):
                self.clear()
                for f in self.d.glob("edit.*"):
                    f.unlink()
                if edit:
                    (self.d / f"edit.{edit[0]}").write_text(edit[1] + "\n")
                r = self.go(M, "submit", CLS, self.receipt(), **env)
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn(why, r.stdout)
                self.assertIn("scancel 101 102 103", self.calls())
                self.assertNotIn("scontrol release", self.calls())
        for f in self.d.glob("edit.*"):
            f.unlink()
        for edit, why in (("s/QOS=gpu_debug/QOS=gpu_regular/", "STOP job 201's QOS is not debug"),
                          ("s/$/ ArrayJobId=201 ArrayTaskId=0-1/", "STOP job 201 is an array")):
            self.clear()
            (self.d / "edit.201").write_text(edit + "\n")
            r = self.go(M, "debug", CLS)
            self.assertEqual(r.returncode, 2)
            self.assertIn(why, r.stdout)
            self.assertIn("scancel 201", self.calls())
        (self.d / "edit.201").unlink()
        for edit in ("s/ArrayTaskId=0-10%4/ArrayTaskId=0-10/", "s/ ArrayTaskThrottle=4//", "s/NumNodes=1/NumNodes=1-1/",
                     "s/Dependency=afterok:101(unfulfilled)/Dependency=afterok:101_*(unfulfilled)/",
                     "s/Dependency=afterok:101(unfulfilled)/Dependency=afterok:101/",
                     "s/Dependency=afterok:101(unfulfilled)/Dependency=afterok:101(fulfilled)/",
                     "s/Reason=JobHeldUser/Reason=JobHeld/"):
            self.clear()
            for f in self.d.glob("edit.*"):
                f.unlink()
            (self.d / ("edit.101" if "Reason" in edit else "edit.102")).write_text(edit + "\n")
            r = self.go(M, "submit", CLS, self.receipt())
            self.assertEqual(r.returncode, 0, edit + r.stdout[-300:])

    #: set A batch 3's stopped submit of 2026-12-22 (setA139b3-submit-20261222T164132Z, s.out sha256 5b954769...): what
    #: jobcheck printed of the repeat array 63695602, which Slurm had split. The records in scontrol's order
    REAL_TASKS = ["10-39%20", "9", "8", "7", "6", "5", "4", "3", "2", "1", "0"]
    REAL = ("ArrayJobId=63695602 ArrayTaskId={t} ArrayTaskThrottle=20 JobName=ensarra_rep_a39b3 Account=m3246_g QOS=gpu_regular "
            "TimeLimit=00:30:00")

    def split_records(self, edit=lambda i, r: r, tasks=None):
        """scontrol's records of the split repeat array, laid out as scontrol prints them: REAL's fields, plus the state, the
        node count and the dependency that batch 2's submit of the same day printed for ITS split array (63691284)."""
        out = []
        for i, t in enumerate(tasks or self.REAL_TASKS):
            f = (f"JobId={63695602 + i} " + self.REAL.format(t=t) + " JobState=PENDING Reason=Dependency "
                 "Dependency=aftercorr:63695600_*(unfulfilled) NumNodes=1-1 OverSubscribe=NO")
            f = (f.replace("63695602", "103").replace("63695600", "102").replace("ensarra_rep_a39b3", "ensarra_rep_uni")
                 .replace("TimeLimit=00:30:00", f"TimeLimit={self.PF['repeat_time_limit']}"))
            f = edit(i, f)
            if f:
                out.append(f.replace(" JobState=", "\n   JobState=").replace(" NumNodes=", "\n   NumNodes=") + "\n")
        (self.d / "records.103").write_text("\n".join(out))

    def submit_split(self):
        self.clear()
        return self.go(M, "submit", CLS, self.receipt(),
                       T_PF=json.dumps({**self.PF, "n_tasks": 40, "array_max_concurrent": 20}))

    def test_an_array_that_slurm_split_is_read_whole(self):
        """The real 11 records of 2026-12-22 pass, and the first job is released; so does an array split to its last task."""
        for tasks in (None, ["0-39%20"], [str(t) for t in range(40)], ["0,2-39%20", "1"]):
            with self.subTest(tasks=tasks):
                self.split_records(tasks=tasks)
                r = self.submit_split()
                self.assertEqual(r.returncode, 0, r.stdout[-600:])
                self.assertIn(f"103 records={len(tasks or self.REAL_TASKS)} ArrayJobId=103", r.stdout)
                self.assertIn("scontrol release 101", self.calls())
                self.assertNotIn("scancel", self.calls())

    def test_a_split_array_with_one_wrong_record_stops(self):
        def at(k, a, b):
            def edit(i, r):
                if i != k:
                    return r
                self.assertIn(a, r)
                return r.replace(a, b)
            return edit
        drop = lambda k: (lambda i, r: "" if i == k else r)
        cases = {
            "a missing task": (drop(4), "STOP array 103's ArrayTaskIds are [0 1 2 3 4 5 7 "),
            "the rest missing": (drop(0), "STOP array 103's ArrayTaskIds are [0 1 2 3 4 5 6 7 8 9 ]"),
            "a task twice": (at(4, "ArrayTaskId=6 ", "ArrayTaskId=7 "), "STOP array 103's ArrayTaskIds are [0 1 2 3 4 5 7 7 "),
            "a task twice and none missing": (at(0, "ArrayTaskId=10-39%20", "ArrayTaskId=9-39%20"),
                                              "STOP array 103's ArrayTaskIds are [0 1 2 3 4 5 6 7 8 9 9 "),
            "a task beyond the range": (at(0, "ArrayTaskId=10-39%20", "ArrayTaskId=10-40%20"), "STOP array 103's ArrayTaskIds are [0 "),
            "a stepped range": (at(0, "ArrayTaskId=10-39%20", "ArrayTaskId=10-39:1%20"), "is not a list of tasks"),
            "a shortened list": (at(0, "ArrayTaskId=10-39%20", "ArrayTaskId=10,11,...%20"), "is not a list of tasks"),
            "a running task": (at(10, "JobState=PENDING", "JobState=RUNNING"), "STOP array 103 has a record that is not PENDING"),
            "another array's record": (at(3, "ArrayJobId=103", "ArrayJobId=104"), "STOP array 103 has a record of another array"),
            "no array id": (at(3, "ArrayJobId=103 ", ""), "STOP array 103 has a record of another array"),
            "another throttle": (at(10, "ArrayTaskThrottle=20", "ArrayTaskThrottle=5"), "STOP array 103's throttle is [5], not 20"),
            "no throttle on one": (at(10, "ArrayTaskThrottle=20 ", ""), "STOP array 103 shows no throttle"),
            "no task number on one": (at(10, "ArrayTaskId=0 ", ""), "STOP array 103 shows no ArrayTaskId"),
            "another name": (at(10, "JobName=ensarra_rep_uni", "JobName=ensarra_main_uni"), "STOP job 103 is not ensarra_rep_uni"),
            "another account": (at(10, "Account=m3246_g", "Account=m3246"), "STOP job 103 is not ensarra_rep_uni"),
            "another QOS": (at(10, "QOS=gpu_regular", "QOS=gpu_debug"), "STOP job 103's QOS is not regular"),
            "another limit": (at(10, "TimeLimit=", "TimeLimit=1-"), "STOP job 103's time limit is not"),
            "two nodes": (at(10, "NumNodes=1-1", "NumNodes=2-2"), "STOP job 103 does not ask for exactly one node"),
            "another dependency": (at(10, "aftercorr:102_*", "aftercorr:101_*"), "STOP job 103's dependency is ["),
            "a second dependency field": (at(10, "NumNodes=", "Dependency=afterany:5 NumNodes="), "STOP job 103 shows not exactly one"),
            "no dependency on one": (at(10, "Dependency=aftercorr:102_*(unfulfilled) ", ""), "STOP job 103 shows not exactly one"),
            "two readings of it": (at(10, "aftercorr:102_*(unfulfilled)", "aftercorr:102_*(fulfilled)"),
                                   "STOP job 103's records show two dependencies"),
        }
        for what, (edit, why) in cases.items():
            with self.subTest(what=what):
                self.split_records(edit)
                r = self.submit_split()
                self.assertEqual(r.returncode, 2, r.stdout[-600:])
                self.assertIn(why, r.stdout)
                self.assertIn("scancel 101 102 103", self.calls())
                self.assertNotIn("scontrol release", self.calls())

    def test_the_debug_time_limit_cannot_exceed_30_min(self):
        self.script.write_text(self.script.read_text().replace("DEBUG_TL=00:30:00;", "DEBUG_TL=00:30:01;", 1))
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 2)
        self.assertEqual(self.sbatches(), [])

    def test_a_changed_bound_blob_refuses_before_sbatch(self):
        src = (self.d / "bin/git").read_text().replace(
            "exit 0; fi", f'echo "# changed" >> "$4/{PKG}/sbatch_arrays_a.sh"; exit 0; fi', 1)
        (self.d / "bin/git").write_text(src)
        r = self.go(M, "debug", CLS)
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("bound blobs differ", r.stdout)
        self.assertEqual(self.sbatches(), [])

    def test_each_run_gets_a_fresh_pw(self):
        self.assertEqual(self.go(M, "debug", CLS).returncode, 0)
        time.sleep(1.1)
        self.assertEqual(self.go(M, "debug", CLS).returncode, 0)
        self.assertEqual(len(self.pws(f"ensemble-debug-arraysa-{CLS}-")), 2)


# -------------------------------------------------------------------------------------------------- the launcher

class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("arraysa-conn-")).resolve()
        fts.fleet_checkout(self.d)
        self.pkg = self.d / "pkg"
        self.pkg.mkdir()
        for f in ("login_arrays_a.sh", "fetch_arrays_a.sh"):
            shutil.copy(PKG_DIR / f, self.pkg / f)
        src = (PKG_DIR / "connect_arrays_a.sh").read_text()
        b0, b1 = src.index("# --- environment-bound constants"), src.index("# --- end of the block")
        blk = src[b0:b1]
        for k, v in dict(SSH=f"{self.d}/bin/ssh", PMSET=f"{self.d}/bin/pmset", LOCK=f"{self.d}/window.lock",
                         CERT=f"{self.d}/cert.pub", OUTROOT=f"{self.d}/out", CAFF='""',
                         SNAPROOT=f"{self.d}/priv/snap", REPOROOT=f"{self.d}/repo").items():
            blk, n = re.subn(rf"^{k}=.*$", lambda m: f"{k}={v}", blk, flags=re.M)
            assert n == 1, k
        (self.pkg / "connect_arrays_a.sh").write_text(src[:b0] + blk + src[b1:])
        (self.d / "priv").mkdir(mode=0o700)
        self.rows = list(bound_rows())
        for rel in self.rows:
            if rel.startswith(PKG + "/"):
                (self.d / "repo" / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(REPO / rel, self.d / "repo" / rel)
        (self.d / "window.lock").write_text("token=ACK-COV2D-T1\n")
        fake_bin(self.d, "pmset", "echo \"Now drawing from 'AC Power'\"")
        fake_bin(self.d, "ssh-keygen", 'echo "        Valid: from 2026-01-01T00:00:00 to $(TZ=UTC /bin/date -v+${T_CERT:-20000}S +%Y-%m-%dT%H:%M:%S 2>/dev/null || TZ=UTC /bin/date -u -d @$(( $(/bin/date +%s) + ${T_CERT:-20000} )) +%Y-%m-%dT%H:%M:%S)"\n'
                                       'exit ${T_KEYGEN_RC:-0}')
        fake_bin(self.d, "date", f'''case " $* " in *" -j "*|*" -d "*) n=$(( $(cat {self.d}/date.n 2>/dev/null || echo 0) + 1 )); echo $n > {self.d}/date.n
  [ "${{T_DATEFAIL_AT:-}}" = "$n" ] && exit 1 ;; esac
exec /bin/date "$@"''')
        fake_bin(self.d, "ssh", f'printf "%s\\n" "$*" >> {self.d}/ssh.log; cat > {self.d}/stdin; exit ${{T_RC:-0}}')
        self.sha = sha((self.pkg / "connect_arrays_a.sh").read_bytes())
        self.rec = f"/pscratch/sd/j/josephrb/ensemble-debug-arraysa-{CLS}-20261210T120000Z/debug/debug-run.json:{'4' * 64}"

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, **env):
        e = dict(os.environ, PATH=f"{self.d}/bin:" + os.environ["PATH"], **env)
        return subprocess.run(["bash", str(self.pkg / "connect_arrays_a.sh"), *args], capture_output=True, text=True,
                              env=e, timeout=60, stdin=subprocess.DEVNULL)

    def test_gates(self):
        t = "ACK-COV2D-T1"
        self.assertEqual(self.go("0" * 64, t, "debug", M, CLS).returncode, 3)
        self.assertEqual(self.go(self.sha, "nope", "debug", M, CLS).returncode, 2)
        self.assertEqual(self.go(self.sha, "ACK-COV2D-T2", "debug", M, CLS).returncode, 3)
        for bad in (("debug", "abc", CLS), ("debug", M, "spectators"), ("debug", M), ("submit", M, CLS),
                    ("submit", M, CLS, self.rec.replace("-debug", "")),
                    ("submit", M, CLS, self.rec.replace("arraysa-universes", "ll5d-rerun")),
                    ("submit", M, CLS, self.rec + "; rm -rf ~"), ("fetch", "ensemble-arraysa-universes-x"),
                    ("fetch", "ensemble-ll5d-rerun-20261210T120000Z"), ("fetch", "../etc"), ("other",)):
            with self.subTest(args=bad):
                self.assertEqual(self.go(self.sha, t, *bad).returncode, 2)
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, T_CERT="1000").returncode, 4)
        r = self.go(self.sha, t, "debug", M, CLS, "--check-only")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(self.go(self.sha, t, "submit", M, CLS, self.rec, "--check-only").returncode, 0)
        for pwn in (f"ensemble-arraysa-{CLS}-20261210T120000Z", f"ensemble-debug-arraysa-{CLS}-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        srec = self.rec.replace(f"arraysa-{CLS}", "arraysa-seeds")
        self.assertEqual(self.go(self.sha, t, "debug", M, "seeds", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "seeds", srec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "seeds", self.rec, "--check-only").returncode, 2)
        self.assertEqual(self.go(self.sha, t, "submit", M, CLS, srec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-seeds-20261210T120000Z", "ensemble-debug-arraysa-seeds-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        crec = self.rec.replace(f"arraysa-{CLS}", "arraysa-cresp135")
        self.assertEqual(self.go(self.sha, t, "debug", M, "cresp135", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "cresp135", crec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "cresp135", srec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-cresp135-20261210T120000Z", "ensemble-debug-arraysa-cresp135-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        arec = self.rec.replace(f"arraysa-{CLS}", "arraysa-setA")          # LANE 2's setA, in each launcher gate
        self.assertEqual(self.go(self.sha, t, "debug", M, "setA", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "setA", arec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "setA", crec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-setA-20261210T120000Z", "ensemble-debug-arraysa-setA-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        c9rec = self.rec.replace(f"arraysa-{CLS}", "arraysa-cresp139")      # read-cresp139-1 MAJOR 3
        self.assertEqual(self.go(self.sha, t, "debug", M, "cresp139", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "cresp139", c9rec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "cresp139", crec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-cresp139-20261210T120000Z", "ensemble-debug-arraysa-cresp139-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        a9rec = self.rec.replace(f"arraysa-{CLS}", "arraysa-setA139")       # DIR-RULING-SETA139-SCOPE-20261215 (a)
        self.assertEqual(self.go(self.sha, t, "debug", M, "setA139", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "setA139", a9rec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "setA139", arec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-setA139-20261210T120000Z", "ensemble-debug-arraysa-setA139-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        # the batches (DIR-RULING SETA139-BATCHES-1222): each takes batch 2's debug receipt, and no other class's
        recs = {c: self.rec.replace(f"arraysa-{CLS}", f"arraysa-{c}") for c in ("setA139b2", "setA139b3", "setA139b4")}
        for c in recs:
            self.assertEqual(self.go(self.sha, t, "debug", M, c, "--check-only").returncode, 0)
            for d, rec in {**recs, "setA139": a9rec}.items():
                self.assertEqual(self.go(self.sha, t, "submit", M, c, rec, "--check-only").returncode,
                                 0 if d == "setA139b2" else 2, (c, d))
            for pwn in (f"ensemble-arraysa-{c}-20261210T120000Z", f"ensemble-debug-arraysa-{c}-20261210T120000Z"):
                self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "setA139", recs["setA139b2"], "--check-only").returncode, 2)
        self.assertEqual(self.go(self.sha, t, "debug", M, "setA139b5", "--check-only").returncode, 2)
        u9rec = self.rec.replace(f"arraysa-{CLS}", "arraysa-universes139")  # DIR-GO-U39-DEBUG-20261220 SUSPENDED
        self.assertEqual(self.go(self.sha, t, "debug", M, "universes139", "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "universes139", u9rec, "--check-only").returncode, 0)
        self.assertEqual(self.go(self.sha, t, "submit", M, "universes139", a9rec, "--check-only").returncode, 2)
        for pwn in ("ensemble-arraysa-universes139-20261210T120000Z",
                    "ensemble-debug-arraysa-universes139-20261210T120000Z"):
            self.assertEqual(self.go(self.sha, t, "fetch", pwn, "--check-only").returncode, 0)
        self.assertFalse((self.d / "ssh.log").exists())
        with open(self.pkg / "login_arrays_a.sh", "a") as fh:
            fh.write("\n")
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, "--check-only").returncode, 3)

    def test_universes139_is_refused_by_the_pre_fix_gates_and_admitted_now(self):
        """DIR-GO-U39-DEBUG-20261220 SUSPENDED: the connect at a6acb7ac (8e51ad59) listed every class but
        universes139 in its class (debug, submit) and PW (fetch) regexes. With those three lists put back, each
        universes139 form refuses at that gate (rc 2) before any connect; with the fix, each passes it."""
        t = "ACK-COV2D-T1"
        u9rec = self.rec.replace(f"arraysa-{CLS}", "arraysa-universes139")
        forms = ((("debug", M, "universes139"), "REFUSED: class must be"),
                 (("submit", M, "universes139", u9rec), "REFUSED: class must be"),
                 (("fetch", "ensemble-arraysa-universes139-20261210T120000Z"), "REFUSED: not an arrays-a PW name"),
                 (("fetch", "ensemble-debug-arraysa-universes139-20261210T120000Z"),
                  "REFUSED: not an arrays-a PW name"))
        for args, _ in forms:
            with self.subTest(fixed=args):
                r = self.go(self.sha, t, *args, "--check-only")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        src = (self.pkg / "connect_arrays_a.sh").read_text()
        pre = src.replace("^(universes|seeds|universes139|cresp135|", "^(universes|seeds|cresp135|")
        pre = pre.replace("arraysa-(universes|seeds|universes139|cresp135|", "arraysa-(universes|seeds|cresp135|")
        self.assertEqual((src.count("^(universes|seeds|universes139|cresp135|"),
                          src.count("arraysa-(universes|seeds|universes139|cresp135|")), (2, 1))
        (self.pkg / "connect_arrays_a.sh").write_text(pre)
        psha = sha((self.pkg / "connect_arrays_a.sh").read_bytes())
        for args, why in forms:
            with self.subTest(pre_fix=args):
                r = self.go(psha, t, *args, "--check-only")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn(why, r.stdout + r.stderr)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_an_inherited_dry_run_switch_refuses(self):
        """5821e766: the launcher refuses ENS_DRY_RUN, even empty (this class has no dry run)."""
        for v in ("1", "", "0"):
            with self.subTest(v=v):
                r = self.go(self.sha, "ACK-COV2D-T1", "debug", M, CLS, "--check-only", ENS_DRY_RUN=v)
                self.assertEqual(r.returncode, 2, r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_the_cert_reads_fail_closed(self):
        t = "ACK-COV2D-T1"
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, "--check-only", T_KEYGEN_RC="1").returncode, 4)
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, T_DATEFAIL_AT="2").returncode, 4)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_blinding(self):
        t = "ACK-COV2D-T1"
        r = self.go(self.sha, t, "debug", M, CLS, "--check-only")
        n = int(re.search(r"blinding: (\d+) bound package files", r.stdout).group(1))
        self.assertEqual(n, len([x for x in self.rows if x.startswith(PKG + "/")]))
        f = self.d / "repo" / PKG / "plan.json"
        f.write_bytes(f.read_bytes() + b"\n")
        r = self.go(self.sha, t, "debug", M, CLS, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout)
        f.write_bytes((REPO / PKG / "plan.json").read_bytes())
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, "--check-only").returncode, 0)
        tab = self.d / "repo" / PKG / "tables" / TN
        tab.write_text(tab.read_text().replace('"dtype": "float32"', '"dtype": "/pscratch/x/.tape/y"', 1))
        self.assertEqual(self.go(self.sha, t, "debug", M, CLS, "--check-only").returncode, 6)

    def test_a_tape_line_in_a_bound_file_at_its_bound_sha_refuses(self):
        """the tape scan itself, past the sha check: the table carries a .tape string, the login copy binds THAT sha,
        and the launcher pins that login, so only the scan of the bound file can refuse (rc 6)"""
        t = "ACK-COV2D-T1"
        tab = self.d / "repo" / PKG / "tables" / TN
        old = sha(tab.read_bytes())
        tab.write_text(tab.read_text().replace('"dtype": "float32"', '"dtype": "/pscratch/x/.tape/y"', 1))
        lg = self.pkg / "login_arrays_a.sh"
        text = lg.read_text()
        self.assertEqual(text.count(old), 1)
        lg.write_text(text.replace(old, sha(tab.read_bytes())))
        c = self.pkg / "connect_arrays_a.sh"
        ct, n = re.subn(r"^SL_SHA=.*$", f"SL_SHA={sha(lg.read_bytes())}", c.read_text(), flags=re.M)
        self.assertEqual(n, 1)
        c.write_text(ct)
        r = self.go(sha(c.read_bytes()), t, "debug", M, CLS, "--check-only")
        self.assertEqual(r.returncode, 6, r.stdout + r.stderr)
        self.assertIn(f"tables/{TN} names a .tape path", r.stdout)
        self.assertFalse((self.d / "ssh.log").exists())

    def test_sends_the_pinned_scripts_with_the_pinned_commands(self):
        t = "ACK-COV2D-T1"
        for args, tail, script in (
                (("debug", M, CLS), f"exec timeout -k 150 3000 nice -n 19 bash -s {M} debug {CLS}", "login_arrays_a.sh"),
                (("submit", M, CLS, self.rec), f"exec timeout -k 150 3000 nice -n 19 bash -s {M} submit {CLS} {self.rec}",
                 "login_arrays_a.sh"),
                (("fetch", f"ensemble-debug-arraysa-{CLS}-20261210T120000Z"),
                 f"exec timeout -k 10 900 nice -n 19 bash -s fetch ensemble-debug-arraysa-{CLS}-20261210T120000Z",
                 "fetch_arrays_a.sh")):
            with self.subTest(mode=args[0]):
                r = self.go(self.sha, t, *args)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                line = (self.d / "ssh.log").read_text().splitlines()[-1]
                self.assertTrue(line.startswith("-F /dev/null "), line)
                self.assertTrue(line.endswith("saul.nersc.gov " + tail), line)
                self.assertEqual((self.d / "stdin").read_bytes(), (PKG_DIR / script).read_bytes())
                time.sleep(1.1)


# ----------------------------------------------------------------------------------------------------- the fetch

FIND_SHIM = r'''import os, re, sys
# GNU find, only as fetch_arrays_a.sh calls it: find PW -path PW/deploy -prune -o -type f -printf FORMAT, where FORMAT
# uses only %P %s %n and the escapes \t \n \0
a = sys.argv[1:]
root, skip, fmt = a[0], a[2], a[a.index("-printf") + 1]
assert a == [root, "-path", skip, "-prune", "-o", "-type", "f", "-printf", fmt], a
assert set(re.findall(r"%.", fmt)) <= {"%P", "%s", "%n"} and set(re.findall(r"\\.", fmt)) <= {"\\t", "\\n", "\\0"}, fmt
for d, dirs, files in os.walk(root):
    if d == skip:
        dirs[:] = []; continue
    dirs[:] = [x for x in dirs if os.path.join(d, x) != skip]
    for f in files:
        p = os.path.join(d, f)
        st = os.lstat(p)
        if not __import__("stat").S_ISREG(st.st_mode):
            continue
        out = fmt.replace("%P", os.path.relpath(p, root)).replace("%s", str(st.st_size)).replace("%n", str(st.st_nlink))
        sys.stdout.write(out.replace("\\t", "\t").replace("\\n", "\n").replace("\\0", "\0"))
'''


class Fetch(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="arraysa-fetch-")).resolve()
        src = (PKG_DIR / "fetch_arrays_a.sh").read_text()
        for old, new in (("PS=/pscratch/sd/j/josephrb\n", f"PS={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={sys.executable}")):
            self.assertEqual(src.count(old), 1)
            src = src.replace(old, new)
        self.script = self.d / "fetch.sh"
        self.script.write_text(src)
        (self.d / "find.py").write_text(FIND_SHIM)
        fake_bin(self.d, "find", f'exec {sys.executable} {self.d}/find.py "$@"')
        fake_bin(self.d, "stat", '/usr/bin/stat --version >/dev/null 2>&1 && exec /usr/bin/stat "$@"\n'   # GNU: as is
                                 '[ "$1" = -c ] && [ "$2" = %s ] && exec /usr/bin/stat -f %z "$3"\n'
                                 '[ "$1" = -c ] && [ "$2" = %h ] && exec /usr/bin/stat -f %l "$3"; exit 1')
        fake_bin(self.d, "sacct", 'echo "sacct $*"')
        fake_bin(self.d, "hostname", "echo login01")

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args):
        e = dict(os.environ, PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin")
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=60,
                              stdin=subprocess.DEVNULL)

    def test_refusals(self):
        for args in ((), ("fetch",), ("fetch", "../x"), ("fetch", f"ensemble-arraysa-{CLS}-20261210T120000Z"),
                     ("submit", f"ensemble-arraysa-{CLS}-20261210T120000Z"),
                     ("fetch", "ensemble-ll5d-rerun-20261210T120000Z")):
            with self.subTest(args=args):
                self.assertEqual(self.go(*args).returncode, 2)

    def test_a_smoke_pw(self):
        pw = self.d / f"ps/ensemble-debug-arraysa-{CLS}-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug/logs-table").mkdir(parents=True)
        (pw / "deploy/wrapper").mkdir(parents=True)
        (pw / "deploy/wrapper/secret.txt").write_text("deploy file")
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"S1_Flux_0": {"verdict": "PASS"}}}))
        (pw / "debug/logs/S1_Flux_0.out").write_text("member log\n")
        (pw / "debug/logs-table/make-table.out").write_text("table log\n")
        (pw / "debug/S1_Flux_0/product").mkdir(parents=True)
        (pw / "debug/S1_Flux_0/product/S1_Flux_0.npz").write_bytes(b"NPZBYTES")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 201 -P", r.stdout)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)
        self.assertIn("== FILE debug/logs-table/make-table.out", r.stdout)
        self.assertIn("table log", r.stdout)
        self.assertIn("member log", r.stdout)
        self.assertIn(f"{sha(b'NPZBYTES')}\t8\tdebug/S1_Flux_0/product/S1_Flux_0.npz", r.stdout)
        self.assertNotIn("NPZBYTES", r.stdout)
        self.assertNotIn("secret.txt", r.stdout)
        self.assertNotIn("deploy file", r.stdout)

    def test_a_seeds_pw_is_fetched(self):
        pw = self.d / "ps/ensemble-debug-arraysa-seeds-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"S1seed45_b1_j101": {"verdict": "PASS"}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)

    def test_a_universes139_pw_is_fetched_and_a_near_name_is_not(self):
        pw = self.d / "ps/ensemble-debug-arraysa-universes139-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"S1_Flux_0": {"verdict": "PASS"}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)
        for bad in ("ensemble-debug-arraysa-universes1390-20261210T120000Z", "ensemble-debug-arraysa-universes13-20261210T120000Z"):
            with self.subTest(bad):
                self.assertEqual(self.go("fetch", bad).returncode, 2)

    def test_a_cresp135_pw_is_fetched(self):
        pw = self.d / "ps/ensemble-debug-arraysa-cresp135-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"mp1s1_zero_b-_j-": {"verdict": "PASS"}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)

    def test_every_class_is_fetched(self):
        """each driver class's production and debug PW passes the class gate, a name one letter longer does not (the
        #2560 mutant run: no test fetched a setA139b2, b3 or b4 PW)"""
        for cls in ra.CLASSES:
            for debug in (False, True):
                pw = self.d / f"ps/ensemble-{'debug-' * debug}arraysa-{cls}-20261210T120000Z"
                root = pw / ("debug" if debug else "main/task-0")
                root.mkdir(parents=True)
                (pw / ("debug.jobid" if debug else "main.jobid")).write_text("201\n")
                if debug:
                    (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
                rec = root / ("debug-run.json" if debug else "arrays-run.json")
                rec.write_text(json.dumps({"attempts": {"m": {"verdict": "PASS", "rc": 0}}}))
                with self.subTest(pw.name):
                    r = self.go("fetch", pw.name)
                    self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                    self.assertIn(f"== FILE {rec.relative_to(pw)} sha256=", r.stdout)
                    self.assertEqual(self.go("fetch", pw.name.replace(f"-{cls}-", f"-{cls}x-")).returncode, 2)

    def test_a_setA_pw_is_fetched(self):
        """LANE 2's setA class: its debug and production PW names are fetched (fetch_arrays_a.sh's class gate)"""
        pw = self.d / "ps/ensemble-debug-arraysa-setA-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"data_b1_j101": {"verdict": "PASS"}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)
        self.assertEqual(self.go("fetch", "ensemble-debug-arraysa-setAx-20261210T120000Z").returncode, 2)

    def test_a_setA139_pw_is_fetched(self):
        """setA139 (DIR-RULING-SETA139-SCOPE-20261215 (a)): its debug and production PW names are fetched"""
        pw = self.d / "ps/ensemble-debug-arraysa-setA139-20261210T120000Z"
        (pw / "debug/logs").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"data_b1_j101": {"verdict": "PASS"}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE debug/debug-run.json sha256=", r.stdout)

    def test_only_a_setA_production_pw_dumps_its_member_records(self):
        """read 2 of setA139 (MINOR: the SA139-ft-mrec mutants survived Fetch): a setA or (seeds139's package,
        DIR-RULING-SEEDS135-FETCH-B-1218) a seeds production PW dumps each main member's done marker, SHA256SUMS and
        run.json (make_arrays_a_tables.setA_validation / seeds_validation read them); a setA139, a seeds139 or a setA
        or seeds smoke PW holding the same files does not"""
        recs = ("main/task-0/data_b1_j101/ensemble_data.done", "main/task-0/data_b1_j101/SHA256SUMS",
                "main/task-0/data_b1_j101/run.json")
        # read 1 of the seeds139 package, MINOR 7: a production-named PW holding the debug marker dumps none either
        for name, dumps, marker in (("ensemble-arraysa-setA-20261210T120000Z", True, False),
                                    ("ensemble-arraysa-setA139-20261210T120000Z", False, False),
                                    ("ensemble-arraysa-seeds-20261210T120000Z", True, False),
                                    ("ensemble-arraysa-seeds-20261210T130000Z", False, True),
                                    ("ensemble-arraysa-seeds139-20261210T120000Z", False, False),
                                    ("ensemble-arraysa-periodsfix-20261210T120000Z", True, False),    # periods139r's
                                    ("ensemble-arraysa-periods139r-20261210T120000Z", False, False),
                                    ("ensemble-debug-arraysa-periodsfix-20261210T120000Z", False, False),
                                    ("ensemble-debug-arraysa-seeds-20261210T120000Z", False, False),
                                    ("ensemble-debug-arraysa-setA-20261210T120000Z", False, False)):
            with self.subTest(name):
                pw = self.d / "ps" / name
                (pw / "main/task-0").mkdir(parents=True)
                if marker:
                    (pw / "ENS-DEBUG-PW.json").write_text("{}\n")
                (pw / "main.jobid").write_text("102\n")
                (pw / "main/task-0/arrays-run.json").write_text(json.dumps({"attempts": {"data_b1_j101": {"verdict": "PASS"}}}))
                for rel in recs:
                    (pw / rel).parent.mkdir(parents=True, exist_ok=True)
                    (pw / rel).write_text(f"BODY {rel}\n")
                r = self.go("fetch", name)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn("== FILE main/task-0/arrays-run.json sha256=", r.stdout)
                for rel in recs:
                    self.assertEqual(f"== FILE {rel} sha256=" in r.stdout, dumps, rel)
                    self.assertEqual(f"BODY {rel}" in r.stdout, dumps, rel)

    def test_a_cresp139_pw_fetches_its_per_dump_table_logs(self):
        """read-cresp139-1 MAJOR 1: a per-dump class's table steps log to logs-table/make-table-<member>.*"""
        pw = self.d / "ps/ensemble-debug-arraysa-cresp139-20261210T120000Z"
        (pw / "debug/logs-table").mkdir(parents=True)
        (pw / "debug.jobid").write_text("201\n")
        (pw / "ENS-DEBUG-PW.json").write_text('{"schema": "ensemble-debug-pw/1"}\n')
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"mp1s1_other_p1_b-_j-": {"verdict": "PASS"}}}))
        for ext in ("out", "err"):
            (pw / f"debug/logs-table/make-table-mp1s1_other_p1_b-_j-.{ext}").write_text(f"TABLE LOG {ext}\n")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for ext in ("out", "err"):
            self.assertIn(f"== FILE debug/logs-table/make-table-mp1s1_other_p1_b-_j-.{ext} sha256=", r.stdout)
            self.assertIn(f"TABLE LOG {ext}", r.stdout)

    def test_a_production_pw_tails_only_failed_members(self):
        pw = self.d / f"ps/ensemble-arraysa-{CLS}-20261210T120000Z"
        for k in ("first", "main", "repeat"):
            (pw / f"{k}.jobid").parent.mkdir(parents=True, exist_ok=True)
        (pw / "first.jobid").write_text("101\n")
        (pw / "main.jobid").write_text("102\n")
        (pw / "repeat.jobid").write_text("103\n")
        t = pw / "main/task-0"
        (t / "logs").mkdir(parents=True)
        (t / "arrays-run.json").write_text(json.dumps({"attempts": {"S1_A_0": {"verdict": "PASS", "rc": 0},
                                                                    "S1_B_0": {"verdict": "STOP"}}}))
        (t / "logs/S1_A_0.out").write_text("PASSING MEMBER LOG\n")
        (t / "logs/S1_B_0.out").write_text("FAILING MEMBER LOG\n")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("sacct -j 101,102,103 -P", r.stdout)
        self.assertIn("== FILE main/task-0/arrays-run.json", r.stdout)
        self.assertIn("FAILING MEMBER LOG", r.stdout)
        self.assertNotIn("PASSING MEMBER LOG", r.stdout)

    def test_a_universes139_first_job_tails_its_failed_anchors(self):
        """read 2 of universes139: the first job's anchors are tailed like members (only a non-PASS one; every log
        when the first record is missing)"""
        pw = self.d / "ps/ensemble-arraysa-universes139-20261210T120000Z"
        (pw / "first/logs").mkdir(parents=True)
        for k, j in (("first", "101"), ("main", "102"), ("repeat", "103")):
            (pw / f"{k}.jobid").write_text(f"{j}\n")
        (pw / "first/logs/S1_UA_A_0.out").write_text("PASSING ANCHOR LOG\n")
        (pw / "first/logs/S1_UA_B_0.out").write_text("FAILING ANCHOR LOG\n")
        (pw / "first/logs/S1_UA_B_0.err").write_text("FAILING ANCHOR ERR\n")
        r = self.go("fetch", pw.name)                                  # no first record yet: every anchor log
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for text in ("PASSING ANCHOR LOG", "FAILING ANCHOR LOG", "FAILING ANCHOR ERR"):
            self.assertIn(text, r.stdout)
        (pw / "first/arrays-run.json").write_text(json.dumps({"attempts": {"S1_UA_A_0": {"verdict": "PASS", "rc": 0},
                                                                          "S1_UA_B_0": {"verdict": "FAIL", "rc": 3}}}))
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("== FILE first/arrays-run.json", r.stdout)
        self.assertIn("== TAIL first/logs/S1_UA_B_0.out", r.stdout)
        self.assertIn("FAILING ANCHOR ERR", r.stdout)
        self.assertNotIn("== TAIL first/logs/S1_UA_A_0.out", r.stdout)

    def test_a_pass_verdict_with_a_nonzero_rc_is_tailed(self):
        """read 3 of universes139: a member whose verdict is PASS but whose rc is not 0 (or absent) is tailed"""
        pw = self.d / "ps/ensemble-arraysa-universes139-20261210T120000Z"
        t = pw / "main/task-0"
        (t / "logs").mkdir(parents=True)
        for k, j in (("first", "101"), ("main", "102"), ("repeat", "103")):
            (pw / f"{k}.jobid").write_text(f"{j}\n")
        rows = {"S1_A_0": {"verdict": "PASS", "rc": 0}, "S1_B_0": {"verdict": "PASS", "rc": 1},
                "S1_C_0": {"verdict": "PASS"}, "S1_D_0": {"verdict": "PASS", "rc": "0"}}
        (t / "arrays-run.json").write_text(json.dumps({"attempts": rows}))
        for n in rows:
            (t / f"logs/{n}.out").write_text(f"LOG OF {n}\n")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertNotIn("LOG OF S1_A_0", r.stdout)
        for n in ("S1_B_0", "S1_C_0", "S1_D_0"):
            self.assertIn(f"LOG OF {n}", r.stdout)

    def test_only_plain_files_are_read(self):
        pw = self.d / f"ps/ensemble-debug-arraysa-{CLS}-20261210T120001Z"
        for d in ("debug/logs", "debug/m1", "deploy/wrapper", "logs", "elsewhere"):
            (pw / d).mkdir(parents=True)
        secret = pw / "deploy/wrapper/secret.txt"
        secret.write_text("deploy file")
        (pw / "debug/m1/x.npz").write_bytes(b"NPZBYTES")
        (pw / "debug/debug-run.json").write_text(json.dumps({"attempts": {"m1": {"verdict": "PASS"},
                                                                        "../../deploy/wrapper/secret": {}}}))
        (pw / "debug/logs/m1.out").symlink_to(secret)
        (pw / "debug/evil.json").symlink_to(pw / "debug/m1/x.npz")
        (pw / "logs/evil.out").symlink_to(secret)
        os.link(secret, pw / "logs/hard.log")
        (pw / "elsewhere/x.json").write_text("ELSEWHERE")
        (pw / "preflight").symlink_to(pw / "elsewhere")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for leak in ("deploy file", "NPZBYTES", "ELSEWHERE"):
            self.assertNotIn(leak, r.stdout)
        for rel in ("logs/evil.out", "logs/hard.log", "debug/evil.json", "preflight/x.json"):
            self.assertIn(f"== SKIPPED {rel} (not a plain file", r.stdout)
        manifest = r.stdout.split("== MANIFEST", 1)[1]
        self.assertIn("hard-linked-not-read\t11\tlogs/hard.log\n", manifest)  # listed, not read (5821e766)
        self.assertNotIn("logs/evil.out", manifest)                             # a symlink is not a file of the PW

    def test_a_jobid_that_is_not_a_plain_file_is_not_read(self):
        pw = self.d / f"ps/ensemble-debug-arraysa-{CLS}-20261210T120002Z"
        (pw / "debug").mkdir(parents=True)
        (self.d / "elsewhere.txt").write_text("999\n")
        (pw / "debug.jobid").symlink_to(self.d / "elsewhere.txt")
        r = self.go("fetch", pw.name)
        self.assertIn("debug job: SKIPPED (not a plain file)", r.stdout)
        self.assertNotIn("999", r.stdout)
        (pw / "debug.jobid").unlink()
        (pw / "debug.jobid").write_text("201\n")
        os.link(pw / "debug.jobid", self.d / "hard.jobid")
        r = self.go("fetch", pw.name)
        self.assertIn("debug job: SKIPPED (not a plain file)", r.stdout)
        self.assertNotIn("sacct -j 201", r.stdout)

    def test_the_manifest_lists_odd_names_whole(self):
        """97cc04d2: NUL-delimited records (size, links, name) -- a tab-led or spaced name is listed whole and hashed;
        a name holding a newline is reported, not read, and the fetch is rc 3."""
        pw = self.d / f"ps/ensemble-debug-arraysa-{CLS}-20261210T120004Z"
        (pw / "debug").mkdir(parents=True)
        for name, raw in (("\tlead.txt", b"tab"), ("a b\tc.txt", b"sp")):
            (pw / "debug" / name).write_bytes(raw)
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 0, r.stdout[-400:])
        m = r.stdout.split("== MANIFEST", 1)[1]
        self.assertIn(f"{sha(b'tab')}\t3\tdebug/\tlead.txt\n", m)
        self.assertIn(f"{sha(b'sp')}\t2\tdebug/a b\tc.txt\n", m)
        (pw / "debug" / "x\ny.txt").write_bytes(b"nl")
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 3, r.stdout[-400:])
        self.assertIn("FETCH-ERROR a file name holds a newline", r.stdout)
        self.assertNotIn(sha(b"nl"), r.stdout)

    def test_a_failed_hash_is_rc_3(self):
        pw = self.d / f"ps/ensemble-debug-arraysa-{CLS}-20261210T120003Z"
        (pw / "debug").mkdir(parents=True)
        (pw / "debug/x.txt").write_text("x")
        real = shutil.which("sha256sum")
        fake_bin(self.d, "sha256sum", f'[ $# -eq 0 ] && [ -n "${{T_SHAFAIL:-}}" ] && exit 1; exec {real} "$@"')
        self.assertEqual(self.go("fetch", pw.name).returncode, 0)
        fake_bin(self.d, "sha256sum", f'[ $# -eq 0 ] && exit 1; exec {real} "$@"')
        r = self.go("fetch", pw.name)
        self.assertEqual(r.returncode, 3, r.stdout[-400:])
        self.assertIn("FETCH-ERROR sha256sum debug/x.txt", r.stdout)
        fake_bin(self.d, "sha256sum", f'[ $# -eq 0 ] && {{ echo "not-a-digest  -"; exit 0; }}; exec {real} "$@"')
        self.assertEqual(self.go("fetch", pw.name).returncode, 3)


class Shell(unittest.TestCase):
    def test_syntax(self):
        for f in ("sbatch_arrays_a.sh", "login_arrays_a.sh", "fetch_arrays_a.sh", "connect_arrays_a.sh"):
            r = subprocess.run(["bash", "-n", str(PKG_DIR / f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, f + r.stderr)


if __name__ == "__main__":
    import unittest.mock  # noqa: F401  (JobScript patches the environment through it)
    unittest.main()
