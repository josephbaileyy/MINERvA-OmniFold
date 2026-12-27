#!/usr/bin/env python3
"""Write this package's generated files, or check them (copyhome-20261222).

    python3 -I -B mk_copyhome.py            # write them
    python3 -I -B mk_copyhome.py --check    # exit 1 if any differs from what this would write

files.tsv            set, sha256, bytes, path below /pscratch/sd/j/josephrb. ms139: the 36 files the class verify lacks, from
                     MS139's committed fetch. closure: tier3-design's 224 files, from closure-source.tsv (its sha256 is pinned).
                     central: v2's central member's per-event column, the kinematics table its rows follow, and its union
                     histogram, all from the refree leg's committed fetch; inputs only (no projected value).
                     pool: the six neutrino-direction arrays that the Table IV job reads, at gencmp139's own input pins.
                     native: the 138 native NuWro-on-CH flat files at their recorded sha256, and their 138 event files, which have
                     no recorded sha256 ("-"), all at the sizes listed on 2026-12-22T06:57Z.
                     ptruth: the four DEF 139 run-period truths, at the digests and sizes in the U-B fetch's committed manifest.
                     carbon135: the 135 rebuild's five NuWro-on-carbon seed variants, at the digests in its rebuild_b.json and the
                     sizes in the HPSS log of their archive (its first copy; both copies have the same sizes).
                     dnrepeat: the IBU replay's D_N.npz and the repeat run of v2's central product. run5a: five inputs of the 139
                     run-period readout. No record found holds playlist_term.npz's size ("-"): it is pinned by sha256 alone.
                     period2d: the 36 2D unfolds by run period (three periods; seeds 42 and 43 and ten replicas each), at the digests in
                     their committed analysis.json, all without a size: the remote script adds the sizes up first and sends nothing over 500 MB.
                     v2members: the product and the union histogram of every member of four definition 139 classes (batch 1 of the
                     statistical replicas, universes, seeds, laterals), from the listing in each class's committed production fetch.
                     v1replay: version 1's per-event weights and constants, for the projection's control 6. Digests and sizes: the
                     input manifest of version 1's projection, and the logs of the files' HPSS archive, which must agree.
                     v2added: the product and the union histogram of the 11 C_resp members and of the 3 run-period centrals, from
                     their classes' committed production fetches. The run-period class is not accepted yet.
                     u1c: every array of eavail139's 2b job U-C at 139.57 (168 universes, 80 seed products, 24 background dumps), at the
                     digests and sizes in its committed fetch's manifest, each one also in the job's own step record.
                     periods139r: the product of each of the 30 run-period replicas, at the paths and digests of its accepted class manifest and
                     the sizes of its committed production fetch, which must agree with that manifest on every digest.
                     order3: eavail139's order 3, the 12 generator grids at 139.57, phi_t.npz and phi_t.json, at the digests and sizes in its
                     committed fetch. The ratio builder's other input, the analysis grid's bin edges, is made at home: mk_grid_edges.py.
                     tunes139: the bridged truth ratios of the GENIE v3 tunes G18 and AR23 at 139.57 (job 63728341), at the digests and sizes in the
                     job's committed END fetch, whose three records of them must agree.
fetch_remote.sh      remote_head.sh with files.tsv filled in.
fetch_covcmp.sh      the same for the set covcmp, which is not in files.tsv: LL5D's completeness-fix reruns at 135, the union histogram and
                     the product of each of tier3-design's 4,969 members, from its two pinned tables. The launcher sends this script
                     for that set only, so that the other sets' script does not carry 9,938 more rows.
fetch_v2batches.sh   the same for the sets v2b2, v2b3 and v2b4, one per batch: the product and the union histogram of every member of
                     batches 2 to 4 of the statistical replicas, like v2members, from each batch's roster and committed production fetch.
connect_covcmptape.sh  the same launcher for fetch_covcmptape.sh, which streams two of LL5D's archives home from tape.
connect_results139.sh  the same launcher for fetch_results139.sh, which copies the results of small139 and purity139 home, at the digests
                     that each job's END fetch prints.
connect_events139.sh  the same launcher for fetch_events139.sh, which sends the 139.57 MeV event file home as it is.
connect_calib4.sh    the same launcher for fetch_calib4.sh, which reads 38 small files out of MINERvA's public archive.
connect_copyhome.sh  cmodel139's launcher with the edits below, each an exact, once-only replacement. Its gates, snapshot,
                     power and portability blocks and its step are carried unchanged.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ENS = HERE.parent
MS = ENS / "model-spread-139-20261218/receipts/fetch-submit-20261220T115041Z/s.out.txt"
CLOSURE_SHA = "b898e901b5d0a855f9d2b6c573a20c0ce05784831f94f60ab0642fbe2ab4fa2e"
LAUNCHER_SHA = "3267c6cf3f693017e9f982700c22fa51946c690ac1d6311e9d2fb6113c722ff8"
TASKS = ("tune_v1", "genie_mec", "nuwro", "gibuu", "closure_nuwro", "closure_tune_v1")
PS = "/pscratch/sd/j/josephrb/"
REFREE = ENS / "refree-leg-20261210/receipts/fetch-submit-20261211T182158Z/s.out"
REFREE_DIR = "ensemble-refree-leg-20261211/"
CENTRAL = ("r1/product/ensemble-columns/data_b-_j-.w.npz", "table/of_inputs_5d_v2.table.npz",
           "r1/product/ensemble-union/data_b-_j-.union.npz")
INPUTS139 = ENS / "gencmp139-20261222/INPUTS-139.sha256"
REBUILD_B = ENS.parent / "fd/gencmp/readout/rebuild_b.json"
NATIVE = ENS / "gencmpN139-20261222"
LISTING = ENS / "gencmpH139-20261222/receipts/submit-20261222T065709Z/s.out.txt"
HTAR_LOG = ENS.parent / "fd/gencmp-e/rerun1/hpss/htar.log"
PTRUTH = ENS.parents[2] / "v2-20261130/eavail139/binding-u1/receipts/fetch-20261213-ub/npz.manifest.txt"
POOL = "measurement-paper/phase1/mp5/run/pool/"
DN_PINS = ENS.parents[2] / "ben-b-20261124/blocks5d-20261124/vf-input-check-20261125/extraction/p2.tsv"
PERIOD2D = ENS.parents[2] / "2d-closeout/period-unfold-20261014/outputs/analysis.json"
DECL1 = ENS.parent / "fd/receipts-ct/preserve/decl1.out"
# v2members: each class's roster and members, its production folder, and the committed fetch that hashed every file in it
V2 = (("setA-139.tsv", 50, "ensemble-arraysa-setA139-20261222T091021Z", "setA139-fetch-20261222T104103Z/s.out"),
      ("universes-139.tsv", 175, "ensemble-arraysa-universes139-20261221T031354Z", "fetch-20261221T172333Z/s.out.txt"),
      ("seeds-139.tsv", 80, "ensemble-arraysa-seeds139-20261219T223544Z", "fetch-20261220T020920Z/s.out"),
      ("laterals-139.tsv", 10, "ensemble-arraysa-laterals139-20261218T142603Z", "fetch-20261218T152426Z/s.out"))
# one set for each later batch of the replicas: the same
V2B = {"v2b2": ("setA-139-b2.tsv", 640, "ensemble-arraysa-setA139b2-20261222T150600Z", "setA139b2-fetch-20261222T190926Z/s.out"),
       "v2b3": ("setA-139-b3.tsv", 640, "ensemble-arraysa-setA139b3-20261222T165400Z", "setA139b3-fetch-20261222T192011Z/s.out"),
       "v2b4": ("setA-139-b4.tsv", 670, "ensemble-arraysa-setA139b4-20261222T200502Z", "setA139b4-fetch-20261222T232917Z/s.out")}
# v2added: each class's production folder and its committed fetch
CRESP139 = "ensemble-arraysa-cresp139-20261222T060231Z", "fetch-20261222T065228Z/s.out.txt"
PERIODS139 = "ensemble-arraysa-periods139-20261219T061733Z", "fetch-20261219T130251Z/s.out"
# periods139r: its production folder, its committed fetch, and the class manifest that the director accepted
PERIODS139R = "ensemble-arraysa-periods139r-20261222T215543Z", "periods139r-fetch-20261222T224350Z/s.out"
PERIODS139R_MANIFEST = (ENS / "arrays-a-run-20261211/class-reports-139-20261222/periods139r-replicas/class-manifest.tsv",
                        "ddf9d0ff158737bd81d132b801f90783d30ea3b83c131f7cab8c51a309eec590")
# u1c: eavail139's 2b job U-C, its committed fetch (the arrays themselves are not in git)
UC = ENS.parents[2] / "v2-20261130/eavail139/binding-u1/receipts/fetch-uc-20261209"
# order3: eavail139's order 3 (the generator grids at 139.57), its committed fetch
ORDER3 = ENS.parents[2] / "v2-20261130/eavail139/binding-order3/receipts/fetch-r11-20261217T182447Z"
# tunes139: its folder and its committed END fetch
TUNES139 = "tunes139-20261223T022822Z", ENS / "tunes139-20261222/receipts/fetch-20261223T024551Z/s.out.txt"
# jan4: evw2d's post-run record, and the archive list of the three 135 MeV generator grids (its sizes are in the block check's own readings)
EVW2D = ENS.parents[2] / "2d-closeout/evw2d-20261124/receipts/run-20261126/post"
S5P_SUMS = ENS.parents[2] / "s5p/archive/SHA256SUMS-s5p-archive-20261006.txt"
BLOCKS5D = ENS.parents[2] / "ben-b-20261124/blocks5d-20261124/vf-input-check-20261125/run/vf_inputs_check.tsv"
# covcmp: tier3-design's two tables for the projection half of V2-COVCMP
COVCMP = ENS.parents[2] / "v2-20261130/v2-covcmp-20261222/projection"
COVCMP_TABLES = (("COVCMP-FILES.tsv", "575d892db3987e0c2803a279d3f56a9c1875c33c3b952ff1aa0d8fa2b2a47f47"),
                 ("COVCMP-PRODUCTS.tsv", "c5e04fd7d6337c4ab0178422d2624903ef916e47c47b9a075b648a0b46547aa0"))
V1_MANIFEST = ENS.parents[2] / "proj5d-published-r2-20261210/INPUTS-MANIFEST.tsv"
V1_HPSS = ENS.parent / "fd/evw5d-20261125/receipts/attempt2-hpss/hpss"

HEADER = '''#!/bin/bash
# Copies pinned files home, read-only (copyhome-20261222): the launcher, ONE attached connect to saul per call. GENERATED by
# mk_copyhome.py from cmodel139's launcher; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_copyhome.sh <sha256 of this file named in the GO> <cov2d window token> ms139|closure|central|pool|native|ptruth|carbon135|dnrepeat|run5a|period2d|v2members|v1replay|v2added|u1c|order3|periods139r|tunes139|jan4|covcmp|v2b2|v2b3|v2b4 [--check-only]
#   connect_copyhome.sh <sha256 of this file named in the GO> <cov2d window token> gencmp|gencmpH|gencmpN <PW name> <sha256 of its out.sha256> [--check-only]
# It sends fetch_remote.sh (for covcmp: fetch_covcmp.sh; for v2b2 to v2b4: fetch_v2batches.sh), which checks every file against its pin and, only if all pass, writes one tar to stdout; it writes,
# submits and deletes nothing on NERSC. (dnrepeat, run5a and jan4: a file that is no longer there is reported and the others are sent, exit 4.) The script goes on stdin as the private snapshot whose bytes were hashed against its pin.
# ssh runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (the tar), s.err (the log), s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The tar stays on disk; its sha256 and everything else are committed before being read.
'''
MODES = '''  ms139|closure|central|pool|native|ptruth|carbon135|dnrepeat|run5a|period2d|v2members|v1replay|v2added|u1c|order3|periods139r|tunes139|jan4|covcmp|v2b2|v2b3|v2b4)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> $MODE [--check-only]"; exit 2; }
          FLAG=${4:-}; ARGS=$MODE ;;
  gencmp) { [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }; } &&
          [[ "$4" =~ ^gencmp139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ "$5" =~ ^[0-9a-f]{64}$ ]] ||
          { echo "REFUSED: usage: <sha> <token> gencmp <PW name> <sha256 of its out.sha256> [--check-only]"; exit 2; }
          FLAG=${6:-}; ARGS="gencmp $4 $5" ;;
  gencmpH) { [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }; } &&
          [[ "$4" =~ ^gencmpH139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ "$5" =~ ^[0-9a-f]{64}$ ]] ||
          { echo "REFUSED: usage: <sha> <token> gencmpH <PW name> <sha256 of its out.sha256> [--check-only]"; exit 2; }
          FLAG=${6:-}; ARGS="gencmpH $4 $5" ;;
  gencmpN) { [ "$#" -eq 5 ] || { [ "$#" -eq 6 ] && [ "$6" = --check-only ]; }; } &&
          [[ "$4" =~ ^gencmpN139-[0-9]{8}T[0-9]{6}Z$ ]] && [[ "$5" =~ ^[0-9a-f]{64}$ ]] ||
          { echo "REFUSED: usage: <sha> <token> gencmpN <PW name> <sha256 of its out.sha256> [--check-only]"; exit 2; }
          FLAG=${6:-}; ARGS="gencmpN $4 $5" ;;
  *) echo "REFUSED: usage: <sha> <token> ms139|closure|central|pool|native|ptruth|carbon135|dnrepeat|run5a|period2d|v2members|v1replay|v2added|u1c|order3|periods139r|tunes139|jan4|covcmp|v2b2|v2b3|v2b4|gencmp|gencmpH|gencmpN ... [--check-only]"; exit 2 ;;
esac
SCRIPT=$SR; PIN=$SR_SHA; WALL=1800
case "$MODE" in central|pool|native|v1replay|jan4|covcmp) WALL=3600 ;; esac   # 1.3, 1.6, 2.9, 1.7, 1.2 and 4.5 GB
[ "$MODE" != covcmp ] || { SCRIPT=$HERE/fetch_covcmp.sh; PIN=@COVCMP@; }
[[ "$MODE" != v2b[0-9] ]] || { SCRIPT=$HERE/fetch_v2batches.sh; PIN=@V2BATCHES@; }
RCMD="exec timeout -k 10 $((WALL - 300)) nice -n 19 bash -s $ARGS"'''

TAPE_HEADER = '''#!/bin/bash
# Streams two of LL5D's archives home from tape, read-only (copyhome-20261222): the launcher, ONE attached connect to saul.
# GENERATED by mk_copyhome.py from cmodel139's launcher; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_covcmptape.sh <sha256 of this file named in the GO> <cov2d window token> covcmptape [--check-only]
# It sends fetch_covcmptape.sh, which lists the archives and, only if both have their recorded sizes, writes them to stdout one after the
# other; nothing is written on scratch, CFS or HPSS. unpack_covcmptape.py checks sizes, md5s and each member at home.
# ssh runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (the archives), s.err (the log), s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. s.out stays on disk; its sha256 and everything else are committed before being read.
'''
TAPE_MODES = '''  covcmptape)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> covcmptape [--check-only]"; exit 2; }
          FLAG=${4:-}; ARGS=$MODE ;;
  *) echo "REFUSED: usage: <sha> <token> covcmptape [--check-only]"; exit 2 ;;
esac
SCRIPT=$SR; PIN=$SR_SHA; WALL=3600   # 0.5 GB, plus the wait for the tape
RCMD="exec timeout -k 10 $((WALL - 300)) nice -n 19 bash -s $ARGS"'''

RESULTS_HEADER = '''#!/bin/bash
# Copies the results of small139 and purity139 home, read-only (copyhome-20261222): the launcher, ONE attached connect to saul per call.
# GENERATED by mk_copyhome.py from cmodel139's launcher; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_results139.sh <sha256 of this file named in the GO> <cov2d window token> small139 <PW name> <sha256 of its products.sha256> [--check-only]
#   connect_results139.sh <sha256 of this file named in the GO> <cov2d window token> purity139 <PW name> <sha256 of its products.sha256> <sha256 of its background_share.json, or none> [--check-only]
# It sends fetch_results139.sh, which knows the results' names, checks each one against products.sha256 and, only if all pass, writes one tar to
# stdout; it writes, submits and deletes nothing on NERSC, and shows no content. unpack_results139.py checks everything again at home.
# ssh runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (the tar), s.err (the log), s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. The tar stays on disk; its sha256 and everything else are committed before being read.
'''
RESULTS_MODES = '''  small139|purity139)
          N=5; [ "$MODE" = small139 ] || N=6
          { [ "$#" -eq "$N" ] || { [ "$#" -eq $((N + 1)) ] && [ "${!#}" = --check-only ]; }; } &&
          [[ "$4" =~ ^$MODE-[0-9]{8}T[0-9]{6}Z$ && "$5" =~ ^[0-9a-f]{64}$ ]] && { [ "$N" -eq 5 ] || [[ "$6" =~ ^([0-9a-f]{64}|none)$ ]]; } ||
          { echo "REFUSED: usage: <sha> <token> small139 <PW name> <sha256 of products.sha256> | purity139 <PW name> <sha256 of products.sha256> <sha256 of background_share.json, or none> [--check-only]"; exit 2; }
          FLAG=; [ "$#" -eq "$N" ] || FLAG=--check-only
          ARGS="$MODE $4 $5"; [ "$N" -eq 5 ] || ARGS="$ARGS $6" ;;
  *) echo "REFUSED: usage: <sha> <token> small139|purity139 ... [--check-only]"; exit 2 ;;
esac
SCRIPT=$SR; PIN=$SR_SHA; WALL=1800
RCMD="exec timeout -k 10 $((WALL - 300)) nice -n 19 bash -s $ARGS"'''

EVENTS_HEADER = '''#!/bin/bash
# Copies the 139.57 MeV event file home, read-only (copyhome-20261222): the launcher, ONE attached connect to saul.
# GENERATED by mk_copyhome.py from cmodel139's launcher; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_events139.sh <sha256 of this file named in the GO> <cov2d window token> events139 [--check-only]
# It sends fetch_events139.sh, which checks the file's kind, its size (at most 6 GB) and its sha256 and, only if all pass, writes its bytes to stdout;
# it writes, submits and deletes nothing on NERSC, and shows no content. unpack_events139.py checks the sha256 again at home.
# It refuses unless the disk at home has 12 GB free.
# ssh runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (the file itself), s.err (the log), s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. s.out stays on disk; its sha256 and everything else are committed before being read.
'''
EVENTS_MODES = '''  events139)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> events139 [--check-only]"; exit 2; }
          FLAG=${4:-}; ARGS=$MODE ;;
  *) echo "REFUSED: usage: <sha> <token> events139 [--check-only]"; exit 2 ;;
esac
free=$(df -Pk "${OUTROOT%/*}" | awk 'NR == 2 { print $4 }')
[[ "$free" =~ ^[0-9]+$ ]] && [ "$free" -ge 12000000 ] || { echo "REFUSED: ${free:-?} kB free at home, under 12000000"; exit 3; }
SCRIPT=$SR; PIN=$SR_SHA; WALL=3600   # up to 6 GB
RCMD="exec timeout -k 10 $((WALL - 300)) nice -n 19 bash -s $ARGS"'''

CALIB_HEADER = '''#!/bin/bash
# Copies 38 small files of MINERvA home (four on calibration, 34 of its two neutron corrections), read-only (copyhome-20261222): the launcher, ONE attached connect to saul.
# GENERATED by mk_copyhome.py from cmodel139's launcher; do not hand-edit. Its gates, snapshot and step are carried unchanged.
#   connect_calib4.sh <sha256 of this file named in the GO> <cov2d window token> calib4 [--check-only]
# It sends fetch_calib4.sh, which checks the size and the sha256 of MINERvA's public parameter archive on scratch and, only if both pass, writes a tar
# of the 38 files to stdout; it writes, submits, unpacks and deletes nothing on NERSC, and shows no content. unpack_calib4.py checks them again at home.
# ssh runs with NO config file (-F /dev/null). Runs only on the director's GO for THIS file's sha, inside cov2d's held window.
# BLINDING (the director's binding rule, 2026-12-08): the snapshot is scanned for a ".tape" path component before the
# connect; a hit, or a scan that cannot run, refuses (exit 6).
# OUT=$OUTROOT/<mode>-<UTC>/ gets s.out (the tar), s.err (the log), s-rc.txt, script-sha256.txt, launcher-sha256.txt,
# remote-commands.txt, window.txt, utc.txt. s.out never goes into git: MINERvA's files. Its sha256 and everything else are committed before being read.
'''
CALIB_MODES = '''  calib4)
          [ "$#" -eq 3 ] || { [ "$#" -eq 4 ] && [ "$4" = --check-only ]; } || { echo "REFUSED: usage: <sha> <token> calib4 [--check-only]"; exit 2; }
          FLAG=${4:-}; ARGS=$MODE ;;
  *) echo "REFUSED: usage: <sha> <token> calib4 [--check-only]"; exit 2 ;;
esac
SCRIPT=$SR; PIN=$SR_SHA; WALL=1800   # one pass through 2.6 GB
RCMD="exec timeout -k 10 $((WALL - 300)) nice -n 19 bash -s $ARGS"'''


def sha(b):
    return hashlib.sha256(b).hexdigest()


def ms139_rows():
    found = re.findall(r"^([0-9a-f]{64})\t(\d+)\t((?:main|repeat)/ms139_\w+/\S+)$", MS.read_text(), re.M)
    out = []
    for leg in ("main", "repeat"):
        for t in TASKS:
            d = rf"{leg}/ms139_{t}/"
            unf = rf"L-5D-PV_e_{t}"
            want = [rf"ensemble-union/{unf}\.union\.npz"] if leg == "main" else [rf"{unf}\.npz"]
            for pat in want + [rf"RUN-pvl_unfold-{unf}-\d+-\d+\.done", rf"RUN-pvl_unfold-{unf}-\d+-\d+\.SHA256SUMS"]:
                hit = [r for r in found if re.fullmatch(re.escape(d) + pat, r[2])]
                assert len(hit) == 1, (d, pat, hit)
                out.append(("ms139", hit[0][0], hit[0][1], "ensemble-ms139-20261218/" + hit[0][2]))
    assert len(out) == 36 and sum(int(r[2]) for r in out) == 5942216
    return out


def closure_rows():
    raw = (HERE / "closure-source.tsv").read_bytes()
    assert sha(raw) == CLOSURE_SHA, "closure-source.tsv is not tier3-design's list"
    head, *rows = [ln.split("\t") for ln in raw.decode().splitlines()]
    assert head == ["class", "member", "sha256", "bytes", "path"] and len(rows) == 224
    assert all(r[4].startswith(PS) for r in rows)
    return [("closure", r[2], r[3], r[4][len(PS):]) for r in rows]


def refree_rows(which, rels):
    """Digests and sizes read from the refree leg's committed fetch, where each file has one digest row and one size row."""
    leg, out = REFREE.read_text(), []
    for rel in rels:
        full = REFREE_DIR + rel
        s = re.findall(rf"^([0-9a-f]{{64}})  {re.escape(PS + full)}$", leg, re.M)
        n = re.findall(rf"^([0-9a-f]{{64}})\t(\d+)\t{re.escape(rel)}$", leg, re.M)
        assert len(set(s)) == len(set(n)) == 1 and s[0] == n[0][0], (rel, s, n)
        out.append((which, s[0], n[0][1], full))
    return out


