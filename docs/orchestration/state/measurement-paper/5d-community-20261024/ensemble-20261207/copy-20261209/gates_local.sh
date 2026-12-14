#!/bin/bash
# Local replay (register row L06, the director 2026-12-11) of every copy-package gate that depends ONLY on committed
# files, at the commit a GO names: the login's (copy_login.sh), the job's before the builder (sbatch_ensemble_copy.sh)
# and the list builder's before it touches the PW (ensemble_copy_list.py row_of; the committed receipts). Each phase
# (list, copy, hpss) runs it at its own M before its fence; the output goes into that phase's pre-record, committed.
#   bash gates_local.sh <M, 40 hex> <class> <repo path of the class's committed verify fetch s.out>
#   bash gates_local.sh <M, 40 hex> <class> -        (a `files` row: no class verifier, so no fetch; J6-J8 are the
#                                                      pinned files' shapes instead)
# Run from any checkout of the repo (it reads only `git archive M`). One PASS/FAIL line per gate; exit 0 only when
# every gate passes, 1 on any FAIL, 2 on a usage or setup error. The live-state gates (window, squeue/sacct, quota,
# the PW mkdir, the clone, the scontrol readback, the census of the live PW) are NOT here: they run in the window.
set -u
[ "$#" -eq 3 ] || { echo "usage: gates_local.sh <M> <class> <verify fetch s.out path, or - for a files row>"; exit 2; }
SHA=$1; C=$2; VFETCH=$3; P=/pscratch/sd/j/josephrb
PY=${GATES_PY:-$HOME/miniconda3/bin/python3}
[ -x "$PY" ] || { echo "no python at $PY (set GATES_PY)"; exit 2; }
HERE=docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/copy-20261209
T=$(mktemp -d "${TMPDIR:-/tmp}/gates.XXXXXX") || exit 2
trap 'chmod -R u+w "$T"; rm -rf "${T:?}"' EXIT
git archive "$SHA" | tar -x -C "$T" || { echo "FAIL archive"; exit 1; }
cd "$T" || exit 2
bad=0; ok() { echo "PASS $*"; }; no() { echo "FAIL $*"; bad=1; }
# --- copy_login.sh (login node)
[[ $SHA =~ ^[0-9a-f]{40}$ ]] && ok "L1a M is 40 hex" || no "L1a M"
[[ $C =~ ^[a-z][a-z0-9_-]{0,40}$ ]] && ok "L1b class '$C' passes the login's class regex" || no "L1b class"
sed -n "/^cat > \"\$PW\/bound.sha256\" <<'SUMS'$/,/^SUMS$/p" "$HERE/copy_login.sh" | sed '1d;$d' > bound.sha256
[ "$(wc -l < bound.sha256)" -eq 9 ] && ok "L2a the login's bound block has 9 lines" || no "L2a bound block lines $(wc -l < bound.sha256)"
shasum -a 256 -c bound.sha256 >/dev/null 2>&1 && ok "L2b every bound blob at $SHA matches the login's block (sha256sum -c)" || no "L2b bound blobs differ"
spec=$("$PY" -I -B -S "$HERE/copy_spec.py" "$HERE/copy-specs.json" "$C" "$P") && ok "L3 copy_spec.py reads the $C row with stage root $P (rc 0)" || no "L3 copy_spec.py"
for m in list copy hpss; do
  tl=$(printf '%s\n' "$spec" | awk -F= -v k="S_tl_$m" '$1 == k {print $2}')
  [[ $tl =~ ^[0-9]{2}:[0-5][0-9]:[0-5][0-9]$ ]] && ok "L4 S_tl_$m=$tl passes the login's TL regex" || no "L4 S_tl_$m [$tl]"
done
want=$(awk -v f="$HERE/sbatch_ensemble_copy.sh" '$2 == f {print $1}' bound.sha256)
[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "$(shasum -a 256 "$HERE/sbatch_ensemble_copy.sh" | cut -d' ' -f1)" = "$want" ] \
  && ok "L5 the job script is the bound one" || no "L5 job script"
# --- sbatch_ensemble_copy.sh (the job, before the list builder)
names=$(sed -n '/^BOUND_NAMES="/,/"$/p' "$HERE/sbatch_ensemble_copy.sh" | tr -d '"\\' | sed 's/^BOUND_NAMES=//' | tr ' ' '\n' | sed "s#\$HERE#$HERE#" | grep . | LC_ALL=C sort | tr '\n' ' ')
got=$(awk 'NF == 2 && $1 ~ /^[0-9a-f]+$/ && length($1) == 64 {print $2; next} {print "MALFORMED"}' bound.sha256 | LC_ALL=C sort | tr '\n' ' ')
[ "$got" = "$names" ] && ok "J1 bound.sha256 lists exactly the job's 9 BOUND_NAMES" || no "J1 names [$got] vs [$names]"
n=0; while IFS= read -r line; do [[ $line =~ ^S_[a-z0-9_]+=[A-Za-z0-9._/:+-]*$ ]] || { no "J2 unsafe spec line [$line]"; n=1; }; done <<< "$spec"
[ "$n" = 0 ] && ok "J2 every copy_spec line passes the job's safe-assignment regex ($(printf '%s\n' "$spec" | wc -l | tr -d ' ') lines)"
ss=$(awk -v f="$HERE/copy-specs.json" '$2 == f {print $1}' bound.sha256)
[[ $ss =~ ^[0-9a-f]{64}$ ]] && [ "$ss" = "$(shasum -a 256 "$HERE/copy-specs.json" | cut -d' ' -f1)" ] \
  && ok "J3 the job's SPECS_SHA awk gives the specs' digest $ss" || no "J3 SPECS_SHA [$ss]"
