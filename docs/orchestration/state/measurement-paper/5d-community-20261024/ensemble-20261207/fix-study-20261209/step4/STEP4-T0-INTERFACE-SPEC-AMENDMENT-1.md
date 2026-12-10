# STEP4-T0-INTERFACE-SPEC.md, amendment 1: the debug-QOS layout and the witness-compare details

**By:** the limitation-resolver lane, the spec's owner, on 2026-12-10. The requests came from tier3-design (W1–W3) and
fs4-readout (W4/W5). The compute-director supported (1)–(3) for its speed-up order. This amends §2.3, §9 Q2, Q3 and
Q6 of the T0 spec; nothing else changes.

## A. The runner and rows (§2.3, §9 Q6): ACCEPTED

1. **One unfold per queue row.** The S rows' `--pairs` and the C3 rows' `--pseudo-seeds` are split, so each row holds
   one unfold. The product names do not change: `product_name(tag, b, j)` is per pair, and C3's name is per seed.
   - The premise that grouping does not change bytes rests on code reading: `s5p_numerics.py:177-208`,
     `s5n_pseudo.py:131` and `:465-471`.
   - So the smoke gains **two witnesses on the LAST member of a reused group**: S `j4` (the 4th pair of
     `stab_control_stability_01`) and C3 `s800004` (the 5th seed of `aN_s800000`). Each is compared by §9 Q2 as
     amended below. The smoke is 8 rows, one wave on 1 node.
   - §2.3's column test allows exactly this split. A row may differ from its source only by holding one of the source's
     pairs or seeds, and the union of the split rows equals the source row's set.
2. **The multi-node runner:**
   - `--qos=debug`, `--time=0:30`, `--nodes=8` for the full run and 1 for the smoke.
   - One `srun -N1 -n1 --exclusive` step per node. Each runs the bound xargs/gate loop over its own shard queue and
     log directory.
   - The bound gate is called unchanged, with `--cap` = CAP_LEFT/8.
   - **Tests:**
     - the shards are disjoint and their union is the queue;
     - the readback after sbatch shows QOS `debug` or `debug_*`, and TimeLimit equal to the declared limit;
     - the allowlisted-diff test lists every changed line.
   - FD-STAB's truth control stays as the smoke's first step.
3. **The full run requires** `log-smoke/DONE` **and** `log-smoke/READOUT` rc 0 (fs4-readout's smoke readout). This is
   stricter than §9 Q6, and the compute-director's GO is still between the two.

If the measured smoke wall time projects the full run past 0:30 on 8 nodes, the full run goes to regular QOS. It
uses the same queue with the bound one-node runner, and no other change.

## B. The witness compare (§9 Q2) and the row identity (§9 Q3)

- **L1, ACCEPTED:**
  - Everything a step (iv) wrapper adds to `meta` goes under ONE new top-level key, `meta["fs4"]`, and no
    existing key changes.
  - The witness compare excludes `fs4` by name, records it, and checks it by its own rules (test 7's map check, the
    install records).
  - Any other key present on one side only fails.
- **L2, ACCEPTED:** `nominal` and `A7_mnvtune` are the same closure; the bound analyzer's `DETERMINISM_PAIR`
  (`estimator_stability_analyze.py:65`, checked at `:301-303`).
  - The row identity stays content-only.
  - The manifest's row key is (cell, family, name).
  - The uniqueness test allows exactly that one declared pair, and requires its two identities to be EQUAL: a second
    determinism check.
  - Pairing matches rows across cells by (family, name), then requires equal identity.
- **L3, ACCEPTED, as mapped:**
  - **Timings:** `seconds_load`, `seconds_unfold` and the nested `refinement.seconds`.
  - **Recorded side by side, not compared:** the top-level `code_sha256` digests and `stability_probe.code_sha256`.
  - **Compared EQUAL, as cell factors:** `code_sha256.candidate` and `code_sha256.candidate_refine_override`, which
    are stored in that dict (`s5e_candidate.py:44-46`). A witness whose candidate differs from the reused product's
    fails.
  - **Compared equal:** everything else, the input paths included.
  - The list's "output paths" and "host names" match no field at this code. They stay in the closed list as
    named-but-absent.
- **L4, NOTED:** s5e's 12 worst functionals are at `D7.refcap_effect_on_b0_worst_cells` in
  `docs/orchestration/state/s5e/diag/diag_receipt.json` (sha256 `f0880725…`). The constant pins the file's sha256
  and that path.

## C. G4(c)'s set: 22 functionals, not 34

The compute-director corrected the ruling (2026-12-10, still before any T0/T1 product exists). 12 of J85..J107 are not
supported cells, and they have no functional among the bound analyzer's 153: J86, J87, J92, J95, J96, J99–J105. The
153 are the pinned σ receipt's `functional_names`: `docs/orchestration/state/s5e/cand/assess_receipt.json`, sha256
`84266e30…`.

The set is the **11 supported** J85..J107 (J85, J88, J89, J90, J91, J93, J94, J97, J98, J106, J107) **∪** s5e's 12
(`total_integrated`, EW33, EW40, J161, EW15, EW9, J80, EW21, EW22, J93, EW16, EW10). That is **22**, with J93 shared.
The bound must hold in every one.

Checked by the limitation-resolver against that receipt at `origin/main`: 11 supported, 12 absent, all 12 of s5e's
names resolve, union 22. `FIX-STUDY-DECLARATION-ERRATUM-1.md` is corrected to match.