def central_rows():
    return refree_rows("central", [f"main/{r}" for r in CENTRAL])


def pool_rows():
    """Digests: the Table IV job's own input pins. Sizes: the 135 rebuild's record of the same digests."""
    pins = dict(reversed(ln.split("  ")) for ln in INPUTS139.read_text().splitlines() if f"{PS}{POOL}" in ln)
    sizes = {}

    def walk(x):
        if isinstance(x, dict):
            if str(x.get("path", "")).startswith(PS + POOL) and "bytes" in x:
                sizes[x["path"], x["sha256"]] = x["bytes"]
            x = list(x.values())
        for y in x if isinstance(x, list) else ():
            walk(y)
    walk(json.loads(REBUILD_B.read_text()))
    assert sorted(pins) == [f"{PS}{POOL}pool_b{b}.npy" for b in range(6)]
    return [("pool", pins[p], str(sizes[p, pins[p]]), p[len(PS):]) for p in sorted(pins)]


def native_rows():
    """The flat files' digests are the 135 record's; the event files have none. Every size is the listing's."""
    d = "gencmp-20261101/d/gen/"
    sizes = dict(reversed(m) for m in re.findall(r"^(\d+) ((?:main|supp)/c\d+/a0/\w+\.root)$", LISTING.read_text(), re.M))
    flat = {p[len(PS + d):]: s for s, p in re.findall(r"^([0-9a-f]{64})  (\S+/flat5d\.root)$", (NATIVE / "NATIVE.sha256").read_text(), re.M)}
    raw = {p[len(PS + d):]: n for n, p in re.findall(r"^(\d+)  (\S+/nuwro\.root)$", (NATIVE / "NATIVE-RAW.sizes").read_text(), re.M)}
    assert (len(flat), len(raw)) == (138, 138) and set(sizes) == {*flat, *raw} and all(sizes[p] == n for p, n in raw.items())
    return [("native", flat.get(p, "-"), sizes[p], d + p) for p in sorted(sizes)]


