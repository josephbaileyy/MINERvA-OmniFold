KI-128 targeted mutant run at 7702f7afb3f2c8abb380dee21ed010a9791392a7 (eav139, 2026-12-15)

Head: 7702f7af, pushed (ops ls-remote 12:37:50Z). The code is 3a11544d's: f0_gates.py 96b126dc, login_f0.sh
a4a387db, connect_f0.sh 621cd672, which the director verified before the run. 7702f7af adds only the three mutants
to mutants_f0_gates.py. The worktree was clean before and after each run.

targeted-run.txt: `mutants_f0_gates.py --only T1-tape-credited,T2-tape-given-only,T3-tape-substring`, runner rc 0,
12:36:5xZ to 12:37:29Z, nice 19, BLAS=1, ~/miniconda3 python (numpy 1.26.4).
  BASELINE rc=0; T1, T2, T3 KILLED; MUTANTS killed=3/3 survivors=-.
  An earlier attempt with short names (--only T1,T2,T3) was refused by the runner ("--only names unknown mutants",
  rc 2) and ran nothing.
census.txt (ops' light-probe GO, pid 392816, 12:38:27Z to 12:38:42Z): test_f0_gates.py -v in the live tree, then
in the runner's own copy_dir() copy with run_tests()' environment.
  LIVE and COPY: rc 0, Ran 104, skipped=0, no skip reasons, 0 power-predicate skips. CENSUS MATCH.
  The verbose logs are census-live-verbose.txt and census-copy-verbose.txt.
Ops' ruling: with copy = live, the 3/3 counts as the KI-128 receipt at 7702f7af. This 12-13 runner has no no-git
plant mode, so none is claimed. (A run from a git-archive copy crashed at git rev-parse, rc 1. Ops ruled that it is
not counted as a pass.)
Slot note: ops recorded a NOTE because the T1-T3 run started before a slot GO and before the head was pushed. The
census ran under ops' GO.
