# JOINT-139, amendment 3 (2026-12-23): the simulated experiments draw 33 interaction bands, not 34

**By** tier3-design, for the director's binding (their ruling of 2026-12-23: 33 bands, without `Rvp1pi`). It changes `DECLARATION.md`, sha256 `65c72679e16b6f22c067110ab1d35090888e2bb9b4aa557f70a2b3ecbf027acc`, and adds to its amendments 1 and 2, none of which is edited. Where they differ, this text holds. Everything else stays.
**Why an amendment:** the declaration doesn't name the bands. It keeps what it doesn't change as it was at 135 MeV, and amendment 7 of that design says 34. So 33 is a change and not an explanation.

**Known when this was written:**
- **No experiment exists.** The setup's first job stopped on 2026-12-23 at its input check, because the bank folder holds 32 files that aren't on its list. The other 15 jobs never started. This amendment was written after that stop and because of it.
- **No 139.57 MeV joint statistic, p-value or r exists.**
- **What the author had seen** is in section 1 of the declaration and in the later texts. Since then the author has also read the checks of the 139.57 MeV result against the measured counts, closure-test results on simulation, and numbers from a comparison with NuWro on hydrocarbon. None of this was used here.

**CANNOT AUTHORIZE:** a job, a copy or any NERSC contact.

## 1. The rule

- **Every pilot, calibration and power experiment draws 33 interaction bands,** each at one of its universes, independently and with equal chance, as before. They are the 33 of version 2's covariance: `2p2h` with three universes and the 32 bands of `MODEL_BANDS_2` in `nd-unfolding/s1_assemble.py` with two each, 67 universes in all.
- **`Rvp1pi` is not drawn.**
- **The list is fixed in the program.** It no longer follows from what lies in the folder.
- **The bank folder may hold 32 files that no experiment reads:** `Rvp1pi`, `GEANT_Neutron`, `GEANT_Pion` and `GEANT_Proton`, universes 0 and 1, four files each. The input check accepts exactly these names as "present, not used" and stops at any other file that isn't on its list. The experiments still draw the three GEANT bands, but from the folder of the detector universes.
- **The noise-free runs** draw no band, so nothing changes for them.

## 2. Why

- **`Rvp1pi` is the same shift as `Rvn1pi`.** For both universes, all four files have the same sha256 as those of `Rvn1pi`, in the list of the 139.57 MeV bank as in the older one. `KNOWN_ISSUES.md` 92 gives the cause: the reweighting code applies the same constant to both.
- **With 34 bands, this one shift is drawn twice, independently.** That doubles its variance in the simulated experiments. The 135 MeV tests did this.
- **The covariance counts it once.** The experiments should assume the same uncertainties as the result they test. That is also the reason for the flux weights (rule 1).

**Which way it pushes:** if it matters at all, probably towards rejection, because the simulated results spread slightly less. For these test cells I found no measurement of its size. In the 2D result, counting the shift once lowers the uncertainty of a cell by at most 0.45%, and typically by 0.01% (`KNOWN_ISSUES.md` 92). At 135 MeV all ten tests rejected with the shift drawn twice, so this change can't be what creates a rejection that 135 MeV didn't have.
Search: Rvp1pi (names of the files that hold it, repo-wide; closed folders left out) @ dfc2d8f5b22389d34846ebef268279dd68ced4cd

## 3. Control 4 (section 6), new text for the drawing code

With one band fewer, the random numbers after it fall differently, so the new draws can't equal the old ones. The control now separates the band from everything else. "Old program" means `s5p_nullexp.py` from git at `60b5d029880d603c24e71b60ce01a54dde8814f2`, sha256 `789271bb76e0d589e8b3252ce72ef7e4fab40acdf1ab4744162bd64e339fd2ab`.

1. **Old list, old draws.** With equal flux weights and the 34 old bands, the new drawing code gives the old program's draws exactly: flux version, every band, detector bands, lateral shifts and normalization. At least 1,000 seeds.
2. **New list, nothing else.** With equal flux weights, the new drawing code gives exactly what the old program gives for a bank without the `Rvp1pi` files. With the constraint weights, only the flux version differs from that. The same seeds.
3. **One whole experiment on made-up files.** With equal flux weights, the new program gives the same event weights, simulated data and result, bit for bit, as the old program on a made-up bank without `Rvp1pi`. It gives them again when the `Rvp1pi` files are in the folder, with contents that would change the result if they were read.
4. **The list can fail.** The program stops if one of the 33 bands is missing, if an unknown band is there, or if a band has another number of universes. The form check refuses a product with 34 bands, and one with 33 of which the wrong one is missing.

Parts 1 to 4 run before the setup is submitted again. The second sentence of control 4, on the evaluation, stays as it is.

## 4. What else depended on 34 bands

- **No threshold, limit or seed.** The levels, the error rate in section 5, the factor and its limit, the rule of one fifth, the cell list, the 1% on the flux, the seeds and the cost limits don't use the number of bands.
- **V, W, r, the factor and S:** V comes from the pilot, so it follows by itself. The others follow through W. d1 and d2 come from noise-free runs, so they don't change. None of these numbers exists yet.
- **Amendment 7 of the 135 MeV design:** wherever it says 34 bands, read 33. That covers the drawing, the check on the pilot (each experiment has 33 interaction and four detector draws) and the condition on the interaction model that is said with every claim.
- **Section 7 of this declaration:** the list of what changed in the test besides the mass gets one more entry: "one interaction shift that was drawn twice is now drawn once".
- **The programs:** the form check in `freeze139.py` already expects 33 bands, because it reads the list of files. The drawing program would have drawn 34, so every pilot experiment would have been refused after it had run. Both must now read the same fixed list.
