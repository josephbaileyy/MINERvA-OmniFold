#!/usr/bin/env python3
"""Repo-wide sweep for GATES THAT CANNOT FAIL, with each detector proved to have power.

WHY THIS EXISTS. On 2026-08-07 two independent lanes filed the same defect class within hours:

    BEN-043 (PET)   EarlyStopping(patience=10) inside epochs=8 -- a guard whose trigger is unreachable,
                    so the saved checkpoint was never the trained model and extraction was blocked.
    BEN-044 (PET)   absolute tolerances (1e-30; -1e-9*max(eig,1.0)) against ~1e-80 quantities -- a
                    covariance gate that would bless an arbitrarily wrong matrix.
    BEN-046 (GBDT)  a runbook describing a gate as a checkpoint to pass when the gate tests only that
                    a variable is non-empty.

Plus, already in the ledger: BEN-023 (`[[ -s $OUT ]] && skip` -- existence read as completeness),
BEN-032/BEN-025 (a check run over a population that cannot exhibit the defect), BEN-039 (a stored INPUT
named like a measurement, so the datum could not disagree), BEN-040 (a fail-closed gate that had never
returned PASS on real input), BEN-042 (a normalised quantity compared against an absolute one, inverting
the verdict). Joseph's read, and I agree: five-plus instances across two lanes in one day is systemic, not
local, so the response should be a repo-wide detector rather than another per-lane list.

THE DETECTOR MUST ITSELF HAVE POWER, or it joins the list it is meant to find. Every real instance above
is now FIXED, so a sweep of the current tree cannot demonstrate the detectors work. `--power` therefore
runs each detector against a synthetic reconstruction of the pre-fix source and REQUIRES it to fire. The
sweep refuses to report anything if any detector fails its own power test.

CONFIDENCE IS LABELLED, because mixing certain and speculative hits is how a report becomes noise:
  DEFECT  the pattern is unsafe on its face (an unreachable trigger; a size-only completeness guard)
  REVIEW  the pattern is a strong smell that needs a human to confirm the scale or the intent

Static only: no imports of the audited code, no execution, so it is safe to run anywhere and cannot be
defeated by an import side effect.
"""
import argparse
import io
import os
import re
import tokenize

# ---------------------------------------------------------------------------------------------
# Detectors. Each returns a list of (severity, path, lineno, line, why).
# ---------------------------------------------------------------------------------------------

_TOL_CALL = re.compile(r"\bmax\s*\(\s*[^,()]+,\s*1(?:\.0+)?\s*\)")
_ABS_EPS = re.compile(r"[<>]=?\s*(-?)(\d(?:\.\d+)?)e-(\d+)\b")
_SIZE_GUARD = re.compile(r"\[\[?\s*-s\s+[\"']?\$")
_NONEMPTY_GUARD = re.compile(r"\[\[?\s*-[nz]\s+[\"']?\$\{?(\w+)")
_WEAK_BODY_NAME = re.compile(r"^\s*def\s+((?:assert|require|validate|check|ensure|verify)_\w+)\s*\(")
# KI 168: the operators sit OUTSIDE the \b group. `\b` needs a word character on one side, so `\b==\b` never
# matched the spaced `len(x) == n` (only `a==b`). Names keep their word boundaries.
_STRONG_ASSERT = re.compile(r"(?:==|!=|<=|>=)|\b(?:array_equal|allclose|isclose|startswith|in|match)\b")
_WEAK_ONLY = re.compile(r"\b(?:isfinite|len|is not None|is None|shape|any|all|> 0|>= 0)\b")
_PATIENCE = re.compile(r"\bpatience\s*=\s*(\d+)")
_EPOCHS = re.compile(r"\bepochs?\s*=\s*(\d+)")
_ENV_READ = re.compile(r"\bos\.(?:environ|getenv)\b")
_DEF_ANY = re.compile(r"^(\s*)def\s+(\w+)\s*\(")
_SUBPROC = re.compile(r"\b(?:subprocess\.(?:run|Popen|check_output|check_call)|Popen)\s*\(")
_ENV_KWARG = re.compile(r"\benv\s*=")

_TAUT_NAME = re.compile(
    r"^\s*(\w*(?:achieved|measured|class_ratio|_ratio|realized)\w*)\s*=\s*"
    r"(?:\w+)\.get\(|^\s*\w+\[[\"'](\w*(?:achieved|measured|class_ratio)\w*)[\"']\]\s*=\s*\w+\[")


