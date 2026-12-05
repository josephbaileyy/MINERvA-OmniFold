"""Harness for fetch-g1802b.py (package (b) step 0). Local only: it touches no network.

    python3 -I harness-fetch.py [<path to fetch-g1802b.py>]     (default: the file beside this harness)

It loads the script under test by path and replaces only its get() with a fake GitHub that serves a planted tree. Each
case runs the script's own run() and checks:
- the exit code;
- every stdout line, which must match one allowed format exactly, with nothing else printed;
- that no planted numeric sentinel or content byte reaches stdout;
- the sealed directory: whether it exists, its 0700 and 0600 modes, the exact file set, SHA256SUMS, and the manifest;
- which URLs were requested, so that no G18_02a, subdirectory or API-supplied URL is ever fetched.
Prints one line per case and a final "CASES n PASS p FAIL f". Exit 0 only if all cases pass.
"""
import contextlib
import copy
import hashlib
import importlib.util
import io
import json
import os
import re
import stat
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
TARGET = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fetch-g1802b.py")
COMMIT = "15f29561b435fd7390cc35b5031a54100b703662"
OTHER = "0123456789abcdef0123456789abcdef01234567"
API = "https://api.github.com/repos/GENIE-MC/Generator"
RAW = "https://raw.githubusercontent.com/GENIE-MC/Generator"
SENTINELS = ["0.9871", "1.2345e-38", "77.5", "SENTINEL_VALUE", "<![CDATA[", "&#49;", "G18_02a_00_000"]

CARD_A = (b'<?xml version="1.0"?>\n<alg_conf>\n <param_set name="Default">\n'
          b'  <param type="alg" name="XSecModel"> genie::LwlynSmithQELCCPXSec/Default </param>\n'
          b'  <param type="double" name="Scale"> 0.9871 </param>\n'
          b'  <param type="double" name="Tiny"> 1.2345e-38 </param>\n'
          b'  <!-- G18_02a_00_000 commented SENTINEL_VALUE -->\n'
          b'  <param type="string" name="C"><![CDATA[77.5]]></param>\n'
          b'  <param type="int" name="E"> &#49; </param>\n </param_set>\n</alg_conf>\n')
CARD_B = b'<?xml version="1.0"?>\n<alg_conf><param type="alg" name="M"> genie::EmpiricalMECPXSec2015/Default </param></alg_conf>\n'
COMMON = b'<?xml version="1.0"?>\n<common_param_list><param type="double" name="RES-Ma"> 77.5 </param></common_param_list>\n'


def blob(data):
    return hashlib.sha1(b"blob " + str(len(data)).encode() + b"\0" + data).hexdigest()


def tree():
    """The baseline fake GitHub: two G18_02b cards, one subdirectory (never fetched), and CommonParam.xml."""
    files = {"config/G18_02b/ModelConfiguration.xml": CARD_A, "config/G18_02b/TuneGeneratorList.xml": CARD_B,
             "config/CommonParam.xml": COMMON}
    return {"ref": {"ref": "refs/tags/R-3_00_04", "object": {"type": "commit", "sha": COMMIT}},
            "tagobj": None, "files": files, "subdirs": ["G18_02b_02_11b"], "extra_entries": [], "raw_override": {},
            "listing_override": None, "common_override": None, "fail_urls": set()}


class Web:
    def __init__(self, t):
        self.t, self.urls = t, []

    def entry(self, path, data):
        return {"name": path.rsplit("/", 1)[1], "path": path, "sha": blob(data), "size": len(data), "type": "file",
                "download_url": "https://evil.example/" + path}

    def __call__(self, url):
        self.urls.append(url)
        t = self.t
        if url in t["fail_urls"]:
            raise OSError("boom 0.9871")
        if url == API + "/git/ref/tags/R-3_00_04":
            return json.dumps(t["ref"]).encode()
        if t["tagobj"] is not None and url == API + "/git/tags/" + t["ref"]["object"]["sha"]:
            return json.dumps(t["tagobj"]).encode()
        if url == API + "/contents/config/G18_02b?ref=" + COMMIT:
            if t["listing_override"] is not None:
                return json.dumps(t["listing_override"]).encode()
            items = [self.entry(p, d) for p, d in t["files"].items() if p.startswith("config/G18_02b/")]
            items += [{"name": s, "path": "config/G18_02b/" + s, "sha": "f" * 40, "size": 0, "type": "dir"} for s in t["subdirs"]]
            return json.dumps(items + t["extra_entries"]).encode()
        if url == API + "/contents/config/CommonParam.xml?ref=" + COMMIT:
            if t["common_override"] is not None:
                return json.dumps(t["common_override"]).encode()
            return json.dumps(self.entry("config/CommonParam.xml", t["files"]["config/CommonParam.xml"])).encode()
        if url.startswith(RAW + "/" + COMMIT + "/"):
            path = url[len(RAW + "/" + COMMIT + "/"):]
            if path in t["raw_override"]:
                return t["raw_override"][path]
            if path in t["files"]:
                return t["files"][path]
        raise OSError("404 " + url)


