# DECISION 2026-12-03: EAVAIL139 binding 1, amendment 3 (the fetch gate's QOS) is bound

**Signed** by the director, 2026-12-03. Joseph may veto it at any time.

**Builds on:**
- DECISION-20261130c: this is the director's.
- DECISION-20261203-eavail139-binding1-amendment2-bound, and M `d5bb450838ffc98e2862a8a705644ee4c700fbec`.
- The run2 fetch of job `62487548` (launch_fetch.sh `2a8cd00f…`, 11:36:54–11:38:33Z) ended rc 7 at connect :205.
  - sacct recorded QOS `regular_1` for the declared `-q regular`. The row's other seven fields matched.
  - The director ruled it a gate defect, with no re-fetch.
  - The steps after :205 are local (:206, the single-RESULT check, and :207, `shasum -c`). ibu-chi ran them byte
    for byte against the fetched OUT, and both passed. They were committed at `ed4245b9` before any payload was
    read (#1673).
  - cov2d's verdict was no protected exposure.

## What is bound

`EAVAIL139-BINDING-1-AMENDMENT-3.md`, sha256 `72638e51450a04021ec310f5124c5a91dced40b31947d76c7ef7162277b9aeda`, as
merged by PR #1676 (merge `e70a5b83`). Its terms stand as written.

Connect line 204 accepts QOS `in ("regular", "regular_1")`, and nothing else. This follows the repo's existing pattern,
`2d-unfolding/ibub/ibub_readout.py:421`.

The director re-hashed these files at `origin/main` `d52396edd58bf136fe7a2843d4e6bef2fb5003a1` (sha256 prefixes):
- `eavail139_b1_connect.template.sh` `61481d5d` → `8e0fc05c`;
- `eavail139_b1_connect.sh` `cdbda35e` → `ae1e2f02`. The diff is line 204 only, in both files;
- unchanged: `launch-fetch/launch_fetch.sh` `2a8cd00f` (still pinned to connect `cdbda35e`), `EAVAIL139-BINDING-1.md`
  `7f62c8c8`, amendment 1 `54c55c1b` and amendment 2 `92dbbc59`.

**Evidence:**
- `TestFetchGate`, 5 cases, each runs the connect's own gate block through bash:
  - 62487548's recorded `regular_1` row passes, and so does a `regular` row;
  - `regular_2` and `regular_x` rows refuse with rc 7;
  - a wrong account, or FAILED with `regular_1`, also refuses.
- Harness: 77 tests OK. Mutants: 70/70 killed, including `QOS_GATE_EXACT_REGULAR` and `QOS_GATE_PREFIX`.
- Local CI: 46 steps, fail=0. Hosted record-checks passed at the reviewed head `a254efdb` before the merge.

## Scope

- Run2's data and receipts keep connect `cdbda35e`, the connect that ran. Nothing in run2 depends on this amendment.
- **This record authorizes no connect.** A future fetch at the amended connect first re-pins launch_fetch.sh's
  `CONNECT_SHA` and M. The re-pinned launcher then goes to the director by sha, and it needs cov2d's full read-set
  fence and fresh ack, and a director GO.
