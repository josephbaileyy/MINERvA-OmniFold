# The DEF 139 generator arrays, gathered (2026-12-22)

**PRELIMINARY, not released.** `refs.json` lists every array and its sha256. The arrays are on local disk only, under
`/home/agent/ibu-chi-data/gencmp139-refs/refs/`, and are not in this repository.

`nd-unfolding/fd_gencmp139.py refs` read the three verified copies from NERSC (carbon: `gencmp139-20261222T044554Z`; hydrogen:
`gencmpH139-20261222T065712Z`; native NuWro on CH: `gencmpN139-20261222T073539Z`). It checked all 57 variants (33 carbon, 16 hydrogen,
8 native) against the digests their own jobs recorded, and it carried no caveat forward: the hydrogen job compared everything it had to
compare at 135.

**No earlier native NuWro-on-CH product at 139 exists.** Those 8 arrays rest on their job's checks at 135 and on the driver's own
event-alignment test. Say so wherever they are quoted.

This step only gathers arrays. The comparisons themselves (`ch`, `defs`, `native`) wait for version 2's result and the director's go-ahead for the first number.

## The findings quoted in the generators' labels

They were made at DEF 135. `recheck139.json` (from `nd-unfolding/fd_gencmp139_recheck.py`) redoes two of them at 139. Each first
reproduced its 135 numbers from the committed 135 arrays.

| finding | at 139 |
|---|---|
| GiBUU's sampling closure failed on hydrogen | holds: it tests neutrino energies, never reads E_avail, and the 139 job read the same event files |
| 46% of the GiBUU hydrogen sample is DIS that does not conserve energy | holds for the same reason |
| GENIE hydrogen's statistical error is above 1/3 of NuWro carbon's in 21 of 109 cells, worst 1.41 | redone: 21 cells, worst 1.41 (J152). J202 replaces J58 |
| GiBUU's bias check is at most 0.1 sigma_c | redone in part: at most 5.1e-4 (J93). **This is a 139 shift over the 135 sigma_c**; there is no 139 sigma_c here |

- **The cells are the 135 analysis's reported cells** (109, and the 72 of them in GiBUU's domain). If version 2 reports a different set,
  both redone findings must be redone on that set.
- **J93's shift is the same at 135 and 139 because no event enters or leaves it.** Its W and q3 limits keep E_avail inside the cell's
  range. In 58 of the 72 cells GiBUU's hydrogen event count does change.
- **Source of the DIS count:** 706,827 DIS events (`phase1/mp2/S2-IMPLEMENTATION.md`, line 42) of 1,529,523
  (`5d-community-20261024/fd/gencmp/logs/b-60658825.out`, line 55). The first record of the 46% used a subsample, 52,910 of 114,732
  (`phase1/mp2/PREFLIGHT-S2.md`, line 136).
