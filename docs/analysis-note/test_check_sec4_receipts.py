"""Tests for check_sec4_receipts.py: the Sec. IV printed values match their receipts, and wrong values are rejected."""
from __future__ import annotations

import gzip
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("check_sec4_receipts", HERE / "check_sec4_receipts.py")
chk = importlib.util.module_from_spec(spec)
sys.modules["check_sec4_receipts"] = chk
spec.loader.exec_module(chk)

needs_receipts = pytest.mark.skipif(not chk.STATE.is_dir(), reason="receipts exist only in the canonical repository")


@needs_receipts
def test_current_sources_pass():
    rows = chk.evaluate(chk.load())
    assert rows and all(good for _, good, _ in rows), [r for r in rows if not r[1]]


@needs_receipts
def test_self_test_rejects_every_perturbation():
    assert chk.self_test() == 0
    # Q1b: the JSON parses are cached on content and shared between callers, who must only read them. After the whole
    # self-test (every plant, every evaluation) each cached object still equals a fresh parse of its key.
    assert chk._JSON_CACHE, "the self-test parsed no JSON through the cache"
    assert all(obj == json.loads(raw) for raw, obj in chk._JSON_CACHE.items()), "a cached JSON object was mutated"


ALSO_FAILS = {  # perturbed label -> other rows that read the same printed value
    "statistical block median (Q_R, S1)": {"trim: Sec. 3.3's budget sentence repeats the budget table's medians"},
}


@pytest.mark.parametrize("name,old,new,label", [
    # Since the short paper's retirement (2026-11-21) the paper's values bind in the note's Table tab:uq and in the primer
    ("sec3_strategy.tex", r"Statistical bootstrap & 0.676 &", r"Statistical bootstrap & 0.686 &",
     "statistical block median (Q_R, S1)"),
    # The background-closure values bind in the note since the targeted round moved the paper's paragraph there
    # The trim round (2026-12-08) reworded the highest-W sentence and moved the other-cells clause to records_r11_trim.tex
    # Q12 (2026-12-12) moved the highest-W sentence to app_bkg_closure.tex (printed App. B); Q12b (2026-12-13) withdrew
    # the appendix, and the row binds the verbatim records copy
    ("records_r11_trim.tex", r"residuals to $0.11\%$--$0.24\%$", r"residuals to $0.11\%$--$0.26\%$",
     "negative-weight residual, highest-W cells, low-capacity refinement control (VL151)"),
    ("primer_body.tex", r"\SIrange{16}{31}{\percent}", r"\SIrange{16}{33}{\percent}",
     "other fixed shapes, most affected cell (VL154)"),
    ("records_r11_trim.tex", r"to at most $0.39\%$", r"to at most $0.49\%$",  # true but loose
     "negative-weight residual, other (E_avail, W) cells (VL151)"),
    ("sec3_strategy.tex", r"purity result is $3.5\%$ to $4.1\%$ low", r"purity result is $3.5\%$ to $4.3\%$ low",
     "purity bias, highest-W cells (VL149)"),
    # The Sec. 5 rewrite (2026-12-08): the shape-only and rate-only distances bind PRs #1874 and #1875's receipts and
    # regenA's shape log; the projection bound, regenA2's
    ("sec5_xsec.tex", r"of 426 for 204 degrees", r"of 428 for 204 degrees",
     "S5R-P4 Sec. 5.1: V_pub shape-only chi2 and its ndf, J at X_pub, published edges (regenA e_P3_shape.log)"),
    ("sec5_xsec.tex", r"and 4533 with ours", r"and 4535 with ours",
     "S5R-P5 Sec. 5.1: Q_R shape-only chi2, J at E_R, direct inverse (PR #1874 PRIMARY Jacobian shape)"),
    ("sec5_xsec.tex", r"of 0.045 and 0.041.", r"of 0.047 and 0.041.",
     "S5R-P6 Sec. 5.1: rate-only chi2, V_pub on the published edges (PR #1875) and Q_R (PR #1874 PRIMARY)"),
    ("sec5_xsec.tex", r"projections are within $2.5\%$ of", r"projections are within $2.4\%$ of",  # a false bound
     "S5R-P1 Sec. 5.1: projection ratios through the peak and tails within 2.5%, the bound (regenA2)"),
])
@needs_receipts
def test_a_wrong_printed_value_fails(name, old, new, label):
    src = chk.load()
    # Perturb the raw source when the printed value occurs there exactly once: rows that read a source's comments (an
    # absence claim's Search line, e.g. R7-S5's in sec3_strategy.tex since the 2026-12-07 Sec. 6 trim) then still see
    # them. Otherwise fall back to the checker's own reading: comments stripped, then whitespace collapsed. Collapsing
    # first would let the first % comment swallow the rest of the file, and every case would fail for that reason alone.
    if src[name].count(old) != 1:
        src[name] = chk.text(name, src)
    assert all(good for _, good, _ in chk.evaluate(src)), "control: the unperturbed sources must pass"
    assert src[name].count(old) == 1
    src[name] = src[name].replace(old, new)
    rows = dict((lab, good) for lab, good, _ in chk.evaluate(src))
    assert rows[label] is False
    # The C-PUBLISH guard (C-PUBLISH-2) also fails when the perturbed sentence is a manifest anchor site, by design;
    # count the other rows. A trim row (2026-12-08) that ties Sec. 3.3's budget sentence to the budget table's medians
    # also fails, by design, when a table median is perturbed.
    also = ALSO_FAILS.get(label, set())
    assert all(rows[lab] is False for lab in also)
    assert sum(not good for lab, good in rows.items() if not lab.startswith("C-PUBLISH-") and lab not in also) == 1, \
        "only the perturbed value's check fails"