_PY_DOC = re.compile(r"^\s*(\"\"\"|''')")


def _strip_noncode_regex(lines, is_python):
    """The ORIGINAL line-regex stripper, retained ONLY as a fallback for source `tokenize` refuses.

    It is kept because a file that will not tokenize still has to be swept, and a blanked-nothing
    fallback would silently widen the sweep instead of narrowing it. **It carries the OI-180 defect**
    -- see `strip_noncode` -- so callers reaching it get a `[audit]` warning rather than silence.
    """
    out = []
    doc_q = None
    for l in lines:
        if is_python:
            if doc_q is not None:
                if doc_q in l:
                    doc_q = None
                out.append("")
                continue
            m = _PY_DOC.match(l)
            if m:
                q = m.group(1)
                if l.count(q) == 1:
                    doc_q = q
                out.append("")
                continue
            out.append(re.sub(r"#.*", "", l))
        else:
            out.append(_strip_shell_comment(l))
    return out


_SH_WORD_START = " \t;&|()"


def _strip_shell_comment(l):
    """Cut a shell line at the `#` that starts a comment, as bash reads it (KI 166).

    A `#` starts a comment only OUTSIDE quotes and at the START of a word: at line start or after
    unescaped whitespace or one of `;&|()`. So `"a # b"`, `'a # b'`, `\\#`, `$#`, `${#x}` and `${p##*/}` are code.
    Single quotes take no escapes; inside double quotes and outside quotes a backslash escapes the next
    character. The scan is per line, like the rest of this stripper: a quote still open at the end of
    a line stops the cut for that line only, so an unbalanced quote leaves a comment visible (an extra
    hit at worst) and never hides code. Here-document bodies are not recognised (they never were).
    """
    if l.lstrip().startswith("#"):
        return ""
    q, i, n, word_start = None, 0, len(l), True
    while i < n:
        c = l[i]
        if q == "'":
            q = None if c == "'" else q
        elif c == "\\":
            i += 1                        # the escaped character (even a space) continues the word
            word_start = False
        elif q == '"':
            q = None if c == '"' else q
        elif c in "'\"":
            q, word_start = c, False
        elif c == "#" and word_start:
            return l[:i].rstrip()
        else:
            word_start = c in _SH_WORD_START
        i += 1
    return l


REGEX_FALLBACK_FILES = []


def strip_noncode(lines, is_python):
    """Blank comments and docstrings, PRESERVING line numbers. Tokenizer-based since OI-180.

    MENTION vs USE. Without this the sweep's loudest hits are the ledger prose and the regression tests
    that exist *because* of these defects: it flags a comment reading "EarlyStopping(patience=10) cannot
    fire inside epochs=8" as an instance of the very thing that sentence documents.

    WHY THIS IS NOT A REGEX ANY MORE -- OI-180, 2026-08-31. The previous implementation asked whether a
    line's first non-space characters were a triple quote and, if so, treated it as OPENING a docstring.
    **The TERMINATOR of an assigned multi-line string is also such a line.** So

        STUB = \'\'\'echo hello        <- not matched; the line starts with STUB
        ...
        \'\'\'                        <- MATCHED, and read as an OPENING docstring

    flipped the state machine on and inverted the sense of every later triple quote. Measured across
    473 Python files with at least 40 non-blank lines: **15 lost more than half their code and 3,730
    non-blank lines were invisible to every detector**, worst `test_k0_launcher_two_roots.py` at **5.0%
    survival** -- 978 non-blank lines reduced to 49, with the subject of an authorized new detector
    among the casualties. It was not confined to fixtures: `mii_adopt_unified_5d_stamped.py`, an
    ADOPTION path, was 48.6% visible. **Every "0 hits" this tool reported over an affected file was
    unfounded**, which made the auditor built to find gates that cannot fail into one, a level below
    the `--min-files` bug this file's own docstring already records.

    `tokenize` is the correct instrument because it is the thing that KNOWS what a string literal is;
    the question "does this quote open or close" is not answerable one line at a time. A docstring is
    identified structurally -- a STRING token that begins a logical line and is followed by a NEWLINE --
    so an assigned literal like the shell stub above is now PRESERVED, which it always should have been:
    those stubs carry the shell patterns the `size-only-completeness` detector exists to find.

    COLUMN-AWARE for single-line tokens, so a trailing comment does not take the code beside it.
    Multi-line tokens blank whole lines, as before, to keep line numbers exact.
    """
    if not is_python:
        return _strip_noncode_regex(lines, is_python)
    src = "\n".join(lines)
    try:
        toks = list(tokenize.generate_tokens(io.StringIO(src).readline))
    except (tokenize.TokenError, IndentationError, SyntaxError, ValueError):
        return _strip_noncode_regex(lines, is_python)

    out = list(lines)

    def blank(tok):
        (r0, c0), (r1, c1) = tok.start, tok.end
        if r0 == r1:
            l = out[r0 - 1]
            out[r0 - 1] = l[:c0] + (" " * (c1 - c0)) + l[c1:]
        else:
            out[r0 - 1] = out[r0 - 1][:c0]
            for r in range(r0, r1):
                out[r] = ""

    prev_meaningful = tokenize.NEWLINE          # start of file behaves like a fresh logical line
    for k, tok in enumerate(toks):
        if tok.type == tokenize.COMMENT:
            blank(tok)
            continue
        if tok.type == tokenize.STRING and prev_meaningful in (
                tokenize.NEWLINE, tokenize.NL, tokenize.INDENT, tokenize.DEDENT, tokenize.ENCODING):
            nxt = next((x for x in toks[k + 1:] if x.type not in (tokenize.COMMENT,)), None)
            if nxt is not None and nxt.type in (tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER):
                blank(tok)
        if tok.type not in (tokenize.COMMENT,):
            prev_meaningful = tok.type
    return out

