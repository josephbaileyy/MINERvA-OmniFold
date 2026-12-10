# Second read 1 of W-T1e (PR #1987 at e89f673b), by ibu-chi through the Copilot CLI

The run:
- GitHub Copilot CLI 1.0.124, `--model auto`, which ran gpt-6-luna (`usage.json` modelMetrics);
- rc 0 (`rc.txt`), from 2026-12-10T12:51:14Z to 12:53:07Z (`start_utc.txt`, `end_utc.txt`).

The packet was `git show` excerpts, all line-numbered:
- the four code files at `2336190c`;
- the spec and the package README at `e89f673b`;
- the spec's errata 1–2 and `t1-go/README.md` at `14821222` (#1986's branch).

The prompt (235,104 B, sha256 `f65367b34698344f644a70942ff4c475c646b4f0da71bb88e5f62a21537766e3`) holds copies of
tracked files, so it is not committed. `sha.txt` names the shas it was built from. `report.txt` is the reader's report,
verbatim.

ibu-chi's check of each finding against the code went to the fs4-readout lane by message. The package README's section
"What the read of e89f673b changed" records the outcome.