# The value these tests remove: Sec. 3.2's purity bias, "purity result is $3.5\%$ to $4.1\%$ low" (VL149). Until 2026-12-22
# it was the treatments-on-data value (VL152), whose sentence and row left with the 139.57 MeV text.
NOTE = "sec3_strategy.tex"
LABEL = "purity bias, highest-W cells (VL149)"
PHRASE = r"purity\s+result\s+is"  # the printed phrase before it, across any line wrap


@needs_receipts
def test_a_missing_value_fails():
    src = chk.load()
    # The phrase may wrap across a source line (it does since register round r12), so match any whitespace.
    src[NOTE] = re.sub(PHRASE + r"\s+\$3\.5\\%\$", "purity result is a little", src[NOTE])
    rows = dict((label, good) for label, good, _ in chk.evaluate(src))
    assert rows[LABEL] is False


@needs_receipts
def test_a_value_kept_only_in_a_latex_comment_is_not_found():
    src = chk.load()
    anchored = PHRASE + r"(?=\s+\$3\.5\\%\$)"
    assert len(re.findall(anchored, src[NOTE])) == 1
    src[NOTE] = re.sub(anchored, "\n% purity result is", src[NOTE])
    rows = dict((label, good) for label, good, _ in chk.evaluate(src))
    assert rows[LABEL] is False


def test_an_escaped_percent_is_not_a_comment():
    assert chk.text("x", {"x": "a 50\\% b % gone\nc"}) == "a 50\\% b c"


def _run_copy(rel: str) -> subprocess.CompletedProcess:
    with tempfile.TemporaryDirectory() as tmp:  # removed afterwards
        dest = Path(tmp) / rel
        dest.mkdir(parents=True)
        shutil.copy(HERE / "check_sec4_receipts.py", dest)
        return subprocess.run([sys.executable, "check_sec4_receipts.py"], cwd=dest, capture_output=True, text=True)


def test_the_canonical_layout_without_receipts_fails():
    proc = _run_copy("repo/docs/analysis-note")
    assert proc.returncode == 1 and "SEC4-RECEIPTS :: FAIL" in proc.stdout, proc.stdout


def test_a_standalone_layout_skips():
    proc = _run_copy("MINERvA-OmniFold-Analysis-Note")
    assert proc.returncode == 0 and "SEC4-RECEIPTS :: SKIP" in proc.stdout, proc.stdout


@needs_receipts
def test_the_self_test_fails_cleanly_when_a_printed_value_is_missing(monkeypatch, capsys):
    """Review cycle 2: it crashed (AttributeError) on a missing value; it must report it and fail."""
    original = chk.load()
    original[NOTE] = re.sub(PHRASE + r"(?=\s+\$3\.5\\%\$)", "purity result is roughly", original[NOTE])
    monkeypatch.setattr(chk, "load", lambda: dict(original))
    assert chk.self_test() == 1
    assert f"NOT FOUND   {LABEL}" in capsys.readouterr().out


