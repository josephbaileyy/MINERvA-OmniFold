# Program files that differ between the local version 1 proof and version 2's real run

Compared: the proof's layout (version 1's commit c0fa0d01 with the driver's three files from 246e9006, the merge of #2654) and 56c9fa03, the commit that
version 2's closed run was made at. Counted: every program file that the two chains start or import (`code-differences.txt`).
**14 are the same**, among them every program that computes a matrix, a readout, the data product or a table. `mp5_genie.py`, from another folder, is the same too (`git diff` between the two commits is empty).

| file | changed by | what and why | does it change a number? |
|---|---|---|---|
| fd_chain_profile.py | #2673, #2689, #2702 | The driver. New: labels and notes from the profile, digests filled in from committed files, the check of the five prediction files, three more commands, each step started through v2_run_zen.py, and refusals of a used output folder or a left-over stand-in digest | not meant to: it sets paths, digests and texts. **This proof ran the older driver**, so it doesn't show this for the newer one |
| fd_chain_omit.py | #2688, #2689 | The list of steps that may be left out. New: `cr`, which v2_cr.py replaces | leaves a step out, changes none |
| v2_run_zen.py | #2667 | New. It sets the matrix library's processor type and one thread, and checks both before and after | the setting is the same as this proof's (`OPENBLAS_CORETYPE=Zen`) |
| profiles/v1.json (read, not a program) | #2673 | It now also states the labels, which were only in the code before | none: labels only |
| fd_g_figures.py, fd_g_figures_check.py | 7e346538, #2654 | shorter generator names, the minus sign in one figure's labels, `--without-f0b` | labels only; no figure is part of this proof |
| make_figs.py | 511556a4, 3e91927e, d4a6d76d, 78996e5a | labels and layouts of other figures | the chains use only COLORS, style() and PDF_META from it, the same text in both |

**The proof kept the older driver on purpose** (director, 22 December): it was approved at fixed hashes before the changes.
**So the newer driver rests on its own evidence:** its tests, and the rehearsal in v2-rehearsal-20261222, where version 1's result times 2 came out as version 1's numbers times their exact factor.
