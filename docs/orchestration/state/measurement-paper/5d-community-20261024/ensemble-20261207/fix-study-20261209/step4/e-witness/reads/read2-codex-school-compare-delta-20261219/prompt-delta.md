# Delta read request (read2): the e-witness receipt against erratum 3's pass criterion

This is a delta read after read1, whose report is `read1-report.txt` in this directory. Read only files in this directory.
Do not modify any file. Give your full answer in your final message, citing `path:line`.

`EW/`, `R/` and `W/` mean what read1 defined:
- `EW/` = `docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/fix-study-20261209/step4/e-witness/`
- `R/` = `EW/receipts/fetch-20261219T060631Z/`
- `W/` = `R/root/e-witness-20261218/`

## How this packet differs from read1's

Read1's packet, with read1's prompt removed and these files added:
- this prompt;
- `read1-report.txt`: read1's final message, unchanged;
- `erratum3-witness-section-lines39-92.md`: lines 39-92 of `.../step4/STEP4-T1-INTERFACE-SPEC-ERRATUM-3.md` at commit 742a75e0, extracted unchanged with `git show | sed -n 39,92p`. File line N is spec line N+38;
- `pinned-ce85acbe/nd-unfolding/s5n_pseudo.py`: the whole file at commit `ce85acbeb54ba9b50c19e9befcc021a39101cbaf` (the C3 row's deploy pin), extracted unchanged with `git show`.

The same six files as in read1 are still withheld:
`EW/README.md`, `EW/pins.json`, `R/window-relayed.txt` (protected marker in text), and the three `W/argv/*.argv0` (binary).

## The criterion

Read1's check 3 asked whether each witness product's whole-file sha256 equals its reference's. This read asks you to
judge the receipt against the spec's criterion, quoted verbatim:

Erratum 3, line 56 (`erratum3-witness-section-lines39-92.md:18`):

> **The compare:** the bound one (Q2's closed list plus ruling B's two timing keys), with arrays compared bit for bit.

Erratum 3, line 84 (`erratum3-witness-section-lines39-92.md:46`):

> - All three are bit-equal: this erratum is offered for binding, and the measured premise below is filled in.

The reference digests from the withheld pins.json are in read1's prompt and appear in `W/compare.json` (`reference_sha256`).

## Checks (PASS / FAIL / CANNOT TELL, with citations)

D1. **Under the criterion.** Using `W/compare.json`, `W/status.json`, `W/logs/compare.log*`, `EW/e_witness.py` (the compare
    step), `nd-unfolding/fs4t1_manifest.py` (`compare_witness`) and `nd-unfolding/fs4_manifest.py` (EXCLUDED):
    - Is the comparator that produced this result the bound one that line 56 names?
    - Which keys does it exclude, and which of them are timing keys?
    - Does the receipt show all three rows equal under it?
    Quote the code and the fields.

D2. **Adversarial.** Could anything that differs between a witness product and its reference sit outside the comparator,
    and matter to the T0 FULL use of this witness (T1 rows on GPU nodes paired with T0 rows on CPU nodes, per the
    erratum's "Why")? Places it could sit:
    - excluded meta keys;
    - the `fs4` meta subtree;
    - the E1 `.pfb.json` sidecar;
    - whole-file framing of the `.npz`.
    Answer from the comparator code and Q2's closed list as they appear in this packet. If an answer needs a file you do
    not have, say CANNOT TELL and name the file.

D3. **C3 threads.**
    - Read `pinned-ce85acbe/nd-unfolding/s5n_pseudo.py:378` and `W/logs/fs4_T0B0_C3_s800008.lane-env.txt` (including line 159).
    - Does any file in this packet show the C3 row reading `SRUN_CPUS_PER_TASK`?
    - Does that file's sha256 match the `s5n_pseudo.py` entry for the C3 row in `W/pre.json`?
    - What thread count did the C3 row run at? Is it inside erratum 3's node class (the excerpt's "The rows" and the
      measured premise's "Scope")?

D4. **Read1's other points.** For each, is it a blocker to the criterion's "All three are bit-equal", or not? Say why,
    with citations.
    - (a) the two "No such file or directory" lines in each row's `*.env.log*`;
    - (b) the `fs4` meta subtree excluded as a whole;
    - (c) the witness products not being in the fetch;
    - (d) the E1 `.pfb.json` sidecar being outside the compare;
    - (e) user-site loading differing between the T0 rows and E1.

D5. **Anything else** in the receipt that contradicts or limits "all three bit-equal" under the criterion.

## Final answer format

- One line: `VERDICT: SUPPORTS | DOES NOT SUPPORT | CANNOT TELL`. This is about "All three are bit-equal" under erratum 3 line 56's compare, at the stated node class, code held fixed.
- D1-D5 with citations.
- Any blocker, then any limits.
