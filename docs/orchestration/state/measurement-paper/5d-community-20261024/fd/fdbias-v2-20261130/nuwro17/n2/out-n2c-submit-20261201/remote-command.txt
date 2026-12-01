# FDBIAS N2c (the LAST attempt; N2b's submit with N2c's names; the dbconfig is already in place from N2b and is
# accepted only as exactly the pinned file), connect 1 of 2 (SUBMIT): fed to `bash -s` by connect-n2c-submit.sh. N2 again
# after N2's OTHER-FAIL (UPS: "has no v17_01 version"), with the director's N2b rulings of 2026-12-01 (option 2a). It
# refuses, submitting nothing, unless every gate holds. It writes only $NS/products/.upsfiles/dbconfig (once, a pinned
# copy of CVMFS's) and $NS/run-n2c/ (the job script and Slurm's output), and submits one job, fdbias_n2c, to the debug
# QOS. The job script is embedded below; its sha256 must equal JOB_PIN BEFORE anything is written, and the file
# written must hash to JOB_PIN again before sbatch.
#   gates, in order: the embedded job's pin; N1's namespace exists; $NS/run-n2c does not; squeue succeeds and shows no
#   fdbias_ job; sacct succeeds, returns at least one row of any name since 2026-11-30, and every fdbias_ row has 4
#   fields with integer ElapsedRaw and NNodes; the cap over ALL fdbias_ jobs (N2's included): node-s already charged
#   (ended jobs, ElapsedRaw x NNodes) plus this job's reserved 1800 (1 node x 30 min) must not exceed 2160;
#   then the UPS database file and the resolver gate (below); then run-n2c/ and sbatch.
# The UPS database file: N2-diag (out-n2diag-20261201) found no .upsfiles under $NS/products. The tarball's version
#   file gives a relative PROD_DIR (nuwro/v17_01) that only a dbconfig's PROD_DIR_PREFIX = ${UPS_THIS_DB} anchors.
#   The precedent is the PG lane's private product, whose .upsfiles holds only a read-only dbconfig
#   (3d-unfolding/genie/README-pg.md:32-33; pg_replay.sh:220 checks it against a pinned sha256). CVMFS's dbconfig must
#   equal DBC_PIN (taken by make_n2b.py from the diag's listing). If $NS/products/.upsfiles is absent, it is created
#   holding a copy (noclobber), chmod 444. If it exists, it must be a plain directory holding exactly one regular file,
#   dbconfig. Either way the copy must equal DBC_PIN and not be writable. Nothing here deletes or overwrites a file.
#   Accepted residuals (Grok read 1): a symlink swapped in between mkdir and the copy on the owner's own scratch is not
#   defended; a copy that fails half-way leaves .upsfiles behind and every retry refuses until it is removed by hand.
# The resolver gate (the director's reuse rule; N2's harness stubbed UPS): UPS's own read-only `ups list -aK+ nuwro
#   -z $NS/products`, the command and binary of the diag's probe. ups exits 0 even when it prints ERROR (the diag shows
#   it), so its rc decides nothing. It passes only if exactly one line starts with WANT and no line contains ERROR.
#   Otherwise the declared outcome is RESOLVER-REFUSED: the listing printed verbatim, nothing submitted, exit 7, and
#   N2c ends there (the dbconfig copy stays, as declared).
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
L=/cvmfs/larsoft.opensciencegrid.org/products
if [ -n "${FDBIAS_N2_TEST_ROOT:-}" ]; then        # the local harness only
  NS=$FDBIAS_N2_TEST_ROOT/ns; L=$FDBIAS_N2_TEST_ROOT/cvmfs
