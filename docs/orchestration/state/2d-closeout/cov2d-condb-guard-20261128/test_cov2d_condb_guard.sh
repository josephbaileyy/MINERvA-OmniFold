#!/bin/bash
# Stub test for cov2d_condb_guard.sh rev 11: sacct, date, id, hostname, squeue, timeout, iris, showquota and cfsquota are
# shims on PATH (REG_ARG, when set, is passed as the registry argument $2); squeue must never
# run. Every case checks the exit code AND the verdict line (exit 0 <=> last line "GUARD CLEAR"; exit 3 <=>
# "GUARD REFUSED" printed and no "GUARD CLEAR"). Usage: bash test_cov2d_condb_guard.sh   (exit 0 iff every check passes)
# GUARD may name another file (the mutation driver points it at a mutant).
here=$(cd "$(dirname "$0")" && pwd); F=${GUARD:-$here/cov2d_condb_guard.sh}
T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
mkdir "$T/bin"
cat > "$T/bin/sacct" <<'S'
#!/bin/bash
printf '%s\n' "$*" >> "$T_LOG"
# rev 11.1: a -j call answers SACCT_J_OUT / SACCT_J_RC when either is set (else the window output, as before)
case " $* " in *" -j "*) if [ -n "${SACCT_J_OUT+x}${SACCT_J_RC+x}" ]; then printf '%b' "$SACCT_J_OUT"; exit "${SACCT_J_RC:-0}"; fi ;; esac
[ -n "$SACCT_ERR" ] && printf '%b' "$SACCT_ERR" >&2
printf '%b' "$SACCT_OUT"
exit "${SACCT_RC:-0}"
S
cat > "$T/bin/squeue" <<'S'
#!/bin/bash
echo squeue >> "$T_SQ"; exit 0
S
cat > "$T/bin/date" <<'S'
#!/bin/bash
if [ "$1" = -d ]; then
  [ -n "$DATE_RC" ] && { /bin/date -v-60d +%Y-%m-%dT%H:%M:%S; exit "$DATE_RC"; }  # valid value, failing status
  [ -n "$DATE_BAD" ] && { echo "$DATE_BAD"; exit 0; }
  n=$(printf '%s\n' "$2" | sed -n 's/^\([0-9][0-9]*\) days ago$/\1/p'); [ -n "$n" ] || { echo "date stub: unparsed -d '$2'" >&2; exit 1; }
  python3 -c 'import datetime as d,sys; print((d.datetime.now()-d.timedelta(days=int(sys.argv[1]))).strftime("%Y-%m-%dT%H:%M:%S"))' "$n"
else /bin/date "$@"; fi
S
cat > "$T/bin/id" <<'S'
#!/bin/bash
[ -n "$ID_RC" ] && { echo stubuser; exit "$ID_RC"; }  # valid value, failing status
[ -n "$ID_EMPTY" ] && exit 0
echo stubuser
S
printf '#!/bin/bash\necho stubhost\n' > "$T/bin/hostname"
# Rev 11 shims: timeout drops its first argument; iris/showquota/cfsquota print *_OUT (default: real 12-08 receipts'
# formats) and exit *_RC; each logs its argv so the read-only calls can be checked.
cat > "$T/bin/timeout" <<'S'
#!/bin/bash
shift; exec "$@"
S
cat > "$T/bin/iris" <<'S'
#!/bin/bash
printf 'iris %s\n' "$*" >> "$T_RES"
printf '%b' "${IRIS_OUT-Project      Charged(user)    Allocated(user)     Charged    Allocated\n---------  ---------------  -----------------  ----------  -----------\nm3246               2640.6            10000.0     19946.9      20000.0\nm3246_g             1331.1            90000.0    161590.8     180000.0\n}"
exit "${IRIS_RC:-0}"
S
cat > "$T/bin/showquota" <<'S'
#!/bin/bash
printf 'showquota %s\n' "$*" >> "$T_RES"
printf '%b' "${SQ_OUT-+-------------+------------+-------------+----------------+------------+-------------+----------------+\n| File system | Space used | Space quota | Space used (%) | Inode used | Inode quota | Inode used (%) |\n+-------------+------------+-------------+----------------+------------+-------------+----------------+\n|        home |   20.30GiB |    40.00GiB |          50.8% |    272.88K |       1.00M |          27.3% |\n|    pscratch |   16.34TiB |    20.00TiB |          81.7% |      6.16M |      10.00M |          61.6% |\n+-------------+------------+-------------+----------------+------------+-------------+----------------+\n}"
exit "${SQ_RC:-0}"
S
cat > "$T/bin/cfsquota" <<'S'
#!/bin/bash
printf 'cfsquota %s\n' "$*" >> "$T_RES"
printf '%b' "${CQ_OUT-Project                Usage(GiB) Quota(GiB) Usage(%%)       Files  FileQuota Files(%%)\nm3246                 93183     102400         90       42155408    75000000          56\n}"
exit "${CQ_RC:-0}"
S
chmod +x "$T/bin/"*
export PATH="$T/bin:$PATH" T_LOG="$T/sacct.log" T_SQ="$T/squeue.log" T_RES="$T/res.log"
fail=0
verdict_ok() { # rc output -> 0 iff the printed verdict agrees with rc
  last=$(printf '%s\n' "$2" | tail -n 1)
  case $1 in
    0) [ "$last" = "GUARD CLEAR" ] && ! printf '%s\n' "$2" | /usr/bin/grep -q 'GUARD REFUSED' ;;
    3) printf '%s\n' "$2" | /usr/bin/grep -q '^GUARD REFUSED' && ! printf '%s\n' "$2" | /usr/bin/grep -q 'GUARD CLEAR' ;;
    *) return 1 ;;
  esac
}
# case_ name expected_exit ; inputs come from env vars set on the call line
# G may name a different guard file for one call (the pinned copy below); the default is F.
case_() {
  : > "$T_LOG"; : > "$T_RES"
  if [ -n "${REG_ARG+x}" ]; then out=$(bash "${G:-$F}" "" "$REG_ARG" 2>&1); rc=$?; else out=$(bash "${G:-$F}" 2>&1); rc=$?; fi
  if [ "$rc" = "$2" ] && verdict_ok "$rc" "$out"; then echo "ok   $1 (exit $rc)"
  else echo "FAIL $1: exit $rc, want $2 (or verdict line disagrees)"; printf '%s\n' "$out"; fail=1; fi
}
# has_ name line... : every named line must appear exactly (whole line) in the last case_'s output.
has_() {
  n=$1; shift
  for l in "$@"; do
    if printf '%s\n' "$out" | /usr/bin/grep -qxF -- "$l"; then echo "ok   $n prints '$l'"
    else echo "FAIL $n lacks line '$l'"; fail=1; fi
  done
}
# Each family the director named, by job names its lanes' scripts on main submit with (center2d has none on main;
# center2d_v2 stands in): RUNNING and PENDING refuse, COMPLETED clears.
for name in rdx_s1_1A geanttw_p2_c2pre geanttw_p3_slim oofvc_units oofvc_dump ptmc_reps ptmc_pilot precharge_c \
            ibuchi_t1 ibuchi_rb ibuchi_evl ibuchi_ana covfix_ center2d_v2 ibucovf_pilot ibucovf_G18_1 ibucovf_G18_2 \
            c2dnoise_b1 c2dnoise_repro eav139_patch; do
  SACCT_OUT="1|$name|RUNNING\n"   case_ "running_$name"   3
  SACCT_OUT="1|$name|PENDING\n"   case_ "pending_$name"   3
  SACCT_OUT="1|$name|COMPLETED\n" case_ "completed_$name" 0
