#!/usr/bin/env python3
"""Run CI's "records" checks here, against a base, before a branch is pushed for the first time.

    python3 tools/records_checks_local.py [--base origin/main] [--all]
    python3 tools/records_checks_local.py --self-test

Why: the pre-commit hook judges only the lines of the commit that is being made. A commit that was made where the hook
doesn't run (a closed folder of nd-unfolding/v2_closed.py) is never looked at again by a later commit or merge. CI
looks at everything the branch adds. This program does the same here (#2738, 2026-12-23).

It takes the commands from the `records` job of .github/workflows/record-checks.yml, so there is no second list. A step
that it can't read stops it. The four long suites (LONG) run only with --all; without it they are named as NOT RUN.
Exit 0: every command that ran passed. 1: one failed, or a check changed the checkout. 2: nothing was checked.
"""
import concurrent.futures
import os
import re
import subprocess
import sys

WORKFLOW = ".github/workflows/record-checks.yml"
SETUP = {"checkout", "python", "zsh", "git-identity", "resolve-base", "clean-checkout"}   # CI's own machine, not checks
LONG = ("test_object_identity_checks.py", "test_oi136_failopen_inventory_ratchet.py",
        "test_oi136_rooted_insert_ratchet.py", "tools/registry/test_registry.py")


class Unreadable(Exception):
    pass


def commands(text):
    """The commands of the records job, in order."""
    job = re.search(r"^  records:\n(.*?)(?=^  [A-Za-z0-9_-]+:|\Z)", text, re.M | re.S)
    steps = job and re.search(r"^    steps:\n(.*)", job[1], re.M | re.S)
    if not steps:
        raise Unreadable("there is no job `records` with steps")
    out = []
    for step in re.split(r"^(?=      - )", steps[1], flags=re.M)[1:]:
        lines = [l for l in step.splitlines() if l.strip() and not l.lstrip().startswith("#")]
        anchor = re.fullmatch(r"      - &([a-z-]+)", lines[0])
        if anchor and anchor[1] in SETUP:
            continue
        keys = [m[1] for l in lines if (m := re.match(r"      (?:- |  )([a-z-]+):", l))]
        run = [m[1] for l in lines if (m := re.fullmatch(r"        run: (python3 \S.*)", l))]
        if sorted(keys) != ["if", "name", "run"] or len(run) != 1 or len(lines) != 3:
            raise Unreadable(f"a step in a form this program doesn't know: {lines[0].strip()}")
        out.append(run[0].strip())
    if not out:
        raise Unreadable("the job has no checks")
    return out


def split(cmds, everything):
    """(to run, left out). Each name in LONG must still belong to exactly one command."""
    long = [c for c in cmds if any(c.endswith(n) for n in LONG)]
    if len(long) != len(LONG):
        raise Unreadable("the long suites aren't those that this program names")
    return (cmds, []) if everything else ([c for c in cmds if c not in long], long)


