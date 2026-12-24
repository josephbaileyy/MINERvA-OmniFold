# Overleaf round 16: what was pushed, 2026-12-22

**Pushed** 2026-12-22T02:01:54Z to the Overleaf project's GitHub repository (MINERvA-OmniFold-Analysis-Note, `main`): commit cd24110d9325ba1d2c4045a48eb400697ecca31f on 8ea0c330ca52d11c0d6381b4c2699f3c7e16df26. Someone then has to pull it into Overleaf from Overleaf's GitHub menu.

**Approval.** Joseph, via desk, 2026-12-22: "yes it can push the new changes". The approved list is the one below. The director approved the push script by sha.

**Source.** note/v1 7d4583967a65e23d2deb7677463ca8d356045847 (#2537). Ben's edits (Overleaf 3f39f14) went into note/v1 first, byte for byte, at 1bb7c24f0a7126a1c380b43dced6af11ceec60db.

| Item | File | Before | After |
|---|---|---|---|
| Fig. 3(b) | figures/runperiod_steps.pdf | after-unfolding bars from the earlier bootstrap | bars from the KI-113-fixed bootstrap, -12% to +12%; points unchanged (record: note-ki113-fig3b-20261221) |
| Sec. 6 | sec6_conclusions.tex | "Some compare extracted cross sections ... [T2K, MicroBooNE]" | "One of them compares extracted cross sections ... [T2K]" |
| App. D | appD_reproducibility.tex | "contains approximately 20 MB of derived inputs," | "is an 18.2 MB archive of derived inputs and replay code, with" |
| References | technote.bib | 27 entries without journal data, Gran:2013kda without a DOI, Andreassen:2021zzk as an article | completed, DOI added, workshop paper. The note cites only the last two. |
| AI Use Disclosure | main_note.tex | "Opus 4.7, 4.8, 5, and 5.5" | "Opus 4.7, 4.8, 5, 5.5, and 5.6" |

Two changes that do not print: the README's "Last sync" line, and two "eprint-only" comments in technote.bib. The director ruled that both could go in, and desk was told.

**Unchanged:** Secs. 1, 2 and 3, the title and the abstract equal 8ea0c33. The push script checks this.

**Left out, not on the approved list:** the Sec. 5.2 definition-ratio passage (ac9bbe007), the NoteRecords2026 link, the Huang:2025omnifold arXiv category (#2449), and #2434's source comment in App. D.

**Receipts**
- `push-output.txt`: the push script's output, ending STEP7 :: OK.
- Final diff 8ea0c33..cd24110d: sha256 72be278c31f9d4f7ab6643e34ae0945c8084c0e5e1aeb06cefe6dc26f2420709, 6 files (`git diff` in the Overleaf repository reproduces it).
- sync_build.sh 918e680f4e8bbf2210ddc3d6a7625baec49092b9c4f243353d9698aecdd676ce: 29 pages, 155 labels with none renumbered, phrases 112/112.
- Push script step7-r16-7d458396.sh 4a9330eed6835e87432f486925b73a188babf6810bcd111b78a5438fb94546ee.

**Undo:** a normal revert commit of cd24110d, pushed the same way with its own approval.