# --- ensemble_copy_list.py before it touches the PW: row_of on the job's argv, and the committed receipts
eval "$(printf '%s\n' "$spec")"
export S_FILES_LIST=${S_files_list_sha256:-}
"$PY" -I -B - "$T" "$HERE" "$ss" "$P" "$C" "$VFETCH" "$S_layout" "$S_stage" "$S_root" "$S_manifest" "$S_manifest_sha256" "$S_report" \
    "$S_report_sha256" "$S_repeats" "$S_repeats_sha256" <<'PYEOF' || bad=1
import sys, os, re, hashlib
T, HERE, ss, P, C, VFETCH, lay, stage, root, man, mansha, rep, repsha, rps, rpssha = sys.argv[1:]
sys.path.insert(0, os.path.join(T, HERE)); sys.path.insert(0, os.path.join(T, "nd-unfolding/ensemble"))
os.chdir(os.path.join(T, HERE))
import ensemble_copy_list as ecl, ensemble_copy as ec
specs = os.path.realpath(os.path.join(T, HERE, "copy-specs.json"))
argv = ["--class", C, "--layout", lay, "--specs", specs, "--expect-specs-sha256", ss, "--stage-root", P,
        "--stage", stage, "--root", root, "--out", "/nonexistent/list.tsv"]
if lay == "files":                                     # the job passes no receipts for a files row
    assert VFETCH == "-" and not (man or mansha or rep or repsha or rps or rpssha), "a files row takes fetch '-'"
    a = ecl.parse(argv)
    skip, pins, recs = ecl.row_of(a, ec.protected_paths())
    assert not skip and not any(recs.values()), (skip, recs)
    print("PASS J4 the list's row_of accepts the job's files argv: specs fenced, walked, at the bound digest; no receipts (%d pins)" % len(pins))
    assert stage == root, (stage, root)
    print("PASS J5 files: --root is --stage (%s)" % stage)
    for rel, pin in pins.items():
        assert ecl.plain(stage + "/" + rel, "pin") == stage + "/" + rel and set(pin) == {"sha256", "size"}, rel
        ec.fence(stage + "/" + rel, ec.protected_paths(), rel, resolve=False)
    total = sum(p["size"] for p in pins.values())
    print("PASS J6 every pinned file is a clean path under the stage, lexically fenced: %d files, %d bytes" % (len(pins), total))
    canon = ec.list_text([("context", p, c["size"], c["sha256"]) for p, c in pins.items()])
    want = hashlib.sha256(canon.encode()).hexdigest()
    assert want == os.environ.get("S_FILES_LIST", want) and re.fullmatch("[0-9a-f]{64}", want), want
    print("PASS J7 files: the row's canonical list is %d rows at sha256 %s; the job copies no other list (the copy GO names it)" % (len(pins), want))
    sys.exit(0)
argv += ["--manifest", man, "--expect-manifest-sha256", mansha, "--report", rep, "--expect-report-sha256", repsha]
if rps:
    argv += ["--repeats", rps, "--expect-repeats-sha256", rpssha]
a = ecl.parse(argv); a.klass = ecl.resolve_class(a.klass)
skip, pins, recs = ecl.row_of(a, ec.protected_paths())
given = {"manifest": a.manifest, "manifest_sha256": a.expect_manifest_sha256, "report": a.report,
         "report_sha256": a.expect_report_sha256, "repeats": a.repeats, "repeats_sha256": a.expect_repeats_sha256}
assert recs == given, (recs, given)
print("PASS J4 the list's row_of accepts the job's argv: specs fenced, walked, at the bound digest; row = layout/stage/root/receipts (%d skips, %d pins)" % (len(skip), len(pins)))
if lay in ecl.PW_LAYOUTS:
    assert stage == root, (stage, root)
    print("PASS J5 %s: --root is --stage (%s)" % (lay, stage))
else:
    assert root.startswith(stage + "/"), (stage, root)
    print("PASS J5 %s: --root lies under --stage" % lay)
for x, y in ((rep, stage), (man, stage)) + (((rps, stage),) if rps else ()):
    assert x.startswith(y + "/") and ecl.plain(x, "r") == x
print("PASS J6 the three receipts are clean paths under the stage")
v = ecl.v
fetch = open(os.path.join(T, VFETCH)).read()
def body(name):
    m = re.search(r"^== FILE out/%s sha256=(\S+) bytes=(\d+)\n" % re.escape(name), fetch, re.M)
    raw = fetch[m.end():m.end() + int(m.group(2))].encode()
    assert hashlib.sha256(raw).hexdigest() == m.group(1)
    return raw
mraw = body("class-manifest.tsv")
assert hashlib.sha256(mraw).hexdigest() == mansha
kind = v.KIND[a.klass]
rows = v.manifest_rows(mraw, kind)
reps = []
if rps:
    rraw = body("class-repeats.tsv")
    assert hashlib.sha256(rraw).hexdigest() == rpssha
    reps = v.repeats_rows(rraw, kind, rows)
every = {r["attempt"] for r in rows.values()} | {r["attempt"] for r in reps}
rej = {x for r in rows.values() for x in r["rejected"]}
if lay in ecl.PW_LAYOUTS:
    assert all(ecl.PW_LAYOUTS[lay].fullmatch(x) for x in every | rej) and not rej
print("PASS J7 the committed receipts (fetched bytes at the row's pins) parse: %d members, %d witnesses%s" % (
    len(rows), len(reps), ", every attempt %s, 0 rejected" % ecl.PW_SHAPES[lay] if lay in ecl.PW_LAYOUTS else ""))
assert not any(p.split("/")[0] in skip for p in pins) and all(m["done"].split("/")[0] not in skip for m in rows.values())
print("PASS J8 no pin and no done marker lies under a pinned skip")
PYEOF
exit $bad
