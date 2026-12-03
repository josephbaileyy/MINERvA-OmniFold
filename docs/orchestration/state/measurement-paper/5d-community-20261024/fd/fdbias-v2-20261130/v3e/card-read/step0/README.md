# FDBIAS V3E package (b), step 0: the public-tag fetch of G18_02b's cards (for the director's sha review; NOT RUN)

**By** limitation-resolver, 2026-12-03. **Under** the director's ruling CR-1 of 2026-12-03 (YES, with conditions) and
ruling (b) of 2026-12-02. Ruling (b), verbatim: "The card read is limited to config/G18_02b/ itself plus the top-level
generic files that V3E's CommonParam row needs. Never config/G18_02a*, any spline, xsec or plot file."

**What step 0 is for.** Package (b) checks the installed v3_00_04a cards on NERSC by hash against the public GENIE tag
(R-3_00_04, commit `15f29561`), the way package (a) checked TuneId. Step 0 fetches the tag's copies once. That fixes
the read set (the file names) and the pins (the sha256 values), and gives the local class-name extractor its sealed
input. It is local only: nothing is written on NERSC or into the repository.

| file | sha256 | what it does |
|---|---|---|
| `fetch-g1802b.py` | (see the commit message) | The fetch. Run as `python3 -I fetch-g1802b.py <sealed dir>`. |
| `harness-fetch.py` | | 30 cases against a fake GitHub that replaces only `get()`, so the bytes under review carry no test hook |
| `mutants-fetch.py` | | 29 mutants, each killed by its named case (inventory and tally reconciled) |

## The CR-1 conditions and where each one is enforced

| condition (the director, verbatim in substance) | enforced by | harness case |
|---|---|---|
| resolves the tag to commit 15f29561, refuses on any mismatch | `resolve_tag()`: the ref name, at most one annotated-tag hop, type commit, exact sha; nothing is fetched or written before it passes | `tag-mismatch`, `tag-not-commit`, `tag-wrong-ref`, `annotated-wrong`, `annotated-tag` |
| fetches only config/G18_02b/ and config/CommonParam.xml | only the regular files directly in `config/G18_02b/` (subdirectories are recorded in the sealed manifest, never followed or printed) and the one generic path; every API entry's `path` must equal the expected path; raw URLs are built from the commit sha, never from an API-supplied URL | `pass` (the exact URL set), `path-outside`, `common-wrong-path`, `symlink-entry`, `submodule-entry` |
| refuses any other path, G18_02a* explicitly | a case-insensitive `g18_02a` refusal on every name and path, including directory entries; a name allowlist (letter-initial) and traversal refusal | `g1802a-entry`, `g1802a-path-field`, `g1802a-dir-entry`, `name-numeric-start`, `name-traversal` |
| writes only into the sealed 0700 dir | the dir must not exist (the parent must); `mkdir` 0700, files `O_EXCL\|O_NOFOLLOW` 0600; written only after every file's git-blob sha1 and size match | `pass` (modes, exact file set, SHA256SUMS, manifest), `out-exists`, `out-parent-missing`, `blob-tampered`, `size-mismatch` |
| prints only file names, sizes and shas | stdout is `FETCH TAG <commit>`, `FETCH FILE <path> <size> <sha256>`, `FETCH PASS files=<n>`, or one `FETCH FAIL <fixed reason>`; no exception text; stderr is /dev/null | every case checks each line against the four formats and scans for planted numeric sentinels (plain, exponent, CDATA, entity, a commented G18_02a id); `internal-no-text`, `network-error`, `stderr-silenced` |

**Not mutated (double guards, so each mutant would be equivalent):**
- the size half of the blob check;
- `check_path`'s allowlist on listed files, since `entry_ok` already pins the path;
- the CommonParam reply's type check;
- the duplicate-path check.

**Untested by design:** `get()` itself (urllib, a 30 s timeout, an 8 MiB cap, a generic User-Agent, no credentials).
It is replaced in every case, and only the real run exercises it. <!-- absence-ok: a scoping statement about this harness's coverage, not a claim that a result does not exist -->


**After the director's sha review**, it is run once:
`python3 -I fetch-g1802b.py <scratchpad>/g1802b-sealed`
- Its stdout is committed (names, sizes and shas only).
- The sealed dir is never committed and never printed.
- Any numeric G18_02b value that reaches a session or a commit is an incident (CR-1), to be reported to cov2d and the
  director at once.

## The one fetch run (done)

The run was made under the director's GO of 2026-12-03 for one run of `0d6fe853…`, at 19:37:18–20Z. It printed
FETCH PASS, rc 0, and `run/stdout.txt` was committed at 31ef09d8 before it was read. The fetched files:
- `config/CommonParam.xml`;
- `config/G18_02b/ModelConfiguration.xml`;
- `config/G18_02b/TuneGeneratorList.xml`.

Their sizes and sha256 are in `run/stdout.txt`. The sealed copies stay outside every worktree and are never opened in a
session.

## Step 0b: the class-name extractor (for the director's sha review; NOT RUN)

| file | what it does |
|---|---|
| `extract-classes.py` | `python3 -I extract-classes.py <sealed dir>`. It requires the exact sealed file set, with each file at its pin (the three shas in `run/stdout.txt`), before it parses anything. Only `<param type="alg">` text is considered, cut at the first `/` so the Config selector is dropped. It prints `CLASS <file> genie::<Name>` only for a strict `genie::[A-Za-z][A-Za-z0-9_]*` token, sorted and de-duplicated per file, then `EXTRACT PASS classes=<n>`, or one `EXTRACT FAIL <fixed reason>`. Every line is printed after every file has been parsed, so a failure leaves no partial output. It writes nothing. |
| `harness-extract.py` | 17 cases on planted fixture cards (never the sealed copies). Every case checks each line against three formats, and that no sentinel prints: numeric values (plain, exponent, CDATA, entity), parameter names, Config selectors, non-class alg values, comments, processing instructions, a G18_02a id. `production-pins` ties PINS to `run/stdout.txt`. |
| `mutants-extract.py` | 19 mutants, each killed by its named case. |