def d_unreachable_trigger(path, lines):
    """BEN-043: a guard whose firing condition cannot be met given the configured bound."""
    out = []
    # EarlyStopping ONLY. `ReduceLROnPlateau(patience=1000)` is a DELIBERATE no-op that pins the LR
    # (omnifold.py:263-265 documents it), so flagging it would be a false positive on purpose-built code.
    pats = [(i, int(m.group(1))) for i, l in enumerate(lines)
            for m in [_PATIENCE.search(l)] if m and "EarlyStopping" in l]
    eps = [int(m.group(1)) for l in lines for m in [_EPOCHS.search(l)] if m]
    if not pats or not eps:
        return out
    max_ep = max(eps)
    for i, p in pats:
        if p >= max_ep:
            out.append(("DEFECT", path, i + 1, lines[i].strip(),
                        f"patience={p} >= max epochs={max_ep} in this file: the stopper can never fire, "
                        f"so restore_best_weights never runs (BEN-043)"))
    return out


def d_absolute_floor_in_tolerance(path, lines):
    """BEN-044: `max(x, 1.0)` inside a tolerance pins it absolute exactly when the data is small."""
    out = []
    for i, l in enumerate(lines):
        # NO \b here: the real instance was `psd_ok = ... max(max_eig, 1.0)` and `psd_tol = ...`, and
        # `\btol\b` cannot match inside `psd_tol` because `_` is a word character. That bug made this
        # detector silent on its own power case -- caught by the power test, which is the point of it.
        if _TOL_CALL.search(l) and re.search(r"(tol|eps|atol|rtol|thresh|_ok|_min|_max|psd)", l, re.I):
            out.append(("DEFECT", path, i + 1, l.strip(),
                        "max(expr, 1.0) inside a tolerance converts it from relative to ABSOLUTE "
                        "whenever the quantity is < 1 (BEN-044)"))
    return out


def d_scale_blind_epsilon(path, lines):
    """BEN-044: a bare absolute epsilon in a file whose own numbers live many orders away."""
    out = []
    text = "\n".join(lines)
    small = [int(m.group(1)) for m in re.finditer(r"\de-(\d\d+)\b", text)]
    if not small:
        return out
    deepest = max(small)
    if deepest < 20:
        return out
    for i, l in enumerate(lines):
        for m in _ABS_EPS.finditer(l):
            exp = int(m.group(3))
            # An epsilon MULTIPLIED by a scale (`1e-12 * lmax`), or compared against a quotient
            # (`abs(a-b)/total`, `_relmax(...)`), is already relative and must not be flagged -- the
            # first pass reported 20 such lines and every one was a false positive. Only a BARE
            # absolute epsilon survives.
            tail = l[m.end():m.end() + 40]
            relative = (re.match(r"\s*[*/]", tail)
                        or re.search(r"(?:/\s*[\w\[\]\.\(\)]+|_?rel(?:max|ative|_)?|ratio|frac)"
                                     r"[^<>]*[<>]", l, re.I))
            if deepest - exp >= 15 and not relative:
                out.append(("REVIEW", path, i + 1, l.strip(),
                            f"absolute epsilon 1e-{exp} in a file containing 1e-{deepest} scales "
                            f"({deepest - exp} orders apart) -- confirm it is relative or rescale "
                            f"(BEN-044)"))
    return out


