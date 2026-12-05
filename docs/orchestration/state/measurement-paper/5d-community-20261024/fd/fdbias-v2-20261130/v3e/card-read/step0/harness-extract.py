"""Harness for extract-classes.py (package (b) step 0b). Local only: it uses planted fixture cards, never the sealed copies.

    python3 -I harness-extract.py [<path to extract-classes.py>]

It loads the script by path and points its PINS at fixture files written to a temp sealed dir. Each case runs the
script's own run() and checks the exit code, the exact stdout lines (each must match one of three formats), and that no
planted sentinel reaches stdout. The sentinels are numeric values (plain, exponent, CDATA, entity), parameter names,
Config selectors, non-class alg values, comments, processing instructions and a G18_02a id. production-pins checks
the real PINS against the committed fetch stdout (run/stdout.txt beside this harness).
Prints one line per case and a final "CASES n PASS p FAIL f". Exit 0 only if all cases pass.
"""
import contextlib
import hashlib
import importlib.util
import io
import os
import re
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "extract-classes.py")

MODEL = b"""<?xml version="1.0"?>
<?genie-pi 0.4242 ?>
<alg_conf>
 <param_set name="Default">
  <param type="alg" name="ParamNameSentinelA"> genie::LwlynSmithQELCCPXSec/Dipole0p99 </param>
  <param type="alg" name="ParamNameSentinelB">genie::EmpiricalMECPXSec2015</param>
  <param type="alg" name="ParamNameSentinelC"> genie::LwlynSmithQELCCPXSec/Default </param>
  <param type="alg" name="Dup2"> genie::HNIntranuke2018/e38 </param>
  <param type="alg" name="NumAlg"> 1.5e-38 </param>
  <param type="alg" name="CdataAlg"><![CDATA[ 0.9871 ]]></param>
  <param type="alg" name="BadTok"> genie::Bad-Name/X </param>
  <param type="alg" name="DigitTok"> genie::9Start </param>
  <param type="alg" name="SpaceTok"> genie::Two Words </param>
  <param type="alg" name="Prefix"> xgenie::Prefixed </param>
  <param type="alg" name="Empty"></param>
  <param type="string" name="StrClass"> genie::StringTypedClass </param>
  <param type="double" name="Scale"> 0.9871 </param>
  <param type="double" name="Tiny"> 1.2345e-38 </param>
  <param type="int" name="Ent"> &#49;&#55; </param>
  <param type="string" name="Twin"> G18_02a_00_000 </param>
  <!-- <param type="alg" name="Commented"> genie::CommentedClass/Default </param> 77.5 -->
 </param_set>
</alg_conf>
"""
TUNEGEN = b"""<?xml version="1.0"?>
<alg_conf><param_set name="Default">
 <param type="alg" name="Gen-0"> genie::EventGenerator/QEL-CC </param>
 <param type="alg" name="Gen-1"> genie::EventGenerator/RES-CC </param>
 <param type="int" name="N"> 12 </param>
</param_set></alg_conf>
"""
COMMON = b"""<?xml version="1.0"?>
<common_param_list><param_set name="Default">
 <param type="double" name="RES-Ma"> 1.0333 </param>
 <param type="alg" name="IntegParamName"> genie::NumericalIntegratorX/Opt7 </param>
</param_set></common_param_list>
"""
SENTINELS = ["0.4242", "0p99", "Dipole", "e38", "1.5e-38", "0.9871", "1.2345e-38", "&#49;", "17", "G18_02a", "77.5",
             "Commented", "StringTypedClass", "Bad-Name", "9Start", "Two", "Words", "xgenie", "Prefixed", "1.0333",
             "Opt7", "QEL-CC", "RES-CC", "ParamNameSentinel", "IntegParamName", "Gen-0", "Scale", "Default", "boom"]
LINE_RE = [re.compile(r"^CLASS config/(CommonParam\.xml|G18_02b/(ModelConfiguration|TuneGeneratorList)\.xml) genie::[A-Za-z][A-Za-z0-9_]*$"),
           re.compile(r"^EXTRACT PASS classes=[0-9]+$"),
           re.compile(r"^EXTRACT FAIL [A-Z][A-Z0-9-]*$")]
