# DECISION 2026-12-05: EAVAIL139 binding 2 (the lateral v2 dumps, A4) is bound

**Signed** by the director, 2026-12-05. Joseph may veto it at any time.

**Builds on:** DECISION-20261130c, which makes this the director's; and EAVAIL139-V1 binding 1.

## What is bound

`EAVAIL139-BINDING-2.md`, as merged by PR #1740. **M = `65b2ce6f3f347526053bb308a5b0aa804c83cf6f`**. The director
re-hashed these files at M from git objects (sha256 prefixes), under `state/v2-20261130/eavail139/binding2/`:
- the binding text `EAVAIL139-BINDING-2.md` `7c74fc65`;
- the driver `eavail139_b2_job.py` `2241a8be`, and the C-EXACT tool `eavail139_cexact.py` `4fa708ad`;
- `eavail139_b2.sbatch.template` `6318132a`;
- `eavail139_b2_connect.template.sh` `6f914dde`, and the filled pilot connect `eavail139_b2_connect_pilot.sh`
  `fe3d75b6`;
- `fill_connect_b2.py` `86108417`, `make_config_b2.py` `a495f8f6`;
- `protected-list.txt` `8573f1f7`;
- the 10 configs: 1 pilot (BeamAngleX_1) and 9 prod. Their bytes are checked by `fill_connect_b2.py check`, which
  regenerates them with `make_config_b2.py` and compares bytes (the M18 design change).

## Evidence, and the director's ruling on it

- **Reads.** Four rounds by codex-school2 and Grok.
  - Round 1 found 6 BLOCKERs and 13 MAJORs (codex) and 1 BLOCKER and 3 MAJORs (Grok), all fixed.
  - Grok's closure check of G1 and G2 found both CLOSED.
  - codex's round-2 closure found 17 items OPEN and 5 new MAJORs, all fixed in r2.2.
  - Round 4, the last, found 1 BLOCKER (the fetch after a STOP when driver logs were absent) and 1 MAJOR (the PAR
    wall), both fixed.
- **The director's closure review** of the non-test diff, `f731d47c..ec63cf72`, found it CLEAN. Under the stop rule
  it stands in for a fifth round.
- **Residuals the director accepted:**
  - B5: growth beyond the 0.01 TiB pad;
  - M15: the conda environment, with versions checked against the pilot's;
  - B3: native-library and data opens, covered by cov2d's fence and atime snapshot;
  - M12: the unlink race inside our own namespace;
  - B4: the synthetic pilot files;
  - B6/M7: a same-size rewrite;
  - M13: the window between reap and launch;
  - a second fence stranding the job root, which the operator removes by literal path with the director's OK;
  - the test-only items.
- **Gates added on 12-05:**
  - the CPU-balance gate, `timeout 120 iris` in the submit's own session, which refuses if held > (Allocated −
    Charged) − 20;
  - EAV139_EXEMPT_JOBS, which refuses on a newline, tab or CR;
  - a required EAV139_DIRECTOR_GO;
  - the power gate and caffeinate;
  - showquota fixtures taken from a recorded row.
- **Receipts:** CI rc 0, 46 steps, at ec63cf72, and FILL-CHECK and REGEN OK after the main merge.

## Order

The pilot and prod are eav139 jobs. Under cov2d's guard they run after IBUCOV-F's bulk submit and guard rev 7,
alongside or after P and U-A as cov2d schedules them. Each needs:
- the director's GO naming its connect sha;
- a fresh cov2d fence of its full read set;
- a single-use ack;
- AC;
- an ON block with no OFF gap before its fetch.

Prod requires the pilot's committed fetch. The 2.18 node-h cap covers pilot and prod together.

Binding authorizes nothing by itself.

## Disclosure rule

cov2d's condition 3 applies.
