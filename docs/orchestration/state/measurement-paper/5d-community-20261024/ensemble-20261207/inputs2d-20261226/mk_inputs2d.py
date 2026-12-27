#!/usr/bin/env python3
"""Write this package's generated files, or check them (inputs2d-20261226).

    python3 -B mk_inputs2d.py            writes the files below
    python3 -B mk_inputs2d.py --check    compares them; exit 1 on any difference

files.tsv            every file on scratch that the job reads: path and size. The login step compares them. The ten shifted event-loop files lie in the project
                     folder; only the job looks at those.
universes.txt        the 167 weight variations; detector.txt: the eight detector variations.
submit_tail.sh       feat139's, with TAIL's edits. submit_remote.sh: feat139's edits of small139's submit_head.sh, then HEAD's, the sent files, submit_tail.sh.
connect_inputs2d.sh  refg1replay's launcher with the names changed; its gates are unchanged. Its fetch prints text only.
"""
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
C = "7c060733c3e07ee1f801f61995858e85e8222f13"      # the frozen commit, in this package's own branch: the program and its list of files


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R = load(ENS / "refg1replay-20261224/mk_refg1r.py")
F, W = R.F, R.F.W
REPO, sha, once, END, edited = W.S.REPO, W.sha, W.once, W.END, R.edited
RI = load(HERE / "run_inputs.py")
WEIGHTS = ENS / "ll5d139-launch-20261223/inputs/weights139.json"
SENT = ("files.tsv", "universes.txt", "detector.txt", "cone.txt", "one_task.py", "run_inputs.py", "job.sh")
TITLE = b"The 2D run's input files"
HEAD = [
    (F.TITLE, TITLE), (b"(feat139-20261224)", b"(inputs2d-20261226)"), (b"mk_feat139.py", b"mk_inputs2d.py"),
    (b"the three input files hashed in full without moving their access times;", b"every input file on scratch compared by size;"),
    (b"J=feat139; ACC=m5425\n", b"J=inputs2d; ACC=m5425\n"),
    (b"TL=01:55:00; NODE_H=2                              # one node; the rules' limit is 2 node-hours",
     b"TL=02:00:00; NODE_H=2                              # one node; the director's limit is 2 node-hours; run_inputs.py stops itself after 110 minutes"),
    (b"NEED_KIB=2097152; NEED_INODES=1500                 # 2 GiB: 0.75 GiB of clone, ten small products and the logs",
     b"NEED_KIB=62914560; NEED_INODES=1500                # 60 GiB: at most 57 GiB of event files, as large as today's, 0.75 GiB of clone and the logs"),
    # cov2d: protected files lie directly in the scratch folder, so no wildcard there. Slurm's own record says whether such a job has ever run.
    (b"""old=$(compgen -G "$P/$J-*/tmp") && stop "a $J job has already started: $old"      # job.sh makes tmp/ first\n""", b""),
    (b"-o JobID,JobName,State) || stop \"sacct failed\"\n", b"""-o JobID,JobName,State,ElapsedRaw) || stop "sacct failed"
old=$(awk -F'|' -v j="$J" '$2 == j && $4 != "0"' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$old" ] || stop "a $J job has already started: $old"\n"""),
]
TAIL = [*R.TAIL[:2],
        (b"""# The program makes its JSON files with a hard link. If scratch refuses one, stop here and not after the controls.
ln "$PW/cone.txt" "$PW/hardlink-test" && [ "$PW/cone.txt" -ef "$PW/hardlink-test" ] || stop "scratch refuses a hard link"
""", b"")]

CHECK = b"""# Every input file on scratch: there, ours, a plain file, the recorded size. Nothing is opened. The project folder is not looked at from here.
"$PY" -B -I -c 'import os, stat, sys
rows = [ln.split("\\t") for ln in open(sys.argv[1]).read().splitlines()]
wrong = 0
for path, size in rows:
    try:
        s = os.lstat(path)
        ok = stat.S_ISREG(s.st_mode) and s.st_uid == os.getuid() and size in ("-", str(s.st_size))
    except OSError:
        ok = False
    if not ok:
        wrong += 1; print(f"{path}: NOT THERE, NOT OURS OR ANOTHER SIZE")
print(f"input files as recorded: {len(rows) - wrong} of {len(rows)}")
sys.exit(bool(wrong) or len(rows) != 415)' "$PW/files.tsv" || stop "an input file is missing, not ours, or has another size"
"""


