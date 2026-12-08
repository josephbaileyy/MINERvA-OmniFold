"""Pin the removal script's sha256 in its launcher and write the two diff records, by command (never typed).

usage: python3 -B make_records.py
1. SE_SHA= in connect_ensemble_tape_removal.sh becomes the sha256 of remove_tape_login.py's bytes;
2. carryover-b7d47cb8.txt and launcher-diff-f6efe2cc.txt are a fixed header plus the diffs that test_tape_removal.py
   computes (carry_diff, launcher_diff): against connect B's stage_tape_login.py at f91d85be and the flux addendum's
   launcher at 75cd07c3.
The test checks all three. Run it after any change to the script, its table or the launcher, then re-run the tests."""
import hashlib, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_tape_removal as R

L, E = R.L, R.E
src = open(L).read()
new, n = re.subn(r"^SE_SHA=.*$", "SE_SHA=" + hashlib.sha256(open(E, "rb").read()).hexdigest(), src, flags=re.M)
assert n == 1
if new != src:
    open(L, "w").write(new)

HEAD_C = """Carryover proof: remove_tape_login.py against the merged connect B, stage_tape_login.py (sha256
b7d47cb8378147cca5b9dd2869524811dced45e0d66a0bc63de677ae4805e2aa, at f91d85be, the merge whose launcher ran the
staging). Carried byte-identical: lines 26-101 (imports, the environment block, Stop, say, end, guarded_unlink, same,
ns_check, own_dir) and run() (lines 277-300) with one change, its tag ENS-STAGE-B -> ENS-STAGE-E. Everything else
below is new: the docstring, the TABLE, TABLE_S, N_TARS, ALGOS, pair(), digest() and main(). B's rehash, place,
fetch_tar, check_members, dest and main (lines 102-276) are not carried. test_tape_removal.py recomputes this diff and
checks that every removed line of stage_tape_login.py is in its docstring (1-25), lines 102-276 or the tag (294).

"""
HEAD_L = """Launcher derivation: connect_ensemble_tape_removal.sh against the merged connect_ensemble_flux_addendum.sh (sha256
f6efe2cc892c0783733fb9b8f8661eb5ef8a761d4acd6ac0c32348ea4becfc56, at 75cd07c3, the merge of #1869). Changed: the
header; the script (SE: remove_tape_login.py) and its pin; the remote command (RCMD_E: the merged RCMD_C's env -i
form, with D's 1500 s remote timeout: no hsi is called); the snapshot name e.py; the OUT name tape-removal-run-<UTC>;
the step (e, 1800 s). Every gate (argument and GO-sha checks, launcher self-hash, the SNAPROOT private snapshot and its
checks, snapcheck, AC power, the cov2d window lock and token, the cert gate (2400 s) before the run and per step, the
pinned ssh options, caffeinate/perl/stat absolute) is unchanged; test_tape_removal.py recomputes this diff and checks
that no gate line is removed.

"""
for name, head, d in (("carryover-b7d47cb8.txt", HEAD_C, R.carry_diff()),
                      ("launcher-diff-f6efe2cc.txt", HEAD_L, R.launcher_diff())):
    open(os.path.join(HERE, name), "w").write(head + d)
print("SE_SHA", hashlib.sha256(open(E, "rb").read()).hexdigest())
print("launcher", hashlib.sha256(open(L, "rb").read()).hexdigest())
