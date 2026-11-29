# IBUSD-PE: appC's OmniFold–IBU distances on the published pT edges (2026-11-28)

**By** the `ibu-chi-squared-issue` session. It is part of the chain in [`../README.md`](../README.md).
- **Why:** Joseph's handwritten note on App. C.1, through the director (KNOWN_ISSUES row 103). The IBU iteration scan in
  that paragraph was already on the published edges (regenA3). The four OmniFold–IBU distances (`\fvval{ibusd-*}`) were
  still on our edges, and their published-edge versions already existed in [`../tier1/signed/readout.json`](../tier1/signed/readout.json).
- **Declaration:** [`DECLARATION.txt`](DECLARATION.txt), sha256 `6d960e065cb5415588d87089020861f7997775016746920d096cc501feb98f9e`,
  committed at 0336c83a before any value was read.
- **GO:** the director's, 2026-11-28. The runner [`read_ibusd_pe.py`](read_ibusd_pe.py) (sha256
  `9e6db9b8f9bfe70eb43af2b17010c79d5457caf4ee7f5c0caabf0283ba28e969`, commit 1f48c4c6) was sent to the director and
  reviewed before it ran.

## Result

Controls C1–C5 PASS ([`read.out.txt`](read.out.txt); one local run at 1f48c4c6 from a clean tree, threads 1, rc 0, no
rerun). Descriptive χ²/205 between the recorded OmniFold E_R and binned IBU under the published covariance:

| macro | IBU target, K | our edges (before) | published edges |
|---|---|---|---|
| `ibusd-k5-ref` | refined, 5 | 1.623 | **1.625** |
| `ibusd-k5-sig` | signed, 5 | 1.621 | **1.620** |
| `ibusd-k10-ref` | refined, 10 | 3.120 | **3.134** |
| `ibusd-k10-sig` | signed, 10 | 3.066 | **3.075** |

No reading, by declaration. Whether the sentence keeps its "changes from X to Y" form is Joseph's call.

## What changed in the note tooling

- `make_values_fived16.py`: the `ibusd` source is now `tier1/signed/readout.json` (a1979963). The asserts check
  `status == "PASS"` (that run was outside the launcher, so it has no `child_status`), C2 and C3, and the new
  six-decimal values. Four new self-test mutants are all refused. `values_fived16.tex` was regenerated: four lines.
- `check_dead_containment.py`: the `("main_note", "3.066")` context exemption is retired. 3.066 no longer prints live,
  and the staleness guard requires the deletion. `test_build_all.py` now treats the 3.066 contexts as hits.
- `numbers-allowlist.tsv`: −1 for each old token and +1 for each new one.

## Files

`DECLARATION.txt`, `read_ibusd_pe.py`, `read.out.txt`, this README. [`SHA256SUMS`](SHA256SUMS) covers this directory.