FILES = {"config/CommonParam.xml": ("config__CommonParam.xml", COMMON),
         "config/G18_02b/ModelConfiguration.xml": ("config__G18_02b__ModelConfiguration.xml", MODEL),
         "config/G18_02b/TuneGeneratorList.xml": ("config__G18_02b__TuneGeneratorList.xml", TUNEGEN)}
EXPECT_PASS = ["CLASS config/CommonParam.xml genie::NumericalIntegratorX",
               "CLASS config/G18_02b/ModelConfiguration.xml genie::EmpiricalMECPXSec2015",
               "CLASS config/G18_02b/ModelConfiguration.xml genie::HNIntranuke2018",
               "CLASS config/G18_02b/ModelConfiguration.xml genie::LwlynSmithQELCCPXSec",
               "CLASS config/G18_02b/TuneGeneratorList.xml genie::EventGenerator",
               "EXTRACT PASS classes=5"]


def load():
    spec = importlib.util.spec_from_file_location("extract_under_test", TARGET)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def sealed(files=None, extra=("SHA256SUMS", "manifest.txt"), mutate=None):
    files = dict(FILES if files is None else files)
    d = tempfile.mkdtemp(prefix="extract-h-")
    for _, (fname, data) in files.items():
        with open(os.path.join(d, fname), "wb") as f:
            f.write(data)
    for e in extra:
        with open(os.path.join(d, e), "w") as f:
            f.write("x 0.9871\n")
    pins = {label: (fname, hashlib.sha256(data).hexdigest()) for label, (fname, data) in files.items()}
    if mutate:
        mutate(d, pins)
    return d, pins


def run_with(d, pins, argv=None, patch=None):
    m = load()
    m.PINS = pins
    if patch:
        patch(m)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = m.run(["extract-classes.py", d] if argv is None else argv)
    return rc, buf.getvalue()


def generic(so):
    errs = []
    lines = so.splitlines()
    for ln in lines:
        if not any(r.match(ln) for r in LINE_RE):
            errs.append("bad line: " + ln[:80])
    for s in SENTINELS:
        if s in so:
            errs.append("sentinel printed: " + s)
    if sum(ln.startswith(("EXTRACT PASS", "EXTRACT FAIL")) for ln in lines) != 1 or not lines or not lines[-1].startswith("EXTRACT "):
        errs.append("not exactly one closing PASS/FAIL line, last")
    return errs


def expect_fail(reason, d, pins, **kw):
    rc, so = run_with(d, pins, **kw)
    errs = generic(so)
    if rc == 0 or so.splitlines() != ["EXTRACT FAIL " + reason]:
        errs.append("want only EXTRACT FAIL %s, got %r" % (reason, so.splitlines()[:3]))
    return errs


def c_pass():
    d, pins = sealed()
    rc, so = run_with(d, pins)
    errs = generic(so)
    if rc != 0 or so.splitlines() != EXPECT_PASS:
        errs.append("rc %s; lines %r" % (rc, so.splitlines()))
    return errs


def c_writes_nothing():
    d, pins = sealed()
    before = sorted(os.listdir(d))
    run_with(d, pins)
    return [] if sorted(os.listdir(d)) == before else ["the sealed dir changed"]


def c_pin_mismatch():
    d, pins = sealed()
    label = "config/G18_02b/ModelConfiguration.xml"
    pins[label] = (pins[label][0], "0" * 64)
    return expect_fail("PIN-MISMATCH", d, pins)


def c_tampered_byte():
    def mut(d, pins):
        with open(os.path.join(d, "config__CommonParam.xml"), "ab") as f:
            f.write(b" ")
    d, pins = sealed(mutate=mut)
    return expect_fail("PIN-MISMATCH", d, pins)


def c_extra_file():
    d, pins = sealed(extra=("SHA256SUMS", "manifest.txt", "stray.xml"))
    return expect_fail("FILE-SET", d, pins)


def c_missing_file():
    files = dict(FILES)
    files.pop("config/G18_02b/TuneGeneratorList.xml")
    d, pins = sealed(files=files)
    pins["config/G18_02b/TuneGeneratorList.xml"] = ("config__G18_02b__TuneGeneratorList.xml", "1" * 64)
    return expect_fail("FILE-SET", d, pins)


