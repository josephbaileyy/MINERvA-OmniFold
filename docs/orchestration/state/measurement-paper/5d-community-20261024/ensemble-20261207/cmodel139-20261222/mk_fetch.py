#!/usr/bin/env python3
"""Write this package's generated files, or check them (cmodel139-20261222).

    python3 -I -B mk_fetch.py            # write them
    python3 -I -B mk_fetch.py --check    # exit 1 if any differs from what this would write

files.tsv            set, sha256, name, path of the 13 products the fetch carries: the six MS139 unfolds (digests read from
                     MS139's committed submit fetch), v2's central r1 (DIR-RULING-CENTRAL139-1222), and the six 135
                     unfolds (digests read from build_cmodel5d.EXPECT).
raw-names.txt        the raw generator files the 135 GENCMP rebuild read (fd/gencmp/INPUTS.sha256), for a names-and-sizes check.
prep-SHA256SUMS-139  binding 2k's ratio digests, in the format build_cmodel5d.provenance_refs reads.
fetch_remote.sh      remote_head.sh with both lists filled in.
connect_cmodel139.sh arrays-a's connect_arrays_a.sh with the edits below, each an exact, once-only replacement; its gates,
                     snapshot, power and portability blocks and its step are carried unchanged.
"""
import ast
import hashlib
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
MS = ENS / "model-spread-139-20261218/receipts/fetch-submit-20261220T115041Z/s.out.txt"
PREP = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/products.sha256"
PS = "/pscratch/sd/j/josephrb"
TASKS = ("tune_v1", "genie_mec", "nuwro", "gibuu", "closure_nuwro", "closure_tune_v1")
CENTRAL = ("91a5ae1c6ac21fc493d3b05c6e819797874d82c70584dcbf97763c737c832365",
           f"{PS}/ensemble-refree-leg-20261211/main/r1/product/data_b-_j-.npz")

HEADER = '''#!/bin/bash
# C_model,5D at 139: the read-only fetch's launcher (cmodel139-20261222): ONE attached connect to saul per call. GENERATED
# by mk_fetch.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_cmodel139.sh <sha256 of this file named in the GO> <cov2d window token> fetch [--check-only]
# fetch sends fetch_remote.sh as `bash -s fetch`: it prints 13 small pinned npz files as base64 and the names and sizes of
# the raw generator files; it writes, submits and deletes nothing. The script goes on stdin as the private snapshot whose
# bytes were hashed against its pin; nothing else is sent. ssh runs with NO config file (-F /dev/null). Runs only on the
# director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.
'''
MODES = '''  fetch)  [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> fetch [--check-only]"; exit 2; }
          FLAG=${4:-}; SCRIPT=$SR; PIN=$SR_SHA; WALL=1200
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch" ;;
  *) echo "REFUSED: usage: <sha> <token> fetch [--check-only]"; exit 2 ;;'''
SCAN = '''hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
echo "blinding: the snapshot names no .tape path"
'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def expect_135():
    """EXPECT["products"] of the committed builder, read without importing it."""
    tree = ast.parse((REPO / "nd-unfolding/pv-ladder/build_cmodel5d.py").read_text())
    vals = [n.value for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", None) == "EXPECT"]
    assert len(vals) == 1
    return ast.literal_eval(vals[0])["products"]


def files_tsv():
    ms, old, rows = MS.read_text(), expect_135(), []
    for t in TASKS:
        rel = f"main/ms139_{t}/L-5D-PV_e_{t}.npz"
        hits = re.findall(rf"^([0-9a-f]{{64}})\t\d+\t{re.escape(rel)}$", ms, re.M)
        assert len(hits) == 1, (rel, hits)
        rows.append(("139", hits[0], f"L-5D-PV_e_{t}.npz", f"{PS}/ensemble-ms139-20261218/{rel}"))
    rows.append(("139", CENTRAL[0], "central139_r1.npz", CENTRAL[1]))
    for t in TASKS:
        rows.append(("135", old[f"L-5D-PV_e_{t}"], f"L-5D-PV_e_{t}.npz", f"{PS}/pv-ladder-20261024/products/L-5D-PV_e_{t}.npz"))
    return "".join("\t".join(r) + "\n" for r in rows).encode()


def prep_sums():
    rows = re.findall(r"^([0-9a-f]{64})  out/prep/(ratios/L-5D-PV/(?:tune_v1|genie_mec|nuwro|gibuu)\.json)$", PREP.read_text(), re.M)
    assert len(rows) == 4, rows
    return "".join(f"{h}  ./{p}\n" for h, p in rows).encode()


def remote(files, raw):
    head = (HERE / "remote_head.sh").read_bytes()
    for tag, body in ((b"@FILES@\n", files), (b"@RAW@\n", raw)):
        assert head.count(tag) == 1 and b"@@END" not in body
        head = head.replace(tag, body)
    return head


def connect(remote_sha):
    text = (ENS / "arrays-a-20261210/connect_arrays_a.sh").read_text()

    def once(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise SystemExit(f"edit not unique ({text.count(old)}): {old[:80]!r}")
        text = text.replace(old, new)

    def between(start, end, new):   # replaces [start, end): start unique
        nonlocal text
        if text.count(start) != 1:
            raise SystemExit(f"start not unique: {start[:60]!r}")
        a = text.index(start)
        text = text[:a] + new + text[text.index(end, a):]

    text = HEADER + text[text.index("\nset -u\n") + 1:]
    once("OUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-arrays-a", "OUTROOT=/Users/josephbailey/ibu-chi-data/cmodel139")
    pins = re.search(r"^SL=\$HERE/login_arrays_a\.sh\nSF=\$HERE/fetch_arrays_a\.sh\nSL_SHA=[0-9a-f]{64}\nSF_SHA=[0-9a-f]{64}\n", text, re.M)
    once(pins.group(0), f"SR=$HERE/fetch_remote.sh\nSR_SHA={remote_sha}\n")
    between("  debug)  [", "\nesac\n[ -z \"${ENS_DRY_RUN", MODES)
    between('if [ "$MODE" != fetch ]; then\n', 'echo "gates passed: ', SCAN)
    return text.encode()


def raw_names():
    """The committed list: regenerated from INPUTS.sha256 when that file is in the checkout, else kept as committed."""
    src = ENS.parent / "fd/gencmp/INPUTS.sha256"
    if not src.is_file():
        return (HERE / "raw-names.txt").read_bytes()
    pat = re.compile(r"/(genie_mefhc_(cv|mec)_ALL\.gst\.root|genie_supp_(cv|mec)\.gst\.root|FinalEvents\.dat|flat5d\.root"
                     r"|nuwro_flat5d_p\d+\.root|nuwro_supp_flat5d\.root)$")
    paths = [ln.split()[1] for ln in src.read_text().splitlines() if re.match(r"[0-9a-f]{64}  /pscratch/", ln)]
    return "".join(p + "\n" for p in sorted(p for p in paths if pat.search(p))).encode()


def main():
    files, raw = files_tsv(), raw_names()
    rem = remote(files, raw)
    want = {"files.tsv": files, "raw-names.txt": raw, "prep-SHA256SUMS-139": prep_sums(), "fetch_remote.sh": rem,
            "connect_cmodel139.sh": connect(sha(rem))}
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_fetch.py [--check]")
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
