#!/usr/bin/env python3
"""Two checks of version 2's profile, on version 1's files only. No version 2 number exists or is read.

    trace_and_rehearse.py trace OUT.tsv      which files do the planned steps open, or name in a step's arguments or pins? (steps, path)
    trace_and_rehearse.py rehearse           version 1's bytes at version 2's places: do the steps find everything there?

Both replay the first runs, the chains, vf-block and (trace only) phase 2 with version 2's ``omit``, as tests/test_fd_chain_profile.py does:
version 1's output is handed to the steps that need files of NERSC. ``rehearse`` puts files into version 2's folder in this checkout and
removes them at the end; it stops if the folder is there already. Start it with v2_run_zen.py's settings (OPENBLAS_CORETYPE=Zen, one thread).
"""
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parents[4]
sys.path[:0] = [str(R / "nd-unfolding/tests"), str(R / "nd-unfolding")]
import test_fd_chain_profile as X  # noqa: E402
import v2_profile as M  # noqa: E402

P = X.P
HOOK = """
import sys, os, atexit
_seen = set()
def _h(ev, a):
    if ev == 'open' and isinstance(a[0], (str, bytes)):
        _seen.add(os.path.abspath(os.fsdecode(a[0])))
sys.addaudithook(_h)
atexit.register(lambda: open(%r, 'a').write('\\n'.join(sorted(_seen)) + '\\n'))
"""


def drive(tmp: Path, tag: str, prof: dict, code: str) -> tuple[str, set]:
    q, seen = tmp / f"{tag}.json", tmp / f"{tag}.opened"
    q.write_text(json.dumps(prof))
    head = HOOK % str(seen) + f"sys.path.insert(0, {str(X.ND)!r})\nimport fd_chain_profile as P\nprof = P.load({str(q)!r})\nP.install(prof)\n"
    r = subprocess.run([*X.PY, "-c", head + code], capture_output=True, text=True, cwd=tmp)
    last = [x for x in r.stdout.splitlines() if x.startswith("rc ")][-1:] or [f"stopped: {r.stderr.strip().splitlines()[-1][:160]}"]
    return last[0], {x for x in seen.read_text().split("\n") if x}


def steps(tmp: Path, prof: dict, v1fd: Path, run: Path, p2: bool, between=lambda: None):
    """(step, how it ended, what it read), one after the other."""
    e, chain = str(v1fd / "fd/gencmp-e/rerun1"), tmp / "chains"
    chain.mkdir()
    yield "vf-block", *drive(tmp, "vf-block", prof, f"import fd_vf_addition as V\nprint('rc', V.main(['block', '--repo', {str(R)!r}, '--out-dir', "
                                                    f"{str(tmp / 'block')!r}]))\n")
    between()
    todo = [("cpl-chain", X.REPLAY.format(mod="fd_cpl_addition", ba=str(chain / "cpl-chain"), v1run=str(run), fd=str(v1fd), extra=[],
                                          figures=True) + "print('rc', rc)\n"),
            ("vf-chain", X.REPLAY.format(mod="fd_vf_addition", ba=str(chain / "vf-chain"), v1run=str(run), fd=str(v1fd), extra=["--run-e", e],
                                         figures=True) + "print('rc', rc)\n"),
            ("first-without", X.FIRST.format(ba=str(chain / "first-without"), fd=str(v1fd), cmd="without", extra=["--scratch", P.SCRATCH.rstrip("/")],
                                             edit="pass")),
            ("first-ch", X.FIRST.format(ba=str(chain / "first-ch"), fd=str(v1fd), cmd="ch", extra=["--run-e", e], edit="pass"))]
    for tag, code in todo:
        if "chain" in tag:
            (chain / tag).mkdir()
        end, seen = drive(tmp, tag, prof, code)
        rec = json.loads((chain / tag / "chain.json").read_bytes()) if (chain / tag / "chain.json").exists() else {"steps": []}
        for s in rec["steps"]:
            seen |= {x for x in (*(s.get("argv") or []), *(s.get("pins") or {})) if x.startswith("/")}
        yield tag, end, seen
    for only in (("gdefs", "gnat"), ("gch",)) if p2 else ():
        tag = "p2 " + " ".join(only)
        yield tag, *drive(tmp, tag.replace(" ", "-"), prof, "import fd_vf_p2 as V\nprint('rc', V.main(['p2', '--out-dir', "
                                                            f"{str(tmp / only[0])!r}, '--only', *{only!r}]))\n")


