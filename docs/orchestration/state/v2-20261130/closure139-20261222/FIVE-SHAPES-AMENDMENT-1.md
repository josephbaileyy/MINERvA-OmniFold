# FIVE-SHAPES, amendment 1: the sentences for each outcome, with one uncertainty in the main text

By tier3-design, 26 December 2026. **In force only once the director has bound it by this file's sha256.** It adds to `FIVE-SHAPES.md` (sha256 `caa829232487076b50c05734c242093cf17309f9c1a30bd42e192c0ade5c12eb`), whose bytes stay as they are, and replaces only the right-hand column of the table in its section 4.

**CANNOT AUTHORIZE:** a run or the opening of a result.

**Why:** on 26 December the owner of the note decided that its main text judges the other truths by the reported uncertainty alone. The smaller one, without the added fluctuation term, is in App. A.5 only, with one main-text sentence on the $q_3$ tilt. This text was written before any of the five results was opened.

**Unchanged:** the grades and their limits, both covariances in the record, the order "larger with the term than without is a fault", "all five or none", and the list of what is never written.

## Which outcome holds

**S** means: exceeds with the added term (the reported uncertainty). **T** means: exceeds only without it. Both are section 3's grades, with the truth's own generator left out. If some truths are S and others T, the sentences of 2 and 3 are both used.

## The sentences

They change the text that is already approved (`ONE-UNCERTAINTY.md`, sha256 `938fe1edd4ba9a3c408eb3473168c613105a0e864f8de1f8317e545105cd9cb8`). What isn't named here stays word for word.

**In outcomes 1 to 3, Sec. 4, opening:** "with the prior, the $q_3$ tilt, or another generator's cross section as the truth" becomes "with the prior or one of the ten other truths of Sec.~\ref{sec:val-departure} as the truth".

**1. No S and no T**
- Sec. 4.1: "We repeated five of the ten in the reported version, the four fine-bin truths and the $q_3$ tilt, and again only the hybrid stands out." becomes "We repeated all ten in the reported version, and again only the hybrid stands out."
- App. A.5 and App. A.3: no change.

**2. One or more S**
- Sec. 4.1, first paragraph, from its third sentence on: "In the \SI{135}{MeV} version, one of the ten truths, the GiBUU hybrid, stands out. We repeated all ten in the reported version. The hybrid stands out again, and so {does | do} {names}, which {does | do} not in the \SI{135}{MeV} version. The biases given below are from these repeats."
- Sec. 4.1, a new paragraph for each S after the hybrid's:
  - with cells at |z| > 2: "{Name} leaves a bias of more than twice the uncertainty in {number} of the sixteen cells, at {places}. The unfolded cross section there is too {high | low} by {b}, or {z} times the uncertainty."
  - with none: "{Name} leaves no cell biased by more than twice its uncertainty, but the $\chi^2$ probability of its biases together is {p}. The largest bias is {b}, or {z} times the uncertainty, at {place}."
  - If the largest bias is in a cell with |z| of 2 or less while others are above 2, it is added: "The largest bias, {b}, is at {place}, where it is {z} times the uncertainty."
- App. A.5: "the hybrid still stands out and so does the $q_3$ tilt" becomes "the hybrid and {names} still stand out and so does the $q_3$ tilt".
- App. A.3: no change.

**3. One or more T:** named wherever the tilt is named for this reason.
- Sec. 4.1, first paragraph: as in 1, unless there is also an S.
- Sec. 4.1, at the end of the tilt's paragraph, for each T: "{Name} also stands out only against that smaller uncertainty, which it does not in the \SI{135}{MeV} version. It leaves a bias of up to {b}, or {z} times the uncertainty, at {place}."
- App. A.5: "and so does the $q_3$ tilt" becomes "and so do the $q_3$ tilt and {names}". At the end, for each T: "For {name}, the $\chi^2$ probability is {p} with the reported uncertainty and {p} with the smaller one, and the largest $|z|$ is {z} and {z}."
- App. A.3: "The $q_3$ tilt stands out only with the former." becomes "The $q_3$ tilt and {names} stand out only with the former."

**In 2 and 3,** the section's last sentence starts "With the hybrid or the tilt as the truth, the unfolded result at \SI{135}{MeV} matches" in place of "In both tests at \SI{135}{MeV}, the unfolded result matches", because more than two truths are then discussed.

**4. Not read and recalculated by 2026-12-29T18:00Z:** the approved text stays, with "five of the ten".

## How the blanks are filled

- **Names,** at the first mention. Later mentions may be shortened.

| truth | name |
|---|---|
| `stage0c_gibuu` | the truth that changes $E_{\mathrm{avail}}$ by the ratio of GiBUU to GENIE without MEC |
| `W1` | the truth that changes $E_{\mathrm{avail}}$ by the ratio of NuWro to GENIE without MEC |
| `W2` | the truth that changes $(E_{\mathrm{avail}},W)$ by the ratio of GENIE with to without MEC |
| `W3` | the truth that changes $p_T$, $p_\parallel$ and $E_{\mathrm{avail}}$ by the ratio of NuWro to GENIE without MEC |
| `closure_nuwro` | the truth that changes all five observables by the ratio of NuWro to GENIE without MEC |

- **Places** in words, as for the hybrid and the tilt, without cell labels. With more than three cells: their number, what they have in common, and the range of the biases.
- **{b}** in percent, as a whole number from 10 up and with one decimal below. **{z}** with one decimal, or two if it would round to 2.0. **{p}** with two digits, or one below 0.01.
- **{z} is the multiple of the full reported uncertainty, with no generator left out,** as for the hybrid. If a truth is S only because its generator is left out, the multiples and {p} are those with the generator left out, and the paragraph adds: "For this comparison, we leave {generator} out of the part of the uncertainty that comes from the spread between models."
  For T in App. A.5, {p} and {z} are section 3's grades, and the same sentence is added there if a generator is left out.
- Grammar may be adjusted to the number of truths. Nothing else is.
