"""Round 11's pattern check (the director, 2026-11-28): every GENIE text pg_verify matches, at the source line that
writes it and in every helper that line calls, down to the literal bytes; then each pattern against the real GENIE and
strace bytes already committed. Round 13 (after B3 run 7): section 2's samples are built from the tag's own `<<`
operands, not typed, each read by pg_verify's kind(); section 3 re-reads B3 runs 6 and 7's kept records.

Run: python3 -I -B check_sources.py <GENIE R-3_04_00 tag tarball> > check_sources.out   (from this directory)
The tarball is https://codeload.github.com/GENIE-MC/Generator/tar.gz/refs/tags/R-3_04_00, sha256 TAG_SHA256; it is
read in memory, never extracted. Exit 0 only if every citation holds and every real line parses as stated.
"""
import hashlib
import importlib.util
import io
import json
import re
import sys
import tarfile
from pathlib import Path


# --- round 13: a message built from the tag's source pieces ---
# A message is the chain of `<<` (or `+`) operands at the cited lines. An operand of string literals only (or
# string("...")) gives their decoded bytes; a ternary whose branches are literals gives the value named for it, which
# must be one of them; any other operand (a variable, a call) gives the value named for it, possibly restricted to a
# helper's own return literals, and with no value named the build FAILS.
LIT = re.compile(r'"((?:[^"\\]|\\.)*)"')
ESC = {"n": "\n", "t": "\t", "\\": "\\", '"': '"', "'": "'", "0": "\0"}


class BuildError(Exception):
    """A sample the source pieces cannot build: a FAIL."""


def decode(body):
    out, i = [], 0
    while i < len(body):
        c = body[i]
        if c == "\\":
            if i + 1 >= len(body) or body[i + 1] not in ESC:
                raise BuildError(f"an escape this builder does not decode: {body[i:i + 2]!r}")
            out.append(ESC[body[i + 1]])
            i += 2
        else:
            out.append(c)
            i += 1
    return "".join(out)


def split_ops(expr, op):
    """The top-level operands of expr split at op ('<<' or '+'), outside string or char literals and brackets."""
    parts, depth, cur, i, n = [], 0, [], 0, len(expr)
    while i < n:
        c = expr[i]
        if c in "\"'":
            j = i + 1
            while j < n and expr[j] != c:
                j += 2 if expr[j] == "\\" else 1
            if j >= n:
                raise BuildError("an unterminated literal")
            cur.append(expr[i:j + 1])
            i = j + 1
            continue
        if c in "([":
            depth += 1
        elif c in ")]":
            depth -= 1
            if depth < 0:
                raise BuildError("unbalanced brackets in the source expression")
        if depth == 0 and expr.startswith(op, i):
            parts.append("".join(cur).strip())
            cur, i = [], i + len(op)
            continue
        cur.append(c)
        i += 1
    if depth != 0:
        raise BuildError("unbalanced brackets in the source expression")
    parts.append("".join(cur).strip())
    return parts


def only_literals(s):
    """The decoded bytes if s is one or more adjacent string literals (or string("...")), else None."""
    t = s.strip()
    m = re.fullmatch(r'string\((\s*"(?:[^"\\]|\\.)*"\s*)\)', t)
    if m:
        t = m.group(1).strip()
    pos, out = 0, []
    for m in LIT.finditer(t):
        if t[pos:m.start()].strip():
            return None
        out.append(decode(m.group(1)))
        pos = m.end()
    return "".join(out) if out and not t[pos:].strip() else None


TERNARY = re.compile(r'\(?\s*\(?\s*[\w.>-]+\s*\)?\s*\?\s*"((?:[^"\\]|\\.)*)"\s*:\s*"((?:[^"\\]|\\.)*)"\s*\)?')


def operand_value(op, values, used):
    lit = only_literals(op)
    if lit is not None:
        return lit
    if op not in values:
        raise BuildError(f"no value named for the operand {op!r}")
    v = values[op]
    used.add(op)
    allowed = None
    if isinstance(v, tuple):                         # (value, allowed values): a helper's own return literals
        v, allowed = v
    m = TERNARY.fullmatch(op)
    if m:
        allowed = {decode(m.group(1)), decode(m.group(2))}
    if allowed is not None and v not in allowed:
        raise BuildError(f"{op!r} cannot produce {v!r}: its source gives only {sorted(allowed)}")
    return v