def run_all(cmds, base, cwd, workers=3):
    env = dict(os.environ, BASE=base, PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1")

    def one(c):
        r = subprocess.run(["bash", "-c", c], cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        return c, r.returncode, r.stdout

    failed = 0
    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for c, rc, said in pool.map(one, cmds):
            print("PASS" if rc == 0 else f"FAIL (exit {rc})", c, flush=True)
            if rc:
                failed += 1
                print("    " + "\n    ".join(said.rstrip().splitlines()[-30:]), flush=True)
    return failed


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=True).stdout.strip()


def main(base, everything, cwd=None, workers=3):
    try:
        cwd = git(cwd, "rev-parse", "--show-toplevel")
        if git(cwd, "status", "--porcelain", "--untracked-files=all"):
            print("NOTHING CHECKED: the checkout isn't clean, and the checks read the last commit")
            return 2
        sha = git(cwd, "rev-parse", "--verify", f"{base}^{{commit}}")
        cmds, left = split(commands(git(cwd, "show", f"HEAD:{WORKFLOW}") + "\n"), everything)
    except (subprocess.CalledProcessError, Unreadable) as e:
        print("NOTHING CHECKED:", (getattr(e, "stderr", None) or str(e)).strip())
        return 2
    print(f"HEAD {git(cwd, 'rev-parse', 'HEAD')} against {base} = {sha} (as last fetched)")
    failed = run_all(cmds, base, cwd, workers)
    for c in left:
        print("NOT RUN (long; CI runs it, or use --all)", c)
    dirty = git(cwd, "status", "--porcelain", "--untracked-files=all")
    if dirty:
        print("a check changed the checkout:\n" + dirty)
    print(f"{len(cmds)} commands ran, {failed} failed, {len(left)} not run")
    return 1 if failed or dirty else 0


def self_test():
    import contextlib
    import io
    import pathlib
    import tempfile

    bad = []

    def case(name, ok):
        print("PASS" if ok else "FAIL", name)
        if not ok:
            bad.append(name)

    def step(cmd, name="x"):
        return f'      - name: "{name}"\n        if: ${{{{ !cancelled() }}}}\n        run: {cmd}\n\n'

    longs = "".join(step(f"python3 {n}") for n in LONG)
    head = "jobs:\n  records:\n    runs-on: x\n    steps:\n      - &checkout\n        name: c\n        uses: y\n\n"
    tail = "  note:\n    steps:\n" + step("python3 other.py")

    def unreadable(text, everything=False):
        try:
            split(commands(text), everything)
        except Unreadable:
            return True
        return False

    good = head + "      # a comment\n" + step("python3 a.py --base \"${BASE:?no}\"") + longs + tail
    case("reads the job's commands, not the setup's or another job's",
         commands(good) == ['python3 a.py --base "${BASE:?no}"'] + [f"python3 {n}" for n in LONG])
    case("leaves out exactly the long suites, and none with --all",
         split(commands(good), False) == (commands(good)[:1], commands(good)[1:]) and split(commands(good), True) == (commands(good), []))
    case("a step with several lines stops it", unreadable(head + step("|\n          python3 a.py") + longs))
    case("a step that isn't a python3 command stops it", unreadable(head + step("make check") + longs))
    case("a step with a setting of its own stops it", unreadable(head + step("python3 a.py\n        env:\n          A: b") + longs))
    case("an unknown setup step stops it", unreadable(head + "      - &other\n        name: o\n        uses: z\n\n" + longs))
    case("a renamed job stops it", unreadable(good.replace("  records:", "  record:")))
    case("a long suite that is gone stops it", unreadable(good.replace(LONG[0], "new_name.py")))

    here = pathlib.Path(__file__).resolve().parent.parent / WORKFLOW
    case("the workflow beside this program can be read", not unreadable(here.read_text()))

    with tempfile.TemporaryDirectory() as d:
        d = pathlib.Path(d)
        env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
        saved = dict(os.environ)
        os.environ.clear()
        os.environ.update(env, GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
        try:
            def commit(files):
                for name, text in files.items():
                    (d / name).parent.mkdir(parents=True, exist_ok=True)
                    (d / name).write_text(text)
                git(d, "add", "-A")
                git(d, "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "-qm", "x")

            def go(base="base"):
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    rc = main(base, False, d)
                return rc, said.getvalue()

            # the check is what the hook can't do: it looks at every line since the base, not at the last commit's
            check = ("import subprocess, sys\nd = subprocess.run(['git', 'diff', sys.argv[1] + '...HEAD'], capture_output=True, text=True).stdout\n"
                     "sys.exit('+FAULT' in d)\n")
            git(d, "init", "-q")
            commit({WORKFLOW: head + step('python3 a.py "${BASE:?no}"') + longs + tail, "a.py": check})
            git(d, "branch", "base")
            commit({"new.txt": "fine\n"})
            rc, said = go()
            case("a good branch passes, and the long suites are named as not run", rc == 0 and said.count("NOT RUN") == 4 and "1 commands ran, 0 failed, 4 not run" in said)
            commit({"old.txt": "FAULT\n"})
            commit({"later.txt": "fine\n"})
            rc, said = go()
            case("a fault in an earlier commit of the branch is found", rc == 1 and "FAIL (exit 1) python3 a.py" in said)
            case("a base that isn't there checks nothing", go("nowhere")[0] == 2)
            (d / "loose.txt").write_text("x")
            case("a checkout that isn't clean checks nothing", go()[0] == 2)
            (d / "loose.txt").unlink()
            commit({"old.txt": "fine\n", "a.py": "open('made.txt', 'w')\n"})
            rc, said = go()
            case("a check that changes the checkout is a failure", rc == 1 and "changed the checkout" in said)
        finally:
            os.environ.clear()
            os.environ.update(saved)
    print("self-test", "FAILED" if bad else "PASS")
    return 1 if bad else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    if a == ["--self-test"]:
        sys.exit(self_test())
    everything = "--all" in a
    a = [x for x in a if x != "--all"]
    if a and (len(a) != 2 or a[0] != "--base"):
        sys.exit(__doc__)
    sys.exit(main(a[1] if a else "origin/main", everything))