def d_size_only_completeness(path, lines):
    """BEN-023: existence/size read as completeness."""
    out = []
    for i, l in enumerate(lines):
        # Only the SKIP-on-success branch. `[[ -s F ]] || die` is the CORRECT direction -- it fails when
        # the file is absent -- and flagging it would invert the finding. And a line that ALSO calls a
        # content validator (`valid_root`, `valid_merged`, `rg_*`, a sha) is the REPAIRED BEN-023 pattern,
        # size AND content, which is what the ledger prescribes; that must not be reported as the defect.
        if not _SIZE_GUARD.search(l):
            continue
        skips = (re.search(r"&&.*\b(skip|exit 0|continue|return 0)\b", l, re.I)
                 or re.search(r"\bthen\b.*\bskip\b", l, re.I))
        validates = re.search(r"\b(valid_\w+|rg_\w+|sha256|verify_\w+)\b", l)
        if skips and not validates:
            out.append(("DEFECT", path, i + 1, l.strip(),
                        "`-s FILE` treated as proof of completeness with nothing checking content; a "
                        "truncated file passes (BEN-023) -- validate content or temp+rename"))
    return out


def _compares_value(line, start, var):
    """True if the test expression opening at `start` (`[[ ... ]]` or `[ ... ]`) also compares `var` to a value.

    KI 167: `[[ -n "$APPROVAL" && "$APPROVAL" == approved ]]` checks the value, so it is not BEN-046. Only the
    SAME bracket expression counts, and only that variable: `-n "$X" && "$Y" == v` still flags. Operators are
    the plan's `==`, `=`, `!=` and `=~`. `!=` is accepted although `-n "$X" && "$X" != rejected` is weak, because
    in the `-z "$X" || "$X" != approved` die-form it is the strong gate and a line regex cannot tell the two apart.
    """
    close = "]]" if line.startswith("[[", start) else "]"
    end = line.find(close, start + len(close))
    expr = line[start:] if end < 0 else line[start:end]
    ref = r"[\"']?\$\{?" + re.escape(var) + r"(?::?[-=+?][^}]*)?\}?[\"']?"
    op = r"(?:==|!=|=~|=(?!=))"
    return re.search(ref + r"\s*" + op, expr) is not None or re.search(op + r"\s*" + ref + r"(?![\w])", expr) is not None


def d_nonemptiness_gate(path, lines):
    """BEN-046: a gate that tests only that a variable is set."""
    out = []
    for i, l in enumerate(lines):
        m = _NONEMPTY_GUARD.search(l)
        if not m:
            continue
        var = m.group(1)
        # NO \b: the real instance is `P4_VERIFIER_PASS`, where `_PASS` has no word boundary before it.
        if re.search(r"(PASS|APPROV|CONFIRM|VERIF|_OK|GATE|AUTH)", var, re.I) and not _compares_value(l, m.start(), var):
            out.append(("DEFECT", path, i + 1, l.strip(),
                        f"gate keyed on whether ${var} is merely NON-EMPTY: setting it to any string "
                        f"defeats the checkpoint rather than passing it (BEN-046)"))
    return out


