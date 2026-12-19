"""Tests of the S3 GDNu model-card probe: gdnu_probe.sh run locally on a fixture configuration tree,
connect_gdnu_probe.sh's gates with a fake ssh and ssh-keygen, and the protected-path fence. No network, no NERSC. The
probe script under test is a copy whose environment-bound block is rewritten (R, C, X to fixture directories); every
other byte is the original's. Ported from ../s3-npz-fetch-20261217/test_s3_fetch.py (port-vs-s3fetch.diff).
usage: python3 -I -B test_gdnu_probe.py [-v]"""
import hashlib, json, os, re, shutil, subprocess, sys, tempfile, time, unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(REPO / "docs/orchestration/fleet-power"))
import fleet_test_support as fts  # noqa: E402

PROBE = HERE / "gdnu_probe.sh"
SH = HERE / "connect_gdnu_probe.sh"
MK = HERE / "make_gdnu_probe.py"
B0, B1 = "# --- environment-bound constants (the test rewrites only this block)\n", "# --- end of the block\n"
RCMD = "exec timeout -k 10 120 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /bin/bash -s "
CVMFS = "/cvmfs/larsoft.opensciencegrid.org"
GCFG = CVMFS + "/products/genie/v3_04_00/Linux64bit+3.10-2.17-c7-prof/GENIE-Generator/config"
CFG = GCFG + "/GDNu20_01a"
XSEC = CVMFS + "/products/genie_xsec/v3_04_00/NULL/GDNu2001a00000-k120-e200"
# the four CMCs DIR-RULING-S3-GATEA-RULE-1219 excludes, in the public config tree; the probe key-diffs their
# ModelConfiguration.xml against GDNu20_01a's and prints no value of theirs (DIR-RULING-S3-GATEA-PROBE-SCOPE-1219)
EXCLUDED = ("AR23_20i", "G18_10a", "G18_02a", "G21_11a")
XSEC_SPELLINGS = ("AR2320i", "G1810a", "G1802a", "G2111a")   # their genie_xsec names: never named by the probe


def bash_code(text):
    """the probe's bash lines without comments and without the awk program between keydiff's quotes"""
    i = text.index("timeout 60 awk '\n"); j = text.index("' \"$1\" \"$2\"\n", i)
    text = text[:i] + "timeout 60 awk AWK" + text[j + 1:]
    out = []
    for l in text.splitlines():
        if l.lstrip().startswith("#"):
            continue
        out.append(l.split("  # ", 1)[0])
    return "\n".join(out)


def git(*a):
    return subprocess.run(["git", "-C", str(REPO), *a], capture_output=True, check=True).stdout



def rewrite(text, block):
    a = text.index(B0) + len(B0); b = text.index(B1)
    return text[:a] + block + text[b:]


def sha(b):
    return hashlib.sha256(b).hexdigest()



PKEY = "_".join(("cov2d", "protected", "paths"))


def protected_union():
    files = git("grep", "-l", PKEY, "HEAD", "--", "*.json").decode().split()
    union, unparsed = set(), []

    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == PKEY and isinstance(v, list):
                    union.update(x for x in v if isinstance(x, str))
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
    for fn in files:
        try:
            walk(json.loads(git("show", fn)))
        except ValueError:
            unparsed.append(fn)
    return sorted(x for x in union if x.startswith("/")), unparsed


PROT36 = "docs/orchestration/state/pscratch-listing-20261212/package/prot.txt"
PROT36_SHA = "9de02274bd834d11e7113c92c101492dc0e5b7e9a5dd5e4b7c9e7dcc2cc96847"


