# v2 work (2026-11-30): FDBIAS, IBUCOV-F, COVFIX, PTMC and EAVAIL139, all started under `../../DECISION-20261130b-joseph-v2-start-and-compute.md`

This directory holds v2 records that have no older home. Each item keeps its own plan where it already lives (the table
below). Nothing here authorizes a run, and v1 or v2 inclusion of any result is Joseph's call (that decision's item 4).

## 1. The v2 product list (draft, ibu-chi, 2026-11-30)

**What it's for.** The table says, for each v2 item, which products it remakes and which it only adds. Where two items
remake the same product, the second one's change rides along at no extra node-h, provided the order is set first.
Where a lane's plan isn't fixed yet, the entry reads "TBD by" that lane.

| item | lead lane | plan of record | adds (new products) | remakes (existing products) | depends on truth E_avail? |
|---|---|---|---|---|---|
| **FDBIAS**, the 16-cell fake-data bias term | LR | `fd/fdbias-v2-scoping-20261127/SCOPING.md` (#1430); its declaration is under the director's review | a prototype second-moment bias block for the 16 cells, adopted only if V3 passes | if adopted, the 16-cell total covariance and what is built on it: TBD by LR | **yes**: its cells and its F0b, F1 and V3 inputs are in truth E_avail |
| **IBUCOV-F**, IBU held-out-tune coverage | tier3-design | `fd/ibu-coverage-f-20261128/IBUCOV-F-DECLARATION.md` (#1463), `IBUCOV-F-BINDING-1.md` | IBU's own covariance and grades at AR23 and G18 on COV2D's 600 toys | none; it is a test, and changes no record (its "cannot authorize" list) | no (2D) |
| **COVFIX**, the 2D covariance fix | cov2d and tune-generator | `2d-closeout/covfix-20261122/COVFIX-DECLARATION.md`, `COVFIX-BINDING-1.md` | the 2D covariance candidates (a fluctuation block plus a bias block) and their coverage readings | none until Joseph adopts a covariance; what an adoption remakes: TBD by cov2d | no (2D) |
| **PTMC**, REF-C2C1's paired test under OOFVC's R | ibu-chi | `ptmc-20261127/PTMC-DECLARATION.md`, `binding/PTMC-BINDING-2.md` | the paired-test readout (PTMC-R1); replicas HELD on queue time (`receipts/replicas-hold-20261130/`) | none | no (2D) |
| **EAVAIL139**, truth E_avail at 139.57 MeV | ibu-chi | `eavail139/EAVAIL139-DECLARATION.md` (here) | none | truth E_avail and every product on it: §4's A1–A16 (the 16-cell result and its C_resp, C_model, C_PL,5D, F1 and CT-3b inputs, the generator grids, the 3D and 4D central values, the values and the note); optional O1, O2, O3 and O5 are Joseph's | **is** the change |

The `fd/` paths are under `../measurement-paper/5d-community-20261024/`; the others are under `../`.

**Where EAVAIL139 rides along, and where it doesn't.**
- **The 2D items (IBUCOV-F, COVFIX, PTMC) don't touch it.** The 2D result does not use truth E_avail (PR #622 §2), so
  they neither share its products nor need its order.
- **FDBIAS does.** It is built on 16-cell fake data (F1, row A12; F0b, which is O1) and adds to the 16-cell covariance
  that EAVAIL139 remakes. If FDBIAS's term is built on 135 and v2 reports on 139.57, the term is on the old definition.
  Its V3 fresh-truth runs ride along if they run after the EAVAIL139 code lands.

## 2. Rulings recorded here

**FDBIAS and EAVAIL139: the order (the director, 2026-11-30; LR told the same).**
- FDBIAS steps 0–2 (the diagnosis, the prototype, V1 and V2) may run on today's 135 MeV products. They are
  development and diagnosis.
- FDBIAS's V3 pseudo-experiments run only after the EAVAIL139 code lands, so that the validation truths are at
  139.57 MeV.
- **O1 (the A7 products) is deferred until FDBIAS step 0** (Joseph, 2026-11-30; EAVAIL139 declaration §5,
  amendment 1). If the bias term heads for adoption, O1 is rebuilt on 139.57 on m3246_g. Otherwise the A7 products
  stay at 135, labelled.
- **Open, for Joseph, when the term comes up for adoption:** an adopted term is either rebuilt on 139.57 inputs or
  carried with a documented definition offset of at most 0.21σ per cell (#622 §7). F0b and F1 are A7-derived, so a
  rebuild overlaps O1's 207.9 node-h. Both declarations carry this as an open item.

**Which constant built a file: the D5 cutoff (the director, 2026-11-30; EAVAIL139 code design D2 and D5).**
- **The rule.** Existing omnifiles record no producing sha and no constant. So an omnifile without the
  `eavail_mass_pion_MeV` marker counts as a 135 MeV loop only if its mtime is before 2026-11-30T00:00Z. A v2
  dump, unfold or patch refuses an unmarked file written at or after that time.
- **Why.** "No marker means 135" is true only of files that predate the marker. The cutoff is earlier than any
  possible merge of site 1, and a copy that resets its mtime refuses as well, so the rule can only refuse more files,
  never fewer.
- **Where it applies.** It is strict only for v2-target runs (`--eavail-pion-mass-mev 139.57`) and for
  `eavail139_patch.py`. A default (135) run still refuses a file whose marker says 139.57, and otherwise behaves as
  before, so other lanes' v1 commands are unaffected.

**v1 reproduces from a pinned commit, not a tag (the director, 2026-11-30; EAVAIL139 code design D8).**
- Tags and releases are Joseph's, and none is created for this.
- Once EAVAIL139's site 1 (`CVUniverse.h`, 139.57) is on main, main's event loop and generator converters are v2's.
- **v1's last main commit is `dbf6dcb218a09c0548c40f540aa35ad0dcac376a`.** It is the first parent of `5ec43840a952c47080d4bd738fa61e4044c2aafb`, the merge of #1569 that landed site 1,
  from `git rev-parse 5ec43840a952c47080d4bd738fa61e4044c2aafb^1`. v1 reproduces from it. Declaration §8 records the checks made at it.