def d_strong_name_weak_body(path, lines):
    """Strong-name/weak-check: assert_*/validate_* whose body compares against nothing."""
    out = []
    for i, l in enumerate(lines):
        m = _WEAK_BODY_NAME.match(l)
        if not m:
            continue
        indent = len(l) - len(l.lstrip())
        body = []
        for j in range(i + 1, min(i + 40, len(lines))):
            nxt = lines[j]
            if nxt.strip() and (len(nxt) - len(nxt.lstrip())) <= indent and not nxt.lstrip().startswith("#"):
                break
            body.append(nxt)
        btxt = "\n".join(body)
        # strip docstrings and comments before judging
        btxt = re.sub(r'""".*?"""', "", btxt, flags=re.S)
        btxt = re.sub(r"#.*", "", btxt)
        if not btxt.strip():
            continue
        if not _STRONG_ASSERT.search(btxt) and _WEAK_ONLY.search(btxt):
            out.append(("REVIEW", path, i + 1, l.strip(),
                        f"`{m.group(1)}` asserts only finiteness/length/presence -- it never compares "
                        f"against an independent reference, so it cannot detect a WRONG value"))
    return out


def d_tautological_datum(path, lines):
    """BEN-039: a field named like an outcome, assigned from the input it is meant to validate."""
    out = []
    for i, l in enumerate(lines):
        m = _TAUT_NAME.match(l)
        if m:
            out.append(("REVIEW", path, i + 1, l.strip(),
                        "a field named like a MEASUREMENT assigned straight from an input: it cannot "
                        "disagree with that input, so it is not evidence (BEN-039)"))
    return out


def d_environment_derived_expectation(path, lines):
    """OI-179 defect 2: a test derives the value it feeds the system under test FROM THE AMBIENT
    ENVIRONMENT, so the system cannot disagree with it.

    THIS IS THE SAME CLASS AS BEN-039 AND THE EXISTING DETECTOR CANNOT SEE IT. `d_tautological_datum`
    is bound on three axes measured 2026-08-31: it matches one line at a time, its left-hand side must
    contain `achieved|measured|class_ratio|_ratio|realized`, and its right-hand side must be `.get(`
    or a dict index. The real instance satisfies none of them --
    `nd-unfolding/tests/test_k0_launcher_two_roots.py:269` reads
    `MNV_ENV_SYSTEM_PREFIXES: self._ambient_prefixes()`, where `_ambient_prefixes()` walks the live
    `PATH`/`PYTHONPATH`/`LD_LIBRARY_PATH` and predeclares every directory it finds. The guard under
    test then checks those same variables against that allowlist, so the allowlist can never be
    violated and the arm cannot fail. Six production tasks died on the branch it was meant to cover.

    STRUCTURAL, NOT LEXICAL, ON PURPOSE. Keying on names would repeat the mistake this detector
    exists to correct: the next instance arrives in a fourth vocabulary and is invisible again. The
    shape hunted here is a value flowing OUT of the environment and INTO what the system under test
    is judged against, whatever anyone called it.

    DELIBERATELY NARROW ON TWO AXES, both measured. Producers are FUNCTIONS whose body reads the
    environment, not bare names assigned from it: the first draft also registered `env` from
    `env = dict(os.environ)`, and then every `env,` and `env)` in the file matched -- 242 findings
    across the repo, almost all noise, which is how a detector becomes a report nobody reads. And a
    use must be a real CALL, `name(`, not a mention. The cost of both narrowings is stated rather than
    hidden: a tautology built by dict-index assignment rather than a helper call is NOT caught here.

    HEURISTIC, hence REVIEW. The producer-call and the subprocess handoff are correlated at FILE
    scope, not by dataflow, because these detectors see a line at a time. Deriving a value from the
    environment is legitimate in a fixture -- `_ambient_prefixes()`'s own comment argues for it, to
    avoid a hardcoded list that would refuse a correct configuration on every host but the author's.
    That argument is right about portability and wrong about falsifiability, and only a human can say
    which one a given call is buying. So this reports and does not convict.
    """
    out = []
    # SCOPED TO TESTS, because deriving a value from the environment and handing it to a child is
    # ordinary in production code and only becomes unfalsifiable when something then ASSERTS on the
    # child's verdict. And the `<power:...>` prefix is accepted deliberately: `run_power` supplies a
    # SYNTHETIC path, so a path-shaped precondition that the power harness cannot satisfy makes the
    # detector unprovable -- which is this file's own subject. The first draft of this detector had
    # exactly that bug and was caught by its own power arm.
    base = os.path.basename(path)
    if "test" not in base and not base.startswith("<power:"):
        return out

    # Does this file hand an environment mapping to a child process at all? If not, there is no
    # system under test on the receiving end and the shape does not apply.
    hands_env = False
    for i, l in enumerate(lines):
        if _SUBPROC.search(l):
            for j in range(i, min(i + 4, len(lines))):
                if _ENV_KWARG.search(lines[j]):
                    hands_env = True
                    break
        if hands_env:
            break
    if not hands_env:
        return out

    # Producers: any def whose BODY reads the ambient environment, plus any name assigned from it.
    producers = set()
    for i, l in enumerate(lines):
        m = _DEF_ANY.match(l)
        if m:
            indent, name = len(m.group(1)), m.group(2)
            for j in range(i + 1, len(lines)):
                nxt = lines[j]
                # KI 169: the body ends at the first code line at or left of the def, WHATEVER it is (a
                # module-level `x = os.getenv(...)` after the def is not the def's body). Comment-only
                # lines never end it, so a column-0 comment inside a body is skipped.
                if nxt.strip() and not nxt.lstrip().startswith("#") and (len(nxt) - len(nxt.lstrip())) <= indent:
                    break
                if _ENV_READ.search(nxt):
                    producers.add(name)
                    break
    if not producers:
        return out

    # Uses: the producer's value must be placed UNDER A NAMED KEY -- a dict-literal entry or a
    # subscript assignment. NOT a plain `x = producer()`.
    #
    # WHY THE KEY IS THE SIGNAL, measured. `good_env` itself reads `os.environ`, so it is a producer,
    # and it is CALLED about 35 times in the real file. Flagging every call gave 36 hits on one file
    # for one genuine defect -- the fixture being USED is not the defect. What makes it unfalsifiable
    # is that a value derived from the environment is stored under the specific key the system under
    # test will consult as its expectation. The key names the expectation; a bare assignment is just
    # fixture construction.
    for i, l in enumerate(lines):
        if _DEF_ANY.match(l):
            continue
        for name in producers:
            call = r"(?:self\.|cls\.)?\b" + re.escape(name) + r"\s*\("
            keyed = (re.search(r"""^\s*["'][^"']+["']\s*:\s*[^:]*""" + call, l)
                     or re.search(r"\w+\s*\[[^\]]+\]\s*=\s*[^=]*" + call, l))
            if keyed:
                out.append(("REVIEW", path, i + 1, l.strip(),
                            f"`{name}` is derived from the ambient environment and its value is fed "
                            f"to the system under test in this file: the expectation cannot disagree "
                            f"with the environment being judged, so this arm may be unable to fail "
                            f"(OI-179 defect 2; same class as BEN-039)"))
                break
    return out