done
# Variant spellings of a family refuse (no trailing "_" needed, any case).
SACCT_OUT='1|geanttw-p2|RUNNING\n'                                  case_ variant_dash         3
SACCT_OUT='1|GEANTTW_P3|RUNNING\n'                                  case_ variant_upper        3
SACCT_OUT='1|PtMc|PENDING\n'                                        case_ variant_mixed_case   3
SACCT_OUT='1|precharge|RUNNING\n'                                   case_ variant_no_suffix    3
SACCT_OUT='1|Center2D_x|RUNNING\n'                                  case_ variant_center2d     3
SACCT_OUT='1|IbuCovF_x|PENDING\n'                                   case_ variant_ibucovf      3
SACCT_OUT='1|C2DNoise_x|RUNNING\n'                                  case_ variant_c2dnoise     3
SACCT_OUT='1|EAV139|PENDING\n'                                      case_ variant_eav139       3
# Rev 9, the closed world: names that only contain a family later in the name, and other lanes' names, now refuse
# like any unended row (until rev 8b they were ignored).
SACCT_OUT='1|x_c2dnoise|RUNNING\n2|my_eav139_a|PENDING\n3|eav13_a|RUNNING\n' case_ names_containing_family 3
SACCT_OUT='1|xgeanttw_a|RUNNING\n2|my_ptmc|PENDING\n3|t3p_floor|RUNNING\n4|cov2d_a|RUNNING\n5|t2a_b|PENDING\n' case_ other_lane_names 3
has_ other_lane_names 'sacct unended: 3|t3p_floor|RUNNING' 'sacct matching rows: 5' 'sacct exempt rows: 0'
# Names no prefix list ever held (the director's cases: qpsign, fdb_a0n, rpd_flux2, a random name), the other
# survey finds, and cov2d's own probe: RUNNING and PENDING refuse, COMPLETED clears.
for name in qpsign fdb_a0n fdbias_n2c rpd_flux2 evw5d s2r_run ibub_run t3p_floor cov2dprobe zzq_9 x; do
  SACCT_OUT="1|$name|RUNNING\n"   case_ "cw_running_$name"   3
  SACCT_OUT="1|$name|PENDING\n"   case_ "cw_pending_$name"   3
  SACCT_OUT="1|$name|COMPLETED\n" case_ "cw_completed_$name" 0
done
SACCT_OUT='1|qpsign|RUNNING\n'                                     case_ cw_qpsign_line         3
has_ cw_qpsign_line 'sacct unended: 1|qpsign|RUNNING' 'sacct matching rows: 1'
SACCT_OUT='1|qpsign|COMPLETED\n2|fdb_a0n|FAILED\n3|zzq_9|TIMEOUT\n' case_ cw_unknown_all_ended 0
has_ cw_unknown_all_ended 'sacct matching rows: 3' 'sacct exempt rows: 0'
SACCT_OUT='1|qpsign|COMPLETED\n2|fdb_a0n|RUNNING\n'               case_ cw_one_unknown_live    3
SACCT_OUT='5||RUNNING\n'                                           case_ cw_empty_name_running  3
SACCT_OUT='5||COMPLETED\n'                                         case_ cw_empty_name_ended    0
# The state rule, per the director's closure review (2026-12-06), on an unknown name so only the state decides:
# every terminal state clears; every non-terminal or ambiguous state refuses, unknown ones included.
for st in COMPLETED FAILED CANCELLED 'CANCELLED by 4242' TIMEOUT OUT_OF_MEMORY NODE_FAIL PREEMPTED BOOT_FAIL DEADLINE; do
  SACCT_OUT="7|zzq_9|$st\n" case_ "cw_state_ends_${st// /_}" 0
done
for st in PENDING RUNNING REQUEUED RESIZING SUSPENDED STOPPED SIGNALING COMPLETING CONFIGURING REQUEUE_HOLD \
          REQUEUE_FED SPECIAL_EXIT REVOKED 'CANCELLED+' completed Completed NEWSTATE; do
  SACCT_OUT="7|zzq_9|$st\n" case_ "cw_state_live_${st// /_}" 3
