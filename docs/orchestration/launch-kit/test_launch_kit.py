#!/usr/bin/env python3
"""Tests for launch-kit on the example package and specification requirements."""
from __future__ import annotations

import contextlib
import io
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from pathlib import Path
from unittest import mock

KIT_DIR = Path(__file__).resolve().parent
if str(KIT_DIR) not in sys.path:
    sys.path.insert(0, str(KIT_DIR))
import kit_test_support as kts  # noqa: E402
import launch_kit  # noqa: E402

EXAMPLE_DIR = KIT_DIR / "example"
EXAMPLE_PKG = EXAMPLE_DIR / "package.txt"
REPO_ROOT = launch_kit.find_repo_root(KIT_DIR)

SharedExampleLauncherTests = kts.make_shared_launcher_tests(EXAMPLE_PKG, repo_root=REPO_ROOT)


def _whole_run(
    h: kts.StandInHarness,
    pkg_src_in_repo: Path,
    m: str,
    spec: launch_kit.PackageSpec,
    *,
    wrong_job_arg: bool = False,
    fail_after_main: bool = False,
    while_waiting=None,
) -> Path:
    """Run deploy -> submit -> fetch with live ssh exec + Slurm + job script; return fetched result.txt path.
    With while_waiting the submitted job waits, and while_waiting(job id) starts it."""
    h.hold_jobs(while_waiting is not None)
    h.install_package_copy(pkg_src_in_repo, spec, rewrite_scripts=True)
    if wrong_job_arg:
        t = h.login_copy.read_text(encoding="utf-8")
        right = '"$DEPLOY_FOLDER" "$M" "$WORK_FOLDER" "$ROWS_PER_NODE"'
        assert t.count(right) == 1
        t = t.replace(right, '"$DEPLOY_FOLDER" "$MODE" "$WORK_FOLDER" "$ROWS_PER_NODE"')
        h.login_copy.write_text(t, encoding="utf-8")
        c = h.launcher_copy.read_text(encoding="utf-8")
        c = re.sub(r"^SL_SHA=.*$", f"SL_SHA={kts.sha(t.encode())}", c, flags=re.M)
        h.launcher_copy.write_text(c, encoding="utf-8")
    if fail_after_main:
        # Inject failure after main work in the committed repo copy at M before deploy clones it
        jb = h.src / "docs/orchestration/launch-kit/example/job.sh"
        last = "# Last step: write the final result.\n"
        assert jb.read_text(encoding="utf-8").count(last) == 1
        jb.write_text(jb.read_text(encoding="utf-8").replace(last, "exit 5\n" + last), encoding="utf-8")
        launch_kit.generate_or_check(pkg_src_in_repo / "package.txt", check=False)
        kts.git(h.src, "add", "-A")
        kts.git(h.src, "commit", "-q", "-m", "inject post-main-work failure")
        m = kts.git(h.src, "rev-parse", "HEAD").stdout.strip()
        h.install_package_copy(pkg_src_in_repo, spec, rewrite_scripts=True)

    modes = {md.name: md for md in spec.modes}
    h.set_ssh_mode("exec")

    # 1. deploy
    dep = modes["deploy"]
    dep_tok = f"{dep.family}20261224T120000Z"
    h.write_window_blocks(h.make_window_block(dep_tok, families=dep.job))
    rc, out = h.run_launcher(dep_tok, "deploy", m)
    if rc != 0:
        raise AssertionError(f"deploy failed (rc={rc}): {out}")
    dep_out = next(h.out.glob("deploy-*"))
    if "DEPLOY-OK" not in (dep_out / "s.out.txt").read_text(encoding="utf-8"):
        raise AssertionError("deploy did not record DEPLOY-OK")

    # 2. submit
    sub = modes["submit"]
    sub_tok = f"{sub.family}20261224T120001Z"
    h.write_window_blocks(h.make_window_block(sub_tok, families=sub.job))
    rc, out = h.run_launcher(sub_tok, "submit", m)
    if rc != 0:
        raise AssertionError(f"submit failed (rc={rc}): {out}")
    sub_out = next(h.out.glob("submit-*"))
    sub_stdout = (sub_out / "s.out.txt").read_text(encoding="utf-8")
    jm = re.search(r"SUBMITTED JobId=(\d+)", sub_stdout)
    if not jm or "SUBMIT-OK" not in sub_stdout:
        raise AssertionError(f"submit did not submit job cleanly: {sub_stdout}")
    job_id = jm.group(1)
    if while_waiting:
        while_waiting(job_id)

    # 3. fetch
    fet = modes["fetch"]
    fet_tok = f"{fet.family}20261224T120002Z"
    h.write_window_blocks(h.make_window_block(fet_tok, families=fet.job))
    rc, out = h.run_launcher(fet_tok, "fetch", job_id)
    if rc != 0 or "FETCH-PASS:" not in out:
        raise AssertionError(f"fetch failed (rc={rc}): {out}")
    fet_out = next(h.out.glob("fetch-*"))
    ferr = (fet_out / "fetch.err.txt").read_text(encoding="utf-8")
    if "|COMPLETED|0:0|" not in ferr:
        raise AssertionError(f"job did not complete with 0:0 in sacct: {ferr}")
    res = fet_out / "root" / spec.scalars["work_folder"] / "result.txt"
    if not res.is_file():
        raise AssertionError(f"missing fetched result.txt: {res}")
    return res


