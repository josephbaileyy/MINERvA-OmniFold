# DECISION 2026-11-28 — Joseph: handwritten notes on the 70-page note, batch 1 (§5.3–5.4 wording, the AI disclosure, the 5D bias-term sentence)

**Recorded by** the director. Joseph gave every item below on 2026-11-28 (US Pacific) through rewrite-helper. For wording
and naming, a message from rewrite-helper counts as Joseph's approval (DECISION-20261127). Quoted words are Joseph's.

**Source.** Joseph wrote 27 comments (H01–H27) by hand on the PDF built from main 9afd1e14. An agent transcribed them.
That agent also added 16 suggestions of its own (R01–R16). **The R items are not Joseph's.** An R item counts only where
an approved draft takes it in, as R01 does below. rewrite-helper triaged the comments against main 42a14f6e. Its drafts
are the source of the wording that journal-editor pins.

## 1. Approved wording (batch 1)

| Item | Where | What | Joseph |
|---|---|---|---|
| H03 | sec5:91 | The "same bias under both covariances" sentence, said plainly: the same result is compared with a larger uncertainty | "h03 looks good" |
| H04 (+R01) | sec5:94; appC:248 | The ρ paragraph rewritten: finding first, the truth-weight substitutions as localizations "consistent with" two mechanisms, one App. C.3 pointer; ρ = 0 means "fully recovered along that direction", and orthogonal residuals do not enter ρ | "h04 sounds good" |
| H10 | sec5:118; the sec5:14 caption | "includes no term estimated from these closures" becomes "no **bias** term", and the 5D inflation is named as estimated from the spread at those same tunes | "lets just do your recommendations" |
| H01 | sec5:59 | Why there is no 4D comparison: the comparison was declared for 2D and 3D only (FD-GENCMP-DECLARATION.md:238) | same |
| H12+H13 | sec5:129 | The three hydrocarbon predictions are named before the claim. The "although" clause becomes its own sentence. This revisits Joseph's 11-28 "although" choice. | same |
| H25 | appA:179, Fig. 11 caption | "figure xx" meant the "X, not Y" sentence. Option (a), a positive statement of each estimator's background treatment, if journal-editor confirms it; otherwise (b), delete the sentence | same |
| 5D bias term | after sec5:123 | One descriptive sentence: a 5D bias term was built from closure biases and is not included because it does not span the deviations at the held-out tunes | same (see §3) |

Journal-editor pins every factual clause to its record before the clause lands, and stops on any clause that does not
hold.

Two clauses stopped at pinning. rewrite-helper redrafted both for accuracy only, and told Joseph:
- **H04, the tilt.** True weights for every event remove only part of the shortfall. In the Tier 3 readout (b0362c38),
  ρ drops from 0.163 with no replacement to 0.102 with true weights. The redraft says the remainder is "consistent with a
  limit set by the second, truth-level step". It does not say the whole shortfall arises there.
- **H10, "scales only the fluctuations".** The inflation acts on the whole V_stat+syst, including sources the
  pseudo-experiments do not draw (B5D-DECLARATION:117). It also changes the correlations, by up to 0.17. The redraft
  says it enlarges that whole term.

Option (a) was used for H25. It cites Table tab:estimators, the table that states each estimator's background
treatment. The batch goes through one gate pass. Overleaf is synced only on Joseph's own word.

## 2. The AI disclosure (H22, H23)

- **H22.** Joseph confirmed that he used GPT-6.2 Astra. Journal-editor found the id `gpt-6.2-astra` in the codex session
  logs, first used 2026-11-24T15:27:32Z, across 10 analysis sessions. It is added after GPT-6.1 Sol. GPT-6 Astra
  (`gpt-6-astra`) is a different model and stays.
- **H23.** Gemini 3.1 Pro is added back to the Antigravity list. Joseph: "lets add gemini 3.1 pro (high) because we used
  agy and I'm not sure what other model it could've been at that time."
  - **This supersedes item 1 of DECISION-20261121c**, which removed it as requested but never shown served.
  - The logs are unchanged. The July 2026 rows (RUNS.tsv:5, `gemini-3.1-pro-high`, 2026-07-16) record requests. The
    one CLI request in the logs (2026-11-23) failed to resolve the model. The CLI logs start on 2026-10-30, so they
    cannot show what served the July requests.
  - The entry rests on Joseph's word together with the July run log.

## 3. Calls made under "do your recommendations"

rewrite-helper had not yet put two calls to Joseph when he said "lets just do your recommendations". It made both and
told him so. The director had given Joseph the same recommendation on the second call in the director's session.
Joseph can reverse either.

- **The 2D "in development" line:** left out of this version. A forward-looking line would be a claim, and it would
  cover V^(2D) only. COVFIX, the 2D bias fix, is v2 (DECISION-20261125 §3).
- **The 5D bias-term sentence:** added.
  - DECISION-20261125:39-41 says the 5D C_b is "reported descriptively". Journal-editor found it nowhere in the printed
    note. The director found it nowhere in the Zenodo draft package rc10. It appeared only in the records index.
  - The sentence closes that gap. Its clauses are pinned to `state/ben-b-20261124/blocks5d-20261124/RECEIPT.md`.

## 4. Not adopted, and left for later

- **R06** ("OmniFold has a different bias–variance trade-off") is not adopted. It conflicts with the matched IBU/OmniFold
  MSE result (#1460): on matched pseudo-experiments the spread and MSE are nearly equal.
- **R09** (moving the run-period discussion out of §5.2) is not adopted. It would reverse Joseph's 11-28 Fig. 5
  placement.
- **R05**'s E[χ²] decomposition is not added. If it is ever used, V is C_T′ (rebuilt at each tune), and the mean is a
  sample identity over the 300 draws, not an expectation.
- **Joseph's decisions, not started:**
  - H17/R13 (shrinking §6 and Table 5);
  - R02;
  - R08/R16 (the event release in the abstract);
  - R10;
  - R11/R12 (the figure jobs);
  - R15;
  - R03's rounding rerun (unpriced).
- **The remaining H items** are rewrite-helper's next drafts and form batch 2: H02, H05–H09, H11, H14–H16, H18–H21, H24,
  H26 and H27.

**CITABLE FOR:** what Joseph approved on 2026-11-28 from his handwritten notes, batch 1, and the AI-disclosure change
that supersedes DECISION-20261121c item 1.