done
# The delta read's cases (codex-school2, 2026-12-06): a live name with a space, a live heterogeneous-job id.
SACCT_OUT='5|odd name|PENDING\n'                                   case_ cw_name_with_space     3
SACCT_OUT='124+0|odd_name|RUNNING\n'                               case_ cw_het_id_live         3
SACCT_OUT='123_4|odd_name|RUNNING\n'                               case_ cw_array_id_live       3
# Other users' rows: the guard asks sacct for its own user only (-u $(id -un), checked in the argv block below), as
# rev 8b did; the stub returns rows without a user column, so every row returned counts as the user's own.
SACCT_OUT=''                                                        case_ empty                0
SACCT_OUT='1|geanttw_a|COMPLETED\n2|ptmc_b|FAILED\n3|oofvc_c|TIMEOUT\n' case_ completed_mix     0
SACCT_OUT='1|ptmc_a|CANCELLED by 12345\n'                           case_ cancelled_by         0
SACCT_OUT='1|ptmc_a|CANCELLED\n'                                    case_ cancelled_bare       0
SACCT_OUT='1|ptmc|BOOT_FAIL\n2|ptmc|DEADLINE\n3|ptmc|NODE_FAIL\n4|ptmc|OUT_OF_MEMORY\n5|ptmc|PREEMPTED\n' case_ every_terminal 0
SACCT_OUT='1|ptmc_a|COMPLETED\n\n2|geanttw_b|COMPLETED\n'           case_ blank_mid_ended      0
SACCT_OUT='123_4|ptmc_a|COMPLETED\n124+0|geanttw_b|COMPLETED\n'     case_ array_het_ids_ended  0
SACCT_OUT='1|ptmc_a|COMPLETING\n'                                   case_ completing           3
SACCT_OUT='1|ptmc_a|REQUEUED\n'                                     case_ requeued             3
SACCT_OUT='1|ptmc_a|SUSPENDED\n'                                    case_ suspended            3
SACCT_OUT='1|ptmc_a|CANCELLED+\n'                                   case_ cancelled_truncated  3
SACCT_OUT='1|ptmc_a|NEWSTATE\n'                                     case_ unknown_state        3
SACCT_OUT='1|ptmc_a|\n'                                             case_ empty_state          3
SACCT_OUT='1|ptmc_a|COMPLETED\n2|geanttw_b|RUNNING\n'               case_ completed_then_run   3
SACCT_OUT='1|ptmc_a|COMPLETED\n\n2|oofvc_b|RUNNING\n'               case_ blank_mid_running    3
SACCT_OUT='123_[1-5%2]|geanttw_a|PENDING\n'                         case_ array_pending        3
SACCT_OUT='1|ptmc_a\n'                                              case_ malformed_2_fields   3
SACCT_OUT='1|t3|x|COMPLETED\n'                                      case_ malformed_pipe_name  3
SACCT_OUT='x|t3|COMPLETED\n'                                        case_ nonnumeric_jobid     3
SACCT_RC=1                                                          case_ sacct_fails          3
SACCT_ERR='sacct: error: Problem talking to the database\n'         case_ stderr_rc0_empty     3
SACCT_ERR='sacct: error: Problem talking to the database\n' SACCT_OUT='1|ptmc_a|COMPLETED\n' case_ stderr_rc0_ended 3
SACCT_ERR='sacct: error: x|y|z\n'                                   case_ stderr_three_fields  3
SACCT_ERR='sacct: error: Too wide of a date range in query\n' SACCT_RC=1 case_ too_wide_range     3
DATE_BAD=garbage                                                    case_ date_malformed       3
DATE_RC=1                                                           case_ date_fails           3
ID_RC=1                                                             case_ id_fails             3
ID_EMPTY=1                                                          case_ id_empty             3
# The exemption (rev 3, a list since rev 4). The committed list is EMPTY at rev 9: the four IBUCOV-F GPU bulk pairs
# (62744020:ibucovf_gpu_bulk_1 62744027:ibucovf_gpu_bulk_2 62744035:ibucovf_gpu_bulk_3 62744044:ibucovf_gpu_bulk_4)
# are dropped, terminal before rev 9 installs. ibucovf_manifest with a JobID other than a pinned id refuses.
SACCT_OUT='99999|ibucovf_manifest|RUNNING\n'                        case_ manifest_unpinned_running 3
SACCT_OUT='99999|ibucovf_manifest|PENDING\n'                        case_ manifest_unpinned_pending 3
SACCT_OUT='99999|ibucovf_manifest|COMPLETED\n'                      case_ manifest_unpinned_ended   0
# An empty-JobID row with the exempt name, under the committed list, refuses (the director's 2026-11-30 review); so does an
# empty-JobID row of any family, even in a terminal state.
SACCT_OUT='|ibucovf_manifest|RUNNING\n'                             case_ manifest_empty_jobid      3
has_ manifest_empty_jobid 'sacct exempt rows: 0'
SACCT_OUT='|ptmc_a|COMPLETED\n'                                     case_ empty_jobid_ended         3
# The spent pairs refuse while live and clear when terminal: the four bulk pairs, U-A, P, smoke, gpurepro, PTMC and
# manifest.
SACCT_OUT='62744020|ibucovf_gpu_bulk_1|RUNNING\n' case_ spent_ibucovf_gpu_bulk_1_running 3
SACCT_OUT='62744020|ibucovf_gpu_bulk_1|COMPLETED\n' case_ spent_ibucovf_gpu_bulk_1_ended 0
SACCT_OUT='62744027|ibucovf_gpu_bulk_2|RUNNING\n' case_ spent_ibucovf_gpu_bulk_2_running 3
SACCT_OUT='62744027|ibucovf_gpu_bulk_2|COMPLETED\n' case_ spent_ibucovf_gpu_bulk_2_ended 0
SACCT_OUT='62744035|ibucovf_gpu_bulk_3|RUNNING\n' case_ spent_ibucovf_gpu_bulk_3_running 3
SACCT_OUT='62744035|ibucovf_gpu_bulk_3|COMPLETED\n' case_ spent_ibucovf_gpu_bulk_3_ended 0
SACCT_OUT='62744044|ibucovf_gpu_bulk_4|RUNNING\n' case_ spent_ibucovf_gpu_bulk_4_running 3
SACCT_OUT='62744044|ibucovf_gpu_bulk_4|COMPLETED\n' case_ spent_ibucovf_gpu_bulk_4_ended 0
has_ spent_ibucovf_gpu_bulk_4_ended 'sacct exempt rows: 0'
SACCT_OUT='62744020|ibucovf_gpu_bulk_1|RUNNING\n62744027|ibucovf_gpu_bulk_2|RUNNING\n62744035|ibucovf_gpu_bulk_3|RUNNING\n62744044|ibucovf_gpu_bulk_4|RUNNING\n' case_ spent_all_four_bulk_running 3
has_ spent_all_four_bulk_running 'sacct exempt rows: 0'
SACCT_OUT='62732369|eav139_u1a|RUNNING\n'                       case_ spent_ua_pair_running     3
SACCT_OUT='62732369|eav139_u1a|COMPLETED\n'                     case_ spent_ua_pair_ended       0
SACCT_OUT='62727334|eav139_b3p|RUNNING\n'                       case_ spent_p_pair_running      3
SACCT_OUT='62725464|ibucovf_gpu_smoke|RUNNING\n'                case_ spent_smoke_pair_refuses  3
SACCT_OUT='62555107|ibucovf_gpurepro|RUNNING\n'                 case_ spent_gpurepro_pair_refuses 3
SACCT_OUT='62317100|ptmc_reps|RUNNING\n'                        case_ spent_ptmc_pair_refuses   3
SACCT_OUT='62306686|ibucovf_manifest|RUNNING\n'                 case_ spent_pair_refuses        3
has_ spent_pair_refuses 'sacct exempt rows: 0'
# The pins themselves: one EXEMPT_PAIRS line, empty (rev 10.1); one EXEMPT_NAMES line, exactly the closed set
# 'ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c'.
xl=$(/usr/bin/grep -c '^EXEMPT_PAIRS=' "$F"); xv=$(sed -n "s/^EXEMPT_PAIRS='\(.*\)'$/\1/p" "$F")
if [ "$xl" = 1 ] && [ "$(/usr/bin/grep -cx "EXEMPT_PAIRS=''" "$F")" = 1 ] && [ -z "$xv" ]; then echo "ok   EXEMPT_PAIRS is one line, empty"; else echo "FAIL EXEMPT_PAIRS lines $xl value '$xv'"; fail=1; fi
nl=$(/usr/bin/grep -c '^EXEMPT_NAMES=' "$F"); nv=$(sed -n "s/^EXEMPT_NAMES='\(.*\)'$/\1/p" "$F")
if [ "$nl" = 1 ] && [ "$nv" = 'ibucovf_manifest ptmc_reps ibucovf_gpurepro ibucovf_gpu_smoke eav139_b3p eav139_u1a ibucovf_gpu_bulk_1 ibucovf_gpu_bulk_2 ibucovf_gpu_bulk_3 ibucovf_gpu_bulk_4 eav139_u1c' ]; then echo "ok   EXEMPT_NAMES is the closed set"; else echo "FAIL EXEMPT_NAMES lines $nl value '$nv'"; fail=1; fi
# Copies with other lists, made from the file under test so a mutant's logic is what runs.
pin_copy() { sed "s#^EXEMPT_PAIRS='.*'\$#EXEMPT_PAIRS='$2'#" "$F" > "$1"
  if [ "$(/usr/bin/grep -cxF "EXEMPT_PAIRS='$2'" "$1")" = 1 ]; then echo "ok   copy with '$2' made"; else echo "FAIL copy with '$2' not made"; fail=1; fi; }