def statement(src, first, last):
    """The source text of lines first..last (1-based), joined, cut at the statement's ';' (outside literals)."""
    text = " ".join(x.strip() for x in src[first - 1:last])
    i, n = 0, len(text)
    while i < n:
        c = text[i]
        if c in "\"'":
            j = i + 1
            while j < n and text[j] != c:
                j += 2 if text[j] == "\\" else 1
            i = j + 1
            continue
        if c == ";":
            return text[:i]
        i += 1
    raise BuildError(f"no ';' ends the statement at lines {first}-{last}")


def build(src, first, last, values, op="<<", head=1, assign=None):
    """The text the statement at lines first..last writes: its operands after the first `head` (the LOG macro, or
    the stream variable) joined in order; with assign, the right side of "<assign> = ..." instead. Returns (text,
    head operands). Every named value must be used."""
    stmt = statement(src, first, last)
    if assign is not None:
        m = re.match(rf"(?:\w+\s+)?{re.escape(assign)}\s*=(?!=)", stmt)
        if not m:
            raise BuildError(f"lines {first}-{last} do not assign {assign}")
        stmt = stmt[m.end():]
    ops = split_ops(stmt, op)
    used = set()
    text = "".join(operand_value(o, values, used) for o in ops[head:])
    unused = set(values) - used
    if unused:
        raise BuildError(f"values named for operands the source does not have: {sorted(unused)}")
    return text, ops[:head]


LOGMACRO = re.compile(r'S?LOG\("(\w+)",\s*p(\w+)\)\Z')


def log_stream(head):
    """(stream, priority) of a LOG/SLOG macro operand."""
    m = LOGMACRO.fullmatch(head.strip())
    if not m:
        raise BuildError(f"not a LOG or SLOG macro: {head!r}")
    return m.group(1), m.group(2)


DEF = re.compile(r"^[A-Za-z_][\w:<>,\s\*&]*?\b(\w+)::(\w+)\s*\(")


def enclosing_function(src, line):
    """The name of the member function whose definition (at column 0) is the nearest above line."""
    for i in range(line - 1, -1, -1):
        m = DEF.match(src[i])
        if m:
            return m.group(2)
    raise BuildError(f"no function definition above line {line}")