fi
RUN=$NS/run-n2c
JOB_PIN=6d2e3cdcdc5807fd7662b200ccbaed3b0a4442bff4371788bea6d53d7c0988e6
DBC_PIN=accaf71bb0ae10ddd1df30c2b3af8099312e0f5e59ab66d1f42cbab1f00b2950
UPSBIN=$L/ups/v6_0_8/Linux64bit+2.6-2.12/bin/ups
WANT='"nuwro" "v17_01" "Linux64bit+2.6-2.12" "e10:prof"'
stop() { echo "STOP $1"; echo "utc-end $(date -u +%FT%TZ)"; exit "${2:-9}"; }
echo "utc $(date -u +%FT%TZ)"; echo "node $(hostname)"
JOB=""; IFS= read -r -d '' JOB <<'N2_JOB_EOF'
#!/bin/bash
#SBATCH -A m3246
#SBATCH -q debug
#SBATCH -C cpu
#SBATCH -N 1
#SBATCH -t 00:30:00
#SBATCH -J fdbias_n2c
#SBATCH --no-requeue
#SBATCH --export=NONE
# FDBIAS V3-early, NuWro 17.01 N2c (the LAST attempt under the director's cap; N2b plus a pinned libpcre.so.0 and a
# job-private $RUN/compat holding only liblzma.so.0; N2's text follows otherwise unchanged): a RUNNABILITY test only, the first
# execution of the downloaded binary. 100 events with a fixed seed after the build's 50,000 flux-driven test events.
# Nothing here is a physics result, and nothing from N2 enters V3-early's comparison.
#
# Declared outcomes (outcome.txt; the job's exit code; the next step is the director's):
#   PASS            exit 0  rc 0 and 100 events in treeout      -> the V3-early config design
#   PREFLIGHT-FAIL  exit 3  the in-job library pre-flight fails -> the binary does not run; the director rules (N2b?)
#   PROF-SEGFAULT   exit 4  rc 139; or rc != 0 with "segmentation violation|fault" in the log (ROOT's handler prints
#                           it and may exit 1 or hang until the timeout) -> N3, an e10:debug probe (separate tarball)
#   TIMEOUT         exit 5  rc 124 (or 137 after >= 1440 s) with no segmentation text -> reported; no retry
#   OTHER-FAIL      exit 6  anything else, including a gate, a signal, or an exit before an outcome is declared
#                           -> STOP; reported verbatim; no retry
# Writes only under $RUN. Reads N1's namespace, the flux file, /cvmfs, $HOME/.genie_compatlibs (never written).
set -u
export LC_ALL=C
NS=/pscratch/sd/j/josephrb/fdbias-nuwro17-20261130
FLUX=/pscratch/sd/j/josephrb/MINERvA-OmniFold/3d-unfolding/genie/flux_mefhc_numu_nuwro.root
SHIM=$HOME/.genie_compatlibs
UPS=/cvmfs/larsoft.opensciencegrid.org/products
CLZMA=/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3/usr/lib64/liblzma.so.0.0.0
if [ -n "${FDBIAS_N2_TEST_ROOT:-}" ]; then        # the local harness only
  NS=$FDBIAS_N2_TEST_ROOT/ns; FLUX=$FDBIAS_N2_TEST_ROOT/flux/flux_mefhc_numu_nuwro.root
  SHIM=$FDBIAS_N2_TEST_ROOT/home/.genie_compatlibs; UPS=$FDBIAS_N2_TEST_ROOT/cvmfs
  CLZMA=$FDBIAS_N2_TEST_ROOT/container/usr/lib64/liblzma.so.0.0.0
fi
RUN=$NS/run-n2c
TB_PIN=9e56611524b6e4a253b32ce5e0b4e870fb82ea24d27564b9d9ad375f6e166eb8
FLUX_PIN=1d016921fcaec190aa70f90199059761dd769bb70252534f69d603d054535e4f
SHIM_PINS="libpcre.so.0=0cb6c08afd6bfe03747eb4c42aae6c1e043fe2c11f686a287ce859d4db8ddba9 libcrypto.so.10=e2d490bd55499035af622d53386ea8a45601f4d62747a495a2e657df6ca73c1b libssl.so.10=09014658ec1cf8732017a140682980df6c1b864000d03785d0190b9c159e36b8 libxxhash.so.0=69468b357fe1f45c70c0efe003828e11b9a130cb74307fc542e2068199d32900"
LZMA_PIN=5add1705a6dee3968794d80ca821849176480b38823f5f58eacf74dce1187151
COMPAT=$RUN/compat
WHITE='^(libpcreposix\.so\.0(\.0\.0)?|libpcre\.so\.0(\.0\.1)?|libssl\.so\.10|libcrypto\.so\.10)$'
SYSLIBS="/lib64 /usr/lib64"; [ -n "${FDBIAS_N2_TEST_ROOT:-}" ] && SYSLIBS="$FDBIAS_N2_TEST_ROOT/lib64 $FDBIAS_N2_TEST_ROOT/usr/lib64"
ulimit -c 0
export ROOT_HIST=0

