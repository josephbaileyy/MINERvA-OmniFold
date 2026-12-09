# RECORD 2026-12-09: Ben moved his marker to the top of Sec. 2; BEN-FREEZE re-pinned

**Drafted and signed** by director-note (hub VM), 2026-12-09, on the laptop director's instruction to take Ben's
Overleaf edits into note/v1 before any future sync.
`check_sec4_receipts.py` (the BEN-FREEZE comment block) asks for this record: "if Ben moved his marker, re-pin from the
new marker with a record." Precedent: RECORD-20261207-ben-marker-moved.

**Basis:** DECISION-20261205-joseph-ben-freeze-narrowed-to-marker (unchanged: the title, the abstract, the text up to
Ben's marker and the marker line itself are Ben's).

## Source

- Overleaf mirror (analysis-note `main`) commit ba326d1a11f4d987c03df1a2328e2b7f353acbdb "Updates from Overleaf",
  pushed by Joseph from Overleaf on top of our sync 01eb62684c733c7c9d1f5cde755920e32479c150 (built from note/v1
  3b339b9541d7872752f609ba47b340c26b16a774).
- It changes two files only: sec_intro.tex (+3/-37) and sec2_datasets.tex (+2). Before it, note/v1, main and Overleaf
  carried the same blobs (sec_intro eb90a907, sec2_datasets 3210856a). The port is a byte copy: after it, note/v1
  carries the Overleaf blobs d93b7767ff39aea689eff7067fb683d1dc277381 and 94fead50b59e2a5b140cdf1fbf5c05746c6530b1.

## What moved

- Ben removed his own red notes from Sec. 1 (the restructure request and his two "Overall" notes) and his marker
  line. Sec. 1 now holds no marker.
- BEN_MARKER, `\textbf{\color{red}{Left off here --bpn}}`, now occurs exactly once, at sec2_datasets.tex line 13 of
  145, after the Sec. 2 heading, the "Particle-level simulations" subsection heading and their source comments, and
  before the first paragraph.

## The re-pin

- Frozen spans now: ALL of sec_intro.tex (and it must hold no "Left off here"); sec2_datasets.tex from its start
  through the end of the marker line; main_note.tex from `\title{` through `\end{abstract}` (unchanged).
- Pins (sha256 of each span, computed from the files at this record's commit):
  - sec_intro.tex: d6efaf66bbeb35a4575f7df83b8b81217c61f728bf70dd63c527e37bce80ca75
  - sec2_datasets.tex: f3bc2b9f466fc340fe08acbb5771f5584e64131c4b495d445a1d015550656d44
  - main_note.tex: 3048539dbad510f5b52e51d124fe1f243c306023385f594c4d46a77ef3cbe494 (unchanged)
- Self-test plants (all must hold): an edit in Sec. 1, a sentence appended to Sec. 1, a marker put back into Sec. 1,
  the title, the abstract, Sec. 2's subsection heading above the marker, the marker removed, and a second marker each
  FAIL BEN-FREEZE; a sentence inserted right after the marker passes every row. (Was 6 plants; now 9.)

## Consequence for queued work

- The source comments in sec2_datasets.tex lines 1-11 are now inside Ben's frozen span. Any comment cleanup there
  needs a re-pin with a record, or Ben's text must be left byte-identical.
- main still carries the pre-ba326d1 blobs and the old pins; bringing Ben's edits to main needs the same re-pin there.