def load():
    spec = importlib.util.spec_from_file_location("fetch_under_test", TARGET)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


LINE_RE = [re.compile(r"^FETCH TAG R-3_00_04 [0-9a-f]{40}$"),
           re.compile(r"^FETCH FILE config/(CommonParam\.xml|G18_02b/[A-Za-z][A-Za-z0-9_.+-]*) [0-9]+ [0-9a-f]{64}$"),
           re.compile(r"^FETCH PASS files=[0-9]+$"),
           re.compile(r"^FETCH FAIL [A-Z][A-Z0-9-]*$")]


def run_case(t, out_exists=False, argv_extra=None):
    m = load()
    web = Web(t)
    m.get = web
    d = tempfile.mkdtemp(prefix="fetch-h-")
    out = os.path.join(d, "sealed")
    if out_exists:
        os.mkdir(out)
    buf = io.StringIO()
    argv = ["fetch-g1802b.py", out] if argv_extra is None else argv_extra
    with contextlib.redirect_stdout(buf):
        rc = m.run(argv)
    return rc, buf.getvalue(), out, web.urls


def generic_checks(stdout):
    errs = []
    lines = stdout.splitlines()
    for ln in lines:
        if not any(r.match(ln) for r in LINE_RE):
            errs.append("bad session line: " + ln[:80])
    for s in SENTINELS + ["evil.example", "boom", "Traceback"]:
        if s in stdout:
            errs.append("sentinel reached stdout: " + s)
    if lines and not (lines[-1].startswith("FETCH PASS ") or lines[-1].startswith("FETCH FAIL ")):
        errs.append("last line is not PASS/FAIL")
    if sum(ln.startswith(("FETCH PASS", "FETCH FAIL")) for ln in lines) != 1:
        errs.append("not exactly one PASS/FAIL line")
    return errs


def expect_fail(reason, t=None, **kw):
    t = t if t is not None else tree()
    rc, so, out, urls = run_case(t, **kw)
    errs = generic_checks(so)
    if rc == 0:
        errs.append("rc 0 on a refusal")
    if not so.splitlines() or so.splitlines()[-1] != "FETCH FAIL " + reason:
        errs.append("want FETCH FAIL %s, got %r" % (reason, so.splitlines()[-1:] if so else so))
    if not kw.get("out_exists") and os.path.lexists(out):
        errs.append("sealed dir written on a refusal")
    if any("G18_02a" in u for u in urls):
        errs.append("a G18_02a URL was requested")
    return errs