def ptruth_rows():
    """ALL, then the three run periods: one manifest row each."""
    out, text = [], PTRUTH.read_text()
    for p in ("ALL", "PA", "PB", "PC"):
        rel = f"lane0/out/check_{p}/truth_{p}.npz"
        hit = re.findall(rf"^([0-9a-f]{{64}})  (\d+)  \./out/{re.escape(rel)}$", text, re.M)
        assert len(hit) == 1, (rel, hit)
        out.append(("ptruth", *hit[0], f"eav139-u1b/{rel}"))
    return out


def carbon135_rows():
    out, log, d = [], HTAR_LOG.read_text(), json.loads(REBUILD_B.read_text())["outputs"]
    for s in range(202611011, 202611016):
        x = d[f"nuwro_C12_ana_s{s}"]
        rel = x["path"].removeprefix(PS)
        assert rel == f"gencmp-20261101/b/out/nuwro_C12_ana_s{s}.npz"
        sizes = re.findall(rf"^HTAR: v gencmp-e-20261101/(?:rerun1/)?inputs/{re.escape(rel)}, (\d+) bytes, ", log, re.M)
        assert len(sizes) == 2 and len(set(sizes)) == 1, (rel, sizes)
        out.append(("carbon135", x["sha256"], sizes[0], rel))
    return out


