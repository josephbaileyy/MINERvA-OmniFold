"""Pin the addendum script's sha256 in its launcher and write the two diff records, by command (never typed).

usage: python3 -B make_records.py
1. SD_SHA= in connect_ensemble_flux_addendum.sh becomes the sha256 of stage_flux_addendum_login.py's bytes;
2. carryover-b7d47cb8.txt and launcher-diff-f491032b.txt are a fixed header plus the diffs that
   test_flux_addendum.py computes (carry_diff, launcher_diff) against the merged files at f91d85be.
The test checks all three. Run it after any change to the script or the launcher, then re-run the tests."""
import hashlib, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_flux_addendum as F

L, D = F.L, F.D
src = open(L).read()
new, n = re.subn(r"^SD_SHA=.*$", "SD_SHA=" + hashlib.sha256(open(D, "rb").read()).hexdigest(), src, flags=re.M)
assert n == 1
if new != src:
    open(L, "w").write(new)

HEAD_C = """Carryover proof: stage_flux_addendum_login.py against the merged connect B, stage_tape_login.py (sha256
b7d47cb8378147cca5b9dd2869524811dced45e0d66a0bc63de677ae4805e2aa, at f91d85be, the merge whose launcher ran the
staging). Carried byte-identical: lines 26-231 (imports, the environment block, Stop, say, end, guarded_unlink, same,
ns_check, own_dir, rehash, place, fetch_tar, check_members), lines 236-242 (TABLE_S, dest) and run() (lines 277-300)
with one change, its tag ENS-STAGE-B -> ENS-STAGE-D. Also carried byte-identical, from the merged connect C
(stage_receipt_login.py bdd3d1cc), measure() (lines 66-89), between its own markers. Everything else below is new:
the docstring, the TABLE, connect C's measure() block, and main() (with N_TAR_MEMBERS and DEST_DIR). FLUX_B64 is
dropped (this step embeds no file). test_flux_addendum.py recomputes this diff and checks that every removed line
of stage_tape_login.py is in its docstring (1-25), TABLE (232-235, with FLUX_B64), main() (243-276) or the tag (294).

"""
HEAD_L = """Launcher derivation: connect_ensemble_flux_addendum.sh against the merged connect_ensemble_stage.sh (sha256
f491032b1f079ce1cd288f0036accc5d49ba039efb08506521d364f8dc810332, at f91d85be, the launcher of
DIRECTOR-GO-20261208-ENSSTAGE-f91d85be). Changed: the header; one script (SD) and its pin instead of three; one
remote command (RCMD_D: B's, with a 1500 s remote timeout); the one snapshot name; the cert floor 2400 s (the 1800 s
wall plus margin) instead of 15600; the OUT name flux-addendum-run-<UTC>; one step (d, 1800 s). HOST_A is removed
(no dtn01 connect). Every gate (argument and GO-sha checks, launcher self-hash, the SNAPROOT private snapshot and
its checks, snapcheck, AC power, the cov2d window lock and token, the cert gate before the run and per step, the
pinned ssh options, caffeinate/perl/stat absolute) is unchanged; test_flux_addendum.py recomputes this diff and
checks that no gate line is removed.

"""
for name, head, d in (("carryover-b7d47cb8.txt", HEAD_C, F.carry_diff()),
                      ("launcher-diff-f491032b.txt", HEAD_L, F.launcher_diff())):
    open(os.path.join(HERE, name), "w").write(head + d)
print("SD_SHA", hashlib.sha256(open(D, "rb").read()).hexdigest())
print("launcher", hashlib.sha256(open(L, "rb").read()).hexdigest())