def trace(out: Path) -> int:
    names, read = P.named(json.loads(P.BASE.read_bytes())), {}
    with tempfile.TemporaryDirectory() as t:
        for tag, end, seen in steps(Path(t).resolve(), {**X.carried(), "omit": M.OMIT}, X.FD5, X.V1RUN / "run", True):
            print(tag, "|", end)
            for n in names:
                if n in seen or any(x.startswith(n + "/") for x in seen):
                    read.setdefault(n, []).append(tag)
    root = str(R) + "/"
    out.write_text("".join(f"{', '.join(v)}\t{k.removeprefix(root)}\n" for k, v in sorted(read.items())))
    print(f"{len(names)} paths in the base profile, {len(read)} read by a planned step")
    return 0


def rehearse() -> int:
    b, new, bad = json.loads(P.BASE.read_bytes()), R / M.V2, 0
    v = M.derive(b, Path("/nonexistent"), X.carried()["machine"])

    def back(n, o):
        """Version 2's committed places, with version 1's digests, words and outside files."""
        if n in ("$carry", "$todo"):
            return o
        if isinstance(o, dict):
            return {k: back(n[k], o[k]) for k in o}
        if isinstance(o, list):
            return [back(a, c) for a, c in zip(n, o)]
        ours = isinstance(n, str) and P.place(n).startswith(M.V2)
        return n if ours else o
    prof = {**v, **{k: back(v[k], b[k]) for k in P.PARTS}}
    if new.exists():
        raise SystemExit(f"STOP {new} is there")
    try:
        with tempfile.TemporaryDirectory() as t:
            tmp, n = Path(t).resolve(), 0
            shutil.copytree(X.FD5 / "fd", tmp / "v1/fd")     # the hand-ins: the profile rightly refuses to open version 1's own
            (tmp / "v1/s1").symlink_to(X.FD5 / "s1")
            for p in sorted(P.named(b)) + [str(X.FD5 / "fd/data-product")]:
                q = p.removeprefix(str(R) + "/")
                to = None if q == p or not Path(p).exists() else M.moved(q)
                if to is None or not to.startswith(M.V2 + "/") or Path(p).is_dir() and Path(p).name not in M.WHOLE:
                    continue
                (R / to).parent.mkdir(parents=True, exist_ok=True)
                shutil.copytree(p, R / to, dirs_exist_ok=True) if Path(p).is_dir() else shutil.copy(p, R / to)
                n += 1
            print(f"{n} files and folders put into {M.V2}")

            def block():                                    # its readout names its sources, so version 2's places give other bytes
                for f in ("vf_block.npz", "vf_block.json"):
                    shutil.copy(tmp / "block" / f, new / "fd/with-vf/block" / f)
            for tag, end, seen in steps(tmp, prof, tmp / "v1", tmp / "v1" / (X.V1RUN / "run").relative_to(X.FD5), False, block):
                bad += end != "rc 0"
                print(tag, "|", end, "|", sum(x.startswith(str(new)) for x in seen), "files read in version 2's folder")
            want = b["modules"]["fd_cpl_addition"]["LABELS"]
            for name in ("data-product/fd_data_product_vf.json", "deposit-candidate/deposit.json"):
                made = [json.loads(p.read_bytes())["labels"] for p in (tmp / "chains/vf-chain").rglob(f"vf/{name}")]
                ok = len(made) == 1 and all(x.get("run_period_block") == {k: want[k] for k in P.PERIOD_LABELS} for x in made)
                bad += not ok
                print(f"the V_F chain's {name}: {len(made)} made,", "with" if ok else "WITHOUT", "the run-period block's labels")
    finally:
        shutil.rmtree(new, ignore_errors=True)
    print("REHEARSAL " + ("FAIL" if bad else "PASS"))
    return int(bool(bad))


if __name__ == "__main__":
    sys.exit(trace(Path(sys.argv[2])) if sys.argv[1:2] == ["trace"] else rehearse() if sys.argv[1:] == ["rehearse"] else __doc__)
