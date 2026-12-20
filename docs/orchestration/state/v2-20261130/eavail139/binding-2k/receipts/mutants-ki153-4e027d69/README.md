# binding-2k: KNOWN_ISSUES 153 item (5), the INVALID mutant re-run under the narrowed BROKEN rule

Runs 1 and 2 at 35c5ded9 (`../mutants-ki153-35c5ded9/`) scored 118/119 killed, 0 SURVIVED, 1 INVALID. The INVALID
mutant was connect:DERIVE_DROPS_A_KEPT_LINE. The spot check there showed two things: its named test FAILs, and the
IndentationError comes from the rendered connect's embedded python (`File "<string>"`), not from make_connect_2k.py.

The director ruled fix (a). The runner now counts a broken-class line against a mutant only if that line's traceback
has, as its nearest frame, either the mutated file itself or no file at all (fail closed). A self-check runs before the
baselines.

**Limit of the narrowed rule (director: state it plainly).** An error inside the rendered connect (its embedded
python, `"<string>"` / `"<stdin>"`) no longer marks a mutant INVALID. A kill that comes with such an error therefore
rests on the named test's assertion alone (FAIL, not ERROR). The rule still makes a mutant that breaks the mutated
file's own code INVALID, and the self-check proves that on every run.

## Run 3 (`run3-selfcheck-fail/`): stopped by its own self-check, nothing scored

- Head 7d46b8c5e8a0857e2f21651ea333f46ae16c0cbc, runner 96b3862a.
- Gate `gated_ki153_run3.sh.txt` bcaea0ae (DIR-OK-KI153-5-RUN3, ops GO slot 1).
- START 2026-12-18T22:59:46Z. END 22:59:48Z, rc 3: "the broken-mutant self-check failed", before any baseline.
- The self-check verdicts were own_indent = killed (wanted INVALID), own_name = INVALID, embedded_string = killed.
- The fault was in the case, not the rule. The case appended `    zz_ki153 = 1` to make_connect_2k.py, where it only
  continued the file's closing `if __name__ == "__main__":` block. The import then raised IndexError, not
  IndentationError.
- Fixed at 4e027d69: the line now goes at line 1, where it is a compile error naming the file.

## Run 3b: `--names DERIVE_DROPS_A_KEPT_LINE`

- Head 4e027d69dc1feaba422088a88edd03811c919f6e (lane/ki153-5-20261218).
- Runner mutants_2k.py sha256 8150acbc2d89e9ff27fc83b7b81bee5ffb2e7f8562c6d1d25a18ae4a4b48c1d6.
- Harness test_connect_2k.py 51f13687, unchanged.
- Gate `gated_ki153_run3b.sh.txt` f9abf518 (DIR-OK-KI153-5-RUN3B, ops GO slot 1 23:03:40Z). One python, nice 19, BLAS 1.
- START 2026-12-18T23:03:53Z. END 23:12:07Z, rc 0. PEAK_RSS_KB=198236. Clone clean after.
- `run3b-run.txt` (verbatim):
  - self-check: {'own_indent': 'INVALID', 'own_name': 'INVALID', 'embedded_string': 'killed'} ok=True
  - baseline test_binding_2k.py: rc=0 tests=56 not_ok=[]
  - baseline test_connect_2k.py: rc=0 tests=63 not_ok=[]
  - connect:DERIVE_DROPS_A_KEPT_LINE: killed (test_kept_lines_byte_for_byte_in_order FAIL (+5 more))
- `mutants-2k-run3b.json` holds the full record, `self_check` included. `slot-rows.txt` holds this lane's run 3 / 3b rows.

**KI-153 (5) total: 119/119 killed, 0 SURVIVED, 0 INVALID.** That is 118 at 35c5ded9 under runner 5139a92e, plus this
one at 4e027d69 under runner 8150acbc. The two heads differ only in mutants_2k.py and receipts.