def c_pass():
    t = tree()
    rc, so, out, urls = run_case(t)
    errs = generic_checks(so)
    want = ["FETCH TAG R-3_00_04 " + COMMIT]
    for p in sorted(t["files"]):
        d = t["files"][p]
        want.append("FETCH FILE %s %d %s" % (p, len(d), hashlib.sha256(d).hexdigest()))
    want.append("FETCH PASS files=3")
    if rc != 0 or so.splitlines() != want:
        errs.append("rc %s / stdout differs from the exact expected lines" % rc)
    if not os.path.isdir(out) or stat.S_IMODE(os.stat(out).st_mode) != 0o700:
        errs.append("sealed dir missing or not 0700")
    else:
        names = sorted(os.listdir(out))
        wantn = sorted([p.replace("/", "__") for p in t["files"]] + ["SHA256SUMS", "manifest.txt"])
        if names != wantn:
            errs.append("sealed file set %s" % names)
        for n in names:
            if stat.S_IMODE(os.lstat(os.path.join(out, n)).st_mode) != 0o600:
                errs.append("not 0600: " + n)
        for p, d in t["files"].items():
            with open(os.path.join(out, p.replace("/", "__")), "rb") as f:
                if f.read() != d:
                    errs.append("sealed copy differs: " + p)
        with open(os.path.join(out, "SHA256SUMS")) as f:
            sums = f.read()
        for p, d in t["files"].items():
            if hashlib.sha256(d).hexdigest() + "  " + p.replace("/", "__") not in sums.splitlines():
                errs.append("SHA256SUMS lacks " + p)
        with open(os.path.join(out, "manifest.txt")) as f:
            man = f.read()
        if "subdir config/G18_02b/G18_02b_02_11b (not fetched)" not in man or "commit " + COMMIT not in man:
            errs.append("manifest lacks the subdir or the commit")
    if "G18_02b_02_11b" in so:
        errs.append("a subdirectory name reached stdout")
    raw = sorted(u for u in urls if u.startswith(RAW))
    if raw != sorted(RAW + "/" + COMMIT + "/" + p for p in t["files"]):
        errs.append("raw URLs fetched: %s" % raw)
    if any("evil.example" in u or "G18_02b_02_11b" in u or "G18_02a" in u for u in urls):
        errs.append("a forbidden or API-supplied URL was requested")
    return errs


def c_annotated_tag():
    t = tree()
    t["ref"]["object"] = {"type": "tag", "sha": "a" * 40}
    t["tagobj"] = {"object": {"type": "commit", "sha": COMMIT}}
    rc, so, out, urls = run_case(t)
    errs = generic_checks(so)
    if rc != 0 or not so.splitlines()[-1] == "FETCH PASS files=3":
        errs.append("annotated tag to the right commit should PASS")
    return errs


def c_annotated_wrong():
    t = tree()
    t["ref"]["object"] = {"type": "tag", "sha": "a" * 40}
    t["tagobj"] = {"object": {"type": "commit", "sha": OTHER}}
    return expect_fail("TAG-MISMATCH", t)


def c_tag_mismatch():
    t = tree()
    t["ref"]["object"]["sha"] = OTHER
    return expect_fail("TAG-MISMATCH", t)


def c_tag_not_commit():
    t = tree()
    t["ref"]["object"]["type"] = "tree"
    return expect_fail("TAG-MISMATCH", t)


def c_tag_wrong_ref():
    t = tree()
    t["ref"]["ref"] = "refs/tags/R-3_00_04a"
    return expect_fail("TAG-REF", t)


def c_g1802a_entry():
    t = tree()
    t["files"]["config/G18_02b/G18_02a_alias.xml"] = CARD_B
    return expect_fail("FORBIDDEN-PATH", t)


def c_g1802a_path_field():
    t = tree()
    t["extra_entries"] = [{"name": "X.xml", "path": "config/G18_02a/X.xml", "sha": blob(CARD_B), "size": len(CARD_B), "type": "file"}]
    return expect_fail("FORBIDDEN-PATH", t)


def c_g1802a_dir_entry():
    t = tree()
    t["subdirs"] = ["G18_02a_00_000"]
    return expect_fail("FORBIDDEN-PATH", t)


def c_path_outside():
    t = tree()
    t["extra_entries"] = [{"name": "Y.xml", "path": "config/Y.xml", "sha": blob(CARD_B), "size": len(CARD_B), "type": "file"}]
    return expect_fail("PATH-NOT-ALLOWED", t)


def c_name_traversal():
    t = tree()
    t["extra_entries"] = [{"name": "..", "path": "config/G18_02b/..", "sha": blob(CARD_B), "size": 1, "type": "file"}]
    return expect_fail("BAD-PATH", t)


def c_name_numeric_start():
    t = tree()
    t["files"]["config/G18_02b/0.99.xml"] = CARD_B
    return expect_fail("PATH-NOT-ALLOWED", t)


def c_symlink_entry():
    t = tree()
    t["extra_entries"] = [{"name": "L.xml", "path": "config/G18_02b/L.xml", "sha": blob(CARD_B), "size": 5, "type": "symlink"}]
    return expect_fail("NOT-FILE", t)


def c_submodule_entry():
    t = tree()
    t["extra_entries"] = [{"name": "S", "path": "config/G18_02b/S", "sha": "b" * 40, "size": 0, "type": "submodule"}]
    return expect_fail("NOT-FILE", t)