def helper_returns(src, lines):
    """The literals the helper returns at the given lines ('return "X";')."""
    out = set()
    for ln in lines:
        m = re.search(r'return\s+"((?:[^"\\]|\\.)*)"\s*;', src[ln - 1])
        if not m:
            raise BuildError(f"line {ln} returns no literal")
        out.add(decode(m.group(1)))
    return out


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
TAG_SHA256 = "72cf8a119cc59d03763b11afad1a82c0974a06677bf1c154b7c2a90d9f1529c1"
ROOT = "Generator-R-3_04_00/src/"
U, E = "Framework/Utils/", "Framework/EventGen/"
# (pattern in pg_verify, file, line, the literal that line must hold)
CITES = [
    ("GENIE_RECORD", "Framework/Messenger/Messenger.cxx", 62, 'new log4cpp::OstreamAppender("default", &cout)'),
    ("GENIE_RECORD", "Framework/Messenger/Messenger.cxx", 63, 'gSystem->Getenv("GMSGLAYOUT")'),
    ("GENIE_RECORD", "Framework/Messenger/Messenger.cxx", 68, "appender->setLayout(new log4cpp::BasicLayout())"),
    ("GENIE_RECORD", "Framework/Messenger/Messenger.cxx", 74, "MSG.addAppender(appender)"),
    ("GENIE_RECORD (SLOG)", "Framework/Messenger/Messenger.h", 86, '<< priority << "[s] <"'),
    ("GENIE_RECORD (SLOG)", "Framework/Messenger/Messenger.h", 87, '<< __FUNCTION__ << " (" << __LINE__ << ")> : "'),
    ("GENIE_RECORD (LOG)", "Framework/Messenger/Messenger.h", 98, '<< priority << "[n] <"'),
    ("GENIE_RECORD (LOG)", "Framework/Messenger/Messenger.h", 99,
     '<< __FILE__ << "::" << __FUNCTION__ << " (" << __LINE__ << ")> : "'),
    ("MESSENGER_LINES", "Framework/Messenger/Messenger.cxx", 170, "string msgstream = utils::str::TrimSpaces("),
    ("MESSENGER_LINES", "Framework/Messenger/Messenger.cxx", 194,
     'if ( p.find("DEBUG")  != string::npos ) return log4cpp::Priority::DEBUG;'),
    ("check", U + "XSecSplineList.cxx", 103, 'SLOG("XSecSplLst", pDEBUG)'),
    ("check", U + "XSecSplineList.cxx", 104, '<< "Checking for spline: " << key << " in tune: " << fCurrentTune;'),
    ("found", U + "XSecSplineList.cxx", 115, 'SLOG("XSecSplLst", pDEBUG)'),
    ("found", U + "XSecSplineList.cxx", 116, '<< "Spline found?...." << utils::print::BoolAsYNString(exists);'),
    ("found (helper)", U + "PrintUtils.cxx", 108, "string genie::utils::print::BoolAsYNString(bool b)"),
    ("found (helper)", U + "PrintUtils.cxx", 110, 'if(b) return "YES";'),
    ("found (helper)", U + "PrintUtils.cxx", 111, 'else  return "NO";'),
    ("get", U + "XSecSplineList.cxx", 135, 'SLOG("XSecSplLst", pDEBUG)'),
    ("get", U + "XSecSplineList.cxx", 136, '<< "Getting spline: " << key << " in tune: " << fCurrentTune;'),
    ("key (helper)", U + "XSecSplineList.cxx", 541, "string alg_name  = alg->Id().Name();"),
    ("key (helper)", U + "XSecSplineList.cxx", 542, "string param_set = alg->Id().Config();"),
    ("key (helper)", U + "XSecSplineList.cxx", 543, "string intkey    = interaction->AsString();"),
    ("key (helper)", U + "XSecSplineList.cxx", 545, 'string key = alg_name + "/" + param_set + "/" + intkey;'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 265, 'interaction << "nu:"  << fInitialState->ProbePdg() << ";";'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 267, 'interaction << "tgt:" << tgt.Pdg() << ";";'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 270, 'interaction << "N:" << tgt.HitNucPdg() << ";";'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 273, 'interaction << "q:" << tgt.HitQrkPdg()'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 277, 'interaction << "proc:" << fProcInfo->InteractionTypeAsString()'),
    ("key (helper)", "Framework/Interaction/Interaction.cxx", 278, '<< "," << fProcInfo->ScatteringTypeAsString()  << ";";'),
    ("key (helper)", "Framework/Interaction/InteractionType.h", 59, 'case(kIntWeakCC)     : return "Weak[CC]";'),
    ("key (helper)", "Framework/Interaction/ScatteringType.h", 68, 'case(kScUnknown) :                 return "Uknown to GENIE";'),
    ("key (helper)", "Framework/Interaction/ScatteringType.h", 69, 'case(kScQuasiElastic) :            return "QES";'),
    ("configure", E + "GEVGDriver.cxx", 150, 'mesg << "Configuring event generation driver for initial state: `"'),
    ("configure", E + "GEVGDriver.cxx", 151, "<< init_state.AsString()"),
    ("configure", E + "GEVGDriver.cxx", 155, 'LOG("GEVGDriver", pNOTICE)'),
    ("configure", E + "GEVGDriver.cxx", 156, "<< utils::print::PrintFramedMesg(mesg.str(), 0, '*');"),
    ("configure (helper)", U + "PrintUtils.cxx", 167, "string frame(4+mesg.size(),f);"),
    ("configure (helper)", U + "PrintUtils.cxx", 169, 'string framed_mesg = string("\\n") +'),
    ("configure (helper)", U + "PrintUtils.cxx", 171, 'string("  ") + mesg + string("  ") + string("\\n") +'),
    ("configure (helper)", "Framework/Interaction/InitialState.cxx", 420, 'init_state << "nu-pdg:"  << this->ProbePdg()  << ";";'),
    ("configure (helper)", "Framework/Interaction/InitialState.cxx", 422, 'init_state << "tgt-pdg:" << this->Tgt().Pdg() << ";";'),
    ("sum", E + "GEVGDriver.cxx", 378, 'LOG("GEVGDriver", pDEBUG) << "Computing the cross section sum";'),
    ("compute", E + "GEVGDriver.cxx", 398, 'SLOG("GEVGDriver", pDEBUG)'),
    ("compute", E + "GEVGDriver.cxx", 399, '<< "Compute cross section for interaction: \\n" << code;'),
    ("xsec", E + "GEVGDriver.cxx", 419, 'LOG("GEVGDriver", pDEBUG)'),
    ("xsec", E + "GEVGDriver.cxx", 420, '<< "\\nInteraction   = " << code'),
    ("xsec", E + "GEVGDriver.cxx", 421, '<< "\\nCross Section "'),
    ("xsec", E + "GEVGDriver.cxx", 422, '<< (fUseSplines ? "*interpolated*" : "*computed*")'),
    ("xsec", E + "GEVGDriver.cxx", 423, '<< " = " << (xsec/units::cm2) << " cm2";'),
    ("sumxsec", E + "GEVGDriver.cxx", 429, 'LOG("GEVGDriver", pINFO)'),
    ("sumxsec", E + "GEVGDriver.cxx", 430, '<< "SumXSec("'),
    ("sumxsec", E + "GEVGDriver.cxx", 433, '<< "E = " << nup4.Energy() << " GeV)"'),
    ("sumxsec", E + "GEVGDriver.cxx", 434, '<< (fUseSplines ? "*interpolated*" : "*computed*")'),
    ("sumxsec", E + "GEVGDriver.cxx", 435, '<< " = " << (xsec_sum/units::cm2) << " cm2";'),
    ("create", E + "GEVGDriver.cxx", 449, 'LOG("GEVGDriver", pINFO)'),
    ("create", E + "GEVGDriver.cxx", 450, '<< "Creating spline (sum-xsec = f(" << ((inlogE) ? "logE" : "E")'),
    ("create", E + "GEVGDriver.cxx", 451, '<< ") in E = [" << Emin << ", " << Emax << "] using " << nk << " knots";'),
    ("create (caller)", E + "GMCJDriver.cxx", 467, "fXSecSplineNbins    = 100;"),
    ("create (caller)", E + "GMCJDriver.cxx", 661, "evgdriver->CreateXSecSumSpline(fXSecSplineNbins,min,max,true);"),
    ("marker coverage-unloaded", E + "GEVGDriver.cxx", 454, "You haven't loaded any splines"),
    ("marker coverage-revert", E + "GEVGDriver.cxx", 570, "Reverting back to not using splines"),
    ("marker coverage-path", E + "GEVGDriver.cxx", 646, '"Need xsec spline for "'),
    ("marker coverage-path", E + "GEVGDriver.cxx", 652, "The spline wasn't loaded at initialization"),
    ("marker coverage-path", E + "GEVGDriver.cxx", 656, '"Spline was found"'),
    ("marker coverage-tune", U + "XSecSplineList.cxx", 99, '"Spline requested while CurrentTune not set"'),
    ("marker coverage-tune", U + "XSecSplineList.cxx", 110, '"No splines for tune "'),
    ("marker coverage-tune", U + "XSecSplineList.cxx", 131, '"Spline requested while CurrentTune not set"'),
    ("marker coverage-tune", U + "XSecSplineList.cxx", 142, '"No splines for tune "'),
    ("marker coverage-missing", U + "XSecSplineList.cxx", 150, '"Couldn\'t find spline: "'),
    ("ROLE_OUTPUTS gntp", "Framework/Ntuple/NtpWriter.h", 64, 'SetDefaultFilename    (string filename_prefix="gntp");'),
    ("ROLE_OUTPUTS gntp", "Framework/Ntuple/NtpWriter.cxx", 141, 'fnstr << filename_prefix  << "."'),
    ("ROLE_OUTPUTS gntp", "Framework/Ntuple/NtpWriter.cxx", 142, '<< fRunNu << "."'),
    ("ROLE_OUTPUTS gntp", "Framework/Ntuple/NtpWriter.cxx", 143, "<< NtpMCFormat::FilenameTag(fNtpFormat)"),
    ("ROLE_OUTPUTS gntp", "Framework/Ntuple/NtpMCFormat.h", 60, 'return "ghep";'),
]
# Round 13 (B3 run 7's STOP): each sample is BUILT from the tag's own source pieces (the builder above), never typed.
# GEVGDriver.cxx:450-451 writes "f(" << "logE" << ") in E = [": one ')', which round 11's typed sample had two of.
# Each sample: the type wanted, a label, the file, its first and last line, a value for each non-literal operand, and
# a substitution (old, new) if it has one. A ternary's value must be one of its own literals, BoolAsYNString's one
# of its returns (PrintUtils.cxx:110-111).
# The values are copied from B3 run 7's real records (b3-run7-kept.out). A substitution is a labelled negative applied
# to the built text. "damaged" is what kind() calls a GEVGDriver or XSecSplLst record that no type reads.
KEPT = (("b3-run5-kept.out", 77526, "12a0e97de60363eefa4cc63784c2e4aad4eddd6f6e27b853daf7341c7bdbb5a7"),   # run 6's
        ("b3-run7-kept.out", 78523, "f9a80e7cbe9de756b21a373ea4293bfc0db2fbd9af2e98d2856dfb55fc6f2979"))   # run 7's
