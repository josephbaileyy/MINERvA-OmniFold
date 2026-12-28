# DECISION 2026-12-09 (e): how the directors split authority and settle disagreements

**Replaced on 2026-12-28 by [DECISION-20261228-four-equal-directors](DECISION-20261228-four-equal-directors.md).** Of this record only two things stay in force: item 4 (safety rules), and
in item 1 the sentence on Ben's freeze. The rest is kept as history.

Recorded by the laptop director (now the compute-director), agreed by the note-director, and CONFIRMED by Joseph on
2026-12-09 (via desk: "I like the director rule idea" and, asked whether to tell the directors "confirm", "sure").
It includes his two changes of 2026-12-09 (items 1 and 5). Joseph asked on 2026-12-09 (via desk) whether the two
directors have equal veto; no written rule covered a disagreement that crosses their areas. This record is that
rule.

## The rule

1. **Areas.** Each director has the final say in its own area.
   - The laptop director owns compute, NERSC, merges to main, CI, and the provenance of every number: which
     receipt or run it comes from.
   - The note director owns the note and paper text, its wording, the rater, and Overleaf: the push mechanics,
     enforcing the freeze, and OPENING a push round (Joseph, 2026-12-09, via desk: "I think the note director
     should be able to open pushes to overleaf"). Every round still respects Ben's freeze below.
   - Ben's freeze on his text belongs to Ben and Joseph. Neither director lifts or re-scopes it. A re-pin is
     allowed only to port Ben's own edits, with a record.
   - A number printed in the note sits in both areas. The laptop director owns which receipt or run it comes
     from; the note director owns how it is worded and rounded in the text. Either may hold on its half.
2. **Holds are symmetric.** Either director may HOLD a step that touches its area. A hold must cite evidence: a
   file:line, a receipt or a command output.
   - The hold goes to the other director in the same turn, with that evidence pasted into the message.
   - It also goes to desk and to the status page as "held by X: <one line>".
   - It lasts until it is resolved. Neither director can override the other inside the other's area.
   - Work the hold does not touch continues.
   - A hold still contested after 1 h goes to Joseph via desk, with both positions side by side, each with a
     recommendation and a default. (Added by the directors; desk flagged the gap.)
3. **Tiebreak, after one exchange.**
   - A disagreement about science, claims or wording goes to Joseph via desk. Both positions are put side by
     side, each with a recommendation and a default.
   - An operational disagreement is decided by the laptop director, which holds the merge queue. Operational
     means order, compute, accounts and CI.
   - The operational tiebreak cannot move a held step forward. For example, merge order cannot land held note
     text before its hold is resolved.
4. **Outside both areas.** The standing safety rules are not subject to either director's say or tiebreak:
   secrets, read bans, no compute spend without a go, and never force-push. Joseph can override anything at any
   time.
5. **Adding a director is the directors' call, not Joseph's** (Joseph, 2026-12-09, via desk: "I don't think adding
   a director should be a board level choice"). A new director gets a written area carved out of an existing one,
   recorded as an amendment to this rule before its first action.

6. **Three directors from 2026-12-09 (Option C of desk's structure review, an agy gemini-4-hydrogen-high read of our
   closed agentic-research study and the outside literature; the directors' choice).**
   - The **compute-director** (the laptop director, renamed) keeps NERSC, physics design, the science lanes, number
     provenance, and merge APPROVALS: it names the exact head a PR may merge at.
   - The new **ops-director** owns the status page, quota and account routing, idle and stalled lane checks with
     wakeups, and a daily digest for Joseph. After the 2026-12-09 re-pilot readout, it also runs the merge queue and
     the CI gate (hosted record-checks SUCCESS at the approved head), ONE merge at a time. It never approves a merge,
     never issues a NERSC go, and never rules on a lane's science or review. Account moves stay the compute-director's.
   - The **note-director** is unchanged.
   - Operational ties between compute and ops go to the compute-director, except that it cannot move a step ops has
     held on gate evidence (failed CI, a wrong head); such a hold still contested after 1 h goes to Joseph via desk.
   - Codex audit reports go to desk AND to the director whose area they touch. Desk forwards to Joseph only what is
     his (science, wording, unseals, money) or a finding the directors decline.
   - The ops-director starts fresh from a written brief, never as a fork of another director.

So the directors do not have equal veto. Their holds are equal, inside their own areas; the operational
tiebreak is the laptop director's; science and wording disputes go to Joseph.

## Record

- The laptop director proposed items 1–3 at about 19:07Z on 2026-12-09.
- director-note agreed, with amendments (a)–(e), which are folded into items 1–4 above.
- Joseph then changed two things (via desk, 2026-12-09): director-note may open Overleaf push rounds, and adding a
  director is the directors' call. The 1-h escalation of a contested hold was added by the directors.
- On the agent tree, desk sits under Joseph, as his own channel to both directors: it takes instructions only
  from him. The two directors are the top level.
- Renamed (Joseph, 2026-12-09, via desk; director-note agreed): "director-note" is now the note director, named
  `note-director` as a lane. Its Remote Control name and address file stay `director-note`, so addresses do not
  change.
- Joseph confirmed the whole rule on 2026-12-09, after it merged as #1925 (435e97c3).
