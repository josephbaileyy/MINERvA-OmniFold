#!/usr/bin/env python3
"""Mutation run for the login's roster-keyed 139 class admission (login_verify.sh) against
tests/test_scripts_roster139.py (DIR-RULING-CLASS-ADMISSION-TO-EAV139-1220: "tests, pins, and login/guard mutants by
runner sha (ops slot)"; eav139, 2026-12-20; universes139, setA139 and setA139b2-b4,
2026-12-22).

Run:  python3 -B tests/mutants_scripts_roster139.py --rev <commit> [--check] [--baseline-only] [--only NAME ...]
      [--out results.tsv]

The harness is mutants_scripts_second_reader.py's (imported, not copied), with its fail-closed rules: ONE `git archive
<rev>` copy, each mutation applied exactly as declared, the unmutated copy passing before and after, any survivor a gap
(exit 1). The archive also holds the suite's inputs outside this package: arrays-a's run_arrays_a.py (the job_tag
literal) and the five committed arrays-a fetches of the classes' production PWs.

verify_guard.py is unchanged by the rollout (its roster139 path already admits the classes), so no guard mutant is
declared here; its own runners stand.

Not declared: dropping `TAG=${TAG,,}` (equivalent for every supported class: universes and seeds are already lower
case, and the 139 classes take their tag from the case line).
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import mutants_scripts_second_reader as base  # noqa: E402

ENS_REL = base.PKG_REL.rsplit("/", 1)[0]
base.TEST_REL = base.PKG_REL + "/tests/test_scripts_roster139.py"
base.FILES = (base.LOGIN,)
base.ARCHIVE = (base.PKG_REL, ENS_REL + "/arrays-a-20261210/run_arrays_a.py",
                ENS_REL + "/arrays-a-run-20261211/fetch-20261218T152426Z",
                ENS_REL + "/arrays-a-run-20261211/fetch-20261219T130251Z",
                ENS_REL + "/arrays-a-run-20261211/fetch-20261220T020920Z",
                ENS_REL + "/arrays-a-run-20261211/fetch-20261221T172333Z",
                ENS_REL + "/arrays-a-run-20261211/setA139-fetch-20261222T104103Z")
base.M.clear()
mut = base.mut
L = base.LOGIN

SUP = ('  SUPPORTED=" universes seeds laterals139 periods139 periods139r seeds139 universes139 setA139 '
       'setA139b2 setA139b3 setA139b4 "\n')
CASE = ('  case "$CLS" in laterals139) TAG=l39 ;; periods139) TAG=p39 ;; periods139r) TAG=p39r ;; seeds139) TAG=s39 ;; '
        'universes139) TAG=u39 ;; setA139) TAG=a39 ;; '
        'setA139b2) TAG=a39b2 ;; setA139b3) TAG=a39b3 ;; setA139b4) TAG=a39b4 ;; esac'
        '   # except the 139 classes: run_arrays_a.job_names\' job_tag\n')
THREE = "  TAG=${CLS:0:3}; TAG=${TAG,,}   # the arrays-a jobs use the same three-letter tag\n"

# the SUPPORTED list
mut("login139-laterals-unsupported", L, SUP, SUP.replace(" laterals139 ", " "))
mut("login139-periods-unsupported", L, SUP, SUP.replace(" periods139 ", " "))
mut("login139-seeds139-unsupported", L, SUP, SUP.replace(" seeds139 ", " "))
mut("login139-universes139-unsupported", L, SUP, SUP.replace(" universes139 ", " "))
mut("login139-setA139-unsupported", L, SUP, SUP.replace(" setA139 ", " "))
mut("login139-cresp139-admitted", L, SUP, SUP.replace(' "\n', ' cresp139 "\n'))
mut("login139-setA-admitted", L, SUP, SUP.replace(' "\n', ' setA "\n'))
mut("login139-membership-substring", L, '  [[ $SUPPORTED == *" $CLS "* ]] || { echo "STOP class $CLS has no',
    '  [[ $SUPPORTED == *"$CLS"* ]] || { echo "STOP class $CLS has no')
mut("login139-membership-unchecked", L, '  [[ $SUPPORTED == *" $CLS "* ]] || { echo "STOP class $CLS has no',
    '  true || { echo "STOP class $CLS has no')
# the PW name
mut("login139-pw-any-class", L, '  [[ $PWN =~ ^ensemble-arraysa-$CLS-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN',
    '  [[ $PWN =~ ^ensemble-arraysa-[a-z0-9]+-[0-9]{8}T[0-9]{6}Z$ ]] || { echo "STOP $PWN')
# the job tag
mut("login139-case-dropped", L, CASE, "")
mut("login139-case-before-three-letter", L, THREE + CASE, CASE + THREE)
mut("login139-case-on-pw", L, '  case "$CLS" in laterals139)', '  case "$PWN" in laterals139)')
mut("login139-laterals-three-letter", L, "laterals139) TAG=l39 ;;", "laterals139) TAG=lat ;;")
mut("login139-periods-three-letter", L, "periods139) TAG=p39 ;;", "periods139) TAG=per ;;")
mut("login139-seeds139-three-letter", L, "seeds139) TAG=s39 ;;", "seeds139) TAG=see ;;")
mut("login139-tags-l-p-swapped", L, "laterals139) TAG=l39 ;; periods139) TAG=p39 ;;",
    "laterals139) TAG=p39 ;; periods139) TAG=l39 ;;")
mut("login139-tags-p-s-swapped", L, "periods139) TAG=p39 ;; periods139r) TAG=p39r ;; seeds139) TAG=s39 ;;",
    "periods139) TAG=s39 ;; periods139r) TAG=p39r ;; seeds139) TAG=p39 ;;")
# the periods' rerun
mut("login139-periods139r-unsupported", L, SUP, SUP.replace(" periods139r ", " "))
mut("login139-periods139r-tag-of-the-first-run", L, "periods139r) TAG=p39r ;;", "periods139r) TAG=p39 ;;")
mut("login139-periods139-catches-the-rerun", L, "periods139) TAG=p39 ;;", "periods139*) TAG=p39 ;;")
mut("login139-case-catches-seeds", L, ";; seeds139) TAG=s39 ;;", ";; seeds*) TAG=s39 ;;")
mut("login139-universes139-three-letter", L, "universes139) TAG=u39 ;;", "universes139) TAG=uni ;;")
mut("login139-setA139-three-letter", L, "setA139) TAG=a39 ;;", "setA139) TAG=set ;;")
mut("login139-tags-u-a-swapped", L, "universes139) TAG=u39 ;; setA139) TAG=a39 ;;",
    "universes139) TAG=a39 ;; setA139) TAG=u39 ;;")
mut("login139-case-catches-universes", L, ";; universes139) TAG=u39 ;;", ";; universes*) TAG=u39 ;;")
# set A's batches
for b in "234":
    mut(f"login139-setA139b{b}-unsupported", L, SUP, SUP.replace(f" setA139b{b} ", " "))
    mut(f"login139-setA139b{b}-tag-of-b1", L, f"setA139b{b}) TAG=a39b{b} ;;", f"setA139b{b}) TAG=a39 ;;")
mut("login139-tags-b2-b3-swapped", L, "setA139b2) TAG=a39b2 ;; setA139b3) TAG=a39b3 ;;",
    "setA139b2) TAG=a39b3 ;; setA139b3) TAG=a39b2 ;;")
mut("login139-setA139b5-admitted", L, SUP, SUP.replace(' "\n', ' setA139b5 "\n'))
mut("login139-setA139-catches-batches", L, "setA139) TAG=a39 ;;", "setA139*) TAG=a39 ;;")
NR = "NAME_RE='^ensvrfy_[a-z0-9_]{1,5}$'"
mut("login139-name-three-letters-only", L, NR, NR.replace("1,5", "1,3"))
mut("login139-name-any-length", L, NR, NR.replace("{1,5}", "+"))
mut("login139-name-empty-tag", L, NR, NR.replace("1,5", "0,5"))
mut("login139-name-not-anchored", L, NR, NR.replace("^", ""))
# the job names
mut("login139-rep-as-repeat", L, "JREP=ensarra_rep_$TAG\n", "JREP=ensarra_repeat_$TAG\n")
mut("login139-main-rep-swapped", L, "JMAIN=ensarra_main_$TAG; JREP=ensarra_rep_$TAG\n",
    "JMAIN=ensarra_rep_$TAG; JREP=ensarra_main_$TAG\n")

if __name__ == "__main__":
    sys.exit(base.main())
