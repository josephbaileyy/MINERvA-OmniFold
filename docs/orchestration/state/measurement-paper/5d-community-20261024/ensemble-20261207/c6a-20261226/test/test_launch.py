#!/usr/bin/env python3
"""The three NERSC steps and the unpacking, in a made-up scratch folder with stand-ins for Slurm: submit writes the folder, launch/job.sh runs from the
files that submit wrote, then fetch, results and unpack_c6a.py. The launcher's own gates are those of truew139 and are tested there; here only its modes."""
import hashlib, importlib.util, json, os, re, shutil, subprocess, sys, unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_job as J  # noqa: E402

L = os.path.join(HERE, "..", "launch")
spec = importlib.util.spec_from_file_location("unpack_c6a", os.path.join(L, "unpack_c6a.py"))
UN = importlib.util.module_from_spec(spec)
spec.loader.exec_module(UN)
P = "/pscratch/sd/j/josephrb"
STUBS = {
    "squeue": 'case "$*" in *%j*) printf "%s" "${SQ:-}" ;; *) printf "%s" "${SQI:-}" ;; esac',
    "sacct": 'case "$*" in *State,ExitCode) echo "${STATE-COMPLETED|0:0}" ;; *JobID,JobName,State) printf "%s" "${SA:-}" ;; *) echo "777|c6a|m5425" ;; esac',
    "iris": 'echo "m5425 0.0 10100.0 ${USED:-319.3} 10100.0"',
    "lfs": 'echo "      /pscratch ${KIB:-19283522952}  21474836480 32212254720       - ${FILES:-9021743}  10000000 11000000       -"',
    "sbatch": 'echo "sbatch $*" >> "$T/calls"; [ -z "${SBFAIL:-}" ] || exit 1; echo 777',
    "scancel": 'echo "scancel $*" >> "$T/calls"',
    "scontrol": 'if [ "$1" = release ]; then echo "release $2" >> "$T/calls"; exit; fi; '
                'echo "JobId=777 JobName=c6a Account=m5425 TimeLimit=${T_TL:-02:50:00} QOS=regular_1 NumNodes=1 JobState=PENDING Reason=JobHeldUser x"'}


class Launch(J.Job):
    def setUp(self):
        super().setUp()
        self.made = {n: open(self.path(J.PW, n)).read() for n in ("job.sh", "sources.sha256", "inputs.sha256")}   # fitted to the box
        shutil.rmtree(self.path(J.PW))
        for n, b in STUBS.items():
            self.write("stubs/" + n, "#!/bin/bash\n" + b + "\n", True)
        self.submit_sh = open(os.path.join(L, "submit_remote.sh")).read()
        for n, text in self.made.items():       # only the box's own values go into the sent files; everything else is the generated script
            a = self.submit_sh.index(f"put {n} ")
            b = self.submit_sh.index("@@END-OF-SENT-FILE@@\n", self.submit_sh.index("\n", a)) + len("@@END-OF-SENT-FILE@@\n")
            self.submit_sh = self.submit_sh[:a] + f"put {n} {hashlib.sha256(text.encode()).hexdigest()} <<'@@END-OF-SENT-FILE@@'\n{text}@@END-OF-SENT-FILE@@\n" + self.submit_sh[b:]

    def sh(self, text, *a, binary=False, **env):
        self.assertEqual(text.count(f"\nP={P}\n"), 1)
        clean = {k: v for k, v in os.environ.items() if not k.startswith(("SLURM_", "SBATCH_", "GIT_"))}
        r = subprocess.run(["bash", "-s", *a], input=text.replace(f"\nP={P}\n", f"\nP={self.d}\n").encode(), capture_output=True, timeout=300,
                           env={**clean, "PATH": self.path("stubs") + ":/usr/bin:/bin", "T": self.d, **env})
        return r.returncode, r.stdout if binary else r.stdout.decode(), r.stderr.decode()

    def submit(self, **env):
        return self.sh(self.submit_sh, "submit", **env)

    def calls(self):
        f = self.path("calls")
        return open(f).read().splitlines() if os.path.exists(f) else []

    def pw(self):
        n, = [n for n in os.listdir(self.d) if n.startswith("c6a-")]
        return n

    def run_job(self):
        r = subprocess.run(["bash", self.path(self.pw(), "job.sh"), self.path(self.pw())], capture_output=True, text=True, env={"PATH": "/usr/bin:/bin"}, timeout=300)
        for x, text in (("out", r.stdout), ("err", r.stderr)):
            self.write(f"{self.pw()}/logs/job-777.{x}", text)
        return r

    def step(self, name, *a, **env):
        return self.sh(open(os.path.join(L, name + "_remote.sh")).read(), name, self.pw(), *a, binary=name == "results", **env)


