#!/usr/bin/env python3
"""Write this package's generated files, or check them (joint139-setup-20261223).

    python3 -B mk_joint139_setup.py            writes the three files below
    python3 -B mk_joint139_setup.py --check    compares them; exit 1 on any difference

setup.in.json    the setup file that nd-unfolding/joint139/runfile139.py writes in a sparse clone of the frozen commit C, with @PW@ for the run's folder.
                 The clone holds cone.txt's directories and the committed list of inputs, so this also shows that the programs run from that clone.
submit_remote.sh small139's submit_head.sh with the edits in HEAD, the sent files, then submit_tail.sh.
connect_joint139setup.sh   small139's launcher with the names changed and a third mode, copy.
"""
import importlib.util
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
SMALL = ENS / "small139-20261222"
C = "a4ba72c59a2325fd1d84ead58841fd7a81b491d9"      # the frozen commit: the merge of #2845, the last change to the programs. The stopped run of 2026-12-23 had c7e36f6f3a76a18345505f3be35b66620c3d7233


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


S = load(SMALL / "mk_small139.py")
sha, once, END = S.sha, S.once, S.M.END
INPUTS = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/inputs-139-20261211"
BANK = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/fetch-run2-20261203/out/bank_v2"      # runfile139.BANK's folder
OUTROOT = b"OUTROOT=/Users/josephbailey/ibu-chi-data/joint139setup\n"
UNPACK = load(HERE / "unpack_setup139.py")
NAMES = [(b"small139", b"joint139setup")]
TITLE = (b"The rounding repeats and the closure runs at 139.57 MeV", b"The setup runs of the joint generator tests at 139.57 MeV")


def head(commit, jobs):
    b = (SMALL / "submit_head.sh").read_bytes()
    for x, y in NAMES:
        b = b.replace(x, y)
    for x, y in [
            TITLE, (b"(joint139setup-20261222)", b"(joint139-setup-20261223)"), (b"mk_joint139setup.py", b"mk_joint139_setup.py"),
            (b"sparse clone at the producer commit, checked; both inputs and v2's central re-hashed in full; ONE held job on one CPU node, read back,\n# then released. Any failure from sbatch on cancels that job, by name if sbatch gave no number. Nothing is deleted.",
             b"sparse clone at the frozen commit, checked; every input looked for; then the fixed list of jobs, the first one on hold and all others\n# waiting for it, read back, and the first released. Any failure from sbatch on cancels them all by name. Nothing is deleted."),
            (f"C={S.C}; TAG=producer-abdc88c5-ki113\n".encode(), f"C={commit}\n".encode()),
            (b"J=joint139setup; ACC=m5425\n", f"J=joint139setup; JP=j139s_; NJOBS={jobs}; ACC=m5425\nKNOWN=$J-20261223T161311Z                         # stopped at its input check on 2026-12-23, before any experiment; it stays there\nPY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3\n".encode()),
            (b"TL=02:30:00; NODE_H=2.5                            # one node; the director's cap for both runs is 3 node-hours",
             b"NODE_H=12                                          # the declaration's limit for the setup; about 8.8 expected"),
            (b"NEED_KIB=5242880; NEED_INODES=2000                 # 5 GiB: 0.75 GiB of clone, 81 products and the logs",
             b"NEED_KIB=5242880; NEED_INODES=6000                 # 5 GiB: 0.75 GiB of clone, about 440 products and the logs"),
            (b"INODE_CAP=700                                      # the clone: 516 when measured (README); more is a STOP",
             b"INODE_CAP=3500                                     # the clone (README); more is a STOP"),
            (b"""awk -v j="$J" '$2 == j {f=1} END {exit f}' <<< "$sq" || stop "a $J job is queued or running\"""",
             b"""awk -v j="$JP" 'index($2, j) == 1 {f=1} END {exit f}' <<< "$sq" || stop "a $JP job is queued or running\""""),
            (b"""old=$(compgen -G "$P/$J-*/status") && stop "a $J job has already started: $old"   # job.sh makes status/ first""",
             b"""old=$(compgen -G "$P/$J-*/run/logs/*" | grep -vF "$P/$KNOWN/") && stop "another $J run has already started: $old\"""")]:
        b = once(b, x, y)
    return b


