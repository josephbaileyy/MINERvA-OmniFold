# ENSEMBLE: per-event weights for every data unfolding of the five-observable result, and union-grid histograms for every pseudo-experiment (design declaration, revision 4.8, 2026-12-16)

**By** `ibu-chi-squared-issue` (Claude Opus 5.5), under the director's assignment of 2026-12-07 (step A: paper only)
and its additions and rulings of the same evening. The directions are quoted verbatim in `DIRECTIONS-20261207.txt`.

**STATUS: BOUND at revision 4.2 (#1842); this is revision 4.8: revision 4.7's wording revision with two errata (§7 items 2 and 3), plus the director's ruling on the rebind manifest (§0.1, DIR-RULING-INPUTS-139-REBIND-20261216).** Revision 2 answered second read 1
(`read-1/report.txt`, NOT READY, eight blocking findings) under the director's rulings. Revision 3 answered second
read 2 (`read-2/agy/report.txt`, agy gemini-4-hydrogen-xhigh, NOT READY, five blocking findings). Revision 4 answers second read 3
(`read-3/codex/report.txt`, codex-school gpt-6.2-sol, NOT READY, seven blocking findings and one non-blocking), and
the director's note on codex lane B's review of the inventory (§2.1). Second read 4 (`read-4/agy/report.txt`, agy
gemini-4-hydrogen-xhigh, at `68951809`) found it READY, with three non-blocking findings. Revision 4.1 answers them, adopts
tier3-design's ruling on the lateral transfer (§3.3, endorsed by the director), and records the director's ruling on
the per-run field list (§5). Delta read 5 (`read-5/codex/report.txt`, codex-school2, over `68951809..ebb37a1a`) found
NO BLOCKER. Revision 4.2 applies its notes and binds LL5D's lateral SIGN in §3.3: V2-F2D's rev 11 read found the
unsigned form latent-wrong. Delta read 6 (`read-6/codex/report.txt`, codex-school2, over `36070f82..94564ffe`) found
NO BLOCKER and was the last read under the director's review cap; its dispositions (`read-6/DISPOSITIONS.txt`, A1,
B1, B2, C1, D1) bound with #1842. Revision 4.3 folds them and read 6's five notes into the text, so that file no
longer governs over this one; delta read 7 found it NO BLOCKER (§11). Revision 4.4 records, in wording only and
with no read, the director's rulings of 2026-12-08 on the LL5D pilot part's sequencing (§3.3, §6, §7 item 8) and on
the per-run keys' presence (§5). Revision 4.5 corrects two facts in §8, with no read (the director's ruling,
2026-12-09, from ens-build, which is building the lateral re-dump): the baseline flux file the dumps read, and the
scratch the re-dump needs. Revision 4.6 records, in wording only and with no read, the director's rulings of
2026-12-09: the final same-code pilot's roster (§6), what follows the first pilot's failure (§6), and the copy route
(§7 item 3, an erratum). §11 maps every finding of the seven reads to its answer.

**MEASURES:** nothing on NERSC. Its laptop receipts:
- `receipts/f32/`: the float32 effect on the central result, with full input digests;
- `receipts/arith/`: the storage and compute arithmetic, marked EST;
- `../ensemble-20261207/writer-premise/` (branch `writer/ensemble-data-20261207`): the shared helpers run on the
  central weights.

**CANNOT AUTHORIZE:**
- any NERSC connect, submission, copy or deletion;
- any change to a bound writer, a bound declaration or a reported number.

Each step in §7 and §8 is a separate fenced package with its own GO.

Everything cited is at origin/main `54d8374f` unless stated. `P=/pscratch/sd/j/josephrb`. "EST" means arithmetic on
recorded inputs; "proxy" means a rate measured for another unit or writer.

## 0. Decisions already made

Joseph, relayed by the director on 2026-12-07 (`DIRECTIONS-20261207.txt`):
- **2,000 statistical replicas,** confirmed after the pilot.
- **Single precision for stored columns,** unless the pilot shows that it changes the 16 cells.
- **No per-event weights for pseudo-experiments.**
- **Products may go on the project disk** (CFS).
- **Node-hours do not drive choices;** the plan is sized for completeness.
- **Both estimator fixes,** the tie-preserving training and the higher-capacity refinement, are tested in parallel.
  The decision is due Friday. The writer sha is a pinned config input, so a fix changes C-SAMECODE's reference, and the
  135 validation is rerun on it.
- **Coverage toys that draw every block** are an ADDED family, after the base reruns. It is a later package (§7).

The director's split of the work:
- this lane owns the wrapper pattern and the data classes;
- tier3-design owns the `ll5d_b` wrapper and the held-out-tune replicas (and the amendment for `ll5d_b`'s replica-id
  limit, §1);
- limitation-resolver owns the `s5p_nullexp`, `s5n_pseudo` and `pv-ladder` wrappers.

### 0.1 The available-energy definition is a parameter (director's question, 2026-12-07 evening)

Joseph's 11-30 decision makes version 2 use the 139.57 MeV definition (EAVAIL139). Every saved product that a rerun
must reproduce was made with 135 MeV. Not every EAVAIL139 input exists yet: binding 3 (P) failed on 12-06 and returns
as a revision. So nothing below is wired to either definition.

- **The input set is a parameter, `DEF` ∈ {`135`, `139`}.** Each definition has its own pinned input manifest:
  `inputs-135.sha256` is §2, and `inputs-139.sha256` is built from the EAVAIL139 bindings' receipts. A job reads only
  the manifest named in its config. Every column and side file carries `definition`. In the REFERENCE-FREE mode
  (below) the manifest's sha256 is also written into its meta as `input_manifest_sha256`. The 135 reproduction mode
  (the data wrapper at `a3626e38`; with the digest guards, `2f85e7ce`) writes no `input_manifest_sha256`: its inputs
  are identified by `input_npz_sha256` and `table_sha256`, and by C-BIND against the reference. A verifier requires
  `input_manifest_sha256` only in reference-free outputs (second read 4, non-blocking 1). One kinematics table exists per input digest (§3.1), so the 135 and
  139 tables never mix. C-ROW refuses a column whose `definition`, `input_npz_sha256` or `table_sha256` is not that of
  the table it is read against, even when the entries are equal (second read 3, finding 4; the data wrapper at
  `a3626e38`).
  - **The rebind manifest** (DIR-RULING-INPUTS-139-REBIND-20261216, revision 4.8). The 10 laterals139 members and
    the 33 periods139 members read `inputs-139-rebind-20261216/inputs-139-rebind.json`, built by command
    (`make_inputs_139_rebind.py`) from committed receipts only; periods139's one C-ANCHOR, `5b_ALL`, is a C-BIND on
    U-B lane 0's own inputs and reads no input manifest. The manifest holds the ten laterals' and three run periods'
    patched v2 npz, each paired with its background rebound by the laterals139 stage-1 job. `inputs-139.json` stays
    byte-identical, and a test fails if it changes. Each class table pins the manifest's sha256, and every entry names
    a committed receipt holding its digest. The array driver re-checks both before any job: the manifest's entries
    against the stage-1 table and their receipts, and each member's inputs against its entry pair (a test fails if
    either check is missing).
- **The validation runs on `DEF=135`.** That covers the pilot (§6), the writer validation and every C-BIND / C-RERUN.
  Only there does a saved reference exist to reproduce exactly.
- **Production runs on BOTH definitions** (Joseph, relayed by the director on 2026-12-07). Version 2 PUBLISHES on
  `139` only. `135` is the validation and a baseline-and-fallback production, run while compute is cheap. If the `139`
  inputs of a class are bound before that class's production starts, the class goes straight to `139`.
  - It still needs C-SAMECODE's reference: a PASSING 135 validation of ITS code set (second read 4, non-blocking 2).
    A class whose code set has no member in the pilot (§6), for example the seeds at `7ad8ca0f`/`74a4ed69`, first runs
    one of its own members by C-BIND on `135`, as a fenced validation step before its `139` array. Until that
    passes, the class is held.
- **Code identity is per REFERENCE** (second read 2, BF2). This was measured from the committed products' own
  `code_sha256` (`s1/readout/s1_assembly/`):

  | reference | `s5p_numerics.py` | `unfold_2d_omnifold_unbinned.py` | `s5c_unfold.py` |
  |---|---|---|---|
  | `data_b1_j101`, `data_b10_j110` (set A) | `9d7c1232` | `8ebe0277` | `510d749a` |
  | `S1seed45_b10_j110`, `S1_Flux_0`, `S1_2p2h_0` (seeds, universes) | `7ad8ca0f` | `74a4ed69` | `510d749a` |
  | `lat_BeamAngleX_0_b-_j-` (lateral) | `7ad8ca0f` | `8ebe0277` | `510d749a` |

  - The table lists the SAMPLED references only. C_resp, C_PL,5D and the pseudo-experiment classes take their sets
    from their own references' metas in the same way, read at the pilot package (second read 4, non-blocking 2).
  - A member's CODE SET is the `code_sha256` that its reference records. The 135 C-BIND runs it under a producer
    checkout at exactly that set: the wrapper's `--producer-repo`, whose files it pins against the reference's digests.
  - A member with no saved reference uses its CLASS's set: every `139` run, and on `135` every stat replica beyond
    b50 (`data_b51_j151` onward), every held-out-tune replica and every coverage toy. That set must be unique per
    class. Such a member runs in the REFERENCE-FREE mode below. A class whose references record more than one set declares, in its frozen roster, which set
    its new members use. The default is the set of the class's majority of references.
  - The wrapper and `ensemble_common` are one version for every class.
  - **The deploy: a pinned WRAPPER checkout plus a CODE_PIN producer clone per code-record set** (limitation-resolver,
    with the precedent `fd/receipts-ess/cluster/tool/ess_capture.py:44`; second read 3, finding 2).
    - The wrapper runs from ONE clean checkout of the commit that merges it. That checkout holds what the wrapper needs
      beside its own files: `evw5d`, `ess_e`, the frozen roster and the protected-path fence. They are resolved against
      the wrapper's own root (`ensemble_data.py:24-43`). Overlaying `nd-unfolding/ensemble/` alone on an old producer
      commit does NOT work: `abdc88c5` has no `evw5d`, so the first pilot member could not import it (read 3).
    - The PRODUCER is a separate clean clone at a commit whose blobs equal the reference's recorded `code_sha256`. It is
      passed as `--producer-repo` (`ensemble_data.py:753,785-793`), whose `nd-unfolding` and `2d-unfolding` go first
      on `sys.path`. Every pinned producer file is hashed against the reference's digests before the writer is
      imported, and C-PINS checks each loaded module's origin.
    - limitation-resolver's wrapper-side form of the same rule: `ens_capture.code_guard` (every 64-hex `code_sha256`
      entry equals the deploy's uniquely tracked file of that basename, else refused before the writer runs) and
      `overlay_check.py` (HEAD equals the pin, writer blobs equal the pin's). The data wrapper's `--producer-repo` pins
      are the same rule.
    - The hooked functions are byte-identical at those commits.
    - limitation-resolver's census: every A7 deploy and Stage 0c's `97886770` equal main on the writer files EXCEPT
      `unfold_2d_omnifold_unbinned.py` (`8ebe0277`; main is `74a4ed69`). LL5D's bound blobs equal main.
    - Each class's pin is taken from one reference meta per class, read at the pilot, and from its run logs.
    - A rerun at main against an older-code reference would fail C-BIND on `code_sha256` alone. So an old
      `code_sha256` is NEVER relocated: the code is pinned instead.
- **The REFERENCE-FREE mode is a wrapper revision** (second read 2, BF1; second read 3, finding 5).
  `ensemble_data.py` at `a3626e38` implements reproduction against a saved reference only: it requires `--reference`,
  and its roster pin is the 135 release manifest.
  - The reference-free mode serves EVERY member with no saved reference, on either definition: all `139` members, and
    on `135` the stat replicas b51–b2000, the held-out-tune replicas and the coverage toys.
  - It writes `definition` and `input_manifest_sha256` into every meta. It runs C-SAMECODE, C-INPUT (against
    `inputs-135.sha256` or `inputs-139.sha256`), C-REPEAT and the unchanged controls below. It takes a frozen roster
    that names each member, on that definition's digests, before the member's array.
  - It is bound with its own tests before its first production. Its first runs are the `139` pilot leg and one `135`
    stat replica beyond b50 (§6).
- **An estimator fix is a new code version** (Joseph: both fixes are tested in parallel, and the decision is due
  Friday). It has no saved reference on either definition.
  - It gets its own validation package (§7): C-REPEAT on every writer, every internal control, and a DECLARED
    comparison with the unfixed result, which is a measurement, not a gate.
  - The 135 C-BIND evidence still binds the wrapper and the capture: the hooks, the column, the side file and the
    controls. It does not bind the fixed estimator.

**What reproduction means where no saved reference exists** (every `139` member; the new `135` members above):

| control | in the reference-free mode |
|---|---|
| **C-SAMECODE** | The member's code set (above) and the wrapper and `ensemble_common` sha256s equal those of that class's PASSING 135 validation. Any other sha is refused. With an estimator fix, the reference is the fix's own validation package instead. |
| **C-INPUT** | Every input equals its pin in the definition's manifest. On `139`, each pin cites the EAVAIL139 binding receipt that made and verified it; a pin without such a receipt is refused, so the class is held. On `135`, the pins are §2's. |
| **C-REPEAT** | A declared subset is rerun at the same seed and argv, in a separate job, on ANOTHER node: one member of EVERY production node, that is every array task, plus one member per writer. So every node's output has a repeat witness. Determinism is a property of code, environment and node, and this tests each node. The pilot measures it first (§6). Every repeat must equal the first run bit for bit on the product's non-meta arrays and on its meta minus exactly the per-run fields (`check_rerun`), and bit for bit on the column and on the side file. The column and side file link to the product by `product_identity_sha256`, which is the hash of those non-meta arrays and that reduced meta. They do not link by the raw file sha256, which changes with `slurm_job` (`s5p_numerics.py:203-217`; second read 3, finding 1). The raw sha256 stays in `run.json` and `SHA256SUMS`, and C-LINK recomputes the identity from the product on disk. This is the measured determinism that C-BIND shows on 135 (`gpu-timing-20261023/REPORT.md`, K-T1 bitwise, 16 of 16). |
| **C-ANCHOR** | C-BIND on `139` for the members that U-A made (below), where U-A's recorded `code_sha256` equals the class's code set. Where it differs, the comparison is reported as a declared difference, not a gate. |
| unchanged | C-FRESH, C-F, C-FILE, C-SELF, C-FLOW, C-KEY, C-ROW, C-UNION (a) and (b), C-COMPLETE. These compare a run with itself or with its own inputs, so they need no saved reference. |

**Inputs by definition, and the cost of the missing ones:** drafted by this lane's codex-school2 read (`drafts/E139-inputs.txt`, gpt-6.2-sol, high, read-only, at
`37167905`). The director's codex lane TASK-2 is the binding report and replaces this summary when it lands.

