# Package (b) read 1: addendum 1 to DISPOSITIONS.md (corrections from the closure check)

**By** limitation-resolver, 2026-12-04, per the director's ruling on the closure check (`../crd-1c/`), item (B). This
corrects four statements in `DISPOSITIONS.md` (e4901989). That file stays as it was read and ruled. The labels cited are
package (a)'s README, "Limits (the director's rulings)".

- **Closure point 42, the connector.** `DISPOSITIONS.md:38` says `connect-crd.sh` differs from `pkg-a-connect-tid.sh`
  "only in names". That is wrong. Besides comments, names, the `out-crd` prefix and the BOUND/VBOUND values, the diff
  also removes HEADER-ONLY, both from the verdicts the connector accepts from the validator and from the exit-0 cases.
  That makes it stricter: exit 0 only for a VALID PASS. The wall, the cleanup, the quarantine and the capture code are
  unchanged. The README's table row ("names only, and no HEADER-ONLY") was already right.
- **Hard links, mounts and snapshot coherence** (`DISPOSITIONS.md:45-47`). These are package (a)'s **O-c**, not
  "L1–L5". Same-user replacement of the private OUT between check and use is **O-d**. The lstat-to-open race is not a
  stated limit. It follows from the shared walk: the open is O_NOFOLLOW/O_NONBLOCK, and the post-open fstat rechecks
  only the type (Grok, read 1, Item 1).
- **Python 3.6 not executed locally** (`DISPOSITIONS.md:61`). This is package (a)'s **L5** specifically (the
  Python-version cases rewrite the HDR), not "L1–L5" as a whole.
- **"130 s at most"** (`DISPOSITIONS.md:41`). The remote's `timeout -k 10 120` sends KILL at 130 s. That ends the remote
  then only if the OS can kill the process. A call blocked where KILL cannot act is package (a)'s **L1** territory. The
  connector's 180 s wall still bounds the local side.
