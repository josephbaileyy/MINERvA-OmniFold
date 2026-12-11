#!/usr/bin/env python3
"""Tests of replay_login.py on a toy package (planted violations; every verdict and refusal path).

Run: python3 -I -B test_replay_login.py   (env L06_BASH: a bash >= 4; L06_TOOLPATH: PATH after the stubs, GNU
coreutils first; L06_TMP: a short private base directory). Each case builds its own toy git repo: no clone of the
real repo, nothing outside the temporary directory is written.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import replay_login as rl  # noqa: E402

PKG = "pkg"
LOGIN = r'''#!/bin/bash
# toy login: bash -s <M> <mode>
M=$1; MODE=$2
P=/pscratch/sd/j/josephrb
URL=https://github.com/josephbaileyy/MINERvA-OmniFold
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
stop() { echo "STOP $*"; exit 2; }
trap 'squeue -u josephrb -h >/dev/null 2>&1 || :' EXIT   # an exit path that makes an unanswered live call
case "$MODE" in
  smoke) PW=$P/toy-smoke ;;
  *) echo "STOP mode must be smoke"; exit 2 ;;
esac
[[ $M =~ ^[0-9a-f]{40}$ ]] || { echo "STOP M is not 40 hex"; exit 2; }
sq=$(squeue --me -h -o '%i %j') || stop "squeue failed"
[ -z "$(printf '%s' "$sq" | awk 'index($2, "toy") == 1')" ] || stop "a toy job is queued"
sa=$(sacct -X -n -P -S now-14days -u josephrb) || stop "sacct failed"
mkdir "$PW" || stop "could not reserve $PW"
W=$PW/wrapper
git clone --quiet "$URL" "$W" && git -C "$W" checkout --quiet --detach "$M" || stop clone
(cd "$W" && sha256sum -c "$W/pkg/bound.sha256") || stop "bound blobs differ"
"$PYL" -I -B "$W/pkg/check_a.py" || stop "check_a"
unset PYTHONPATH
"$PYL" -I -B "$W/pkg/check_b.py" || stop "check_b"
"$PYL" -I -B "$W/pkg/preflight.py" --pass preflight --tables "$W/pkg/check_a.py$3:@ASHA@" ${4:+--note "$4"} \
  || stop "the preflight"
id=$(sbatch --parsable --hold -A m3246_g -q debug -C gpu -t 00:30:00 -J toy_main "$W/pkg/job.sh") || stop "sbatch"
sj=$(scontrol show job "$id") || stop "scontrol show"
[[ $sj == *"TimeLimit=00:30:00"* ]] || stop "time limit"
echo "SUBMITTED toy=$id"
'''.replace("@ASHA@", hashlib.sha256(b"print('check_a ok')\n").hexdigest())


# check_b runs git from python (close_fds): a NESTED stub call, which cannot write a trace mark
CHECK_B = "import subprocess\nsubprocess.run(['git', '--version'], check=True, capture_output=True)\nprint('check_b ok')\n"


def write(path, body):
    with open(path, "w") as f:
        f.write(body)


def git(repo, *a, **kw):
    return subprocess.run(["git", "-C", repo] + list(a), check=True, capture_output=True, text=True, **kw).stdout


def find_bash():
    b = os.environ.get("L06_BASH")
    if b:
        return b
    for c in [shutil.which("bash"), "/usr/bin/bash", "/bin/bash"]:
        if c and subprocess.run([c, "-c", "[ ${BASH_VERSINFO[0]} -ge 4 ]"]).returncode == 0:
            return c
    return None


class ToyReplay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bash = find_bash()
        if not cls.bash:
            raise unittest.SkipTest("no bash >= 4 (set L06_BASH)")
        base = os.environ.get("L06_TMP") or None
        cls.T = tempfile.mkdtemp(prefix="t6.", dir=base)
        os.chmod(cls.T, 0o700)
        cls.repo = os.path.join(cls.T, "repo")
        os.makedirs(os.path.join(cls.repo, PKG))
        files = {"login.sh": LOGIN, "check_a.py": "print('check_a ok')\n", "check_b.py": CHECK_B,
                 "preflight.py": "import os, sys\nsys.exit(0 if os.path.exists('/nonexistent-staged-input') else 3)\n",
                 "job.sh": "#!/bin/bash\necho job\n"}
        for n, body in files.items():
            write(os.path.join(cls.repo, PKG, n), body)
        bound = "".join("%s  %s/%s\n" % (hashlib.sha256(files[n].encode()).hexdigest(), PKG, n)
                        for n in ("check_a.py", "check_b.py", "job.sh"))
        write(os.path.join(cls.repo, PKG, "bound.sha256"), bound)
        sl = hashlib.sha256(LOGIN.encode()).hexdigest()
        write(os.path.join(cls.repo, PKG, "connect.sh"), "SL=$HERE/login.sh\nSL_SHA=%s\n" % sl)
        subprocess.run(["git", "init", "-q", cls.repo], check=True)
        git(cls.repo, "add", "-A")
        git(cls.repo, "-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "-q", "-m", "toy")
        cls.sha = git(cls.repo, "rev-parse", "HEAD").strip()
        git(cls.repo, "update-ref", "refs/remotes/origin/main", cls.sha)
        cls.lines = {g["line"]: g["text"] for g in rl.scan_gates(LOGIN)}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.T, ignore_errors=True)

    def line(self, needle):
        hits = [ln for ln, t in self.lines.items() if needle in t]
        self.assertEqual(len(hits), 1, (needle, hits))
        return hits[0]

    def spec(self, **over):
        cls = {}
        for ln, t in self.lines.items():
            c = "C"
            if any(w in t for w in ("squeue", "toy job", "sacct", "reserve", "clone", "sbatch", "scontrol",
                                    "time limit")):
                c = "S"
            if "preflight" in t:
                c = "L"
            cls[str(ln)] = c + " toy"
        s = {"package": "toy", "login": PKG + "/login.sh", "connect": PKG + "/connect.sh",
             "login_digest": hashlib.sha256(LOGIN.encode()).hexdigest(), "argv": ["{M}", "smoke"],
             "pyl": "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3",
             "rewrite_counts": {"/pscratch/": 1, "/global/": 1}, "slurm": "emulate",
             "answers": {"pyl": [{"argv_has": ["preflight.py"], "rc": 0, "stdout": "answered\n"}]},
             "gates": cls, "cases": {}}
        for k, v in over.items():
            s[k] = v
        p = os.path.join(self.T, "spec-%s.json" % self.id().split(".")[-1])
        write(p, json.dumps(s))
        return p

    def run_kit(self, spec, *extra):
        argv = ["--spec", spec, "--sha", self.sha, "--repo", self.repo, "--bash", self.bash, "--python", sys.executable,
                "--tool-path", os.environ.get("L06_TOOLPATH", "/usr/bin:/bin"), "--tmp", self.T, "--timeout", "120", "--refs-from", "tracking",
                "--json", os.path.join(self.T, "r.json")] + list(extra)
        rc = rl.main(argv)
        r = json.loads(rl.rd(os.path.join(self.T, "r.json"))) if rc != 2 else None
        return rc, r

    # --- verdicts
    def test_baseline_completes_and_every_c_gate_passes(self):
        rc, r = self.run_kit(self.spec())
        self.assertEqual((rc, r["verdict"]), (0, "COMPLETE"))
        self.assertTrue(r["K0"]["ok"])
        bad = [g for g in r["gates"] if g["class"] == "C" and g["outcome"] != "PASS" and "mode must" not in g["text"]]
        self.assertEqual(bad, [])

    def test_planted_bound_blob_fails_at_the_bound_gate(self):
        s = self.spec(cases={"b": {"plants": [{"kind": "blob", "path": PKG + "/check_b.py"}], "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "b")
        self.assertEqual((rc, r["verdict"], r["verdict_line"]), (1, "FAIL", self.line("bound blobs differ")))
        self.assertNotEqual(r["M"], self.sha)

    def test_planted_queue_fails_at_the_queue_gate(self):
        s = self.spec(cases={"q": {"plants": [], "answers": {"squeue": [{"argv_has": ["--me"],
                                                                        "stdout": "1 toy_main\n"}]}, "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "q", "--expect", "FAIL@L%d" % self.line("a toy job is queued"))
        self.assertEqual(rc, 0)

    def test_unanswered_live_call_is_stopped_live(self):
        s = self.spec(cases={"u": {"plants": [], "answers_replace": {"sacct": []}, "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "u")
        self.assertEqual((r["verdict"], r["verdict_line"]), ("STOPPED-LIVE", self.line("sacct failed")))
        self.assertEqual(rc, 0)
        self.assertIn("UNANSWERED", [c["kind"] for c in r["stub_calls"]])

    def test_terminal_slurm_is_stopped_live_at_sbatch(self):
        rc, r = self.run_kit(self.spec(slurm="terminal"))
        self.assertEqual((rc, r["verdict"], r["verdict_line"]), (0, "STOPPED-LIVE", self.line('stop "sbatch"')))

    def test_unanswered_l_gate_is_stopped_live(self):
        rc, r = self.run_kit(self.spec(answers={}))
        self.assertEqual((rc, r["verdict"], r["verdict_line"]), (0, "STOPPED-LIVE", self.line("the preflight")))

    def test_a_c_gate_refusal_is_fail(self):
        s = self.spec(cases={"c": {"plants": [], "argv": ["NOTHEX", "smoke"], "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "c")
        self.assertEqual((rc, r["verdict"], r["verdict_line"]), (1, "FAIL", self.line("M is not 40 hex")))

    def test_watched_variable_before_the_unset_is_a_leak(self):
        rule = [{"vars": ["PYTHONPATH"], "calls": ["check_a.py"]}]
        rc, r = self.run_kit(self.spec(env_must_not_reach=rule))
        self.assertEqual((rc, r["verdict"]), (1, "FAIL"))
        self.assertTrue(r["env_leaks"] and "check_a.py" in r["env_leaks"][0])

    def test_watched_variable_after_the_unset_is_not_a_leak(self):
        rule = [{"vars": ["PYTHONPATH"], "calls": ["check_b.py", "sbatch"]}]
        rc, r = self.run_kit(self.spec(env_must_not_reach=rule))
        self.assertEqual((rc, r["verdict"], r["env_leaks"]), (0, "COMPLETE", []))

    def test_planted_bash_env_is_sourced_and_reaches_sbatch(self):
        s = self.spec(cases={"e": {"plants": [{"kind": "file", "id": "be", "path": "{ROOT}/be.sh",
                                               "content": "echo BE-SOURCED\n"}],
                                   "env": {"BASH_ENV": "{ROOT}/be.sh"}, "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "e")
        self.assertEqual(r["verdict"], "COMPLETE")
        self.assertIn("BE-SOURCED", r["console"])
        sb = [c for c in r["stub_calls"] if c["cmd"] == "sbatch"]
        self.assertEqual(sb[0]["env"].get("BASH_ENV"), "{ROOT}/be.sh")

    # --- read 9 (ens-build, 1121e7ab): B1 B3 M4 M5
    def test_b3_a_bad_table_argument_to_an_answered_preflight_fails(self):
        s = self.spec(cases={"t": {"plants": [], "argv": ["{M}", "smoke", ".bad"], "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "t")
        self.assertEqual((rc, r["verdict"]), (1, "FAIL"))
        self.assertTrue(r["bad_pinned_args"] and ".bad" in r["bad_pinned_args"][0])

    def test_b3_call_check_on_the_preflight_flags(self):
        ok = [{"argv_has": ["preflight.py"], "flags": {"--pass": "preflight"}}]
        self.assertEqual(self.run_kit(self.spec(call_checks=ok))[1]["verdict"], "COMPLETE")
        bad = [{"argv_has": ["preflight.py"], "flags": {"--pass": "submit"}}]
        rc, r = self.run_kit(self.spec(call_checks=bad))
        self.assertEqual((rc, r["verdict"]), (1, "FAIL"))
        twice = [{"argv_has": ["preflight.py"], "count": 2}]
        self.assertEqual(self.run_kit(self.spec(call_checks=twice))[1]["verdict"], "FAIL")

    def test_b3_call_checks_see_whole_arguments_past_200_chars(self):
        long = "n" * 230 + "END"
        rule = [{"argv_has": ["preflight.py", "END"], "flags": {"--note": long}}]
        s = self.spec(call_checks=rule, cases={"t": {"plants": [], "argv": ["{M}", "smoke", "", long], "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "t")
        self.assertEqual((r["call_check_failures"], r["verdict"]), ([], "COMPLETE"))

    def test_m4_an_exit_trap_live_call_after_an_s_refusal_keeps_it_a_fail(self):
        bad = "JobId=990000001 JobName=toy_main\n   TimeLimit=01:00:00\n"
        s = self.spec(cases={"t": {"plants": [], "answers": {"scontrol": [{"argv_has": ["show"], "stdout": bad}]},
                                   "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "t")
        self.assertEqual((r["verdict"], r["verdict_line"]), ("FAIL", self.line("time limit")))
        self.assertTrue(r["call_order_ok"])
        self.assertEqual(r["stub_calls"][-1]["kind"], "UNANSWERED")   # the trap's squeue, after the stop

    def test_m4_nested_unmarked_calls_keep_the_order_check_green(self):
        rc, r = self.run_kit(self.spec())
        self.assertEqual((r["verdict"], r["call_order_ok"]), ("COMPLETE", True))
        nested = [c for c in r["stub_calls"] if not c["marked"]]
        self.assertTrue(nested and nested[0]["cmd"] == "git" and nested[0]["argv"] == ["--version"], nested[:1])

    def test_m4_a_printed_stop_that_was_not_traced_is_not_complete(self):
        s = self.spec(cases={"p": {"plants": [], "answers": {"pyl": [{"argv_has": ["check_b.py"], "rc": 0,
                                                                     "stdout": "STOP from a child\n"}]}, "expect": "x"}})
        rc, r = self.run_kit(s, "--case", "p")
        self.assertEqual((rc, r["verdict"]), (1, "FAIL"))
        self.assertIn("STOP line was printed", r["verdict_why"])

    def test_m4_a_positive_case_with_an_unrun_c_gate_fails(self):
        mode = self.line("mode must be smoke")
        s = self.spec(cases={"smoke": {"plants": [], "expect": "COMPLETE"}})
        rc, r = self.run_kit(s, "--case", "smoke")
        self.assertEqual((r["verdict"], r["c_not_run"]), ("FAIL", [mode]))
        s = self.spec(cases={"smoke": {"plants": [], "expect": "COMPLETE", "c_not_run_ok": [mode]}})
        self.assertEqual(self.run_kit(s, "--case", "smoke")[1]["verdict"], "COMPLETE")

    def test_m4_a_write_into_the_repo_tree_fails(self):
        s = self.spec(cases={"w": {"plants": [{"kind": "file", "id": "be", "path": "{ROOT}/be.sh",
                                               "content": "touch %s/stray\n" % self.repo}],
                                   "env": {"BASH_ENV": "{ROOT}/be.sh"}, "expect": "x"}})
        try:
            rc, r = self.run_kit(s, "--case", "w")
            self.assertEqual((rc, r["verdict_why"]), (1, "the --repo working tree changed during the replay"))
        finally:
            os.remove(os.path.join(self.repo, "stray"))

    def test_b1_m_on_no_served_head_refuses(self):
        git(self.repo, "-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "-q", "--allow-empty", "-m", "x")
        off = git(self.repo, "rev-parse", "HEAD").strip()
        git(self.repo, "reset", "-q", "--hard", self.sha)
        argv = ["--spec", self.spec(), "--sha", off, "--repo", self.repo, "--bash", self.bash, "--tmp", self.T,
                "--refs-from", "tracking", "--tool-path", os.environ.get("L06_TOOLPATH", "/usr/bin:/bin")]
        self.assertEqual(rl.main(argv), 2)

    def test_refuses_a_non_gnu_awk(self):
        d = os.path.join(self.T, "mawkbin")
        os.makedirs(d, exist_ok=True)
        write(os.path.join(d, "awk"), "#!/bin/sh\necho 'mawk 1.3.4'\n")
        os.chmod(os.path.join(d, "awk"), 0o755)
        argv = ["--spec", self.spec(), "--sha", self.sha, "--repo", self.repo, "--bash", self.bash, "--tmp", self.T,
                "--refs-from", "tracking", "--tool-path", d + ":" + os.environ.get("L06_TOOLPATH", "/usr/bin:/bin")]
        self.assertEqual(rl.main(argv), 2)

    def test_k0_mismatch_fails_a_complete_replay(self):
        rc, r = self.run_kit(self.spec(connect=PKG + "/bound.sha256"))
        self.assertEqual((r["verdict"], r["K0"]["ok"], rc), ("COMPLETE", False, 1))

    def test_expect_mismatch_exits_1(self):
        rc, r = self.run_kit(self.spec(), "--expect", "FAIL@L1")
        self.assertEqual(rc, 1)

    # --- refusals (exit 2, nothing judged)
    def test_refuses_a_spec_for_other_login_bytes(self):
        rc, _ = self.run_kit(self.spec(login_digest="0" * 64))
        self.assertEqual(rc, 2)

    def test_refuses_an_unclassified_gate(self):
        s = json.loads(rl.rd(self.spec()))
        s["gates"].pop(str(self.line("check_b")))
        p = os.path.join(self.T, "spec-unclassified.json")
        write(p, json.dumps(s))
        self.assertEqual(self.run_kit(p)[0], 2)

    def test_refuses_an_n_class_without_a_reason(self):
        s = json.loads(rl.rd(self.spec()))
        s["gates"][str(self.line("check_b"))] = "N"
        p = os.path.join(self.T, "spec-n.json")
        write(p, json.dumps(s))
        self.assertEqual(self.run_kit(p)[0], 2)

    def test_refuses_a_rewrite_count_drift(self):
        self.assertEqual(self.run_kit(self.spec(rewrite_counts={"/pscratch/": 2, "/global/": 1}))[0], 2)

    def test_refuses_bash_3(self):
        fake = os.path.join(self.T, "bash3")
        write(fake, "#!/bin/sh\necho 3.2\n")
        os.chmod(fake, 0o755)
        argv = ["--spec", self.spec(), "--sha", self.sha, "--repo", self.repo, "--bash", fake, "--tmp", self.T]
        self.assertEqual(rl.main(argv), 2)

    def test_the_temporary_world_is_removed(self):
        before = set(os.listdir(self.T))
        self.run_kit(self.spec())
        self.assertEqual({n for n in set(os.listdir(self.T)) - before if n.startswith("l06.")}, set())


class Scan(unittest.TestCase):
    def test_heredoc_bodies_and_comments_are_not_gates(self):
        text = "a=1\n# stop here\ncat > f <<'SUMS'\nx || stop y\nSUMS\nb || stop z\n"
        self.assertEqual([g["line"] for g in rl.scan_gates(text)], [6])

    def test_a_continued_command_spans_its_lines(self):
        text = "x \\\n  && y \\\n  || stop q\n"
        self.assertEqual(rl.scan_gates(text)[0]["span"], [1, 3])

    def test_a_multi_line_quoted_command_spans_back_to_its_first_line(self):
        # xtrace reports such a command at its FIRST line (copy_login L184-L229 at #2056's head)
        text = ("# it's a comment, not a quote\n"
                "f() {\n"
                "  \"$PYL\" -c 'import sys\n"
                "print(\"a\")' \"$1\" <<< \"$x\" \\\n"
                "    || stop \"parse\"\n"
                "}\n"
                "echo \"${#A[@]} $# done\" || stop b\n")
        self.assertEqual([(g["line"], g["span"]) for g in rl.scan_gates(text)], [(5, [3, 5]), (7, [7, 7])])

    def test_root_rewrite_skips_embedded_paths(self):
        s = 'P=/pscratch/a; S=$PW/refs-s7/pscratch/b; "/global/x"'
        out, n = rl.ROOT_RE["/pscratch/"].subn("R/pscratch/", s)
        self.assertEqual((n, "refs-s7/pscratch/b" in out), (1, True))


class Repin(unittest.TestCase):
    """repin_spec.repin: carry classes and case lines by identical unique text; refuse what needs a hand review."""
    OLD = b"a=1\n[ -n \"$a\" ] || stop one\nb=2 || stop two\n"
    SPEC = {"login_digest": "x", "gates": {"2": "C one", "3": "C two"},
            "cases": {"p": {"expect": "FAIL@L3", "c_not_run_ok": [2]}, "q": {"expect": "COMPLETE"}}}

    def test_moved_lines_are_carried_and_cases_remapped(self):
        import repin_spec
        new = b"# new comment\na=1\n[ -n \"$a\" ] || stop one\nb=2 || stop two\n"
        out, problems, moved = repin_spec.repin(self.SPEC, self.OLD, new)
        self.assertEqual(problems, [])
        self.assertEqual(out["gates"], {"3": "C one", "4": "C two"})
        self.assertEqual(out["cases"]["p"], {"expect": "FAIL@L4", "c_not_run_ok": [3]})
        self.assertEqual(out["login_digest"], hashlib.sha256(new).hexdigest())
        self.assertEqual(moved, {2: 3, 3: 4})

    def test_a_new_or_changed_gate_refuses(self):
        import repin_spec
        new = b"a=1\n[ -n \"$a\" ] || stop one\nb=3 || stop two\nc || stop three\n"
        _, problems, _ = repin_spec.repin(self.SPEC, self.OLD, new)
        self.assertTrue(any("old gate L3" in p for p in problems), problems)
        self.assertTrue(any("new gate L3 is unclassified" in p for p in problems), problems)
        self.assertTrue(any("new gate L4 is unclassified" in p for p in problems), problems)
        self.assertTrue(any("case line L3" in p for p in problems), problems)


    def test_a_gate_whose_text_now_occurs_twice_refuses(self):
        import repin_spec
        new = b"a=1\n[ -n \"$a\" ] || stop one\nb=2 || stop two\nb=2 || stop two\n"
        _, problems, _ = repin_spec.repin(self.SPEC, self.OLD, new)
        self.assertTrue(any(p.startswith("old gate L3 (2 matches") for p in problems), problems)

    def test_a_case_value_naming_a_word_the_login_dropped_refuses(self):
        import repin_spec
        old = b"PW=/p/run-resmoke2; Q=debug\n" + self.OLD
        new = b"PW=/p/run-resmoke3; Q=regular\n" + self.OLD
        spec = json.loads(json.dumps(self.SPEC))
        spec["gates"] = {"3": "C one", "4": "C two"}
        spec["cases"]["p"] = {"expect": "COMPLETE", "call_checks": [{"argv_has": ["-J"], "flags": {"-q": "debug"}}],
                              "plants": [{"kind": "dir", "path": "{ROOT}/p/run-resmoke2.sealed"}]}
        _, problems, _ = repin_spec.repin(spec, old, new)
        self.assertTrue(any("'debug'" in p for p in problems), problems)
        self.assertTrue(any("'run-resmoke2'" in p and "plants" not in p and ".sealed" in p for p in problems), problems)
        spec["cases"]["p"]["call_checks"][0]["flags"]["-q"] = "regular"
        spec["cases"]["p"]["plants"][0]["path"] = "{ROOT}/p/run-resmoke3.sealed"
        _, problems, _ = repin_spec.repin(spec, old, new)
        self.assertEqual(problems, [])


class SlurmEmulator(unittest.TestCase):
    """The emulated sbatch/scontrol records, run as the stubs a replay writes (no bash needed)."""

    def setUp(self):
        self.T = tempfile.mkdtemp(prefix="l06emu")
        self.addCleanup(shutil.rmtree, self.T, True)
        cfg = {"log": os.path.join(self.T, "stubs.jsonl"), "watch": [], "root": self.T, "url": rl.URL,
               "clone_source": "", "real_git": "", "real_python": sys.executable, "answers": {}, "terminal": [],
               "slurm": "emulate", "slurm_state": os.path.join(self.T, "slurm.json"), "unroot": [],
               "trace": os.path.join(self.T, "trace.txt")}
        rl.wr(os.path.join(self.T, "stubs.json"), json.dumps(cfg))
        for name in ("sbatch", "scontrol"):
            rl.write_exec(os.path.join(self.T, name), rl.STUB.format(py=sys.executable, xfd=rl.XFD, name=name,
                                                                     cfg=os.path.join(self.T, "stubs.json")))

    def call(self, name, *argv):
        r = subprocess.run([os.path.join(self.T, name)] + list(argv), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r.stdout

    def record(self, *sbatch_argv):
        jid = self.call("sbatch", "--parsable", *sbatch_argv).strip()
        return jid, self.call("scontrol", "show", "job", jid)

    def test_a_pending_array_is_one_record_shaped_as_nersc_prints_it(self):
        jid, rec = self.record("-A", "m3246_g", "-C", "gpu", "--gpus-per-node=4", "-q", "regular", "-t", "01:15:00",
                               "--array=0-10%11", "--dependency=afterok:990000000", "-J", "ensarra_main_uni", "job.sh")
        first = rec.split("\n")[0]
        self.assertEqual(first, "JobId=%s ArrayJobId=%s ArrayTaskId=0-10%%11 ArrayTaskThrottle=11 JobName=ensarra_main_uni"
                         % (jid, jid))
        self.assertEqual(sum(1 for l in rec.split("\n") if l.startswith("JobId=")), 1)
        self.assertIn(" Reason=Dependency Dependency=afterok:990000000", rec)
        _, plain = self.record("-A", "m3246_g", "-q", "regular", "-t", "00:15:00", "-J", "ensarra_first_uni", "job.sh")
        self.assertNotIn("Array", plain)

    def test_an_xfer_record_is_shaped_as_nersc_prints_it(self):
        jid, rec = self.record("--hold", "-A", "m3246", "-q", "xfer", "--licenses=SCRATCH", "-t", "00:30:00",
                               "-J", "enscopy_list", "--chdir", "/pscratch/x/pw", "job.sh")
        lines = [l.strip() for l in rec.strip().split("\n")]
        self.assertTrue(all(lines), "a blank line inside the record")
        self.assertTrue(lines[0].startswith("JobId=%s " % jid))
        toks = " ".join(l for l in lines if not l.startswith(("AdminComment=", "WorkDir=", "StdOut="))).split()
        self.assertEqual([t for t in toks if t.startswith("Licenses=")], ["Licenses=scratch:1,u2:1,hpss:1"])
        for t in ("JobState=PENDING", "Reason=JobHeldUser", "QOS=xfer", "Partition=cron", "NumNodes=1",
                  "TimeLimit=00:30:00", "JobName=enscopy_list", "Account=m3246"):
            self.assertIn(t, toks)
        admin = [l for l in lines if l.startswith("AdminComment=")]
        self.assertEqual(len(admin), 1)
        self.assertEqual(json.loads(admin[0][len("AdminComment="):])["licenses"], "scratch:1,u2:1,hpss:1")
        self.assertIn("WorkDir=/pscratch/x/pw", lines)

    def test_a_gpu_record_has_no_blank_line_and_no_licenses_unless_asked(self):
        _, rec = self.record("--hold", "-A", "m3246_g", "-q", "debug", "-C", "gpu", "-t", "00:30:00", "-J", "t", "j.sh")
        lines = [l.strip() for l in rec.strip().split("\n")]
        self.assertTrue(all(lines), "a blank line inside the record")
        self.assertNotIn("Licenses=", rec)
        self.assertNotIn("AdminComment=", rec)
        self.assertIn("NumNodes=1-1", rec)


if __name__ == "__main__":
    unittest.main(verbosity=2)
