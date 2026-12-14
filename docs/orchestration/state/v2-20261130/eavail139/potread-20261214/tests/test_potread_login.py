#!/usr/bin/env python3
"""Tests of the POT_Total read's login step (local; no NERSC). Run: python3 -I -B tests/test_potread_login.py [-v]

login_potread.sh runs under bash with fake git, Slurm, iris and lfs; job_fence_check.py is canned here (the login
reads its JSON line and rc) and runs for real against this repo in Pins. The clone at M is a snapshot of the BOUND
files, and the login's BOUND block is the fill's, so the login's own `sha256sum -c` binds what it runs. Built from
the F0 login tests (lane/eav139-f0-launch-20261214). Each test asserts the exit code, the STOP that fired, the calls
the fakes record and the files written.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKGD = Path(__file__).resolve().parent.parent
REPO = PKGD.parents[5]
sys.path.insert(0, str(PKGD))
import fill_potread_pins as fill  # noqa: E402

PKG = PKGD.relative_to(REPO).as_posix()
# the A0-N fence reads committed objects and every tracked atime-named file, so it runs against a full checkout:
# this one, or (in a mutant mirror, which holds only the package and its bound files) the live checkout the runner
# names; job_fence_check.py and make_readset.py are never mutated
FENCE_REPO = Path(os.environ.get("POTREAD_LIVE_REPO") or REPO)
M = "c" * 40
TS_RE = r"[0-9]{8}T[0-9]{6}Z"
FENCE_OK = {"atime_agreed": [], "atime_files": 361, "atime_hits_remaining": [], "hits": 0, "protected_paths": 36,
            "read_mode_mismatch": [], "rows": 1818, "root_traversed": "/pscratch/sd/j/josephrb"}


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def fake_bin(d: Path, name: str, body: str) -> None:
    (d / "bin").mkdir(exist_ok=True)
    p = d / "bin" / name
    p.write_text("#!/bin/bash\n" + body + "\n")
    p.chmod(0o755)


class Pins(unittest.TestCase):
    def test_fill_check_is_clean(self):
        r = subprocess.run([sys.executable, "-B", str(PKGD / "fill_potread_pins.py"), "--check"],
                           capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_fill_check_refuses_a_missing_launcher_and_a_crlf_login(self):
        d = Path(tempfile.mkdtemp(prefix="pot-fill-")).resolve()
        saved = fill.LOGIN, fill.CONNECT
        try:
            fill.CONNECT = d / "connect_potread.sh"
            with self.assertRaises(SystemExit) as e:
                fill.main(["--check"])
            self.assertIn("no connect_potread.sh", str(e.exception))
            fill.CONNECT = saved[1]
            crlf = d / "login_potread.sh"
            crlf.write_bytes(saved[0].read_bytes().replace(b"\n", b"\r\n"))
            fill.LOGIN = crlf
            try:
                rc = fill.main(["--check"])
            except SystemExit:
                rc = "exit"
            self.assertNotEqual(rc, 0)
        finally:
            fill.LOGIN, fill.CONNECT = saved
            shutil.rmtree(d)

    def test_the_bound_block_covers_the_reader_job_inputs_and_fence(self):
        text = (PKGD / "login_potread.sh").read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
        names = {r.split("  ", 1)[1] for r in rows}
        self.assertEqual(names, {f"{PKG}/pot_meta_sum.py", f"{PKG}/sbatch_potread.sh", f"{PKG}/readset-potread.tsv",
                                 f"{PKG}/expected-u.json", fill.MANIFEST, fill.POTCHECK, f"{fill.A0N}/job_fence_check.py",
                                 f"{fill.A0N}/make_readset.py", fill.PROT_CONFIG, "setup_salloc_env.sh"})
        for r in rows:
            h, f = r.split("  ", 1)
            self.assertEqual(h, sha((REPO / f).read_bytes()), f)

    def test_the_real_fence_passes_the_committed_readset(self):
        r = subprocess.run([sys.executable, "-I", "-B", str(FENCE_REPO / fill.A0N / "job_fence_check.py"), "--repo",
                            str(FENCE_REPO), "--readset", str(PKGD / "readset-potread.tsv")], capture_output=True, text=True, timeout=600)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        d = json.loads(r.stdout)
        self.assertEqual((d["hits"], d["rows"], d["protected_paths"], d["read_mode_mismatch"]), (0, 1818, 36, []))

    def test_the_real_fence_refuses_a_protected_path(self):
        d = Path(tempfile.mkdtemp(prefix="pot-fence-")).resolve()
        try:
            prot = json.loads((FENCE_REPO / fill.PROT_CONFIG).read_text())["cov2d_protected_paths"][0].rstrip("/")
            rs = d / "rs.tsv"
            rs.write_text("path\tread_mode\n" + f"{prot}/x.root\tplain\n")
            r = subprocess.run([sys.executable, "-I", "-B", str(FENCE_REPO / fill.A0N / "job_fence_check.py"), "--repo",
                                str(FENCE_REPO), "--readset", str(rs)], capture_output=True, text=True, timeout=600)
            self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
            self.assertIn("refused", json.loads(r.stdout))
        finally:
            shutil.rmtree(d)

    def test_the_login_names_only_its_own_job(self):
        t = (PKGD / "login_potread.sh").read_text()
        self.assertIn("NAME_RE='^eav139_potread$'", t)
        self.assertIn("J=eav139_potread\n", t)


class Login(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pot-login-")).resolve()
        (self.d / "ps").mkdir()
        self.log = self.d / "calls.log"
        self.make_src()
        log = self.log
        fake_bin(self.d, "git", f'''echo "git $*" >> {log}
if [ "$1" = clone ]; then mkdir -p "$4"; (cd {self.d}/src && tar cf - .) | (cd "$4" && tar xf -); exit ${{T_CLONE_RC:-0}}; fi
dir=$2; shift 2
case "$1" in
  checkout) echo "$4" > "$dir/.head" ;;
  rev-parse) cat "$dir/.head" ;;
  status) [ -n "${{T_DIRTY:-}}" ] && echo " M x" ;;
esac
exit 0''')
        fake_bin(self.d, "squeue", f'''echo "squeue $*" >> {log}
case "$*" in *" -n "*) [ -n "${{T_STILLQ:-}}" ] && echo "401 eav139_potread PENDING"; exit 0 ;; esac
case "$*" in *--start*) echo "1 PENDING Priority 2026-12-15T00:00:00"; exit 0 ;; esac
[ "$*" = "--me -h -o %i %T %l %D %j|" ] || {{ echo "unexpected squeue $*" >&2; exit 9; }}
[ -n "${{T_QUEUED:-}}" ] && echo "1 R 1:00 1 $T_QUEUED|"
[ -n "${{T_QROWS:-}}" ] && printf '%b\\n' "$T_QROWS" | sed 's/$/|/'
[ -n "${{T_QRAW:-}}" ] && printf '%b\\n' "$T_QRAW"
if [ -n "${{T_QLATE:-}}" ]; then [ -f {self.d}/sq.seen ] && printf '%b\\n' "$T_QLATE" | sed 's/$/|/'; touch {self.d}/sq.seen; fi
exit ${{T_SQ_RC:-0}}''')
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV:-}}" ] && echo "9|cov2d_x|RUNNING"; exit 0')
        fake_bin(self.d, "iris", 'echo "user x y z"; echo "m3246 x y ${T_CUSED:-100} ${T_CALLOC:-1000}"; '
                                 'echo "m3246_g x y 1 1"')
        fake_bin(self.d, "lfs", 'echo "/pscratch ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
[ -n "${{T_SBFAIL:-}}" ] && exit 1
name=; q=; tl=; nn=; acct=; feat=
while [ $# -gt 0 ]; do case "$1" in -J) name=$2; shift ;; -q) q=$2; shift ;; -t) tl=$2; shift ;; -N) nn=$2; shift ;;
  -A) acct=$2; shift ;; -C) feat=$2; shift ;; esac; shift; done
echo "JobId=401 JobName=$name Account=$acct QOS=$q JobState=PENDING Reason=Priority NumNodes=$nn TimeLimit=$tl Features=$feat" > {self.d}/job.401
echo ${{T_SBOUT:-401}}''')
        fake_bin(self.d, "scontrol", f'''echo "scontrol $*" >> {log}
if [ "$1" = show ]; then rec=$(cat {self.d}/job.$3) || exit 1
  [ -f {self.d}/edit.$3 ] && rec=$(sed -f {self.d}/edit.$3 <<< "$rec"); echo "$rec"; [ "${{T_SPLIT:-}}" = "$3" ] && echo "$rec"; fi
exit 0''')
        fake_bin(self.d, "scancel", f'echo "scancel $*" >> {log}; exit 0')
        fake_bin(self.d, "hostname", "echo login01")
        fake_bin(self.d, "date", '[ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && [ -n "${T_DATELIE:-}" ] && { /bin/date "$@"; exit 1; }\n'
                                  '[ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && [ -n "${T_DATEJUNK:-}" ] && { echo junk; exit 0; }\n'
                                  '[ -n "${T_DATEFAIL:-}" ] && [ "$*" = "-u +%Y%m%dT%H%M%SZ" ] && exit 1; exec /bin/date "$@"')
        fake_bin(self.d, "cp", '/bin/cp "$@" || exit $?\n'
                               '[ -n "${T_CPTAMPER:-}" ] && [[ "${@: -1}" == */job/sbatch_potread.sh ]] && echo "# x" >> "${@: -1}"\n'
                               'exit 0')
        fake_bin(self.d, "fakepy", f'''echo "py PYTHONPATH=${{PYTHONPATH-unset}} $*" >> {log}
case "$*" in
  *job_fence_check.py*) echo "fence $*" >> {log}; printf '%s\\n' "$T_FENCE_OUT"; exit ${{T_FENCE_RC:-0}} ;;
esac
exec {sys.executable} "$@"''')

    def make_src(self):
        src = self.d / "src"
        text = (PKGD / "login_potread.sh").read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)].splitlines()
        for f in (r.split("  ", 1)[1] for r in rows):
            (src / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(REPO / f, src / f)
        for old, new in (("P=/pscratch/sd/j/josephrb\n", f"P={self.d}/ps\n"),
                         ("PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3", f"PYL={self.d}/bin/fakepy")):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, new)
        self.script = self.d / "login.sh"
        self.script.write_text(text)

    def tearDown(self):
        shutil.rmtree(self.d)

    def go(self, *args, fence=None, **env):
        e = {k: v for k, v in os.environ.items() if k != "ENS_DRY_RUN" and not k.startswith(
            ("SBATCH_", "SLURM_", "SQUEUE_", "SACCT_", "SCANCEL_", "SCONTROL_", "PYTHON"))}
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_FENCE_OUT=json.dumps(FENCE_OK if fence is None else fence))
        e.update(env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120,
                              stdin=subprocess.DEVNULL)

    def calls(self):
        return self.log.read_text() if self.log.exists() else ""

    def sbatches(self):
        return [l for l in self.calls().splitlines() if l.startswith("sbatch ")]

    def pw(self):
        pws = [p for p in (self.d / "ps").iterdir() if re.fullmatch(rf"eav139-potread-{TS_RE}", p.name)]
        self.assertEqual(len(pws), 1, pws)
        return pws[0]

    def clear(self):
        for p in (self.d / "ps").iterdir():
            shutil.rmtree(p)
        for p in self.d.glob("edit.*"):
            p.unlink()

    def assert_stop(self, r, text):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP {text}", r.stdout + r.stderr)

    # ---------------------------------------------------------------- the submit
    def test_submit_sends_the_one_job_and_publishes_last(self):
        r = self.go(M, "submit", "-")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pw = self.pw()
        self.assertEqual(self.sbatches(), [
            f"sbatch --parsable -A m3246 -C cpu -q debug -t 00:30:00 -N 1 --exclusive --no-requeue -J eav139_potread "
            f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job/sbatch_potread.sh {pw} {M}"])
        self.assertEqual((pw / "job/sbatch_potread.sh").read_bytes(), (PKGD / "sbatch_potread.sh").read_bytes())
        self.assertEqual((pw / "job.jobid").read_text(), "401\n")
        self.assertEqual(r.stdout.rstrip().splitlines()[-2:], ["RELAYED tee_rc=0", f"SUBMITTED job=401 PW={pw}"])
        self.assertNotIn("scancel", self.calls())
        self.assertFalse((self.d / "ps/eav139-potread-submit.lock").exists())
        fl = [l for l in self.calls().splitlines() if l.startswith("fence ")]
        self.assertEqual(fl, [f"fence -I -B {pw}/deploy/wrapper/{fill.A0N}/job_fence_check.py --repo {pw}/deploy/wrapper "
                              f"--readset {pw}/deploy/wrapper/{PKG}/readset-potread.tsv"])
        self.assertEqual((pw / "logs/sbatch-line.txt").read_text().strip(), self.sbatches()[0])

    def test_the_fence_check_runs_after_the_queue_fence_and_just_before_sbatch(self):
        r = self.go(M, "submit", "-")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = self.calls().splitlines()
        sq = [i for i, l in enumerate(lines) if l == "squeue --me -h -o %i %T %l %D %j|"]
        fc = [i for i, l in enumerate(lines) if l.startswith("fence ")]
        sb = [i for i, l in enumerate(lines) if l.startswith("sbatch ")]
        self.assertEqual(len(sq), 2)
        self.assertTrue(sq[1] < fc[0] < sb[0], (sq, fc, sb))
        self.assertFalse(any(l.startswith(("scontrol", "iris", "cp ")) for l in lines[fc[0] + 1:sb[0]]))

    def test_a_failing_fence_check_stops_before_sbatch(self):
        for fence, rc in (({**FENCE_OK, "hits": 1}, "0"), ({**FENCE_OK, "rows": 1817}, "0"),
                          ({**FENCE_OK, "read_mode_mismatch": ["/x"]}, "0"), ({**FENCE_OK, "protected_paths": 35}, "0"),
                          ({**FENCE_OK, "atime_hits_remaining": [["/x", "f"]]}, "0"),
                          ({"rows": 1818, "refused": "fence: protected hits (1)"}, "3"), (FENCE_OK, "3")):
            r = self.go(M, "submit", "-", fence=fence, T_FENCE_RC=rc)
            self.assert_stop(r, "job_fence_check did not pass on the bound readset")
            self.assertEqual(self.sbatches(), [])
            self.assertNotIn("scancel", self.calls())
            self.assertFalse((self.d / "ps/eav139-potread-submit.lock").exists())
            self.clear()

    def test_an_inherited_pythonpath_never_reaches_python(self):
        r = self.go(M, "submit", "-", PYTHONPATH="/opt/nersc/pymon")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("login env: PYTHONPATH=[/opt/nersc/pymon]", r.stdout)
        py = [l for l in self.calls().splitlines() if l.startswith("py ")]
        self.assertTrue(py)
        self.assertTrue(all(l.startswith("py PYTHONPATH=unset ") for l in py), py)

    def test_bound_drift_stops(self):
        (self.d / "src" / PKG / "pot_meta_sum.py").write_text("# changed\n")
        r = self.go(M, "submit", "-")
        self.assert_stop(r, "bound blobs differ")
        self.assertEqual(self.sbatches(), [])

    def test_a_drifted_readset_or_expected_table_stops(self):
        for f in ("readset-potread.tsv", "expected-u.json"):
            p = self.d / "src" / PKG / f
            keep = p.read_bytes()
            p.write_bytes(keep + b"\n")
            r = self.go(M, "submit", "-")
            self.assert_stop(r, "bound blobs differ")
            p.write_bytes(keep)
            self.clear()

    def test_a_dirty_wrapper_stops(self):
        r = self.go(M, "submit", "-", T_DIRTY="1")
        self.assert_stop(r, "the wrapper is not clean at M")

    def test_a_failed_clone_stops(self):
        r = self.go(M, "submit", "-", T_CLONE_RC="128")
        self.assert_stop(r, "clone")
        self.assertEqual(self.sbatches(), [])

    def test_an_eav139_potread_job_in_the_queue_stops(self):
        r = self.go(M, "submit", "-", T_QUEUED="eav139_potread")
        self.assert_stop(r, "an eav139_potread job is queued or running (start)")
        self.assertEqual(os.listdir(self.d / "ps"), [])

    def test_an_unended_cov2d_job_stops(self):
        r = self.go(M, "submit", "-", T_COV="1")
        self.assert_stop(r, "a cov2d job is unended")

    def test_a_foreign_live_job_not_exempt_stops(self):
        r = self.go(M, "submit", "-", T_QROWS="777 R 1:00 1 other_lane")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:other_lane")
        self.assertEqual(list((self.d / "ps").iterdir()), [])

    def test_exempt_pairs_pass_the_fence_by_id_and_name(self):
        rows = "777 R 1:00 1 other_lane\\n888_[0-4%5] PENDING 1:00 1 arr_lane\\n999_3 R 1:00 1 one_task"
        r = self.go(M, "submit", "777:other_lane,888:arr_lane,999_3:one_task", T_QROWS=rows)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        for x in ("777 other_lane", "888_[0-4%5] arr_lane", "999_3 one_task"):
            self.assertIn(f"exempt by the cov2d ack: {x}", r.stdout)
        self.assertEqual(len(self.sbatches()), 1)

    def test_an_exempt_id_with_another_name_does_not_pass(self):
        r = self.go(M, "submit", "777:other_lane", T_QROWS="777 R 1:00 1 renamed")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 777:renamed")

    def test_a_task_entry_covers_that_task_only(self):
        r = self.go(M, "submit", "999_3:one_task", T_QROWS="999_4 R 1:00 1 one_task")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (start): 999_4:one_task")

    def test_a_name_with_spaces_or_a_trailing_space_is_never_cut(self):
        for row, left in (("777 R 1:00 1 other_lane extra", "777:other_lane extra"),
                          ("777 R 1:00 1 other_lane ", "777:other_lane ")):
            r = self.go(M, "submit", "777:other_lane", T_QROWS=row)
            self.assert_stop(r, f"a job of ours is pending or running and not exempt (start): {left}")
            self.assertEqual(self.sbatches(), [])

    def test_a_queue_row_without_its_end_mark_stops(self):
        r = self.go(M, "submit", "-", T_QRAW="777 R 1:00 1 other_lane")
        self.assert_stop(r, "squeue printed a row without its end mark (start): 777")

    def test_squeue_failure_stops(self):
        r = self.go(M, "submit", "-", T_SQ_RC="1")
        self.assert_stop(r, "squeue failed (start)")

    def test_the_queue_fence_runs_again_just_before_sbatch(self):
        r = self.go(M, "submit", "-", T_QLATE="778 PENDING 1:00 1 late_lane")
        self.assert_stop(r, "a job of ours is pending or running and not exempt (before sbatch): 778:late_lane")
        self.assertEqual(self.sbatches(), [])
        self.assertNotIn("scancel", self.calls())
        self.assertNotIn("fence ", self.calls())

    def test_an_eav139_potread_job_queued_after_the_start_stops_before_sbatch(self):
        r = self.go(M, "submit", "-", T_QLATE="779 PENDING 0:30 1 eav139_potread")
        self.assert_stop(r, "an eav139_potread job is queued or running (before sbatch)")
        self.assertEqual(self.sbatches(), [])
        self.assertNotIn("scancel", self.calls())

    def test_the_balance_is_gated_at_exactly_half(self):
        r = self.go(M, "submit", "-", T_CUSED="999.0")              # balance 1.0: 0.5 is exactly half
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.clear()
        self.log.unlink()
        r = self.go(M, "submit", "-", T_CUSED="999.1")
        self.assert_stop(r, "iris: the job's 0.5 node-h is above half the m3246 balance")
        self.assertEqual(self.sbatches(), [])

    def test_an_unreadable_iris_stops(self):
        r = self.go(M, "submit", "-", T_CUSED="n/a")
        self.assert_stop(r, "iris:")
        self.assertEqual(self.sbatches(), [])

    def test_pscratch_headroom_is_gated(self):
        r = self.go(M, "submit", "-", T_QUOTA="1000000")
        self.assert_stop(r, "pscratch headroom")
        self.assertEqual(self.sbatches(), [])

    def test_a_tampered_job_script_copy_stops(self):
        r = self.go(M, "submit", "-", T_CPTAMPER="1")
        self.assert_stop(r, "the job script copy is not the bound one")
        self.assertEqual(self.sbatches(), [])

    def test_a_failed_sbatch_cancels_by_name(self):
        r = self.go(M, "submit", "-", T_SBFAIL="1")
        self.assert_stop(r, "sbatch")
        self.assertIn("scancel -u josephrb -n eav139_potread\n", self.calls())
        self.assertIn("cancelled ids=[] names=[eav139_potread]", (self.pw() / "logs/cancel.txt").read_text())
        self.assertFalse((self.d / "ps/eav139-potread-submit.lock").exists())

    def test_an_sbatch_that_prints_no_id_stops_and_cancels(self):
        r = self.go(M, "submit", "-", T_SBOUT="Submitted batch job 401")
        self.assert_stop(r, "sbatch printed [Submitted batch job 401]")
        self.assertIn("scancel -u josephrb -n eav139_potread\n", self.calls())

    def test_read_back_refusals_cancel_the_job(self):
        for edit, why in (("s/Account=m3246/Account=m3246_g/", "job 401 is not eav139_potread on m3246"),
                          ("s/TimeLimit=00:30:00/TimeLimit=01:00:00/", "job 401's time limit is not 00:30:00"),
                          ("s/NumNodes=1/NumNodes=2/", "job 401 does not ask for exactly one node"),
                          ("s/$/ ArrayTaskId=0/", "job 401 is an array"),
                          ("s/QOS=debug/QOS=regular/", "job 401's QOS is not debug"),
                          ("s/JobName=eav139_potread/JobName=other/", "job 401 is not eav139_potread on m3246")):
            (self.d / "edit.401").write_text(edit + "\n")
            r = self.go(M, "submit", "-")
            self.assert_stop(r, why)
            self.assertIn("scancel 401\n", self.calls())
            self.clear()
            self.log.unlink()

    def test_a_read_back_with_two_records_stops(self):
        r = self.go(M, "submit", "-", T_SPLIT="401")
        self.assert_stop(r, "job 401 has 2 records, not one")
        self.assertIn("scancel 401\n", self.calls())

    def test_a_job_still_queued_after_the_cancel_is_reported(self):
        (self.d / "edit.401").write_text("s/QOS=debug/QOS=regular/\n")
        r = self.go(M, "submit", "-", T_STILLQ="1")
        self.assert_stop(r, "job 401's QOS is not debug")
        self.assertIn("CANCEL FAILED ids=[401]", r.stdout)
        self.assertIn("still queued=[401 eav139_potread PENDING]", (self.pw() / "logs/cancel.txt").read_text())

    def test_a_held_submit_lock_stops_and_is_left_in_place(self):
        (self.d / "ps/eav139-potread-submit.lock").mkdir()
        r = self.go(M, "submit", "-")
        self.assert_stop(r, f"the submit lock {self.d}/ps/eav139-potread-submit.lock exists")
        self.assertNotIn("squeue", self.calls())
        self.assertTrue((self.d / "ps/eav139-potread-submit.lock").is_dir())

    def test_a_failed_date_stops_before_any_write(self):
        for env, why in (({"T_DATEFAIL": "1"}, "date gave []"), ({"T_DATELIE": "1"}, "date gave ["),
                         ({"T_DATEJUNK": "1"}, "date gave [junk]")):
            r = self.go(M, "submit", "-", **env)
            self.assert_stop(r, why)
            self.assertEqual(os.listdir(self.d / "ps"), [])
            self.assertEqual(self.calls(), "")

    # ---------------------------------------------------------------- arguments and environment
    def test_argument_refusals(self):
        for args, why in (((M,), "mode must be submit"), ((M, "smoke", "-"), "mode must be submit"),
                          ((M, "submit"), "usage"), ((M, "submit", "-", "x"), "usage"),
                          (("c" * 39, "submit", "-"), "M is not 40 hex"), (("C" * 40, "submit", "-"), "M is not 40 hex"),
                          *(((M, "submit", x), "EXEMPT is not")
                            for x in ("", "123:x,", ",123:x", "123:x 456:y", "123", "x:abc", "123:x,,456:y", "123_[0-4]:x")),
                          ((M, "submit", "123:other,456:eav139_b3p"), "EXEMPT may not exempt")):
            r = self.go(*args)
            self.assert_stop(r, why)
            self.assertEqual(self.calls(), "")

    def test_dry_run_and_slurm_variables_stop_first(self):
        for env in ({"ENS_DRY_RUN": "1"}, {"SBATCH_ACCOUNT": "x"}, {"SLURM_JOB_ID": "1"}, {"SQUEUE_STATES": "RUNNING"},
                    {"SQUEUE_FORMAT": "%i"}, {"SACCT_FORMAT": "JobID"}, {"SCANCEL_STATE": "RUNNING"},
                    {"SCONTROL_ALL": "1"}, {"SALLOC_ACCOUNT": "x"}, {"SRUN_CPUS_PER_TASK": "1"}):
            r = self.go(M, "submit", "-", **env)
            self.assertEqual(r.returncode, 2)
            self.assertEqual(self.calls(), "")


class JobScript(unittest.TestCase):
    """sbatch_potread.sh's own refusals, before any setup (no NERSC needed for these)."""

    def run_job(self, *args, **env):
        e = {"PATH": "/usr/bin:/bin", **env}
        return subprocess.run(["bash", str(PKGD / "sbatch_potread.sh"), *args], capture_output=True, text=True, env=e,
                              timeout=60, stdin=subprocess.DEVNULL)

    def test_refusals(self):
        for args, why in (((), "takes exactly <PW> <M>"), (("/x", M, "y"), "takes exactly <PW> <M>"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z", "c" * 39), "M is not 40 hex"),
                          (("/pscratch/sd/j/josephrb/eav139-f0-smoke-20261215T000000Z", M),
                           "PW [/pscratch/sd/j/josephrb/eav139-f0-smoke-20261215T000000Z] is not this package's"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z/..", M),
                           "PW [/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z/..] is not this package's"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z", M), "PW is not a plain directory")):
            r = self.run_job(*args)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(f"STOP {why}", r.stdout)

    def test_an_inherited_pythonpath_is_unset_and_reported(self):
        r = self.run_job("/x", M, PYTHONPATH="/opt/nersc/pymon")
        self.assertIn("inherited PYTHONPATH=[/opt/nersc/pymon]: unset before the setup", r.stdout)


if __name__ == "__main__":
    unittest.main()
