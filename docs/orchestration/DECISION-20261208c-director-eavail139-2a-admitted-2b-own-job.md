# DECISION 2026-12-08 (c): 139.57 MeV S1 pilot (2a) admitted on G3 + G4; G2 deferred; 2b is its own U job

Recorded by the director, who decided it (operational and design scope delegated by Joseph, 2026-11-30 (c)). Builds
on `DECISION-20261207c-joseph-limitations-choices.md` (O1: version 2 produced at both 135 and 139.57 MeV). The
evidence is the eav139 lane's admission record, merged in PR #1861 (merge commit
df5adcc5f93f8ed818fd388baa439f06c8b10350):
`state/v2-20261130/eavail139/admission-2a/ADMISSION-2A.md` and its receipt `admission-2a/receipts/run-20261208/`.

## The decision

1. **2a is ADMITTED on G3 + G4.** 2a is the S1 pilot at 139.57 MeV (U-A job 62732369, lanes 6 and 7).
   `eavail139_2a_gates.py` at code head d1ffc8674f5e365b371c1c58bbec8ee4c17d4ea3 printed
   "ALL PASS 2a-admission (G3 products, G4 cv; G2 deferred)" (16 lines, rc 0). It ran on the laptop on the 12 fetched
   products, each re-hashed against `binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt`. No NERSC contact.
   - G3: the 7 pilot universes (Flux:0, Flux:99, 2p2h:0, MaCCQE:1, FrAbs_pi:0, MinosEfficiency:0, GEANT_Neutron:1)
     pass the products gate.
   - G4: the CV control `lane6/out/s1_pilot_0/S1_CV.npz` (452d5101…) equals 2c′'s O5 `lane4/out/o5/data_b-_j-.npz`
     (5beac1b5…) bitwise.
   - The gate is not the unchanged `s1_controls.py`: that script pins the 135 inputs. It calls the same functions with
     four stated substitutions (ADMISSION-2A.md §3).
   - Review: codex-school read r1, REVISE with 0 BLOCKERs, every finding fixed or stated; 29 tests; 30/30 mutants
     killed.
   - The admission authorizes nothing else.
2. **G2 is DEFERRED, not redefined.** G2 (central == data_R == P5, bitwise) cannot be evaluated at 139.57 MeV: no
   139.57 data_R or P5 exists, and RE-1 has no 139.57 route. G2 is evaluated once both references exist. Until then,
   2a's admission rests on G3 + G4. RE-1's 139.57 route is a separate scoping item, not started.
3. **2b becomes its own U job ("U-C").** 2b is S1's P1, P2 and seed job, with control C-ZERO-SEED (wave 2, barrier
   "2a admitted").
   - It follows U1's driver and builder pattern and uses only binding 1 run2's inputs, as U-A's 2a did. So it does not
     depend on P, A4 or 2c.
   - Cost: about 5.8 node-hours on the 135 MeV basis (s1/LEDGER.tsv; cap 15).
   - It needs its own binding, a cov2d fence and a director GO.
   - **Risk accepted:** if G2 later fails, those runs are redone.
   - Rejected: holding 2b until G2 can run, since that hold is indefinite while RE-1 has no route and it blocks S1's
     production; and folding 2b into one wave-2 job with 2j and 2d, which would tie it to binding 2's A4.

## Also recorded

- PR #1848 (job P revision 2) bound under the review cap: its delta read returned REVISE with 0 BLOCKERs, and its three
  MAJORs fail closed and are stated. Merged alone, it would have broken three tests. It therefore landed only inside
  #1860, which carries its commits plus the fixes, so main never held the broken state.
