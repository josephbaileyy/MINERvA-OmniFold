#!/usr/bin/env python3
"""Write this package's generated files, or check them (movedpass-20261226).

    python3 -B mk_movedpass.py            writes the files below
    python3 -B mk_movedpass.py --check    compares them; exit 1 on any difference

config.json           run_moved.py's and check_moved.py's: the saved files with their sums, from two committed tables, November's counts for each period, the flux file's sum, the three headers.
files.tsv             what the job reads on scratch: those saved files and the event files of the periods in periods.txt, with a size where a table has one.
submit_tail.sh        the replay package's, with CHECK in place of its two input files.
submit_remote.sh      the replay's head with HEAD's edits, the sent files, submit_tail.sh.
connect_movedpass.sh  the replay's launcher with the names changed; its gates are unchanged. Its fetch prints text only.
"""
import importlib.util
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
C = "28242260b2b0d451aa7aaa62615b07a71a1aeacd"      # the frozen commit: the one that brings the program
# The three headers that aren't in this repository: the production tree's sums (docs/orchestration/state/geanttw-20261124/code/S0-src_base.sha256).
HEADERS = {"cuts/MaxPzMu.h": "c50f6b5ae4e95e85de3f7a50b704232ead767231c1604951a597e9faafb3e56c",
           "event/MichelEvent.h": "8c42b494801235ff0a4f8fa6f315995f8ce117b17afde233d4792a35422a54c3",
           "systematics/Systematics.h": "1bdfa4f028e7e5f3d4e39a60d2cadc0c05b366fd12ff345d5183177a9b555086"}


def load(p):
    spec = importlib.util.spec_from_file_location(p.stem, p)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


R = load(ENS / "refg1replay-20261224/mk_refg1r.py")
W, S, sha, once, END, edited = R.W, R.S, R.sha, R.once, R.END, R.edited
REPO = S.REPO
PS = "/pscratch/sd/j/josephrb"
NPZ = f"{PS}/eav139-b1-run2/out/of_inputs_5d_v2.npz"
BKG = f"{PS}/eav139-u1a/lane4/out/bkg/bkg_dump.npz"
PERIODS = ["1A", "1B", "1C", "1D", "1E", "1F", "1G", "1L", "1M", "1N", "1O", "1P"]
SENT = ("config.json", "files.tsv", "periods.txt", "cone.txt", "job.sh")
NOVEMBER = REPO / "docs/orchestration/state/oofv-convention-20261126/receipts/attempt3-r3/rest-readout.txt"
TITLE = b"One pass over the simulation's event files"
HEAD = [
    (R.TITLE, TITLE), (b"(refg1replay-20261224)", b"(movedpass-20261226)"), (b"mk_refg1r.py", b"mk_movedpass.py"),
    (b"both input files hashed in full without moving their access times;", b"every input file looked at, none opened;"),
    (b"J=refg1r; ACC=m5425\n", b"J=movedpass; ACC=m5425\n"),
    (b"TL=00:30:00; CPUS=12; MEM=22G; NODE_H=0.03         # 12 of a node's 256 CPUs for 0:30 h is 0.024 node-hours; gibu1 alone took 49 s",
     b"TL=01:30:00; CPUS=16; MEM=29G; NODE_H=0.1          # 16 of a node's 256 CPUs for 1:30 h is 0.094 node-hours"),
    (b"NEED_KIB=3145728; NEED_INODES=1000                 # 3 GiB: 0.75 GiB of clone, 1.5 GiB of staged inputs while the job runs, and the logs",
     b"NEED_KIB=2097152; NEED_INODES=1000                 # 2 GiB: 0.76 GiB of clone, the event rows of the smallest run period and the logs"),
    # cov2d: protected files lie directly in the scratch folder, so no wildcard there. Slurm's own record says whether such a job has ever run.
    (b"""old=$(compgen -G "$P/$J-*/tmp") && stop "a $J job has already started: $old"      # job.sh makes tmp/ first\n""", b""),
    (b"-o JobID,JobName,State) || stop \"sacct failed\"\n", b"""-o JobID,JobName,State,ElapsedRaw) || stop "sacct failed"
old=$(awk -F'|' -v j="$J" '$2 == j && $4 != "0"' <<< "$sa") || stop "could not read sacct's rows"
[ -z "$old" ] || stop "a $J job has already started: $old"\n"""),
]
CHECK = b"""# Every input file on scratch: there, ours, a plain file, the recorded size if there is one. Nothing is opened.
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
sys.exit(bool(wrong) or len(rows) != int(sys.argv[2]))' "$PW/files.tsv" @N@ || stop "an input file is missing, not ours, or has another size"
"""


def periods():
    return (HERE / "periods.txt").read_text().split()


def counts():
    """{period: [entries, background rows]} of November's pass over the same files, made by another program."""
    found = re.findall(r"(?m)^oofvc_dump (1[A-P]) entries (\d+) selected \d+ to_bkg (\d+) ", NOVEMBER.read_text())
    if [p for p, _, _ in found] != PERIODS:
        raise SystemExit(f"November's record has the periods {[p for p, _, _ in found]}")
    return {p: [int(n), int(b)] for p, n, b in found}


