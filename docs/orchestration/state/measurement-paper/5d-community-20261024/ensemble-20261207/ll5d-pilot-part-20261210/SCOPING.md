# The LL5D pilot part: scoping record (ens-build, 2026-12-10)

The director ruled on 2026-12-10 that ens-build builds the LL5D pilot-part package and that limitation-resolver (LR)
does the binding owner read. This record answers the director's four scoping questions before any code is written.
It authorizes no run.

All paths below are relative to `ensemble-20261207/` unless they start with `nd-unfolding/` or `docs/`. Line numbers
are at main `3f3f0ad8`.

## Scope

The pilot part has these members (`ENSEMBLE-DECLARATION.md` §6, lines 631–632 and 639–647):
- member 8, `ll5d_b`, the toy member named at line 631;
- member 9, `ll5d_b`, `ll5d_ar23_central_T`;
- the `135` data central `data_b-_j-`, by C-BIND against its tape copy (`RELEASE-MANIFEST.tsv:52`, declaration line
  646).

It uses §8's ten endpoint re-unfolds as inputs; it does not re-run them. C-SURR's 1e-12 premise is declared verified
only when all four union ingredients exist (lines 500–507).

## (1) Are run 3's main products the side files C-SURR needs?

**Yes for the ten endpoint side files, on the code and on the receipts.** They are only one of C-SURR's four
ingredients.

- **What C-SURR needs.** For Δ_b^∪, each endpoint unfold's own `union_xsec` (declaration lines 476–479). The side file
  form is `<writer out>/ensemble-union/<product stem>.union.npz` (lines 432–441). Its members are `union_xsec` and
  `union_edges_0..4`, plus a meta with `ensemble-union/1`, `definition`, `product_identity_sha256`, both edges'
  sha256, `input_npz_sha256`, `table_sha256` and the code sha256s. It holds no per-run field.
- **What the producer writes.** §8's main pass runs `ensemble_data.py --writer s5p_numerics` in reproduction mode
  against each endpoint's reference (`lateral-redump-20261209/run_latredump.py:558-565`).
  - `ensemble_data.union_controls` (`nd-unfolding/ensemble/ensemble_data.py:867-899`) builds `union_xsec` with
    `common.union_histogram` from the reproduced product's `xsec_flat`. It writes the meta above with
    `schema = common.SCHEMA_UNION` (`:873`, which is `ensemble-union/1`, `ensemble_common.py:31`) and no per-run
    field.
  - It reads the file back, then runs C-UNION (a), C-UNION (b), C-IDX, C-LINK and C-READBACK on the bytes it read.
  - Only when every control passes is the file published under `ensemble-union/` (`:1145-1150`).
  - So the published file is the declared side file of that endpoint's own unfold, under the data wrapper. This is
    what declaration lines 644–645 require: "§8's ten re-unfolds … run under the data wrapper, so they write the
    endpoints' side files".
- **What run 3 produced** (`lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out`):
  - **Main:** ten `main/<endpoint>/product/ensemble-union/lat_<endpoint>_b-_j-.union.npz`, each with its sha256, at
    lines 246, 249, 252, 255, 258, 261, 264, 267, 270 and 273.
  - **Repeat:** ten more side files under `repeat/`, and C-REPEAT PASS (`:295`).
  - **Records:** each carries `"definition": "135"` (20 records in the file) and the C-UNION (a)/(b) control blocks.
  - **Job verdicts:** `main: PASS` (`:162`), `repeat: PASS` (`:296`).
- **What the side files do not carry.** The MINOS per-endpoint rescale, `s1_assemble.x01_scale`, is applied when
  Δ_b^∪ is FORMED (lines 476–479), not in the side file. So it belongs to the pilot part's C-SURR step, not to §8.
- **The other three ingredients do not exist yet:** the toy's side file (member 8), the central-at-T side file
  (member 9) and the data central side file. Producing them is the pilot part's work.
  <!-- absence-ok: scoping of this package's own owed outputs, not a claim about a result -->
- **Open: where the endpoint files live.** They are on pscratch, in the PW `ensemble-latredump-20261210b`. The
  package must read them there, each by its sha256 from the committed fetch, or copy them with a recorded hash.
  Which of the two is for the director to bind.

## (2) The gate the pilot part's PASS must satisfy

`ll5d-launch-20261209/run_ll5d_launch.py:233-252`, `pilot_part_gate`, reads `plan.json`
`gates.ll5d_pilot_part = {main_record, c_repeat, attempts}`. All three are required.

- `main_record`: a committed `{path, sha256}`. The JSON it names must have:
  - `schema == "ensemble-pilot-run/1"`, `pass == "main"` and `pass_all is true`;
  - an `attempts[<name>]` row for each named attempt, with `member` in `{8, 9}` (`PILOT_MEMBERS`, `:132`), `rc == 0`
    and `verdict == "PASS"`. Together the named rows must cover exactly members 8 and 9.
- `c_repeat`: a committed `{path, sha256}`. Its JSON must have `schema == "ensemble-pilot-c-repeat/1"`,
  `pass is true`, and `attempts[<name>].pass is true` for each named attempt.
