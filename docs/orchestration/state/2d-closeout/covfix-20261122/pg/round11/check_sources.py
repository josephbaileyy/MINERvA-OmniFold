"""Round 11's pattern check (the director, 2026-11-28): every GENIE text pg_verify matches, at the source line that
writes it and in every helper that line calls, down to the literal bytes; then each pattern against the real GENIE and
strace bytes already committed.

Run: python3 -I -B check_sources.py <GENIE R-3_04_00 tag tarball> > check_sources.out   (from this directory)
The tarball is https://codeload.github.com/GENIE-MC/Generator/tar.gz/refs/tags/R-3_04_00, sha256 TAG_SHA256; it is
read in memory, never extracted. Exit 0 only if every citation holds and every real line parses as stated.
"""
import hashlib
import importlib.util
import io
import re
import sys
import tarfile
from pathlib import Path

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
# each pattern against the exact text its source writes, as GENIE would print it
SOURCE_TEXT = [
    ("found", "Spline found?....YES", True), ("found", "Spline found?....NO", True),
    ("found", "Spline found?....Y", False), ("found", "Spline found?....N", False),
    ("check", "Checking for spline: genie::AhrensNCELPXSec/Default/nu:14;tgt:1000010010;N:2212;proc:Weak[NC],QES; "
              "in tune: G21_11a_00_000", True),
    ("check", "Checking for spline: genie::X/Default/nu:14;tgt:1;proc:Weak[CC],Uknown to GENIE; in tune: T", False),
    ("get", "Getting spline: genie::BergerSehgalRESPXSec2014/NoPauliBlock/nu:14;tgt:1000010010;N:2212;"
            "proc:Weak[CC],RES;res:0; in tune: G21_11a_00_000", True),
    ("create", "Creating spline (sum-xsec = f(logE)) in E = [0.01, 100] using 100 knots", True),
    ("create", "Creating spline (sum-xsec = f(E)) in E = [0.01, 100] using 100 knots", False),
    ("sum", "Computing the cross section sum", True),
    ("compute", "Compute cross section for interaction: ", True),
    ("xsec", "", True),
    ("sumxsec", "SumXSec(nu_mu+H1->X, E = 1.5 GeV)*interpolated* = 1.2e-38 cm2", True),
    ("xsec line 1", "Interaction   = nu:14;tgt:1000010010;N:2212;proc:Weak[NC],QES;", True),
    ("xsec line 2", "Cross Section *interpolated* = 1.2e-39 cm2", True),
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
    types = {t[0]: t[4] for t in V.COVERAGE_TYPES}
    print("== 2. each pattern against its source's text")
    for name, text, want in SOURCE_TEXT:
        rx = V.XSEC_LINES[int(name[-1]) - 1] if name.startswith("xsec line") else types[name]
        got = bool(rx.match(text))
        bad += got != want
        print(f"{'ok  ' if got == want else 'FAIL'} {name:12s} {'matches' if got else 'refuses'} {text!r}")
    mesg = "Configuring event generation driver for initial state: `nu-pdg:14;tgt-pdg:1000010010;' using event generator list: `Default'."
    frame = "*" * (4 + len(mesg))
    framed = ["", frame, "  " + mesg + "  ", frame]                     # PrintFramedMesg(mesg, 0, '*'), line by line
    m = V.CONFIGURED.search(" ".join(framed))
    ok = bool(m) and m.groups() == ("14", "1000010010")
    bad += not ok
    print(f"{'ok  ' if ok else 'FAIL'} configure    CONFIGURED on PrintFramedMesg's lines -> {m and m.groups()}")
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
    print("pass" if not bad else f"FAIL: {bad}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
