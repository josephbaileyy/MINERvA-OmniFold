# V_Z at 139: scope and price for a v2.1 deposit

**SUPERSEDED 2026-12-22.** V_Z and V_EW at 139 are stopped (the director, DIR-RULING-V2-PROJ-BIND-1222, point 2). The
(E_avail, W) result at 139 and its covariance come from the five-dimensional result, under the projection declaration;
a second covariance for the same spectrum would conflict with it. The draft written from this note, #2540, was closed
unmerged and its branch kept. The prices below stay as a dated record. The 135 records are unchanged.

Owner eav139. Written 2026-12-13 on the director's ruling of 2026-12-13T00:48Z (eav139 resume file):
"V_Z 139 rebuild OUT of v2 first release; v2 deposit WITHHOLDS the five-axis V_EW (no LABEL-135 mixing);
five-axis CVs, masks and P stay at 139. … a committed scope note pricing the V_Z 139 chain (block units,
throws, combine, assembly, donor chain, purity CV) in CPU and GPU node-h (pilot-c GPU basis where it
applies), for a v2.1 deposit."

This is a scope note. It runs nothing, asks for no GO, and adopts nothing. Every figure is either a
recorded charge (cited to the record) or EST (derived here, and the derivation is shown).

## Aliases

| alias | path on `main` |
|---|---|
| OI-210 | `docs/orchestration/state/v2-20261130/eavail139/open-item/OI-210-EAVAIL139-LABEL135-REBUILDS.md` |
| PR-L135 | `docs/orchestration/state/v2-20261130/eavail139/open-item/reads/price-l135/report.txt` |
| Z-acct | `nd-unfolding/pet/improvement_campaign/phase_a/receipts/resources_raw/sacct_latency_josephrb.psv` |
| RUNLOG | `nd-unfolding/ND_OMNIFOLD_RUN_LOG.md` |
| ZDECL | `nd-unfolding/Z_PILOT_EXECUTION_DECLARATION.md` |
| FWA | `docs/orchestration/state/fluxwgt-audit-20261202/codex-school-report.txt` |
| ENS | `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/` |
| D11b | `docs/orchestration/DECISION-20261211b-director-v2-139-path.md` |

## 1. Bases

- **CPU, recorded.** The 135 chain's charges come from Z-acct. Node-hours are billing × ElapsedRaw / 256 / 3600
  per task, summed per job. That reproduces OI-210's V_Z row to six decimals: 5.211489, 8.959256, 0.159722 and
  0.040508. (Dividing by 128 gives exactly twice each value.)
- **GPU, pilot-c.** 0.0323 GPU node-h per member, measured on pilot-c re-smoke 2 (`62944610` main, `62944612`
  repeat; 0.744 GPU node-h for the pair, `ENS/pilot-c-20261209/README.md:129`). The director accepted this figure
  as the per-member GPU basis (`ENS/f0-20261213/F0-SCOPE.md:17,49`).
- **Where the GPU basis applies.** It applies only to steps that are ensemble-wrapper unfold members: the donor
  chain and the CV. It does NOT apply to the precursor or the assembly. Those are CPU programs
  (`unified_throw_cov_5d.py`, `z_build.py`), and their only campaign was authorized "no GPU" (RUNLOG:661–662).
  This note proposes no GPU port of them.

## 2. The chain and its price

| # | step (135 producer) | 135 record | 139 work | CPU node-h at 139 | GPU node-h at 139 |
|---|---|---|---|---|---|
| 1 | block units `58302605`: 21 tasks × 44 CPU, `shared` | **5.211489** CPU; 3,206–19,806 s per task (Z-acct:19–39) | rerun on the 139 bank | **≈ 5.21** EST | n/a (CPU program) |
| 2 | throws `58302608`: 40 tasks × 50 CPU; 160 throws from 40 slabs | **8.959256** CPU; 2,663–6,965 s per task (Z-acct:40–79; RUNLOG:669,687) | rerun on the 139 bank; same seeds (draw 1000, estimator 1000; RUNLOG:683) | **≈ 8.96** EST | n/a |
| 3 | combine `58302610` | **0.159722** CPU; 2,944 s (Z-acct:80) | rerun | **≈ 0.16** EST | n/a |
| 4 | assembly `58454524`: `z_build.py`, 36 CPU | **0.040508** CPU; 1,037 s; exit 2 is completion ("non-passing") (Z-acct:119; RUNLOG:801–809) | rerun on the 139 sources (§3) | **≈ 0.04** EST | n/a |
| 5 | event-coordinate bank dump (`unified_throw.py --dump`; FWA:30) | **NO RECORD** [S1] | a 139 dump from `bank_v2/cv.npz` (`a91ada46…`, D11b §3.7) | **NO RECORD** | n/a |
| 6 | purity CV and mask (5D: `54062311` → `54062313`) | **NO RECORD** [A] (PR-L135:13) | route R: the 139 five-axis CV and mask, which stay at 139 by the ruling, serve | **0** incremental | **0** incremental |
|   |   |   | route F: one new central member | — | **0.0323** EST |
| 7 | donor chain: support `CS` (`9f7b2f55…`, finalizer `55912230`), active `S` (`950f8cb1…`), `stat` (`6580016f…`), `ml` (`27b2e456…`) (ZDECL:42–51; FWA:32) | full chain **NO RECORD** [B] (PR-L135:16) | route R or route F (§3) | route R: rollup **NO RECORD** | route R: **0** incremental; route F: **≈ 10.17** EST |