def test_a_gzip_receipt_reads_by_suffix(tmp_path, monkeypatch):
    """Q9: the Stage F budget is committed gzipped; receipt() must read it as its plain twin, and fail if absent."""
    payload = {"Q": {"median_pct": 6.4479}, "stat": {"median_pct": 0.6843}}
    (tmp_path / "b.json").write_text(json.dumps(payload))
    with gzip.open(tmp_path / "b.json.gz", "wt", encoding="utf-8") as fh:
        json.dump(payload, fh)
    monkeypatch.setattr(chk, "STATE", tmp_path)
    assert chk.receipt("b.json.gz") == chk.receipt("b.json") == payload
    with pytest.raises(FileNotFoundError):
        chk.receipt("missing.json.gz")


@needs_receipts
def test_the_q_bindings_read_the_committed_budget():
    # Q_R (G2R, RE-2-shapes run 2, C_new adopted by DECISION-20261114-joseph-d1-g2r-adopted.md; check_sec4_receipts.BUDGET_Q
    # repointed by 748605637): g2r/re2shapes/run2/g2r/outA/budget_Q.json.gz (gunzip sha256 7ed733c6..., as its SHA256SUMS
    # lists): Q.median_pct 6.46302, stat.median_pct 0.676376, Q.integral_sigma_pct 4.75912.
    # Before: RE-2 part C, partc-r2/outA/budget_Q.json (bbe13622...): 6.41367, 0.676376, 4.75917; Q: 6.4479, 0.6843, 4.7550.
    assert chk.BUDGET_Q.endswith("g2r/re2shapes/run2/g2r/outA/budget_Q.json.gz")
    assert abs(chk.total_median() - 6.4630) < 1e-4 and abs(chk.stat_median() - 0.6764) < 1e-4
    assert abs(chk.total_integral() - 4.7591) < 1e-4


@needs_receipts
def test_a_wrong_integral_macro_fails():
    src = chk.load()
    assert src["values.tex"].count(r"\newcommand{\uqIntegral}{4.76}") == 1
    src["values.tex"] = src["values.tex"].replace(r"\newcommand{\uqIntegral}{4.76}", r"\newcommand{\uqIntegral}{4.75}")
    rows = dict((label, good) for label, good, _ in chk.evaluate(src))
    assert rows["total integral uncertainty (Q_R)"] is False


S6_INT = next(lab for lab, _, _, _ in chk.OOFVC_CLAIMS if lab.startswith("S6-INT "))
S6_HARD = r"et al.~\cite{MINERvA:2021owq} to about $1\%$"
RATIO_RE = r"(\\newcommand\{\\ratioTot\}\{)[0-9.]+(\})"


@needs_receipts
@pytest.mark.parametrize("plant", ["sec6 says 2%", "ratioTot 1.020", "ratioTot 1.015 (a tie)", "sec6 sentence twice"])
def test_s6_int_binds_the_sec6_integral_to_ratio_tot(plant):
    src = chk.load()
    assert dict((lab, good) for lab, good, _ in chk.evaluate(src))[S6_INT] is True, "control: S6-INT passes at HEAD"
    assert chk.text("sec6_conclusions.tex", src).count(S6_HARD) == 1
    assert len(re.findall(RATIO_RE, src["values.tex"])) == 1
    if plant == "sec6 says 2%":
        src["sec6_conclusions.tex"] = chk.text("sec6_conclusions.tex", src).replace(S6_HARD, S6_HARD.replace("$1", "$2"))
    elif plant == "sec6 sentence twice":
        t = chk.text("sec6_conclusions.tex", src)
        i = t.index("A separate unfolding of the two muon momenta alone")
        src["sec6_conclusions.tex"] = t + " " + t[i:t.index(".", t.index(S6_HARD)) + 1]
    else:
        v = plant.split()[1]
        src["values.tex"] = re.sub(RATIO_RE, lambda m: m.group(1) + v + m.group(2), src["values.tex"])
    assert dict((lab, good) for lab, good, _ in chk.evaluate(src))[S6_INT] is False


