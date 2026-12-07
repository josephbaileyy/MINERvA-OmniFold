# W1: the HPSS tape copy of IBUCOV-F fetch-bulk's 4 tars (cov2d, 2026-12-07)

**Run.** One launch of `../cov2d_fbtars_hpss.sh` (sha256 `61e60882…`) under DIRECTOR-GO-20261207-FBTARS-W1-61e60882.
It ran from a clean detached checkout of `83399f1a` (#1789's merge), with the script re-hashed at launch. Window
`ACK-COV2D-FBTARS-W1-20261207T0359Z`: guard rev 9 CLEAR on login31 at 03:59:24Z, released at 04:07:56Z. The full
read-set fence at `83399f1a` was CLEAR. `--check-only` gave rc 0. Start 04:00:39Z, end 04:01:42Z, rc 0.

**Result** (from `run.log.txt`, committed unread before it was read):
- the bundle holds 4 members, each equal to `tars.tsv` and `SHA256SUMS`: 92,139,520 B, sha256 `68a7b68e…`;
- prep OK, with the pilot put/get/cmp/rm round trip;
- put to `.part`; hashcreate and hashverify (md5) OK;
- read-back: sha256 `68a7b68e…` and cmp equal;
- GNU `tar -tvf`: 4 members, equal to the bundle (names, sizes, order);
- `hsi mv`, then the final file is listed:
  `-rw-r-----    1 josephrb  josephrb    92139520 Dec  6 20:00 fetch-bulk-tars-20261206T235621Z.tar`, then `MV-DONE`.

**Tape path:** `/home/j/josephrb/ibucovf-fetchbulk-tars-20261206/fetch-bulk-tars-20261206T235621Z.tar`.

**Files.** The files here are the explicit list in `../README.md` ("Committing the OUT"), copied unread. `bundle.tar`
(89 MB) is not committed. The script removed `readback.tar` after the equal compare (`../cov2d_fbtars_hpss.sh:223`).
Five listed names match the repo's `.gitignore` (`*.err`, `*.log`). They are committed byte-identical as `<name>.txt`:
`prep.err.txt`, `put.err.txt`, `readback.err.txt`, `tvf.err.txt` and `run.log.txt`. `launch-stdout.txt` is the launch
shell's capture of the script's stdout. `SHA256SUMS` lists the sha256 of these 24 files. A grep of all of them against
the 36 protected paths found 0 hits.

**A failed first attempt, no connect (recorded on the director's instruction).** At 03:59:38Z the first launch shell
sent the script's stdout to `~/cov2d-data/fbtars/launch-stdout-<UTC>.txt`. That directory did not exist yet (the
script creates it), so zsh failed the redirect with "(eval):6: no such file or directory: …/cov2d-data/fbtars/
launch-stdout-20261207T035938Z.txt" and never invoked the script. At 03:59:53Z there was no OUT directory, no script or
ssh process, and the window was still held. In this window the only NERSC contact before the real launch was the
guard's own ssh. The director confirmed this by his own check at 04:00:18Z and ruled that the GO's one launch was
unused. The real launch tested its redirect first (an empty write, rc 0) and wrote to
`~/cov2d-data/fbtars-launch-stdout-20261207T040039Z.txt`.
<!-- absence-ok: a local directory's state at 03:59:38Z (the shell's own error message), not a claim that a result does not exist -->