**Recorded 135 precursor and assembly:** 14.370974 CPU node-h (OI-210, V_Z row). Summing the four rounded values
gives 14.370975.

## 3. The donor chain: two routes

The 135 assembly reads eight bound sources (ZDECL:42–51). Besides the precursor's throw product and the bridge
null made from it, they are the parent `G`, the central, the support donor `CS` (the background-aware universe sweep
rollup), the active lateral donor `S`, and the `stat` and `ml` blocks. The assembly adds the squared mean shift to the
CV-centred joint diagonal and applies the diagonal inflation to the sum of `CS`'s vertical blocks (FWA:32).

- **Route R: reuse v2's 139 ensemble members.** v2's 139 classes run anyway for the first release. They are
  universes 175, central 1, stat set A 50, seeds 80 and laterals 10 (`ENS/ENSEMBLE-DECLARATION.md:214,228`), and
  they could serve as the vertical, stat, ML-split and lateral donors.
  - Incremental unfolds: **0 GPU node-h**.
  - The rollup that turns members into band matrices in the form `z_build.py` reads is an offline CPU step. Its cost
    is **NO RECORD** [S2].
  - **This needs a ruling first.** These are reference-free `s5p_universe` and wrapper members, not the July sweep's
    construction. Route R makes v2.1's V_Z a different estimator from the 135 V_Z, not a 139 reproduction of it.
- **Route F: rebuild the donors member by member.** Priced at the pilot-c basis:
  - EST proxy: v2's class counts (175 + 50 + 80 + 10 = 315 members) × 0.0323 = **10.17 GPU node-h**.
  - The historical recipe's own member counts behind `CS` and `S` are **NO RECORD** here [B].
    `CS`'s directory holds 4 files and `universe_sweep_bkgaware` holds 188
    (`docs/orchestration/CHECK-20260911-three-relayed-readings-gate2-mii-and-cost.md:26`). That is a file count, not
    a member count, and it is not used as one.
  - Route F duplicates route R's compute. It buys only construction fidelity to the 135 donors.

## 4. Totals (EST)

| route | CPU node-h | GPU node-h | not priced |
|---|---|---|---|
| R (reuse v2 139 members) | **≈ 14.37** for steps 1–4, plus a retry reserve to **≈ 28.7** (2×) | **0** incremental | dump [S1]; rollup [S2] |
| F (rebuild donors) | **≈ 14.37**, plus reserve to **≈ 28.7** | **≈ 10.2** (10.17 donors + 0.0323 CV) | dump [S1] |

- **Why a 2× reserve.** The only 135 assembly that ran was the fourth pilot attempt (RUNLOG:803–804), and its
  nonzero exit is that CLI's completion code (RUNLOG:807–809). A 139 assembly should budget at least one rerun.
- **Scaling.** Steps 1–3 are priced 1:1 from the 135 bank (32,849,103 events, 12 knob bands, 100 flux universes;
  RUNLOG:685–687). The 139 bank's event count is not read in this note, so the CPU figures scale with it unmeasured.
  <!-- absence-ok: scoping note; the 139 bank event count is a measurement this scope defers, not a claim that it does not exist -->
- **Seed companions are out of scope.** They are outside the ruling's list. OI-210 identifies 0.796563 CPU node-h
  (`58598278`), and the complete companion rebuild is NO RECORD [B] (PR-L135:17).

## 5. What a v2.1 V_Z at 139 would need before any GO

1. A director ruling between route R and route F (§3).
2. The 139 dump [S1]: its producer, inputs from `inputs-139`, and a measured cost, set by a small first run.
3. A cov2d window and the director's GO citing the CPU and GPU balances, as for every NERSC submit.
4. The V_EW withholding in v2 stays as ruled. v2.1 deposits V_Z and V_EW together at 139, with no LABEL-135 mixing.

## Searches behind NO RECORD

[A] and [B] are PR-L135's own searches (PR-L135:101–115), not repeated here.

**[S1] The 135 bank dump's job and bill.** Searched over `origin/main` at `ed82ad14`:

```sh
git grep -n -I -E "unified_throw(_cov)?(_5d)?\.py --dump|uthrow.*dump.*[0-9]{8}|[0-9]{8}.*uthrow.*dump" -- nd-unfolding/ND_OMNIFOLD_RUN_LOG.md 'docs/orchestration/*.md'
```

Two hits, neither with a job ID or a bill: `docs/orchestration/CATALOG-ARCHIVE-scalar5d.md:1825` (the dump arm runs a
different producer) and `docs/orchestration/RECOMMENDATION-20260910-z-scientific-acceptance-criteria.md:566`.

**[S2] The cost of a member-to-band rollup at 139.** The rollup does not exist yet, so there is nothing to search. It
is measured when it is built.
<!-- absence-ok: scoping of a step this note prices later, not a claim that a result does not exist -->