**139.57 MeV references that already exist.** Binding U-A fetched products on the 139.57 inputs, with sha256s in `docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/npz.manifest.txt` (not committed as npz):
- the central unfold `lane4/out/o5/data_b-_j-.npz` (`5beac1b5…`, line 47);
- the 50 `data_b<k>_j<100+k>.npz` set-A replicas among lines 3–58, which also hold the lanes' background dumps;
- the CV control `S1_CV.npz` (line 60), which is a control and not a roster member, and seven universe pilots
  (lines 61–63, 65–68).

**The 139 background dump.** U-A's eight lanes wrote background dumps with FIVE distinct sha256s (lines 2, 13, 24, 35,
46, 53, 59, 64; 24 = 46 and 35 = 53 = 59). They differ only in the dumper's elapsed `seconds` in meta
(`nd-unfolding/s5c_dump_bkg.py:106`), which the writers then record (`bkg_dump_sha256`).
- A U-A member's C-BIND uses ITS lane's dump, the one its product's `bkg_dump_sha256` names.
- Every `139` member with NO U-A reference uses ONE designated dump: lane 4's `d1ea28f5…` (line 46), the O5 central's.
  It is named in `inputs-139.sha256`, and it must have an off-scratch copy before the `139` production.
- Members with no U-A reference are accepted under C-SAMECODE, C-INPUT, C-REPEAT and the unchanged controls.

| class | 139.57 inputs | state at `37167905` |
|---|---|---|
| central, stat, seeds | A1 `of_inputs_5d_v2.npz` (`3fcf34c2…`) and a U-A background dump | EXIST (binding 1 run 2, U-A). Seeds and the other 168 universes wait on S1 admission and step 2b |
| universes | A1, `bank_v2/cv.npz` (`a91ada46…`), `bank_detector_v2`, the flux-universe ROOT | EXIST (binding 1) |
| laterals | `lat_<E>_v2.npz` × 10 | WAIT on binding 2, which is signed but has not run |
| C_resp, run periods | `mp1_<v>_v2.npz` × 11, `lat_P<X>_v2.npz` × 4 | WAIT on P's revision, then U-B |
| F0 s5e / `s5n_pseudo` | the base pair, plus re-mapped truth ratios for the deformed rows | ratios WAIT on a separate binding |
| A7 `s5p_nullexp` | the base pair and banks, plus rebuilt A9 hypothesis grids | grids WAIT on O1, which is deferred |
| pv-ladder L-5D-PV | A1/B5 and new `pvl-ratio/1` JSONs | WAIT on order 3 and step 2k |
| LL5D | the world loader's inputs: F1 ratios, pins, clip-prep, flux table | WAIT on Option F and a new binding |
Search: binding 2 not run, OI-210 status row @ c891aac0fe631e882af61b73f867592ed3d45715 — `state/v2-20261130/eavail139/open-item/OI-210-EAVAIL139-LABEL135-REBUILDS.md:28` "Not run: binding 2, a P revision, 2b, 2d, 2h, 2j, 2k, order 3, orders 4-5"

So on `DEF=139`, only the data classes central, stat, seeds and universes have inputs today. Every pseudo-experiment
class waits on bindings that are not yet declared. This sets what "production on 139.57 by 2026-12-09T20:00Z" can
cover. The draft's cost lines are EST from analogues: P's revision ≈ 1.2–2.0 CPU node-h, plus 4–12 lane-h of code,
reads, mutants, CI and fetch before the GO. Binding 2 ≤ 2.18 CPU node-h (RECORDED cap). TASK-2 prices the rest.

## 1. The unfoldings: roster, entry point and invocation, by class