def dnrepeat_rows():
    rel = "ibu1-20261022/run/products/D_N.npz"
    hit = {tuple(c[3:5]) for c in (ln.split("\t") for ln in DN_PINS.read_text().splitlines()) if c[2:3] == [PS + rel]}
    assert len(hit) == 1, hit
    return [("dnrepeat", *hit.pop(), rel)] + refree_rows("dnrepeat", ["repeat/r1/product/data_b-_j-.npz"])


def run5a_rows():
    """The 139 central product, then version 1's inputs at the digests in the run-period term's own record; sizes from the HPSS log."""
    pins, log = DECL1.read_text(), HTAR_LOG.read_text()
    out = refree_rows("run5a", ["main/r1/product/data_b-_j-.npz"])
    for rel in ("tmp-playlist-term-20261016/out/playlist_term.npz", "s1-20261024/s1_assembly.npz", "cresp-20261026/out/cresp.npz",
                "s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"):
        s = set(re.findall(rf"^([0-9a-f]{{64}})  {re.escape(PS + rel)}$", pins, re.M))
        n = set(re.findall(rf"^HTAR: v gencmp-e-20261101/(?:rerun1/)?inputs/{re.escape(rel)}, (\d+) bytes, ", log, re.M))
        n = n or ({"-"} if rel.endswith("/playlist_term.npz") else n)
        assert len(s) == len(n) == 1, (rel, s, n)
        out.append(("run5a", s.pop(), n.pop(), rel))
    return out


