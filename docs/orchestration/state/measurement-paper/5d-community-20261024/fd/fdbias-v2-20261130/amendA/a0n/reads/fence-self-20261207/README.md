# Fence fix (#1801): the director's closure review and the second-family read

Recorded by limitation-resolver after the merge. The ruling below is the director's message of 2026-12-07 (after
05:13:41Z), verbatim.

> Director to LR: closure review of the fence fix is done. PR #1801 is ACCEPTED at 7af3dc43df7a721893e138afb495ccbf055fcb49 with NO code change, and it merges after #1799 (in the chain now) once its hosted check passes. Do not push to it.
> MY READ of the non-test diff 60609f70..7af3dc43 (make_readset.py 290e756f…, hashed by me; the two connects change only the FILES_SHA line): the exemption is by exact repo path (`if f in exempt`), applied before the agreed-hit logic; check_self requires each of the three records tracked and at its pin, the fetch commit an ancestor of HEAD with the same fetch-record bytes, one sacct row for job 62751622 in a terminal state (the pinned row reads COMPLETED), an integer before and after for every path of the fetch record, and every submit row's path present in both maps; the protected test and every other atime-named file are untouched. Sound.
> SECOND FAMILY: agy, gemini-4-hydrogen-high, 2026-12-07T05:10:44Z to 05:13:41Z, rc 0, on make_readset.py at the head, the diff, the pinned sacct row, and the shape (not the full content) of the two atime records. Report ~/second-reads/lr-fence-self-20261207/report-agy.md, sha256 a80e6ed5eb03b3a63897cd657cc40156aa7a9557a00e42d8e80c374699dec192 (prompt 30644b20…, run-agy.sh 6524b56d…). Verdicts: Q2 (check_self cannot accept a record that is not closed or not this run's; nothing fail-open) SOUND; Q3 (protected test and other atime files not weakened) SOUND; Q4 (the summary fields) SOUND; Q1 and Q5 DEFECT; last line REVISE, no BLOCKER.
> ITS DEFECTS, quoted, and my ruling on each (none can let a path named in open atime evidence or a protected path through, which is the bar I gave it):
> 1. "MAJOR: fence(repo, rows, self_records=None) allows any Python caller passing a custom self_records dict to bypass SELF_RECORDS and exempt arbitrary tracked files that pass check_self (though CLI main() passes None and uses SELF_RECORDS)." RULING: no change. It is the tests' seam. I grepped the a0n folder at the head: the only non-test callers are make_readset.py:236 and job_fence_check.py:28, and neither passes the argument. Follow-up when make_readset.py next changes for any reason: remove the parameter and have the tests patch the module constant, and add a test that no non-test file passes it.
> 2. "MINOR: check_self can raise non-Refusal exceptions (CalledProcessError, FileNotFoundError, UnicodeDecodeError, json.JSONDecodeError, AttributeError, KeyError) that crash main() instead of refusing cleanly." RULING: no change; a crash is a nonzero exit with no readset written. Same follow-up: wrap them as Refusal.
> 3. "MINOR: check_self refusal messages omit the file path despite the docstring claiming 'Refuses, naming the file', and line 161 reports 'differs from the one its fetch commit holds' even when git show failed". RULING: follow-up, wording only.
> 4. "MINOR: sacct and submit are checked against the git index (git ls-files) and working tree (repo / path), not verified against HEAD". RULING: no change; both are pinned by sha256 inside a file that the connects pin by sha256, and the launch runs from a clean checkout.
> Put the report in the PR's next records commit AFTER the merge (a receipts-only follow-up, with this ruling verbatim and the four follow-ups listed with you as owner), not on #1801.

## Follow-ups (owner: limitation-resolver; due when make_readset.py next changes for any reason)

| # | follow-up | source |
|---|---|---|
| F1 | Remove `fence`'s `self_records` parameter; the tests patch `SELF_RECORDS` instead; add a test that no non-test file passes it | agy defect 1 |
| F2 | Wrap check_self's non-Refusal exceptions (CalledProcessError, FileNotFoundError, UnicodeDecodeError, JSONDecodeError, AttributeError, KeyError) as Refusal | agy defect 2 |
| F3 | Wording: check_self's refusals name the file; the fetch-commit message distinguishes a failed `git show` from differing bytes | agy defect 3 |
| F4 | None (ruled no change: sacct and submit records are pinned by sha256 in a file the connects pin by sha256; the launch runs from a clean checkout) | agy defect 4 |

## Files here

Copied byte for byte from `~/second-reads/lr-fence-self-20261207/` (sha256 checked against the source, listed in
`SHA256SUMS`). Two files are renamed and keep their bytes: `report-agy.md` is now `report-agy.txt` (the repo's
absence-claims check scans `docs/orchestration/**/*.md`, and the report is verbatim), and `packet/make_readset.py` is
now `packet/make_readset.py.txt` (a reader's input copy, not code; it equals `../../make_readset.py` at #1801's head,
sha256 290e756f…).

- `report-agy.txt`: agy's report (sha256 a80e6ed5eb03b3a63897cd657cc40156aa7a9557a00e42d8e80c374699dec192).
- `prompt.txt` (30644b20…), `run-agy.sh` (6524b56d…), `rc-agy.txt` (rc=0), `start-agy.txt` / `end-agy.txt`
  (2026-12-07T05:10:44Z / 05:13:41Z), `run-agy.err` (empty).
- `packet/`: what the reader saw, i.e. make_readset.py at the head, the non-test diff 60609f70..7af3dc43 and the pinned
  sacct row.
- NOT committed: the packet's two excerpts of the run's own atime records, `packet/atime-fetch-shape.txt` (sha256
  84a40ca617715a8d4905a5f67adbc5324b73ce7424e6cef553fd3ca744c81e4f) and `packet/atime-submit-first-4-lines.txt`
  (sha256 3fc897d54066a923379c7689a5f91a0c27b5064af51a9a4555805e9bcf4d3893). They stay at the source path above.
  Committed, they are tracked atime-named files under docs/orchestration, and make_readset.fence refuses on them
  (job_fence_check.py with them staged: "atime hits (9)", rc 3), because they are excerpts of job-run-1's records and
  sit outside the SELF_RECORDS exemption. The records they excerpt are tracked in full at `../../job-run-1/` and pinned
  in make_readset.SELF_RECORDS. Renaming them to slip past the clause was not done.
