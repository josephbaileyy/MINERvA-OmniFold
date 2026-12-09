#!/bin/bash
# The ENSEMBLE pilot's post-fetch C-RERUN for members 5-7 (saul), sent on stdin by connect_rerun.sh as
# `bash -s rerun`. The pilot jobs do not compare m5-m7's remade products with their saved results (the wrappers' run
# mode passes the reference to the code guard only); this runs each wrapper's OWN `rerun-check` (ENSEMBLE-DECLARATION.md
# §5 C-RERUN: every non-meta array bit for bit, the meta minus exactly PER_RUN, §5 (ii) path fields) on the main
# pass's product against the reference that pilot_refs.py fetched from HPSS at login. The director's ruling (a),
# 2026-12-09. C-UNION (b) is NOT here: it cannot run after the fact (ruling (b), updated).
# First, for Joseph's queue estimate (the director, 2026-12-09): `squeue --me --start`, then sacct of the two pilot
# jobs with Submit and Eligible.
# Reads: PW/main/<m5|m6|m7>/ (the remade products), PW/refs/ (the references), the deploy's wrapper clone at M.
# Writes: PW/rerun/ only (created exclusively: a second run refuses). Never CFS, HPSS or the staged root's .tape.
# Prints each rerun record as `== FILE <path> sha256=<d> bytes=<n>` + its bytes + "\n" (pilot_fetch.sh's form), and
# ends with `end=<UTC> rc=<RC>`: 0 when every check ran and passed, 3 when any query or check failed. Not under set -u.
# Containment (delta read 1, codex-school, 2026-12-09): every path it reads or writes is resolved (readlink -f) and
# must be the same path under PW's own resolution, with no .tape component and nothing under /global/cfs, so no
# symlink can redirect a read or the PW/rerun write; git runs with --no-optional-locks (no index refresh: nothing is
# written in the deploy); python runs with -X pycache_prefix at a new empty dir, so no cached bytecode is read, and
# prints the interpreter, numpy and each loaded module's file; each member's remade and saved sha256 are printed
# before its check (`rerun-input <att> remade=<d> saved=<d>`), for the readout to match against the fetch MANIFEST.
M=ac0f44df22db415faf3125430ff83e29bc424ff1
PW=/pscratch/sd/j/josephrb/ensemble-pilot-20261208
W=$PW/deploy/wrapper
PYL=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3
E=nd-unfolding/ensemble
[ "$1" = rerun ] || { echo "STOP mode must be rerun"; exit 2; }
stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ) rc=2"; exit 2; }
echo "host=$(hostname) start=$(date -u +%FT%TZ)"
RC=0
fail() { echo "RERUN-ERROR $*"; RC=3; }
PWR=$(readlink -f -- "$PW") && [ -n "$PWR" ] || stop "cannot resolve $PW"
case "$PWR/" in /global/cfs/*|*/.tape/*) stop "$PW resolves to $PWR" ;; esac
contained() {   # contained <path>: it resolves to PW's resolution + the same suffix, with no .tape and no CFS
  local r
  r=$(readlink -f -- "$1") || return 1
  [ "$r" = "$PWR${1#"$PW"}" ] || return 1
  case "$r/" in /global/cfs/*|*/.tape/*) return 1 ;; esac
}
echo "== squeue --me --start"
squeue --me --start || fail "squeue rc $?"
ids=
for k in main repeat; do
  id=$(cat "$PW/$k.jobid" 2>/dev/null)
  [[ $id =~ ^[0-9]+$ ]] || stop "no $k job id in $PW/$k.jobid"
  ids=${ids:+$ids,}$id
done
echo "== sacct $ids"
sacct -X -j "$ids" -P -o JobID,JobName,Submit,Eligible,Start,End,State,ExitCode || fail "sacct rc $?"
# the deploy: the wrapper clone clean at M, and the five files the checks import at their M digests
contained "$W" || stop "$W is not contained under $PW"
h=$(git -C "$W" --no-optional-locks rev-parse HEAD) || stop "git rev-parse"
st=$(git -C "$W" --no-optional-locks status --porcelain) || stop "git status"
echo "wrapper head=$h porcelain=[$st]"
[ "$h" = "$M" ] && [ -z "$st" ] || stop "the wrapper is not clean at M"
(cd "$W" && sha256sum -c --strict - <<'SUMS'
d410275575d25324ad5aaa2088c895213975c79205cb309b1906ee87e7756634  nd-unfolding/ensemble/ens_s5p_nullexp.py
e1fcb022246bc59722f422371a47926b8aabfbc92c2023acf7e61798e9b0b52f  nd-unfolding/ensemble/ens_s5n_pseudo.py
00f3ebd4ad88e53fbb488c4b6bb36b986a64b66d7f164f2822fe516ddd42399a  nd-unfolding/ensemble/ens_pvl_unfold.py
2cc1f3b94a2c9432da1df495ed679a1c5636af3d6cd285e205c5435f1e20483f  nd-unfolding/ensemble/ens_capture.py
136a81171f6d27b1151b11fa007aff631e44fbaaf42159cca3462d9a45fce3c3  nd-unfolding/ensemble/ensemble_common.py
SUMS
) || stop "a wrapper file is not its M digest"
[ -x "$PYL" ] || stop "no $PYL"
mkdir "$PW/rerun" || stop "cannot create $PW/rerun (exists?)"
contained "$PW/rerun" || stop "$PW/rerun is not contained"
NOPYC=$PW/rerun/.no-pycache                      # never created: no cached bytecode is read, none is written
"$PYL" -I -B -X pycache_prefix="$NOPYC" -c 'import sys, numpy; print("python", sys.version.split()[0], sys.executable, "numpy", numpy.__version__)' \
  || stop "python does not start"
# runs the wrapper file as __main__ (as `python3 FILE` does: its dir first on sys.path), then prints the file of every
# loaded module that is not part of the standard library, so the record shows which helper sources ran
LOADER='import runpy, sys
f = sys.argv[1]; sys.argv = sys.argv[1:]; sys.path.insert(0, f.rsplit("/", 1)[0])
try:
    runpy.run_path(f, run_name="__main__")
except SystemExit as e:
    code = e.code
else:
    code = 0
for n, m in sorted(sys.modules.items()):
    p = getattr(m, "__file__", None) or ""
    if n.split(".")[0] in ("ens_capture", "ensemble_common", "numpy") and "." not in n:
        print("loaded", n, p, file=sys.stderr)
sys.exit(code)'
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
# attempt, writer, product, its reference's sha256 (tables/lr-members.json reference_tape), the reference's directory
# under PW/refs (its tar member path's directory)
while read -r att w prod want sub; do
  [ -n "$att" ] || continue
  remade=$PW/main/$att; saved=$PW/refs/$sub; rec=$PW/rerun/$att.json
  case "$remade/$saved/" in *"/.tape/"*) stop "$att: a path names .tape" ;; esac
  [ -f "$remade/$prod" ] || { fail "$att: no remade $remade/$prod"; continue; }
  [ -f "$saved/$prod" ] || { fail "$att: no reference $saved/$prod"; continue; }
  for x in "$remade" "$remade/$prod" "$saved" "$saved/$prod"; do contained "$x" || stop "$att: $x is not contained under $PW"; done
  rs=$(sha256sum "$remade/$prod" | cut -d' ' -f1) && ss=$(sha256sum "$saved/$prod" | cut -d' ' -f1) \
    || { fail "$att: cannot hash the inputs"; continue; }
  echo "rerun-input $att remade=$rs saved=$ss"
  printf '%s\t%s\n' "$prod" "$want" > "$PW/rerun/$att.manifest" || { fail "$att: manifest"; continue; }
  (cd "$PW/rerun" && nice -n 19 "$PYL" -I -B -X pycache_prefix="$NOPYC" -c "$LOADER" "$W/$E/ens_$w.py" rerun-check --remade "$remade" --saved "$saved" \
      --manifest "$PW/rerun/$att.manifest" --out "$rec") > "$PW/rerun/$att.log" 2>&1
  rc=$?
  echo "$att rerun-check rc=$rc"
  [ "$rc" -eq 0 ] || fail "$att rerun-check rc $rc"
  if [ -f "$rec" ]; then
    echo "== FILE $rec sha256=$(sha256sum "$rec" | cut -d' ' -f1) bytes=$(stat -c %s "$rec")"; cat "$rec" || fail "cat $rec"; echo
  else
    fail "$att: no record"
  fi
  echo "== TAIL rerun/$att.log"; tail -n 40 "$PW/rerun/$att.log"
done <<'ROWS'
m5 s5p_nullexp cal_GENIE_2_12_10_CV_s1220000.npz 152616be4b1ccca809fed68d3622814ee0cdd562ef5691ff5d7e8c00919f23b5 pscratch/sd/j/josephrb/s5p-20260926/runs/prod/cal/GENIE_2_12_10_CV
m6 s5n_pseudo nominal_a0_s800000.npz f4f236b7a14bfb1c81e23220d3f10347804e87f51017bb041e118eeb319d4a55 pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/nominal
m7 pvl_unfold L-5D-PV_e_closure_nuwro.npz fff9030e7fd63c538b27c58f2a35417b5d28c3d2f6de2880219b181812215182 pscratch/sd/j/josephrb/pv-ladder-20261024/products
ROWS
echo "end=$(date -u +%FT%TZ) rc=$RC"
exit $RC