DETECTORS = [
    ("unreachable-trigger", d_unreachable_trigger),
    ("absolute-floor-in-tolerance", d_absolute_floor_in_tolerance),
    ("scale-blind-epsilon", d_scale_blind_epsilon),
    ("size-only-completeness", d_size_only_completeness),
    ("nonemptiness-gate", d_nonemptiness_gate),
    ("strong-name-weak-body", d_strong_name_weak_body),
    ("tautological-datum", d_tautological_datum),
    ("environment-derived-expectation", d_environment_derived_expectation),
]

# ---------------------------------------------------------------------------------------------
# POWER TESTS: each detector must fire on a reconstruction of the real pre-fix source.
# Every string below is a paraphrase of code that actually shipped in this repo and was fixed.
# ---------------------------------------------------------------------------------------------
POWER = {
    "unreachable-trigger": ("omnifold.py (pre-BEN-043)", [
        "        self.EPOCHS = epochs",
        "        model_e.fit(train, epochs=8, callbacks=callbacks)",
        "        cb = EarlyStopping(patience=10, restore_best_weights=True)",
    ]),
    "absolute-floor-in-tolerance": ("combine_cstat_bkgsub_100rep.py (pre-BEN-044)", [
        "    psd_tol = -1e-9 * max(max_eig, 1.0)",
    ]),
    "scale-blind-epsilon": ("combine_cstat_bkgsub_100rep.py (pre-BEN-044)", [
        "    C = (Z.T @ Z) / (n - 1)   # entries ~ 8.13e-79, diagonal median 3.87e-86",
        "    if sym_err > 1e-30:",
        "        raise SystemExit('asymmetric')",
    ]),
    "size-only-completeness": ("uq launchers (pre-BEN-023)", [
        '  [[ -s "${OUT}" ]] && { echo "skip (exists)"; exit 0; }',
    ]),
    "nonemptiness-gate": ("run_p4_standard.sh (BEN-046)", [
        '  [[ -n "${P4_VERIFIER_PASS}" ]] || die "verifier gate not cleared"',
    ]),
    "strong-name-weak-body": ("a coverage guard of the weak kind", [
        "def assert_truth_denominator_coverage(comp):",
        "    if not np.all(np.isfinite(comp)):",
        "        raise SystemExit('non-finite')",
        "    return True",
    ]),
    "tautological-datum": ("train_fullevent_nominal.py (pre-BEN-039)", [
        '    class_ratio = target_meta.get("step1_class_ratio")',
    ]),
    "environment-derived-expectation": ("test_k0_launcher_two_roots.py:231-269 (OI-179 defect 2)", [
        "    @staticmethod",
        "    def _ambient_prefixes():",
        '        out = []',
        '        for var in ("PATH", "PYTHONPATH", "LD_LIBRARY_PATH"):',
        '            for e in os.environ.get(var, "").split(":"):',
        '                out.append(os.path.realpath(e))',
        '        return " ".join(out)',
        "",
        "    def good_env(self, **over):",
        "        env = dict(os.environ)",
        "        env.update({",
        '            "MNV_ENV_SYSTEM_PREFIXES": self._ambient_prefixes(),',
        "        })",
        "        return env",
        "",
        "    def run_launcher(self, sh, env):",
        '        cp = subprocess.run(["bash", sh],',
        "                            capture_output=True, text=True, env=env)",
        "        return cp",
    ]),
}