def pairs(x):
    """Every {"path", "sha256"} record below x."""
    if isinstance(x, dict) and {"path", "sha256"} <= set(x):
        yield x
    for y in x.values() if isinstance(x, dict) else x if isinstance(x, list) else ():
        yield from pairs(y)


def period2d_rows():
    known, out = list(pairs(json.loads(PERIOD2D.read_text()))), []
    for run in [f"pu_{p}_{r}" for p in ("PA", "PB", "PC") for r in ("s42", "s43", *(f"b{i:02d}" for i in range(1, 11)))]:
        rel = f"2d-closeout-period-unfold-20261014/out/{run}/xsec.root"
        s = {x["sha256"] for x in known if x["path"] == PS + rel}
        assert len(s) == 1, (rel, s)
        out.append(("period2d", s.pop(), "-", rel))
    return out


def member_rows(which, pw, fetch, stems, whole=True):
    """Per member: its product and its union histogram, both from one attempt of the main pass, at the committed fetch's digests and sizes.
    ``whole``: the fetch must list no other member."""
    text = (ENS / "arrays-a-run-20261211" / fetch).read_text()
    assert PS + pw in text and re.search(r"^end=\S+ rc=0$", text.splitlines()[-1]), (fetch, "not this folder's fetch, or it failed")
    listed = {}
    for s, size, p in re.findall(r"^(\S+)\t(\d+)\t(main/\S+/product/(?:ensemble-union/)?[^/\s]+\.npz)$", text[text.index("\n== MANIFEST "):], re.M):
        assert p not in listed, p
        listed[p] = s, size
    attempts = [m.groups() for m in (re.fullmatch(r"(main/task-\d+/([^/]+))/product/\2\.npz", p) for p in listed) if m]
    attempt = {s: d for d, s in attempts}
    assert len(attempt) == len(attempts) and len(stems) == len(set(stems)), (fetch, "a member twice")
    want = [f"{attempt[s]}/product/{x}" for s in stems for x in (f"{s}.npz", f"ensemble-union/{s}.union.npz")]
    assert set(want) <= set(listed) and (not whole or len(want) == len(listed)), (fetch, "not exactly the roster's members")
    return [(which, *listed[p], f"{pw}/{p}") for p in want]