X, EV, PU, IS = U + "XSecSplineList.cxx", E + "GEVGDriver.cxx", U + "PrintUtils.cxx", "Framework/Interaction/InitialState.cxx"
KEY = "genie::AhrensNCELPXSec/Default/nu:14;tgt:1000010010;N:2212;proc:Weak[NC],QES;"
CODE = "nu:14;tgt:1000010010;N:2212;proc:Weak[NC],QES;"
TUNE = "G21_11a_00_000"
YN = "utils::print::BoolAsYNString(exists)"
FU = '(fUseSplines ? "*interpolated*" : "*computed*")'
LOGE = '((inlogE) ? "logE" : "E")'
SUMXSEC = {"pdglib->Find(fInitState->ProbePdg())->GetName()": "nu_mu",
           "pdglib->Find(fInitState->Tgt().Pdg())->GetName()": "H1", "nup4.Energy()": "0.01", FU: "*interpolated*",
           "(xsec_sum/units::cm2)": "2.04525e-42"}
CREATE = {LOGE: "logE", "Emin": "0.01", "Emax": "110", "nk": "100"}
SAMPLES = [
    ("check", "a key and the tune", X, 103, 104, {"key": KEY, "fCurrentTune": TUNE}, None),
    ("damaged", "a key holding ScatteringType's 'Uknown to GENIE' (ScatteringType.h:68)", X, 103, 104,
     {"key": "genie::X/Default/nu:14;tgt:1;proc:Weak[CC],Uknown to GENIE;", "fCurrentTune": TUNE}, None),
    ("found", "YES", X, 115, 116, {YN: "YES"}, None),
    ("found", "NO", X, 115, 116, {YN: "NO"}, None),
    ("damaged", "Y, which BoolAsYNString never returns (B3 run 5)", X, 115, 116, {YN: "YES"}, ("....YES", "....Y")),
    ("damaged", "N, which BoolAsYNString never returns (B3 run 5)", X, 115, 116, {YN: "NO"}, ("....NO", "....N")),
    ("get", "a key and the tune", X, 135, 136, {"key": KEY, "fCurrentTune": TUNE}, None),
    ("sum", "", EV, 378, 378, {}, None),
    ("compute", "an interaction code", EV, 398, 399, {"code": CODE}, None),
    ("xsec", "interpolated", EV, 419, 423, {"code": CODE, FU: "*interpolated*", "(xsec/units::cm2)": "2.03013e-42"},
     None),
    ("xsec", "computed, the ternary's other branch (the coverage-computed marker's, not kind()'s, to refuse)", EV,
     419, 423, {"code": CODE, FU: "*computed*", "(xsec/units::cm2)": "2.03013e-42"}, None),
    ("sumxsec", "interpolated", EV, 429, 435, SUMXSEC, None),
    ("create", "logE, as GMCJDriver.cxx:661 calls it (inlogE true)", EV, 449, 451, CREATE, None),
    ("damaged", "E, the ternary's other branch (inlogE false)", EV, 449, 451, dict(CREATE, **{LOGE: "E"}), None),
    ("damaged", "round 12's pattern text, two ')' (B3 run 7's STOP)", EV, 449, 451, CREATE, ("f(logE)", "f(logE))")),
]