DONE=""
done_with() {  # done_with <OUTCOME> <exit> <message>: the only writer of outcome.txt
  DONE=1; echo "$1" > "$RUN/outcome.txt"; echo "OUTCOME $1: $3"; date -u +%FT%TZ > "$RUN/end_utc.txt"; exit "$2"
}
if ! { [ -d "$RUN" ] && [ ! -e "$RUN/started" ]; }; then
  # a second start: refuse without touching the first run's outcome; leave a trace if run/ exists
  [ -d "$RUN" ] && echo "$(date -u +%FT%TZ) job ${SLURM_JOB_ID:-none} refused: run/ already started" >> "$RUN/refused.txt"
  echo "OUTCOME OTHER-FAIL: $RUN absent or already used (outcome.txt left as it was)"; exit 6
fi
date -u +%FT%TZ > "$RUN/started"; cp "$RUN/started" "$RUN/start_utc.txt"
# from here every exit declares an outcome: an exit or a signal before one is declared becomes OTHER-FAIL, exit 6
on_exit() { local rc=$?; [ -n "$DONE" ] && return; DONE=1; echo OTHER-FAIL > "$RUN/outcome.txt"
  echo "OUTCOME OTHER-FAIL: the job exited (rc $rc) before an outcome was declared"; date -u +%FT%TZ > "$RUN/end_utc.txt"; exit 6; }
on_signal() { trap '' TERM INT; [ -n "$DONE" ] && exit 6; done_with OTHER-FAIL 6 "terminated by a signal (the Slurm wall or scancel)"; }
traps() { trap on_exit EXIT; trap on_signal TERM INT; }
traps
echo "node $(hostname) job ${SLURM_JOB_ID:-none}" | tee "$RUN/node.txt"

# 1. gates: the tarball and the flux file against their pins; the shim present
got=$(sha256sum "$NS/dl/nuwro17.tar.bz2" 2>/dev/null | cut -d' ' -f1)
echo "tarball sha256 ${got:-none} (pin $TB_PIN)" | tee "$RUN/gates.txt"
[ "$got" = "$TB_PIN" ] || done_with OTHER-FAIL 6 "the tarball is not its pin"
got=$(sha256sum "$FLUX" 2>/dev/null | cut -d' ' -f1)
echo "flux sha256 ${got:-none} (pin $FLUX_PIN)" | tee -a "$RUN/gates.txt"
[ "$got" = "$FLUX_PIN" ] || done_with OTHER-FAIL 6 "the flux file is not its pin"
[ -d "$SHIM" ] || done_with OTHER-FAIL 6 "the compat shim $SHIM is absent (this job never creates it)"