# Rev 10.1: the spent U-C pair is no longer committed. Unended, 62880831|eav139_u1c refuses like any other row;
# terminal, it clears.
SACCT_OUT='62880831|eav139_u1c|PENDING\n'                       case_ uc_spent_pending         3
has_ uc_spent_pending 'sacct unended: 62880831|eav139_u1c|PENDING' 'sacct exempt rows: 0'
SACCT_OUT='62880831|eav139_u1c|RUNNING\n'                       case_ uc_spent_running         3
SACCT_OUT='62880831|eav139_u1c|COMPLETED\n'                     case_ uc_spent_completed       0
has_ uc_spent_completed 'sacct exempt rows: 0'
# Rev 10's exact-pair cases, kept on a copy that pins the pair, so the pair logic stays covered.
PU=$T/pinned_uc.sh; pin_copy "$PU" '62880831:eav139_u1c'
G=$PU SACCT_OUT='62880831|eav139_u1c|PENDING\n'                       case_ uc_pair_pending          0
has_ uc_pair_pending 'sacct exempt: 62880831|eav139_u1c|PENDING' 'sacct matching rows: 1' 'sacct exempt rows: 1'
G=$PU SACCT_OUT='62880831|eav139_u1c|RUNNING\n'                       case_ uc_pair_running          0
G=$PU SACCT_OUT='62880831|eav139_u1c|COMPLETED\n'                     case_ uc_pair_ended            0
G=$PU SACCT_OUT='62880832|eav139_u1c|PENDING\n'                       case_ uc_name_other_id         3
has_ uc_name_other_id 'sacct unended: 62880832|eav139_u1c|PENDING' 'sacct exempt rows: 0'
G=$PU SACCT_OUT='62880830|eav139_u1c|RUNNING\n'                       case_ uc_name_lower_id         3
G=$PU SACCT_OUT='628808310|eav139_u1c|RUNNING\n'                      case_ uc_name_longer_id        3
G=$PU SACCT_OUT='62880831_1|eav139_u1c|RUNNING\n'                     case_ uc_array_task_id         3
G=$PU SACCT_OUT='62880831|eav139_u1a|RUNNING\n'                       case_ uc_id_other_name         3
G=$PU SACCT_OUT='62880831|eav139_u1c_x|RUNNING\n'                     case_ uc_name_longer           3
G=$PU SACCT_OUT='62880831|EAV139_U1C|RUNNING\n'                       case_ uc_name_upper            3
G=$PU SACCT_OUT='62880831|eav139_u1c|RUNNING\n62880831|eav139_u1c|PENDING\n' case_ uc_pair_twice 3
has_ uc_pair_twice 'sacct more than one row for exempt pair 62880831:eav139_u1c'
G=$PU SACCT_OUT='62880831|eav139_u1c|PENDING\n2|lr_ens_d|RUNNING\n'   case_ uc_pair_plus_unknown     3
G=$PU SACCT_OUT='62880831|eav139_u1c|PENDING\n62880832|eav139_u1c|PENDING\n' case_ uc_pair_plus_same_name 3
G=$PU SACCT_OUT='62880831|eav139_u1c|RUNNING\n2|ptmc_a|COMPLETED\n'   case_ uc_pair_plus_ended       0
# One pair (EXEMPT_PAIRS='99999:ibucovf_manifest').
P=$T/pinned.sh; pin_copy "$P" '99999:ibucovf_manifest'
G=$P SACCT_OUT='99999|ibucovf_manifest|RUNNING\n'                   case_ exempt_running           0
has_ exempt_running 'sacct exempt: 99999|ibucovf_manifest|RUNNING' 'sacct matching rows: 1' 'sacct exempt rows: 1'
G=$P SACCT_OUT='99999|ibucovf_manifest|PENDING\n'                   case_ exempt_pending           0
G=$P SACCT_OUT='99999|ibucovf_manifest|COMPLETED\n2|ptmc_a|FAILED\n' case_ exempt_with_ended    0
has_ exempt_with_ended 'sacct matching rows: 2' 'sacct exempt rows: 1'
G=$P SACCT_OUT='1|ptmc_a|COMPLETED\n'                               case_ pinned_no_exempt_row     0
has_ pinned_no_exempt_row 'sacct exempt rows: 0'
G=$P SACCT_OUT='99998|ibucovf_manifest|RUNNING\n'                   case_ exempt_name_other_id     3
G=$P SACCT_OUT='099999|ibucovf_manifest|RUNNING\n'                  case_ exempt_leading_zero_id   3
G=$P SACCT_OUT='999990|ibucovf_manifest|RUNNING\n'                  case_ exempt_longer_id         3
G=$P SACCT_OUT='9999|ibucovf_manifest|RUNNING\n'                    case_ exempt_shorter_id        3
G=$P SACCT_OUT='99999_1|ibucovf_manifest|RUNNING\n'                 case_ exempt_array_task_id     3
G=$P SACCT_OUT='99999|ibucovf_pilot|RUNNING\n'                      case_ exempt_id_other_name     3
G=$P SACCT_OUT='99999|IBUCOVF_MANIFEST|RUNNING\n'                   case_ exempt_name_upper        3
G=$P SACCT_OUT='99999|ibucovf_manifest_x|RUNNING\n'                 case_ exempt_name_longer       3
G=$P SACCT_OUT='99999|ibucovf_manifest|RUNNING\n2|ibucovf_pilot|PENDING\n' case_ exempt_plus_ibucovf 3
G=$P SACCT_OUT='99999|ibucovf_manifest|RUNNING\n2|ptmc_reps|RUNNING\n' case_ exempt_plus_ptmc     3
G=$P SACCT_OUT='99999|ibucovf_manifest|RUNNING\n99999|ibucovf_manifest|PENDING\n' case_ exempt_twice 3
has_ exempt_twice 'sacct more than one row for exempt pair 99999:ibucovf_manifest'
G=$P SACCT_OUT='99999|ibucovf_manifest\n'                           case_ exempt_malformed_row     3
# Two pairs (rev 4; the director's case: both live at once clears). The list in both orders.
P2=$T/pinned2.sh; pin_copy "$P2" '99999:ibucovf_manifest 88888:ptmc_reps'
P3=$T/pinned3.sh; pin_copy "$P3" '88888:ptmc_reps 99999:ibucovf_manifest'
for Q in "$P2" "$P3"; do
  o=${Q##*/}; o=${o%.sh}
  G=$Q SACCT_OUT='99999|ibucovf_manifest|RUNNING\n88888|ptmc_reps|PENDING\n' case_ "${o}_both_live" 0
  has_ "${o}_both_live" 'sacct exempt: 99999|ibucovf_manifest|RUNNING' 'sacct exempt: 88888|ptmc_reps|PENDING' \
       'sacct matching rows: 2' 'sacct exempt rows: 2'
  G=$Q SACCT_OUT='88888|ptmc_reps|RUNNING\n99999|ibucovf_manifest|RUNNING\n' case_ "${o}_both_live_rows_swapped" 0
  G=$Q SACCT_OUT='88888|ptmc_reps|PENDING\n'                        case_ "${o}_ptmc_only"          0
  has_ "${o}_ptmc_only" 'sacct exempt rows: 1'
  G=$Q SACCT_OUT='99999|ptmc_reps|RUNNING\n'                        case_ "${o}_cross_id_a"         3
  G=$Q SACCT_OUT='88888|ibucovf_manifest|RUNNING\n'                 case_ "${o}_cross_id_b"         3
  G=$Q SACCT_OUT='88888|ptmc_reps|RUNNING\n88888|ptmc_reps|PENDING\n' case_ "${o}_ptmc_twice"     3
  has_ "${o}_ptmc_twice" 'sacct more than one row for exempt pair 88888:ptmc_reps'
  G=$Q SACCT_OUT='99999|ibucovf_manifest|RUNNING\n88888|ptmc_reps|RUNNING\n3|ptmc_pilot|PENDING\n' case_ "${o}_both_plus_ptmc" 3
  G=$Q SACCT_OUT='99999|ibucovf_manifest|RUNNING\n88888|ptmc_reps|RUNNING\n3|ibucovf_pilot|COMPLETED\n' case_ "${o}_both_plus_ended" 0
  G=$Q SACCT_OUT='88888|ptmc_reps_x|RUNNING\n'                      case_ "${o}_ptmc_name_longer"   3
  G=$Q SACCT_OUT='88888|PTMC_REPS|RUNNING\n'                        case_ "${o}_ptmc_name_upper"    3
  G=$Q SACCT_OUT='88888_1|ptmc_reps|RUNNING\n'                      case_ "${o}_ptmc_array_id"      3
done
# A name with digits in the closed set pins and clears (rev 7.1's [a-z0-9_] class), in a copy with another pair.
PD=$T/pinned_digits.sh; pin_copy "$PD" '77777:eav139_b3p'
G=$PD SACCT_OUT='77777|eav139_b3p|RUNNING\n'                       case_ digit_name_pair_running  0
has_ digit_name_pair_running 'sacct exempt: 77777|eav139_b3p|RUNNING' 'sacct exempt rows: 1'
G=$PD SACCT_OUT='77778|eav139_b3p|RUNNING\n'                       case_ digit_name_pair_other_id 3
# Rev 9: a pinned pair clears whatever the families label says, and the same copy refuses an unknown live name.
PB=$T/pinned_bulk.sh; pin_copy "$PB" '55555:ibucovf_gpu_bulk_2'
G=$PB SACCT_OUT='55555|ibucovf_gpu_bulk_2|RUNNING\n'              case_ cw_pair_clears          0
has_ cw_pair_clears 'sacct exempt: 55555|ibucovf_gpu_bulk_2|RUNNING' 'sacct exempt rows: 1'
G=$PB SACCT_OUT='55555|ibucovf_gpu_bulk_2|RUNNING\n2|qpsign|PENDING\n' case_ cw_pair_plus_unknown 3
G=$PB SACCT_OUT='2|qpsign|PENDING\n55555|ibucovf_gpu_bulk_2|RUNNING\n' case_ cw_unknown_before_pair 3
G=$PB SACCT_OUT='55556|ibucovf_gpu_bulk_2|RUNNING\n'              case_ cw_pair_id_mismatch     3
G=$PB SACCT_OUT='55555|ibucovf_gpu_bulk_3|RUNNING\n'              case_ cw_pair_name_mismatch   3
G=$PB SACCT_OUT='55555|ibucovf_gpu_bulk_2|RUNNING\n2|qpsign|COMPLETED\n' case_ cw_pair_plus_ended 0
# An empty list exempts nothing.
P0=$T/pinned0.sh; pin_copy "$P0" ''
G=$P0 SACCT_OUT='62306686|ibucovf_manifest|RUNNING\n'               case_ empty_list_live          3
has_ empty_list_live 'sacct exempt rows: 0'
G=$P0 SACCT_OUT='|ibucovf_manifest|RUNNING\n'                       case_ empty_list_empty_jobid   3
G=$P0 SACCT_OUT='62306686|ibucovf_manifest|COMPLETED\n'             case_ empty_list_ended         0
# A malformed list refuses before sacct runs: bad ids, bad separators, names outside the closed set (including a
# substring of one), and a repeated id or name.
for bad in abc 62306686 '62306686:' ':ibucovf_manifest' 'x1:ptmc_reps' '1x:ptmc_reps' '-1:ptmc_reps' ' 1:ptmc_reps' \
           '1:ptmc_reps ' '1:ptmc_reps  2:ibucovf_manifest' '1:ptmc_reps,2:ibucovf_manifest' '1:ptmc_reps:2' \
           '1|2:ptmc_reps' '1:ibucovf_pilot' '1:ibucovf' '1:reps' '1:PTMC_REPS' '1:ptmc_reps 1:ibucovf_manifest' \
           '1:ptmc_reps 2:ptmc_reps'; do
  B=$T/badpin.sh; pin_copy "$B" "$bad"
  G=$B SACCT_OUT='' case_ "pins_malformed_'$bad'" 3
  if [ -s "$T_LOG" ]; then echo "FAIL pins '$bad': sacct ran"; fail=1; else echo "ok   pins '$bad': sacct not run"; fi
done
# The family list itself: exactly the eleven prefixes, on one FAMILIES line.
fl=$(/usr/bin/grep -c '^FAMILIES=' "$F")
fv=$(sed -n "s/^FAMILIES='\(.*\)'$/\1/p" "$F")
if [ "$fl" = 1 ] && [ "$fv" = 'rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139' ]; then echo "ok   FAMILIES is the eleven prefixes"; else echo "FAIL FAMILIES line count $fl value '$fv'"; fail=1; fi
# sacct's argv: explicit -S at least 48 h back; -X -n -P -u <user> -E now -o JobID,JobName,State; never -s/--state.
: > "$T_LOG"; SACCT_OUT='' bash "$F" >/dev/null 2>&1
args=$(cat "$T_LOG")
st=$(printf '%s\n' "$args" | sed -n 's/.*-S \([^ ]*\).*/\1/p')
age=$(python3 -c "import datetime as d,sys; print(int((d.datetime.now()-d.datetime.fromisoformat(sys.argv[1])).total_seconds()))" "$st" 2>/dev/null)
if [ -n "$age" ] && [ "$age" -ge 172800 ]; then echo "ok   start $st is ${age}s back (>= 172800)"; else echo "FAIL start '$st' age '$age'"; fail=1; fi
if [ -n "$age" ] && [ "$age" -le 1209720 ]; then echo "ok   start $st is at most 14 days back"; else echo "FAIL start '$st' more than 14 days back"; fail=1; fi
if [ "$(/usr/bin/grep -c "date -d '14 days ago'" "$F")" = 1 ] && [ "$(/usr/bin/grep -c "date -d '" "$F")" = 1 ]; then echo "ok   script's only date -d window is '14 days ago'"; else echo "FAIL script's date -d window is not exactly '14 days ago'"; fail=1; fi
for want in '-X' '-n' '-P' '-u stubuser' '-E now' '-o JobID,JobName,State'; do
  case " $args " in *" $want "*) echo "ok   argv has $want";; *) echo "FAIL argv lacks $want"; fail=1;; esac