- `attempts`: a list of exactly two distinct attempt names.

**Only the pilot drivers write these schemas:** `pilot-c-20261209/run_pilot_c.py:415` writes the main record and
`:454` writes `c-repeat.json` (also `pilot-20261208/run_pilot.py:408,447`). Both packages are FROZEN in
`docs/orchestration/login-pins.txt`.

**Proposal:** the new package carries a copy of `run_pilot_c.py`, with its diff against the FROZEN original committed
(the `launcher-vs-repilot.diff` precedent).
- The driver is roster-generic: `--roster` takes the exact attempt names, and each table row carries `member`
  (`run_pilot_c.py:80-100,293`).
- The data central would be a third attempt. The gate's exact-two check covers only members 8 and 9, so the record
  can hold a third attempt as long as it PASSES. Whether `pass_all` should require it is for the director.

## (3) Each plan field it feeds: measured vs EST

These are the plan fields the pilot part feeds (`plan.json`; `SET_FIELDS`, `run_ll5d_launch.py:126`). Each will be
measured on ll5d_b members 8–9 at the bound code. Today, none is measured on LL5D at the current code.

| field | what feeds it | today |
|---|---|---|
| `time_limit` | member wall of 8 and 9 (sacct ElapsedRaw) × members per task, plus overhead | EST only. The one LL5D rate on record, 0.0305 CPU node-h per member, is from an older bulk run on other code (`fd/receipts-ll5d/bulk/run/sacct-bulk-utc.txt`; ENSEMBLE §4). §8's 808/812 s medians are NOT carried: §8 runs `ensemble_data.py` / `s5p_numerics` and ll5d_b runs `ens_ll5d_b.py`, a different workload. |
| `members_per_task` | the wall above against the TL policy | derived from the wall |
| `first_time_limit` | the `first` pass (A3 §5, read-only). The pilot part does not run it. | EST. Not measured by this package. |
| `scratch_need_kib` | the measured product and side-file sizes of 8 and 9 (README "Still owed") | measured by the pilot part |
| `array_max_concurrent` | policy (the director), not a measurement | n/a |
| `reservation_node_h` | `2 × n_tasks × TL + first TL`, the driver's own floor (`run_ll5d_launch.py:217`) | derived |
| `run_tag` | a name | n/a |
| `basis` | the committed record of the pilot part's PASS | the pilot part's receipt |

**Comparability caveat.** Member 8 is a toy and member 9 a null role at T. The rerun set's 1,662 members are reruns
of LL5D products of several roles. Whether 8 and 9 bound the per-member wall of every role is UNMEASURED, and the
pilot part's record must state it.
<!-- absence-ok: scoping of a measurement this package owes (the pilot part measures it), not a claim that a result does not exist -->

## (4) NERSC cost, with its basis

All of this is EST until the pilot part's smoke measures it.

- **The shape,** following pilot-c's: one main job and one repeat job, each on ONE GPU node at the production packing
  of 4 lanes × 32 CPUs, with 3 attempts in one wave.
- **The basis:**
  - pilot-c main 62944610 ran 1336 s and repeat 62944612 ran 1342 s, in 2 member waves (the records' `wave` field)
    (`pilot-c-run-20261209/re2fetch-20261210T051040Z/s.out`, sacct lines 6 and 14).
  - The data central member is the same wrapper, writer and producer as §8's re-unfolds. That carries §8's member
    wall, 787–839 s (sacct ElapsedRaw of the member steps in `lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out`;
    README "Run 3 passed"). It is comparable for
    that reason; its input is the nominal dump rather than a shifted one.
  - The ll5d_b member wall is unmeasured on this code.
    <!-- absence-ok: scoping of a measurement this package owes (the pilot part measures it), not a claim that a result does not exist -->
- **The estimate:**
  - 2 GPU jobs × ≈ 0.4 h ≈ 0.8 GPU node-h, plus a debug smoke of at most 0.5 h. Reserve ≈ 2 GPU node-h (EST).
  - Tape: the data central's `central.tar` and the LL5D references by `hsi` at the login, as in
    `ll5d-launch-20261209/ll5d_refs.py`. The size is unmeasured.
    <!-- absence-ok: scoping of a measurement this package owes (the pilot part measures it), not a claim that a result does not exist -->
- **Calendar EST, by analogy with pilot-c:** package to GO in about 1 working day; each run's waiting time is
  unmeasured.
  <!-- absence-ok: scoping of a measurement this package owes (the pilot part measures it), not a claim that a result does not exist -->

## Dependencies the package cannot settle

- **The LL5D input route.** Members 8–9 are "HELD with the LL5D class until its input route is bound (§1)"
  (declaration line 631; route (i), line 251; item 8, lines 718–721).
  - If the `a3_binding` record (ii) is that binding, the pilot part needs (ii) first.
  - Who writes (ii) is the director's question to LR.
- **The data central's C-BIND tape copy** (`RELEASE-MANIFEST.tsv:52`): a staging step before the smoke.
- **The grading-relevant pilot outputs stay sealed until the bind** (declaration line 648). The package must not read
  them out.