def roster(name, column):
    head, *rows = [ln.split("\t") for ln in (ENS / "arrays-a-20261210/tables/rosters" / name).read_text().splitlines() if not ln.startswith("#")]
    return [r[head.index(column)] for r in rows]


def classes_rows(which, classes):
    out = []
    for name, n, pw, fetch in classes:
        stems = roster(name, "stem")
        assert len(stems) == n, name
        out += member_rows(which, pw, fetch, stems)
    assert len({r[1] for r in out}) == len(out), "two files with one digest"
    return out


def v2added_rows():
    """The 11 C_resp members, and of the run periods only the 3 centrals: their 30 replicas lack KNOWN_ISSUES 113's fix and are superseded."""
    cresp = [s.removesuffix(".npz") for s in roster("cresp-139.tsv", "file_name")]
    centrals = [s for s in roster("periods-139.tsv", "stem") if s.endswith("_b-_j-")]
    assert len(cresp) == 11 and centrals == ["5b_PA_b-_j-", "5b_PB_b-_j-", "5b_PC_b-_j-"]
    out = member_rows("v2added", *CRESP139, cresp) + member_rows("v2added", *PERIODS139, centrals, whole=False)
    assert len({r[1] for r in out}) == len(out) == 28, "two files with one digest"
    return out


def periods139r_rows():
    """The 30 replicas' products only: no version-2 program opens their union histograms. Two records must agree on each file."""
    path, want = PERIODS139R_MANIFEST
    raw = path.read_bytes()
    assert sha(raw) == want, "the class manifest is not the accepted one"
    title, head, *rows = [ln.split("\t") for ln in raw.decode().splitlines()]
    assert title == ["# ensemble-class-manifest/2"] and all(len(r) == len(head) for r in rows)
    named = {f"{PERIODS139R[0]}/{r[head.index('product')]}": r[head.index("product_sha256")] for r in rows}
    stems = [s for s in roster("periods-139.tsv", "stem") if not s.endswith("_b-_j-")]
    out = [r for r in member_rows("periods139r", *PERIODS139R, stems) if "/ensemble-union/" not in r[3]]
    assert len(rows) == len(out) == len({r[1] for r in out}) == 30 and {r[3]: r[1] for r in out} == named, "the manifest and the fetch differ"
    return out


def v1replay_rows():
    """Version 1's three files. Two records must give each one the same digest and size: the projection's manifest and the archive's logs."""
    pins, tar, hashes = (p.read_text() for p in (V1_MANIFEST, V1_HPSS / "htar.log", V1_HPSS / "hpss.log"))
    out = []
    for name in ("weights.npz", "constants.npz", "constants.json"):
        rel = f"evw5d-20261125-r2/evw5d/{name}"
        a = set(re.findall(rf"^([0-9a-f]{{64}})\t(\d+)\t{re.escape(name)}\t", pins, re.M))
        n = set(re.findall(rf"^HTAR: v {re.escape(rel)}, (\d+) bytes, ", tar, re.M))
        s = set(re.findall(rf"^([0-9a-f]{{64}})  {re.escape(rel)}$", hashes, re.M))
        assert len(a) == len(n) == len(s) == 1 and a == {(*s, *n)}, (name, a, s, n)
        out.append(("v1replay", *a.pop(), rel))
    return out