done
case " $args " in *" -s "*|*"--state"*) echo "FAIL argv uses -s/--state"; fail=1;; *) echo "ok   argv has no -s/--state";; esac
# Self-copy deletion: $1 is deleted only if it is under /dev/shm/ AND is the running script ([ "$1" -ef "$0" ]).
# macOS has no /dev/shm, so these cases run a copy of the guard whose single "/dev/shm/*)" pattern is rewritten to
# "$T/shm/*)"; the guard file itself keeps the literal /dev/shm/.
[ "$(/usr/bin/grep -c '/dev/shm/\*)' "$F")" = 1 ] || { echo "FAIL guard lacks exactly one /dev/shm/*) pattern"; fail=1; }
mkdir "$T/shm" "$T/notshm"
shm_copy() { sed "s#/dev/shm/\*)#$T/shm/*)#" "$F" > "$1"; }
for pair in '0|' '3|1|ptmc_x|RUNNING\n'; do
  want=${pair%%|*}; o=${pair#*|}
  c=$T/shm/guard_copy.sh; shm_copy "$c"
  out=$(SACCT_OUT="$o" bash "$c" "$c" 2>&1); rc=$?
  if [ -e "$c" ] || [ "$rc" != "$want" ] || ! verdict_ok "$rc" "$out"; then echo "FAIL self copy under shm (want exit $want, got $rc, kept=$([ -e "$c" ] && echo y || echo n))"; fail=1
  else echo "ok   self copy under shm deleted (exit $rc)"; fi
  c=$T/shm/guard_copy.sh; shm_copy "$c"; v=$T/shm/other_file; echo keep > "$v"
  out=$(SACCT_OUT="$o" bash "$c" "$v" 2>&1); rc=$?
  if [ ! -e "$v" ] || [ "$rc" != "$want" ] || ! printf '%s\n' "$out" | /usr/bin/grep -qx "self-copy not removed: $v"; then echo "FAIL other shm file (want kept + exit $want, got $rc, kept=$([ -e "$v" ] && echo y || echo n))"; fail=1
  else echo "ok   other shm file kept (exit $rc)"; fi
  rm -f "$c" "$v"
  c=$T/notshm/guard_copy.sh; shm_copy "$c"
  out=$(SACCT_OUT="$o" bash "$c" "$c" 2>&1); rc=$?
  if [ ! -e "$c" ] || [ "$rc" != "$want" ] || ! printf '%s\n' "$out" | /usr/bin/grep -qx "self-copy not removed: $c"; then echo "FAIL self outside shm (want kept + exit $want, got $rc)"; fail=1
  else echo "ok   self outside shm kept (exit $rc)"; fi
  rm -f "$c"
  c=$T/notshm/guard_copy.sh; shm_copy "$c"; dd=$T/shm/../notshm/guard_copy.sh
  out=$(SACCT_OUT="$o" bash "$c" "$dd" 2>&1); rc=$?
  if [ ! -e "$c" ] || [ "$rc" != "$want" ] || ! printf '%s\n' "$out" | /usr/bin/grep -qxF "self-copy not removed: $dd"; then echo "FAIL dotdot path (want kept + exit $want, got $rc)"; fail=1
  else echo "ok   dotdot path to self kept (exit $rc)"; fi
  rm -f "$c"
  v=$T/victim_record.txt; echo record > "$v"
  out=$(SACCT_OUT="$o" bash "$F" "$v" 2>&1); rc=$?
  if [ ! -e "$v" ] || [ "$rc" != "$want" ] || ! printf '%s\n' "$out" | /usr/bin/grep -qx "self-copy not removed: $v"; then echo "FAIL arbitrary file (want kept + exit $want, got $rc)"; fail=1
  else echo "ok   arbitrary file kept (exit $rc)"; fi
  rm -f "$v"
done
# ---- Rev 11: the registry argument (REG, $2) and the balances.
# The default shims give the 12-08 receipts' numbers: cpu min(10000-2640.6, 20000-19946.9) = 53.1; gpu
# min(90000-1331.1, 180000-161590.8) = 18409.2; pscratch 20 TiB - 16.34 TiB = 3747.8 GiB; cfs 102400-93183 = 9217.
SACCT_OUT=''                                                        case_ r11_resource_line 0
has_ r11_resource_line 'resource cpu=53.1 gpu=18409.2 pscratch_gib=3747.8 cfs_gib=9217.0 cfs_quota_gib=102400.0'
if [ "$(cat "$T_RES")" = "$(printf 'iris \nshowquota \ncfsquota m3246')" ]; then echo "ok   r11 balance calls are iris, showquota, cfsquota m3246, once each"; else echo "FAIL r11 balance calls: $(tr '\n' ';' < "$T_RES")"; fail=1; fi
# user remainder smaller than project remainder: min is taken
IRIS_OUT='m3246 9990.0 10000.0 100.0 20000.0\nm3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT='' case_ r11_iris_user_min 0
has_ r11_iris_user_min 'resource cpu=10.0 gpu=89999.0 pscratch_gib=3747.8 cfs_gib=9217.0 cfs_quota_gib=102400.0'
IRIS_RC=1 SACCT_OUT=''                                              case_ r11_iris_fails 3
SQ_RC=1 SACCT_OUT=''                                                case_ r11_showquota_fails 3
CQ_RC=1 SACCT_OUT=''                                                case_ r11_cfsquota_fails 3
IRIS_OUT='m3246 2640.6 10000.0 19946.9 20000.0\n' SACCT_OUT=''      case_ r11_iris_no_gpu_row 3
IRIS_OUT='m3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT=''          case_ r11_iris_no_cpu_row 3
IRIS_OUT='m3246 2640.6 10000.0 19946.9 20000.0\nm3246 1.0 10000.0 1.0 20000.0\nm3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT='' case_ r11_iris_cpu_twice 3
IRIS_OUT='m3246 x 10000.0 19946.9 20000.0\nm3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT='' case_ r11_iris_nonnumeric 3
IRIS_OUT='' SACCT_OUT=''                                            case_ r11_iris_empty 3
SQ_OUT='|        home |   20.30GiB |    40.00GiB |  50.8% |  6.16M |  10.00M |  61.6% |\n' SACCT_OUT=''   case_ r11_sq_no_pscratch 3
SQ_OUT='|    pscratch |   16.34TB |    20.00TiB |  81.7% |  6.16M |  10.00M |  61.6% |\n' SACCT_OUT=''     case_ r11_sq_bad_unit 3
SQ_OUT='|    pscratch |   16.34TiB |    20.00TiB |  81.7% |  6.16M |  10.00M |  61.6% |\n|    pscratch |   1.00TiB |    20.00TiB |  5.0% |  6.16M |  10.00M |  61.6% |\n' SACCT_OUT='' case_ r11_sq_pscratch_twice 3
SQ_OUT='|    pscratch |   512.00GiB |    1.00TiB |  50.0% |  6.16M |  10.00M |  61.6% |\n' SACCT_OUT=''    case_ r11_sq_gib_tib 0
has_ r11_sq_gib_tib 'resource cpu=53.1 gpu=18409.2 pscratch_gib=512.0 cfs_gib=9217.0 cfs_quota_gib=102400.0'
CQ_OUT='m3246 x 102400 90 1 2 3\n' SACCT_OUT=''                              case_ r11_cq_nonnumeric 3
CQ_OUT='m3247 1 102400 90 1 2 3\n' SACCT_OUT=''                              case_ r11_cq_other_project 3
CQ_OUT='m3246 1 102400 90 1 2 3\nm3246 2 102400 90 1 2 3\n' SACCT_OUT=''             case_ r11_cq_twice 3
# A refusal from sacct comes before the balances are read.
SACCT_OUT='1|zzq|RUNNING\n'                                         case_ r11_sacct_refuses_first 3
if [ -s "$T_RES" ]; then echo "FAIL r11 balances read after a sacct refusal"; fail=1; else echo "ok   r11 no balance read after a sacct refusal"; fi
# Registry pairs: exempt by exact pair only; the grammar and uniqueness of EXEMPT_PAIRS apply; names are open.
REG_ARG='62899491:enspilot_main 62899492:enspilot_repeat' SACCT_OUT='62899491|enspilot_main|RUNNING\n62899492|enspilot_repeat|PENDING\n' case_ r11_reg_two_live 0
has_ r11_reg_two_live 'sacct exempt: 62899491|enspilot_main|RUNNING (rows 1)' 'sacct exempt: 62899492|enspilot_repeat|PENDING (rows 1)' 'sacct exempt rows: 2' 'sacct matching rows: 2'
has_ r11_reg_two_live 'guard host=stubhost utc='"$(printf '%s\n' "$out" | sed -n 's/^guard host=stubhost utc=\([^ ]*\) .*/\1/p')"' families=rdx|geanttw|oofvc|ptmc|precharge|ibuchi|covfix|center2d|ibucovf|c2dnoise|eav139 exempt=none registry=62899491:enspilot_main 62899492:enspilot_repeat'
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|enspilot_main|RUNNING\n62899492|enspilot_repeat|PENDING\n' case_ r11_reg_one_of_two 3
has_ r11_reg_one_of_two 'sacct unended: 62899492|enspilot_repeat|PENDING' 'sacct exempt rows: 1'
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899492|enspilot_main|RUNNING\n'   case_ r11_reg_other_id 3
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|enspilot_mainx|RUNNING\n'  case_ r11_reg_other_name 3
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491_1|enspilot_main|RUNNING\n' case_ r12_reg_array_task 0   # rev 12: a task row is the pair's row
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|ENSPILOT_MAIN|RUNNING\n'   case_ r11_reg_upper 3
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|enspilot_main|RUNNING\n62899491|enspilot_main|PENDING\n' case_ r11_reg_twice 3
has_ r11_reg_twice 'sacct row twice for registry pair 62899491:enspilot_main: 62899491'
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|enspilot_main|RUNNING\n7|zzq|PENDING\n' case_ r11_reg_plus_unknown 3
REG_ARG='62899491:enspilot_main' SACCT_OUT='62899491|enspilot_main|COMPLETED\n' case_ r11_reg_ended 0
REG_ARG='' SACCT_OUT='62899491|enspilot_main|RUNNING\n'             case_ r11_reg_empty_refuses 3
REG_ARG='1:enspilot_main 2:enspilot_main' SACCT_OUT='1|enspilot_main|RUNNING\n2|enspilot_main|PENDING\n' case_ r11_reg_names_repeat 0
has_ r11_reg_names_repeat 'sacct exempt rows: 2'
REG_ARG='1:enspilot_main 1:enspilot_repeat' SACCT_OUT='1|enspilot_main|RUNNING\n' case_ r11_reg_ids_repeat 3
has_ r11_reg_ids_repeat "GUARD REFUSED: registry pairs malformed or repeat a pin: '1:enspilot_main 1:enspilot_repeat'"
REG_ARG='62899491:enspilot_main' SACCT_OUT=''                     case_ r11_reg_missing_row 3
has_ r11_reg_missing_row 'sacct no row for registry pair 62899491:enspilot_main'
REG_ARG='62899491:enspilot_main 5:other' SACCT_OUT='62899491|enspilot_main|RUNNING\n' case_ r11_reg_one_missing 3
has_ r11_reg_one_missing 'sacct no row for registry pair 5:other'
IRIS_OUT='m3246 2640.6 10000.0 19946.9\nm3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT='' case_ r11_iris_short_row 3
IRIS_OUT='m3246 2640.6 10000.0 19946.9 20000.0 7\nm3246_g 1.0 90000.0 1.0 180000.0\n' SACCT_OUT='' case_ r11_iris_long_row 3
SQ_OUT='|    pscratch |   16.34TiB |    20.00TiB |   81.7% |\n' SACCT_OUT='' case_ r11_sq_short_row 3
SQ_OUT='|    pscratch |   16.34TiB |    20.00TiB |   6.16M |  6.16M |  10.00M |  61.6% |\n' SACCT_OUT='' case_ r11_sq_pct_not_pct 3
CQ_OUT='m3246 93183 102400\n' SACCT_OUT=''                       case_ r11_cq_short_row 3
CQ_OUT='m3246 93183 102400 90 42155408 75000000 56 9\n' SACCT_OUT='' case_ r11_cq_long_row 3
for bad in '62899491:enspilot_main ' ' 62899491:enspilot_main' '62899491:enspilot_main  62899492:enspilot_repeat' \
           '62899491:Enspilot' '62899491:' ':enspilot_main' 'x1:enspilot_main' '62899491:enspilot-main' '62899491:a;b' \
           '62899491:enspilot_main 62899491:enspilot_repeat' \
           "62899491:a'b" '62899491:a$(id)'; do
  REG_ARG=$bad SACCT_OUT='62899491|enspilot_main|RUNNING\n' case_ "r11_reg_malformed[$bad]" 3
  if printf '%s\n' "$out" | /usr/bin/grep -q '^GUARD REFUSED: registry pairs malformed' && [ ! -s "$T_LOG" ]; then echo "ok   r11 malformed registry refused before sacct [$bad]"; else echo "FAIL r11 malformed registry [$bad] not refused before sacct"; fail=1; fi
done
# A registry id or name that repeats a committed pin refuses (copy with a pin, so the shared-uniqueness logic runs).
PR=$T/pinned_r11.sh; pin_copy "$PR" '99999:ibucovf_manifest'
G=$PR REG_ARG='99999:enspilot_main' SACCT_OUT=''                    case_ r11_reg_repeats_pin_id 3
has_ r11_reg_repeats_pin_id "GUARD REFUSED: registry pairs malformed or repeat a pin: '99999:enspilot_main'"   # final: the reason, not just exit 3 (a no-row refusal also gives 3)
G=$PR REG_ARG='1:ibucovf_manifest' SACCT_OUT='99999|ibucovf_manifest|RUNNING\n1|ibucovf_manifest|RUNNING\n' case_ r11_reg_shares_pin_name 0
has_ r11_reg_shares_pin_name 'sacct exempt rows: 2'
G=$PR REG_ARG='62899491:enspilot_main' SACCT_OUT='99999|ibucovf_manifest|RUNNING\n62899491|enspilot_main|PENDING\n' case_ r11_pin_and_reg 0
has_ r11_pin_and_reg 'sacct exempt rows: 2'
# A committed pin still needs its name in EXEMPT_NAMES; a registry name does not.
PX=$T/pinned_r11x.sh; pin_copy "$PX" '99999:enspilot_main'
G=$PX SACCT_OUT=''                                                  case_ r11_pin_open_name_refuses 3
# Rev 11.1 (the pilot-c smoke incident, 2026-12-09): the window listing (-S/-E) omits a job PENDING on afterany; the
# -j query over the registry ids lists it. Inputs are the incident's own ids and rows.
cnt_() { n=$(printf '%s\n' "$out" | /usr/bin/grep -c -- "$2"); if [ "$n" = "$3" ]; then echo "ok   $1 ($2 x$n)"; else echo "FAIL $1: $2 x$n, want $3"; fail=1; fi; }
R2='62927881:enspilotcs_main 62927882:enspilotcs_repeat'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' case_ r111_dependency_pending_via_j 0
has_ r111_dependency_pending_via_j 'sacct exempt: 62927882|enspilotcs_repeat|PENDING (rows 1)' 'sacct from -j: 62927882|enspilotcs_repeat|PENDING' 'sacct exempt rows: 2' 'sacct rows from the -j query only: 1'
cnt_ r111_one_exempt_row_main '^sacct exempt: 62927881|' 1; cnt_ r111_one_exempt_row_repeat '^sacct exempt: 62927882|' 1
if /usr/bin/grep -qxF -- '-X -n -P -j 62927881,62927882 -o JobID,JobName,State' "$T_LOG"; then echo "ok   r111 -j query names exactly the registry ids"; else echo "FAIL r111 -j query args"; cat "$T_LOG"; fail=1; fi
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n' case_ r111_absent_from_both 3
has_ r111_absent_from_both 'sacct no row for registry pair 62927882:enspilotcs_repeat'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='' case_ r111_absent_from_both_empty_j 3
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='62927882|enspilotcs_rep|PENDING\n' case_ r111_j_other_name 3
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='62927882|enspilotcs_repeat|PENDING\n7|zzq|PENDING\n' case_ r111_j_unregistered_live 3
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='62927882|enspilotcs_repeat\n' case_ r111_j_malformed 3
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n' SACCT_J_OUT='sacct: error\n' SACCT_J_RC=1 case_ r111_j_fails 3
has_ r111_j_fails 'GUARD REFUSED: sacct -j failed'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' case_ r111_window_row_wins 0
has_ r111_window_row_wins 'sacct exempt rows: 2' 'sacct rows from the -j query only: 0'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|COMPLETED\n' SACCT_J_OUT='62927881|enspilotcs_main|COMPLETED\n62927882|enspilotcs_repeat|COMPLETED\n' case_ r111_j_terminal 0
has_ r111_j_terminal 'sacct exempt: 62927882|enspilotcs_repeat|COMPLETED (rows 1)'
SACCT_OUT='' SACCT_J_OUT='62927882|enspilotcs_repeat|PENDING\n' case_ r111_no_registry_no_j 0
if /usr/bin/grep -q -- ' -j ' "$T_LOG"; then echo "FAIL r111 -j called without a registry"; fail=1; else echo "ok   r111 no -j call without a registry"; fi
# After the codex-school read (2026-12-09): a JobID in both listings whose rows differ refuses; a malformed or extra -j
# row refuses even when the window already supplies every pair.
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|COMPLETED\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' case_ r111_state_differs 3
has_ r111_state_differs 'sacct differs between the two queries: 62927882|enspilotcs_repeat|COMPLETED / 62927882|enspilotcs_repeat|PENDING'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n62927882|other|COMPLETED\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' case_ r111_name_differs 3
has_ r111_name_differs 'sacct differs between the two queries: 62927882|other|COMPLETED / 62927882|enspilotcs_repeat|PENDING'
REG_ARG=$R2 SACCT_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat|PENDING\n' SACCT_J_OUT='62927881|enspilotcs_main|RUNNING\n62927882|enspilotcs_repeat\n' case_ r111_j_malformed_pairs_present 3
has_ r111_j_malformed_pairs_present 'sacct malformed: 62927882|enspilotcs_repeat'
REG_ARG='62927882:enspilotcs_repeat' SACCT_OUT='' SACCT_J_OUT='62927882|enspilotcs_repeat|PENDING\n62927882|other|PENDING\n' case_ r111_j_extra_name_pair_present 3
has_ r111_j_extra_name_pair_present 'sacct unended: 62927882|other|PENDING'
# ---- Rev 12 (the director, 2026-12-11): job arrays. Fixtures are tonight's sacct -X rows (login38, 03:43:25Z).
RT='62991871:eav139_b2dg 62992537:ensarra_first_uni 62992538:ensarra_main_uni 62992540:ensarra_rep_uni'
MAIN11=; for i in 0 1 2 3 4 5 6 7 8 9 10; do MAIN11="${MAIN11}62992538_$i|ensarra_main_uni|RUNNING\n"; done
TONIGHT="62991871|eav139_b2dg|RUNNING\n62992537|ensarra_first_uni|COMPLETED\n${MAIN11}62992540_[10%11]|ensarra_rep_uni|PENDING\n"
REG_ARG=$RT SACCT_OUT=$TONIGHT case_ r12_tonight_tasks_only 0
has_ r12_tonight_tasks_only 'sacct exempt: 62991871|eav139_b2dg|RUNNING (rows 1)' 'sacct exempt: 62992537|ensarra_first_uni|COMPLETED (rows 1)' \
  'sacct exempt: 62992538|ensarra_main_uni|RUNNING (rows 11)' 'sacct exempt: 62992540|ensarra_rep_uni|PENDING (rows 1)' \
  'sacct member: 62992538_10|ensarra_main_uni|RUNNING' 'sacct member: 62992540_[10%11]|ensarra_rep_uni|PENDING' 'sacct exempt rows: 14'
# exactly ONE "exempt:" line per registry pair (the window wrapper counts them)
for p in 62991871 62992537 62992538 62992540; do
  c=$(printf '%s\n' "$out" | /usr/bin/grep -c "^sacct exempt: $p|")
  if [ "$c" = 1 ]; then echo "ok   r12 one exempt line for $p"; else echo "FAIL r12 $c exempt lines for $p"; fail=1; fi
done
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538|ensarra_main_uni|PENDING\n' case_ r12_parent_only 0
has_ r12_parent_only 'sacct exempt: 62992538|ensarra_main_uni|PENDING (rows 1)'
MIXED=; for i in 0 1 2 3 4 5 6 7 8 9; do MIXED="${MIXED}62992540_$i|ensarra_rep_uni|COMPLETED\n"; done
REG_ARG='62992540:ensarra_rep_uni' SACCT_OUT="${MIXED}62992540_[10%11]|ensarra_rep_uni|PENDING\n" case_ r12_mixed_pending_range 0
has_ r12_mixed_pending_range 'sacct exempt: 62992540|ensarra_rep_uni|PENDING (rows 11)'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538|ensarra_main_uni|RUNNING\n62992538_0|ensarra_main_uni|COMPLETED\n' case_ r12_parent_and_tasks 0
has_ r12_parent_and_tasks 'sacct exempt: 62992538|ensarra_main_uni|RUNNING (rows 2)'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|COMPLETED\n62992538_1|ensarra_main_uni|RUNNING\n' case_ r12_first_terminal_then_live 0
has_ r12_first_terminal_then_live 'sacct exempt: 62992538|ensarra_main_uni|RUNNING (rows 2)'
DONE11=; for i in 0 1 2 3 4 5 6 7 8 9 10; do DONE11="${DONE11}62992538_$i|ensarra_main_uni|COMPLETED\n"; done
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT=$DONE11 case_ r12_all_completed 0
has_ r12_all_completed 'sacct exempt: 62992538|ensarra_main_uni|COMPLETED (rows 11)'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT="62992538_0|ensarra_main_uni|COMPLETED\n62992538_1|ensarra_main_uni|FAILED\n62992538_2|ensarra_main_uni|TIMEOUT\n" case_ r12_terminal_failed 0
has_ r12_terminal_failed 'sacct exempt: 62992538|ensarra_main_uni|FAILED (rows 3)'
# anchoring: a longer id that starts with the registry id, or a junk suffix, is not the pair's row
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='629925380|ensarra_main_uni|RUNNING\n' case_ r12_prefix_id 3
has_ r12_prefix_id 'sacct unended: 629925380|ensarra_main_uni|RUNNING' 'sacct no row for registry pair 62992538:ensarra_main_uni'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n629925380_1|ensarra_main_uni|RUNNING\n' case_ r12_prefix_id_task 3
has_ r12_prefix_id_task 'sacct unended: 629925380_1|ensarra_main_uni|RUNNING'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992538_1x|ensarra_main_uni|RUNNING\n' case_ r12_suffix_junk 3
has_ r12_suffix_junk 'sacct unended: 62992538_1x|ensarra_main_uni|RUNNING'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n162992538_1|ensarra_main_uni|RUNNING\n' case_ r12_leading_digit_id 3
has_ r12_leading_digit_id 'sacct unended: 162992538_1|ensarra_main_uni|RUNNING'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992539_5|ensarra_main_uni|RUNNING\n' case_ r12_same_length_other_id 3
has_ r12_same_length_other_id 'sacct unended: 62992539_5|ensarra_main_uni|RUNNING'
# a refusing row BEFORE a registry member row still refuses (no member row resets the verdict)
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='7|zzq|PENDING\n62992538_0|ensarra_main_uni|RUNNING\n' case_ r12_unknown_then_member 3
has_ r12_unknown_then_member 'sacct unended: 7|zzq|PENDING'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992538_x1|ensarra_main_uni|RUNNING\n' case_ r12_suffix_lead_junk 3
has_ r12_suffix_lead_junk 'sacct unended: 62992538_x1|ensarra_main_uni|RUNNING'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992538+0|ensarra_main_uni|RUNNING\n' case_ r12_het_not_array 3
# name: a task row of the registry id under another name is not the pair's row
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992538_3|ensarra_main_unx|RUNNING\n' case_ r12_task_other_name 3
has_ r12_task_other_name 'sacct unended: 62992538_3|ensarra_main_unx|RUNNING'
# no row at all still refuses; a task twice refuses; committed pins keep the exact single-row match
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='' SACCT_J_OUT='' case_ r12_no_row 3
has_ r12_no_row 'sacct no row for registry pair 62992538:ensarra_main_uni'
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_1|ensarra_main_uni|RUNNING\n62992538_1|ensarra_main_uni|RUNNING\n' case_ r12_task_twice 3
has_ r12_task_twice 'sacct row twice for registry pair 62992538:ensarra_main_uni: 62992538_1'
G=$PR REG_ARG='' SACCT_OUT='99999_1|ibucovf_manifest|RUNNING\n' case_ r12_pin_task_not_matched 3
# tasks across the two queries: a -j-only task row is merged and counted for the pair
REG_ARG='62992538:ensarra_main_uni' SACCT_OUT='62992538_0|ensarra_main_uni|RUNNING\n' SACCT_J_OUT='62992538_0|ensarra_main_uni|RUNNING\n62992538_1|ensarra_main_uni|PENDING\n' case_ r12_j_task_merged 0
has_ r12_j_task_merged 'sacct exempt: 62992538|ensarra_main_uni|RUNNING (rows 2)' 'sacct from -j: 62992538_1|ensarra_main_uni|PENDING'
if [ -s "$T_SQ" ]; then echo "FAIL squeue was called"; fail=1; else echo "ok   squeue never called"; fi
[ "$fail" = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit "$fail"
