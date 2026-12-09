# cov2d fence for ibu-chi's combined re-pilot SMOKE (pilot-c-20261209), 2026-12-09

<!-- absence-ok: this README records fence verdicts, each with its output file -->

cov2d's independent fence (the FENCE_OUT of the rev 11 window) at M `34f1169642d2256caec2bdeae45eac28e6b22088`
(#1924's merge), launcher `connect_c.sh` sha256 `a969888f8d7601a77a70437bcb31474f46d31a0e4ec03520ec3256dbc23b8389`,
mode `smoke` (PW `/pscratch/sd/j/josephrb/ensemble-pilot-c-smoke-20261209`, jobs `enspilotcs_main`, `enspilotcs_repeat`).

- `fence_pilot_c.py` is adapted from cov2d's 12-08 `fence_pilot.py`. The node code is still `pilot-20261208/`'s; the
  launcher, login, fetch, input-root check and tables are `pilot-c-20261209/`'s. It derives every NERSC path from the
  committed tables and scripts at M and holds each against the 36, the union of `cov2d_protected_paths` at M, their
  ancestors, the `.tape` blinding rule and the atime-named records.
- `fence-out-smoke-34f11696.txt`: `RESULT: CLEAR`. The smoke tables are `lr-members.json` and `smoke-members.json`.
  The two protected relocation keys in `pilot-members.json` (submit only) are not in the smoke's read set.
- `fence_pilot_c_plants.py` / `plants-smoke-34f11696.txt`: 30 planted defects, each trips its own gate; baseline CLEAR.
  (`--trial`, used only before M existed at the draft head 291c100c, removes the M-on-main gate; not used here.)

The window records (guard rev 11, installed copy):
- Smoke window `ACK-COV2D-ENSPILOTCSMOKE-20261209T194401Z` (reserve `cpu=0 gpu=1 pscratch=50 cfs=0`):
  `wrapper-pilotcsmoke-20261209T194401Z.log.txt` and its guard output `guard-pilotcsmoke-20261209T194401Z.txt`
  (GUARD CLEAR). `release-pilotcsmoke.txt`: released with `--register '62927881:enspilotcs_main
  62927882:enspilotcs_repeat'`.
- Zero-reserve status windows `ACK-COV2D-PILOTCSTATUS-20261209T195009Z` and `-20261209T200409Z`: both GUARD REFUSED,
  `no row for registry pair 62927882:enspilotcs_repeat`. The repeat job waits on afterany, so rev 11's `sacct -S -E`
  listing has no row for it. Their guard sacct rows are the status records: `62927881|enspilotcs_main|RUNNING` at
  19:50:12Z and at 20:04:14Z; a third (`-20261209T201317Z`) refused the same way, main RUNNING at 20:13:21Z. Fix: guard
  rev 11.1 (`sacct -j` over the registry ids).
- End check `ACK-COV2D-PILOTCSTATUS-20261209T205107Z`: GUARD CLEAR (`62927881|TIMEOUT`, `62927882|FAILED`, both then
  TERMINAL in the ledger), HELD, `status-launch-20261209T205107Z.log.txt` / `status-20261209T205107Z.txt`
  (cov2d_status.sh: main TIMEOUT after 00:30:23 of 00:30:00; repeat FAILED 2:0 after 28 s; nothing queued), released.
- Fetch window `ACK-COV2D-PILOTCFETCH-20261209T205402Z` (the director's FETCH GO, reserve 0): GUARD CLEAR, HELD,
  ibu-chi's one read-only `fetch smoke` connect, `release-pilotcfetch.txt`. This FENCE_OUT covers `fetch_c.sh`.
