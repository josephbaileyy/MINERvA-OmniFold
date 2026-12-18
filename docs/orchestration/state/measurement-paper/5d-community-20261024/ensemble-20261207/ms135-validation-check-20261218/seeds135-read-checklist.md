# seeds135: tier3-design's read checklist (pre-written 2026-12-18, before the fetch)

**Why:** DIR-RULING-SEEDS135-RUN-1218 gave the RUN to ibu-chi. tier3-design keeps science ownership of seeds 135 and
reads its fetch and verdict before seeds139 cites them. The source is `../arrays-a-20261210/README.md:40-47`, the
seeds class's fix-validation and definition paragraphs at f8e5d96c, plus the checks those lines point to
(`../fixval-20261212/README.md`, "The checks" and "ENSEMBLE (A) at the fixed producer").

**Order:**
1. ibu-chi commits the fetch receipt UNREAD.
2. tier3 reads it after that commit.
3. tier3 sends one director message, with a PASS or FAIL per item and counts only.

Every digest below is read from its committed file at read time and compared there, never typed.

| # | item | source line | what the fetch must show |
|---|---|---|---|
| S1 | Size and roster | README:28-31 | The seeds roster has 80 members (`C_seed` × `fine-grid unfold`). The fetch must hold 80 done markers, one per roster name, at PASS. Any other count FAILs, and the count is printed. |
| S2 | Route | README:40-41, :44-45 | Each run record is `fixval/ens_data_fix.py --fix-validation`, wrapping a byte-identical `ensemble_data` (`fixval_route`). A seeds member run by plain `ensemble_data` FAILs. |
| S3 | The fix-files pin | README:41, :43 | `--fix-files fix-files-ki113.json --expect-fix-files-sha256` equals that file's sha256 in git. The file is `ensemble-fix-files/1` and declares #2116's four files at their M' digests. |
| S4 | Producer | README:37-39 | Every record's producer is M' `a4fde1d9…`, the table's seeds `producer_commit`. |
| S5 | C-BIND `kind: fix-validation` | README:42 | Each member's binding to its stored S1 reference passes. The `xsec_flat` identity (`ens_identity.check`) holds at the declared dtype rtol (float64 1e-12), and c_b = 0 cells are exact. The runtime power check fails the OLD numbers on at least 50% of class-(a) cells. `check_rerun` passes for everything else. |
| S6 | The six swaps | fixval README:102-128 | Each record lists its six swaps, each checked against the pinned function. The capture must equal the remade product in bits and shape. |
| S7 | Code binding | README:44-45 | `code_files` binds `fixval/*.py`, so the records' wrapper digests include the five fixval files. Those digests must equal the files on main, which are on the freeze-ms139 WATCH list (2026-12-18T07:25Z). |
| S8 | Definition | README:46-47 | Every record says DEF 135 (the table's `definition` field). This is a fix validation, not a v2 (139) number. A 139 value anywhere in the seeds135 records FAILs. |
| S9 | C-REPEAT and debug | README:51-52 (debug members); C-REPEAT per ENSEMBLE §5 | C-REPEAT PASS for the repeat job. The four debug members (`S1seed45_b1_j101`, `S1seed48_b11_j111`, `S1seed51_b10_j110`, `S1seed54_b20_j120`) PASS in the debug receipt. |
| S10 | ibu-chi's verdict | the verdict file | It says PASS 80/80, and its member set equals S1's. A STOP or FAIL on any member means seeds139 does not cite until the director rules. |
| S11 | The seeds139 citation | README:47; director 2026-12-18T07:26Z | seeds139's `--reference-free` validations are these done markers, by sha256. Its generator's C-SAMECODE (the seeds135 deploy's wrapper and fixval digests equal the seeds139 build commit's) is met at the seeds139 build commit. |

**After the read:** tier3 sends the director one message with S1-S11, PASS or FAIL each, the receipt path, and its
commit. If S1-S10 all pass, S11 can be checked only when the seeds139 build commit exists. Until then it is reported
as WAITING, with its owner.
