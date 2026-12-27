"""run_steps.sh in a throw-away clone whose programs are replaced by stubs: every refusal, with a planted fault, and one good run of each step.

    test_run_steps.py COMMIT        COMMIT: one that holds the bound DECLARATION.md; the clone's origin/main is set to it"""
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
REL, V1 = str(HERE.relative_to(REPO)), "docs/orchestration/state/2d-closeout/ref7-rho-scan-receipt-20261208"
FOUR = ("inputs.json.txt", "projection/projection.npz", "projection/projection.json", "comparison/comparison.json")
STUB = '''import sys, pathlib
a = sys.argv
pathlib.Path(a[a.index("--out-tsv") + 1]).write_text("made up\\n")
print("ran", *[x for x in a[1:] if x.startswith("--")])
'''


def sh(*a, ok=True):
    r = subprocess.run(a, cwd=W, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    assert not ok or r.returncode == 0, (a, r.stdout, r.stderr)
    return r


def commit(what="x"):
    sh("git", "add", "-A", "-f", REL)
    sh("git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "-c", "core.hooksPath=/dev/null", "commit", "-q", "-m", what)


def step(*a):
    r = sh("bash", f"{REL}/run_steps.sh", *a, ok=False)
    return r.returncode, r.stdout + r.stderr


def refused(text, *a):
    rc, said = step(*a)
    assert rc == 3 and text in said, (text, rc, said)


tmp = Path(tempfile.mkdtemp(prefix="run-steps-"))
W = tmp / "w"
try:
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "-c", "gc.auto=0", str(REPO), str(W)], check=True)
    sh("git", "sparse-checkout", "set", "--no-cone", f"/{REL}/", f"/{V1}/", "/docs/orchestration/state/v2-5d-20261222/rho-scan/DECLARATION.md", "/nd-unfolding/v2_run_zen.py")
    sh("git", "checkout", "-q", "--detach", subprocess.run(["git", "-C", str(REPO), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip())
    D = W / REL
    D.mkdir(parents=True, exist_ok=True)
    good = sh("git", "rev-parse", sys.argv[1]).stdout.strip()
    for f in HERE.iterdir():                                   # the working files, so that a change can be tested before it is committed
        if f.is_file():
            shutil.copy(f, D / f.name)
    N = W / "docs/orchestration/state/v2-5d-own-weights-20261227/projection"       # the new projection's four files, made up
    for n in FOUR:
        (N / n).parent.mkdir(parents=True, exist_ok=True)
        (N / n).write_text(n + "\n")
    sh("git", "add", "-f", "--sparse", str(N))
    (D / "pins.json").unlink(missing_ok=True)
    for n in ("old-inputs", "blocks", "scan"):
        shutil.rmtree(D / n, ignore_errors=True)
    (D / "rho_scan_139.py").write_text(STUB)
    (D / "rho0.json").write_text("{}\n")
    commit("stubs")
    start = sh("git", "rev-parse", "HEAD").stdout.strip()

    def reset():
        sh("git", "reset", "-q", "--hard", start)
        sh("git", "clean", "-fdxq", REL)

    empty = sh("git", "-c", "user.name=test", "-c", "user.email=test@example.invalid", "commit-tree", sh("git", "mktree", "--missing").stdout.strip(), "-m", "no declaration").stdout.strip()
    sh("git", "update-ref", "refs/remotes/origin/main", empty)
    refused("the bound declaration is not on main", "blocks")
    sh("git", "update-ref", "refs/remotes/origin/main", good)
    refused("unknown step", "x")
    (D / "compare_old.py").write_text("changed\n")
    refused("uncommitted changes", "blocks")
    reset()

    # --- step 3 stops at a FAIL and keeps the output; version 1's script stops on the made-up input's checksum
    (tmp / "q.npz").write_text("made up")
    refused("first ended with rc", "old-inputs", str(tmp / "q.npz"))
    assert (D / "old-inputs/first/rc.txt").read_text() != "rc 0\n" and not (D / "old-inputs/second").exists()
    commit("a failed attempt")
    refused("old-inputs exists", "old-inputs", str(tmp / "q.npz"))
    refused("comparison 0 is not committed", "scan")
    reset()

    # --- the list of the new files: from the commit, once, and committed before step 4
    refused("pins.json is not committed", "blocks")
    rc, said = step("pins")
    pins = json.loads((D / "pins.json").read_text())
    assert rc == 0 and pins == {"folder": str(N.relative_to(W)) + "/", "sha256": {n: hashlib.sha256(f"{n}\n".encode()).hexdigest() for n in FOUR}}, (said, pins)
    commit("pins")
    refused("pins.json exists", "pins")
    start = sh("git", "rev-parse", "HEAD").stdout.strip()

    # --- step 4: a refusal is kept with its reason
    (D / "write_blocks.py").write_text('import sys\nsys.exit("STOP (check 3): made up")\n')
    commit()
    refused("the blocks were not written", "blocks")
    assert (D / "blocks/blocks.txt").read_text().splitlines()[-2:] == ["STOP (check 3): made up", "rc 1"]
    reset()

    def ready(blocks="digests", **last):
        """Steps 3 and 4 as if done, and committed."""
        reset()
        (D / "old-inputs").mkdir()
        (D / "old-inputs/commit.txt").write_text(start + "\n")
        for n in ("0", "I", "II"):
            (D / f"old-inputs/compare-{n}.txt").write_text(f"a note\ncomparison {n}: " + last.get("c" + n, "PASS") + "\n")
        (D / "blocks").mkdir()
        if blocks == "digests":
            (D / "blocks/digests.json").write_text("{}\n")
        else:
            (D / "blocks/blocks.txt").write_text(blocks)
        commit("steps 3 and 4")

    for n in ("0", "I", "II"):                                 # the planted FAIL
        ready(**{"c" + n: "FAIL, 1 differences"})
        refused(f"comparison {n} is not committed with PASS", "scan")
    ready(c0="PASS")
    (D / "old-inputs/compare-II.txt").write_text("comparison II: PASS\nTraceback\n")
    commit()
    refused("comparison II is not committed with PASS", "scan")
    for f in (D / "rho_scan_139.py", D / "fifty_digits.py", W / V1 / "rho_lib.py"):      # one changed byte, committed
        ready()
        f.write_bytes(f.read_bytes() + b"\n")
        sh("git", "add", "-f", str(f))
        commit("one byte")
        refused("a program has changed since comparison I", "scan")
    ready(blocks="Traceback (most recent call last):\nrc 1\n")
    refused("neither committed digests nor a committed refusal", "scan")
    for why in ("STOP (check 3): made up\nrc 1\n", "refused: made up\nrc 1\n"):
        ready(blocks=why)
        rc, said = step("scan")
        assert rc == 0 and "--without-blocks" in (D / "scan/out/run.txt").read_text(), said
    ready()
    rc, said = step("scan")
    ran = (D / "scan/out/run.txt").read_text()
    assert rc == 0 and ran == "ran --pins --blocks --rho0 --out-tsv\n" and ran.strip() not in said, said           # it runs, and shows nothing of its output
    commit("the scan")
    refused("a scan is already committed", "scan")
    shutil.rmtree(D / "scan")
    sh("git", "rm", "-rq", "--cached", f"{REL}/scan")
    commit("the scan removed")
    refused("a scan is already committed", "scan")             # also when a later commit took it away
    print("PASS: every refusal of run_steps.sh, a planted FAIL in each comparison, a changed byte in each program, a second scan, refused blocks, and the good run")
finally:
    shutil.rmtree(tmp)