def u1c_rows():
    """Every array of U-C's fetch. The manifest and the job's own record of the lane's outputs must agree on each digest."""
    head, *lines = (UC / "npz.manifest.txt").read_text().splitlines()
    steps = {k: (UC / f"out/lane{k}/out/steps.json").read_text() for k in range(24)}
    out = []
    for ln in lines:
        m = re.fullmatch(r"([0-9a-f]{64})  (\d+)  \./out/(lane(\d+)/out/(?:bkg|s1_\w+)/[A-Za-z0-9_]+\.npz)", ln)
        assert m and int(m[4]) in steps, ln
        full = f"eav139-u1c/{m[3]}"
        assert re.search(rf'"{re.escape(PS + full)}"', steps[int(m[4])]) and f'"{m[1]}"' in steps[int(m[4])], (full, "not in the job's own record")
        out.append(("u1c", m[1], m[2], full))
    kinds = [sum(f"/{d}" in r[3] for r in out) for d in ("bkg/bkg_dump.npz", "s1_prod_", "s1_seed")]
    assert len(out) == len({r[3] for r in out}) == 272 and kinds == [24, 168, 80], kinds
    return out


def order3_rows():
    """Order 3's 14 files, as its fetch hashed them at home and listed them on NERSC."""
    digest = dict(reversed(ln.split("  ")) for ln in (ORDER3 / "products.sha256").read_text().splitlines())
    remote = dict(reversed(ln.split("  ")) for ln in (ORDER3 / "products-remote.sha256").read_text().splitlines())
    size = {}
    for ln in (ORDER3 / "products-remote.stat.txt").read_text().splitlines():
        kind, links, n, p = ln.split("|")
        assert (kind, links) == ("regular file", "1") and p not in size, ln
        size[p] = n
    assert digest == remote and len(digest) == 14 and set(digest) == set(size), "order 3's own records differ"
    d = PS + "eav139-order3-20261215/"
    assert all(re.fullmatch(re.escape(d) + r"gen5d(_fluxfix)?/[a-z0-9_]+\.(npz|json)", p) for p in digest)
    return [("order3", digest[p], size[p], p[len(PS):]) for p in sorted(digest)]


def tunes139_rows():
    """The two bridged ratio files, which the coverage programs open: their digests in the job's list of its outputs, in its own log and in its record must be the same."""
    pw, path = TUNES139
    text, out = path.read_text(), []
    assert f" PW={PS}{pw}\n" in text and "\nTUNES139 rc=0 " in text and re.search(r"^end=\S+ rc=0$", text.splitlines()[-1]), "not this job's fetch, or it failed"

    def block(name):
        m = re.findall(rf"^== FILE {re.escape(name)} sha256=([0-9a-f]{{64}}) bytes=(\d+)\n(.*?)\n== END {re.escape(name)}$", text, re.M | re.S)
        assert len(m) == 1 and sha(m[0][2].encode()) == m[0][0], f"{name} is not whole in the fetch"
        return m[0][2]
    listed = dict(reversed(ln.split("  ")) for ln in block("out/out.sha256").splitlines())
    log = dict(reversed(m) for m in re.findall(r"^([0-9a-f]{64})  \./(bridged/\S+)$", text, re.M))
    size = dict(reversed(ln.split(" ")) for ln in text[text.index("\n== SIZES\n") + 11:].splitlines()[:-1])
    for t, x in sorted(json.loads(block("out/tunes139.json"))["tunes"].items()):
        rel = f"bridged/{t}.json"
        assert listed[f"prep/{rel}"] == log[rel] == x["bridged_sha256"], (t, "the job's records differ")
        out.append(("tunes139", x["bridged_sha256"], size[f"out/prep/{rel}"], f"{pw}/out/prep/{rel}"))
    assert [Path(r[3]).name for r in out] == ["genie_v3_ar23.json", "genie_v3_g18.json"]
    return out


def jan4_rows():
    """The 2D weights per event, then three generator grids at 135 MeV: each digest from one committed record, each size from a reading on NERSC."""
    rel = "evw2d-20261126/out/weights.npz"
    s = re.findall(r"^([0-9a-f]{64})  weights\.npz$", (EVW2D / "out/SHA256SUMS").read_text(), re.M)
    n = re.findall(rf"^{re.escape(PS + rel)}\|(\d+)\|", (EVW2D / "stat-post.txt").read_text(), re.M)
    assert len(s) == len(n) == 1, (rel, s, n)
    out, sums = [("jan4", s[0], n[0], rel)], S5P_SUMS.read_text()
    read = [ln.split("\t") for ln in BLOCKS5D.read_text().splitlines()]
    for name in ("genie_mec_xsec5d_full.npz", "nuwro_cv_xsec5d_full.npz", "gibuu_cv_xsec5d_fluxfix.npz"):
        s = re.findall(rf"^([0-9a-f]{{64}})  gen5d_fluxfix/{re.escape(name)}$", sums, re.M)
        rel = f"s5p-20260926/gen5d_fluxfix/{name}"
        n = {c[6] for c in read if c[3:4] == [PS + rel] and c[4] == c[5] == s[0]}
        assert len(s) == len(n) == 1, (rel, s, n)
        out.append(("jan4", s[0], n.pop(), rel))
    return out


