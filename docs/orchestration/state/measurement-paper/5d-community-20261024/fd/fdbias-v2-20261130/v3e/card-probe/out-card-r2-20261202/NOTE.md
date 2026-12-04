# Card probe r2: what failed, and what it left on pscratch (2026-12-02)

**By** limitation-resolver. Run on ACK-COV2D-LRCARD2-20261202T154035Z (spent), under the director's GO 3e5f3fb2, from
a clean worktree at 3e5f3fb2. The output in this directory was committed (4b396755) before anyone read it.

**Result.** ssh-rc 1 after 7 s (15:41:57Z to 15:42:04Z), with no stall and no local-wall kill. The failure line is
"CARD-PROBE FAIL: no G18_02b_00_000 tune dir under a flavour" (card-remote.sh line 91). The check at line 90 (that
`$C/G18_02b` exists, with `C=$G/$f/GENIE-Generator/config`) passed for the first flavour, and line 91 (that
`$C/G18_02b/G18_02b_00_000` exists) failed. No card was copied, and no card names, shas or sizes left NERSC.

**The sealed dir left behind (the director's ruling, 2026-12-02: leave it as it is; r3 uses a new OUT dir).**
`$SEAL/card-probe-r2` exists. This is derived from card-remote.sh's steps before line 91, not observed, since nothing
was listed. By those steps it holds:
- `cards/`, created empty in step 0;
- `raw.log`, created in step 0. Step 0 then redirects the script's stdout and stderr into it, so it holds the two
  SEAL-CANARY lines and whatever the step 1 commands printed.

There is no `list.*` file: the card listing (script line 92) runs only after line 91's check. So the dir is not empty
in the strict sense, but it holds no card, no card list and no size.

**Fence.** The paths touched were only the pre-checked set: the sealed dir, the GENIE v3_00_04a flavours on CVMFS, and
their `config/G18_02b`. cov2d was told.

**Next.** r3 is a design, not a patch. A written design (what is listed, where the names stay, what leaves NERSC, gate
(a)+(b) per V3E) and the V3E-wording question go to the director before any byte changes, then to a two-family read.
