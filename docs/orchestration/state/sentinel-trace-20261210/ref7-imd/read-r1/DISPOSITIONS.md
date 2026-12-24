# Read r1 dispositions (Copilot `--model auto` → mai-code-2-flash)

The packet held excerpts only: Ref. [7]'s fetched main.tex and README, the record, the excerpts file, the IMD
verdict, event-loop lines 1710–1745, and primer line 158 (`prompt.txt`).

| # | tag | finding | disposition |
|---|---|---|---|
| 1 | MINOR | All cited Ref. [7] lines and quotes match. | Confirmation; no change. |
| 2 | MAJOR | Ref. [7] does not explicitly exclude IMD or ν-e events; "other CC" is a catch-all. | Agrees with the verdict; no change. |
| 3 | MAJOR | Per-nucleon normalization (main.tex:362) is not a veto. | ADDED: main.tex:362 to Evidence 2 and to `ref7-excerpts.txt`. |
| 4 | BLOCKER | The sources do not prove Ref. [7] generated or subtracted IMD, so "other CC" remains an inference. | The record already says this: "This is an inference from definitions, not a quoted statement", and Evidence 5 "SILENT on whether IMD is generated". It agrees with the record, so no change. Not a defect of the record. |
| 5 | MAJOR | The 1,327 IMD rows are asserted in the verdict file without their row records, and the event loop does not tie them to Ref. [7]'s production. | Partly: ADDED pointers to the committed `s.out.txt` and `verify.txt` (outside the packet by design). The production link was already stated as not shown. |
| 6 | MINOR | `../` paths could not be checked from the packet. | By design: the packet held excerpts only. |