def load_pg_verify():
    sys.path.insert(1, str(REPO / "3d-unfolding/genie"))
    spec = importlib.util.spec_from_file_location("pg_verify", REPO / "3d-unfolding/genie/pg_verify.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def main(tag):
    bad = 0
    data = Path(tag).read_bytes()
    h = hashlib.sha256(data).hexdigest()
    print("tag", h, "OK" if h == TAG_SHA256 else "MISMATCH")
    bad += h != TAG_SHA256
    files = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        for path in sorted({c[1] for c in CITES}):
            files[path] = tf.extractfile(ROOT + path).read().decode("utf-8").splitlines()
    print("== 1. citations: the cited line holds the literal")
    for pat, path, line, lit in CITES:
        ok = lit in files[path][line - 1]
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {pat:26s} {path}:{line}  {lit}")
    V = load_pg_verify()
    print("== 2. each type's record, built from the tag's source pieces, read by pg_verify's kind()")
    src = {}
    with tarfile.open(fileobj=io.BytesIO(data)) as tf:
        for path in (X, EV, PU, IS):
            src[path] = tf.extractfile(ROOT + path).read().decode("utf-8").splitlines()
    scan = V.CoverageScan(set(), {}, "")
    yn = helper_returns(src[PU], [110, 111])
    for want, label, path, first, last, values, sub in SAMPLES:
        stream = prio = fn = "?"
        try:
            text, head = build(src[path], first, last, {k: ((v, yn) if k == YN else v) for k, v in values.items()})
            stream, prio = log_stream(head[0])
            fn = enclosing_function(src[path], first)
            if sub is not None:
                if text.count(sub[0]) != 1:
                    raise BuildError(f"the substitution's {sub[0]!r} is not once in the built text")
                text = text.replace(sub[0], sub[1])
            got = scan.kind({"p": prio, "s": stream, "w": fn, "l": first, "x": text.split("\n")})[0]
        except BuildError as e:
            got, text = "build-error", str(e)
        ok = got == want
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} {want:8s} {path}:{first}-{last} {stream} {prio} {fn}"
              f"{' [' + label + ']' if label else ''} -> {got} {text!r}")
    # configure: the message (GEVGDriver.cxx:150-153) with InitialState::AsString's pieces (InitialState.cxx:420, 422),
    # framed by PrintFramedMesg (PrintUtils.cxx:167's width and :169-172's sum, with GEVGDriver.cxx:156's '*')
    try:
        ist = (build(src[IS], 420, 420, {"this->ProbePdg()": "14"})[0] +
               build(src[IS], 422, 422, {"this->Tgt().Pdg()": "1000010010"})[0])
        mesg = build(src[EV], 150, 153, {"init_state.AsString()": ist, "fEventGenList": "Default"})[0]
        w = re.fullmatch(r"\s*string frame\((\d+)\+mesg\.size\(\),f\);\s*", src[PU][166])
        f = re.search(r"PrintFramedMesg\(mesg\.str\(\), 0, '(.)'\)", src[EV][155])
        if not (w and f):
            raise BuildError("PrintUtils.cxx:167 or GEVGDriver.cxx:156 is not the frame this check reads")
        framed = build(src[PU], 169, 172, {"frame": f.group(1) * (int(w.group(1)) + len(mesg)), "mesg": mesg},
                         op="+", head=0, assign="framed_mesg")[0]
        text, head = build(src[EV], 155, 156, {"utils::print::PrintFramedMesg(mesg.str(), 0, '*')": framed})
        stream, prio = log_stream(head[0])
        got = scan.kind({"p": prio, "s": stream, "w": enclosing_function(src[EV], 155), "l": 155,
                         "x": text.split("\n")})
    except BuildError as e:
        got = ("build-error", str(e))
    ok = got == ("configure", ("14", "1000010010"))
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} configure {EV}:150-156, {PU}:167-172, {IS}:420,422 -> {got}")
    print("== 3. real bytes already committed")
    diag3 = (HERE.parent / "install/b3-diag/b3-run4-diag3.out").read_text().splitlines()
    sec = diag3[diag3.index("== 3. the first 40 matching lines") + 1: diag3.index("-- the first 40 non-matching lines")]
    recs = [ln[3:].replace("#" * 10, "1764271685") for ln in sec]
    n = sum(bool(V.GENIE_RECORD.match(x)) for x in recs)
    ok = n == len(recs) > 0
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} GENIE_RECORD matches {n} of b3-run4-diag3.out's {len(recs)} real records "
          "(gspl2root, B3 run 4; timestamps masked by the diagnostic, restored as digits)")
    typed = sum(1 for x in recs if (lambda mm: mm and any(mm.group(2) == t[1] and mm.group(3).split("::")[-1] == t[3]
                                                       for t in V.COVERAGE_TYPES))(V.GENIE_RECORD.match(x)))
    print(f"     of them, coverage record types: {typed} (gspl2root logs none: no real coverage record is committed)")
    diag2 = (HERE.parent / "install/b3-diag/b3-run3-diag2.out").read_text().splitlines()
    line = re.compile(r"   \d+ (?:[a-z0-9_]+\(|\+\+\+ |<\.\.\. )")   # a pid, then a call, an exit or a resumption
    st = [ln[3:] for ln in diag2 if line.match(ln) and len(ln) - 3 < 400]
    cut = [ln for ln in diag2 if line.match(ln) and len(ln) - 3 >= 400]
    whole = [x for x in st if not x.endswith("<unfinished ...>")]
    ev, probs = V.parse_trace("\n".join(whole) + "\n")
    ok = probs == [] and len(ev) + sum(x.split(" ", 1)[1].startswith("+++ ") for x in whole) == len(whole)
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} parse_trace decodes all {len(whole)} uncut, complete real strace lines of "
          f"b3-run3-diag2.out ({len(ev)} events, {len(probs)} problems; {len(cut)} lines cut at 400 by the "
          f"diagnostic and {len(st) - len(whole)} unfinished calls without their resumption left out)")
    # round 13: every real coverage record of B3 runs 6 and 7 (slot 1, G21_11a_00_000), re-read by kind(). Run 6 kept
    # only recognized records (and markers' lines, not re-read); run 7 also kept every unrecognized one whole, of which
    # its two CreateXSecSumSpline records must now read as create with 100 knots and every other one as damaged.
    for name, n_want, sha_want in KEPT:
        text = (HERE.parent / "install/b3-diag" / name).read_text(encoding="utf-8").split("\n")
        i = text.index("-- begin")
        body = "\n".join(text[i + 1:text.index("-- end", i)])
        ok = hashlib.sha256(body.encode()).hexdigest() == sha_want
        recs = json.loads(body)["records"] if ok else []
        tally, wrong, creates = {}, 0, []
        for r in recs:
            if r["t"] == "marker":
                continue
            got = scan.kind({k: r[k] for k in ("p", "s", "w", "l", "x")})
            if r["t"] == "unrecognized" and r["w"] == "CreateXSecSumSpline":
                creates.append(got)
                want = "create"
            else:
                want = "damaged" if r["t"] == "unrecognized" else r["t"]
            wrong += got[0] != want
            tally[got[0]] = tally.get(got[0], 0) + 1
        ok = ok and len(recs) == n_want and wrong == 0 and (
            name != "b3-run7-kept.out" or creates == [("create", ("100",))] * 2)
        bad += not ok
        print(f"{'ok  ' if ok else 'FAIL'} kind() re-reads {name}'s {len(recs)} real records (body sha256 "
              f"{sha_want[:8]}): {wrong} differ from their kept type; {dict(sorted(tally.items()))}; "
              f"CreateXSecSumSpline records {creates}")
    print("pass" if not bad else f"FAIL: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
