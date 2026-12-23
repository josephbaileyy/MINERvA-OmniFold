"""The launch script of the real run, start to end, with every step program replaced by a copy of a rehearsal's output.

    test_run_added.py WORKTREE REHEARSAL_DIR SCRATCH      (SCRATCH is new; the closed folder is /home/agent/ens-build-closed-test, and must be new)

Real here: run_added.py's three parts, its guards, v2_closed.py's folder and commits, both makers with the real given files, and the way the GO and the
replay's record come from main. Made up: the programs' outputs, and a "main" in SCRATCH, which is WORKTREE's commit plus a GO file. The accepted
assembly is hashed, not opened. It removes nothing."""
import contextlib
import io
import os
import shutil
import subprocess
import sys
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import added_steps  # noqa: E402
import run_added as ra  # noqa: E402

W, REH, S = (Path(p).resolve() for p in sys.argv[1:4])
D, OLD = Path("/home/agent/ens-build-closed-test"), REH / "repo/docs/orchestration/state/v2-5d-20261222/projection"
ID = ["-c", "user.name=test", "-c", "user.email=test@invalid", "-c", "core.hooksPath=/dev/null"]
GO = "docs/orchestration/state/v2-5d-20261222/GO-TEST.md"
calls = []


def git(root, *a):
    return subprocess.run(["git", "-C", str(root), *ID, *a], check=True, capture_output=True, text=True).stdout.strip()


def fake(self, name, program, *argv):
    """A step: its program must be in the clone, every file it is given must be there, its output must be new."""
    argv = [str(a) for a in argv]
    assert (self.repo / "nd-unfolding" / program).is_file(), program
    opt = {k: v for k, v in zip(argv, argv[1:]) if k.startswith("--")}
    out = Path(opt.pop("--out", None) or opt.pop("--out-dir"))
    assert not out.exists(), out
    for k, v in opt.items():
        assert not v.startswith("/") or Path(v).exists(), (name, k, v)
        if k.endswith("sha256") and k != "--expect-inputs-sha256":
            assert len(v) == 64, (name, k)
    if "--inputs" in opt and "--expect-inputs-sha256" in opt:
        assert added_steps.sha(opt["--inputs"]) == opt["--expect-inputs-sha256"], name
    old = OLD / out.relative_to(self.v2) if out.is_relative_to(self.v2) else REH / "runs" / out.relative_to(self.r)
    if old.is_dir():
        shutil.copytree(old, out)
    else:
        shutil.copy(old, out)
        if name == "convert":
            shutil.copy(old.with_suffix(".json"), out.with_suffix(".json"))
    calls.append(name)


def part(*argv):
    said = io.StringIO()
    with mock.patch.object(sys, "argv", ["run_added.py", *map(str, argv)]), contextlib.redirect_stdout(said):
        try:
            ra.main()
        except SystemExit as e:
            return said.getvalue(), str(e)
    return said.getvalue(), None


def ok(what, good):
    print(("ok   " if good else "FAIL ") + what, flush=True)
    if not good:
        raise SystemExit(1)


assert not D.exists() and not S.exists()
S.mkdir()
for name, src in (("main", W), ("tree", S / "main")):
    subprocess.run(["git", "clone", "-q", "--shared", "--no-checkout", "--no-tags", str(src), str(S / name)], check=True)
    git(S / name, "sparse-checkout", "init", "--no-cone")
    (S / name / ".git/info/sparse-checkout").write_text("/nd-unfolding/v2_closed.py\n/" + GO + "\n")
    git(S / name, "checkout", "-q", "-B", "main", git(W, "rev-parse", "HEAD") if name == "main" else "origin/main")
os.environ.update(ra.ONE)
sha = added_steps.sha
r5a, vf = REH / "runs/5a.json", REH / "runs/vf_block.npz"
proj = ("projection", "--inflation", vf, sha(vf), "--go", GO)
with mock.patch.object(ra, "D", D), mock.patch.object(ra, "W", S / "tree"), mock.patch.object(added_steps.Steps, "step", fake):
    with mock.patch.dict(os.environ, {"OPENBLAS_CORETYPE": "Haswell"}):
        ok("the wrong processor setting stops it", "STOP: set" in part("cresp")[1])
    with mock.patch.object(ra, "NPZ", "0" * 64):
        ok("another assembly stops it", "not the accepted one" in part("cresp")[1])
    ok("nothing was made or run so far", not D.exists() and not calls)
    said, stop = part("cresp")
    ok("part 1 runs", stop is None and calls == ["convert", "cresp"] and "PART 1 DONE" in said)
    ok("part 1 a second time stops", part("cresp")[1] is not None and len(calls) == 2)
    ok("a wrong sha256 of the 5A readout stops part 2", part("periods", "--readout-5a", r5a, "0" * 64)[1] is not None and len(calls) == 2)
    said, stop = part("periods", "--readout-5a", r5a, sha(r5a))
    ok("part 2 runs", stop is None and calls[2:] == ["run-periods"] and "PART 2 DONE" in said)
    try:
        part(*proj)
        ok("without the GO file on main part 3 stops", False)
    except subprocess.CalledProcessError:
        ok("without the GO file on main part 3 stops", len(calls) == 3)
    for text, what in (("not yet: V2-PROJ FIRST NUMBER GO\n", "a GO file without the bare line stops part 3"), ("made up\nV2-PROJ FIRST NUMBER GO\n", None)):
        (S / "main" / GO).parent.mkdir(parents=True, exist_ok=True)
        (S / "main" / GO).write_text(text)
        git(S / "main", "add", "--sparse", GO)
        git(S / "main", "commit", "-q", "-m", "GO")
        if what:
            ok(what, "has no line" in part(*proj)[1] and len(calls) == 3)
    said, stop = part(*proj)
    ok(f"part 3 runs{'' if stop is None else ': ' + stop}", stop is None and calls[3:] == ["measure", "check", "compare", "check-compare", "figure"] and "PART 3 DONE" in said)
    ok("the closed clone is clean and all is committed", git(D / "repo", "status", "--porcelain") == "")
print("PASS")