def config():
    w = json.loads((ENS / "ll5d139-launch-20261223/inputs/weights139.json").read_text())["files"]
    bank = {Path(p).name.removesuffix("_bkgw.npy"): p for p in w if p.endswith("_bkgw.npy")}
    text = (ENS / "arrays-a-20261210/tables/arrays-a-laterals139.json").read_text()
    reads = {}

    def collect(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if isinstance(v, str) and k.endswith("_bkg.npz") and "/lat_" in k and reads.setdefault(k, v) != v:
                    raise SystemExit(f"{k} has two sums")
                collect(v)
        elif isinstance(x, list):
            for v in x:
                collect(v)
    collect(json.loads(text))
    shifted = {Path(p).name.removeprefix("lat_").removesuffix("_bkg.npz"): p for p in reads}
    if (len(bank), len(shifted), len(reads)) != (175, 10, 10):
        raise SystemExit(f"{len(bank)} variations and {len(reads)} shifted versions, not 175 and 10")
    both = json.loads((REPO / "nd-unfolding/ref_g1_139/config.json").read_text())["inputs"]
    if (both["of_inputs_5d"], both["bkg_dump"]) != (NPZ, BKG):
        raise SystemExit("REF-G1-139 reads other files")
    pins = {NPZ: both["of_inputs_5d_sha256"], BKG: both["bkg_dump_sha256"], **{p: w[p]["sha256"] for p in bank.values()}, **reads}
    return {"periods": PERIODS, "bkg": BKG, "signal": NPZ, "bank": dict(sorted(bank.items())), "shifted": dict(sorted(shifted.items())), "counts": counts(), "sha256": dict(sorted(pins.items())),
            "prefix": f"{PS}/MINERvA-OmniFold/MINERvA101/opt", "flux_sha256": "e38ad7d28354d071577113a18c8c569f88b6239f7fb193d20285273f172fc0c2",
            "headers": {"folder": f"{PS}/ibuchi-evloop-20261123/src", "sha256": HEADERS}}


def files():
    w = json.loads((ENS / "ll5d139-launch-20261223/inputs/weights139.json").read_text())["files"]
    rows = {p: str(w[p]["size"]) if p in w else "-" for p in config()["sha256"]}
    for p in periods():
        events = (REPO / f"2d-unfolding/playlist_manifests/{p}_MC.txt").read_text().split()
        if not events or any(not e.startswith(PS + "/minerva/") for e in events):
            raise SystemExit(f"{p}: event files outside scratch")
        rows |= dict.fromkeys(events, "-")
    return "".join(f"{p}\t{n}\n" for p, n in sorted(rows.items())).encode()


def tail(files_):
    b = R.tail()
    start, end = b"# Both input files, there and with their full sums.", b"SENT=1\n"
    if b.count(start) != 1 or b.count(end) != 1:
        raise SystemExit("the replay's submit_tail.sh has changed")
    return b[:b.index(start)] + once(CHECK, b"@N@", str(files_.count(b"\n")).encode()) + b[b.index(end):]


def made():
    f = files()
    return {"config.json": (json.dumps(config(), indent=1) + "\n").encode(), "files.tsv": f, "submit_tail.sh": tail(f)}


def submit(commit, replace):
    """``replace``: made-up files in place of the made ones, for the tests."""
    have = made() | replace
    out = [once(edited(edited((W.SMALL / "submit_head.sh").read_bytes(), W.HEAD + R.HEAD), HEAD), b"@C@", commit.encode())]
    for name in SENT:
        raw = have[name] if name in have else (HERE / name).read_bytes()
        if name == "job.sh":
            raw = once(raw, b"\nC=@C@\n", f"\nC={commit}\n".encode())
            raw = once(raw, b"@SETUP@", sha((REPO / "setup_salloc_env.sh").read_bytes()).encode())
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    return b"".join(out) + tail(have["files.tsv"])


def connect(sub, fetch):
    b = once(R.connect(sub, fetch), R.TITLE, TITLE)
    b = once(b, b"(refg1replay-20261224)", b"(movedpass-20261226)")
    b = once(b, b"by mk_refg1r.py from winj139's connect_winj139.sh; do not hand-edit. One gate more: the hub's NERSC-STOP file.",
             b"by mk_movedpass.py from REF-G1's replay launcher; do not hand-edit. Its gates are unchanged.")
    b = once(b, b"fetch prints its log and brings the two units as a tar.", b"fetch prints its logs and records.")
    return b.replace(b"refg1r", b"movedpass")


def generate(commit=None):
    commit = commit or C
    if len(commit) != 40:
        raise SystemExit("C, the frozen commit, is not filled in")
    sub, fetch = submit(commit, {}), (HERE / "fetch_remote.sh").read_bytes()
    return {**made(), "submit_remote.sh": sub, "connect_movedpass.sh": connect(sub, fetch)}


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_movedpass.py [--check]")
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