class Fence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.union, cls.unparsed = protected_union()
        cls.blob36 = git("show", "HEAD:" + PROT36)
        cls.p36 = [l.strip() for l in cls.blob36.decode().splitlines() if l.strip()]
        cls.prot = sorted(set(cls.union) | set(cls.p36))

    def test_the_36_and_the_union(self):
        self.assertEqual(self.unparsed, [])
        self.assertEqual(sha(self.blob36), PROT36_SHA)
        self.assertEqual((len(self.p36), len(set(self.p36))), (36, 36))
        self.assertEqual(sorted(set(self.p36) - set(self.union)), [])


    def test_no_read_or_listed_path_relates_to_a_protected_path(self):
        under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
        home = "/global/homes/j/josephrb"
        reads = [CVMFS, CFG, CFG + "/ModelConfiguration.xml", XSEC, "/bin/bash",
                 home + "/.bashrc", home + "/.bash_profile", home + "/.profile"]
        self.assertEqual([(r, q) for r in reads for q in self.prot if under(r, q) or under(q, r)], [])
        anc = {"/" + "/".join(p.strip("/").split("/")[:i]) for p in reads for i in range(1, len(p.strip("/").split("/")))}
        self.assertEqual([(a, q) for a in sorted(anc) for q in self.prot if under(a, q)], [])

    def test_no_file_names_a_protected_path_pscratch_cfs_or_covfix_products(self):
        for p in (PROBE, SH):
            x = p.read_text()
            self.assertEqual([q for q in self.prot if q in x], [], p.name)
            for w in ("pscratch", "/global/cfs", "/global/homes"):
                self.assertNotIn(w, x, (p.name, w))
            self.assertIsNone(re.search(r"covfix[-_A-Za-z0-9]*/", x, re.I), p.name)
        x = PROBE.read_text()
        self.assertEqual([e for e in XSEC_SPELLINGS if e in x], [])
        self.assertEqual(re.findall(r'^EXCLUDED="(.*)"$', x, re.M), [" ".join(EXCLUDED)])

    def test_the_probe_reads_only_the_named_paths(self):
        x = PROBE.read_text()
        code = bash_code(x)
        self.assertEqual(re.findall(r"^R=(.*)$", x, re.M), [CVMFS])
        self.assertEqual(re.findall(r"^G=(.*)$", x, re.M), [GCFG.replace(CVMFS, "$R")])
        self.assertEqual(re.findall(r"^C=(.*)$", x, re.M), ["$G/GDNu20_01a"])
        self.assertEqual(re.findall(r"^X=(.*)$", x, re.M), [XSEC.replace(CVMFS, "$R")])
        self.assertEqual(re.findall(r'^NAMED="(.*)"$', x, re.M), ["ModelConfiguration.xml TuneGeneratorList.xml CommonParam.xml"])
        self.assertEqual(re.findall(r"^  B=(.*)$", x, re.M), ["$G/$e/ModelConfiguration.xml"])
        self.assertEqual(re.findall(r"/cvmfs[^ \n\"']*", code), [CVMFS])
        for w in (r"\bfind\b", r"\brm\b", r"\bmv\b", r"\bcp\b", r"\btee\b", r"\bmkdir\b", r"\btouch\b", r"\bscp\b",
                  r"\bssh\b", r"\bcurl\b", r"\bwget\b", r"\bsbatch\b", r"\beval\b", r"\bsource\b", r"\*", r"\?"):
            self.assertIsNone(re.search(w, code), w)
        rest = code.replace("2>&1", "").replace("2>/dev/null", "").replace("< <(", "")
        self.assertEqual(re.findall(r"[<>]", rest), [])
        self.assertEqual(sorted(set(re.findall(r'\brun "[^"]*" (\w+)', code))), ["cat", "getfattr", "ls"])
        self.assertEqual(len(re.findall(r'\bcat -- ', code)), 1)          # only inside named(), only ever on C's tree
        self.assertEqual(re.findall(r'named "([^"]*)"', code), ["$C", "$C/$s"])

    def test_the_launcher_names_no_cfs_path(self):
        code = lambda t: "\n".join(l for l in t.splitlines() if not l.lstrip().startswith("#"))
        self.assertNotIn("/global/cfs", code(SH.read_text()))
        self.assertNotIn("/cvmfs", code(SH.read_text()))

    def test_the_launcher_makes_one_connect_with_the_exact_command(self):
        t = SH.read_text()
        code = [l for l in t.splitlines() if not l.lstrip().startswith("#")]
        self.assertEqual(re.findall(r'^RCMD="([^"]*)"$', t, re.M), [RCMD + "$MODE"])
        self.assertEqual(len([l for l in code if '"$SSH" -F /dev/null' in l]), 1)
        self.assertEqual(sum(l.count('"$SSH"') + l.count("$SSH ") for l in code), 2)
        self.assertEqual(len([l for l in code if re.search(r"(^|[^A-Za-z_])ssh( |$)", l) and "ssh-keygen" not in l
                              and l != "SSH=/usr/bin/ssh"]), 0)
        self.assertIsNone(re.search(r"\b(scp|sftp|rsync)\b", "\n".join(code)))
        self.assertEqual(re.findall(r"^HOST_L=(.*)$", t, re.M), ["saul.nersc.gov"])