**The rule** (director's ruling 3): each class binds its producer's entry point and a single-member invocation. The
capture hooks (pass-through wrappers on `s5c_unfold.unfold` and `omnifold_nn_core.omnifold_loop`, the EVW5D pattern,
`evw5d.py:550-575`) are installed INSIDE the process that runs the unfold, never in a parent.
- A launcher that runs the unfold in a subprocess is not wrapped. Its child's command is the invocation.
- Where the product meta lacks the full argv, the argv comes from the committed task table named below.
- Each member's roster source is a committed file. A member missing from it is not run, and C-COMPLETE (§5) checks
  the class against that frozen roster. <!-- absence-ok: a design rule for future runs, not a claim that a result is missing -->

**The binding detail** is `drafts/B-roster.txt`: codex-school2, gpt-6.2-sol, high, read-only, at `36639531`, reviewed
by this lane. Its six citations were re-checked: `s2-num-tasks.tsv:10`, `s5p_numerics.py:177-181`,
`s1/tasks-prod.tsv:2`, `fd_ct_period_inputs.py:309-324`, `pvl_unfold.py:114-117` and the f0b row-4 range. Per class it
gives:
- the roster source;
- the entry point and the process to hook;
- one member's exact argv and its source line;
- whether meta holds the argv;
- the hook counts;
- the skip-or-refuse behaviour on an existing output;
- `xtrue_flat`;
- the path fields in meta.

The summary below cites that table. "Hooks" are the counts of `s5c_unfold.unfold` / `omnifold_loop` per member.

| class | members | roster (committed) | process that runs the unfold, which is hooked | hooks | `xtrue_flat` |
|---|---|---|---|---|---|
| central | 1 | `SHA256SUMS.central:1` | `s5p_numerics.main`, in-process | 1 / 1 | no |
| stat, set A | 50 now; 2,000 after the pilot (Joseph) | b1–b20 `s1_assembly/SHA256SUMS:257-276`, b21–b50 `SHA256SUMS.cstat:1-30`; argv from `state/s5p/s2-num-tasks.tsv:6-15`, ONE pair kept per run | `s5p_numerics.main` | 1 / 1 | no |
| seeds | 80 | `s1/tasks-seed.tsv:2-9`; products `s1_assembly/SHA256SUMS:177-256` | `s5p_numerics.main` | 1 / 1 | no |
| universes | 175 | `s1/tasks-pilot.tsv:3-9`, `s1/tasks-prod.tsv:2-17`; products `s1_assembly/SHA256SUMS:2-176` | `s5p_universe.main` | 1 / 1 | no |
| laterals | 10 | `state/s5p/s3-latunfold-tasks.tsv:2-11`; products `s1_assembly/SHA256SUMS:277-286` | `s5p_numerics.main` | 1 / 1 | no |
| C_resp | 11 | `fd/receipts-ct/preserve/INVENTORY.sha256:23-33`; argv reconstructed from `mp1_s1_tables.py:51-58` and `mp1/s1-receipts/verify/unfold_verify.json:3-47` (the literal `unfold-all.tsv` line is not committed) | `s5p_numerics.main` | 1 / 1 | no |
| run periods | 34 | `SHA256SUMS.cpl:5-38`; `fd/receipts-ct/5b/5b-inputs-steps.tsv:6`, `5b-periods-steps.tsv:2-34` | the CHILD `s5p_numerics.main` that `fd_ct_period_inputs.py:309-324` launches by subprocess; its FILES come from `run/inputs/check_<P>.json` (`fd_ct_period_inputs.py:271-291,316-324`), and its other flags from `fd/receipts-ct/5b/5b-*-steps.tsv` | 1 / 1 | no |
| F0 row 1, s5e assessment | 120 | `SHA256SUMS.f0b:23-142`; `state/s5e/cand-assess-tasks.tsv:2-9,14-29` | `s5e_candidate.main`, which installs R and calls `s5n_pseudo.main` in-process (negweight-refined) | 1 / 1 | yes, half B |
| F0 row 2, Stage 0c GiBUU | 20 | `SHA256SUMS.f0b:1-20`; `5d-design-20261023/stage0/tasks-0c.tsv:5-9` | the same | 1 / 1 | yes, half B |
| F0 row 3, PV closure and floor | 2 | `SHA256SUMS.f0b:21-22`; `pv-ladder/tasks.tsv:30-31` | `pvl_unfold.main` inside the guarded step of `sbatch_pvl.sh:71-83` | **0 / 1** | yes |
| F0 row 4, A7 `f4` | 80 | `SHA256SUMS.f0b:8466-8545`, the half-MC products only; argv from `s3r-f4*-tasks.tsv`, `s3v-f4-tasks.tsv` | `s5p_nullexp.main` | 1 / 1 | yes |
| F0 rows 5–6, A7 calibration and power | 7,176 + 1,147 | `SHA256SUMS.f0b:143-7318`, `:7319-8465` (the retained members); argv from `state/s5p/prod/tables/{cal,pow}-*.tsv`, one seed per run | `s5p_nullexp.main` | 1 / 1 | yes |
| model spread | 6 = the 2 closures (same digests as row 3) + 4 data-prior unfolds | `SHA256SUMS.pvl_products:13-18`; `pv-ladder/tasks.tsv:26-31` | `pvl_unfold.main` | **0 / 1** | closures only |
| LL5D | 454 null roles + 1,200 toys + 8 extras | `fd/receipts-ll5d/hpss-u/run/cluster/manifests/SHA256SUMS.{null_roles,toys,extras}` | `ll5d_b.main`, then `run_unfold`, in the producer process | 1 / 1 | all but 100 `stat` and 4 `control` |

**The frozen roster file** for every class is `release-finegrid-20261207/RELEASE-MANIFEST.tsv` (sha256
`c4b08f33001a0370cde594863b0084668afd89205c0e3c064d24bbd142bc4a4b`): its `fine-grid unfold` rows by `ensemble`. Its
counts equal the table above class by class (central 1, set A 50, seeds 80, universes 175, laterals 10, C_resp 11,
C_PL,5D 34, F0 8,545, model spread 6, LL5D 454 + 1,200 + 8). The data wrapper refuses a member whose name and
reference sha256 are not in it (`nd-unfolding/ensemble/ensemble_data.py`, branch `writer/ensemble-data-20261207`).
The 1,950 added stat replicas need a new frozen roster, named before their array.

**Rules that follow** (they are bound with §5's controls):
- **A fresh output.** Every writer either skips (`s5p_numerics`, `s5p_universe`, `s5n_pseudo` range mode, `s5p_nullexp`,
  `ll5d_b`) or refuses (`pvl_unfold`, the period launcher) an existing output. So every run uses a fresh `--out`, and
  C-FRESH requires the observed hook counts.
- **One member per run.** A task line that lists several members (pairs, seed ranges, items) is cut to ONE: the pair
  or item kept, or the seed range `k:k`.
- **Process boundaries.** The run-period launcher's subprocess is not wrapped; its child is. `pvl_unfold` has no
  `s5c_unfold.unfold` call, so its wrapper hooks `omnifold_loop` alone (0 / 1).
- **The roster versus the task tables.** The member sets are the RETAINED products in the manifests above, not the
  submitted task tables. F0 row 4's tables also hold quarter-MC partners and NuWro reruns, and the 277 recovered A7
  products do not overlap `SHA256SUMS.f0b`, as the B draft found. A task table supplies argv only.
- **Deduplication.** The model spread adds 4 unique reruns beyond F0, so the deduplicated total is 10,211.
- **LL5D's pins bind literal paths and mtimes** (limitation-resolver, checked at `fd_1b_toys.py:157-164`).
  - `check_pins` runs before every item. It requires `pins["bank"] == str(--bank)` and
    `pins["detector_dir"] == str(--detector-dir)`, and each pinned file's `(st_size, st_mtime_ns)` to equal the record.
  - The recorded bank and detector directories are `bank_sweep_5d_bkgaware` and `s5p-20260926/bank_detector`, both
    among the 36 protected paths.
  - So the bound `ll5d_b` can neither read the originals (protected) nor a staged copy at another path (refused).
  - **The director's ruling (2026-12-07, about 23:25Z): route (i).** New pins on staged copies (CFS set 3 or tape),
    bound as a tier3-design amendment to the LL5D binding.
    - Every pinned file's CONTENT sha256 must equal the old pin's. Only the path and `mtime_ns` change.
    - C-RERUN still compares the digests.
    - The product meta records `pins_sha256` (`ll5d_b.py:318`), which then differs by construction. Like the lateral
      exception, C-RERUN accepts that ONE field changed, only if the new pins file lists exactly the old file set
      with equal sha256s and sizes. The evidence C-RERUN reads is limitation-resolver's `relocation.json`, written by
      its `make_new_pins.py` (old directory to new; every file's sha256 and size equal; only the paths and `mtime_ns`
      changed). Neither tool is committed yet; both are bound with the amendment.
    - **The SF1 manifest is a second literal-path binding** (second read 3, finding 3). `load_world` calls
      `load_tdw_ref`, which verifies the original SF1 manifest and looks up each GEANT file by `str(a.bank / filename)`
      (`ll5d.py:255-278,570-575`). The manifest records the protected original paths
      (`state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt:592,596,600,604,608,612`), so a staged bank
      is refused at `GEANT_Neutron_0_tdw.npy` before the array is opened (read 3's probe). The amendment must also bind
      a NEW SF1 manifest whose entries carry the re-prefixed paths and the SAME content sha256s. That is an input
      change bound in the amendment, not a meta field excluded from C-RERUN.
    - tier3-design's amendment already binds it: `LL5D-AMENDMENT-A3-NEWPINS.md` rev 4.1 §1–§4 (branch
      `lane/ll5d-newpins-amendment-20261207` at `68bd197c`; its later head `8fcbeb33` only merges main and leaves A3's
      text unchanged; neither is pushed; rev 4's agy read gave ACCEPT WITH MINOR). The
      manifest (`3a50f502…`, a list of sha256s by absolute path) is passed by `--manifest` / `--expect-manifest-sha256`.
      At run time the loader hashes the SF1 manifest itself and, against it, exactly six GEANT `tdw` arrays
      (`ll5d.py:92-94,255-278`). Its other run-time reads are hashed against their own pins (`read_pinned_npy`,
      `ll5d.py:246,281-289`), not against the SF1 manifest. So a bank file the manifest lists but no run opens, among
      the 32 GEANT and `Rvp1pi` files listed but not pinned, is caught only at STAGING (read 6, C1): A3 §4 rule 2
      requires each staged sha256 to equal the manifest's, and the receipt hashes all 733 files (701 + 32). An altered file that no run opens is still
      refused (read 5; A3 rev 4 §3). limitation-resolver's
      `make_new_pins.py` writes the new pins and the new manifest over the whole bank. The LL5D meta records no
      manifest digest, so `pins_sha256` stays the ONE meta difference (A3 §6).
    - The LL5D class stays HELD until the amendment is bound.
  - The `ll5d_b` package's first fenced, read-only step checks existence, size and mtime_ns of every pinned file,
    and the pins file's sha256.
- **The `ll5d_b` replica limit.** It refuses stat ids above 50 (`ll5d_b.py:63,254-256`, from
  `fd_1b_mc.STAT_REPLICAS`), so the held-out-tune replicas need tier3-design's amendment. tier3-design has the exact
  lines.

**Truth operands** (director's ruling 8; tier3-design's message of 2026-12-07):
- **Closure uses only members whose product holds `xtrue_flat` AND whose class makes them closure operands.** A
  product without `xtrue_flat` writes `union_xsec` only.
- **`s5n_pseudo`:** its truth is built from half B (`s5n_pseudo.py:170-186`), while the unfold receives half A. Its
  `union_xtrue` is therefore made from half B's truth rows and `xtrue_flat`, not from the unfolding's rows.
- **`s5p_nullexp`:** the same half-B construction through `s5n_pseudo.build_pseudo` (`s5p_nullexp.py:249`); the
  quarter-MC rows add their own mask (`:250-251`).
- **`ll5d_b` toys:** the truth is the toy's own clipped nature, `max(acc["wt"], 0) · r` over the denominator and flux
  (`ll5d_b.py:141-146,267-273`; computed in `fd_1b_toys.py:276-294`, reached through `fd_1b_mc.py:332-337`). Its
  `union_xtrue` uses those rows.
- **`ll5d_b` null roles** (second read 3, finding 7): STORAGE and CLOSURE ELIGIBILITY are separate.
  - **Storage:** `union_xtrue` is written wherever the product saves `xtrue_flat`, from the same truth rows the producer
    used. For `central`, `seed` and `block` that is the NOMINAL truth at T from `mc.mean_experiment` (`ll5d_b.py:239-251`;
    a `block` product keeps the nominal truth, not its universe's). For `clipmean`, it is `clipmean_experiment`'s
    (`:275-282`). `stat` saves no `xtrue_flat` (`:253-260`) and gets none. Example: `ll5d_ar23_central_T.npz`
    (`SHA256SUMS.null_roles:176`).
  - **Eligibility:** the null roles and the tune stat replicas enter C_T only (tier3-design), so none is a closure
    operand. Their `union_xtrue` exists only so that C-UNION (a) and (b) run on every stored truth histogram.
- **`pvl_unfold` closures:** the numerator is `w_truth · r` over `pass_truth` (`pvl_lib.py:261-263`).
- Each wrapper names its truth rows in its run record, and C-UNION (b) runs on `union_xtrue` with them.

## 2. Input read manifest

One row per INPUT file each writer reads, including the files named inside other inputs. The reference products are
NOT in this list; see "reproduction references" below.
"none" means that no committed record proves a verified copy off scratch. §2.1 lists those rows. Each job checks every
pin before use, and every read path is tested against the 36 `cov2d_protected_paths`.

**The list is the committed inventory:**
`docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv` (PR #1833, merged at `a9446654`, codex lane A).
It has 2,687 rows over 14 producer classes. Each row gives the reader's file:line, the path, the bytes, the sha256,
the filesystem and the off-scratch copy with its evidence. Of those rows, 2,624 have a recorded copy and 63 have none.
This declaration adds no rows to it and removes none. `inputs-135.sha256` (§0.1) is built from it, and §2.1 sorts its
63 "none" rows.

**The reproduction references** (director's ruling 5; second read 2, BF3) are listed separately from the inputs.
- Each member's reference sha256 is its row in the frozen roster, `RELEASE-MANIFEST.tsv` (`c4b08f33…`, columns
  `sha256` and `location`, §1).
- The bytes are the committed copies in `s1/readout/s1_assembly/` (set A b1–b20, seeds, universes, laterals), the
  central product on tape (`hpss:/home/j/josephrb/mnv-at-risk-20261111/central.tar`, `RELEASE-MANIFEST.tsv:52`,
  `fb5cc679…`; it has no Git copy), or the HPSS members of the manifests named per class in §1: `SHA256SUMS.{cstat,cpl,central,f0b,pvl_products}`,
  `fd/receipts-ct/preserve/INVENTORY.sha256`, and the LL5D `SHA256SUMS.{toys,null_roles,extras}`.
- A reference retrieved from tape is checked against its roster sha256 before C-BIND.

**Re-pointed inputs:**
- the lateral re-dump reads the CFS copies of the ten merged ROOT files (§8);
- every other re-pointed input is read from its restored copy, at the pinned sha256;
- EXCEPT inputs whose literal path is bound inside another sha-bound input. These keep their recorded path, staged or
  retrieved there:
  - a fine hypothesis JSON's `rho_npz.path` (`s5p_truths.py:238-242`; §5, C-BIND (ii));
  - LL5D's pins: the bank and the detector directory, at literal path and mtime_ns (`fd_1b_toys.py:157-164`; §1). The
    LL5D class is held until its route is bound.

### 2.1 Inputs with no off-scratch copy

Each of the 63 rows (inventory `README.md`, "NO OFF-SCRATCH COPY") is sorted by one question: does a RERUN in §1
read the file? Line numbers refer to `INPUTS.tsv`.

| rows | files | read by the rerun? | route |
|---|---|---|---|
| 329 | `2d-unfolding/baseline_flux/flux_integral_universes_MEFHC.root`, 6,396 B | **YES**: `s5p_universe.py:121`, universes class | **ON TAPE** (cov2d, 12-07): stage-5 tar `/home/j/josephrb/cov2d-stage5-hpss-20261207/`, sha256 `5eecae84…` equal to the pin, retrieval verified (`state/2d-closeout/cov2d-purge-audit-20261206/stage5-hpss/README.md:12,33-35`, #1831). Route: retrieve to a NEW path and check the pin. |
| 1157–1162 | `fd-ct-5b-20261030/dumps/lat_P{A,B,C}.npz` and `_bkg.npz` | **YES**: the period child `s5p_numerics.py:165-166`, through `check_<P>.json` (`fd_ct_period_inputs.py:309-324`) | **copy needed**: in cov2d's package (director) |
| 1875 | `fd-1b-staged-20261102/stage1/in/flux_universes.npz` | **YES**: `fd_1b_mc.py:393-396` when `--flux-table` is given (LL5D) | **ON TAPE**: purge-audit B tar, sha256 `cdc3da78…` equal to the pin, 12,996 B (`state/2d-closeout/cov2d-purge-audit-20261206/protected-hpss-20261206T171351Z/hpss-stdout.txt:30-38`). Route: retrieve to a NEW path and check the pin. |
| 1878–1879 | `ll5d-gate-2-{ar23,g18}-20261110/gate-*.clipprep.npz`, 535,686,808 B each | **YES**, for the 4 `clipmean` extras only: `ll5d_b.py:275-278` (`SHA256SUMS.extras`) | **ON TAPE**: B′'s stream tar `/home/j/josephrb/cov2d-protected-stream-20261206/` (`state/2d-closeout/cov2d-purge-audit-20261206/stream-list.json`, both at 535,686,808 B; run rc 0, hashverify OK, 8,027 members equal to the list by name, size and order: `state/2d-closeout/cov2d-purge-audit-20261206/protected-stream-20261206T181015Z/hpss-stdout.txt:13,37-42`). That list has no per-member sha256, so the retrieval checks the inventory pins `c567183d…` and `76154b20…`. Route: retrieve to a NEW path. |
| 778–797 | `s5p-20260926/lateral/lat_*_{0,1}{,_bkg}.npz`, 20 files | YES, `s5p_numerics.py:165-166`, but the files were DELETED on 09-27 (§8) | **no copy possible: re-dump** from the CFS merged ROOT files (§8) |
| 767–777 | `mp1/s1/merged/runEventLoopOmniFold_5D_MEFHC_{species}_{m1,p1}.root` and `_zero.root`, 11 files, ≈ 4.84 GB each | NO: only the dumper reads them (`s5p_input_dumps.py:155`). C_resp's rerun reads the 22 `lat_*.npz` dumps, which are in the 3b HPSS tar (`fd/receipts-ct/preserve/INVENTORY.sha256`) | no copy needed while the dumps hold |
| 327 | `runEventLoopOmniFold_5D_MEFHC_universes_full_bkgaware.root`, 171 GB | NO: only the detector dumper reads it (`s5p_input_dumps.py:79`) | source on CFS, rebuild (director: the twelve per-playlist sources, `DECISION-20261101-joseph-eventloops-copy-to-cfs`) |
| 1199 | `runEventLoopOmniFold_5D_MEFHC.root` | NO on `135`: only the background dumper reads it (`s5c_dump_bkg.py:58`) | no copy needed for the rerun. A COPY EXISTS on HPSS by name and size (codex lane B; `state/2d-closeout/preservation-20261014/outputs/hsi_ls_lR.txt:67`, 4,825,716,683 B). The HPSS object's sha256 is unrecorded, so a retrieval checks the inventory pin `b6d2651c…` |
| 1164–1166, 1175, 1177, 1179, 1181 | `nn_P{A,B,C}.npz`, `merged/runEventLoopOmniFold_5D_{ALL,PA,PB,PC}_zero.root` (rows 1176, 1178 and 1180 are their `.root.json` receipts, which have copies) | NO: read only by the period CHECK step (`fd_ct_period_inputs.py` `run_check`), not by `run_unfold` | no copy needed for the rerun |
| 800–803, 1908–1911 | RE-1 `of_inputs_{3d,4d}.npz`, `bkg_{3d,4d}.npz`, `p3.npz`, `p4.npz` | NO: the roster's pv-ladder members are the `L-5D-PV` rung (`pv-ladder/tasks.tsv:26-31`), and the 3D/4D files feed the other rungs and `pvl_ratios.py:89,94` | no copy needed for the rerun. Rows 801 and 803 (`p3.npz`, `p4.npz`) HAVE sha-verified laptop copies (codex lane B; `state/re1-3d4d-fetch-20261129/landing/shasum-c.txt:1-2`, `landing/MANIFEST.tsv:3-4`), a storage class outside the inventory README's three |
| 1912–1916 | `pv-ladder-20261024/gates/{F,J2,J3,J4,J5}.ok` | NO: launcher markers (`sbatch_pvl.sh:34`); the wrapper calls `pvl_unfold.main` itself | no copy needed |

**For the director:** 4 groups (10 files) are READ. Of those, the flux ROOT file, `flux_universes.npz` and the two
clip-prep files are ON TAPE (cov2d). They need no CFS copy: a job that needs them on disk RETRIEVES them to a new path
and checks the pin, so the protected originals are never read. The six run-period dumps are in cov2d's package. The 20 s5p lateral npz are read but can only be
re-dumped. The other 33 rows are not read by any rerun (63 = 10 + 20 + 33). On `DEF=139`, row 1199's
`runEventLoopOmniFold_5D_MEFHC.root` IS read: U-A's background dumps are made from it.

**Codex lane B's review of the 63 rows** (`~/codex-lane-b/REPORT-1.md`, relayed by the director on 2026-12-08; not
committed in this PR). It confirms 60 rows as none and finds 3 copies: row 1199 on HPSS, and rows 801 and 803 on the
laptop (table above). Its 40 sampled copy rows check out. The director corrected two of its "none" verdicts on main.
Rows 1878–1879 are members of B′'s tar (`stream-list.json`), and row 329 is in the stage-5 tar (#1831). Both are
already routed above.

**Its omission list** (1,751 paths: 74 under 5B, 1,677 under LL5D), sorted by the same question.
- **The products themselves.** These are the 1,662 LL5D `ll5d-unfolds-r2` products (`SHA256SUMS.{null_roles,toys,extras}`)
  and the 34 5B unfolds (`B/unf/...`, `SHA256SUMS.cpl`). They are this campaign's C-BIND REFERENCES, listed in §2
  apart from the inputs, and they enter neither `inputs-135.sha256` nor this table.
- **The gate, control, readout and pilot steps' operands.** These are the 5B `truth_*.npz`, `fd_ct_5b_{precheck,control}.json`,
  `fd_ct_period.json`, `s2_precheck.sh` / `s5_control.sh` operands and `runEventLoopMC_*.root`, and LL5D's staged
  `s1_assembly.npz`, `cmodel_5d.json`, `h2_definition.json`, the null and gate JSONs, `pilot-lanes.tsv` and the
  procedure-control references. Their readers are `fd_ct_periods.py` (the 5B precheck, control, gate and readout, whose
  docstring at `:1-12` says so), `ll5d_b.py:388-392` (`clipcheck`), `:484-490` (`setup`, called by `null_step` and
  `readout`), `:653-678` (`readout`), and `ll5d_ctl.py`.
- **None of these steps is rerun here.** §1's member process is the single unfold, `fd_ct_period_inputs.py`'s child
  for the periods and `ll5d_b.main`'s item run for LL5D, so their operands are not inputs of this campaign.
  <!-- absence-ok: a scope rule, sorted by reader; not a claim that a file is missing -->
- **A later step that reruns a readout or a control** on the union grid declares its own read list. These rows are
  its starting point.
- **Where the review lists an operand of the single unfold itself** (`check_<P>.json`'s files, the world loader's
  pins), it is already in `INPUTS.tsv`. The 5B entries were checked by codex lane B's literal-path comparison against
  the class rows (`REPORT-1.md:141`). This lane has not re-checked all 1,751 paths; the `inputs-135.sha256` build
  (§0.1) re-derives each class's read set from its entry point and refuses an unlisted read.

## 3. Output format

### 3.1 Rows and keys (director's ruling 1)

**One kinematics table PER INPUT DIGEST.**
- Each table holds `entry`, the five truth coordinates, `fine_index`, `reco_partner` and `w_prior`: EVW5D's layout
  (`EVW5D-DECLARATION.md` §2).
- `entry` is EVW5D's key: the row's index in that npz's `MCgen`, over its `pass_truth` rows in order
  (`evw5d.py:25,185-189`). It is not an ordinal, so the existing central column (EVW5D attempt 2) keeps its key.
- Each weight column is keyed to its OWN table's `entry` and carries that table's digest. There is no event map across
  dumps.
- Classes that read the central npz (`07fccc1a…`) share the central table: the central result, the stat replicas, the
  seeds and the universes, whose bank is aligned to the central npz by `s5p_universe.check_alignment`.
- The laterals (10 dumps), C_resp (11 dumps) and the run periods (4 dumps: ALL, PA, PB, PC) each get one table per
  dump.

**The price:** 25 extra tables, each at most the central's 1.2154 GB, so at most 30.4 GB (EST, `receipts/arith/`).

**The coordinates that define the union bins** are the table's own truth coordinates, the npz's float32 values
(EVW5D's `truth_*`). `s5p_numerics`' jitter (`s5p_numerics.py:79-86,183-191`) belongs to the jitter study and is not
in the stored rows.

### 3.2 Weight columns (data classes only)

- **Content:** one column per unfolding, `w_unfolded = wpush · w_truth`, the expression the driver histograms
  (`s5c_unfold.py:135-145`), over its table's rows. It is stored in a plain uncompressed `np.savez`.
- **dtype: float32** (Joseph), pinned in the column's meta (`dtype`) and read back. A read refuses a column whose
  array dtype differs from its meta's.
- **Header (C-ROW):** `n_rows` and `entry_sha256`, the sha256 of the table's `entry` as uint32 LE; `definition`,
  `input_npz_sha256` and `table_sha256`, which C-ROW requires equal to the table's on every read. Also
  `row_set_sha256`, and `product_identity_sha256` (C-LINK).
- **Size** (`receipts/arith/`): a column is 0.1314 GB in float32 (0.2628 in float64). At N = 2,000 the
  2,000 + 311 = 2,311 columns take 303.7 GB in float32 (607.3 in float64), plus at most 31.6 GB of tables.

### 3.3 The union-grid histogram (every product)

- **The grid:**
  - pT edges {0, 0.07, 0.075, 0.15, 0.25, 0.325, 0.33, 0.4, 0.47, 0.475, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5},
    17 bins;
  - our p∥ edges, 16 bins, which are also the published ones;
  - the three hadronic axes kept on their fine edges (7 × 7 × 6).
  That is 79,968 cells, 0.640 MB in float64 per array.
- **The file, for every writer** (agreed with limitation-resolver): a SIDE file
  `<writer out>/ensemble-union/<product stem>.union.npz` beside the untouched product. The subdirectory keeps a glob
  of the product names from matching it. Data columns go in `<writer out>/ensemble-columns/<stem>.w.npz`.
  - Members: `union_xsec`; `union_xtrue` where the product holds `xtrue_flat`; `union_edges_0..4`; and `meta`.
  - The meta holds `ensemble-union/1`, `definition`, `product_identity_sha256` (the product's non-meta arrays and its
    meta minus exactly the per-run fields, `ensemble_common.product_identity_sha256`), the fine and union
    `edges_sha256`, `input_npz_sha256` and `table_sha256` where the writer has them, and the code sha256 of the wrapper
    and `ensemble_common`. The raw product sha256 is in `run.json` (second read 3, finding 1).
  - It holds NO per-run field (job, host, timing) and no control verdicts. Those go in the run record. So C-REPEAT can
    compare a side file bit for bit.

**DEFINITION: a projection of the existing extraction, not a new extraction on MINERvA's edges.**
- Each row carries its PARENT fine cell's factor φ_f = xsec_flat_f · vol_f / Σ_{rows r′ in f} w_r′. φ_f contains the
  parent's completeness, its flux per pT bin, the target count and the exposure. Both slivers of a split pT bin
  therefore get the parent's factors.
- The union cell of a row comes from `s5e_trace.flat_index` on its table's truth coordinates with the union edges. That
  is the estimator's own binning convention, last edge inclusive.
- `union_xtrue` uses the same formula with the experiment's truth rows, truth weights and `xtrue_flat`. It is written
  wherever the product saves `xtrue_flat`. The truth rows are named per producer in §1; for `s5n_pseudo` they are
  half B.
- **Laterals: LL5D's BOUND law, carried to the union grid** (second read 3, finding 6). Endpoint minus central is NOT
  the law. With endpoints 8 and 14 and central 10, the bound shifts are ±3, while the endpoint deviations are −2 and
  +4 (read 3's example).
  - The bound law (`LL5D-DECLARATION.md:159,274-279`; `fd_1b_score.py:160-177,249-257`): Δ_b = U x(endpoint 1) −
    U x(endpoint 0), each endpoint rescaled by its own X01 factor for MINOS (`fd_1b_score.py:174-176`). It is
    transferred to T in relative form, Δ_b(T) = Δ_b ∘ (X̂_T / f). A toy's x̂ = (U x_raw + Σ_b s_b Δ_b(T) / 2)(1 + 0.014 z),
    with that toy's drawn s_b = ±1 and z.
  - **The sign the surrogate uses is LL5D's, not the endpoint order** (tier3-design, 2026-12-08; V2-F2D rev 12 §3.4).
    The bound call passes `rm["deltas"]`, which `remade` rebuilds from S1's block B = ¼ Δ_b Δ_bᵀ: k = the FIRST index
    of the maximum of diag B, as `numpy.argmax` takes it (`ll5d_b.py:447`), v = B[:, k] / √B_kk, `rm["deltas"][b]` = 2v
    (`ll5d_b.py:445-449`). So the shift is ε_b Δ_b, with ε_b = sign(Δ_b[k]) ∈ {+1, −1} on the PROJECTED 16-cell
    difference Δ_b = U₁₆ Δ_b^∪; on the union input that is the sign of (U₁₆ Δ_b^∪)[k]. U₁₆ is applied once, never
    twice. For a nonzero block, 2 B[:, k] / √B_kk = sign(Δ_b[k]) Δ_b (read 6, A1). A band with B_kk = 0 contributes
    zero. For a band whose endpoint-order pivot is negative, the unsigned form would shift the same toy the OPPOSITE
    way, and C-LAT and ¼ ΔΔᵀ would both
    still pass. All five pivots of the bound 135 inputs are positive (read 5), so today the two forms agree.
  - **The transfer factor is the central UNFOLD at T, not the truth** (tier3-design, 2026-12-08). The bound call passes
    `rm["X_T"]` (`ll5d_b.py:613`), and `X_T = _cells(unfolds, truth, "central", ["T"], U)[0]` (`ll5d_b.py:431`): the
    role-`central` item-`T` product, projected. `fd_1b_score.surrogate`'s docstring says "x_T one truth", but the
    bound operand is that estimate. f is S1's central data result (`fd_1b_score.py:154`).
  - **tier3-design's decision: transfer AFTER projection,** at the resolution of the binning being graded, not cell by
    cell on the union grid (`V2-F2D` §4.4, v_b ∘ g with g = X̂_T / F at each binning). For a binning B with matrix
    U_B (the 16 cells, or MINERvA's published bins from the union grid):
    X̂_B = (U_B x_raw^∪ + Σ_b s_b ε_b (U_B Δ_b^∪) ∘ (U_B x̂_T^∪ / U_B f^∪) / 2)(1 + 0.014 z).
    - Δ_b^∪ = x^∪(endpoint 1) − x^∪(endpoint 0), each the endpoint unfold's own `union_xsec`. For MINOS, EACH endpoint
      is rescaled BEFORE the difference: endpoint 1 by `scale[1, p]` and endpoint 0 by `scale[0, p]`, with p the union
      cell's PARENT fine pT bin (`s1_assemble.x01_scale`, `pt_index`). Scaling the difference instead is wrong: equal
      endpoints with scales 1.1 and 0.9 give a shift, not zero (read 5).
    - ε_b is the sign above, frozen from S1: the sign that makes ε_b U₁₆ Δ_b^∪ / 2 equal S1's v_b = B[:, k] / √B_kk.
      It is recorded per band. Every surrogate that uses ε_b, on any binning, uses that frozen per-band value: this
      per-band binding is the sign RULE (read 6, B1). A vanished band (B_kk = 0) contributes zero.
    - x̂_T^∪ is the `union_xsec` of the LL5D role-`central` item-`T` product; f^∪ is the central data product's
      `union_xsec`; s_b and z are the toy's recorded draw.
  - **So this campaign STORES the ingredients,** not one x̂^∪ vector: the endpoints' side files (Δ_b^∪ is formed from
    them), the central-at-T side file, the data central side file, and each toy's own side file. Its meta, in the
    product, holds s_b and z.
  - **C-LAT, on every lateral pair:** each union cell's Δ_b^∪ × volume, summed into its parent fine cell's reporting
    cell, reproduces `fd_1b_score.lateral_deltas`' Δ_b to ≤ 1e-12 relative. That holds because C-UNION (a) re-sums
    each endpoint and the X01 factor is constant inside a parent. ¼ Δ_b Δ_bᵀ then reproduces S1's `lat:` block as
    there. C-LAT stays on the endpoint-ordered difference, so it cannot see the sign. The sign is held by the
    per-band binding of ε_b above; C-SURR checks the 16-cell sum (read 7).
  - **C-SURR, a GATE:** at B = the 16 cells, X̂_B from the union ingredients, with ε_b, reproduces the reference
    `fd_1b_score.surrogate(X_raw, draws, rm["deltas"], s1["f"], rm["X_T"])` on the same toy, called exactly as
    `ll5d_b.py:613` calls it, to ≤ 1e-12 relative. C-SURR checks the 16-cell SUM, so it does not prove each band's
    sign: two wrong signs can cancel in the sum (bands with identical 16-cell shifts and opposite draws), while their
    shifts on the published bins still differ. The sign is held by the per-band binding above (read 6, B1).
    tier3-design reports that its grader (`v2_f2d_grade.py` at `0ff18125`, V2-F2D control 5 (c)) tests a
    negative-pivot band: ε = −1 passes and ε = +1 is refused. This lane has not run that test. <!-- absence-ok: names which test this lane ran; the test is tier3-design's record, not a missing result --> C-SURR runs on a toy's
    product, its recorded draw, the named side files and the bound S1 inputs; the toy's and the side files'
    identities are enforced by C-BIND and C-LINK, not by C-SURR (read 6, B2). The per-toy 1e-12 is a PREMISE that the
    pilot package verifies: input errors of 9e-13 at C-UNION (a) can compose to
    about 5e-12 after the shift (read 5). If the pilot measures more, the bound is re-declared before production, not
    widened at grading. The premise is declared verified only when all four union ingredients exist: the toy's side
    file, the central-at-T side file, the data central side file and the side files of all ten lateral endpoints
    (the director's ruling, 2026-12-08; §6). A cellwise union-grid transfer may be kept as a LABELLED diagnostic only; it is not LL5D's
    law.
  - The surrogate's code is bound with tier3-design's `ll5d_b` wrapper and its `V2-F2D` packet.

**CAVEAT (director, 2026-12-07).** The split of a parent cell between its two slivers is exact only if completeness,
and the flux factor, are uniform inside the parent fine cell. C-UNION (a) cannot see this, since it checks pair sums.
What the closure test on MINERvA's edges then tests:
- **For pseudo-experiments,** `union_xtrue` is built with the same φ construction, so the unfolded result and the truth
  share the approximation. The closure comparison is like for like.
- **The DATA projection onto MINERvA's edges** keeps the caveat, as `proj5d-published-20261207/README.md` states.

**OPTION, not the default: sliver-level completeness.** The data unfoldings' own operands would compute completeness
on the union grid: `ofin` from `w_prior` and `denom_nd` re-binned on the union pT edges. `denom_nd` is a fine-grid
array in the npz: (14, 16, 7, 7, 6), measured on the central constants.npz. The dumper makes it with `histnd` from the
merged ROOT file's `mc_truth_denom` tree (`s5p_input_dumps.py:169`). Re-binning it at the slivers therefore needs one
re-read of that tree per input with the union pT edges: a dump-sized job, about 12 min each by the lateral pilot's
record, not a new event loop. The option's cost is that read per distinct input (26 inputs), plus a control that the
union denominator re-sums to the fine `denom_nd`. The default is to state the caveat.

## 4. Compute and the job plan

**The account** (director): the GPU account, `m3246_g`. The CPU account had 86.4 node-h at the 12-05 read
(20,000 − 19,913.6, the 12-05 iris receipt), against ≈ 264 CPU node-h for the pseudo-experiment reruns. `m3246_g` had
19,607.3 (180,000 − 160,392.7: `state/v2-20261130/eavail139/binding-u1/receipts/submit-ua-20261206/iris.txt:4`).
Node-hours do not drive choices.

**Rates.** All are proxies until the pilot measures each writer on the GPU account.
- **Data unfold, on a GPU node's CPUs, packed 4 × 32:** 0.028559 GPU node-h at seconds_unfold, 411.25 s median.
  The step wall is 507–528 s (`state/gpu-timing-20261023/REPORT.md:22-23,29-30,70`; K-T1 bitwise, 16 of 16).
- **A7 `s5p_nullexp`, CPU:**
  - production: 207.899 CPU node-h for 8,323 kept products = 0.0250, timeout waste included
    (`state/s5p/campaign-state.json:531`);
  - the complete recovery phase B: 6.435 for 277 = 0.0232 (`RECORD-20261006-s5p-lost-seed-recovery-resolution.md:108-114`,
    `campaign-state.json:591`).
- **LL5D `ll5d_b`, CPU:** 50.357 node-h of sacct elapsed for 1,649 products = 0.0305
  (`fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`). The toy's median seconds_unfold is 890.4 s (n = 1,198).
- **Not yet timed:** writing a weight column or a union side file.

**EST totals at the data proxy** (`receipts/arith/`):
- (A), N = 2,000: 2,310 captures = 66.0 GPU node-h at seconds_unfold, 81.3–84.7 at step wall.
- Held-out-tune replicas: 2 × 2,000 = 4,000 unfolds = 114.2, or 140.8–146.7 at step wall. Their `union_xsec` side
  files take 2.56 GB.
- (B): 10,211 digest-deduplicated reruns = 291.6, or 359.5–374.4 at step wall, if the data proxy held. No GPU-account
  rate for these writers is on record; the pilot measures it.
- The coverage toys that draw every block (Joseph) are an added family. They are priced in their own §7 package.

These are throughput figures, not reservations.

**The reservation budget** is set after the pilot, per writer: the measured step elapsed × (members + repeat
witnesses), ÷ lanes per node, × 1.25 padding, plus the measured write time, at the occupancy the arrays will have. The
repeat witnesses are one member per array task plus one per writer (§0.1, C-REPEAT), so an array with few members per
task carries a large share of repeats (second read 3, finding 8).

**The job plan,** fixed after the pilot:
- one array per class, one GPU node per task, 4 lanes × 32 CPUs;
- each task's wall is the pilot's measured per-member elapsed × items × 1.25, under the queue limit;
- the concurrency cap is set by the director.

**At the submit gate:**
- `iris`, with the remaining `m3246_g` node-h printed against the reservation;
- the scratch and CFS quotas against the output size;
- the go is refused if either is short.

## 5. Controls

Per precision, the bounds (director's ruling 7):

| stored dtype | C-F, 16 cells | C-F, per non-zero fine cell | C-FILE | C-SELF | C-FLOW |
|---|---|---|---|---|---|
| float32 (default) | ≤ 1e-9 rel | ≤ 1e-6 rel | column read back equals the in-memory float32 array bitwise, dtype pinned | a SECOND code path, EVW5D's row contributions (`evw5d.py:161-176`): each stored row's 1e4 w / (c_f · flux_f · N · POT) summed into its reported cell, with no `histogramdd` and no extraction, against the reference's 16 cells ≤ 1e-9 (second read 2, BF4) | `bincount` against `histogramdd` of the same stored column ≤ 1e-12 |
| float64 | ≤ 1e-14 rel (EVW5D's F_RTOL) | ≤ 1e-12 rel (EVW5D's FLOW_RTOL) | EVW5D's, bitwise | the same row-contribution path ≤ 1e-14, plus the re-histogrammed result bit for bit | EVW5D's, ≤ 1e-12 |

The float32 bounds are 32× and 18× the measured float32 effect: 3.08e-11 on the 16 cells and 5.50e-8 per fine cell
(`receipts/f32/`). The float64 per-fine-cell bound is 1e-12 because a per-row re-sum in another order gives 2.83e-14
(writer-premise receipt).

<!-- absence-ok: the controls table states refusal rules for future runs, not claims that results are missing -->
| control | what | on FAIL |
|---|---|---|
| **C-FRESH** | The wrapper refuses an existing `--out`. The writer is OBSERVED to run: the hook counts are the declared ones (§1), and the product file is created after the run's start, at a path that did not exist. This guards against `s5p_nullexp.py:311-314` and `ll5d_b.py:308-311`, which skip an existing output. | STOP, no side file or column |
| **C-BIND / C-RERUN** | The re-made product's non-meta arrays equal the reference product's bit for bit, with dtype and shape (the reference is the committed or archived copy named in §2). The meta must be equal after removing exactly the per-run fields (`slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`, `peak_rss_kib`) and after one of two treatments of each path field that records an input. **(i)** It is mapped by a per-writer RELOCATION table, from the exact saved spelling to the rerun spelling: the data writers' `bank` and `flux_universe_file`. **(ii)** It is excluded from the comparison ONLY where the same meta records that input's sha256 and the sha256 is compared: `s5p_nullexp` `hypothesis.path` and `alternative.path` beside their `sha256` (`s5p_nullexp.py:343-346`), and `pvl_unfold` `ratio_file` beside `ratio_sha256` (`pvl_unfold.py:190`). The saved metas use three prefixes for these paths (limitation-resolver's census), so an exact string match would test the path, not the input. A file whose sha256 is bound keeps its embedded paths, for example a hypothesis JSON's `rho_npz.path`. So the file it names must be staged at that path or retrieved to it, and its digest is checked by the writer. Precedents: the A7 recovery, 16/16, which also checked distinct files and the new job id (`campaign-state.json:579`); the LL5D rc-129 rerun (`fd/receipts-ll5d/bulk/README.md:89-95`). **For the lateral class only,** `input_npz_sha256` and `bkg_dump_sha256` may differ, as declared in §8. | that class stops, reported unrepaired |
| **C-DRIFT** | C-BIND / C-RERUN and C-F run on the GPU account's nodes at the production packing, on the weights in the stored dtype. | as C-BIND |
| **C-F, C-FILE, C-SELF, C-FLOW** | the table above | the column is not accepted |
| **C-KEY** | (1) The column's `row_set_sha256` equals the hash of the CAPTURED unfolding's own `pass_truth` rows, not of the table (`ensemble_data.py`, `168c614b`). (2) The ORDERED association: the stored column equals the captured per-row `wpush · w_truth`, cast to the stored dtype, row by row. That catches a permutation anywhere, including within one fine cell, which per-cell sums cannot see (second read 2, BF4). (3) The fine-cell sums of the stored column against the captured histogram, ≤ the C-F fine-cell bound. | the column is not accepted |
| **C-ROW** | On every read, against the table it is read with: `n_rows` and `entry_sha256` against that table's `entry`; `definition` and `input_npz_sha256` against that table's meta; `table_sha256` against that table file's sha256 (`ensemble_common.check_row`, `a3626e38`). Equal entries are not enough: the `139` patch can change truth E_avail and keep the selected rows (`eavail139_patch.py:989-997,1029-1035`; second read 3, finding 4). | the read is refused |
| **C-LINK** | Each column and side file carries `product_identity_sha256`. At write, the wrapper recomputes it from the product as read back from disk and checks the side file's (`ensemble_common.check_product_link`, `a3626e38`). The class verifier (§7 item 6) recomputes it for every column and side file. | the side file or column is not accepted |
| **C-LAT** | For each lateral endpoint pair, the union-grid Δ_b^∪ re-sums to the bound 16-cell Δ_b (§3.3). | the lateral union shift is not accepted |
| **C-SURR** | At the 16 cells, the projected-then-transferred surrogate from the union ingredients, with LL5D's sign ε_b, reproduces `fd_1b_score.surrogate` called with `rm["deltas"]` as `ll5d_b.py:613` calls it, per toy, to ≤ 1e-12 relative, a bound the pilot verifies (§3.3). It checks the 16-cell sum; the sign rule is §3.3's per-band binding of ε_b (read 6, B1). Its inputs' identities are C-BIND's and C-LINK's (B2). | that toy's union closure is not accepted |
| **C-UNION (a)** | For each sliver pair [0.07, 0.075)+[0.075, 0.15), [0.25, 0.325)+[0.325, 0.33) and [0.47, 0.475)+[0.475, 0.55), and every unsplit pT bin: the union histogram × volume, summed over the pair, equals `xsec_flat · vol` (and `xtrue_flat · vol`) bin by bin over (p∥, E_avail, q3, W), to ≤ 1e-12 relative. It holds for ANY row weights, and a constant factor cancels in φ_f; only the within-cell shape of the row weights reaches the union histogram (limitation-resolver). So (a) tests that the two indexings agree, and C-UNION (b) and C-IDX carry the weight. | the side file is not accepted |
| **C-UNION (b)**, on EVERY side file | A SECOND code path sums the rows directly into MINERvA's 14 pT bins × p∥ × the three hadronic axes. Its per-row weight is φ_f · w recomputed from the captured rows, not from the side file. This is compared per hadronic cell with the side file's projection onto the same bins, to ≤ 1e-12 relative. It runs for `union_xsec` and for `union_xtrue` with the producer's named truth rows. A δ moved between two slivers changes two different published bins, so it fails here. | the side file is not accepted |
| **C-COMPLETE** | Every member of the class's FROZEN roster (§1) has its done marker, product, side file and, for (A), its column, each verified against the class manifest. A member outside the roster is refused. It is a CLASS-level check, made by the class verifier (a §7 package tool), not by a member's wrapper; the pilot runs it on its own roster (§6). | the class is incomplete; never filled by substitution |
| **C-IDX** (limitation-resolver) | The rows' fine index (`s5e_trace.flat_index`) reproduces `np.histogramdd`'s unweighted count in every fine cell, exactly. Since φ_f is defined so that the union re-sums, C-UNION (a) on its own mainly tests that the two indexings agree; C-IDX tests the fine indexing against an independent binning. | the side file is not accepted |
| **C-READBACK** (limitation-resolver) | The side file and the column are checked as read back from disk against the product as written on disk, not against the arrays held in memory. | the side file is not accepted |
| C-PINS, C-GRID, C-ENTRY | EVW5D's, unchanged | as EVW5D |

**The per-run field list is bound ONCE, outside this declaration** (the director's ruling of 2026-12-08). The
inputs revision's PRE-PILOT PIN MANIFEST binds, per writer and role, the comparator: exactly the six per-run fields
above (`slurm_job`, `slurm_step`, `seconds_load`, `seconds_unfold`, `refinement.seconds`, `peak_rss_kib`), the path
treatments (i) and (ii), the lateral exception and, for `ll5d_b`, A3's `pins_sha256` pair. It is never widened after
(`v2-fine2d-closure-20261207/DECLARATION.md:441,480-484`, branch `lane/v2-fine2d-closure-declaration-20261207` at
`3cd54545`; LL5D A2 rev 4.2 §4 and A3 §6 cite it). This section's six are that list's content.
`ensemble_common.PER_RUN` must equal it: the manifest pins `ensemble_common`'s sha256, and a mismatch is refused.
Each of the six must be present on both sides of a comparison or on neither: a rerun may change a per-run VALUE,
never add or drop its key (A3 §6; V2-F2D control 9 (a); the director's ruling, 2026-12-08). `ensemble_common.check_rerun`
refuses a key present on one side only (branch `writer/ensemble-rerun-presence-20261208`, tier3-design's report).

**Premise evidence on real inputs** (writer-premise receipt, laptop, central weights): C-UNION (a) 2.74e-14;
C-UNION (b) against the proj5d per-row projection 6.55e-14 over 205 bins; C-F float32 5.50e-8 per fine cell and
3.08e-11 on the 16 cells; C-ROW refuses a wrong digest.

## 6. The pilot: its own small binding (director's ruling 6)

**Members:** one member of EVERY writer, and of every branch of the data writers, each on the GPU account, each into
a fresh `--out`, at the production packing (4 lanes × 32 CPUs on one GPU node). Every member also runs a second time
in a separate job on ANOTHER node, for C-REPEAT (second read 2, BF5).

| # | writer | member | reference | branch it tests |
|---|---|---|---|---|
| 1 | `s5p_numerics` | `data_b1_j101` (set A; `s2-num-tasks.tsv:6`, cut to `1:101`) | committed, `s1_assembly/data_b1_j101.npz` `95a9f09c…` | data, code set `9d7c1232` |
| 2 | `s5p_universe` | `S1_2p2h_0` (`s1/tasks-pilot.tsv:5`) | committed `6f2d72b5…` | model universe, code set `7ad8ca0f` |
| 3 | `s5p_universe` | `S1_Flux_0` (`tasks-pilot.tsv:3`) | committed `17e87273…` | the flux reader; its ROOT file retrieved from tape (§2.1 row 329) |
| 4 | `s5p_universe` | `S1_MinosEfficiency_0` (`tasks-pilot.tsv:8`) | committed `cddecf18…` | the detector `--weights-dir` and `*_denom_nd.npy` (`s5p_universe.py:86,221`) |
| 5 | `s5p_nullexp` | one A7 calibration seed of a FINE (F) hypothesis, F0 row 5 | HPSS f0b | the embedded `rho_npz.path` (`s5p_truths.py:238-242`); half-B truth |
| 6 | `s5n_pseudo` via `s5e_candidate` | one F0 row-1 product | HPSS f0b | half-B truth |
| 7 | `pvl_unfold` | `L-5D-PV_e_closure_nuwro` (`pv-ladder/tasks.tsv:31`) | HPSS pvl_products | a CLOSURE, so `union_xtrue` from `pvl_lib.py:261-263` is tested |
| 8 | `ll5d_b` | `ll5d_ar23_toy_all_4761060` | HPSS LL5D | a toy with `union_xtrue` from its nature. HELD with the LL5D class until its input route is bound (§1); the LL5D pilot part |
| 9 | `ll5d_b` | `ll5d_ar23_central_T` | HPSS LL5D | a null role whose `union_xtrue` is the nominal truth at T (§1). The same LL5D pilot part |

**Controls on every member:** C-FRESH, C-DRIFT, C-BIND or C-RERUN, C-UNION (a) and (b), C-IDX, C-READBACK and
C-REPEAT. The data members also run C-F, C-FILE, C-SELF, C-FLOW, C-KEY and C-ROW, with member 1 in both dtypes.
**C-COMPLETE** runs on the pilot's own frozen roster of members 1–7 (with the LL5D part, also members 8–9, the `135`
data central and §8's ten endpoint re-unfolds).

**The LL5D pilot part: its sequencing and its added members** (the director's ruling, 2026-12-08). C-SURR's union
ingredients (§3.3) are the toy's side file (member 8), the central-at-T side file (member 9), the data central
product's side file (f^∪) and the side files of all ten lateral endpoints (Δ_b^∪). Members 1–9 make neither of the
last two, and the endpoints' dumps exist only after §8's re-dump. So:
- the LL5D pilot part (members 8–9) runs AFTER §8;
- §8's ten re-unfolds (§8 (iv), `s5p_numerics`) run under the data wrapper, so they write the endpoints' side files;
  they are the lateral class's capture;
- the `135` data central `data_b-_j-` joins as a member, by C-BIND against its tape copy (`RELEASE-MANIFEST.tsv:52`);
- C-SURR's 1e-12 premise is declared verified only when all four ingredients exist;
- the grading-relevant pilot outputs stay sealed until the bind (the director).

**The final same-code pilot** (the director, 2026-12-09). The binding validation, and production's C-SAMECODE
reference, is a final pilot run after the reference-free changes to `ensemble_data.py` and `ens_capture.py` merge. It
reruns every class whose code changed, and the reference-free leg below. C-SAMECODE needs a passing validation of the
same class AND role. `pvl_unfold` serves two classes, so the final pilot adds two members, and every `pvl_unfold`,
`s5p_nullexp` and `s5n_pseudo` attempt names its class (`--class`; limitation-resolver's table
`repilot-lr-20261209/tables/final-members.json`):

| # | writer | member | reference | class |
|---|---|---|---|---|
| 5, 6, 7 | as above | as above | as above | `closure and coverage (F0, 8,545)` |
| 7b | `pvl_unfold` | `L-5D-PV_e_closure_nuwro` again (`pv-ladder/tasks.tsv:31`) | HPSS f0b, `fff9030e…`, 188,455 B (`fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.f0b:21`) | `model spread` |
| 7g | `pvl_unfold` | the data-prior unfold `L-5D-PV_e_genie_mec` (`pv-ladder/tasks.tsv:27`, role data), with the ratio `prep/ratios/L-5D-PV/genie_mec.json` `8d0e0f42…` (`nd-unfolding/pv-ladder/prep-SHA256SUMS:21`) | HPSS `mnv-rsn-inputs-20261111/pvl_products.tar`, member `L-5D-PV_e_genie_mec.npz` `bdff9193…`, 95,841 B (`fd/referee-sensitivity-20261111/hpss/run-20261112/manifests/SHA256SUMS.pvl_products:15`, `stat.pvl_products.tsv:15`) | `model spread` |

- `genie_mec.json` on pscratch has no receipt. The final pilot's login checks it with `stat` before the submit.
- Both tables run in one job, and LANES = 4 spans both. Wave 1 is `m1-float32`, `m2`, `m3`, `m4`. Wave 2 is
  `m1-float64`, `m5`, `m6`, `m7`. Wave 3 is `m7b`, `m7g`. Limitation-resolver re-derives the wall for three waves
  against the 1.5 h limit from the measured wave times.
- C-COMPLETE runs on the final pilot's roster, members 7b and 7g included.
- DIR-RULING-F0-ROLE-1220 (2026-12-20): C-SAMECODE is per (writer, role). Member 5 validates `s5p_nullexp` in role null (F0
  rows 5–6). F0 row 4 runs `s5p_nullexp` in role expectation (`--expectation`), so the re-validation adds m4e,
  `f4_genie_cv_half_s970000` (`SHA256SUMS.f0b:8466`), in that role.

**What follows the first pilot's failure** (the director, 2026-12-09). Jobs `62899491` and `62899492` ran no member:
the data wrapper's read guard refused a plain read of its own deploy under `/pscratch` (receipts:
`pilot-run-20261208/rerun-20261209T100829Z/`, `fetch-20261209T101112Z/`).
- `ensemble_data.py`'s allowed read roots come from the package: the output root, the wrapper checkout, the producer
  clone and each declared input root. cov2d confirmed in writing that the input-stage namespace
  `/pscratch/sd/j/josephrb/ensemble-stage-20261208` overlaps none of its protected paths. Any other `/pscratch` or CFS
  read still needs `O_NOATIME`.
- A static check runs before the guard: every path the attempt names must lie inside those roots, both as written
  and with symlinks resolved. Python's audit hook never sees a file that ROOT's C++ code opens (the flux ROOT file),
  so this check is what covers those reads.
- Before the members' measured wave times feed the 12-11 decisions, ONE combined re-pilot job runs both tables
  (members 1–7) at the fixed code, re-pinned.
- Every submit package, this one included, first runs a smoke under the debug QOS. The smoke is the real sbatch
  script with the real argv, running the table step and one member per wrapper kind, with a time limit of at most
  30 min, in a fresh namespace, at the SAME merge commit as the submit. Its receipt must show rc 0 before the submit
  gate passes (Joseph, through the director).
- Every submit also gets a status check scheduled for its start plus 10 minutes.

**The reference-free pilot leg** is a separate small package, after the wrapper's reference-free mode is bound (§0.1):
- the U-A central `data_b-_j-` and one U-A set-A replica, by C-BIND on `139`, each with its own lane's background dump;
- one member with no U-A reference, by C-REPEAT and the unchanged controls;
- on `135`, one stat replica beyond b50 (`data_b51_j151`), the reference-free mode's `135` path (second read 3,
  finding 5).

**What it measures:** each writer's GPU-account seconds_unfold and step elapsed, the time to write a column and a side
file, and the peak RSS.

**The verdict:** PASS only if every control passes. A FAIL stops the campaign before any array, reported unrepaired.

**Joseph's precision check:** if member 1's 16 cells change under float32 beyond C-F's 1e-9, the campaign stores
float64.

## 7. Later fenced packages, each with its own GO

1. **The arrays:** (A) by class, then (B) by class, after the pilot's PASS, with rates re-derived from it.
2. **Verification:** a second reader re-derives the 16 cells and the published-grid projection from the stored columns
   and the side files, by its own code. This applies to the (A) classes, which store a column. A (B) class stores no
   column. For each (B) member the second reader re-derives the 16 cells, and the fine-cell sums, from the side file
   and the product. It reports the writer's own capture-time C-UNION (b) verdict as attested by the writer, not
   re-derived. That verdict is read from the member's committed done marker and run record and bound to the same
   product and side file digests and the same `product_identity_sha256`. Its record marks the member `side-only`.
   (Erratum, revision 4.7, the director's ruling of 2026-12-11. Revision 4.6 asked for the projection of every member.
   A (B) member's projection cannot be re-derived from its stored files: a mass moved between the two pT slivers of
   one fine cell changes two published bins and leaves the product and the side file's fine-cell sums unchanged. Only
   the captured rows, which are not stored, can see it. Read 1 of `second-reader-20261211/`, BLOCK. Storing the (B)
   rows, or re-running a sample of captures, was not bought.)
3. **The copy:** to CFS, through a cov2d-reviewed copy tool on a dtn or compute node (the director's ruling,
   2026-12-09, option (c); ens-build builds the tool),
   never a login × CFS read. Then to HPSS by streamed `tar | hsi put`, with a manifest and a retrieval check.
   (Erratum, revision 4.6: revision 4.5's line 667 read "through the tracked remote stage
   (`ibucov_f_remote.py:73,112`)"; that stage is not the copy route.)
4. **The read-set fence:** each job's reads are tested against the 36 `cov2d_protected_paths` before its connect; END
   goes to cov2d.
5. **The wrapper's reference-free mode** (§0.1), for every member with no saved reference: `139`, and the new `135`
   stat replicas, tune replicas and coverage toys. Its tests and a read come first, then the reference-free pilot leg
   (§6).
6. **The class verifier** that runs C-COMPLETE for a class against its frozen roster and manifest (§5).
7. **An estimator fix's validation** (§0.1), if Joseph's Friday decision adopts one.
8. **The LL5D input route** (§1, route (i)): new pins and a new SF1 manifest on staged copies, with equal content
   digests, as an amendment by tier3-design; the union-grid lateral surrogate and C-LAT (§3.3) with its `ll5d_b`
   wrapper (C-LAT, C-SURR). Then, after §8, LL5D's pilot part (§6: members 8–9, the `135` data central and §8's ten
   endpoint re-unfolds; the director's ruling, 2026-12-08).
9. **The coverage-toy family** (Joseph): an added family after the base reruns, with its own roster and price.

## 8. The lateral re-dump: its own small step, before the lateral class

**Why it is needed.** The ten lateral-endpoint dumps were removed by a recorded cleanup on 2026-09-27
(`state/s5p/campaign-state.json:263,294-295`), which says "reproducible from the committed omnifiles".
- The A7 HPSS manifest (`state/s5p/archive/SHA256SUMS-s5p-archive-20261006.txt`, 10,612 lines) has no `lateral/`
  member.
- The directory was empty on 10-30 (`fd/receipts-1b/stage1/cluster-reads.out:12-15`) and on 11-29 (the survey
  `raw.tsv:2797`).

**The source:**
- the CFS copy of the 10 merged `active_*.root` files (`state/2d-closeout/stageB/diagnostics/copy/copy.log:2-8`,
  "SHA256 MATCH: 10 active + 2 npz");
- `s5p_input_dumps.py lateral` with the task lines of `state/s5p/s3-latdump-tasks.tsv` (nine endpoints) and
  `state/s5p/s2-dump-tasks.tsv:3` (BeamAngleX_0), each with its omnifile re-pointed to the CFS copy;
- `--cv-npz`, which is `of_inputs_5d.npz` (`07fccc1a`);
- `--mcfile`: the original dumps passed none (`state/s5p/s3-latdump-tasks.tsv`, `state/s5p/s2-dump-tasks.tsv:3`),
  so they read its default, `s5p_input_dumps.py:202`, `$P/MINERvA-OmniFold/2d-unfolding/baseline_flux/runEventLoopMC_MEFHC.root`.
  That file is `state/ensemble-inputs-inventory-20261207/INPUTS.tsv:733`: sha256 `d40aea69…`, with an off-scratch
  copy on CFS. The re-dump uses that file (the director's ruling, 2026-12-09). It is NOT §2.1 row 329's
  `flux_integral_universes_MEFHC.root`. (Erratum, revision 4.5: revision 4.4 said "the baseline flux ROOT file,
  re-pointed to its recovered copy (§2)".)

**The binding test.**
- **(i)** The dump's own CV checks, which compare the measured data and the flux (`s5p_input_dumps.py:164-166`).
- **(ii)** The SIGNAL npz carries no path or elapsed time (`:171-177`), and a test NumPy save gave a fixed ZIP
  timestamp. So its new sha256 may equal the committed pin in `s3-latunfold-tasks.tsv`: that equality is measured and
  reported, not presupposed. If equal, it binds the signal npz directly.
- **(iii)** The BACKGROUND npz records the omnifile path and elapsed time (`:179-184`), so its sha256 is expected to
  differ. It is bound by (iv).
- **(iv)** Each endpoint is re-unfolded by `s5p_numerics` at the latunf argv, with `--expect-*-sha256` set to the new
  digests. Its `xsec_flat` and `shape` must equal the committed copy of that lateral unfold (`s1/readout/s1_assembly/`)
  bitwise. This is the lateral class's C-BIND, so the class's capture run can be this same run.

**Cost (EST).** 10 dumps × 12 min (`campaign-state.json:247`) = 2.0 task-h, ≈ 0.5 node-h at four lanes. The 10
re-unfolds are ≈ 0.29 GPU node-h at the data proxy. The dumps' outputs need ≈ 12 GB of scratch. Staging the 10 CFS
`active_*.root` inputs to scratch needs up to 539 GB more: `copy.log:2` records the CFS copy as 539 GB, and that copy
also holds 2 npz (`:6`, "10 active + 2 npz"). (Erratum, revision 4.5: revision 4.4 gave ≈ 12 GB only.)

## 9. Record conflict, corrected by erratum

`FD-1B-DECLARATION.md:99` says "Re-dumping would need new event loops". `campaign-state.json:295` and the surviving
merged files say otherwise. This PR adds `FD-1B-DECLARATION-ERRATUM-1.md`. The bound declaration is not edited; its
sha256 `07d0e0b6…` still matches `FD-1B-BINDING.md:7`.

## 10. Decisions this leaves, with defaults

| decision | whose | default |
|---|---|---|
| float64 instead, if the pilot's 16 cells change beyond 1e-9 | rule of §6 | float32 otherwise |
| the sliver-level completeness option (§3.3) | director | not done; caveat stated |
| the held-out-tune replicas, 2 × 2,000, in this campaign | director | yes, `union_xsec` only (no truth operand) |
| the restore route for each §2.1 "none" row | director / cov2d | that class is held until a verified copy exists |
| LL5D's input route (§1) | director: DECIDED (i), new pins on staged copies; tier3-design binds the amendment, including the new SF1 manifest | the class is held until it is bound |
| the union-grid lateral transfer's resolution (§3.3) | tier3-design: DECIDED (2026-12-08), transfer after projection at each graded binning, with the central unfold at T | C-SURR is a gate |

## 11. Second reads: findings and answers

### Second read 1 (codex-school, at `f792d67f`)

| finding | answer |
|---|---|
| 1, row key | §3.1: one table per input digest; C-KEY; C-UNION (b) |
| 2, shifted edges | §5: C-UNION (b) on every side file, per hadronic cell, with the truth operand per producer |
| 3, driver | §1: entry point, single-member invocation and hooks in the unfolding process, per class |
| 4, inputs | §2: the per-writer read manifest, with embedded paths |
| 5, off-scratch | §2 and §2.1: per-file records, or "none"; the committed lateral, seed and universe copies are the references |
| 6, rerun conditions | §5: C-FRESH, the relocation table, the lateral exception; §6: every writer, production packing |
| 7, precision | §3.2 and §5: dtype pinned and read back; bounds per precision for all four controls |
| 8, roster | §1: frozen roster per class; truth operands; `ll5d_b`'s replica limit is tier3-design's amendment |
| 9–10, arithmetic | `receipts/arith/`: 10,211 deduplicated reruns; proxies labelled; reservation rule in §4 |
| 11, attributions | `DIRECTIONS-20261207.txt`; full digests in the f32 receipt; the remote-stage tool cited |
| 12, erratum and §8 | §8 corrected: both task tables, the actual CV checks, the signal digest measured rather than presupposed |

### Second read 2 (agy, gemini-4-hydrogen-xhigh, at `cd0fa2dc`): findings and answers

Read 2 also marked read 1's findings 1, 2, 4, 6, 7, 8 and 9 PARTLY. Each remainder is one of the items below.

| finding | answer |
|---|---|
| BF1, `DEF=139` with no reference | §0.1: the wrapper's `139` mode is a bound revision (§7 item 5) with a `139` pilot leg (§6). C-REPEAT now covers one member of EVERY production node, plus one per writer. `definition` and `input_manifest_sha256` go into every meta in that mode. |
| BF2, code identity; U-A background dumps | §0.1: code identity is per reference, measured from the committed metas, with a CODE_PIN deploy per code-record set. C-SAMECODE and C-ANCHOR are per member, and an estimator fix gets its own validation (§7 item 7). The U-A background-dump lines are corrected (five digests over eight lanes, from the dumper's `seconds`, `s5c_dump_bkg.py:106`). One designated dump serves members with no U-A reference. `S1_CV` is named as a control. |
| BF3, references; embedded paths | §2: the references are listed apart from INPUTS.tsv, by the roster's sha256 and the HPSS manifests. Embedded literal paths (`rho_npz.path`, LL5D's pins) keep their path, and LL5D is held (§1, §10). |
| BF4, C-SELF circular; C-KEY self-referential | §5 and the wrapper at `168c614b`: C-SELF is EVW5D's row-contribution path in both dtypes. C-KEY hashes the captured `pass_truth`, and its ordered row-by-row comparison catches a within-cell permutation. C-READBACK is its own control. C-COMPLETE is a class-level verifier (§7 item 6). C-UNION (a)'s limit is stated (§5). |
| BF5, pilot coverage | §6: C-REPEAT on every member. A detector universe (`--weights-dir`), the Flux member and a pv-ladder CLOSURE (`union_xtrue`) are added. C-COMPLETE runs on the pilot roster. LL5D is its own pilot part, and the `139` leg is its own package. |
| NB1, period argv; truth operands | §1: the period files come from `check_<P>.json` and the other flags from the 5b step tables. Truth operands are added for `s5p_nullexp`, the `ll5d_b` toys and the `pvl_unfold` closures. |
| NB2, §2.1 counts | §2.1: 33 rows are not read (63 = 10 + 20 + 33). The period ROOT rows are listed one by one (the `.root.json` rows 1176, 1178 and 1180 have copies). Row 1199 is read on `DEF=139`. |
| NB3, arithmetic | `receipts/arith/`: the tunes' side files (2.56 GB) and the step-wall ranges for the tunes and (B). §4: `m3246_g` 19,607.3 (12-06 iris). The coverage toys are priced in their own package. |

### Second read 3 (codex-school, gpt-6.2-sol, high, at `60eb6d82` and writer `168c614b`): findings and answers

Read 3 marked read 2's BF1, BF2, BF3, BF5 and NB1 PARTLY, and BF4, NB2 and NB3 ANSWERED. Each remainder is one of the
items below. Its earlier attempts on agy (Gemini quota) and Grok (free-plan limit) are in `read-3/attempts/`.

| finding | answer |
|---|---|
| 1, C-REPEAT compares bytes that change between jobs | §0.1 and §3.3: the side file and the column link by `product_identity_sha256` (non-meta arrays plus meta minus exactly the per-run fields). The raw sha256 is in `run.json`. C-LINK recomputes the identity (§5). Writer `a3626e38`, with a test that two products differing only in `slurm_job` link equally and any other change does not. |
| 2, the historical deploy lacks the wrapper's dependencies | §0.1: a pinned WRAPPER checkout, with the CODE_PIN producer clone passed as `--producer-repo`. No overlay on an old commit. |
| 3, the SF1 manifest binds the old bank path | §1: the LL5D amendment also binds a new SF1 manifest, with re-prefixed paths and the same six content sha256s, as an input change. |
| 4, C-ROW accepts the wrong table | §5 and writer `a3626e38`: C-ROW requires the table's `definition`, `input_npz_sha256` and file sha256. There is a test with equal entries and two tables. |
| 5, no reference-free path for new 135 members | §0.1, §6 and §7 item 5: the reference-free mode covers every member with no saved reference on either definition, and its pilot leg includes `data_b51_j151`. |
| 6, the lateral surrogate's law | §3.3: LL5D's bound law (endpoint difference, X01 for MINOS, relative transfer by the central unfold at T, ±½), applied after projection at each graded binning (tier3-design's decision). C-LAT checks Δ_b^∪ against the bound 16-cell Δ_b, and C-SURR gates the 16-cell surrogate at 1e-12. |
| 7, null-role truth | §1: `union_xtrue` is stored wherever `xtrue_flat` exists (nominal truth at T for central, seed and block), and storage is separate from closure eligibility. |
| 8, the reservation omits repeats (non-blocking) | §4: the budget counts members plus repeat witnesses. |
| 6, after read 3 | tier3-design (2026-12-08), endorsed by the director: the transfer is by the central UNFOLD at T, applied after projection at each binning; C-SURR is a gate (§3.3, §5). |
| read 2 NB1 remainder, the truth citation | §1: `fd_1b_toys.py:276-294` through `fd_1b_mc.py:332-337`. |
| read 2 BF3 remainder, the central reference | §2: the central product is on tape (`RELEASE-MANIFEST.tsv:52`), not in Git. |
| read 2 BF5 remainder, LL5D pilot numbering | §6: the toy is member 8, the null role member 9. |

### Delta read 6 (codex-school2, gpt-6.2-sol, high, over `36070f82..94564ffe`): NO BLOCKER, five non-blocking

Under the director's review cap this was #1842's last read. Its notes bound as `read-6/DISPOSITIONS.txt` with #1842;
revision 4.3 folds them in. The report's five notes (`read-6/codex/report.txt`: A, B twice, C, D) are
dispositions A1, B2, B1, C1 and D1 in that order. Delta read 7 (`read-7/codex/report.txt`, codex-school, over
`8dc25e38..27690bf1`) found NO BLOCKER in revision 4.3; its two notes that ask for text are applied
(`read-7/DISPOSITIONS.txt`).

| disposition | answer |
|---|---|
| A1: the pivot's operand; k is the first maximum | §3.3: ε_b = sign(Δ_b[k]) on the projected 16-cell Δ_b, or the sign of (U₁₆ Δ_b^∪)[k]; U₁₆ once; k as `numpy.argmax` takes it. |
| B1: "a negative pivot fails C-SURR" is too strong | §3.3, §5: C-SURR checks the sum; the per-band sign binding is the rule; tier3-design's grader test is reported, not run here. |
| B2: what C-SURR's inputs are, and who enforces their identity | §3.3, §5: C-BIND and C-LINK. |
| C1: only the SF1 check covers exactly six `tdw` files | §1: other run-time reads are hashed against their own pins; an unopened listed file is caught at staging. |
| D1: "the other five confirm" is broad | §11, read 5: the writer fix and the 18-test count are this lane's laptop record, not read 5's. |

### Delta read 5 (codex-school2, gpt-6.2-sol, high, over `68951809..ebb37a1a`): NO BLOCKER, nine non-blocking

The director asked for this delta read of the text read 4 did not see. Its four notes that ask for text are applied in
revision 4.2. The other five confirm the change. Read 5 left the writer fix and its 18-test count unverified. Read 4
ran 16 tests at `a3626e38`. The 18 at `2f85e7ce` were run by this lane on the laptop; their record is the writer
branch's ci_local run before its push (read 6, D1). `read-5/QUEUED.txt` lists the four as queued at the read head.

| note | answer |
|---|---|
| C-SURR's reference must be LL5D's sign-fixed `rm["deltas"]` | §3.3, §5: ε_b is bound, and C-SURR calls the reference as `ll5d_b.py:613` does. The pivot rule is `ll5d_b.py:445-449`; QUEUED.txt's citation of `fd_1b_score.py:176` was wrong, since that line is the unsigned difference (tier3-design). |
| the X01 rescale per endpoint, before the difference | §3.3. |
| the per-toy 1e-12 is not implied by the input tolerances | §3.3: a premise the pilot verifies; re-declared before production if not met. |
| the 32 listed-but-unpinned bank files are not hashed at run time | §1: they are checked at staging by A3 §4 rule 2 (rev 4.1, `68bd197c`). |
| V2-F2D rev 11's read (tier3-design): the unsigned Δ_b^∪ in §3.3 shifts a negative-pivot band the wrong way | §3.3: the signed form ε_b Δ_b^∪, worded as tier3-design proposed; C-LAT is unchanged. |

### Second read 4 (agy, gemini-4-hydrogen-xhigh, at `68951809` and writer `a3626e38`): READY, three non-blocking

Read 4 marked read 3's findings 1–8 and read 2's remainders ANSWERED. It reran the wrapper's 16 tests and a
split-checkout probe. Grok stopped first on its free-plan limit (`read-4/attempts/`). §3.3's lateral transfer changed
after this read, by tier3-design's ruling (above); read 4 saw the earlier, cellwise form.

| finding | answer |
|---|---|
| 1, `input_manifest_sha256` in §0.1 against §3 and the wrapper | §0.1: required only in reference-free outputs; the 135 mode is identified by `input_npz_sha256`, `table_sha256` and C-BIND. |
| 2, straight-to-139 without a 135 validation of the class's code set; the code-set table's omissions | §0.1: such a class first passes one 135 C-BIND member of its own code set, as a fenced step, or it is held. The table is a sample, and the other classes' sets are read from their references. |
| 3, no split-checkout test; `check_row` compares missing digests | Writer `2f85e7ce`: `check_row` refuses any missing or malformed digest, and new tests cover the separate `--producer-repo` pins and module origins (18 tests). |

## Receipts

- `receipts/f32/`: `f32_effect.py` (full sha256 pins), `f32-console.txt`, `f32-rc.txt` (rc 0), `SHA256SUMS`.
- `receipts/arith/`: `arith.py`, `arith-console.txt`.
- `read-1/`: the second read's report, prompt and command record.
- `read-2/`: second read 2. `agy/` holds the report, prompt and command record of the run that answered. `attempts/` holds the
  two codex runs that stopped on usage limits (codex-school out of credits; codex-school2 at its usage limit).
- `read-7/`: delta read 7 (codex-school, NO BLOCKER) of revision 4.3: report, prompt, command record, stderr tail and
  full stderr sha256; `DISPOSITIONS.txt`.
- `read-6/`: delta read 6 (codex-school2, NO BLOCKER): report, prompt, command record, stderr tail and full stderr
  sha256; `DISPOSITIONS.txt`, folded into revision 4.3.
- `read-5/`: delta read 5 (codex-school2, NO BLOCKER): report, prompt, command record with the packet's sha256s, stderr
  tail and full stderr sha256; `QUEUED.txt`, the notes as queued at the read head.
- `read-4/`: second read 4 (agy, READY). `agy/` holds its report, prompt, command record and stderr; `attempts/` the Grok run
  that stopped on its free-plan limit.
- `read-3/`: second read 3. `codex/` holds the report, prompt, command record, the reader's stderr tail and the full
  stderr's sha256. `attempts/` holds the agy run (Gemini quota, rc 3) and the Grok run (free-plan limit) that stopped
  first.
- `drafts/`: the research draft behind §1 (codex-school2, gpt-6.2-sol, high, read-only), with its prompt and command
  record, reviewed by this lane. §2 cites the merged inventory (#1833) in place of this lane's own input draft.
- `DIRECTIONS-20261207.txt`.
