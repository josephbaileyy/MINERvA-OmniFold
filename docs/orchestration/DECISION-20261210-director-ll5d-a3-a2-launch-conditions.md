# DECISION 2026-12-10: LL5D A3 and A2 bindings confirmed at main 12476abf; DECISION-20261209b's two launch conditions are on main

Drafted by tier3-design at the director's request and committed as the director's record. The draft below is verbatim.

**Relation to DECISION-20261209b.** `DECISION-20261209b-director-binds-ll5d-a2-a3.md` first bound A2 rev 4.2 (`03eb1068…`)
and A3 rev 4.3 (`d6c20cda…`). It held the LL5D `ll5d_b` class until two launch conditions were on main. This record:
- confirms those bindings at the same file sha256s;
- records that both launch conditions are now on main (item 4 below);
- records the relocation verdict as the driver re-runs it (item 1);
- carries the grader-citation erratum (item 6).

As DECISION-20261209b says, A2's and A3's headers still read DRAFT, and the files are not edited, so their sha256s stay
the pins. The tests behind the two conditions:
- exact member set: `nd-unfolding/tests/test_ens_ll5d_b.py:295` (`test_member_set_missing_extra_and_both`; missing,
  extra and both give pass False);
- verdict only from `verify-verdict`: `ensemble-20261207/ll5d-launch-20261209/test_ll5d_launch.py:148-155`, which
  refuses any other verdict.

### a3_binding: LL5D AMENDMENT A3 (staged copies under new pins), DRAFT for the director's decision commit

Drafted by tier3-design on 2026-12-10. Every sha256 below was computed with `git show <main>:<path> | shasum -a 256` at
main `2ffa9a383b6b4b689a737fafe1377e0e5516dbb3`. None was typed.

**What is bound**
- **A3:** `docs/orchestration/state/measurement-paper/5d-community-20261024/LL5D-AMENDMENT-A3-NEWPINS.md`, rev 4.3
  (commit 99b87d86c), sha256 `d6c20cda121105cb789ff4adf4c143a57c79818bb4a777a0269f6bf01fde3bd8`.
- **The new pins:** `…/ensemble-20261207/ll5d-package/newpins-20261208/pins.json` (commit e0d8beac0), sha256
  `0eff51c02a8c9aa62b512d28483b859b2f47c114d562c166f33803746cbf499a`.
- **The new SF1 manifest:** `…/ensemble-20261207/ll5d-package/newpins-20261208/inputs-sha256.txt` (commit e0d8beac0),
  sha256 `a9d08d4445218038d459299103109a77532bd4de2766480749e1f41c631e8de3`.
- **The pins pair** every `ll5d_b` rerun under A3 carries: old `5adcd576eb46f443fe4133b05044cd315c0eeb0f281e21acee5f2318b4bab248`
  → new `0eff51c0…` (above).
