# Code cited by run record b5d82620 and its ERRATUM, by commit and sha256 (2026-12-02; a pointer, not an edit)

The record (`a0l.json`, `stdout.txt`, `rc.txt`) and `ERRATUM.md` cite code by sha256. The code at those paths has since
been replaced by v2, so this file gives the commit holding each cited version. The shas were checked with
`git show <commit>:<path> | shasum -a 256`.

| cited as | path | commit | sha256 |
|---|---|---|---|
| a0l.py 7f7e1c48 (the run's code) | `amendA/a0l/a0l.py` | `b00fac6efe524f026fb4c1b973dca60f46d3b59a` | `7f7e1c48ceb24cd10cf7ea79135db31865801db71cb1a8e0dc01d36d277f85ad` |
| fdbias_truths.py b48cd039 (ERRATUM.md:15) | `amendA/adapters/fdbias_truths.py` | `fed34b33c36da48385b69f04a4b6cb8da20b4b34` | `b48cd039c3d7a20ffb438fc12a7aab4531d3fb0ba09ded14d2822b215323315d` |

The run itself is commit `b5d82620d6fbe66f5b14ef6c78ce7cd2d4b5f33e`. Its `a0l.json` records head b00fac6e in
`controls.head`.
