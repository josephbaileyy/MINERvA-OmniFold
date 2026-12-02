# DECISION 2026-12-02: Joseph's answers on the freeze, posting, the Ben ledger, compute, readers, deletion and readability

**Joseph's decisions, recorded by the director**, 2026-12-02 at about 17:30Z, in answer to the director's list of open
questions. His words are quoted verbatim, typos included. Where an item says how the director applies an answer, that
is the director's, and Joseph may veto it.

**Builds on:**
- DECISION-20261130c: only publishing and outside contact are Joseph's.
- DECISION-20261202-note-stays-open-during-bens-read.
- DECISION-20261202-joseph-nothing-is-v2-only.

## 1. The numbers freeze: 2026-12-11, soft

> "let's do 12/11 but this is a soft deadline"

- Lanes plan to freeze numbers by 12/11.
- A result that lands a little later is not dropped just for the date. The director decides case by case whether it
  still fits the posting.

## 2. Posting: during the trip, soft

> "b but also soft"

- Option (b): post during the trip (12/13-12/27), once Ben is done, with Joseph doing the arXiv and Zenodo steps.
- The director prepares everything so that each step is one action for Joseph. Posting itself stays Joseph's.

## 3. A ledger of fixes for Ben, sent in batches

> "let's prepare a ledger I can give to Ben but let's batch it so I don't overload him and in case our own changes
> change"

- The fixes to the text Ben has frozen (the title, the abstract and §1) go into a ledger for Ben. Each row gives the
  printed claim, the problem, the record it rests on, and proposed wording.
- **Batch 1** holds the claims audit's six items: abstract #8 and #12, §1 #21, #17's §1 copy, and #7 and #9.
- **Each batch is re-checked against the current note and records before it goes to Joseph.** A row that our own later
  changes have overtaken is revised or dropped.
- Joseph sends each batch to Ben. That is outside contact, so it is his.

## 4. CPU compute: Delta or the GPU allocation, for now

> "yes let's use delta or gpu for now"

- No request to NERSC for more CPU hours for now.
- m3246 has 108.2 CPU node-hours left at project level (12-02 15:37Z, receipt in #1641). Bulk work goes to m3246_g or
  Delta, each move with a reproduction test (Joseph, 11-29 and 11-30).

## 5. The hub, and which readers may be used

> "okay sounds good with the  recommendations and we also have agy gemini and claude"

The director's three recommendations are adopted:
- **Claude Code is pinned on the hub for the trip.** It is updated by hand only after the usage-limit watchdog has been
  re-tested on the new version, because the watchdog matches that version's menu text.
- **The stopped GCP VM's disks are deleted once the desktop hub works,** after the director confirms nothing on them is
  needed.
- **codex-school2 may be a fallback reader for lane reads when codex-school is out.** The account used is recorded on
  each read. This supersedes the 12-02 rule that lane reads never fall back to codex-school2.

**Readers available for two-family reads:** codex-school, codex-school2, agy (Gemini), Claude, and Grok until it ends
on 12-05. "Two-family" still means two different model families: codex-school and codex-school2 are one family.

## 6. Deleting what isn't needed

> "I think we can delete anything we don't need no?"

How the director applies it:
- Data shown to be unneeded may be deleted without asking Joseph again. "Unneeded" means:
  - a written manifest of literal paths;
  - evidence that nothing reads them;
  - for archive data, a check that restore still works without them.
- Pre-freeze provenance on `main` still leaves only by the route in `CLAUDE.md`.
- Anything a lane's committed record or receipt points to stays.
- First application: the agentic-archive backup (the 40 GB plaintext `objects/` store and old snapshots). minerva-lib
  first shows what restore and incremental capture need, and the director reviews the deletion manifest before anything
  is deleted.

## 7. Readability moves: no hard section pins, and agreed moves are taken

> "none of our sections or subsections should be hard pinned and a move that agents agree improve readability should
> be taken / we should also do as much as we can for before Ben's read"

- **No section or subsection number is a hard pin.** The posting-readiness check's pins on 3.3 and 5.3.3 become
  checks on labels, so a move renumbers safely.
- **A move that readers from two families agree improves readability is made.** If they split, a third family breaks
  the tie. The held moves are now taken under this rule:
  - §4.2 → §5, with a new uncertainty-budget subsection;
  - the PTMC/IBU passage, respecting its own DECISION's content rules;
  - the AI-assistance paragraph in §2.4.
- Every move keeps its checks: verbatim moves are checked against a move map, and new text gets a two-family read for
  meaning. The note gates also run (check_sec4_receipts bindings, limitations_export, check_body_pointers,
  FROZEN-NUMBERS, and build_all with 0 undefined references).
- **As much as possible is done before Ben finishes his read.**
- **Ben's freeze on the title, the abstract and §1 still stands,** because it is Ben's text. Readability suggestions
  for those parts (§1.2's included) go into the ledger in item 3.

## 8. The appendix move: decided by the same rule

> "like the spirit of my answer for 7, we should do whatever improve readability"

- The shared draw/surrogate protocol move to App. A.4.1 (dropped on 12-02) is re-judged under item 7's rule.
- If two families agree it improves readability, it is made, with short summaries kept where batch 2 set them, so the
  counts stay explained.