def in_a_clone(commit, repo=S.REPO):
    """(setup.in.json, the plan's lines), both made by the commit's own programs in a small sparse clone of it."""
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    with tempfile.TemporaryDirectory() as td:
        w, env = Path(td) / "code", {"PATH": "/usr/bin:/bin", "HOME": td, "GIT_CONFIG_GLOBAL": "/dev/null", "PYTHONDONTWRITEBYTECODE": "1"}
        run = lambda *a, **k: subprocess.run([str(x) for x in a], check=True, capture_output=True, text=True, env=env, **k).stdout  # noqa: E731
        run("git", "clone", "--quiet", "--shared", "--no-checkout", repo, w)
        run("git", "-C", w, "sparse-checkout", "set", "--cone", "--no-sparse-index", "--stdin", input=(HERE / "cone.txt").read_text() + INPUTS + "\n" + BANK + "\n")
        run("git", "-C", w, "checkout", "--quiet", "--detach", commit)
        out = Path(td) / "setup.json"
        run(sys.executable, "-B", w / "nd-unfolding/joint139/runfile139.py", "setup", "--repo", "@PW@/code", "--root", "@PW@/run", "--out", out)
        plan = run(sys.executable, "-B", w / "nd-unfolding/joint139/setupjobs139.py", "plan", "--run", out)
        return out.read_bytes(), plan.splitlines()


def submit(setup, plan, commit):
    out = [head(commit, len(plan))]
    for name, raw in (("setup.in.json", setup), ("cone.txt", (HERE / "cone.txt").read_bytes())):
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + (HERE / "submit_tail.sh").read_bytes()


def connect(sub, fetch):
    b = S.connect(sub).replace(b"small139", b"joint139setup")
    b = once(b, sha((SMALL / "fetch_remote.sh").read_bytes()).encode(), sha(fetch).encode())
    b = once(b, *TITLE)
    b = once(b, b"mk_joint139setup.py", b"mk_joint139_setup.py")
    b = once(b, b"(joint139setup-20261222)", b"(joint139-setup-20261223)")
    row = b"#   connect_joint139setup.sh <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> [--check-only]\n"
    b = once(b, row, row + row.replace(b"fetch <PW name>", b"copy <PW name> <the list's sum, from fetch>"))
    b = once(b, b"submits ONE CPU job on m5425; fetch prints its logs.", b"submits the fixed list of CPU jobs on m5425; fetch prints their records.")
    b = once(b, b"fetch prints their records. The\n", b"fetch prints their records.\n# copy sends one tar with the products to s.out, its log to s.err. The\n")
    a, z = b.index(b"  fetch)  ["), b.index(b"  *) echo \"REFUSED: usage:")
    mode = b[a:z]
    copy = once(mode, b"  fetch)  [ \"$#\" -eq 4 ] || { [ \"$#\" -eq 5 ] && [ \"$5\" = --check-only ]; }", b"  copy)   [ \"$#\" -eq 5 ] || { [ \"$#\" -eq 6 ] && [ \"$6\" = --check-only ]; }")
    copy = once(copy, b"FLAG=${5:-};", b"LSUM=$5; FLAG=${6:-};")
    copy = once(copy, b"\"; exit 2; }\n          RCMD=", b"\"; exit 2; }\n          [[ \"$LSUM\" =~ ^[0-9a-f]{64}$ ]] || { echo \"REFUSED: the list's sum is not 64 hex\"; exit 2; }\n          RCMD=")
    copy = once(copy, b"bash -s fetch $PWN\"", b"bash -s copy $PWN $LSUM\"")
    copy = once(copy, b"          RCMD=", b"          grep -qx $'must\\t/home/agent/ibu-chi-data' \"$CLOSED\" && grep -qxE $'(must|if-there)\\t'\"$HALF\" \"$CLOSED\" \\\n"
                b"            || { echo \"REFUSED: $HALF is not on the closed list $CLOSED\"; exit 3; }\n          RCMD=")
    b = once(b, OUTROOT, OUTROOT + f"CLOSED=/home/agent/director-tools/hub/codex-closed.tsv\nHALF={UNPACK.HALF}\n".encode())
    a = b.index(b"  *) echo \"REFUSED: usage:")
    b = b[:a] + copy + b[a:]
    return b.replace(b"submit | fetch <PW name> [--check-only]", b"submit | fetch <PW name> | copy <PW name> <sum> [--check-only]")


def generate(commit=None, made=None):
    commit = commit or C
    setup, plan = made or in_a_clone(commit)
    if json.loads(setup)["commit"] != commit:
        raise SystemExit("the setup file names another commit")
    sub, fetch = submit(setup, plan, commit), (HERE / "fetch_remote.sh").read_bytes()
    return {"setup.in.json": setup, "submit_remote.sh": sub, "connect_joint139setup.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_joint139_setup.py [--check]")
    rc = 0
    for name, body in generate().items():
        p = HERE / name
        if sys.argv[1:]:
            same = p.is_file() and p.read_bytes() == body
            rc |= not same
            print(f"{'OK' if same else 'DIFFERS'} {name} {sha(body)}")
        else:
            p.write_bytes(body)
            p.chmod(0o755 if name.endswith(".sh") else 0o644)
            print(f"wrote {name} {sha(body)}")
    return rc


if __name__ == "__main__":
    sys.exit(main())