# 2. the environment, as 3d-unfolding/genie/setup_nuwro.sh:18-21, 31, 36-38 does, with v17_01's flavour and qualifier
#    (the director's option (a)). setup_nuwro.sh:32-34 (mkdir and the libxxhash link) WRITE into $HOME and are omitted.
#    UPS's scripts are sourced with nounset off (they are not written for set -u); errexit is cleared after them.
unset ROOTSYS PYTHONPATH PYTHONHOME
export LD_LIBRARY_PATH=""
export PATH=/usr/bin:/bin
[ -n "${FDBIAS_N2_TEST_BIN:-}" ] && export PATH="$FDBIAS_N2_TEST_BIN:$PATH"   # the local harness only (--export=NONE keeps it off NERSC)
export GENIE_COMPAT=$SHIM
set +u
source "$UPS/setup" 2>> "$RUN/ups.err"
export PRODUCTS="$NS/products${PRODUCTS:+:$PRODUCTS}"
setup -H Linux64bit+2.6-2.12 nuwro v17_01 -q e10:prof 2>> "$RUN/ups.err"; s=$?
set +e; set -u; traps        # the traps again, in case UPS's scripts replaced them
export LD_LIBRARY_PATH="${GENIE_COMPAT}${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
{ echo "ups setup rc $s"; echo "PRODUCTS=$PRODUCTS"; echo "NUWRO_FQ_DIR=${NUWRO_FQ_DIR:-}"; echo "ROOTSYS=${ROOTSYS:-}";
  echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"; } | tee "$RUN/env.txt"
[ "$s" = 0 ] && [ -n "${NUWRO_FQ_DIR:-}" ] && [ -f "$NUWRO_FQ_DIR/bin/nuwro" ] || done_with OTHER-FAIL 6 "UPS setup of nuwro v17_01 failed"
# 2c. N2c: the job-private compat dir (the director's ruling): exactly one symlink, liblzma.so.0, to the SL6 container's
#     liblzma (NEEDed by UPS's 2.6-2.12 libCore.so; in no system dir; N2c-diag), its target pinned, the dir appended
#     LAST. mkdir (not -p) refuses a dir that already exists. Nothing is written outside $RUN.
got=$(sha256sum "$CLZMA" 2>/dev/null | cut -d' ' -f1)
echo "container liblzma sha256 ${got:-none} (pin $LZMA_PIN)" | tee -a "$RUN/gates.txt"
[ -n "$got" ] && [ "$got" = "$LZMA_PIN" ] || done_with OTHER-FAIL 6 "the container liblzma is not its pin"
mkdir "$COMPAT" && ln -s "$CLZMA" "$COMPAT/liblzma.so.0" || done_with OTHER-FAIL 6 "could not make $COMPAT"
[ "$(ls -A "$COMPAT")" = liblzma.so.0 ] || done_with OTHER-FAIL 6 "$COMPAT does not hold exactly liblzma.so.0"
export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$COMPAT"
echo "LD_LIBRARY_PATH (with compat, last)=$LD_LIBRARY_PATH" | tee -a "$RUN/env.txt"

# 3. the home: NuWro derives its data dir from its own location (README.md:118-123, gotcha ii). The 21.09 build used a
#    symlink home (setup_nuwro.sh:43-46). Here the binary is COPIED into $RUN/home/bin, so <bin>/../data is
#    $RUN/home/data whether NuWro reads argv[0] or /proc/self/exe; the dictionary files beside it are symlinked.
#    17.01's data dir is nuwro/data (probe-c/out-nuwro-20261130/v17_01/members.txt lists .../e10-prof/nuwro/data/).
DATA=$NUWRO_FQ_DIR/nuwro/data
[ -d "$DATA" ] || done_with OTHER-FAIL 6 "no data dir $DATA"
mkdir -p "$RUN/home/bin" && cp "$NUWRO_FQ_DIR/bin/nuwro" "$RUN/home/bin/nuwro" && chmod u+x "$RUN/home/bin/nuwro" \
  && ln -s "$DATA" "$RUN/home/data" || done_with OTHER-FAIL 6 "could not make the home in $RUN/home"
for f in event1.so event1dict_rdict.pcm; do
  [ -e "$NUWRO_FQ_DIR/bin/$f" ] && { ln -s "$NUWRO_FQ_DIR/bin/$f" "$RUN/home/bin/$f" || done_with OTHER-FAIL 6 "could not link $f"; }
done
a=$(sha256sum "$NUWRO_FQ_DIR/bin/nuwro" 2>/dev/null | cut -d' ' -f1); b=$(sha256sum "$RUN/home/bin/nuwro" 2>/dev/null | cut -d' ' -f1)
echo "binary sha256 ${a:-none} (UPS) ${b:-none} (copy)" | tee -a "$RUN/gates.txt"
[ -n "$a" ] && [ "$a" = "$b" ] || done_with OTHER-FAIL 6 "the copied binary differs from UPS's"
BIN=$RUN/home/bin/nuwro

# 4. the pre-flight on the copy (N1c's rules, against the LD_LIBRARY_PATH UPS produced), failing closed on: an empty or
#    relative LD_LIBRARY_PATH entry (ld.so reads it as the cwd); a Darwin or debug flavour directory; a readelf failure;
#    a MISSING name; a shim name off the whitelist, or without a pin, or not its pin (3d-unfolding/genie/pg_pins.json);
#    a non-ELF or non-x86-64 file; an RPATH/RUNPATH entry it cannot expand (anything but absolute or $ORIGIN); and any
#    closure name that ALSO exists, as a different file, in an RPATH/RUNPATH directory of any closure object (so the
#    loader could pick another copy; conservative). ld.so.cache is not consulted: a name it alone would supply is MISSING.
#    The binary does not run.
DIRS=$(printf '%s\n' "$LD_LIBRARY_PATH" | tr ':' '\n'; for d in $SYSLIBS; do echo "$d"; done)
dyn_of() { timeout 60 readelf -d "$1" 2>/dev/null; }     # its status is the caller's to check
real_of() { readlink -f "$1" 2>/dev/null || echo "$1"; }
{
  echo "== search order (LD_LIBRARY_PATH as UPS produced it, then the system defaults)"; printf '%s\n' "$DIRS"
  bad=""; n=0; found=""; rpd=""
  case ":$LD_LIBRARY_PATH:" in *::*) echo "EMPTY-LD-ENTRY in LD_LIBRARY_PATH"; bad="$bad (EMPTY-LD-ENTRY)";; esac
  while read -r d; do
    case "$d" in /*) ;; *) echo "RELATIVE-LD-ENTRY '$d'"; bad="$bad (RELATIVE-LD-ENTRY)";; esac
    case "$d" in *Darwin*|*-debug*|*-dbg*) echo "FOREIGN-FLAVOUR $d"; bad="$bad (FOREIGN-FLAVOUR)";; esac
  done <<< "$(printf '%s\n' "$LD_LIBRARY_PATH" | tr ':' '\n' | grep -v '^$')"
  scan() {  # scan <object> <label>: prints its NEEDED names; records its RPATH/RUNPATH dirs; returns 1 on a readelf failure
    local o=$1 dy org r
    dy=$(dyn_of "$o") || return 1
    org=$(dirname "$(real_of "$o")"); [ "$o" = "$BIN" ] && org=$(dirname "$o")
    for r in $(printf '%s\n' "$dy" | sed -nE 's/.*\((RPATH|RUNPATH)\).*\[(.*)\].*/\2/p' | grep -E '^:|::|:$|^$' | head -n 1 | sed 's/.*/EMPTYFIELD/'); do
      echo "RPATH-UNHANDLED an empty field (ld.so reads it as the cwd) in $2" >&2; echo "!RPATH-UNHANDLED"
    done
    for r in $(printf '%s\n' "$dy" | sed -nE 's/.*\((RPATH|RUNPATH)\).*\[(.*)\].*/\2/p' | tr ':' ' '); do
      r=${r//\$\{ORIGIN\}/$org}; r=${r//\$ORIGIN/$org}
      case "$r" in /*) ;; *) echo "RPATH-UNHANDLED '$r' in $2" >&2; echo "!RPATH-UNHANDLED"; continue;; esac
      case "$r" in *'$'*) echo "RPATH-UNHANDLED '$r' in $2" >&2; echo "!RPATH-UNHANDLED"; continue;; esac
      echo "RPATH/RUNPATH $r (from $2)" >&2; echo "@$r"
    done
    printf '%s\n' "$dy" | sed -nE 's/.*\(NEEDED\).*\[(.*)\].*/\1/p'
  }
  queue=""
  if out=$(scan "$BIN" nuwro 2>>"$RUN/preflight.rpath"); then
    for x in $out; do case "$x" in @*) rpd="$rpd ${x#@}";; !*) bad="$bad nuwro(${x#!})";; *) queue="$queue $x|nuwro";; esac; done
  else echo "READELF-FAIL nuwro"; bad="$bad nuwro(READELF-FAIL)"; fi
  seen=" "
  while [ -n "$queue" ]; do
    next=""
    for item in $queue; do
      lib=${item%%|*}; par=${item#*|}
      case "$seen" in *" $lib "*) continue;; esac
      seen="$seen$lib "; n=$((n + 1)); hit=""; hd=""
      while read -r d; do [ -n "$d" ] && [ -e "$d/$lib" ] && { hit="$d/$lib"; hd=$d; break; }; done <<< "$DIRS"
      if [ -z "$hit" ]; then echo "MISSING $lib <- $par"; bad="$bad $lib(MISSING)"; continue; fi
      if [ "$hd" = "$SHIM" ]; then
        if ! printf '%s' "$lib" | grep -qE "$WHITE"; then echo "OUT-OF-POLICY $lib <- $par -> $hit"; bad="$bad $lib(OUT-OF-POLICY)"; continue; fi
        pin=""; for p in $SHIM_PINS; do [ "${p%%=*}" = "$lib" ] && pin=${p#*=}; done
        sh=$(sha256sum "$hit" 2>/dev/null | cut -d' ' -f1)
        echo "  SHIM $lib readlink $(readlink "$hit" 2>&1 | head -n 1) sha256 ${sh:-none} pin ${pin:-none}"
        [ -n "$pin" ] || { echo "SHIM-UNPINNED $lib <- $par -> $hit"; bad="$bad $lib(SHIM-UNPINNED)"; continue; }
        [ "$sh" = "$pin" ] || { echo "SHIM-PIN $lib <- $par -> $hit"; bad="$bad $lib(SHIM-PIN)"; continue; }
      fi
      if [ "$hd" = "$COMPAT" ]; then   # N2c: compat may supply exactly liblzma.so.0, at its pin
        [ "$lib" = liblzma.so.0 ] || { echo "OUT-OF-POLICY $lib <- $par -> $hit (compat holds only liblzma.so.0)"; bad="$bad $lib(OUT-OF-POLICY)"; continue; }
        sh=$(sha256sum "$hit" 2>/dev/null | cut -d' ' -f1)
        echo "  COMPAT $lib readlink $(readlink "$hit" 2>&1 | head -n 1) sha256 ${sh:-none} pin $LZMA_PIN"
        [ "$sh" = "$LZMA_PIN" ] || { echo "COMPAT-PIN $lib <- $par -> $hit"; bad="$bad $lib(COMPAT-PIN)"; continue; }
      fi
      k=$(timeout 60 file -L "$hit" 2>&1 | head -n 1)
      printf '%s' "$k" | grep -q 'ELF 64-bit LSB' || { echo "NON-ELF $lib <- $par -> $hit : $k"; bad="$bad $lib(NON-ELF)"; continue; }
      printf '%s' "$k" | grep -q 'x86-64' || { echo "WRONG-ARCH $lib <- $par -> $hit : $k"; bad="$bad $lib(WRONG-ARCH)"; continue; }
      echo "FOUND $lib <- $par -> $hit"; found="$found $lib|$hit"
      if out=$(scan "$hit" "$lib" 2>>"$RUN/preflight.rpath"); then
        for x in $out; do case "$x" in @*) rpd="$rpd ${x#@}";; !*) bad="$bad $lib(${x#!})";; *) next="$next $x|$lib";; esac; done
      else echo "READELF-FAIL $lib -> $hit"; bad="$bad $lib(READELF-FAIL)"; fi
    done
    queue=$next
  done
  [ -f "$RUN/preflight.rpath" ] && cat "$RUN/preflight.rpath"
  for d in $rpd; do
    for f in $found; do
      lib=${f%%|*}; hit=${f#*|}
      if [ -e "$d/$lib" ] && [ "$(real_of "$d/$lib")" != "$(real_of "$hit")" ]; then
        echo "RPATH-SHADOW $lib: $d/$lib differs from the pre-flight's $hit"; bad="$bad $lib(RPATH-SHADOW)"
      fi
    done
  done
  echo "closure names $n"
  if [ "$n" -eq 0 ]; then echo "PREFLIGHT FAIL (empty closure)"; elif [ -n "$bad" ]; then echo "PREFLIGHT FAIL:$bad"; else echo "PREFLIGHT PASS ($n names)"; fi
} > "$RUN/preflight.txt" 2>&1
tail -n 2 "$RUN/preflight.txt"
grep -q '^PREFLIGHT PASS' "$RUN/preflight.txt" || done_with PREFLIGHT-FAIL 3 "$(tail -n 1 "$RUN/preflight.txt")"

