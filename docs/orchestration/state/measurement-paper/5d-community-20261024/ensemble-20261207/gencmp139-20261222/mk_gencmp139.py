#!/usr/bin/env python3
"""Write this package's generated files, or check them (gencmp139-20261222).

    python3 -I -B mk_gencmp139.py [--check]

INPUTS-139.sha256   every file the rebuild may read, from committed records: order 3's inputs.json (staged raw copies), its r11
                    fetch (139 products and flat files), the 135 rebuild's INPUTS.sha256 (MP-5's pools), and the 139
                    converters of this repository (under @PW@, filled on the login node).
submit_remote.sh    submit_head.sh, then every sent file in a quoted heredoc with its sha256, then submit_tail.sh.
connect_gencmp139.sh  arrays-a's connect_arrays_a.sh with the edits below, each an exact, once-only replacement.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
O3 = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-order3"
R11 = O3 / "receipts/fetch-r11-20261217T182447Z"
ROOT = "/pscratch/sd/j/josephrb/eav139-order3-20261215"
END = "@@END-OF-SENT-FILE@@"
G = "3d-unfolding/genie"
TREE = ["2d-unfolding/unfold_2d_omnifold_unbinned.py", "3d-unfolding/unfold_3d_omnifold_unbinned.py", "3d-unfolding/xsec_3d.py",
        *(f"{G}/{n}.py" for n in ("genie_mec_to_xsec3d", "genie_to_xsec3d", "gen_to_xsec5d", "gen_to_xsec_eavailW", "gibuu_to_xsec3d",
                                  "gibuu_to_xsec_eavailW", "gst_reader", "nuwro_to_xsec3d", "nuwro_to_xsec_eavailW"))]
CODE = ["nd-unfolding/fd_gencmp_rebuild.py", "nd-unfolding/fd_gencmp_kin.py", "nd-unfolding/s5p_stage1_inspect.py",
        f"{G}/gen5d_flux_reweight.py", f"{G}/gen5d_flux_supplement.py", "measurement-paper/phase1/mp3b/mp3b_build.py",
        "measurement-paper/phase1/mp3c/mp3c_build.py", "measurement-paper/phase1/mp3c/mp3c_card.py",
        "measurement-paper/phase1/mp3c/mp3c_probe.py", "measurement-paper/phase1/mp5/mp5_genie.py"]
JOBCARD = f"{G}/work_gibuu/gibuu_mefhc_numu.job"
STAGED = re.compile(r"/(genie_mefhc_(cv|mec)_ALL\.gst\.root|xsec_graphs\.root|flux_mefhc_numu(_nuwro)?\.root|FinalEvents\.dat"
                    r"|genie_supp_(cv|mec)\.gst\.root|flux_phi_t_50_100\.root|xsec_graphs_regen_e(50|100)\.root)$")

HEADER = '''#!/bin/bash
# Table IV's generator rebuild at DEF 139: the launcher (gencmp139-20261222): ONE attached connect to saul per call. GENERATED
# by mk_gencmp139.py from arrays-a's connect_arrays_a.sh; do not hand-edit. Its gates, snapshot and step are unchanged.
#   connect_gencmp139.sh <sha256 of this file named in the GO> <cov2d window token> submit [--check-only]
#   connect_gencmp139.sh <sha256 of this file named in the GO> <cov2d window token> fetch <PW name> [--check-only]
# submit makes one new PW, writes the package's code there and submits ONE debug job; fetch prints its logs and record. The
# script goes on stdin as the private snapshot whose bytes were hashed against its pin; nothing else is sent. ssh runs with
# NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot, all sent code included and in plain text, is scanned for a
# ".tape" path component before the connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (stdout), s.err, s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The OUT is committed before it is read.
'''
USAGE = "<sha> <token> submit | fetch <PW name> [--check-only]"
MODES = f'''  submit) [ "$#" -eq 3 ] || {{ [ "$#" -eq 4 ] && [ "$4" = --check-only ]; }} || {{ echo "REFUSED: usage: {USAGE}"; exit 2; }}
          FLAG=${{4:-}}; SCRIPT=$SL; PIN=$SL_SHA; WALL=1200
          RCMD="exec timeout -k 60 900 nice -n 19 bash -s submit" ;;
  fetch)  [ "$#" -eq 4 ] || {{ [ "$#" -eq 5 ] && [ "$5" = --check-only ]; }} || {{ echo "REFUSED: usage: {USAGE}"; exit 2; }}
          PWN=$4; FLAG=${{5:-}}; SCRIPT=$SF; PIN=$SF_SHA; WALL=1200
          [[ "$PWN" =~ ^gencmp139-[0-9]{{8}}T[0-9]{{6}}Z$ ]] || {{ echo "REFUSED: not a gencmp139 PW name"; exit 2; }}
          RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch $PWN" ;;
  *) echo "REFUSED: usage: {USAGE}"; exit 2 ;;'''
SCAN = '''hit=$(/usr/bin/grep -nE "$TAPE_RE" "$SNAP"); rc=$?
[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: the snapshot names a .tape path or cannot be scanned (grep rc $rc): ${hit:0:300}"; exit 6; }
echo "blinding: the snapshot names no .tape path"
'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def inputs():
    rows = {}
    for r in json.loads((O3 / "inputs.json").read_text())["inputs"]:
        if r["stage"] == "hpss" and STAGED.search(r["at"]):
            rows[f"{ROOT}/{r['at']}"] = r["sha256"]
        if r["role"] == "GiBUU flux (CVMFS)":
            rows[r["at"]] = r["sha256"]
        if r["role"] == "GiBUU jobcard":
            assert sha((REPO / JOBCARD).read_bytes()) == r["sha256"]
            rows["@PW@/jobcard/gibuu_mefhc_numu.job"] = r["sha256"]
    assert len(rows) == 5 + 80 + 5 + 2, len(rows)
    prod = dict(ln.split()[::-1] for ln in (R11 / "products.sha256").read_text().splitlines())
    for n in ("genie_cv_xsec5d_full", "genie_mec_xsec5d_full", "nuwro_cv_xsec5d_full", "gibuu_cv_xsec5d_fluxfix", "phi_t"):
        rows[f"{ROOT}/gen5d_fluxfix/{n}.npz"] = prod[f"{ROOT}/gen5d_fluxfix/{n}.npz"]
    flat = re.findall(rf"^([0-9a-f]{{64}})  ({ROOT}/(?:gen5d/nuwro_flat5d/nuwro_flat5d_p[1-8]|gen5d_fluxfix/supp/nuwro/nuwro_supp_flat5d)\.root)$",
                      (R11 / "job.out.txt").read_text(), re.M)
    assert len({p for _, p in flat}) == len(flat) == 9
    rows.update((p, h) for h, p in flat)
    pools = re.findall(r"^([0-9a-f]{64})  (/pscratch/\S+/mp5/run/pool/pool_b[0-5]\.npy)$", (ENS.parent / "fd/gencmp/INPUTS.sha256").read_text(), re.M)
    assert len(pools) == 6
    rows.update((p, h) for h, p in pools)
    rows.update((f"@PW@/tree139/{f}", sha((REPO / f).read_bytes())) for f in TREE)
    return "".join(f"{h}  {p}\n" for p, h in sorted(rows.items())).encode()


def submit(pins):
    sent = [("INPUTS-139.sha256", pins), ("job.sh", (HERE / "job.sh").read_bytes()), ("rebuild139.py", (HERE / "rebuild139.py").read_bytes()),
            ("jobcard/gibuu_mefhc_numu.job", (REPO / JOBCARD).read_bytes()), *((f"code/{f}", (REPO / f).read_bytes()) for f in CODE),
            *((f"tree139/{f}", (REPO / f).read_bytes()) for f in TREE)]
    out = [(HERE / "submit_head.sh").read_bytes()]
    for name, raw in sent:
        if not raw.endswith(b"\n") or END.encode() in raw or b"\0" in raw:
            raise SystemExit(f"{name} cannot be carried in a heredoc")
        out.append(f"put {name} {sha(raw)} <<'{END}'\n".encode() + raw + f"{END}\n".encode())
    tail = (HERE / "submit_tail.sh").read_bytes()
    assert tail.count(b"@NPINS@") == 1
    return b"".join(out) + tail.replace(b"@NPINS@", str(len(pins.splitlines())).encode())


def connect(sl, sf):
    text = (ENS / "arrays-a-20261210/connect_arrays_a.sh").read_text()

    def once(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise SystemExit(f"edit not unique ({text.count(old)}): {old[:80]!r}")
        text = text.replace(old, new)

    def between(start, end, new):
        nonlocal text
        if text.count(start) != 1:
            raise SystemExit(f"start not unique: {start[:60]!r}")
        a = text.index(start)
        text = text[:a] + new + text[text.index(end, a):]

    text = HEADER + text[text.index("\nset -u\n") + 1:]
    once("OUTROOT=/Users/josephbailey/ibu-chi-data/ensemble-arrays-a", "OUTROOT=/Users/josephbailey/ibu-chi-data/gencmp139")
    pins = re.search(r"^SL=\$HERE/login_arrays_a\.sh\nSF=\$HERE/fetch_arrays_a\.sh\nSL_SHA=[0-9a-f]{64}\nSF_SHA=[0-9a-f]{64}\n", text, re.M)
    once(pins.group(0), f"SL=$HERE/submit_remote.sh\nSF=$HERE/fetch_remote.sh\nSL_SHA={sl}\nSF_SHA={sf}\n")
    between("  debug)  [", "\nesac\n[ -z \"${ENS_DRY_RUN", MODES)
    between('if [ "$MODE" != fetch ]; then\n', 'echo "gates passed: ', SCAN)
    return text.encode()


def main():
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gencmp139.py [--check]")
    pins = inputs()
    sub = submit(pins)
    want = {"INPUTS-139.sha256": pins, "submit_remote.sh": sub,
            "connect_gencmp139.sh": connect(sha(sub), sha((HERE / "fetch_remote.sh").read_bytes()))}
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
