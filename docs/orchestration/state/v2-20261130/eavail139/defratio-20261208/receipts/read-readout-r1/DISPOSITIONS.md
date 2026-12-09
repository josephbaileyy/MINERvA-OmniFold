# Readout read r1: dispositions

**Reader:** codex-school, `gpt-6.2-sol`, reasoning effort high, read-only sandbox (`err-header.txt`; rc 0). The packet
held copies only: the readout at `bbf05958`, `defratio.json`, `README.md`, the note's line `sec5_xsec.tex:85`, the
job's sacct row, and the fetch connect's output. `report.txt` is the reader's report, verbatim; `prompt.txt` is the
prompt.

The director's scope (2026-12-09): does each R follow from `defratio.json` as `README.md` §4's fixed readings define
it, and is the proposed note sentence supported and no stronger than the numbers? The review cap: one full read, and
REVISE with 0 BLOCKERs binds with these dispositions. The reader found **no blocker**. It confirmed the primary ratios,
the sign, the residuals, the errors and the cell mapping. Every finding is taken.

<!-- absence-ok: the rows restate the reader's findings about the readout's own wording, not a claim that a result does not exist -->
| finding | disposition |
|---|---|
| MAJOR: "no particle outside v1's four species appears in the lower cell" is false (the primary muon is in every row); the pooled census cannot say which species occur there | **fixed**: the readout now says the species Ascencio adds change no weighted population in that cell (σ_v2 = σ_asc, every one-at-a-time ratio equal), and that the census is pooled |
| MAJOR: the equal kaon and strange-baryon censuses (963.04) do not establish the same rows; the one-at-a-time removals differ (5,364 and 2,931 rows; 963.04 and 526.73 weight) | **fixed**: the overlap claim is removed; the two removals are stated |
| MAJOR: the proposed note sentence omits the bracket; tie its final clause to the measured / R arithmetic | **fixed**: "unchanged under the choices Eq. (1) leaves open"; the clause is now the arithmetic ("Dividing the 9.2 % and 6.0 % offsets by these ratios gives 9.3 % and 6.8 %") |
| MINOR: an upward shift can also bring a row from below zero into the cell; the population ratios set the net direction | **fixed** in the "terms" paragraph |
| MINOR: the gate ratios need their MC errors; carry over the MCgen coverage limit and the unchecked `gmask` | **fixed**: a gate table with `mc_stat_pct`, and both limits from README §2 |
| MINOR: "each passed" reads as a blanket verdict; the non-finite q3 exclusion and the job.err check are not in the packet | **fixed**: the controls list the JSON's flags and values. The q3 exclusion cites `asc_defratio.py:346` (row admission requires a finite q3), and the stderr check cites the committed 0-byte `job.err.txt` |
| NIT: K7 "to 4e-14" is too tight | **fixed**: 3.55e-14 and 4.26e-14 GeV |
| NIT: the opening overstates the JSON's provenance (offsets, run time, estimate, submit time) | **fixed**: a Sources list names each one's file |

**Not taken from the report:** nothing. **No second round:** the director's cap.