class Generator(unittest.TestCase):
    def test_check_passes_on_the_committed_launcher(self):
        r = subprocess.run([sys.executable, "-B", str(MK), "--check"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_script_sha_is_the_script(self):
        self.assertEqual(re.findall(r"^SCRIPT_SHA=([0-9a-f]{64})$", SH.read_text(), re.M), [sha(PROBE.read_bytes())])

    def test_the_port_diff_is_current(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("make_gdnu_probe", MK)
        mk = importlib.util.module_from_spec(spec); spec.loader.exec_module(mk)
        self.assertEqual((HERE / "port-vs-s3fetch.diff").read_text(), mk.port_diff())

    def test_check_refuses_drift_crlf_and_mode(self):
        d = Path(tempfile.mkdtemp(prefix="gdnu-gen-"))
        try:
            pkg = d / "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/s3-gdnu-probe-20261219"
            pkg.mkdir(parents=True)
            shutil.copytree(REPO / "docs/orchestration/fleet-power", d / "docs/orchestration/fleet-power",
                            ignore=shutil.ignore_patterns("__pycache__", "receipts-*"))
            for f in (PROBE, SH, MK):
                shutil.copy2(f, pkg / f.name)
            chk = lambda: subprocess.run([sys.executable, "-B", str(pkg / MK.name), "--check"], capture_output=True,
                                         text=True).returncode
            self.assertEqual(chk(), 0)
            (pkg / PROBE.name).write_bytes(PROBE.read_bytes() + b"# x\n")
            self.assertEqual(chk(), 1)
            (pkg / PROBE.name).write_bytes(PROBE.read_bytes())
            (pkg / SH.name).write_bytes(SH.read_bytes().replace(b"\n", b"\r\n", 1))
            self.assertEqual(chk(), 1)
            (pkg / SH.name).write_bytes(SH.read_bytes())
            os.chmod(pkg / SH.name, 0o644)
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o777)                                      # executable, but world-writable
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o4755)                                     # 0755 plus a special bit
            self.assertEqual(chk(), 1)
            os.chmod(pkg / SH.name, 0o775)                                      # a checkout under umask 002
            self.assertEqual(chk(), 0)
        finally:
            shutil.rmtree(d)



# ---------------------------------------------------------------- the probe script on a fixture tree
MC = """<?xml version="1.0" encoding="ISO-8859-1"?>
<global_param_list>
<!-- <param type="alg" name="XSecModel"> SECRET-COMMENT </param> -->
<param_set name="Default">
  <param type="alg"  name="Tune">  common  </param>
  <param type="alg"  name="XSecModel">  %s  </param>
  <param type="alg"  name="HadronTransp-Model">  %s  </param>
  <param type="bool" name="Shared">  true </param>
</param_set>
</global_param_list>
"""
EXCL_FIX = {"AR23_20i": ("SECRET-AR23-XSEC", "SECRET-AR23-FSI"),
            "G18_10a": ("gdnu::Xsec/Default", "SECRET-G18A-FSI"),
            "G18_02a": ("SECRET-G1802-XSEC", "genie::HAIntranuke2018/Default"),
            "G21_11a": ("SECRET-G21-XSEC", "SECRET-G21-FSI")}


class Probe(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("gdnu-p-"))
        self.r = self.d / "cvmfs"; self.g = self.r / "cfg"; self.c = self.g / "GDNu20_01a"
        self.x = self.r / "xsec/GDNu2001a00000-k120-e200"
        for p in (self.c / "GDNu20_01a_00_000", self.x):
            p.mkdir(parents=True)
        (self.c / "ModelConfiguration.xml").write_text(
            (MC % ("gdnu::Xsec/Default", "genie::HAIntranuke2018/Default")).replace("SECRET-COMMENT", "gdnu-comment"))
        (self.c / "TuneGeneratorList.xml").write_text("<cfg TuneGeneratorList.xml/>\n")
        for e, (q, h) in EXCL_FIX.items():
            (self.g / e).mkdir()
            (self.g / e / "ModelConfiguration.xml").write_text((MC % (q, h)).replace("</param_set>", (
                "  <param type=\"alg\" name=\"OnlyInG21\"> SECRET-G21 </param>\n" if e == "G21_11a" else "") + "</param_set>"))
        (self.c / "GDNu20_01a_00_000" / "CommonParam.xml").write_text("<tune common/>\n")
        (self.c / "Other.xml").write_text("<not read/>\n")
        (self.x / "spline.xml").write_text("SPLINE BYTES\n")
        (self.r / "outside.xml").write_text("OUTSIDE\n")
        self.bin = self.d / "bin"; self.bin.mkdir()
        (self.bin / "getfattr").write_text('#!/bin/bash\necho "user.revision=\\"9\\""\n')
        os.chmod(self.bin / "getfattr", 0o755)
        self.script()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def script(self, maxsub=None):
        t = rewrite(PROBE.read_text(), "R=%s\nG=%s\nX=%s\n" % (self.r, self.g, self.x))
        if maxsub is not None:
            t = t.replace("MAXSUB=8\n", "MAXSUB=%d\n" % maxsub, 1)
        self.sp = self.d / "p.sh"; self.sp.write_text(t)

    def run_p(self, *args):
        before = sorted((str(p), p.stat().st_mtime_ns) for p in self.r.rglob("*"))
        with open(self.sp) as f:
            r = subprocess.run(["/usr/bin/env", "-i", "PATH=%s:/usr/bin:/bin" % self.bin, "LC_ALL=C", "/bin/bash", "-s",
                                *args], stdin=f, capture_output=True, text=True, timeout=60, cwd=self.d)
        self.assertEqual(sorted((str(p), p.stat().st_mtime_ns) for p in self.r.rglob("*")), before)
        return r.returncode, r.stdout, r.stderr

    def test_the_probe_lists_and_reads_only_the_named_files(self):
        rc, out, err = self.run_p("probe")
        self.assertEqual((rc, err), (0, ""))
        self.assertTrue(out.endswith("PROBE DONE\n"))
        self.assertIn("gdnu::Xsec/Default", out); self.assertIn("<cfg TuneGeneratorList.xml/>", out)
        self.assertIn("<tune common/>", out)
        self.assertIn("== absent %s/CommonParam.xml" % self.c, out)
        self.assertIn("== absent %s/GDNu20_01a_00_000/ModelConfiguration.xml" % self.c, out)
        for x in ("<not read/>", "SPLINE BYTES", "OUTSIDE"):
            self.assertNotIn(x, out)
        self.assertIn("spline.xml", out)                       # the genie_xsec directory is listed, not read
        self.assertIn("subdirectories 1\n", out)
        self.assertIn('user.revision="9"', out)
        self.assertEqual(out.count("\nrc=0\n"), 11)    # getfattr, 2 listings + 2 named files, 1 + 1 in the subdirectory, 4 keydiffs

    def keydiffs(self, out):
        """{excluded CMC: (sorted differing keys, its S line)} from the probe's output"""
        res = {}
        for e in EXCLUDED:
            blk = out.split("== keydiff GDNu20_01a %s\n" % e, 1)[1].split("\n== ", 1)[0]
            ls = blk.splitlines()
            res[e] = ([l[2:] for l in ls if l.startswith("K ")], [l for l in ls if l.startswith("S ")])
        return res

    def test_the_key_diff_prints_only_keys_and_no_excluded_value(self):
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        k = self.keydiffs(out)
        self.assertEqual(k["G18_10a"][0], ["HadronTransp-Model"])          # FSI only: the one key
        self.assertEqual(k["AR23_20i"][0], ["HadronTransp-Model", "XSecModel"])
        self.assertEqual(k["G18_02a"][0], ["XSecModel"])
        self.assertEqual(k["G21_11a"][0], ["HadronTransp-Model", "OnlyInG21", "XSecModel"])
        self.assertEqual(k["G18_02a"][1], ["S params-a 4 params-b 4 differing-keys 1 unparsed 0"])
        self.assertEqual(k["G21_11a"][1], ["S params-a 4 params-b 5 differing-keys 3 unparsed 0"])
        for e, (q, h) in EXCL_FIX.items():                                     # no value of an excluded file is shown
            for v in (q, h, "SECRET-G21"):
                if v not in ("gdnu::Xsec/Default", "genie::HAIntranuke2018/Default"):
                    self.assertNotIn(v, out, (e, v))
        self.assertNotIn("SECRET-COMMENT", out)
        self.assertEqual([l for l in out.splitlines() if "SECRET" in l], [])

    def test_the_key_diff_ignores_comments_and_whitespace_and_keeps_repeats(self):
        (self.g / "G18_10a" / "ModelConfiguration.xml").write_text(
            MC.replace("<param_set", "<!-- <param type=\"alg\" name=\"Ghost\"> x </param> -->\n<param_set", 1)
              .replace("  <param type=\"alg\"  name=\"Tune\">", "  <param type=\"alg\"  name=\"Tune\">\n\t  ")
            % ("gdnu::Xsec/Default", "genie::HAIntranuke2018/Default"))
        (self.g / "G18_02a" / "ModelConfiguration.xml").write_text(     # a repeat BEFORE the value GDNu also has
            (MC % ("gdnu::Xsec/Default", "genie::HAIntranuke2018/Default")).replace(
                "<param_set name=\"Default\">\n",
                "<param_set name=\"Default\">\n  <param type=\"alg\" name=\"XSecModel\"> SECRET-REPEAT </param>\n"))
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        k = self.keydiffs(out)
        self.assertEqual(k["G18_10a"], ([], ["S params-a 4 params-b 4 differing-keys 0 unparsed 0"]))
        self.assertEqual(k["G18_02a"][0], ["XSecModel"])
        self.assertNotIn("SECRET-REPEAT", out); self.assertNotIn("Ghost", out)

    def test_a_missing_linked_or_empty_excluded_file_is_refused_not_read(self):
        os.unlink(self.g / "G18_02a" / "ModelConfiguration.xml")
        os.symlink(self.r / "outside.xml", self.g / "G18_02a" / "ModelConfiguration.xml")
        (self.g / "G21_11a" / "ModelConfiguration.xml").write_text("")
        shutil.rmtree(self.g / "AR23_20i")
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        k = self.keydiffs(out)
        for e in ("G18_02a", "G21_11a", "AR23_20i"):
            self.assertEqual(k[e], ([], ["S keydiff-refused %s file not a non-empty regular file" % e]), e)
        self.assertNotIn("OUTSIDE", out)

    def test_usage(self):
        for a in ([], ["fetch"]):
            rc, out, _ = self.run_p(*a)
            self.assertEqual(rc, 2, (a, out)); self.assertIn("PROBE-USAGE", out); self.assertNotIn("==", out)

    def test_a_linked_named_file_or_subdirectory_is_not_followed(self):
        os.unlink(self.c / "ModelConfiguration.xml")
        os.symlink(self.r / "outside.xml", self.c / "ModelConfiguration.xml")
        os.symlink(self.r, self.c / "linkdir")
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        self.assertIn("== skip link %s/ModelConfiguration.xml" % self.c, out)
        self.assertNotIn("OUTSIDE", out)
        self.assertNotIn("== ls -la %s/linkdir" % self.c, out)
        self.assertIn("subdirectories 1\n", out)

    def test_at_most_maxsub_subdirectories(self):
        for i in range(3):
            (self.c / ("s%d" % i)).mkdir()
        self.script(maxsub=2)
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        self.assertIn("== more than 2 subdirectories: stopped", out)
        self.assertEqual(len(re.findall(r"^== ls -la %s/" % re.escape(str(self.c)), out, re.M)), 2)

    def test_a_missing_configuration_directory_still_ends(self):
        shutil.rmtree(self.c)
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        self.assertIn("subdirectories 0\n", out); self.assertTrue(out.endswith("PROBE DONE\n"))
        self.assertRegex(out, r"== ls -la %s\n[^\n]*\nrc=2\n" % re.escape(str(self.c)))


class Criterion(Probe):
    """criterion_ii.py on the probe's own output from the fixture tree, and on damaged copies of it"""
    def judge(self, text):
        import importlib.util
        spec = importlib.util.spec_from_file_location("criterion_ii", HERE / "criterion_ii.py")
        m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
        return m.judge(text)

    def out(self):
        rc, out, _ = self.run_p("probe")
        self.assertEqual(rc, 0, out)
        return out

    def test_fsi_only_g18_10a_fails(self):
        rc, lines = self.judge(self.out())
        self.assertEqual(rc, 1, lines)
        self.assertEqual(lines[-1], "VERDICT: (ii) FAIL")
        self.assertIn("G18_10a: 1 differing keys, 0 other than HadronTransp-Model: FSI-ONLY OR IDENTICAL", lines[1])

    def test_all_four_differing_beyond_fsi_passes(self):
        (self.g / "G18_10a" / "ModelConfiguration.xml").write_text(MC % ("SECRET-G18A-XSEC", "SECRET-G18A-FSI"))
        rc, lines = self.judge(self.out())
        self.assertEqual((rc, lines[-1]), (0, "VERDICT: (ii) PASS"), lines)
        r = subprocess.run([sys.executable, "-I", "-B", str(HERE / "criterion_ii.py"), "/dev/stdin"],
                           input=self.out(), capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertNotIn("SECRET", r.stdout)

    def test_identical_fails(self):
        (self.g / "G18_02a" / "ModelConfiguration.xml").write_text(
            (MC % ("gdnu::Xsec/Default", "genie::HAIntranuke2018/Default")).replace("SECRET-COMMENT", "x"))
        rc, lines = self.judge(self.out())
        self.assertEqual(rc, 1, lines)
        self.assertIn("G18_02a: 0 differing keys", lines[2])

    def test_incomplete_outputs_never_pass(self):
        (self.g / "G18_10a" / "ModelConfiguration.xml").write_text(MC % ("SECRET-G18A-XSEC", "SECRET-G18A-FSI"))
        good = self.out()
        self.assertEqual(self.judge(good)[0], 0)
        bad = {
            "truncated": good[:good.index("== keydiff GDNu20_01a G21_11a")],
            "no done": good.replace("PROBE DONE\n", ""),
            "rc 124": good.replace("unparsed 0\nrc=0\n", "unparsed 0\nrc=124\n", 1),
            "unparsed": good.replace("unparsed 0\n", "unparsed 1\n", 1),
            "count off": good.replace("differing-keys 2 ", "differing-keys 3 ", 1),
            "a block twice": good.replace("== keydiff GDNu20_01a G18_02a", "== keydiff GDNu20_01a G18_10a", 1),
            "refused": re.sub(r"(== keydiff GDNu20_01a G21_11a\n)(?:[^\n]*\n)*?rc=0\n",
                              r"\1S keydiff-refused G21_11a file not a non-empty regular file\n", good),
            "a fifth": good.replace("== ls -la " + str(self.x), "== keydiff GDNu20_01a G18_10b\nK x\nS params-a 1 params-b 1 "
                                    "differing-keys 1 unparsed 0\nrc=0\n== ls -la " + str(self.x)),
            "empty side": good.replace("params-a 4 params-b 4", "params-a 0 params-b 4", 1),
            "an extra block": good.replace("== ls -la " + str(self.x), "== keydiff GDNu20_01a G18_10a\nK XSecModel\nS params-a 4 "
                                           "params-b 4 differing-keys 1 unparsed 0\nrc=0\n== ls -la " + str(self.x)),
        }
        for why, text in bad.items():
            self.assertNotEqual(text, good, why)
            rc, lines = self.judge(text)
            self.assertEqual(rc, 2, (why, lines))
            self.assertEqual(lines[-1], "VERDICT: INCOMPLETE", why)


TOKENS = {"FETCH": "ACK-COV2D-GDNUPROBE-20261219T070000Z", "OTHER": "ACK-COV2D-GDNUFETCH-20261219T070000Z",
          "F1": "ACK-COV2D-S3NPZFETCH-20261217T070000Z"}


class Launcher(unittest.TestCase):
    def setUp(self):
        self.d = Path(fts.mkdtemp("gdnu-l-"))
        self.pkg = self.d / "pkg"; self.pkg.mkdir()
        self.bin = self.d / "bin"; self.bin.mkdir()
        self.out = self.d / "out"
        self.snap = self.d / "snap"
        self.lock = self.d / "window.lock"
        (self.bin / "ssh").write_text("#!/bin/bash\necho CALL >> " + str(self.d / "ssh-calls") + "\nprintf '%s\\n' \"$@\" > " + str(self.d / "ssh-argv") + "\ncat > "
                                      + str(self.d / "ssh-stdin") + "\necho 'PROBE DONE fake'\n"
                                      + "[ -z \"${FAKE_SSH_LOCK_UTC:-}\" ] || chmod 400 " + str(self.out) + "/*/utc.txt\n"
                                      + "[ -z \"${FAKE_SSH_BLOCK_RC:-}\" ] || for o in " + str(self.out)
                                      + "/*/; do mkdir \"${o}s-rc.txt\"; done\n"
                                      + "exit ${FAKE_SSH_RC:-0}\n")
        (self.bin / "date").write_text(            # FAKE_DATE_FAIL_NTH=k: the k-th `date -u +%FT%TZ` fails
            "#!/bin/bash\n[ \"${FAKE_DATE_FAIL:-}\" = \"$*\" ] && exit 1\n"
            "[ \"${FAKE_DATE_BLANK:-}\" = \"$*\" ] && exit 0\n"
            "if [ -n \"${FAKE_DATE_FAIL_NTH:-}${FAKE_DATE_LOCK_NTH:-}\" ] && [ \"$*\" = \"-u +%%FT%%TZ\" ]; then\n"
            "  echo x >> %s; k=$(wc -l < %s)\n"
            "  [ \"$k\" = \"${FAKE_DATE_FAIL_NTH:-}\" ] && exit 1\n"
            "  [ \"$k\" = \"${FAKE_DATE_LOCK_NTH:-}\" ] && chmod 400 %s/*/utc.txt\n"
            "fi\n"
            "if [ -n \"${FAKE_DATE_S_NTH:-}\" ] && [ \"$*\" = \"-u +%%s\" ]; then\n"
            "  echo x >> %s; [ $(wc -l < %s) -eq \"$FAKE_DATE_S_NTH\" ] && { echo \"$FAKE_DATE_S\"; exit 0; }\n"
            "fi\n"
            "exec /usr/bin/date \"$@\"\n" % (self.d / "date-calls", self.d / "date-calls", self.out,
                                                 self.d / "date-s-calls", self.d / "date-s-calls"))
        os.chmod(self.bin / "date", 0o755)
        (self.bin / "pmset").write_text("#!/bin/bash\necho \"Now drawing from 'AC Power'\"\n")
        self.cert_left(7200)
        for f in ("ssh", "pmset", "ssh-keygen"):
            os.chmod(self.bin / f, 0o755)
        self.script_bytes = PROBE.read_bytes()
        self.window()
        self.launcher()

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def cert_left(self, secs, extra="", rc=0):
        t = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + secs))
        (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho 'cert:'\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n%s"
                                             "exit %d\n" % (t, extra, rc))
        os.chmod(self.bin / "ssh-keygen", 0o755)

    def window(self, tok=None, families="-", ahead=3600, lines=7, twice=False):
        lb = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + ahead))
        b = ["token=" + (tok or TOKENS["FETCH"]), "lane=tier3-design", "issued_utc=2026-12-19T07:00:00Z",
             "launch_by_utc=" + lb, "reserve=0", "fence=CLEAR", "families=" + families][:lines]
        blk = "\n".join(b) + "\n"
        self.lock.write_text(blk + ("\n" + blk if twice else ""))

    def launcher(self, script=None, script_sha=None, edit=None):
        t = SH.read_text() if edit is None else edit(SH.read_text())
        block = ("SSH=%s/ssh\nPMSET=%s/pmset\nLOCK=%s\nCERT=%s/cert.pub\nKEY=%s/key\nNUSER=zz\nOUTROOT=%s\n"
                 'CAFF="/usr/bin/env"\nPERL=/usr/bin/perl\nSTAT=/usr/bin/stat\nSNAPROOT=%s\nHOST_L=saul.nersc.gov\n'
                 % (self.bin, self.bin, self.lock, self.d, self.d, self.out, self.snap))
        t = rewrite(t, block)
        if script_sha:
            t = re.sub(r"^SCRIPT_SHA=\S+$", "SCRIPT_SHA=" + script_sha, t, flags=re.M)
        (self.pkg / SH.name).write_text(t)
        os.chmod(self.pkg / SH.name, 0o755)
        (self.pkg / PROBE.name).write_bytes(script if script is not None else self.script_bytes)
        self.gosha = sha((self.pkg / SH.name).read_bytes())

    def fleet(self):
        fts.fleet_checkout(self.d)

    def run_l(self, *args, env=None):
        e = {"PATH": "%s:/usr/bin:/bin" % self.bin, "HOME": str(self.d), "LC_ALL": "C"}
        e.update(env or {})
        r = subprocess.run(["bash", str(self.pkg / SH.name)] + list(args), capture_output=True, text=True, env=e,
                           timeout=60, umask=0o022)     # an inherited 077 would hide a missing `umask 077`
        return r.returncode, r.stdout + r.stderr

    def no_connect(self):
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((self.d / "ssh-argv").exists())
        self.assertFalse(self.out.exists())

    def test_launcher_usage(self):
        for a in ([], [self.gosha, TOKENS["FETCH"]], [self.gosha, TOKENS["FETCH"], "probe", "x"],
                  [self.gosha, TOKENS["FETCH"], "fetch"], [self.gosha, TOKENS["FETCH"], "verify"]):
            rc, out = self.run_l(*a)
            self.assertEqual(rc, 2, (a, out))
        self.no_connect()

    def test_go_sha_and_token(self):
        self.assertEqual(self.run_l("x" * 64, TOKENS["FETCH"], "probe")[0], 2)
        for other in (TOKENS["OTHER"], TOKENS["F1"]):           # another GDNU family; the S3 npz fetch's family
            rc, out = self.run_l(self.gosha, other, "probe")
            self.assertEqual(rc, 2, out); self.assertIn("GDNUPROBE", out)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"][:-1] + "x", "probe")[0], 2)
        self.assertEqual(self.run_l(self.gosha, "ZZZ" + TOKENS["FETCH"][3:], "probe")[0], 2)
        self.no_connect()

    def test_a_launcher_that_is_not_the_gos_refuses(self):
        self.fleet()
        rc, out = self.run_l("0" * 64, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    def test_a_changed_script_refuses(self):
        self.fleet()
        self.launcher(script=self.script_bytes + b"# x\n")
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out); self.assertIn("not the pinned", out)
        self.no_connect()

    def test_power_refused(self):
        self.fleet()
        fts.refuse_power(self.d, lambda: (self.bin / "pmset").write_text(
            "#!/bin/bash\necho \"Now drawing from 'Battery Power'\"\necho ' -InternalBattery-0 (id=1)\t10%; discharging;'\n"))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out)
        self.no_connect()

    def test_check_only(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", "--check-only")
        self.assertEqual(rc, 0, out)
        self.assertIn("gates passed: launcher %s, mode probe" % self.gosha, out)
        self.assertIn("check-only: no connect made", out)
        self.no_connect()

    def test_probe_sends_the_snapshot_and_the_exact_command(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 0, out)
        self.assertEqual((self.d / "ssh-calls").read_text(), "CALL\n")
        argv = (self.d / "ssh-argv").read_text().splitlines()
        self.assertEqual(argv[-2:], ["saul.nersc.gov", RCMD + "probe"])
        self.assertIn("CertificateFile=%s/cert.pub" % self.d, argv)
        self.assertIn("ProxyJump=none", argv); self.assertIn("ForwardAgent=no", argv)
        self.assertEqual((self.d / "ssh-stdin").read_bytes(), self.script_bytes)
        o = [p for p in self.out.iterdir()]
        self.assertEqual(len(o), 1); o = o[0]
        self.assertTrue(o.name.startswith("probe-"))
        self.assertEqual((o / "s-rc.txt").read_text(), "0\n")
        self.assertEqual((o / "listing.out").read_text(), "PROBE DONE fake\n")
        self.assertEqual((o / "remote-commands.txt").read_text(), "s saul.nersc.gov %sprobe\n" % RCMD)
        for f in ("preflight.txt", "script-sha256.txt", "launcher-sha256.txt", "window.txt", "utc.txt"):
            self.assertTrue((o / f).is_file(), f)
        self.assertEqual(list(self.snap.iterdir()), [])
        self.assertEqual(os.stat(o).st_mode & 0o777, 0o700)

    def test_ssh_rc_is_the_exit(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={"FAKE_SSH_RC": "5"})
        self.assertEqual(rc, 5, out)
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "5\n")

    def test_window_refusals(self):
        self.fleet()
        os.unlink(self.lock)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 3)
        for kw in ({"lines": 6}, {"ahead": -60}, {"families": "eav139_pvl139"}, {"twice": True}, {"tok": TOKENS["F1"]}):
            self.window(**kw)
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
            self.assertEqual(rc, 3, (kw, out))
        good = ["token=" + TOKENS["FETCH"], "lane=tier3-design", "issued_utc=2026-12-19T07:00:00Z",
                "launch_by_utc=" + time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() + 3600)), "reserve=0",
                "fence=CLEAR", "families=-"]
        for why, lines in (("impossible date", good[:3] + ["launch_by_utc=2099-99-99T99:99:99Z"] + good[4:]),
                           ("reordered", good[:4] + [good[5], good[4]] + good[6:]),
                           ("extra field", good + ["extra=1"])):
            self.lock.write_text("\n".join(lines) + "\n")
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
            self.assertEqual(rc, 3, (why, out))
        real = self.d / "real.lock"
        real.write_text("\n".join(good) + "\n")
        os.unlink(self.lock); os.symlink(real, self.lock)
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, ("symlink lock", out))
        self.no_connect()

    def test_the_window_closing_before_the_connect_stops_it(self):
        self.fleet()
        self.window(ahead=5)
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\necho x >> %s\n[ $(wc -l < %s) -eq 1 ] || sleep 7\n"
            "echo '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (c, c, hi))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "3\n")

    def test_snaproot_must_be_a_private_plain_directory(self):
        self.fleet()
        real = self.d / "realsnap"; real.mkdir(mode=0o700)
        os.symlink(real, self.snap)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 3)
        os.unlink(self.snap); self.snap.mkdir(mode=0o700); os.chmod(self.snap, 0o770)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 3)
        self.no_connect()

    def test_a_battery_refuses_on_linux(self):
        self.fleet()
        if sys.platform == "darwin":
            self.skipTest("the Linux arm")
        psu = self.d / "psu"; (psu / "BAT0").mkdir(parents=True)
        self.launcher(edit=lambda t: t.replace("PP_PSU=/sys/class/power_supply\n", "PP_PSU=%s\n" % psu, 1))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out); self.assertIn("battery", out)
        self.no_connect()

    def test_a_failed_end_receipt_is_not_exit_0(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={"FAKE_SSH_LOCK_UTC": "1"})
        self.assertEqual(rc, 3, out)
        self.assertIn("receipt could not be written", out)

    def test_a_failed_step_receipt_alone_is_not_exit_0(self):
        """s-rc.txt cannot be written; the final utc.txt append still succeeds: the step's own guard sets rc 3"""
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={"FAKE_SSH_BLOCK_RC": "1"})
        self.assertEqual(rc, 3, out)
        self.assertIn("its receipt could not be written", out)
        self.assertTrue((next(self.out.iterdir()) / "utc.txt").read_text().splitlines()[-1].startswith("end "))

    def test_a_failed_final_receipt_alone_is_not_exit_0(self):
        """the final end line only: (a) its `date` (the 4th `date -u +%FT%TZ`) fails; (b) that date succeeds but
        utc.txt has just been made read-only, so the append itself fails. The step's receipts are written in both."""
        self.fleet()
        for k, v in (("FAKE_DATE_FAIL_NTH", "4"), ("FAKE_DATE_LOCK_NTH", "4")):
            for x in (self.d / "date-calls",):
                if x.exists():
                    x.unlink()
            if self.out.exists():
                for o in self.out.iterdir():
                    for f in o.iterdir():
                        os.chmod(f, 0o600)
                shutil.rmtree(self.out)
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={k: v})
            self.assertEqual(rc, 3, (k, out))
            self.assertIn("the end receipt could not be written", out)
            self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "0\n")

    def test_a_failed_preflight_receipt_refuses_before_the_connect(self):
        self.fleet()
        (self.bin / "mkdir").write_text('#!/bin/bash\n/bin/mkdir "$@" || exit $?\nfor a; do case "$a" in */probe-*) '
                                        '/bin/mkdir "$a/window.txt";; esac; done\n')
        os.chmod(self.bin / "mkdir", 0o755)
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 3, out)
        self.assertIn("could not write the receipts", out)
        self.assertFalse((self.d / "ssh-calls").exists())

    def test_a_blank_receipt_time_refuses_before_the_connect(self):
        self.fleet()
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={"FAKE_DATE_BLANK": "-u +%FT%TZ"})
        self.assertEqual(rc, 3, out)            # date succeeds with empty output: only the non-empty check refuses
        self.assertIn("REFUSED: date", out)
        self.assertFalse((self.d / "ssh-calls").exists())
        self.assertFalse((next(self.out.iterdir()) / "utc.txt").exists())

    def test_a_snapshot_that_cannot_be_scanned_refuses(self):
        self.fleet()
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\nrm -f %s/gdnuprobe.*/s.sh\necho '        Valid: from 2026-01-01T00:00:00 to %s'\n" % (self.snap, hi))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 6, out)
        self.assertIn("cannot be scanned (grep rc 2)", out)
        self.assertFalse((self.d / "ssh-calls").exists())

    def test_cert_refusals(self):
        self.fleet()
        self.cert_left(300 + 900 - 60)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 4)
        self.cert_left(7200, rc=1)
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 4)
        self.cert_left(7200, extra="echo '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n")
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 4)
        (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho '        Valid: forever'\n")
        self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 4)
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        for line in ("        Valid: from 2026-01-01T00:00:00 to %s trailing" % hi,
                     "x       Valid: from 2026-01-01T00:00:00 to %s" % hi):
            (self.bin / "ssh-keygen").write_text("#!/bin/bash\necho 'cert:'\necho '%s'\n" % line)
            self.assertEqual(self.run_l(self.gosha, TOKENS["FETCH"], "probe")[0], 4, line)
        self.no_connect()

    def test_a_bad_clock_in_the_cert_arithmetic_refuses(self):
        """the 2nd `date -u +%s` (the cert's; the window's is the 1st and stays real) returns a non-number, then a
        huge negative epoch: an empty, then a 10+-digit `left`, each refused by the gate's regex"""
        self.fleet()
        for v in ("12x", "-99999999999"):
            x = self.d / "date-s-calls"
            if x.exists():
                x.unlink()
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe", env={"FAKE_DATE_S_NTH": "2", "FAKE_DATE_S": v})
            self.assertEqual(rc, 4, (v, out))
        self.no_connect()

    def test_the_step_rechecks_the_cert_before_its_connect(self):
        self.fleet()
        c = self.d / "keygen-calls"
        hi = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 7200))
        lo = time.strftime("%Y-%m-%dT%H:%M:%S", time.gmtime(time.time() + 300 + 300 - 120))
        (self.bin / "ssh-keygen").write_text(
            "#!/bin/bash\necho x >> %s\nif [ $(wc -l < %s) -eq 1 ]; then t=%s; else t=%s; fi\n"
            "echo \"        Valid: from 2026-01-01T00:00:00 to $t\"\n" % (c, c, hi, lo))
        rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
        self.assertEqual(rc, 4, out)
        self.assertIn("STOP before step s", out)
        self.assertFalse((self.d / "ssh-argv").exists())
        self.assertEqual((next(self.out.iterdir()) / "s-rc.txt").read_text(), "4\n")
        self.assertEqual(len(c.read_text().splitlines()), 2)

    def test_tape_in_the_script_refuses(self):
        self.fleet()
        for planted in (b"# /x/.tape/y\n", b"open('/x/.tape')\n", b'p = "/x/.tape"\n', b"x=/x/.tape;\n"):
            b = self.script_bytes + planted
            self.launcher(script=b, script_sha=sha(b))
            rc, out = self.run_l(self.gosha, TOKENS["FETCH"], "probe")
            self.assertEqual(rc, 6, (planted, out))
        self.no_connect()


if __name__ == "__main__":
    unittest.main()