class WholeRunAndKitTests(unittest.TestCase):
    def test_whole_run_works(self):
        h = kts.StandInHarness("lk-full-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            res = _whole_run(h, pkg_dst, m, spec)
            self.assertEqual(res.read_text(encoding="utf-8"), f"RESULT commit={m} rows=2 status=OK\n")
        finally:
            h.cleanup()

    def test_whole_run_fails_on_wrong_job_arg(self):
        h = kts.StandInHarness("lk-badarg-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            with self.assertRaisesRegex(AssertionError, "job did not complete with 0:0"):
                _whole_run(h, pkg_dst, m, spec, wrong_job_arg=True)
        finally:
            h.cleanup()

    def test_whole_run_fails_after_main_work(self):
        h = kts.StandInHarness("lk-failmain-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            with self.assertRaisesRegex(AssertionError, "job did not complete with 0:0"):
                _whole_run(h, pkg_dst, m, spec, fail_after_main=True)
        finally:
            h.cleanup()

    def test_whole_run_with_a_job_that_waits(self):
        h = kts.StandInHarness("lk-wait-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            work = h.remote_base / spec.scalars["work_folder"]

            def between(jid: str) -> None:
                q = subprocess.run([str(h.bin / "squeue"), "--me", "-h", "-o", "%i %j"], capture_output=True, text=True, check=True).stdout
                self.assertEqual(q, f"{jid} ex_proton\n")
                self.assertEqual(list(work.iterdir()), [], "the job ran before it was started")
                self.assertEqual(h.start_job(jid), (0, ""))
                self.assertEqual(h.start_job(jid)[0], 2, "a job started twice")

            res = _whole_run(h, pkg_dst, m, spec, while_waiting=between)
            self.assertEqual(res.read_text(encoding="utf-8"), f"RESULT commit={m} rows=2 status=OK\n")
        finally:
            h.cleanup()

    def _sbatch(self, h, *args: str) -> str:
        r = subprocess.run([str(h.jbin / "sbatch"), "--parsable", *args], capture_output=True, text=True, check=True, cwd=h.d)
        return r.stdout.strip()

    def _sacct(self, h, jid: str) -> list[str]:
        return subprocess.run([str(h.bin / "sacct"), "-j", jid], capture_output=True, text=True, check=True).stdout.split("|")[2:4]

    def test_slurm_standin_holds_and_releases_a_job(self):
        h = kts.StandInHarness("lk-hold-")
        try:
            scr = h.d / "job.sh"
            scr.write_text('echo first > "$1"\n')
            for hold in ("--hold", "-H"):
                with self.subTest(option=hold):
                    out = h.d / f"out{hold}"
                    jid = self._sbatch(h, hold, str(scr), str(out))
                    self.assertEqual(h.start_job(jid), (2, f"start: job {jid} is PENDING (JobHeldUser)\n"))
                    self.assertFalse(out.exists())
                    subprocess.run([str(h.bin / "scontrol"), "release", jid], check=True)
                    self.assertFalse(out.exists(), "a release is no start")
                    scr.write_text('echo changed > "$1"\n')   # after sbatch: Slurm runs what it was given
                    self.assertEqual(h.start_job(jid), (0, ""))
                    self.assertEqual((out.read_text(), self._sacct(h, jid)), ("first\n", ["COMPLETED", "0:0"]))
                    scr.write_text('echo first > "$1"\n')
            scr.write_text('#!/bin/bash\n#SBATCH --hold\necho first > "$1"\n')
            jid = self._sbatch(h, str(scr), str(h.d / "held"))
            self.assertEqual(h.start_job(jid), (2, f"start: job {jid} is PENDING (JobHeldUser)\n"))
            self.assertFalse((h.d / "held").exists(), "--hold in the script was ignored")
            h.hold_jobs()
            jid = self._sbatch(h, str(scr), str(h.d / "never"))
            subprocess.run([str(h.bin / "scancel"), jid], check=True)
            self.assertEqual(h.start_job(jid)[0], 2, "a cancelled job started")
            self.assertFalse((h.d / "never").exists())
        finally:
            h.cleanup()

    # What a job may start, besides its own shell: a second process, one below `timeout` (its own process group), one in its
    # own session, one with an emptied environment. Each writes its number to pid-* and the time to beat-* until it is ended.
    PARTS = """cd "$1"; b='echo $$ > pid-$0; n=0; while [ $((n += 1)) -lt 900 ]; do date +%s%N > beat-$0; sleep 0.02; done'
bash -c "$b" child & timeout 20 bash -c "$b" timeout & setsid bash -c "$b" session & env -i PATH="$PATH" timeout 20 bash -c "$b" empty &
until [ -s beat-child ] && [ -s beat-timeout ] && [ -s beat-session ] && [ -s beat-empty ]; do sleep 0.01; done
"""

    def _assert_silent(self, w: Path) -> None:
        def beats() -> dict[str, bytes]:
            return {p.name: p.read_bytes() for p in w.glob("beat-*")}
        before = beats()
        self.assertEqual(len(before), 4)
        time.sleep(0.3)
        self.assertEqual([k for k, v in beats().items() if v != before[k]], [], "part of the job still runs")

    def test_cleanup_ends_a_job_left_running(self):
        h = kts.StandInHarness("lk-left-")
        w = Path(kts.mkdtemp("lk-beat-"))
        try:
            scr = h.d / "job.sh"
            scr.write_text(self.PARTS.replace(" && [ -s beat-empty ]", "").replace('& env -i PATH="$PATH" timeout 20 bash -c "$b" empty ', "")
                           + "echo > beat-ready; sleep 20\n")
            p = subprocess.Popen([str(h.jbin / "sbatch"), "--parsable", str(scr), str(w)], stdout=subprocess.DEVNULL, cwd=h.d)
            end = time.monotonic() + 20
            while not (w / "beat-ready").exists() and time.monotonic() < end:
                time.sleep(0.01)
            p.kill()   # as when a test is stopped: nobody is left to end the job
            p.wait()
            self.assertTrue((w / "beat-ready").exists(), "the job didn't start")
            h.cleanup()
            self._assert_silent(w)
        finally:
            for f in w.glob("pid-*"):   # only if the clean-up failed
                pid = int(f.read_text())
                if kts._JOB_MARK.encode() in (Path(f"/proc/{pid}/environ").read_bytes() if Path(f"/proc/{pid}").exists() else b""):
                    os.kill(pid, 9)
            shutil.rmtree(w)

    def test_slurm_standin_kills_a_run_midway(self):
        h = kts.StandInHarness("lk-kill-")
        try:
            h.hold_jobs()
            scr = h.d / "job.sh"
            # the other parts of the job go on writing unless the whole job dies
            scr.write_text('trap "echo > trapped; exit 0" TERM\n' + self.PARTS + 'echo > row-1; while [ ! -e go ]; do sleep 0.02; done; echo > row-2\n')
            for args, state, trapped in (((), "TIMEOUT", False), (("--signal", "TERM"), "TIMEOUT", True),
                                         (("--state", "NODE_FAIL"), "NODE_FAIL", False)):
                with self.subTest(args=args):
                    w = Path(kts.tempfile.mkdtemp(dir=h.d))
                    jid = self._sbatch(h, str(scr), str(w))
                    self.assertEqual(h.start_job(jid, "--kill-when", f"{w}/row-*", *args), (0, ""))
                    self.assertEqual(self._sacct(h, jid), [state, "0:0"])
                    self.assertEqual(((w / "row-1").exists(), (w / "row-2").exists(), (w / "trapped").exists()), (True, False, trapped))
                    self._assert_silent(w)
            # a run that ends before the kill is no killed run
            w = Path(kts.tempfile.mkdtemp(dir=h.d))
            (w / "go").touch()
            jid = self._sbatch(h, str(scr), str(w))
            rc, msg = h.start_job(jid, "--kill-when", f"{w}/row-3")
            self.assertEqual((rc, self._sacct(h, jid)), (3, ["COMPLETED", "0:0"]))
            self.assertIn("before it could be killed", msg)
            self._assert_silent(w)
            # nor is one whose sign was there before the start
            jid = self._sbatch(h, str(scr), str(w))
            self.assertEqual(h.start_job(jid, "--kill-when", f"{w}/row-1")[0], 2)
        finally:
            h.cleanup()

    def test_a_job_that_ends_by_itself_was_not_killed(self):
        h = kts.StandInHarness("lk-self-")
        look = kts._job_pids
        try:
            h.hold_jobs()
            scr = h.d / "job.sh"
            scr.write_text('echo > "$1"; while [ ! -e go ]; do sleep 0.01; done; exit "$2"\n')

            def late(*a):   # the job goes on until its sign was seen, and is over when the signal is due
                (h.d / "go").touch()
                end = time.monotonic() + 20
                while look(*a) and time.monotonic() < end:
                    time.sleep(0.01)
                return look(*a)
            for sig in ("KILL", "TERM"):
                for code, state in (("1", "FAILED"), ("0", "COMPLETED")):
                    with self.subTest(signal=sig, code=code):
                        (h.d / "go").unlink(missing_ok=True)
                        sign = h.d / f"sign-{sig}-{code}"
                        jid = self._sbatch(h, str(scr), str(sign), code)
                        with mock.patch.object(kts, "_job_pids", side_effect=late), contextlib.redirect_stderr(io.StringIO()) as err:
                            rc = kts._slurm_start(h.slurm, [jid, "--kill-when", str(sign), "--signal", sig])
                        self.assertEqual((rc, self._sacct(h, jid)), (3, [state, f"{code}:0"]))
                        self.assertIn("before it could be killed", err.getvalue())
        finally:
            h.cleanup()

    def test_scancel_ends_a_running_job(self):
        h = kts.StandInHarness("lk-cancel-")
        try:
            h.hold_jobs()
            w = Path(kts.tempfile.mkdtemp(dir=h.d))
            scr = h.d / "job.sh"
            scr.write_text(self.PARTS + "echo > row-1; sleep 20\n")
            jid = self._sbatch(h, str(scr), str(w))
            p = subprocess.Popen([sys.executable, "-B", str(KIT_DIR / "kit_test_support.py"), "--slurm", "start", "--state-dir", str(h.slurm), "--", jid])
            try:
                end = time.monotonic() + 20
                while not (w / "row-1").exists() and time.monotonic() < end:
                    time.sleep(0.01)
                subprocess.run([str(h.bin / "scancel"), jid], check=True, timeout=60)
                try:
                    rc = p.wait(timeout=10)
                except subprocess.TimeoutExpired:
                    rc = None
                self.assertEqual(rc, 0, "the job still runs")
            finally:
                p.kill()
                p.wait()
            self.assertEqual(self._sacct(h, jid)[0], "CANCELLED")
            self._assert_silent(w)
            subprocess.run([str(h.bin / "scancel"), jid], check=True)
        finally:
            h.cleanup()

    def test_old_access_times_show_a_read(self):
        d = Path(kts.mkdtemp("lk-atime-"))
        try:
            (d / "in").mkdir()
            a, b, rec = d / "in/a", d / "in/b", d / "record.json"
            a.write_text("a")
            b.write_text("b")
            before = a.stat().st_mtime_ns
            self.assertEqual(kts.set_old_access_times([d / "in"], rec), 2)
            self.assertEqual(kts.files_read(rec), [])
            self.assertLess(a.stat().st_atime, a.stat().st_mtime - 50 * 86400)
            self.assertEqual(a.stat().st_mtime_ns, before, "the time of the last change moved")
            a.stat()
            self.assertEqual(kts.files_read(rec), [], "looking at a file's name and size is no read")
            b.read_bytes()
            self.assertEqual(kts.files_read(rec), [str(b)])
            run = [sys.executable, "-B", str(KIT_DIR / "kit_test_support.py"), "--access-times"]
            r = subprocess.run([*run, "read", str(rec)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (1, f"READ {b}\n"))
            r = subprocess.run([*run, "old", str(rec), str(a), str(b)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, "2 files with an old access time\n"))
            r = subprocess.run([*run, "read", str(rec)], capture_output=True, text=True)
            self.assertEqual((r.returncode, r.stdout), (0, "none was read\n"))
            (d / "empty").touch()
            for bad in ([d / "empty"], []):
                with self.assertRaises(ValueError):
                    kts.set_old_access_times(bad, rec)
            # never a file outside the private temporary folder, unless in a closed box
            (d / "base").mkdir()
            shutil.copy(a, d / "base/c")
            times = [(p, p.stat().st_atime_ns) for p in (d / "base/c", a)]
            with mock.patch.object(kts, "_in_closed_box", return_value=False), \
                    mock.patch.object(kts, "private_tmp_base", return_value=str(d / "base")):
                with self.assertRaisesRegex(ValueError, "not a test file"):
                    kts.set_old_access_times([d / "base/c", a], rec)
            self.assertEqual([(p, p.stat().st_atime_ns) for p, _ in times], times, "an access time moved")
        finally:
            shutil.rmtree(d)

    def test_a_typed_number_in_place_of_a_setting_is_found(self):
        h = kts.StandInHarness("lk-typed-")
        try:
            pkg_dst, _, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            login, job = pkg_dst / spec.scalars["login"], pkg_dst / "job.sh"
            texts = {login: login.read_text(), job: job.read_text()}
            self.assertEqual(kts.ignored_settings(spec), [])
            mem, tl, head = '--mem="$MEMORY"', '--time="$SLURM_TIME_LIMIT"', "#SBATCH --nodes=1\n"
            for p, old, new, n in (
                (login, mem, "--mem=4G", 2), (login, mem, "--mem 4G", 2), (login, mem, '--mem="4G"', 2), (login, mem, "--mem-per-cpu=2G", 2),
                (login, mem, "", 1),
                (login, tl, "--time=00:10:00", 1),   # the login also hands the time limit to its own check: only the number shows
                (login, "\nMEMORY=4G\n", "\n", 1),
                (job, head, head + "#SBATCH --mem=4G\n", 1), (job, head, head + "#SBATCH -t 10\n", 1),
                (login, tl, "-t 10", 1), (login, tl, "\\\n  -t10", 1), (login, tl, '-t "$SLURM_TIME_LIMIT"', 0),
                (job, "set -u\n", "set -u\nsrun -n 1 -t 5 true\n", 1), (login, "\nMEMORY=4G\n", "\nMEMORY=4G\nread -t 5 -r x; [ -t 0 ]\n", 0),
                (job, "set -u\n", "set -u\nsrun --mem=4G true\n", 1),
                (login, mem, '--mem="${MEMORY}"', 0), (login, mem, mem + " # --mem=4G", 1), (job, "set -u\n", "set -u\n# srun --mem=4G\n", 0),
            ):
                with self.subTest(file=p.name, new=new):
                    self.assertEqual(texts[p].count(old), 1)
                    p.write_text(texts[p].replace(old, new))
                    found = kts.ignored_settings(spec)
                    self.assertEqual(len(found), n, found)
                    p.write_text(texts[p])
        finally:
            h.cleanup()

    def test_no_sh_file_in_kit_has_sums_or_is_written_launcher(self):
        for p in KIT_DIR.rglob("*.sh"):
            txt = p.read_text(encoding="utf-8")
            self.assertNotIn("<<'SUMS'", txt, p)
            self.assertNotIn("SL_SHA=", txt, p)
            self.assertNotIn("SF_SHA=", txt, p)

    def test_launcher_existing_tools_constraints(self):
        h = kts.StandInHarness("lk-tools-")
        try:
            pkg_dst, _, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            launcher = (pkg_dst / spec.scalars["launcher"]).read_text(encoding="utf-8")
            rp = launch_kit._load_render_power()
            self.assertEqual(rp.apply(launcher), launcher)
            for prefix in ("SL=$HERE/", "SF=$HERE/", "SL_SHA=", "SF_SHA="):
                self.assertEqual(sum(1 for ln in launcher.splitlines() if ln.startswith(prefix)), 1, prefix)
        finally:
            h.cleanup()

    def test_support_refuses_real_paths_or_ssh_before_start(self):
        h = kts.StandInHarness("lk-safe-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            # Refuses starting the uncommitted copy inside h.src without rewriting
            with self.assertRaises(RuntimeError):
                kts.assert_safe_test_copy(pkg_dst / spec.scalars["launcher"], h.d, kind="launcher")
            # Refuses a login or fetch copy with real paths as soon as ssh runs what it receives
            h.install_package_copy(pkg_dst, spec, rewrite_scripts=False)
            h.set_ssh_mode("exec")
            with self.assertRaisesRegex(RuntimeError, "login.sh.txt"):
                h.run_launcher("t", "deploy", m)
            h.set_ssh_mode("stub")
            # Refuses if SSH=/usr/bin/ssh remains in test copy
            h.install_package_copy(pkg_dst, spec, rewrite_scripts=False)
            c = h.launcher_copy.read_text(encoding="utf-8").replace(f"SSH={h.bin}/ssh", "SSH=/usr/bin/ssh")
            h.launcher_copy.write_text(c, encoding="utf-8")
            with self.assertRaises(RuntimeError):
                h.run_launcher("0" * 64, "t", "deploy", m)
        finally:
            h.cleanup()

    def test_a_second_connection_is_noticed(self):
        h = kts.StandInHarness("lk-twice-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            h.install_package_copy(pkg_dst, spec, rewrite_scripts=False)
            c = h.launcher_copy.read_text(encoding="utf-8")
            one = 'step "$X" "$HOST_L" "$RCMD" "$SNAP" "$WALL"; rc=$?\n'
            self.assertEqual(c.count(one), 1)
            h.launcher_copy.write_text(c.replace(one, one + one.replace('"$X"', '"${X}2"', 1)), encoding="utf-8")
            md = next(x for x in spec.modes if x.name == "deploy")
            tok = f"{md.family}20261224T120000Z"
            h.write_window_blocks(h.make_window_block(tok))
            with self.assertRaisesRegex(AssertionError, "connected 2 times"):
                h.run_launcher(tok, "deploy", m)
        finally:
            h.cleanup()

    def test_slurm_standin_reads_sbatch_headers_and_cli_overrides(self):
        h = kts.StandInHarness("lk-slurm-")
        try:
            scr = h.d / "sample_job.sh"
            scr.write_text(
                "#!/bin/bash\n"
                "#SBATCH --job-name=hdr_job\n"
                "#SBATCH -q hdr_qos --exclusive\n"
                "#SBATCH --nodes=2\n"
                "#SBATCH --time=00:15:00\n"
                f'printf "%s\\n" "$@" > "{h.d}/job-got-args"\n'
                "#SBATCH --time=09:00:00\n",   # after the first command: Slurm ignores it
                encoding="utf-8",
            )
            scr.chmod(0o755)
            env = dict(os.environ, PATH=f"{h.jbin}:{h.bin}:/usr/bin:/bin")
            r = subprocess.run(
                [str(h.jbin / "sbatch"), "-q", "cli_qos", "--nodes=1", str(scr), "argA", "argB"],
                capture_output=True, text=True, env=env, check=True,
            )
            jid = re.search(r"Submitted batch job (\d+)", r.stdout).group(1)
            sc = subprocess.run(
                [str(h.bin / "scontrol"), "show", "job", jid],
                capture_output=True, text=True, env=env, check=True,
            ).stdout
            self.assertIn("JobName=hdr_job", sc)
            self.assertIn("QOS=cli_qos", sc)
            self.assertIn("NumNodes=1", sc)
            self.assertIn("TimeLimit=00:15:00", sc)
            self.assertEqual((h.d / "job-got-args").read_text(encoding="utf-8").splitlines(), ["argA", "argB"])
            r = subprocess.run([str(h.jbin / "sbatch"), "--parsable", str(scr)], capture_output=True, text=True, env=env)
            self.assertEqual((r.returncode, r.stdout), (0, f"{int(jid) + 1}\n"))
            (h.d / "elsewhere").mkdir()
            (h.d / "elsewhere/e").write_text("from an earlier run\n")
            scr.write_text("pwd; echo oops >&2\n")
            subprocess.run([str(h.jbin / "sbatch"), "-D", str(h.d / "elsewhere"), "-o", "o-%j", "-e", "e", str(scr)], capture_output=True, env=env, check=True)
            self.assertEqual((h.d / f"elsewhere/o-{int(jid) + 2}").read_text(), f"{h.d}/elsewhere\n")
            self.assertEqual((h.d / "elsewhere/e").read_text(), "oops\n")
            r = subprocess.run([str(h.jbin / "sbatch"), "--no-such-option", str(scr)], capture_output=True, text=True, env=env)
            self.assertNotEqual(r.returncode, 0)
        finally:
            h.cleanup()

    def test_unmeasured_row_job_runs_one_row_each_and_no_node_fill(self):
        h = kts.StandInHarness("lk-meas-")
        try:
            pkg_dst, m, spec = kts.build_temp_package_repo(
                h, EXAMPLE_PKG, "docs/orchestration/launch-kit/example", REPO_ROOT
            )
            pkg_txt = pkg_dst / "package.txt"
            txt = pkg_txt.read_text(encoding="utf-8")
            txt = txt.replace("rows_per_node: 2", "rows_per_node: 1")
            lg = pkg_dst / spec.scalars["login"]
            lg.write_text(lg.read_text(encoding="utf-8").replace("ROWS_PER_NODE=2", "ROWS_PER_NODE=1"), encoding="utf-8")
            txt = txt.replace(
                "row: signal mem=256M time=5s where=perlmutter-cpu",
                "row: signal measure=this-job\nrow: bg measure=this-job",
            )
            pkg_txt.write_text(txt, encoding="utf-8")
            ok, msg = launch_kit.generate_or_check(pkg_txt, check=False)
            self.assertTrue(ok, msg)
            kts.git(h.src, "add", "-A")
            kts.git(h.src, "commit", "-q", "-m", "unmeasured rows")
            m = kts.git(h.src, "rev-parse", "HEAD").stdout.strip()
            spec = launch_kit.parse_package(pkg_txt, repo_root=h.src)

            h.install_package_copy(pkg_dst, spec, rewrite_scripts=True)
            modes = {md.name: md for md in spec.modes}
            h.set_ssh_mode("exec")
            for mode_name, arg in (("deploy", m), ("submit", m)):
                md = modes[mode_name]
                tok = f"{md.family}20261224T120000Z"
                h.write_window_blocks(h.make_window_block(tok, families=md.job))
                rc, out = h.run_launcher(tok, mode_name, arg)
                self.assertEqual(rc, 0, out)
            work_log = (h.remote_base / spec.scalars["work_folder"] / "logs/work.log").read_text(encoding="utf-8").splitlines()
            self.assertEqual(work_log, ["measured 1 row of kind signal", "measured 1 row of kind bg"])
        finally:
            h.cleanup()


class PackageValidationAndCompareTests(unittest.TestCase):
    def setUp(self):
        self.d = Path(kts.mkdtemp("lk-pkg-"))
        self.repo = self.d / "repo"
        self.repo.mkdir()
        kts.git(self.repo, "init", "-q", "-b", "main")
        self.pkg = self.repo / "pkg"
        self.pkg.mkdir()
        old = launch_kit.parse_package(EXAMPLE_PKG, repo_root=REPO_ROOT)
        swap = {"example-deploy": "ex-deploy", "example-stage": "ex-stage", "example-work": "ex-work", "ex_proton": "tjob",
                old.scalars["remote_base"]: "/tmp/ex-remote", "\nROWS_PER_NODE=2\n": "\nROWS_PER_NODE=4\n",
                "\nMEMORY=4G\n": "\nMEMORY=8G\n", "\nSLURM_TIME_LIMIT=00:10:00\n": "\nSLURM_TIME_LIMIT=00:20:00\n"}
        for fn in ("login.sh.txt", "fetch.sh"):
            text = (EXAMPLE_DIR / fn).read_text(encoding="utf-8")
            for a, b in swap.items():
                text = text.replace(a, b)
            (self.pkg / fn).write_text(text, encoding="utf-8")
        for rel, body in (
            ("files/comp.py", "print(1)\n"),
            ("files/del.sh", "rm -f tmp\n"),
            ("files/closed.dat", "secret\n"),
            ("files/unkinded.dat", "unkinded\n"),
            ("files/settings.cfg", "seed: 1\nmemory: 8G\nrows_per_node: 4\n"),
            ("files/other.txt", "note\n"),
        ):
            p = self.repo / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(body, encoding="utf-8")
        kts.git(self.repo, "add", "-A")
        kts.git(self.repo, "commit", "-q", "-m", "base")
        self.base_text = self._make_pkg_text()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    @staticmethod
    def _make_pkg_text(**overrides: str) -> str:
        fields = {
            "title": "Test job",
            "launcher": "connect_test.sh",
            "login": "login.sh.txt",
            "fetch": "fetch.sh",
            "host": "saul.nersc.gov",
            "remote_user": "ex_user",
            "output_folder": "/tmp/ex-out",
            "snap_folder": "/tmp/ex-snap",
            "remote_base": "/tmp/ex-remote",
            "deploy_folder": "ex-deploy",
            "stage_folder": "ex-stage",
            "work_folder": "ex-work",
            "queue": "debug",
            "nodes": "1",
            "rows_per_node": "4",
            "memory": "8G",
            "slurm_time_limit": "00:20:00",
        }
        fields.update(overrides)
        lines = [f"{k}: {v}" for k, v in fields.items()]
        lines += [
            "bound: computes files/comp.py",
            "bound: deletes files/del.sh",
            "bound: closed-data files/closed.dat",
            "bound: files/unkinded.dat",
            "bound: settings files/settings.cfg",
            "bound: other files/other.txt",
            "fetch_allow: {work}/result.txt",
            "row: sig mem=128M time=2s where=nodeA",
            "mode: deploy family=ACK-COV2D-TDEP- arg=commit script=login job=- remote=1500 local=1800",
            "mode: submit family=ACK-COV2D-TSUB- arg=commit script=login job=tjob remote=1500 local=1800",
            "mode: fetch family=ACK-COV2D-TFET- arg=job_id script=fetch job=- remote=900 local=1200",
        ]
        return "\n".join(lines) + "\n"

    def test_package_text_strict_validation(self):
        p = self.pkg / "package.txt"
        bad_cases = [
            ("missing title", self.base_text.replace("title: Test job\n", "")),
            ("unknown key", self.base_text + "extra_key: 1\n"),
            ("repeated key", self.base_text + "queue: regular\n"),
            ("shell injection in title", self.base_text.replace("Test job", "Test $(id)")),
            ("shell injection in folder", self.base_text.replace("ex-work", "ex;rm")),
            ("unknown bound kind", self.base_text.replace("computes files/comp.py", "bogus files/comp.py")),
            ("repeated bound file", self.base_text + "bound: other files/comp.py\n"),
            ("remote >= local", self.base_text.replace("remote=1500 local=1800", "remote=1800 local=1800")),
            ("sha256 in file", self.base_text + "# " + "a" * 64 + "\n"),
            ("unmeasured row fills node", self.base_text.replace("row: sig mem=128M time=2s where=nodeA", "row: sig measure=this-job")),
            ("carriage return", self.base_text.replace("\n", "\r\n")),
            ("bad slurm_time_limit", self.base_text.replace("00:20:00", "20m")),
            ("bad mode arg", self.base_text.replace("arg=commit", "arg=other", 1)),
            ("repeated row kind", self.base_text + "row: sig mem=1G time=3s where=nodeB\n"),
        ]
        for key in launch_kit.SCALAR_KEYS:
            bad_cases.append((f"missing {key}", re.sub(rf"^{key}: .*\n", "", self.base_text, flags=re.M)))
            for bad in ("$(id)", "`id`", 'a"b', "a;b", "a\\b", "../x"):
                if (key, bad) == ("title", "../x"):   # a title is only a comment
                    continue
                bad_cases.append((f"{key} is {bad}", re.sub(rf"^{key}: .*$", lambda _m: f"{key}: {bad}", self.base_text, flags=re.M)))
        for key in launch_kit.LIST_KEYS:
            bad_cases.append((f"no {key}", re.sub(rf"^{key}: .*\n", "", self.base_text, flags=re.M)))
        for field in ("family=ACK-COV2D-TSUB- ", "arg=commit ", "script=login ", "job=tjob ", "remote=1500 ", "local=1800"):
            line = next(ln for ln in self.base_text.splitlines() if ln.startswith("mode: submit"))
            bad_cases.append((f"submit without {field}", self.base_text.replace(line, line.replace(field, "").rstrip())))
        login = "login: login.sh.txt"
        bad_cases += [
            ("two modes share a family", self.base_text.replace("ACK-COV2D-TSUB-", "ACK-COV2D-TDEP-")),
            ("a submitting mode without M", self.base_text.replace("TSUB- arg=commit", "TSUB- arg=job_id")),
            ("the login is the launcher", self.base_text.replace(login, "login: connect_test.sh")),
            ("the login in another folder", self.base_text.replace(login, "login: sub/login.sh.txt")),
            ("the login is also bound", self.base_text + "bound: other pkg/login.sh.txt\n"),
            ("rows differ from the login's", self.base_text.replace("rows_per_node: 4", "rows_per_node: 5")),
            ("memory differs from the settings file's", self.base_text.replace("memory: 8G", "memory: 9G")),
            ("job name differs from the fetch's", self.base_text.replace("job=tjob", "job=tjob2")),
        ]
        for name, content in bad_cases:
            with self.subTest(case=name):
                self.assertNotEqual(content, self.base_text)
                p.write_bytes(content.encode("utf-8"))
                before = sorted(x.name for x in self.pkg.iterdir())
                with self.assertRaises(launch_kit.PackageError):
                    launch_kit.generate_or_check(p, check=False)
                self.assertEqual(sorted(x.name for x in self.pkg.iterdir()), before)

    def test_a_value_that_looks_like_a_placeholder_stays_text(self):
        p = self.pkg / "package.txt"
        p.write_text(self.base_text.replace("Test job", "Test __MODES_CASE__ job"), encoding="utf-8")
        launch_kit.generate_or_check(p, check=False)
        self.assertEqual((self.pkg / "connect_test.sh").read_text().splitlines()[1], "# Test __MODES_CASE__ job")

    def test_a_setting_has_one_form(self):
        p, login, cfg = self.pkg / "package.txt", self.pkg / "login.sh.txt", self.repo / "files/settings.cfg"
        p.write_text(self.base_text, encoding="utf-8")
        script, settings = login.read_text(), cfg.read_text()
        bad = ["MEMORY=9G", 'MEMORY="8G"', "MEMORY='9G'", "export MEMORY=9G", "readonly MEMORY=9G", "  MEMORY=9G", "MEMORY=9G  # note",
               "MEMORY=9G; NODES=5", "Memory=9G", "MEMORY=$2", "MEMORY=${MEMORY:-16G}", "MEMORY+=0", ": ${MEMORY:=9G}", "read -r MEMORY", "true; read MEMORY",
               "if true; then unset MEMORY; fi", "printf -v MEMORY 9G", "for NODES in 1 2; do", "X=1 MEMORY=9G", "((NODES=5))", "NODES[0]=5",
               "command read MEMORY", "builtin printf -v MEMORY 9G", "time read MEMORY", "((ROWS_PER_NODE++))",
               "LC_ALL=C read NODES", "IFS=' ' read NODES", 'A= B="x y" read NODES', "case $1 in a) read NODES ;; esac", "if false; then :; elif read NODES; then :; fi",
               "command -p read NODES", "time -p read NODES", "\\read NODES", "coproc read NODES", "wait -p NODES",
               "((ROWS_PER_NODE<<=1))", "x=$(( --NODES ))", "((i=0, NODES --))", "REMOTE_BASE=/other", "JOB_NAME=other", "SUBMIT_JOB_NAME=other", "WORK_FOLDER=/tmp/ex-remote/other"]
        good = ["MEMORY=8G", "WORK_FOLDER=ex-work", "WORK_FOLDER=/tmp/ex-remote/ex-work", "SUBMIT_JOB_NAME=tjob", "# MEMORY=9G",
                'echo "$MEMORY"', 'x=${MEMORY:-9G}', '[ "$QUEUE" = debug ]', "[[ $NODES == 1 ]]", "echo $((NODES - 1)) nodes --mem", "echo $(( ROWS_PER_NODE << 1 ))", 'sbatch --nodes="$NODES" --mem=9G', "MY_MEMORY=9G"]
        for line in bad + good:
            with self.subTest(script_line=line):
                login.write_text(script + line + "\n")
                if line in bad:
                    with self.assertRaises(launch_kit.PackageError):
                        launch_kit.generate_or_check(p, check=False)
                    self.assertFalse((self.pkg / "connect_test.sh").exists())
                else:
                    launch_kit.generate_or_check(p, check=False)
                    (self.pkg / "connect_test.sh").unlink()
        login.write_text(script)
        for line in ('memory: "9G"', "  memory: 9G", '"memory": "8G",', "memory = 9G", "memory:9G"):
            with self.subTest(settings_line=line):
                cfg.write_text(settings + line + "\n")
                with self.assertRaises(launch_kit.PackageError):
                    launch_kit.generate_or_check(p, check=False)

    def test_unmeasured_row_allowed_with_one_row_no_fill(self):
        p = self.pkg / "package.txt"
        txt = self._make_pkg_text(rows_per_node="1").replace(
            "row: sig mem=128M time=2s where=nodeA", "row: sig measure=this-job"
        )
        p.write_text(txt, encoding="utf-8")
        for f in (self.pkg / "login.sh.txt", self.repo / "files/settings.cfg"):
            f.write_text(re.sub(r"(?mi)^(rows_per_node)(=|: )4$", r"\1\g<2>1", f.read_text()))
        ok, _ = launch_kit.generate_or_check(p, check=False)
        self.assertTrue(ok)

    def test_check_finds_change_in_launcher_pin_or_bound_file(self):
        p = self.pkg / "package.txt"
        p.write_text(self.base_text, encoding="utf-8")
        launch_kit.generate_or_check(p, check=False)
        self.assertTrue(launch_kit.generate_or_check(p, check=True)[0])

        # 1. launcher changed
        lp = self.pkg / "connect_test.sh"
        orig_l = lp.read_text()
        lp.write_text(orig_l + "# drift\n")
        self.assertFalse(launch_kit.generate_or_check(p, check=True)[0])
        lp.write_text(orig_l)

        # 2. pin changed in login
        lg = self.pkg / "login.sh.txt"
        orig_lg = lg.read_text()
        lg.write_text(re.sub(r"^[0-9a-f]{64}", "0" * 64, orig_lg, count=1, flags=re.M))
        self.assertFalse(launch_kit.generate_or_check(p, check=True)[0])
        lg.write_text(orig_lg)

        # 3. bound file changed
        (self.repo / "files/comp.py").write_text("print(2)\n")
        self.assertFalse(launch_kit.generate_or_check(p, check=True)[0])

    # --- the list for a rerun
    PKG = "pkg/package.txt"

    def commit_job(self, text: str, files: dict[str, str] | None = None, write: bool = True) -> str:
        """commit this text file (and other files), with launcher and pins written from them; the commit's id"""
        (self.repo / self.PKG).write_text(text, encoding="utf-8")
        for rel, body in (files or {}).items():
            (self.repo / rel).write_text(body, encoding="utf-8")
        if write:
            launch_kit.generate_or_check(self.repo / self.PKG, check=False)
        kts.git(self.repo, "add", "-A")
        kts.git(self.repo, "commit", "-q", "--allow-empty", "-m", "a job")
        return kts.git(self.repo, "rev-parse", "HEAD").stdout.strip()

    def start_old(self, text: str | None = None, files: dict[str, str] | None = None) -> None:
        self.old = self.commit_job(text or self.base_text, files)
        self.at_old = {f: (self.repo / f).read_text() for f in
                       ("pkg/login.sh.txt", "pkg/fetch.sh", "files/settings.cfg", "files/comp.py", "files/del.sh",
                        "files/closed.dat", "files/unkinded.dat", "files/other.txt")}

    def compare(self, new: str) -> tuple[bool, list[str]]:
        ok, text = launch_kit.compare_packages(f"{self.old}:{self.PKG}", f"{new}:{self.PKG}", self.repo)
        lines = text.splitlines()
        self.assertEqual(lines[-1].startswith("SHORT PATH ALLOWED"), ok)
        self.assertEqual(lines[-1].endswith("not bound") and ok, ok and any(ln.startswith("WARNING ") for ln in lines))
        self.assertEqual(lines[-1].startswith("NOT ALLOWED: "), not ok)
        return ok, lines

    def back_to_old(self) -> None:
        for f, body in self.at_old.items():
            (self.repo / f).write_text(body)

    @staticmethod
    def sub(text: str, *pairs: tuple[str, str]) -> str:
        for a, b in pairs:
            assert a in text, a
            text = text.replace(a, b)
        return text

    def test_compare_allows_each_permitted_setting(self):
        self.start_old()
        ok, lines = self.compare(self.commit_job(self.base_text))
        self.assertTrue(ok, lines)
        self.assertEqual(sum(ln.startswith("file ") and ln.endswith(" same") for ln in lines), 10)   # 6 bound, 4 own
        L, F, S = "pkg/login.sh.txt", "pkg/fetch.sh", "files/settings.cfg"
        cases = [   # text-file change, then the same change where a script or settings file repeats it
            ("rows", [("rows_per_node: 4", "rows_per_node: 2")], {L: [("ROWS_PER_NODE=4", "ROWS_PER_NODE=2")], S: [("rows_per_node: 4", "rows_per_node: 2")]}),
            ("memory", [("memory: 8G", "memory: 16G")], {L: [("MEMORY=8G", "MEMORY=16G")], S: [("memory: 8G", "memory: 16G")]}),
            ("time", [("00:20:00", "00:45:00")], {L: [("00:20:00", "00:45:00")]}),
            ("queue", [("queue: debug", "queue: regular")], {L: [("QUEUE=debug", "QUEUE=regular")]}),
            ("job name", [("job=tjob", "job=tjob_r2")], {L: [("=tjob\n", "=tjob_r2\n")], F: [("=tjob\n", "=tjob_r2\n")]}),
            ("work folder", [("ex-work", "ex-work-2")], {L: [("ex-work", "ex-work-2")], F: [("ex-work", "ex-work-2")]}),
            ("stage folder", [("ex-stage", "ex-stage-2")], {L: [("ex-stage", "ex-stage-2")], F: [("ex-stage", "ex-stage-2")]}),
            ("deploy folder", [("ex-deploy", "ex-deploy-2")], {L: [("ex-deploy", "ex-deploy-2")]}),
            ("local folders", [("/tmp/ex-out", "/tmp/ex-out-2"), ("/tmp/ex-snap", "/tmp/ex-snap-2")], {}),
            ("launcher time limits", [("remote=1500 local=1800", "remote=1700 local=2100")], {}),
            ("measured memory and time", [("mem=128M time=2s where=nodeA", "mem=512M time=9s where=oldjob")], {}),
            ("comment", [("title:", "# a comment\ntitle:")], {}),
        ]
        no_deletes = self.sub(self.base_text, ("bound: deletes files/del.sh\n", ""))
        for name, text, files in cases:
            with self.subTest(case=name):
                self.back_to_old()
                folder = "folder" in name   # with a file that deletes, a folder may not change: the test below
                self.start_old(no_deletes if folder else self.base_text)
                new = self.commit_job(self.sub(no_deletes if folder else self.base_text, *text), {f: self.sub(self.at_old[f], *p) for f, p in files.items()})
                ok, lines = self.compare(new)
                self.assertTrue(ok, lines[-1])
                for f in files:
                    self.assertTrue(any(ln.startswith(f"file {f}: ") and ln.endswith(" changed") for ln in lines), f)

    def test_compare_refuses_every_other_change(self):
        self.start_old()
        o, base, S, L, F = self.at_old, self.base_text, "files/settings.cfg", "pkg/login.sh.txt", "pkg/fetch.sh"
        mem16 = self.sub(base, ("memory: 8G", "memory: 16G"))
        login16 = self.sub(o[L], ("MEMORY=8G", "MEMORY=16G"))
        set16 = self.sub(o[S], ("memory: 8G", "memory: 16G"))
        cases = [(f"one byte in {f}", base, {f: o[f] + "x"}, f"{f} changed") for f in
                 ("files/comp.py", "files/del.sh", "files/closed.dat", "files/unkinded.dat", "files/other.txt")]
        cases += [
            ("missing file", self.sub(base, ("bound: other files/other.txt\n", "")), {}, "only the old job has files/other.txt"),
            ("added file", base + "bound: other files/added.txt\n", {"files/added.txt": "a\n"}, "only the new job has files/added.txt"),
            ("another kind", self.sub(base, ("computes files/comp.py", "settings files/comp.py")), {}, "changed its kind"),
            ("title", self.sub(base, ("Test job", "Other job")), {}, "setting title"),
            ("nodes", self.sub(base, ("nodes: 1", "nodes: 2")), {L: self.sub(o[L], ("\nNODES=1", "\nNODES=2"))}, "setting nodes"),
            ("host", self.sub(base, ("saul.nersc.gov", "login.nersc.gov")), {}, "setting host"),
            ("remote user", self.sub(base, ("ex_user", "ex_user2")), {}, "setting remote_user"),
            ("token family", self.sub(base, ("TSUB", "TSUC")), {}, "setting mode.submit.family"),
            ("fetch list", base + "fetch_allow: {work}/more.txt\n", {}, "setting fetch_allow"),
            ("another kind of row", base + "row: bg mem=1G time=2s where=x\n", {}, "setting row.bg"),
            ("row kind gone", self.sub(base, ("row: sig ", "row: bg ")), {}, "setting row.sig"),
            ("a mode starts to submit", self.sub(base, ("script=login job=- ", "script=login job=tjob ")), {}, "setting mode.deploy.slurm_job_name"),
            ("settings: another value", base, {S: self.sub(o[S], ("seed: 1", "seed: 2"))}, "line 1 is not a permitted setting"),
            ("settings: beside a permitted one", mem16, {L: login16, S: self.sub(set16, ("seed: 1", "seed: 2"))}, "line 1 is not"),
            ("settings: a line added", base, {S: o[S] + "cut: 3\n"}, "lines added or removed"),
            ("settings: lines swapped", base, {S: "memory: 8G\nseed: 1\nrows_per_node: 4\n"}, "line 1 is not"),
            ("login: one more command", base, {L: self.sub(o[L], ("bound_ok() {", "bound_ok() { true;"))}, "login script pkg/login.sh.txt: line"),
            ("login: beside a permitted one", mem16, {L: self.sub(login16, ("DMAX=200", "DMAX=900")), S: set16}, "login script pkg/login.sh.txt: line"),
            ("login: #SBATCH-like option", base, {L: self.sub(o[L], ('--mem="$MEMORY"', "--mem=9G"))}, "is not a permitted setting"),
            ("fetch: another command", base, {F: self.sub(o[F], ("tar -cf", "tar -chf"))}, "fetch script pkg/fetch.sh: line"),
        ]
        for name, text, files, why in cases:
            with self.subTest(case=name):
                self.back_to_old()
                ok, lines = self.compare(self.commit_job(text, files))
                self.assertFalse(ok, lines)
                self.assertIn(why, lines[-1])
        # a job with a file that deletes: no folder may change, wherever the change sits
        for old_name, files in (("ex-work", (L, F)), ("ex-stage", (L, F)), ("ex-deploy", (L,)), ("/tmp/ex-out", ()), ("/tmp/ex-snap", ())):
            with self.subTest(folder=old_name):
                self.back_to_old()
                new = (old_name, old_name + "-2")
                ok, lines = self.compare(self.commit_job(self.sub(base, new), {f: self.sub(o[f], new) for f in files}))
                self.assertFalse(ok, lines)
                self.assertIn("files/del.sh deletes", lines[-1])
        # another remote_base, also without a file that deletes
        self.back_to_old()
        no_deletes, new = self.sub(base, ("bound: deletes files/del.sh\n", "")), ("/tmp/ex-remote", "/global/other")
        self.start_old(no_deletes)
        ok, lines = self.compare(self.commit_job(self.sub(no_deletes, new), {f: self.sub(o[f], new) for f in (L, F)}))
        self.assertFalse(ok, lines)
        self.assertIn("setting remote_base changed", lines[-1])
        # a new value that no script sets by its name: the job would run with the old one
        hide = {L: [("\nMEMORY=8G\n", "\nMEM=8G\n"), ('"$MEMORY"', '"$MEM"'), ("\nJOB_NAME=", "\nJN="), ("$JOB_NAME", "$JN")],
                F: [("\nJOB_NAME=", "\nJN="), ("$JOB_NAME", "$JN")], S: [("memory: 8G\n", "")]}
        hidden = {f: self.sub(o[f], *p) for f, p in hide.items()}
        self.back_to_old()
        self.start_old(base, hidden)
        for key, new in (("memory", ("memory: 8G", "memory: 16G")), ("mode.submit.slurm_job_name", ("job=tjob", "job=tjob_r2"))):
            with self.subTest(hidden=key):
                ok, lines = self.compare(self.commit_job(self.sub(base, new), hidden))
                self.assertFalse(ok, lines)
                self.assertIn(f"setting {key} changed, but no script or settings file sets it by its name", lines[-1])
        self.back_to_old()
        self.start_old()
        # from measured to unmeasured
        self.back_to_old()
        one = lambda s: re.sub(r"(?mi)^(rows_per_node)(=|: )4$", r"\1\g<2>1", s)   # noqa: E731
        ok, lines = self.compare(self.commit_job(one(self.sub(base, ("mem=128M time=2s where=nodeA", "measure=this-job"))),
                                                 {L: one(o[L]), S: one(o[S])}))
        self.assertFalse(ok)
        self.assertIn("setting row.sig", lines[-1])

    def test_compare_refuses_files_the_kit_did_not_write(self):
        self.start_old()
        c, lg = self.repo / "pkg/connect_test.sh", self.repo / "pkg/login.sh.txt"
        for f, change in ((c, lambda s: s + "# by hand\n"), (lg, lambda s: re.sub(r"(?m)^[0-9a-f]{64}", "0" * 64, s, count=1))):
            with self.subTest(file=f.name):
                keep = f.read_text()
                f.write_text(change(keep))
                ok, lines = self.compare(self.commit_job(self.base_text, write=False))
                self.assertFalse(ok)
                self.assertIn(f"pkg/{f.name} in the new job is not what this kit writes", lines[-1])
                f.write_text(keep)

    def test_compare_reads_the_commits_not_the_working_folder(self):
        self.start_old()
        same = self.commit_job(self.base_text)
        edited = self.commit_job(self.base_text, {"files/comp.py": "print(2)\n"})
        self.assertIn("computes file files/comp.py changed", self.compare(edited)[1][-1])   # edited since the old job
        before = self.compare(same)
        for f in self.at_old:                                    # an edit nobody committed belongs to neither job
            (self.repo / f).write_text("something else\n")
        (self.repo / self.PKG).unlink()
        self.assertEqual(self.compare(same), before)
        self.assertTrue(before[0])

    def test_compare_warns_about_changed_files_that_are_not_bound(self):
        for folder in ("pkg/run-1", "elsewhere"):
            (self.repo / folder).mkdir()
        self.start_old()
        new = self.commit_job(self.base_text, {"files/helper.py": "x = 1\n", "pkg/README.txt": "a\n", "pkg/run-1/out.txt": "a\n",
                                               "elsewhere/y.py": "y = 1\n"})
        ok, lines = self.compare(new)
        self.assertTrue(ok)
        self.assertEqual([ln for ln in lines if ln.startswith("WARNING ")],
                         ["WARNING changed but not bound: 'files/helper.py'", "WARNING changed but not bound: 'pkg/README.txt'",
                          "WARNING 1 more changed files in folders below these, not named here"])
        ok, lines = self.compare(self.old)
        self.assertEqual((ok, lines[-1]), (True, "SHORT PATH ALLOWED"))

    def test_compare_exit_codes(self):
        self.start_old()
        bad = self.commit_job(self.base_text, {"files/comp.py": "print(2)\n"})
        run = lambda *a: launch_kit.main(["--compare", *a], repo=self.repo)   # noqa: E731
        old = f"{self.old}:{self.PKG}"
        with open(os.devnull, "w") as null, contextlib.redirect_stdout(null), contextlib.redirect_stderr(null):
            self.assertEqual(run(old, old), 0)
            self.assertEqual(run(old, f"{bad}:{self.PKG}"), 1)
            for ref in (self.PKG, f"HEAD:{self.PKG}", f"{'0' * 40}:{self.PKG}", f"{self.old}:pkg/none.txt", f"{self.old}:../x"):
                self.assertEqual(run(old, ref), 2, ref)
            contradicts = self.commit_job(self.base_text, {"files/comp.py": "print(1)\n", "files/settings.cfg": "memory: 9G # x\n"}, write=False)
            self.assertEqual(run(old, f"{contradicts}:{self.PKG}"), 2)


if __name__ == "__main__":
    unittest.main()