# 5. the run card: 3d-unfolding/genie/run_nuwro.sh:24-40 with N = 100 and a fixed seed; the flux file and histogram as
#    setup_nuwro.sh sets them (NUWRO_FLUX, NUWRO_FLUX_HIST=flux_numu).
cat > "$RUN/params.txt" <<EOF
random_seed = 1
number_of_events = 100
number_of_test_events = 50000
beam_particle = 14
beam_type = 5
beam_inputroot = $FLUX
beam_inputroot_flux = flux_numu
target_type = 0
nucleus_p = 6
nucleus_n = 6
dyn_qel_cc = 1
dyn_res_cc = 1
dyn_dis_cc = 1
dyn_coh_cc = 1
dyn_mec_cc = 1
EOF

# 6. the run (the first execution of the binary), bounded (TERM at 1440 s, KILL 30 s later: 1470 s of the 1800 s wall), in $RUN
cd "$RUN" || done_with OTHER-FAIL 6 "cd $RUN"
t0=$(date +%s)
timeout -k 30 1440 "$BIN" -i params.txt -o nuwro_n2.root > nuwro.log 2>&1; rc=$?
wall=$(( $(date +%s) - t0 ))
segv=$(grep -c -i -E 'segmentation (violation|fault)' nuwro.log 2>/dev/null)
case "$segv" in ''|*[!0-9]*) done_with OTHER-FAIL 6 "nuwro rc $rc; nuwro.log could not be read";; esac
echo "nuwro rc $rc wall_s $wall segmentation_lines $segv" | tee "$RUN/rc.txt"
tail -n 80 nuwro.log > "$RUN/nuwro.log.tail"       # the channel summary NuWro prints: runnability only, not physics
if [ "$rc" = 0 ]; then
  ent=$(timeout 120 root -l -b -q -e 'TFile f("nuwro_n2.root"); TTree* t=(TTree*)f.Get("treeout"); printf("ENTRIES %lld\n", t ? t->GetEntries() : -1LL);' 2>/dev/null | sed -n 's/^ENTRIES //p')
  echo "treeout entries ${ent:-none}" | tee -a "$RUN/rc.txt"
  [ "$segv" = 0 ] || echo "NOTE rc 0 but $segv segmentation line(s) in the log: reported to the director" | tee -a "$RUN/rc.txt"
  [ "${ent:-}" = 100 ] && done_with PASS 0 "rc 0 and 100 events"
  done_with OTHER-FAIL 6 "rc 0 but treeout entries '${ent:-none}', not 100"