def test_s6_int_rounds_in_decimal_and_refuses_an_exact_half():
    def run(pct, ratio):
        s = {"sec6_conclusions.tex": "Ruterbories et al.~\\cite{MINERvA:2021owq} to about $" + pct + "\\%$, with",
             "values.tex": "\\newcommand{\\ratioTot}{" + ratio + "}"}
        return chk._sec6_integral_pct(s)
    assert run("1", "1.010") and run("1", "1.014") and run("2", "1.016")
    assert not run("1", "1.016") and not run("1", "1.015") and not run("2", "1.015") and not run("1", "0.990")


def _uncached_text(src: str) -> str:
    """text()'s strip, written out here independently of the module's cache."""
    return re.sub(r"\s+", " ", re.sub(r"(?<!\\)%[^\n]*", "", src))


def test_the_text_cache_returns_the_strip_of_the_current_content():
    first = {"x": "a % one\nb"}
    assert chk.text("x", first) == _uncached_text(first["x"]) == "a b"
    second = {"x": "a % one\nc"}  # same name, new content: the cache is keyed by content, not by name
    assert chk.text("x", second) == _uncached_text(second["x"]) == "a c"
    # Q1b: the other content-keyed caches. A planted value in the same source name is seen; a value defined twice or
    # not at all is "<missing>"; a rewritten JSON text or Python source gives the new parse.
    v = {"values_fived16.tex": "\\@namedef{fv@k}{1.0}\n\\@namedef{fv@j}{2}\n"}
    assert chk._fv(v, "k") == "1.0" and chk._fv(v, "nope") == "<missing>"
    v["values_fived16.tex"] = v["values_fived16.tex"].replace("{fv@k}{1.0}", "{fv@k}{1.1}")
    assert chk._fv(v, "k") == "1.1"
    v["values_fived16.tex"] += "\\@namedef{fv@k}{1.1}\n"
    assert chk._fv(v, "k") == "<missing>"
    assert chk._json('{"a": 1}') == {"a": 1} and chk._json('{"a": 2}') == {"a": 2} and chk._json(b'{"a": 3}') == {"a": 3}
    assert chk._ws("a \n b") == "a b" and chk._ws("a \n c") == "a c"
    e = chk._edges_from_source("PT_EDGES = [0, 1]\nPZ_EDGES = [2, 3]\n")
    assert e == {"PT_EDGES": [0.0, 1.0], "PZ_EDGES": [2.0, 3.0]}
    e["PT_EDGES"].append(9.0)  # a caller's edit does not reach the cache
    assert chk._edges_from_source("PT_EDGES = [0, 1]\nPZ_EDGES = [2, 3]\n")["PT_EDGES"] == [0.0, 1.0]
    assert chk._edges_from_source("PT_EDGES = [0, 5]\nPZ_EDGES = [2, 3]\n")["PT_EDGES"] == [0.0, 5.0]


@needs_receipts
def test_the_text_cache_agrees_with_the_strip_on_every_loaded_source():
    src = chk.load()
    assert all(chk.text(n, src) == _uncached_text(s) for n, s in src.items())
    # Q1b: _fv's table gives what the per-name findall gave, for every macro the committed values file defines
    t = src["values_fived16.tex"]
    names = set(re.findall(r"\\@namedef\{fv@([^}]*)\}", t))
    assert len(names) > 3000
    for n in names:
        m = re.findall(r"\\@namedef\{fv@" + re.escape(n) + r"\}\{([^}]*)\}", t)
        assert chk._fv(src, n) == (m[0] if len(m) == 1 else "<missing>"), n
    # Q1b: the other content-keyed caches give what their uncached forms gave, on every loaded source
    for s in src.values():
        assert chk._wsj(s) == " ".join(s.split())
        assert chk._gap1_versions(s) == tuple(chk.GAP1_VERSION.findall(s))
    v = dict(re.findall(r"\\@namedef\{fv@([^{}]+)\}\{([^{}]*)\}", src["values_fived16.tex"]))
    v.update(re.findall(r"\\@namedef\{lr@([^{}]+)\}\{([^{}]*)\}", src["values_landed.tex"]))
    assert chk._b3w_values(src) == v and len(v) > 3000
    planted = dict(src, **{"values_landed.tex": src["values_landed.tex"] + "\n\\@namedef{lr@q1b-plant}{1}\n"})
    assert chk._b3w_values(planted)["q1b-plant"] == "1" and "q1b-plant" not in chk._b3w_values(src)