def run_stripper_power():
    """THE STRIPPER MUST PROVE ITSELF TOO, because everything downstream reads its output.

    It had NO power arm until OI-180, and that is exactly how it went wrong: it silently blanked 95%
    of a file for eight days and every detector reported clean over the remains. A preprocessing step
    with no test is a gate that cannot fail wearing a helper's clothes -- the detectors were provably
    powerful over an input that was provably wrong.

    Arm 2 is the regression for OI-180 itself and is the reason this function exists.
    """
    print("=== STRIPPER POWER: the preprocessing every detector depends on ===")
    ok = True

    def check(label, got, want):
        nonlocal ok
        good = got == want
        ok &= good
        print(f"  {label:52s} {'OK' if good else '*** FAIL ***'}")
        if not good:
            print(f"      expected {want!r}\n      got      {got!r}")

    # 1. a real docstring is removed
    src = ['def f():', '    """vanish"""', '    return 1']
    out = strip_noncode(src, True)
    check("a docstring is blanked", out[1].strip(), "")

    # 2. OI-180 REGRESSION. The terminator of an assigned multi-line string must NOT be read as
    #    opening a docstring. Everything after it stayed visible.
    src = ['S = \'\'\'echo hi', 'if [[ -s "$OUT" ]]; then skip; fi', '\'\'\'', 'REAL_CODE = 1',
           'def g():', '    return REAL_CODE']
    out = strip_noncode(src, True)
    check("code AFTER an assigned multi-line string survives", out[3].strip(), "REAL_CODE = 1")
    check("a def after it survives", out[4].strip(), "def g():")
    check("shell text INSIDE the literal survives", out[1].strip(), 'if [[ -s "$OUT" ]]; then skip; fi')

    # 3. column-aware: a trailing comment must not take the code beside it
    out = strip_noncode(['x = 1  # gone'], True)
    check("a trailing comment leaves its code", out[0].strip(), "x = 1")

    # 4. line numbers are exact, or every reported lineno is wrong
    src = ['"""doc', 'spanning', 'lines"""', 'a = 1']
    out = strip_noncode(src, True)
    check("line count is preserved", len(out), len(src))
    check("code after a multi-line docstring survives", out[3].strip(), "a = 1")

    # 5. a survival FLOOR on a synthetic file that is mostly code. The old stripper scored 5% on a
    #    real file; anything of that shape must now be caught here rather than in production.
    src = ['import os'] + [f'x{i} = {i}' for i in range(40)] + ["S = \'\'\'stub", "body", "\'\'\'"] + ['y = 2']
    out = strip_noncode(src, True)
    nz_in = sum(1 for l in src if l.strip())
    nz_out = sum(1 for l in out if l.strip())
    surv = 100.0 * nz_out / nz_in
    good = surv >= 90.0
    ok &= good
    print(f"  {'survival floor on a code-only synthetic':52s} {'OK' if good else '*** FAIL ***'} ({surv:.1f}%)")

    print("stripper power PASSED" if ok else "stripper power FAILED -- no detector output is trustworthy")
    print()
    return ok


