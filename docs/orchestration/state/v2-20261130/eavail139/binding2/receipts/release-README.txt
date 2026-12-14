EAVAIL139 binding 2, the RELEASE job (job 63009841, eav139_b2rl): the receipts and what they hold.

- release-submit-20261211T095844Z/: the submit connect's OUT, committed unread. call.txt holds the curl check,
  call-start, the launcher's stdout and its rc (0).
- release-checkonly-20261211T095831Z/: the curl check, and --check-only with the real cov2d token (rc 0, no
  connect made). Also fill-check-at-M.txt: fill_connect_b2.py check release in the launch worktree at M (REGEN OK,
  FILL-CHECK OK).

The launcher's own sha256 (the director, 2026-12-11; the connect does not record it in OUT, so it is recorded here):
  eavail139_b2_connect_release.sh  sha256 9ee288fc4afc4aa41b6a07feb42ea9973bbe930c858389419b3a893747945b68
  - measured on the launch worktree's file (~/wt-eav139-relgo, HEAD = M, clean), the file that was run;
  - equal to the blob at M bd53e32ba3f2936c1d22d1b1588bac7df3a3fe2d and at the reviewed head e122073a;
  - equal to the sha named in the director's GO DIR-GO-EAV139-B2-RELEASE-20261211 and in cov2d's fence (FENCE_OUT 1338f3ce).
  The launch worktree's copy was last modified 2026-12-11T01:58:15Z (stat), before the connect at 09:58:44Z.
  The next revision of the eav139 connect template prints this line itself, together with "submitted job <id> <name>"
  in call.txt (the director's and cov2d's notes).

The release ruling rests on the FETCHED report alone (the director): digests reproduced, the ratio tool's rc and
extremes, and step 9's check, quoted verbatim. Ratio exit 3 = STOP = no release.
