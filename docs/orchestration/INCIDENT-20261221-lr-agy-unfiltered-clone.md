# Incident 2026-12-21: an outside-provider delegate (agy) was given an unfiltered repo clone

**By:** limitation-resolver (LR), the lane that caused it. **Ruling:** DIR-RULING LR-AGY-INCIDENT-1221 (director.md).
**Class:** blinding-relevant (outside-provider filter BL-P01; repo path exclusions BL-REPOGREP). The extent is unknown.
This record holds no content from the quarantined files. Nobody has opened them since quarantine.

## Timeline (UTC, 2026-12-21; from file metadata and LR's resume log)
- **≈08:12.** For the director's m3246_g GPU inventory, LR made a plain `git clone --shared` of the local repo in
  `~/director-tools/hub/gpu-inventory-20261221/repo`, checked out origin/main `2d4f3e6c`, and wrote two prompts.
- **≈08:13.** LR launched two agy (Gemini) runs from that directory, each in the background. The command, with only the
  prompt file differing:
  `cd ~/director-tools/hub/gpu-inventory-20261221 && "$HOME/.local/bin/agy" --model gemini-4-hydrogen-high
  --dangerously-skip-permissions --sandbox --add-dir . --print-timeout 60m0s -p "$(cat promptA.md)"`
  (promptB.md for the second). Run A covered the ENSEMBLE production line. Run B's scope named the coverage-toy family
  ("coverage toys, cov2d, s5n/s5p/s5e coverage or toy runs").
- **≈08:20.** Run A finished with exit 0 and wrote a report. LR read that report in full and saw it cite a file under
  a `cov2d-` path. LR then checked the read-ban inventory and recognised the breach.
- **≈08:21.** LR killed run B (8.5 min elapsed; it wrote no report) and deleted the clone. LR moved run A's report, run A's
  log and run B's log, unread apart from run A's report, into `hub/gpu-inventory-20261221/QUARANTINE-do-not-read/`,
  then reported to the director.
- **Later the same day.** The director ruled:
  - the quarantine stays unread and undeleted as evidence, and there is no cov2d inspection for now;
  - a factual note goes to Joseph through desk, and any provider-side action is his call;
  - ops lists agy's server-side retention without reading it;
  - LR's guard proposal is adopted, and ops builds it;
  - the GPU inventory is rebuilt from LR's own scoped `repo_grep_safe` reads and does not use the agy output.

## What was within the delegates' reach
- **The working directory and the only `--add-dir`:** `~/director-tools/hub/gpu-inventory-20261221` (`.`), not just
  `repo/`. It held the clone, both prompts, and each run's log and report as they were written.
- **The checked-out tree at `2d4f3e6c`.** It includes every protected family the repo exclusions name: paths containing
  `ibu-coverage`, `ibucov`, `cov2d-`, `COV2D`, `t2a`, `g2r` and `regrade`.
- **Confirmed opened:** at least one such path, which run A's report cites:
  `docs/orchestration/state/cov2d-fences-20261219-fleet/fence_arrays_a_fleet-r4.3.3.py`.
  <!-- absence-ok: scope of what LR can confirm without opening the quarantine, not a claim that nothing else was read -->
  What else either run opened is unknown.
- **The whole local object store.** The clone was `--shared`, so its `.git/objects/info/alternates` pointed at the main
  checkout's object store. Through git, every local object was reachable: all branches and history.
- **Outside that directory** (the rest of the hub, `keys/`, `~`): not ruled out. Both runs had
  `--dangerously-skip-permissions`, and agy's `--sandbox` read semantics have not been verified.
  <!-- absence-ok: an unverified tool property, stated as unknown -->

## Root causes
1. **Read-only was treated as safe.** LR applied neither the outside-provider filter (BL-P01) nor the repo path
   exclusions to a delegate. The RGS/HGS hooks guard LR's own Bash calls, not what a delegate does inside a directory
   it is handed.
2. **`clone --shared` exposes the object store.** The copies rule's `git clone --shared` is safe for our own reads,
   which go through the guarded tools. Handed to any tool, it exposes the whole object store through the alternates
   file, not only the checked-out tree (the director, 2026-12-21).
3. **The prompt aimed at protected scope.** Run B's prompt named coverage and cov2d material outright.

## Corrective actions
- **Adopted (director):** ops builds a guard that refuses an agy or codex `--add-dir`/workdir on any directory that
  holds a `.git`, an alternates file, or a protected name.
- **LR's standing rule:** outside delegates receive only a P01-filtered export or text LR extracted with
  `repo_grep_safe.sh`. They never receive a clone or worktree, and never a prompt that names protected scope.
- **Repo work from the same day:** LR skipped the agy step of OVERLAP-FIX (task 0021). tier3's consistency read and
  LR's check were its two reads.
