# root_6_28 activation scan (2026-12-02)

The director asked for this scan before the IBUCOV-F activation fix landed. It looks for job scripts and builders that
call root_6_28's python with no conda activation before the call. Pilot job 62426583 died that way, at `import ROOT`.

- `scan_root628.py` is the scanner. It reads blobs with `git show` and touches no checkout.
- `scan-root628-out.txt` is its full output at origin/main `981b63923fc5ac015ddaf55e7fd14b460b507818`, made with
  `python3 -I scan_root628.py <repo> origin/main`.

The scan is lexical. A NO-HOOK row is a candidate, not a defect. Many connect drivers only define the python path,
and the job script they generate activates the environment. Some other files run python that never imports ROOT.

The live jobs were checked by hand:
- IBUCOV-F had the defect, which this change fixes;
- EAVAIL139 b1 is clean: its sbatch template activates at :17-18 and checks `command -v python3` at :29;
- PTMC activates before use.
