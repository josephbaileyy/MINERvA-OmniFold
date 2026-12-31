#!/usr/bin/env python3
"""Write this package's generated files, or check them (gibuu-carbon-20270104).    python3 -I -B mk_gibuuc.py [--check]

Built with gencmp139-20261222's own builder and scripts, which ran as reviewed on 2026-12-22. Every change is an exact, once-only
replacement below, so that a reader sees the whole difference.
INPUTS-139.sha256   that package's list without the GENIE and NuWro files: only what gibuu_C12 reads, and the direction pools
submit_remote.sh    its login step with this job's name and files, and a look for GiBUU itself before anything is submitted
connect_gibuuc.sh   its launcher with this package's name, digests and OUT folder, and the hub's NERSC-STOP file as one gate more
"""
import importlib.util
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OLD = HERE.parent / "gencmp139-20261222"
spec = importlib.util.spec_from_file_location("mk_gencmp139", OLD / "mk_gencmp139.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
sha = M.sha
OURS = ("job.sh", "inputs139.py", "cards139.py", "balance139.py", "shift139.py")
N_PINS = 80 + 1 + 1 + 1 + 1 + 6 + 12            # event files, flux, jobcard, product, phi_t, pools, converters
NOT_READ = re.compile(r"genie|nuwro|xsec_graphs|flux_mefhc|flux_phi_t")
LOOK = r'''# GiBUU itself, its flux file and its input folder: there, or nothing is submitted. The job makes its own copy of the input files and checks it.
GH=/cvmfs/nova.opensciencegrid.org/externals/gibuu/v2019/Linux64bit+2.6-2.12-e15/GiBUU
[ -x "$GH/bin/GiBUU.x" ] && [ -r "$GH/buuinput2019/neutrino/MINERvA_MEflux.dat" ] || stop "GiBUU is not on CVMFS here"
own=$(find -L "$GH/buuinput2019/" -type f -printf '.') || stop "cannot list GiBUU's own input folder"
echo "GiBUU's own input folder: ${#own} files"
[ "${#own}" -eq 238 ] || stop "GiBUU's own input folder has ${#own} files, not 238"
'''
# a whole CPU node instead of gencmp139's GPU node: 16 tasks of 6 threads need 96 cores
NODE = [("-A m3246_g -C gpu --gpus-per-node=4 -N 1", "-A m5425 -C cpu -N 1"), ('"Account=m3246_g"', '"Account=m5425"'), ('" QOS=gpu_debug "', '" QOS=cpu_debug "')]

STOPGATE = '[ ! -e "$STOPFILE" ] && [ ! -L "$STOPFILE" ] || { echo "REFUSED: $STOPFILE exists: no new NERSC step"; exit 3; }\n'      # feat139's


def edit(text, pairs):
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"edit not unique ({text.count(old)}): {old[:70]!r}")
        text = text.replace(old, new)
    return text


def inputs():
    rows = [ln for ln in M.inputs().decode().splitlines(True) if ln.split()[1].startswith("@PW@/") or not NOT_READ.search(ln.split()[1].replace("/3d-unfolding/genie/", "/"))]
    if len(rows) != N_PINS:
        raise SystemExit(f"{len(rows)} inputs, not {N_PINS}")
    return "".join(rows).encode()


def submit(pins):
    head = edit((OLD / "submit_head.sh").read_text(), [
        ("# Table IV's generator rebuild at DEF 139 (gencmp139-20261222): the login step", "# GiBUU on carbon (gibuu-carbon-20270104): the login step"),
        ("by mk_gencmp139.py", "by mk_gibuuc.py from gencmp139-20261222's"),
        ("J=gencmp139\n", "J=gibuuc\n"),
        ("# 5 GiB: 33 products of about 1.6 MB and the logs", "# 5 GiB: sixteen event files, small products and the logs"),
        ('$1 == "m3246_g"', '$1 == "m5425"'), ("half the m3246_g balance", "half the m5425 balance")])
    files = [("INPUTS-139.sha256", pins), *((n, (HERE / n).read_bytes()) for n in OURS), ("rebuild139.py", (OLD / "rebuild139.py").read_bytes()),
             ("setup_gibuu.sh", (M.REPO / M.G / "setup_gibuu.sh").read_bytes()), ("jobcard/gibuu_mefhc_numu.job", (M.REPO / M.JOBCARD).read_bytes()),
             *((f"code/{f}", (M.REPO / f).read_bytes()) for f in M.CODE), *((f"tree139/{f}", (M.REPO / f).read_bytes()) for f in M.TREE)]
    out = [head.encode()]
    for name, raw in files:
        if not raw.endswith(b"\n") or M.END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{M.END}'\n".encode() + raw + f"{M.END}\n".encode())
    tail = edit((OLD / "submit_tail.sh").read_text(), [("n=0; miss=0\n", LOOK + "n=0; miss=0\n"), ("@NPINS@", str(N_PINS)), *NODE])
    return b"".join(out) + tail.encode()


def connect(sl, sf):
    text = M.connect(sl, sf).decode()
    return edit(text.replace("connect_gencmp139.sh", "connect_gibuuc.sh"), [
        ("# Table IV's generator rebuild at DEF 139: the launcher (gencmp139-20261222)", "# GiBUU on carbon: the launcher (gibuu-carbon-20270104)"),
        ("# by mk_gencmp139.py from arrays-a's connect_arrays_a.sh;", "# by mk_gibuuc.py with gencmp139-20261222's builder from arrays-a's connect_arrays_a.sh;"),
        ("Its gates, snapshot and step are unchanged.", "One gate more: the hub's NERSC-STOP file."),
        ("REPOROOT=$HERE/../../../../../../..\n", "REPOROOT=$HERE/../../../../../../..\nSTOPFILE=/home/agent/director-tools/hub/NERSC-STOP\n"),
        ('[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]', STOPGATE + '[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]]'),
        ("OUTROOT=/Users/josephbailey/ibu-chi-data/gencmp139", "OUTROOT=/Users/josephbailey/lr-data/gibuuc"),
        ('"$PWN" =~ ^gencmp139-', '"$PWN" =~ ^gibuuc-'), ("not a gencmp139 PW name", "not a gibuuc PW name")]).encode()


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gibuuc.py [--check]")
    pins = inputs()
    sub = submit(pins)
    want = {"INPUTS-139.sha256": pins, "submit_remote.sh": sub, "connect_gibuuc.sh": connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))}
    rc = 0
    for name, body in want.items():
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