fi
[ "$rc" = 139 ] && done_with PROF-SEGFAULT 4 "nuwro died by SIGSEGV (rc 139)"
[ "$segv" != 0 ] && done_with PROF-SEGFAULT 4 "rc $rc with $segv segmentation line(s) in the log"
if [ "$rc" = 124 ] || { [ "$rc" = 137 ] && [ "$wall" -ge 1440 ]; }; then done_with TIMEOUT 5 "nuwro exceeded 1440 s (rc $rc)"; fi
done_with OTHER-FAIL 6 "nuwro rc $rc after $wall s"
N2_JOB_EOF
got=$(printf '%s' "$JOB" | sha256sum | cut -d' ' -f1)
echo "embedded job script sha256 ${got:-none} (pin $JOB_PIN)"
[ -n "$got" ] && [ "$got" = "$JOB_PIN" ] || stop "the embedded job script is not its pin" 4
[ -d "$NS/products" ] || stop "N1's namespace is absent: $NS"
[ ! -L "$NS" ] && [ ! -L "$NS/products" ] || stop "$NS or $NS/products is a symlink (the writes below must land in N1's own directory)"
[ ! -e "$RUN" ] || stop "$RUN exists (N2c is single-use)"
act=$(squeue -h -u "$USER" -o '%j %T' 2>&1) || stop "squeue failed: $act"
busy=$(printf '%s\n' "$act" | awk '$1 ~ /^fdbias_/')
[ -z "$busy" ] || stop "an fdbias_ job is pending or running: $busy"
rows=$(sacct -X -n -P -u "$USER" -S 2026-11-30 -o JobName,State,ElapsedRaw,NNodes 2>&1) || stop "sacct failed: $rows"
all=$(printf '%s\n' "$rows" | grep -c '[^[:space:]]')
[ "$all" -ge 1 ] || stop "sacct returned no rows at all since 2026-11-30 (not answering?)"
malformed=$(printf '%s\n' "$rows" | awk -F'|' '$1 ~ /^fdbias_/ && (NF != 4 || $3 !~ /^[0-9]+$/ || $4 !~ /^[0-9]+$/)')
[ -z "$malformed" ] || stop "a malformed fdbias_ sacct row: $malformed"
chs=$(printf '%s\n' "$rows" | awk -F'|' '$1 ~ /^fdbias_/ && $2 !~ /^(PENDING|RUNNING|REQUEUED|SUSPENDED)/ {s += $3 * $4} END {printf "%d", s}') \
  || stop "the charge sum failed"