def program(path):
    return subprocess.run(["git", "-C", str(REPO), "show", f"{C}:nd-unfolding/one_program/{path}"], check=True, capture_output=True, text=True).stdout


def variations():
    w = json.loads(WEIGHTS.read_text())
    if (w["bank"], w["detector_dir"]) != (RI.BANK, RI.DETECTOR):
        raise SystemExit("the weights lie elsewhere")
    detector = sorted(Path(p).name[:-7] for p in w["files"] if p.startswith(RI.DETECTOR + "/") and p.endswith("_wt.npy"))
    others = sorted({Path(p).name[:-7] for p in w["files"] if p.startswith(RI.BANK + "/") and p.endswith("_wt.npy")} - set(detector))
    if (len(detector), len(others)) != (8, 167):
        raise SystemExit(f"{len(detector)} detector and {len(others)} other variations, not 8 and 167")
    return others, detector


def files():
    d = json.loads(program("inputs.json"))
    w = json.loads(WEIGHTS.read_text())["files"]
    others, detector = variations()
    rows = {x["path"]: x["bytes"] for f in d["files"] for x in (f["root"], f["old_npz"], f["old_bkg"])} | {d["detector_root"]["path"]: d["detector_root"]["bytes"]}
    rows |= {p: w[p]["size"] for d_, us in ((RI.BANK, others), (RI.DETECTOR, detector)) for u in us for p in (f"{d_}/{u}_wt.npy", f"{d_}/{u}_wr.npy")}
    rows |= {RI.CV[0]: "-", RI.CV_BKG[0]: "-"}                      # no record of their sizes that this package pins; the job compares their full sums
    rows = {p: n for p, n in rows.items() if p.startswith(RI.PS + "/")}
    if not all(rows.values()):
        raise SystemExit("a file on scratch has no recorded size")
    return "".join(f"{p}\t{n}\n" for p, n in sorted(rows.items())).encode()


def tail():
    b = edited((ENS / "feat139-20261224/submit_tail.sh").read_bytes(), TAIL)
    start, end = b"# The three input files, there and with their full sums.", b"SENT=1\n"
    if b.count(start) != 1 or b.count(end) != 1:
        raise SystemExit("feat139's submit_tail.sh has changed")
    return b[:b.index(start)] + CHECK + b[b.index(end):]


def made():
    others, detector = variations()
    return {"files.tsv": files(), "universes.txt": "".join(f"{u}\n" for u in others).encode(), "detector.txt": "".join(f"{u}\n" for u in detector).encode()}


def submit(commit, files_):
    """``files_``: what replaces the made files, for the tests."""
    have = made() | files_
    out = [once(edited((W.SMALL / "submit_head.sh").read_bytes(), F.HEAD + HEAD), b"@C@", commit.encode())]
    for name in SENT:
        raw = have[name] if name in have else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + tail()


def connect(sub, fetch):
    b = once(R.connect(sub, fetch), R.TITLE, TITLE)
    b = once(b, b"(refg1replay-20261224)", b"(inputs2d-20261226)")
    b = once(b, b"by mk_refg1r.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
             b"by mk_inputs2d.py from REF-G1's replay launcher; do not hand-edit. Its gates are unchanged.")
    b = once(b, b"submits ONE shared CPU job on m5425; fetch prints its log and brings the two units as a tar.", b"submits ONE CPU job on m5425; fetch prints its logs and records.")
    return b.replace(b"refg1r", b"inputs2d")


def generate(commit=None):
    commit = commit or C
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    sub, fetch = submit(commit, {}), (HERE / "fetch_remote.sh").read_bytes()
    return {**made(), "submit_tail.sh": tail(), "submit_remote.sh": sub, "connect_inputs2d.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_inputs2d.py [--check]")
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