def c_no_files():
    t = tree()
    t["files"] = {"config/CommonParam.xml": COMMON}
    return expect_fail("NO-FILES", t)


def c_listing_not_list():
    t = tree()
    t["listing_override"] = {"message": "Not Found"}
    return expect_fail("API-LIST", t)


def c_bad_sha_field():
    t = tree()
    e = Web(t).entry("config/G18_02b/Z.xml", CARD_B)
    e["sha"] = "xyz"
    t["extra_entries"] = [e]
    return expect_fail("API-ENTRY", t)


def c_common_dir():
    t = tree()
    t["common_override"] = [{"type": "file"}]
    return expect_fail("NOT-FILE", t)


def c_common_wrong_path():
    t = tree()
    e = Web(t).entry("config/CommonParam.xml", COMMON)
    e["path"] = "config/G18_02a/CommonParam.xml"
    t["common_override"] = e
    return expect_fail("PATH-NOT-ALLOWED", t)


def c_blob_tampered():
    t = tree()
    t["raw_override"] = {"config/G18_02b/ModelConfiguration.xml": CARD_A.replace(b"0.9871", b"0.9872")}
    return expect_fail("BLOB-MISMATCH", t)


def c_size_mismatch():
    t = tree()
    t["raw_override"] = {"config/CommonParam.xml": COMMON + b" "}
    return expect_fail("BLOB-MISMATCH", t)


def c_network_error():
    t = tree()
    t["fail_urls"] = {RAW + "/" + COMMIT + "/config/G18_02b/TuneGeneratorList.xml"}
    return expect_fail("NETWORK", t)


def c_api_error():
    t = tree()
    t["fail_urls"] = {API + "/git/ref/tags/R-3_00_04"}
    return expect_fail("NETWORK", t)


def c_out_exists():
    return expect_fail("OUT-EXISTS", out_exists=True)


def c_usage():
    return expect_fail("USAGE", argv_extra=["fetch-g1802b.py"])


def c_out_parent_missing():
    return expect_fail("OUT-PARENT", argv_extra=["fetch-g1802b.py", "/nonexistent-dir-fdbias/sealed"])


def c_bad_json():
    t = tree()
    m = load()
    web = Web(t)

    def g(url):
        return b"{not json 0.9871" if "/git/ref/" in url else web(url)
    m.get = g
    d = tempfile.mkdtemp(prefix="fetch-h-")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = m.run(["x", os.path.join(d, "sealed")])
    errs = generic_checks(buf.getvalue())
    if rc == 0 or buf.getvalue().splitlines()[-1] != "FETCH FAIL API-JSON":
        errs.append("bad JSON must be FETCH FAIL API-JSON")
    return errs


def c_internal_no_text():
    """An unexpected exception prints only FETCH FAIL INTERNAL, never its message."""
    t = tree()
    m = load()
    web = Web(t)
    m.get = web
    m.blob_sha1 = lambda data: (_ for _ in ()).throw(ValueError("0.9871 SENTINEL_VALUE"))
    d = tempfile.mkdtemp(prefix="fetch-h-")
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        rc = m.run(["x", os.path.join(d, "sealed")])
    errs = generic_checks(buf.getvalue())
    if rc != 4 or buf.getvalue().splitlines()[-1] != "FETCH FAIL INTERNAL":
        errs.append("an unexpected exception must be FETCH FAIL INTERNAL with rc 4")
    return errs


def c_production_constants():
    m = load()
    errs = []
    if m.TAG_COMMIT != COMMIT or m.TAG != "R-3_00_04" or m.REPO != "GENIE-MC/Generator":
        errs.append("tag, commit or repo constant changed")
    if m.CMC_DIR != "config/G18_02b" or tuple(m.GENERIC) != ("config/CommonParam.xml",):
        errs.append("allowlist constants changed")
    if not m.RAW.startswith("https://raw.githubusercontent.com/") or not m.API.startswith("https://api.github.com/"):
        errs.append("hosts changed")
    return errs


def c_stderr_silenced():
    with open(TARGET) as f:
        src = f.read()
    return [] if 'sys.stderr = open(os.devnull, "w")' in src.split('if __name__ == "__main__":', 1)[-1] else ["stderr not silenced in __main__"]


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
