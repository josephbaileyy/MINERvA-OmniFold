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
                                 f"{fill.A0N}/make_readset.py", fill.PROT_CONFIG})
        self.assertEqual(len(rows), 9)
        self.assertIn("N_BOUND=9 ", text)
        self.assertIn("N_BOUND=9\n", (PKGD / "sbatch_potread.sh").read_text())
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

    def test_the_fill_validates_generated_files_with_the_readers_loaders(self):
        # read 2, new 8: an out-of-scope manifest row must stop the fill, not only the job
        keep = fill.readset_text
        fill.readset_text = lambda: keep().replace("/Data/Playlist1A/", "/MC/Playlist1A/", 1)
        try:
            with self.assertRaises(SystemExit) as cm:
                fill.main(["--check"])
            self.assertIn("fails the reader's loader", str(cm.exception))
        finally:
            fill.readset_text = keep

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
        fake_bin(self.d, "sacct", f'echo "sacct $*" >> {log}; [ -n "${{T_COV:-}}" ] && echo "9|cov2d_x|RUNNING"\n'
                                  f'[ -n "${{T_PRIOR:-}}" ] && echo "$T_PRIOR"; exit 0')
        fake_bin(self.d, "iris", 'echo "user x y z"; echo "m3246 x y 1 100000"; '
                                 'echo "m3246_g x y ${T_CUSED:-100} ${T_CALLOC:-1000}"')
        fake_bin(self.d, "lfs", 'echo "${T_FS:-/pscratch} ${T_KB:-1000} ${T_QUOTA:-21474836480} 32212254720 - 1 0 0 -"')
        fake_bin(self.d, "sbatch", f'''echo "sbatch $*" >> {log}
[ -n "${{T_SBFAIL:-}}" ] && exit 1
name=; q=; tl=; nn=; acct=; feat=; tres=
while [ $# -gt 0 ]; do case "$1" in -J) name=$2; shift ;; -q) q=$2; shift ;; -t) tl=$2; shift ;; -N) nn=$2; shift ;;
  -A) acct=$2; shift ;; -C) feat=$2; shift ;; --gpus-per-node=*) tres=" TresPerNode=gres/gpu:${{1#*=}}" ;; esac; shift; done
[ "$feat" = gpu ] && {{ q=gpu_$q; feat='gpu&a100'; }}   # Perlmutter's real read-back of -C gpu (receipt 3a52e673)
echo "JobId=401 JobName=$name Account=$acct QOS=$q JobState=PENDING Reason=Priority Requeue=0 NumNodes=$nn TimeLimit=$tl Features=$feat OverSubscribe=NO$tres" > {self.d}/job.401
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
        fo = fence if isinstance(fence, str) else json.dumps(FENCE_OK if fence is None else fence)
        e.update(PATH=f"{self.d}/bin:/usr/bin:/bin:/sbin", T_FENCE_OUT=fo)
        e.update(env)
        return subprocess.run(["bash", str(self.script), *args], capture_output=True, text=True, env=e, timeout=120,
                              stdin=subprocess.DEVNULL, preexec_fn=lambda: os.umask(0o022))   # so 0700 is the script's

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
        bsha = sha((pw / "bound.sha256").read_bytes())
        self.assertEqual(self.sbatches(), [
            f"sbatch --parsable -A m3246_g -C gpu --gpus-per-node=4 -q debug -t 00:30:00 -N 1 --exclusive --no-requeue -J eav139_potread "
            f"-o {pw}/logs/job-%j.out -e {pw}/logs/job-%j.err {pw}/job/sbatch_potread.sh {pw} {M} {bsha}"])
        self.assertEqual(oct(pw.stat().st_mode & 0o777), "0o700")
        self.assertIn("== iris m3246_g x y 100 1000\n", r.stdout)
        self.assertIn("401 Requeue=[0] (want 0; recorded", r.stdout)
        self.assertIn("401 OverSubscribe=[NO] (want NO; recorded)", r.stdout)
        self.assertEqual((pw / "job/sbatch_potread.sh").read_bytes(), (PKGD / "sbatch_potread.sh").read_bytes())
        self.assertEqual((pw / "job.jobid").read_text(), "401\n")
        self.assertEqual(r.stdout.rstrip().splitlines()[-2:], ["RELAYED tee_rc=0", f"SUBMITTED job=401 PW={pw}"])
        self.assertNotIn("scancel", self.calls())
        self.assertFalse((self.d / "ps/eav139-potread-submit.lock").exists())
        fl = [l for l in self.calls().splitlines() if l.startswith("fence ")]
        self.assertEqual(fl, [f"fence -I -B {pw}/deploy/wrapper/{fill.A0N}/job_fence_check.py --repo {pw}/deploy/wrapper "
                              f"--readset {pw}/deploy/wrapper/{PKG}/readset-potread.tsv"])
        self.assertEqual((pw / "logs/sbatch-line.txt").read_text().strip(), self.sbatches()[0])

    def test_the_queue_fence_runs_after_the_fence_check_and_just_before_sbatch(self):
        # read 1, finding 6: the A0-N scan takes minutes, so the queue and sacct fence is the last thing before sbatch
        r = self.go(M, "submit", "-")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        lines = self.calls().splitlines()
        sq = [i for i, l in enumerate(lines) if l == "squeue --me -h -o %i %T %l %D %j|"]
        sa = [i for i, l in enumerate(lines) if l.startswith("sacct ")]
        fc = [i for i, l in enumerate(lines) if l.startswith("fence ")]
        sb = [i for i, l in enumerate(lines) if l.startswith("sbatch ")]
        self.assertEqual((len(sq), len(sa), len(fc), len(sb)), (2, 2, 1, 1))
        self.assertTrue(sq[0] < sa[0] < fc[0] < sq[1] < sa[1] < sb[0], (sq, sa, fc, sb))
        self.assertEqual([l.split()[0] for l in lines[sq[1] + 1:sb[0]]], ["sacct"])

    def test_a_failing_fence_check_stops_before_sbatch(self):
        for fence, rc in (({**FENCE_OK, "hits": 1}, "0"), ({**FENCE_OK, "rows": 1817}, "0"),
                          ({**FENCE_OK, "read_mode_mismatch": ["/x"]}, "0"), ({**FENCE_OK, "protected_paths": 35}, "0"),
                          ({**FENCE_OK, "atime_hits_remaining": [["/x", "f"]]}, "0"),
                          ({"rows": 1818, "refused": "fence: protected hits (1)"}, "3"), (FENCE_OK, "3"),
                          ({**FENCE_OK, "hits": False}, "0"), ({**FENCE_OK, "rows": 1818.0}, "0"),
                          ({**FENCE_OK, "refused": "x"}, "0"),
                          (json.dumps(FENCE_OK)[:-1] + ', "hits": 0}', "0")):     # read 1: exact types, duplicate keys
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
        self.assert_stop(r, "a cov2d job is unended (start)")

    def test_any_earlier_potread_job_in_sacct_stops(self):
        # read 1, finding 8: one submit only; an ended run (any state) is a STOP too, and a near name is not
        for st in ("COMPLETED", "FAILED", "CANCELLED by 1", "PENDING"):
            r = self.go(M, "submit", "-", T_PRIOR=f"5|eav139_potread|{st}")
            self.assert_stop(r, f"an eav139_potread job is in sacct's last 14 days (start): 5|eav139_potread|{st}")
            self.assertEqual(os.listdir(self.d / "ps"), [])
            self.log.unlink()
        r = self.go(M, "submit", "-", T_PRIOR="5|eav139_potread_x|COMPLETED")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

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
        self.assertIn("fence ", self.calls())                  # the scan ran first; the queue fence is last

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
        self.assert_stop(r, "iris: the job's 0.5 node-h is above half the m3246_g balance")
        self.assertEqual(self.sbatches(), [])

    def test_an_unreadable_iris_stops(self):
        r = self.go(M, "submit", "-", T_CUSED="n/a")
        self.assert_stop(r, "iris:")
        self.assertEqual(self.sbatches(), [])

    def test_pscratch_headroom_is_gated(self):
        r = self.go(M, "submit", "-", T_QUOTA="1000000")
        self.assert_stop(r, "pscratch headroom")
        self.assertEqual(self.sbatches(), [])

    def test_a_quota_row_of_another_filesystem_or_non_numeric_stops(self):
        for env in ({"T_FS": "/global/homes"}, {"T_QUOTA": "20T"}, {"T_KB": "1k"}, {"T_KB": "1*0"}):
            r = self.go(M, "submit", "-", **env)
            self.assert_stop(r, "could not read the pscratch quota")
            self.assertEqual(self.sbatches(), [])
            self.clear()

    def test_a_malformed_bound_row_stops_even_at_nine_rows(self):
        # read 2, new 8: without --strict, 8 good rows and one malformed one pass sha256sum -c
        text = self.script.read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)]
        first = rows.splitlines(keepends=True)[0]
        self.script.write_text(text.replace(rows, rows.replace(first, "junk line\n", 1)))
        r = self.go(M, "submit", "-")
        self.assert_stop(r, "bound blobs differ")
        self.assertEqual(self.sbatches(), [])

    def test_a_bound_block_with_a_row_too_many_or_too_few_stops(self):
        text = self.script.read_text()
        rows = text[text.index(fill.BEGIN) + len(fill.BEGIN):text.index(fill.END)]
        first = rows.splitlines(keepends=True)[0]
        for new in (rows + first, rows.replace(first, "", 1)):
            self.script.write_text(text.replace(rows, new))
            r = self.go(M, "submit", "-")
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertRegex(r.stdout, r"STOP the BOUND block has (8|10) rows, not 9")
            self.assertEqual(self.sbatches(), [])
            self.clear()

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
        for out in ("Submitted batch job 401", "401;perlmutter", "401 402"):
            r = self.go(M, "submit", "-", T_SBOUT=out)
            self.assert_stop(r, f"sbatch printed [{out.strip()}], not a bare job id")
            self.assertIn("scancel -u josephrb -n eav139_potread\n", self.calls())
            self.clear()
            self.log.unlink()

    def test_read_back_refusals_cancel_the_job(self):
        for edit, why in (("s/Account=m3246_g/Account=m3246/", "job 401 is not eav139_potread on m3246_g"),
                          ("s/TimeLimit=00:30:00/TimeLimit=01:00:00/", "job 401's time limit is not 00:30:00"),
                          ("s/NumNodes=1/NumNodes=2/", "job 401 does not ask for exactly one node"),
                          ("s/$/ ArrayTaskId=0/", "job 401 is an array"),
                          ("s/QOS=gpu_debug/QOS=gpu_regular/", "job 401's QOS is not gpu_debug"),
                          ("s/QOS=gpu_debug/QOS=debug/", "job 401's QOS is not gpu_debug"),
                          ("s/QOS=gpu_debug/QOS=gpu_debug_1/", "job 401's QOS is not gpu_debug"),
                          ("s,TresPerNode=gres/gpu:4,TresPerNode=gres/gpu:1,", "job 401 does not hold four GPUs (TresPerNode)"),
                          ("s/ TresPerNode=[^ ]*//", "job 401 does not hold four GPUs (TresPerNode)"),
                          ("s/JobName=eav139_potread/JobName=other/", "job 401 is not eav139_potread on m3246_g"),
                          ("s/JobId=401/JobId=4011/", "job 401's record does not begin JobId=401"),
                          ("s/JobId=401/JobId=4011/; s/$/ Comment=restore JobId=401 /", "job 401's record does not begin JobId=401"),
                          ("s/JobId=401 /JobId=401 ArrayJobId=401 /", "job 401 is an array")):
            (self.d / "edit.401").write_text(edit + "\n")
            r = self.go(M, "submit", "-")
            self.assert_stop(r, why)
            self.assertIn("scancel 401\n", self.calls())
            self.clear()
            self.log.unlink()

    def test_the_read_back_refuses_a_cpu_account_and_a_missing_gpu_feature(self):
        # the GPU re-bind's planted cases (the director, 2026-12-16; D01 2026-12-17): a job that landed on the CPU
        # account, or whose Features is not exactly gpu or gpu&a100 (absent, cpu, empty, another feature, a longer value
        # or another order), is cancelled before SUBMITTED. Each edit replaces the WHOLE field of the real read-back.
        why_f = "job 401's Features is not gpu or gpu&a100"
        for edit, why in (("s/Account=m3246_g/Account=m3246/", "job 401 is not eav139_potread on m3246_g"),
                          ("s/ Features=[^ ]*//", why_f),
                          ("s/ Features=[^ ]*/ Features=cpu/", why_f),
                          ("s/ Features=[^ ]*/ Features=cpu\\&a100/", why_f),
                          ("s/ Features=[^ ]*/ Features=/", why_f),
                          ("s/ Features=[^ ]*/ Features=a100/", why_f),
                          ("s/ Features=[^ ]*/ Features=gpu\\&hbm80g/", why_f),
                          ("s/ Features=[^ ]*/ Features=gpu\\&a1000/", why_f),
                          ("s/ Features=[^ ]*/ Features=gpu\\&a100\\&hbm80g/", why_f),
                          ("s/ Features=[^ ]*/ Features=a100\\&gpu/", why_f),
                          ("s/ Features=[^ ]*/ Features=gpux/", why_f)):
            (self.d / "edit.401").write_text(edit + "\n")
            r = self.go(M, "submit", "-")
            self.assert_stop(r, why)
            self.assertIn("scancel 401\n", self.calls())
            self.assertNotIn("SUBMITTED", r.stdout)
            self.clear()
            self.log.unlink()

    def test_the_read_back_accepts_perlmutters_real_features_and_plain_gpu(self):
        # D01 (the director, 2026-12-17): Perlmutter reads -C gpu back as Features=gpu&a100 (power-predicate's T0
        # smoke, receipt 3a52e673 smoke-20261217T133037Z/s.out.txt:17). That exact string, and plain gpu, submit.
        r = self.go(M, "submit", "-")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn(" Features=gpu&a100 ", " " + (self.d / "job.401").read_text().strip() + " ")  # the fake is the real form
        self.assertRegex(r.stdout, r"401 records=1 JobId=401 .*Features=gpu&a100 ")
        self.assertEqual(r.stdout.rstrip().splitlines()[-1], f"SUBMITTED job=401 PW={self.pw()}")
        self.assertNotIn("scancel", self.calls())
        self.clear()
        self.log.unlink()
        (self.d / "edit.401").write_text("s/ Features=[^ ]*/ Features=gpu/\n")
        r = self.go(M, "submit", "-")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertRegex(r.stdout, r"401 records=1 JobId=401 .* Features=gpu ")
        self.assertEqual(r.stdout.rstrip().splitlines()[-1], f"SUBMITTED job=401 PW={self.pw()}")
        self.assertNotIn("scancel", self.calls())

    def test_a_read_back_with_two_records_stops(self):
        r = self.go(M, "submit", "-", T_SPLIT="401")
        self.assert_stop(r, "job 401 has 2 records, not one")
        self.assertIn("scancel 401\n", self.calls())

    def test_a_job_still_queued_after_the_cancel_is_reported(self):
        (self.d / "edit.401").write_text("s/QOS=gpu_debug/QOS=gpu_regular/\n")
        r = self.go(M, "submit", "-", T_STILLQ="1")
        self.assert_stop(r, "job 401's QOS is not gpu_debug")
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
                    {"SCONTROL_ALL": "1"}, {"SALLOC_ACCOUNT": "x"}, {"SRUN_CPUS_PER_TASK": "1"},
                    {"SLURM_CLUSTERS": "x"}, {"SLURM_CONF": "/x"}, {"BASH_ENV": "/x"}, {"ENV": "/x"}):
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
        B = "b" * 64
        for args, why in (((), "takes exactly <PW> <M> <BSHA>"), (("/x", M), "takes exactly <PW> <M> <BSHA>"),
                          (("/x", M, B, "y"), "takes exactly <PW> <M> <BSHA>"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z", "c" * 39, B), "M is not 40 hex"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z", M, "b" * 63), "BSHA is not 64 hex"),
                          (("/pscratch/sd/j/josephrb/eav139-f0-smoke-20261215T000000Z", M, B),
                           "PW [/pscratch/sd/j/josephrb/eav139-f0-smoke-20261215T000000Z] is not this package's"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z/..", M, B),
                           "PW [/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z/..] is not this package's"),
                          (("/pscratch/sd/j/josephrb/eav139-potread-20261215T000000Z", M, B), "PW is not a plain directory")):
            r = self.run_job(*args)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(f"STOP {why}", r.stdout)

    def test_an_inherited_pythonpath_is_unset_and_reported(self):
        r = self.run_job("/x", M, "b" * 64, PYTHONPATH="/opt/nersc/pymon")
        self.assertIn("inherited PYTHONPATH=[/opt/nersc/pymon]: unset before the setup", r.stdout)

    def test_bash_env_and_a_restart_stop_first(self):
        for env, why in (({"BASH_ENV": "/dev/null"}, "BASH_ENV or ENV is set"), ({"ENV": "/x"}, "BASH_ENV or ENV is set"),
                         ({"SLURM_RESTART_COUNT": "1"}, "SLURM_RESTART_COUNT=1 (a requeued run)")):
            r = self.run_job("/x", M, "b" * 64, **env)
            self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
            self.assertIn(f"STOP {why}", r.stdout)


class JobScriptInside(unittest.TestCase):
    """The job's checks past the PW regex, on a copy whose PW pattern and paths point at a temp dir (fake git; the
    real sha256sum). The copy stops at the conda step: no NERSC conda here."""

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="pot-job-")).resolve()
        self.pw = self.d / "eav139-potread-20261215T000000Z"
        w = self.pw / "deploy/wrapper"
        (w / "a").mkdir(parents=True)
        (self.pw / "logs").mkdir()
        rows = ""
        for i in range(9):
            (w / f"a/f{i}").write_text(f"{i}\n")
            rows += f"{sha(f'{i}'.encode() + bytes([10]))}  a/f{i}\n"
        (self.pw / "bound.sha256").write_text(rows)
        self.bsha = sha(rows.encode())
        fake_bin(self.d, "git", f'case "$3" in rev-parse) echo {M} ;; status) : ;; esac; exit 0')
        text = (PKGD / "sbatch_potread.sh").read_text()
        old = "[[ $PW =~ ^/pscratch/sd/j/josephrb/eav139-potread-[0-9]{8}T[0-9]{6}Z$ ]]"
        self.assertEqual(text.count(old), 1)
        text = text.replace(old, f"[[ $PW =~ ^{self.d}/eav139-potread-[0-9]{{8}}T[0-9]{{6}}Z$ ]]")
        for old in ("ENVP=/global/homes/j/josephrb/.conda/envs/root_6_28\n",
                    "CONDA_BIN=/global/common/software/nersc/pe/conda/24.10.0/Miniforge3-24.7.1-0/bin/conda\n"):
            self.assertEqual(text.count(old), 1)
            text = text.replace(old, old.split("=")[0] + f"={self.d}/absent\n")
        self.job = self.d / "job.sh"
        self.job.write_text(text)

    def tearDown(self):
        shutil.rmtree(self.d)

    def run_job(self, bsha=None, **env):
        e = {"PATH": f"{self.d}/bin:/usr/bin:/bin", "SLURM_JOB_ID": "401", **env}
        return subprocess.run(["bash", str(self.job), str(self.pw), M, bsha or self.bsha], capture_output=True,
                              text=True, env=e, timeout=60, stdin=subprocess.DEVNULL)

    def assert_stop(self, r, why):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(f"STOP {why}", r.stdout)

    def test_a_good_bound_list_reaches_the_conda_step_and_takes_the_run_lock(self):
        r = self.run_job()
        self.assert_stop(r, "the conda binary or the env prefix is missing")
        self.assertTrue((self.pw / "run.lock").is_dir())
        r = self.run_job()
        self.assert_stop(r, f"{self.pw}/run.lock exists or cannot be made")

    def test_an_existing_out_stops(self):
        (self.pw / "out").mkdir()
        r = self.run_job()
        self.assert_stop(r, f"{self.pw}/out exists (a second run of this job?)")

    def test_a_bound_list_changed_after_the_login_stops(self):
        r = self.run_job(bsha="0" * 64)
        self.assert_stop(r, "bound.sha256 is not the file the login bound")

    def test_a_bound_list_of_the_wrong_length_stops(self):
        rows = (self.pw / "bound.sha256").read_text().splitlines(keepends=True)
        (self.pw / "bound.sha256").write_text("".join(rows[:8]))
        r = self.run_job(bsha=sha("".join(rows[:8]).encode()))
        self.assert_stop(r, "bound.sha256 has 8 lines, not 9")

    def test_a_drifted_bound_file_stops(self):
        (self.pw / "deploy/wrapper/a/f3").write_text("x\n")
        r = self.run_job()
        self.assert_stop(r, "bound blobs differ")

    def test_an_improperly_formatted_bound_row_stops(self):
        rows = (self.pw / "bound.sha256").read_text().splitlines(keepends=True)
        rows[0] = "junk line\n"
        t = "".join(rows)
        (self.pw / "bound.sha256").write_text(t)
        r = self.run_job(bsha=sha(t.encode()))
        self.assert_stop(r, "bound blobs differ")                # --strict: a malformed row is a failure


if __name__ == "__main__":
    unittest.main()
