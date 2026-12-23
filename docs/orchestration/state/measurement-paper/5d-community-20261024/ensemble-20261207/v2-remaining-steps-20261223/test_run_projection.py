"""The launch script of part 3 alone, start to end, with every step program replaced by a copy of a rehearsal's output.

    test_run_projection.py WORKTREE REHEARSAL_DIR SCRATCH      (SCRATCH is new; the closed folder is /home/agent/ens-build-closed-test, and must be new)

As test_run_added.py. The rehearsal's folder also stands in for the first closed folder. The accepted assembly is hashed, not opened."""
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
import run_projection as rp  # noqa: E402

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
    with mock.patch.object(sys, "argv", ["run_projection.py", *map(str, argv)]), contextlib.redirect_stdout(said):
        try:
            rp.main()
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
vf = REH / "runs/vf_block.npz"
argv = ("--inflation", vf, sha(vf), "--go", GO)
before = {k: sha(REH / "runs" / k) for k in rp.BEFORE}


def on_main(path, text):
    p = S / "main" / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text)
    git(S / "main", "add", "--sparse", path)
    git(S / "main", "commit", "-q", "-m", "test")


def newest():
    git(S / "tree", "fetch", "-q", "origin", "main")
    git(S / "tree", "checkout", "-q", "-B", "main", "origin/main")


with mock.patch.object(rp, "D", D), mock.patch.object(rp, "OLD", REH), mock.patch.object(ra, "W", S / "tree"), mock.patch.object(added_steps.Steps, "step", fake):
    ok("other outputs of parts 1 and 2 stop it", "not the accepted one" in part(*argv)[1])
    with mock.patch.object(rp, "BEFORE", before):
        with mock.patch.dict(os.environ, {"OPENBLAS_CORETYPE": "Haswell"}):
            ok("the wrong processor setting stops it", "STOP: set" in part(*argv)[1])
        ok("no GO file on main stops it", "is not on main" in part(*argv)[1])
        on_main(rp.REPLAY, (OLD / "replay.json.txt").read_text() if (OLD / "replay.json.txt").exists() else "{}")
        on_main(GO, "not yet: V2-PROJ FIRST NUMBER GO\n")
        ok("a worktree behind main stops it", "newest main" in part(*argv)[1])
        newest()
        ok("a GO file without the bare line stops it", "has no line" in part(*argv)[1])
        on_main(GO, "made up\nV2-PROJ FIRST NUMBER GO\n")
        newest()
        ok("nothing was made or run so far", not D.exists() and not calls)
        said, stop = part(*argv)
        ok(f"it runs{'' if stop is None else ': ' + stop}", stop is None and calls == ["measure", "check", "compare", "check-compare", "figure"] and "PART 3 DONE" in said)
        ok("it compares the two measures", "PASS: " in said and " 0 others" in said)
        ok("the closed clone is clean and all is committed", git(D / "repo", "status", "--porcelain") == "")
        ok("a second time stops", part(*argv)[1] is not None and len(calls) == 5)
print("PASS")