def covcmp_rows():
    """The union histograms, then the products: one of each per member, at the tables' digests and sizes."""
    out, members = [], []
    for name, want in COVCMP_TABLES:
        raw = (COVCMP / name).read_bytes()
        assert sha(raw) == want, f"{name} is not the pinned table"
        head, *rows = [ln.split("\t") for ln in raw.decode().splitlines()]
        assert head == ["member", "sha256", "bytes", "path", "source"] and len(rows) == 4969
        assert all(r[3].startswith(PS) and r[3].count("/ensemble-union/") == (name == "COVCMP-FILES.tsv") for r in rows), name
        members.append([(r[0], r[3].replace("/ensemble-union/", "/").replace(".union.npz", ".npz"), r[4]) for r in rows])
        out += [("covcmp", r[1], r[2] or "-", r[3][len(PS):]) for r in rows]
    assert members[0] == members[1], "the two tables are not of the same members"
    assert len({r[1] for r in out}) == len({r[3] for r in out}) == len(out) and sum(r[2] == "-" for r in out) == 18
    assert all(re.fullmatch(r"[0-9a-f]{64}", s) and re.fullmatch(r"\d+|-", n) and re.fullmatch(r"[A-Za-z0-9][\w.+/-]*", p) and ".." not in p
               for _, s, n, p in out)
    return "".join("\t".join(r) + "\n" for r in out).encode()


def v2batches_rows():
    """No member may also be in batch 1: together the batches are replicas b1 to b2000, each once."""
    rows = [r for which, batch in V2B.items() for r in classes_rows(which, [batch])]
    stems = [s for name, *_ in (V2[0], *V2B.values()) for s in roster(name, "stem")]
    assert sorted(int(re.fullmatch(r"data_b(\d+)_j\d+", s)[1]) for s in stems) == list(range(1, len(stems) + 1)), "a replica is missing or twice"
    assert len({r[1] for r in rows}) == len({r[3] for r in rows}) == len(rows)
    assert all(re.fullmatch(r"[A-Za-z0-9][\w.+/-]*", p) and ".." not in p and int(n) for _, _, n, p in rows)
    return "".join("\t".join(r) + "\n" for r in rows).encode()


def files_tsv():
    rows = ms139_rows() + closure_rows() + central_rows() + pool_rows() + native_rows() + ptruth_rows() + carbon135_rows() + dnrepeat_rows() + run5a_rows() + period2d_rows() + classes_rows("v2members", V2) + v1replay_rows() + v2added_rows() + u1c_rows() + order3_rows() + periods139r_rows() + tunes139_rows() + jan4_rows()
    assert len({r[3] for r in rows}) == len(rows) == 597 + 630 + 3 + 28 + 272 + 14 + 30 + 2 + 4
    for w, s, n, p in rows:
        assert (re.fullmatch(r"[0-9a-f]{64}", s) or (w, s) == ("native", "-") and p.endswith("/nuwro.root")), p
        assert re.fullmatch(r"\d+", n) or (w, n) == ("run5a", "-") and p.endswith("/playlist_term.npz") or (w, n) == ("period2d", "-"), p
        assert re.fullmatch(r"[A-Za-z0-9][\w.+/-]*", p) and ".." not in p and len(p) < 250, p
    return "".join("\t".join(r) + "\n" for r in rows).encode()


def remote(files):
    head = (HERE / "remote_head.sh").read_bytes()
    assert head.count(b"@FILES@\n") == 1 and b"@@END" not in files
    return head.replace(b"@FILES@\n", files)


def connect(remote_sha, header, modes, script="fetch_remote.sh"):
    raw = (ENS / "cmodel139-20261222/connect_cmodel139.sh").read_bytes()
    assert sha(raw) == LAUNCHER_SHA, "cmodel139's launcher changed"
    text = raw.decode()

    def once(old, new):
        nonlocal text
        if text.count(old) != 1:
            raise SystemExit(f"edit not unique ({text.count(old)}): {old[:80]!r}")
        text = text.replace(old, new)

    text = header + text[text.index("\nset -u\n") + 1:]
    once("OUTROOT=/Users/josephbailey/ibu-chi-data/cmodel139\n", "OUTROOT=/Users/josephbailey/ibu-chi-data/copyhome\n")
    once(re.search(r"^SR_SHA=[0-9a-f]{64}\n", text, re.M).group(0), f"SR_SHA={remote_sha}\n")
    if script != "fetch_remote.sh":
        once("SR=$HERE/fetch_remote.sh\n", f"SR=$HERE/{script}\n")
    a = text.index("  fetch)  [")
    text = text[:a] + modes + text[text.index("\nesac\n", a) + len("\nesac"):]
    return text.encode()


def main():
    files = files_tsv()
    rem = remote(files)
    covcmp, batches = remote(covcmp_rows()), remote(v2batches_rows())
    tape = (HERE / "fetch_covcmptape.sh").read_bytes()
    results = (HERE / "fetch_results139.sh").read_bytes()
    events = (HERE / "fetch_events139.sh").read_bytes()
    calib = (HERE / "fetch_calib4.sh").read_bytes()
    want = {"files.tsv": files, "fetch_remote.sh": rem, "fetch_covcmp.sh": covcmp, "fetch_v2batches.sh": batches,
            "connect_copyhome.sh": connect(sha(rem), HEADER, MODES.replace("@COVCMP@", sha(covcmp)).replace("@V2BATCHES@", sha(batches))),
            "connect_covcmptape.sh": connect(sha(tape), TAPE_HEADER, TAPE_MODES, "fetch_covcmptape.sh"),
            "connect_results139.sh": connect(sha(results), RESULTS_HEADER, RESULTS_MODES, "fetch_results139.sh"),
            "connect_events139.sh": connect(sha(events), EVENTS_HEADER, EVENTS_MODES, "fetch_events139.sh"),
            "connect_calib4.sh": connect(sha(calib), CALIB_HEADER, CALIB_MODES, "fetch_calib4.sh")}
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_copyhome.py [--check]")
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