def test_the_absent_scope_walks_again_when_an_input_changes(tmp_path, monkeypatch):
    """The cached closure is reused only while its files and its missing inputs are unchanged."""
    monkeypatch.setattr(chk, "HERE", tmp_path)
    monkeypatch.setattr(chk, "ABSENT_DRIVERS", ("main_note", "main_primer"))
    monkeypatch.setattr(chk, "ABSENT_CUT_FILES", ())  # the walk alone; the cut files are tested at the end
    chk._SCOPE_CACHE.clear()
    (tmp_path / "main_note.tex").write_text("\\input{a}\n")
    (tmp_path / "main_primer.tex").write_text("\\input{p}\n")
    (tmp_path / "a.tex").write_text("A\n")
    (tmp_path / "p.tex").write_text("P\n")
    assert chk.absent_scope() == ["main_note.tex", "a.tex", "main_primer.tex", "p.tex"]
    assert chk.absent_scope() == ["main_note.tex", "a.tex", "main_primer.tex", "p.tex"]  # a reuse gives the same list
    (tmp_path / "main_note.tex").write_text("\\input{a}\n\\input{b}\n")  # an edited driver re-walks
    (tmp_path / "b.tex").write_text("B\n")
    assert chk.absent_scope() == ["main_note.tex", "b.tex", "a.tex", "main_primer.tex", "p.tex"]
    (tmp_path / "a.tex").write_text("A \\input{c}\n")  # an input that does not exist yet is skipped ...
    assert "c.tex" not in chk.absent_scope()
    (tmp_path / "c.tex").write_text("C\n")  # ... and found once it exists, with no edit to the file citing it
    assert "c.tex" in chk.absent_scope()
    (tmp_path / "b.tex").unlink()  # a file of the closure removed re-walks too
    assert "b.tex" not in chk.absent_scope()
    # #3: the cut appendices keep their pre-cut ABSENT coverage. They are appended after the closure, and a cut
    # file that is missing still names itself, so absent_row's "unloaded scope file" rule fails closed on it.
    monkeypatch.setattr(chk, "ABSENT_CUT_FILES", ("cut.tex",))
    chk._SCOPE_CACHE.clear()
    assert chk.absent_scope()[-1] == "cut.tex"
    (tmp_path / "cut.tex").write_text("X\n")
    assert chk.absent_scope()[-1] == "cut.tex"
    chk._SCOPE_CACHE.clear()


@needs_receipts
def test_the_sec1_form_stays_out_after_r8_and_a_stale_exemption_is_reported(monkeypatch):
    """R8 (DECISION-20261205-joseph-ben-freeze-narrowed-to-marker) rewrote Sec. 1's 52% form, which stood after Ben's
    marker, and retired its ABSENT_EXEMPT entry. The phrase is now absent everywhere, re-inserting it in sec_intro.tex
    fails, and an exemption left behind for a phrase no longer in its file is still reported STALE."""
    phrase = "closes 52\\% of the integrated gap"
    lab = [r for r in chk.BATCH3W_ABSENT if r[2] == phrase][0]
    src = chk.load()
    assert phrase not in chk.ABSENT_EXEMPT
    assert chk.text("sec_intro.tex", src).count(phrase) == 0
    row = chk.absent_row(lab[0], lab[1], phrase, src)
    assert row[1] and "exempt" not in row[2]
    monkeypatch.setitem(chk.ABSENT_EXEMPT, phrase, (("sec_intro.tex", "test: a left-behind exemption"),))
    row = chk.absent_row(lab[0], lab[1], phrase, src)
    assert row[1] and "STALE exemption" in row[2] and "sec_intro.tex" in row[2]
    monkeypatch.delitem(chk.ABSENT_EXEMPT, phrase)
    # Since Ben's Sec. 1 (Overleaf 9a7efa4, with the line-17 fill) the about-half sentence is not the old one, so the
    # 52% form is planted by appending it rather than by replacing a phrase.
    assert src["sec_intro.tex"].count("closes 52\\% of the integrated gap") == 0
    src["sec_intro.tex"] += "\nValencia two-particle--two-hole scattering closes 52\\% of the integrated gap.\n"
    assert not chk.absent_row(lab[0], lab[1], phrase, src)[1]
