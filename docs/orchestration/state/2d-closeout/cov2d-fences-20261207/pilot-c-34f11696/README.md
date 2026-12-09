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

The window, guard output and release records are added to this directory at END.
