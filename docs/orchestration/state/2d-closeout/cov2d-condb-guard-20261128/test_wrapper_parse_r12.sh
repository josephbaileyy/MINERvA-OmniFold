#!/bin/bash
# Rev 12 wrapper-side check: the guard's output for tonight's rows, read by the window wrapper's OWN pair-count and
# terminal-collection lines (extracted verbatim from cov2d-window-guard.sh, TERM_RE .. the ENDED loop), must give:
# every registry pair exactly one exempt line, and ENDED = exactly the all-terminal pairs. Stubs come from the guard's
# own test file (its setup block, up to and including its export PATH line). exit 0 iff every check passes.
here=$(cd "$(dirname "$0")" && pwd)
F=$here/cov2d_condb_guard.sh
SETUP=$(awk '{print} /^export PATH=/{exit}' "$here/test_cov2d_condb_guard.sh")
EXC=$(awk '/^TERM_RE=/{f=1} f{print} /^done <<< "\$OUTTXT"$/{if(f) exit}' "$here/cov2d-window-guard.sh")
[ -n "$EXC" ] && [ "$(printf '%s\n' "$EXC" | wc -l | tr -d ' ')" = 10 ] || { echo "FAIL wrapper excerpt not found (10 lines)"; exit 1; }
eval "$SETUP"
fail=0
run() { # name REG SACCT_OUT expected_ENDED
  OUTTXT=$(SACCT_OUT=$3 bash "$F" "" "$2" 2>&1)
  res=$(REG=$2 OUTTXT=$OUTTXT bash -c "$EXC"'
echo "ENDED=[$ENDED]"' 2>&1); rc=$?
  if [ $rc = 0 ] && [ "$res" = "ENDED=[$4]" ]; then echo "ok   $1 ($res)"; else echo "FAIL $1: rc $rc, got '$res', want ENDED=[$4]"; fail=1; fi
}
RT='62991871:eav139_b2dg 62992537:ensarra_first_uni 62992538:ensarra_main_uni 62992540:ensarra_rep_uni'
M=; D=; for i in 0 1 2 3 4 5 6 7 8 9 10; do M="${M}62992538_$i|ensarra_main_uni|RUNNING\n"; D="${D}62992538_$i|ensarra_main_uni|COMPLETED\n"; done
run tonight "$RT" "62991871|eav139_b2dg|RUNNING\n62992537|ensarra_first_uni|COMPLETED\n${M}62992540_[10%11]|ensarra_rep_uni|PENDING\n" " 62992537:ensarra_first_uni "
run main_done_rep_pending "$RT" "62991871|eav139_b2dg|COMPLETED\n62992537|ensarra_first_uni|COMPLETED\n${D}62992540_[0-10%11]|ensarra_rep_uni|PENDING\n" " 62991871:eav139_b2dg 62992537:ensarra_first_uni 62992538:ensarra_main_uni "
R9=; for i in 0 1 2 3 4 5 6 7 8 9; do R9="${R9}62992540_$i|ensarra_rep_uni|COMPLETED\n"; done
run rep_one_left "$RT" "62991871|eav139_b2dg|COMPLETED\n62992537|ensarra_first_uni|COMPLETED\n${D}${R9}62992540_10|ensarra_rep_uni|RUNNING\n" " 62991871:eav139_b2dg 62992537:ensarra_first_uni 62992538:ensarra_main_uni "
run all_done "$RT" "62991871|eav139_b2dg|COMPLETED\n62992537|ensarra_first_uni|COMPLETED\n${D}${R9}62992540_10|ensarra_rep_uni|FAILED\n" " 62991871:eav139_b2dg 62992537:ensarra_first_uni 62992538:ensarra_main_uni 62992540:ensarra_rep_uni "
[ "$fail" = 0 ] && echo "ALL PASS" || echo "SOME FAILED"
exit "$fail"