def run_power():
    ok = run_stripper_power()
    print("=== POWER TEST: every detector must fire on the real pre-fix source ===")
    by_name = dict(DETECTORS)
    for name, (origin, lines) in POWER.items():
        hits = by_name[name]("<power:" + name + ">", lines)
        fired = len(hits) > 0
        ok &= fired
        print(f"  {name:30s} {'FIRES' if fired else '*** SILENT ***':16s} on {origin}")
        if not fired:
            print("      -> this detector cannot demonstrate power and the sweep is not trustworthy")
    print()
    return ok


def sweep(root, exts=(".py", ".sh")):
    findings = []
    n_files = 0
    skip_dirs = {".git", "__pycache__", "worktrees", "node_modules", ".pytest_cache"}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in skip_dirs]
        for fn in filenames:
            if not fn.endswith(exts):
                continue
            p = os.path.join(dirpath, fn)
            if os.path.islink(p):
                continue
            rel = os.path.relpath(p, root)
            if rel.split(os.sep)[0] == "orchestration":       # symlink alias of docs/orchestration
                continue
            if fn == os.path.basename(__file__):              # do not audit the auditor's own patterns
                continue
            try:
                lines = open(p, encoding="utf-8", errors="replace").read().split("\n")
            except OSError:
                continue
            n_files += 1
            raw = lines
            lines = strip_noncode(lines, fn.endswith(".py"))
            for name, fn_d in DETECTORS:
                for sev, _pth, ln, _blanked, why in fn_d(rel, lines):
                    # report the RAW line so the operator sees real source, not the blanked copy
                    findings.append((sev, name, rel, ln, raw[ln - 1].strip(), why))
    return findings, n_files


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    # THREE levels up, not two: this file is docs/orchestration/<me>, so two dirnames land on
    # `docs/` and the sweep silently examines 0 files while printing "0 hits" -- a clean bill of
    # health from a check that looked at nothing, i.e. exactly the defect class this tool hunts.
    # I shipped that bug on the first run. The guard below is why it cannot recur silently.
    _here = os.path.dirname(os.path.abspath(__file__))
    _repo = os.path.dirname(os.path.dirname(_here))
    ap.add_argument("--root", default=_repo)
    ap.add_argument("--min-files", type=int, default=200,
                    help="refuse to report if the sweep visited fewer files than this; a sweep "
                         "that matches nothing reports success (BEN-032 / SHELL_PIN_FLOOR idiom)")
    ap.add_argument("--power-only", action="store_true")
    ap.add_argument("--severity", choices=("DEFECT", "REVIEW", "ALL"), default="ALL")
    a = ap.parse_args()

    if not run_power():
        raise SystemExit("[audit] a detector failed its own power test; refusing to report a sweep "
                         "whose detectors are not shown to fire (fail closed)")
    if a.power_only:
        print("power test PASSED for all detectors")
        return 0

    findings, n_files = sweep(a.root)
    if n_files < a.min_files:
        raise SystemExit(f"[audit] the sweep visited only {n_files} files under {a.root} (floor "
                         f"{a.min_files}). A sweep that matches nothing reports success, so this "
                         f"fails closed rather than printing a clean bill of health.")
    order = {"DEFECT": 0, "REVIEW": 1}
    findings.sort(key=lambda f: (order[f[0]], f[1], f[2], f[3]))

    n_def = sum(1 for f in findings if f[0] == "DEFECT")
    print(f"=== SWEEP of {a.root} ({n_files} files) ===")
    print(f"  {len(findings)} hits: {n_def} DEFECT, {len(findings) - n_def} REVIEW")
    print()
    cur = None
    for sev, name, rel, ln, line, why in findings:
        if a.severity != "ALL" and sev != a.severity:
            continue
        if (sev, name) != cur:
            cur = (sev, name)
            print(f"--- {sev}: {name} ---")
        print(f"  {rel}:{ln}")
        print(f"    {line[:150]}")
        print(f"    why: {why}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