- **Bound with them, at the same main:**
  - `relocation.json` `b66bc9c208d0be22cb4b8b96067d83ffad450ad4fecd31659b56f19aab23435e`;
  - the generator `make_new_pins.py` `fd7602a9cc5353f89b03ca7ad6de97956aada6df5d5a2b0d4de865b082236b82`, and its run
    record `RUN.txt` `ff303a9030fe9ccaa3f24140d4202c4712e9cf99523bc7b0ef78b16237cf874a` (rc 0, new_pins: PASS);
  - the staging receipt `staging-20261208/run-20261208T094415Z/c.out` `c77784f85ce809a2d6cde012cbd69c243ade5ef2b03c92fc1ca95fc63f6ee326`
    (751 RECEIPT rows, PR #1857);
  - the relocation check `a3-relocation-20261209/a3_relocation_check.py` `88821d3e9573ef5b990920b9041dd7229c68562f71389b504380289f7a95dd46`,
    and its tests `test_a3_relocation_check.py` `86f6672b34c8a1121f80145675a0996c619557de95bc7ec09452ad66b2e4b668`.

**Evidence the director binds on**
1. **The relocation verdict, as the driver re-runs it.** The committed verdict `a3-relocation-20261209/run-20261209T031916Z/verdict.json`
   has sha256 `97b65506a28897b9ba911278b1ae8c8be50e57c5ec2c7c5e6768af94981566e2` (PASS; problems []; pins_pair = the
   bound pair; counts 669 + 32 pinned, 32 unpinned, 783 manifest lines, 751 receipt rows; tdw `c0ae3c18…` =
   `ll5d.TDW_REF_SHA256`; protected inventory `9de02274…`).
   - On 2026-12-10, tier3-design re-ran it from a copy of the tool at main, with `python3 -I` and the committed
     RUN.txt argv. The full check gave rc 0, 0 bytes of stderr, and a verdict **byte-identical** to the committed one
     (sha256 `97b65506…`).
   - `verify-verdict --verdict <that file> --verdict-sha256 97b65506… --old-pins-sha256 5adcd576… --new-pins-sha256 0eff51c0…`
     printed `PASS`, rc 0. This is the call the launch driver makes (`ll5d-launch-20261209/run_ll5d_launch.py:611-625`,
     sha256 `e60a6394d79f5be4a9393c6c8f8775106417a9dfd4f63f626147f6ce5760139a`). It refuses on any rc other than 0
     with one line PASS.
2. **§4.1's results:**
   - The staging step ran once (`run-20261208T094415Z`). Its launcher sha256, `f491032b…`, equals the run's
     launcher-sha256.txt.
   - The generator ran with rc 0 and new_pins: PASS.
   - The relocation check is tier3-design's, independent of the package (it imports nothing from it): 15 tests and
     49/49 mutants killed.
   - The real committed records PASS through the command line and are refused under another binding.
3. **The reads, and their dispositions:**
   - rev 1 (06999ecd), codex-school: REVISE (2 BLOCKER, 6 MAJOR, 1 MINOR);
   - rev 2 (1f6c71b5), agy: REVISE (3 MAJOR, 3 MINOR);
   - rev 3 (96d30ff4), agy: REVISE (2 MAJOR, 3 MINOR);
   - rev 4 (504a88ea), agy: ACCEPT WITH MINOR; rev 4.1 fixed both minors;
   - rev 4.2's delta read (19946ecb), codex-school: REVISE (0 BLOCKER, 6 MAJOR, 2 MINOR). Rev 4.3 is the one fix
     commit, and `a3-relocation-20261209/DISPOSITIONS-rev42-delta.md` (sha256 `73ee26b8b0d46428ea900ceb4742ad64f09118b33db10ece1851a70e03468334`)
     maps every finding.
   - Each earlier round's dispositions are in A3 §11.
4. **A3 §9 at binding:**
   - Item 1 is met for the generator, the staging step and the check.
   - Item 1's open sub-items are **closed on main since rev 4.3 was written.** A3's text, cited at main 96071ad3,
     still calls them open:
     - (a) the comparator's member set: `rerun_check_dir` now requires exactly the manifest's products
       (`cap.rerun_member_set`, commit 3305e3b0f, after 96071ad3). `ens_ll5d_b.py` is `5c21d1c03e3528212ee06b434733d8b167399e257b4663b693b7507eec6e051f`,
       `ens_capture.py` is `fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5`, and the C-COMPLETE class
       verifier `class-verifier-20261209/ensemble_class_verify.py` is `f30f857ff7ffe2cd768966208b61e581c8124993c82c2a7630523123e5b422ec`;
     - (b) the launch scripts' verify-verdict call: `run_ll5d_launch.py:611-625`, as above.
   - Item 2 is met (ENSEMBLE rev 4.4 §5).
   - Item 3 (A2): A2 is bound separately (a2_binding), as the director ruled on 2026-12-10. LR confirms that no
     declaration amendment is needed.
5. **Scope:** this binds ENSEMBLE :631's "input route is bound (§1)" for the LL5D class, and so the LL5D pilot part
   (members 8–9). No unfold has run under A3.
<!-- absence-ok: a statement about one older commit's contents (git show 0ff18125:nd-unfolding/v2_f2d_grade.py has no def surrogate_union), not a claim that a result does not exist -->
6. **Erratum carried by this binding (the director, 2026-12-10).**
   - ENSEMBLE-DECLARATION.md :498, and read-6/DISPOSITIONS.txt :13, cite the grader as `v2_f2d_grade.py` at
     `0ff18125`. The grader C-SURR calls is `nd-unfolding/v2_f2d_grade.py` at commit
     `7722f0848e8c3a263ed7b23a673b705fce3d28ba`, file sha256 `ed2a2d1f498a95fc62d40319f52fc935659e52fecd653d9b55e12c2cd2eb250a`.
   - `lateral_signs`, `surrogate_c16_check` and `surrogate` all changed after 0ff18125, and `surrogate_union` did not
     exist there.
   - The pin differs from LR's test pin (40112a3e7). So before the LL5D GO, limitation-resolver reruns both C-LAT
     scripts at 7722f084 (the director's condition).
   - ENSEMBLE's next revision carries the corrected citation.

### a2_binding (follows; not on the pilot path)
- A2: `…/5d-community-20261024/LL5D-AMENDMENT-A2-STAT2000.md`, DRAFT rev 4.2 (commit f59faabf4), sha256
  `03eb10688fc83b86b75f6c9bc7d0a3822e48d34e23e4d5fd2ae7a1f6627afbca`.
- Its dispositions are in A2 §8:
  - rev 1 (486828f0) → codex-school2: 1 BLOCKER, 6 MAJOR, 2 MINOR, each fixed in rev 2;
  - rev 2 (1957f6b2) → agy: 4 MAJOR, 2 MINOR, each fixed in rev 3;
  - rev 3 (07ee8d7f) → agy REVISE (2 MAJOR, 3 MINOR), fixed in rev 4;
  - rev 4 (09cca440) → agy ACCEPT WITH MINOR, fixed at 01695d7f;
  - rev 4.1 adds only A3 cross-references;
  - rev 4.2 takes the director's per-run-list ruling (no other rule change).

DIRECTOR BINDING 2026-12-10 (director-bailey): A3 and A2 BOUND as above (2026-12-10T22:13:51Z)
