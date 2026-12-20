# OUT-commit check (2026-12-20)

`out_commit_check.py OUTDIR RELDIR [--extra NAME]...` checks that a launcher OUT was committed whole and byte-equal,
BEFORE anything in it is read. Every file under OUTDIR must be in HEAD at RELDIR, with `*.out` and `*.err` stored as
`*.out.txt` and `*.err.txt`, and with the same sha256. HEAD's RELDIR must hold nothing else except the `--extra` names,
and `git status --porcelain --ignored` must be empty there. Run it from the checkout that holds the receipt commit.

**Why:** the MS139 smoke OUT commit 974122f4 lacked `s.out`. `.gitignore:14` matches `*.out`, and `git add <dir>`
skipped the file without a message, so cov2d could not register the jobs until f7ace3d8 added `s.out.txt`. The
director asked for this check, plus a test that plants an ignored file, before the MS139 submit.

**Tests:** `python3 -I -B test_out_commit_check.py` runs 11 cases on a planted repository. On the real OUT it gives:
- at f7ace3d8, `OUT-COMMIT OK files=8` (`--extra console.txt --extra console-rc.txt`);
- at 974122f4, `s.out.txt is not in HEAD`, then `OUT-COMMIT REFUSED`.
