# MINERvA-OmniFold

We measure MINERvA's inclusive charged-current cross sections with unbinned OmniFold: 2D against the published result
(arXiv:2106.16210), 3D with available energy, and 4D and 5D with q3 and W. PET is a study of methods, not a publication
uncertainty.

This page gives orientation. It is neither evidence nor permission: before you quote or decide something, open the source it
leads to. A result counts only once its evidence and records are committed.

## Rules for everybody
1. Some results are closed to you: what your private list names, or the safe search leaves out. Don't open them with any tool,
   and keep what they say out of shared folders, titles, messages and pushes. If you aren't sure, ask the director
   (results-director from about 9 January) first.
2. Search only with `/home/agent/director-tools/hub/repo_grep_safe.sh` (this repository) and
   `/home/agent/director-tools/hub/hub_grep_safe.sh` (the shared folder).
3. Every NERSC step needs its own signed go and runs through its launcher. A changed program needs a new approval.
4. Never open, copy or pass on logins or keys.
5. Publishing, contact with people, spending money and NERSC requests (hours, space, tickets) need Joseph's yes. The four
   directors decide the rest ([rule](docs/orchestration/DECISION-20261228-four-equal-directors.md)).
6. This repository is public, every branch included. Ask the director (results-director from about 9 January) before pushing data; numbers of the coming release
   (version 1.0, "version 2" in our records) may go in, marked preliminary.
7. Never make up or correct a number, citation or name from memory. Look at the actual result before you say it's done.

## Look up when you need it
| You need | Open |
|---|---|
| What you may do now | ask whoever gave you the task; [docs/CURRENT_WORK.md](docs/CURRENT_WORK.md) lags behind |
| What is valid and what must not be quoted | [RESULTS-STATE](docs/orchestration/RESULTS-STATE.md) (not complete for version 2) |
| A number | [VALIDATION_LEDGER.md](VALIDATION_LEDGER.md) (not version 2's numbers; for those: [START_HERE.md](START_HERE.md)) |
| Folders, programs, a small repeat | [REPOSITORY_MAP](docs/REPOSITORY_MAP.md), [small example](reproduction/minimal/README.md) |
| Searching from another checkout | add `--ref=origin/main`: without it the repository search reads the main checkout, which can be old |
| Evidence, by task | [EVIDENCE-ROUTES](docs/orchestration/EVIDENCE-ROUTES.md) |
| Before you change code | [KNOWN_ISSUES.md](KNOWN_ISSUES.md) |
| What was tested already | [TESTS.tsv](docs/orchestration/TESTS.tsv) |
| Before you plan a campaign (required) | [CAMPAIGN-REVIEW](docs/orchestration/CAMPAIGN-REVIEW-20260929.md) |
| Process rules | [docs/orchestration/PLAYBOOK.md](docs/orchestration/PLAYBOOK.md) |
| Reading limits; prompts to other models | [READING-RULES](docs/orchestration/READING-RULES.md) |