class Chain(Launch):
    def test_whole_chain_and_what_results_refuses(self):
        rc, out, err = self.submit()
        self.assertEqual(rc, 0, out + err)
        self.assertRegex(out, r"SUBMITTED job=777 PW=\S+/c6a-\d{8}T\d{6}Z\n")
        self.assertEqual([c.split()[0] for c in self.calls()], ["sbatch", "release"])
        self.assertIn("-A m5425 -C cpu -N 1 --exclusive --no-requeue --licenses=scratch -q regular -t 02:50:00 -J c6a", self.calls()[0])
        r = self.run_job()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        rc, out, _ = self.step("fetch")
        self.assertEqual(rc, 0, out)
        self.assertIn("C6A rc=0", out)
        digest, = re.findall(r"== FILE products.sha256 sha256=([0-9a-f]{64})", out)
        refused = lambda *a, **env: self.assertEqual([(x := self.step("results", *a, **env))[0], x[1]], [3, b""], x[2])
        refused("0" * 64)
        refused(digest, STATE="FAILED|1:0")
        rc, tar, err = self.step("results", digest)
        self.assertEqual(rc, 0, err)
        home = "results-20270102T030405Z"
        self.write(home + "/s-rc.txt", "0\n")
        with open(self.path(home, "s.out"), "wb") as f:
            f.write(tar)
        self.assertIsNone(UN.main(self.path(home)))
        for n in UN.NAMES:
            self.assertEqual(J.sha(self.path(home, n)), J.sha(self.path(self.pw(), "out", n)))
        # a receipt with a failed check, and one for another file
        for i, change in enumerate(({"check 2": False}, {"columns_sha256": "0" * 64}, {"playlists": UN.PLAYLISTS[:11]})):
            x = f"results-2027010{i + 3}T030405Z"
            self.write(x + "/s-rc.txt", "0\n")
            os.makedirs(self.path("t"), exist_ok=True)
            shutil.copy(self.path(home, UN.NAMES[0]), self.path("t"))
            json.dump({**json.load(open(self.path(home, UN.NAMES[1]))), **change}, open(self.path("t", UN.NAMES[1]), "w"))
            subprocess.run(["tar", "-cf", self.path(x, "s.out"), "--format=ustar", "-C", self.path("t"), *UN.NAMES], check=True)
            self.assertIn("receipt", UN.main(self.path(x)))
            shutil.rmtree(self.path("t"))
        out_dir = self.path(self.pw(), "out")
        with open(os.path.join(out_dir, UN.NAMES[0]), "ab") as f:
            f.write(b"x")
        refused(digest)


class Refuses(Launch):
    def test_submit(self):
        for env, why in (({"SQ": "5 c6a RUNNING"}, "queued or running"), ({"KIB": "21470000000"}, "scratch room"), ({"FILES": "9999000"}, "scratch room"),
                         ({"USED": "10095.0"}, "half the m5425 balance"), ({"SA": "5|cov2d_x|RUNNING"}, "cov2d job is unended")):
            rc, out, _ = self.submit(**env)
            self.assertEqual([rc, self.calls()], [2, []], out)
            self.assertIn(why, out)

    def test_submit_without_an_input(self):
        os.remove(self.path("bkg.npz"))
        rc, out, _ = self.submit()
        self.assertEqual([rc, self.calls()], [2, []])
        self.assertIn("bkg.npz is missing", out)

    def test_a_job_that_is_not_as_asked_is_cancelled(self):
        rc, out, _ = self.submit(T_TL="04:00:00")
        self.assertEqual([rc, [c.split()[0] for c in self.calls()]], [2, ["sbatch", "scancel"]])

    def test_failed_job_gives_logs_only(self):
        self.write("crash-1L", "")
        self.assertEqual(self.submit()[0], 0)
        self.assertEqual(self.run_job().returncode, 2)
        rc, out, _ = self.step("fetch", STATE="FAILED|2:0")
        self.assertEqual(rc, 0, out)
        self.assertIn("NO FILE products.sha256", out)
        self.assertIn("the other 11 weren't started", out)
        self.assertEqual(self.step("results", "0" * 64)[0], 3)

    def test_fetch_before_the_end(self):
        self.assertEqual(self.submit()[0], 0)
        rc, out, _ = self.step("fetch", SQI="777")
        self.assertEqual(rc, 2)
        self.assertIn("has not ended", out)


if __name__ == "__main__":
    unittest.main()
