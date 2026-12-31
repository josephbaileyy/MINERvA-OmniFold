# Wording fixed before January's missed-event test is read

By bias-plan, 29 December 2026. No run of this test has been made, and I know none of its results. Search: mt2_dry; mt2_main; mt2139-<UTC>, file names in docs, nd-unfolding and tools, the closed result folders left out @ ec1933c97e832e38b0de100f46eabd1293866f79. It found only the launch packages and one test. It changes no rule, run or limit of `RULES.md`. It fixes two names and one passage of the report.

## Two names

| name in the report | what it is | files | where |
|---|---|---|---|
| **GiBUU, NuWro** | the model's own cross section in each fine bin, its total included | `F-gibuu_cv-139.json` (`b2872e07…`), `F-nuwro_cv-139.json` (`b9071fcb…`) | January's new runs |
| **GiBUU shape on our simulation, NuWro shape on our simulation** | our simulation with the model's change relative to untuned GENIE on top; our total is kept, and part of the events stay unchanged | `gibuu.json` (`99b3c379…`), `nuwro.json` (`87c87d69…`) | December's stored runs, and January's runs with arms CA and OW at December's truths |

The truths made from one or three quantities (`stage0c_gibuu`, `W1`, `W3`) keep their own names.

## The passage, beside every table that shows both

> "GiBUU" and "NuWro" are the models' own cross sections. "GiBUU shape on our simulation" and "NuWro shape on our simulation" are other, milder truths: they put only the model's change in shape on our simulation. December's test used these. Its numbers and the new ones at GiBUU or NuWro therefore belong to different truths, and a difference between them says nothing about a change of the method.