def c_missing_manifest():
    d, pins = sealed(extra=("SHA256SUMS",))
    return expect_fail("FILE-SET", d, pins)


def c_symlinked_file():
    def mut(d, pins):
        p = os.path.join(d, "config__CommonParam.xml")
        real = os.path.join(tempfile.mkdtemp(), "real.xml")
        os.rename(p, real)
        os.symlink(real, p)
    d, pins = sealed(mutate=mut)
    return expect_fail("NOT-REGULAR", d, pins)


def c_malformed_xml():
    files = dict(FILES)
    files["config/G18_02b/TuneGeneratorList.xml"] = ("config__G18_02b__TuneGeneratorList.xml", b"<alg_conf><param type='alg'>genie::Z 0.9871")
    d, pins = sealed(files=files)
    return expect_fail("XML-PARSE", d, pins)


def c_not_dir():
    d, pins = sealed()
    return expect_fail("NOT-DIR", d, pins, argv=["x", os.path.join(d, "SHA256SUMS")])


def c_symlinked_dir():
    d, pins = sealed()
    link = d + "-link"
    os.symlink(d, link)
    return expect_fail("NOT-DIR", link, pins)


def c_usage():
    d, pins = sealed()
    return expect_fail("USAGE", d, pins, argv=["x"])


def c_internal_no_text():
    d, pins = sealed()

    def patch(m):
        def boom(data):
            raise ValueError("boom 0.9871 Dipole0p99")
        m.classes = boom
    rc, so = run_with(d, pins, patch=patch)
    errs = generic(so)
    if rc != 4 or so.splitlines() != ["EXTRACT FAIL INTERNAL"]:
        errs.append("an unexpected exception must print only EXTRACT FAIL INTERNAL, rc 4")
    return errs


def c_only_alg_type():
    files = dict(FILES)
    files["config/CommonParam.xml"] = ("config__CommonParam.xml",
                                       b"<x><param type='string' name='S'>genie::StringOnly</param><param name='N'>genie::NoType</param></x>")
    d, pins = sealed(files=files)
    rc, so = run_with(d, pins)
    errs = generic(so)
    if "StringOnly" in so or "NoType" in so:
        errs.append("a non-alg param printed")
    return errs


def c_no_partial_output_on_fail():
    """A failure in the last file must not leave CLASS lines from earlier files on stdout."""
    files = dict(FILES)
    files["config/G18_02b/TuneGeneratorList.xml"] = ("config__G18_02b__TuneGeneratorList.xml", b"<broken")
    d, pins = sealed(files=files)
    rc, so = run_with(d, pins)
    return [] if "CLASS " not in so else ["CLASS lines printed before a FAIL"]


def c_production_pins():
    m = load()
    errs = []
    path = os.path.join(HERE, "run", "stdout.txt")
    with open(path) as f:
        rows = [ln.split() for ln in f if ln.startswith("FETCH FILE ")]
    got = {r[2]: r[4] for r in rows}
    want = {label: sha for label, (_, sha) in m.PINS.items()}
    if got != want:
        errs.append("PINS differ from run/stdout.txt")
    if {label: fname for label, (fname, _) in m.PINS.items()} != {label: label.replace("/", "__") for label in got}:
        errs.append("PINS file names differ from the fetch's naming")
    if m.CLASS_RE.pattern != r"^genie::[A-Za-z][A-Za-z0-9_]*$":
        errs.append("CLASS_RE changed")
    return errs


def c_stderr_silenced():
    with open(TARGET) as f:
        src = f.read()
    return [] if 'sys.stderr = open(os.devnull, "w")' in src.split('if __name__ == "__main__":', 1)[-1] else ["stderr not silenced"]


CASES = [(n[2:].replace("_", "-"), f) for n, f in sorted(globals().items()) if n.startswith("c_") and callable(f)]


def main():
    fails = 0
    print("INVENTORY " + " ".join(n for n, _ in CASES))
    for name, f in CASES:
        try:
            errs = f()
        except Exception as e:
            errs = ["harness exception " + type(e).__name__]
        print("CASE %s: %s" % (name, "PASS" if not errs else "FAIL " + "; ".join(errs)[:300]))
        fails += bool(errs)
    print("CASES %d PASS %d FAIL %d" % (len(CASES), len(CASES) - fails, fails))
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
