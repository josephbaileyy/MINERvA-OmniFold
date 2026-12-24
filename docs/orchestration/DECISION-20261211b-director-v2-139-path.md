# DECISION 2026-12-11 (b): v2's ensemble classes go to `139`; the 139 path, its owners and its constraints

Decided by the director (director-bailey, 2026-12-11; operational and design scope delegated by Joseph,
2026-11-30 (c)). This file records rulings already given to the lanes by message on 2026-12-11 between about
20:40Z and 23:50Z, so that they are on `main`. Line references to the declaration are to
`state/measurement-paper/5d-community-20261024/ensemble-20261207/ENSEMBLE-DECLARATION.md` at `0ccc77bd` ("D").

## 1. What was wrong in the director's reporting

The arrays-a universes run that passed on 2026-12-11 (class verdict from verify job `63000716`) is a `DEF=135`
reproduction, not a v2 production run. Its members read the 135 inputs (`of_inputs_5d.npz` `07fccc1a`, bank under
`ensemble-stage-20261208`), carry no `--definition` (so the wrapper default 135 applies), name no `--roster`, and
passed C-BIND against the 135 release references. The director had reported the universes as done for v2. No
ensemble class has a `139` run yet.

## 2. Scope

- v2 publishes on `139` only (D:78-80). `135` is validation and an optional baseline-and-fallback production.
- The only REQUIRED `135` run is C-SAMECODE's: a passing 135 validation of each class's own code set and role
  (D:81-84, D:652-653).
  - Central and stat set A: pilot-c `m1` serves.
  - Universes: pilot-c's Flux and non-Flux members serve.
  - Seeds: the seeds 135 run (its code set has no pilot member) must pass C-BIND first.
  - C_resp: no pilot member is C_resp, so ONE C_resp member must pass C-BIND on 135 first. Its inputs exist only in
    the 3b tar, so fs4-readout's tape-stage package stays required for that.
- 135 reproductions of stat set A and C_resp beyond those validations are optional fallback, not required.

## 3. Rulings

1. **2b admission.** Recorded separately in `DECISION-20261211-director-eavail139-2b-admitted.md`.
2. **The 139 inputs manifest.** ens-build builds `inputs-139` from the bindings' receipts (D:66-67); merged as
   #2083 (706 entries, including the two U-A lane dumps for C-ANCHOR).
3. **The 139 mode (ibu-chi, on the generic arrays package).** Reference-free members, `--definition 139`, a frozen
   `ensemble-roster/1`, C-INPUT against `inputs-139`. Order: universes, then central and stat set A (50), then
   seeds after its 135 C-BIND passes.
   - D1 C-ANCHOR: the 7 U-A universes ALSO run as 139 reproductions against their U-A products, bit for bit, as a
     GATE. All 175 production members stay reference-free on dump `d1ea28f5`. U-C comparisons are a declared
     measurement.
   - D2: inputs are read in place on scratch; the login re-hashes every manifest input.
   - D3: validations as in §2.
   - The smoke refuses any member open outside the manifest.
   - 139 plans use the exact ceiling for `scratch_need_kib`, and a test asserts it. The universes 135 plan's
     value is 1 KiB under that ceiling; it ran, is immaterial under the 1.5x headroom gate, and is not re-pinned.
4. **The class verifier.** `ensemble_class_verify.py` cannot verify a 139 class (its roster is fixed to the 135
   release manifest). A `--roster` reference-free mode is added, with the release-roster default unchanged. The
   139 production run does not wait for it; the 139 CLASS verdict does.
5. **Frozen wrapper files.** `nd-unfolding/ensemble/ensemble_data.py` and `ensemble_common.py` stay byte-identical
   while any committed 135 validation is relied on. Their digests are the C-SAMECODE wrapper digest
   (`ensemble_data.py:950-958`, `:764`), so a byte change voids pilot-c's and refree-leg's validations and blocks
   every 139 class. Any change needs the director's ruling first. The LL5D noatime fix (re-smoke 3 cause) lives in
   `ens_capture.py` for this reason.
6. **Laterals.** The section-8 run 3 laterals were also 135. All laterals rows reopen for 139, blocked on binding 2.
7. **Retention of the 139 inputs.** `bank_v2/cv.npz` `a91ada46` and the 8 139 `*_denom_nd.npy` (2.17 GB) have no copy
   off scratch and go to CFS by the copy job. The rest go to HPSS by 2027-01-20 (lower-bound purge exposure
   2027-01-28), which depends on Joseph's HPSS allocation request. Touching or reading files to refresh atime is
   purge evasion and is ruled out; so is relying on production reads.

## 4. Milestones set (UTC)

- inputs-139 PR:head, ens-build, 2026-12-12T02:00Z (met early: #2083).
- 139-mode scope, ibu-chi, 2026-12-12T03:30Z (met early).
- 139-mode universes PR:head, ibu-chi, 2026-12-12T16:00Z.
- central + stat 50 139-mode PR:head, ibu-chi, 2026-12-12T20:00Z.
- class-verifier `--roster` mode PR:head, 2026-12-13T04:00Z.
- 139 inputs to HPSS, 2027-01-20T00:00Z.
