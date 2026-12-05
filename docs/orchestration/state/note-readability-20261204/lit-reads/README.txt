Literature check records for the Sec. 6.2 passage (journal-editor, 2026-12-04), copied verbatim from rewrite-helper's
~/codex-reports/note-measurement/reads-20261204/{lit-coverage,lit-sentence}/. Read reports are kept as .txt.
- lit-coverage: the two independent reads (Grok, codex-school2) of how recent accelerator-neutrino measurements
  validate their extraction, with their SUMMARY.
- lit-sentence: the passage read (Grok and codex-school2, then a round 2 with Grok) and FINAL-LIT-SENTENCE.
NOT copied: the arXiv paper texts (inputs/papers/), which the records cite by arXiv number, and copied note inputs.
JE checks at commit time:
- the four new BibTeX entries match their INSPIRE records (texkey, DOI, journal, volume, article, year), looked up by
  arXiv number: 2004.05434, 2110.14023, 2410.05526, 2503.06843;
- their titles and first authors match the arXiv texts;
- the passage's three specific claims were spot-checked in the paper texts: the T2K O/C chi2 test of extracted against
  truth with V^-1; the MicroBooNE supplement's fake-data chi2/dof against the true models; the T2K NC1pi+ Asimov fit
  against a 550-toy ensemble, means and error bars.
NOvA:2024zmr title correction (JE, 2026-12-04T21:03:20Z): curl -sS 'https://inspirehep.net/api/arxiv/2410.05526?fields=titles,dois,publication_info' -> the APS (PRD) title, MathML converted mechanically to LaTeX -> Measurement of $d^{2}\sigma/d|\vec{q}|dE_{\mathrm{avail}}$ in charged current $\nu_{\mu}$-nucleus interactions at $\langle E_{\nu}\rangle=1.86\,\mathrm{GeV}$ using the NOvA Near Detector