printf '%s' "$chs" | grep -qE '^[0-9]+$' || stop "the charge sum is not an integer: '$chs'"
echo "sacct rows since 2026-11-30: $all; fdbias_ charged so far $chs node-s; this job reserves 1800 node-s (0.5 node-h); STOP line 2160 node-s (0.6 node-h)"
[ $((chs + 1800)) -le 2160 ] || stop "the cap: $chs + 1800 > 2160 node-s"

U=$NS/products/.upsfiles
got=$(sha256sum "$L/.upsfiles/dbconfig" 2>/dev/null | cut -d' ' -f1)
echo "CVMFS dbconfig sha256 ${got:-none} (pin $DBC_PIN)"
[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "CVMFS's dbconfig is not its pin"
if [ -e "$U" ] || [ -L "$U" ]; then
  [ -d "$U" ] && [ ! -L "$U" ] || stop "$U exists and is not a plain directory"
  have=$(ls -A "$U" 2>&1)
  [ "$have" = dbconfig ] || stop "$U does not hold exactly one entry, dbconfig: $(printf '%s' "$have" | tr '\n' ' ')"
  [ -f "$U/dbconfig" ] && [ ! -L "$U/dbconfig" ] || stop "$U/dbconfig is not a regular file"
  echo "dbconfig already present in $U"
else
  mkdir "$U" || stop "mkdir $U"
  ( set -C; cat "$L/.upsfiles/dbconfig" > "$U/dbconfig" ) || stop "could not write $U/dbconfig"
  chmod 444 "$U/dbconfig" || stop "chmod 444 $U/dbconfig"
  echo "dbconfig copied into $U"
fi
got=$(sha256sum "$U/dbconfig" 2>/dev/null | cut -d' ' -f1)
echo "products dbconfig sha256 ${got:-none} (pin $DBC_PIN) mode $(stat -c %a "$U/dbconfig" 2>/dev/null)"
[ -n "$got" ] && [ "$got" = "$DBC_PIN" ] || stop "$U/dbconfig is not its pin"
[ ! -w "$U/dbconfig" ] || stop "$U/dbconfig is writable"

[ -x "$UPSBIN" ] || stop "no ups binary $UPSBIN"
lst=$(timeout 60 env PRODUCTS="$NS/products" UPS_DIR="$(dirname "$(dirname "$UPSBIN")")" "$UPSBIN" list -aK+ nuwro -z "$NS/products" 2>&1); urc=$?
echo "== resolver: ups list -aK+ nuwro -z $NS/products (rc $urc, which decides nothing)"
printf '%s\n' "$lst"
echo "== end resolver listing"
hit=$(printf '%s\n' "$lst" | awk -v w="$WANT" 'index($0, w) == 1' | wc -l | tr -d ' ')
err=$(printf '%s\n' "$lst" | grep -c 'ERROR')
if [ "$hit" != 1 ] || [ "$err" != 0 ]; then
  echo "OUTCOME RESOLVER-REFUSED: $hit line(s) starting $WANT, $err line(s) with ERROR; nothing submitted; N2c ends here"
  echo "utc-end $(date -u +%FT%TZ)"; exit 7
fi
echo "resolver gate passed: 1 line starting $WANT, no ERROR"

mkdir "$RUN" || stop "mkdir $RUN"
printf '%s' "$JOB" > "$RUN/n2c-job.sh" || stop "could not write $RUN/n2c-job.sh" 4
got=$(sha256sum "$RUN/n2c-job.sh" | cut -d' ' -f1)
echo "job script sha256 ${got:-none} (pin $JOB_PIN)"
[ "$got" = "$JOB_PIN" ] || stop "the job script written is not its pin" 4
out=$(sbatch --parsable -o "$RUN/slurm-%j.out" -e "$RUN/slurm-%j.out" "$RUN/n2c-job.sh" 2>&1); s=$?
echo "sbatch rc $s: $out"
[ "$s" = 0 ] || stop "sbatch failed" 4
echo "SUBMITTED fdbias_n2c job $out"
echo "utc-end $(date -u +%FT%TZ)"
