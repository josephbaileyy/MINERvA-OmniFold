#!/usr/bin/env python3
"""The verification's code copy holds every path the job reads (the director, 2026-12-24; job 63544151 failed on a cut
copy). deploy-needs.txt is the derived list, deploy-cone.txt the folders copied, and login_verify.sh compares the two on
the real copy before any sbatch.

    python3 -B tests/test_deploy_needs.py        reads HEAD: commit first

The login's own lines, from its git gate to its inode cap, run under bash with real git on a clone of this repo.
"""
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG.parent / "sparse-deploy-20261220"))
import make_deploy_needs as mk  # noqa: E402
import sparse_deploy as sd  # noqa: E402

E = sd.E
REV = sd.git("rev-parse", "HEAD", cwd=sd.REPO).strip()
LOGIN = (PKG / "login_verify.sh").read_text()
START, END = "gv=$(git --version) ", 'over the cap $DEPLOY_INODE_CAP"\n'
CAP = int(re.search(r"^DEPLOY_INODE_CAP=(\d+) ", LOGIN, re.M).group(1))
NEEDS = (PKG / "deploy-needs.txt").read_text().splitlines()
CONE = (PKG / "deploy-cone.txt").read_text().splitlines()
#: tracked paths outside the copy that a needed program names relative to a folder, reviewed 2026-12-24: no verification
#: opens one. The last three are opened when ens_capture is imported, which the guard's run (--kind A) never does:
#: test_sparse_deploy.T1Imports holds that premise, and no copy a verification has run on held them
NOT_READ = {
    f"{E}/arrays-a-20261210": "class_manifest_latredump's sys.path entry; the one module it imports is on the list",
    f"{E}/lateral-redump-20261209/run3-fetch-20261210T204139Z/s.out":
        "class_manifest_latredump.FETCH: where its pinned digests came from; the program never uses the constant",
    f"{E}/lateral-redump-20261209/tables/latredump.json":
        "class_manifest_latredump.TABLE_REL: read in run 3's own deploy, inside the PW",
    f"{E}/receipts/f32": "ensemble_common: a comment's reference",
    f"{E}/sparse-deploy-20261220/make_deploy_needs.py": "login_verify.sh: a comment's reference",
    "nd-unfolding/ess_e/ess_capture.py": "opened by ens_capture and evw5d at import",
    "nd-unfolding/evw5d": "ensemble_data's sys.path entry",
    "nd-unfolding/evw5d/evw5d.py": "imported by ensemble_data",
}


class TheList(unittest.TestCase):
    def test_it_is_what_the_program_derives(self):
        want = mk.derive(REV)
        self.assertEqual(sorted(set(want) - set(NEEDS)), [], "needed and not on the list: run make_deploy_needs.py")
        self.assertEqual(sorted(set(NEEDS) - set(want)), [], "on the list and not needed: run make_deploy_needs.py")
        self.assertEqual(NEEDS, want)

    def test_it_is_not_vacuous(self):
        bound = set(sd.bound_files(REV, "verify"))
        self.assertIn(mk.NEEDS, bound)
        self.assertLessEqual(bound, set(NEEDS))
        rosters = {p for t in sd.tables(REV).values() for p in sd.table_rosters(t)}
        self.assertGreaterEqual(len(rosters), 11)
        self.assertLessEqual(rosters, set(NEEDS))
        self.assertIn("nd-unfolding/ensemble/ensemble_common.py", NEEDS)
        # every roster any table text names, however it is keyed
        named = {m for c in sd.tables(REV) for m in
                 re.findall(rf"{re.escape(sd.APKG)}/tables/rosters/[A-Za-z0-9_.-]+",
                            sd.show(REV, f"{sd.APKG}/tables/arrays-a-{c}.json"))}
        self.assertEqual({p for p, t in sd.types(REV, named).items() if t == "blob"} - set(NEEDS), set())

    def planted(self, rel, text):
        """mk.derive at REV as if the program ``rel`` ended with ``text``."""
        show = sd.show
        with mock.patch.object(sd, "show", lambda rev, f: show(rev, f) + (text if f == rel else "")):
            return mk.derive(REV)

    def test_an_import_the_copy_cannot_serve_is_refused_by_name(self):
        f = f"{E}/class-verifier-20261209/class_verify_f0.py"
        where = 'sys.path.insert(0, str(HERE.parents[6] / "nd-unfolding/evw5d"))\n'
        for text, *names in (
                ("\n" + where + "import evw5d_mutation\n", "evw5d_mutation", "nd-unfolding/evw5d/evw5d_mutation.py"),
                ("\n" + where + "import evw5d\n", "evw5d", "outside the copy"),      # reviewed for another importer only
                ("\n" + where + "def g():\n    import evw5d\n", "evw5d", "outside the copy"),
                ("\nimport no_such_module_here\n", "no_such_module_here", "not found")):
            with self.subTest(names[0], text=text[-30:]), self.assertRaises(mk.Refused) as e:
                self.planted(f, text)
            for n in (*names, f):
                self.assertIn(n, str(e.exception))
        with self.assertRaises(mk.Refused):                 # the reviewed importer, but no longer inside a function
            self.planted("nd-unfolding/ensemble/ensemble_data.py", "\nimport evw5d\n")

    def test_a_file_named_beside_the_program_is_on_the_list(self):
        d = f"{E}/f0-class-verify-20261219"
        got = self.planted(f"{d}/verify_f0_class.py", '\nX = HERE / "README.md"\nY = HERE / "not-tracked.json"\n')
        self.assertEqual(set(got) - set(NEEDS), {f"{d}/README.md"})

    def test_every_path_is_in_the_folders_copied(self):
        out = [p for p in NEEDS if not sd.in_cone(p.rstrip("/"), CONE, p.endswith("/"))]
        self.assertEqual(out, [], "add the folder to deploy-cone.txt")

    def test_a_name_relative_to_a_folder_is_on_the_list_or_reviewed(self):
        """The derivation sees repo-relative names. A program can also name a file from its own folder or its parent's."""
        found = {}
        for f in [p for p in NEEDS if p.endswith((".py", ".sh"))] + [sd.LOGINS["verify"]]:
            text = sd.show(REV, f)
            toks = {t.rstrip(".") for t in sd.TOKEN.findall(text)}
            toks |= set(re.findall(r"""["']([A-Za-z0-9_.-]+\.(?:py|json|tsv|txt|out|npz|md|sh))["']""", text))
            toks |= {"/".join(re.findall(r'"([^"]+)"', m)) for m in re.findall(r'((?:\s*/\s*"[^"]+")+)', text)}
            for base in (E, f.rsplit("/", 1)[0], sd.APKG, f"{E}/f0-20261213", "nd-unfolding", "nd-unfolding/ensemble",
                         "nd-unfolding/pv-ladder"):
                for p, t in sd.types(REV, {f"{base}/{x}" for x in toks if x}).items():
                    if not sd.in_cone(p, CONE, t == "tree"):
                        found.setdefault(p, set()).add(f.rsplit("/", 1)[1])
        self.assertEqual({p: sorted(w) for p, w in found.items() if p not in NOT_READ}, {})
        self.assertEqual(sorted(set(NOT_READ) - set(found)), [], "a reviewed entry nothing names any more")


class TheLoginChecksTheCopy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="deploy-needs-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        sd.git("clone", "--quiet", "--bare", "--shared", str(sd.REPO), str(cls.tmp / "src.git"))

    def deploy(self, cone=CONE, plant="", mode="verify", gd=""):
        """(rc, output) of the login's lines with this folder list; ``plant`` runs just before the check of the needs."""
        vdir = Path(tempfile.mkdtemp(prefix="vdir-", dir=self.tmp))
        try:
            (vdir / "deploy").mkdir()
            body = LOGIN[LOGIN.index(START):LOGIN.index(END) + len(END)]
            block, mark = "".join(d + "\n" for d in CONE) + "CONE\n", "# every path the verification reads is in the copy"
            assert body.count(block) == 1 and body.count(mark) == 1
            body = body.replace(block, "".join(d + "\n" for d in cone) + "CONE\n").replace(mark, plant + "\n" + mark)
            pre = (f'stop() {{ echo "STOP $*"; exit 2; }}\nVDIR={shlex.quote(str(vdir))}; W=$VDIR/deploy/wrapper\n'
                   f'URL={shlex.quote(str(self.tmp / "src.git"))}; M={REV}; HERE={sd.VPKG}; MODE={mode}; CLS=x; GD={gd}\n'
                   f'DEPLOY_INODE_CAP={CAP}\n')
            env = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **sd.GIT_ENV}
            r = subprocess.run(["bash", "--noprofile", "--norc", "-c", pre + body + "echo CHECKS-PASSED\n"], cwd=self.tmp,
                               env=env, capture_output=True, text=True, timeout=300)
            return r.returncode, r.stdout + r.stderr
        finally:
            shutil.rmtree(vdir, ignore_errors=True)

    def stops(self, got, *names):
        rc, out = got
        self.assertEqual(rc, 2, out[-2000:])
        last = out.rstrip().splitlines()[-1]
        self.assertTrue(last.startswith("STOP the copy lacks "), last)
        for n in names:
            self.assertIn(n, last)

    def test_the_copy_as_shipped(self):
        rc, out = self.deploy()
        self.assertEqual(rc, 0, out[-2000:])
        self.assertIn(f"deploy needs: {len(NEEDS)} paths, all in the copy\n", out)
        self.assertTrue(out.endswith("CHECKS-PASSED\n"), out[-500:])
        self.assertLessEqual(CAP, sd.CAPS["verify"])
        print("  " + re.search(r"^deploy_inodes=.*$", out, re.M).group(0), file=sys.stderr)

    def test_each_folder_left_out_stops_the_login_with_the_missing_names(self):
        with ThreadPoolExecutor(2) as pool:
            got = list(pool.map(lambda d: self.deploy([c for c in CONE if c != d]), CONE))
        for d, g in zip(CONE, got):
            with self.subTest(folder=d):
                rest = [c for c in CONE if c != d]
                lost = [p for p in NEEDS if not sd.in_cone(p.rstrip("/"), rest, p.endswith("/"))]
                self.assertTrue(lost, "a folder no needed path is in")
                if mk.NEEDS in lost:                 # the list went with the folder: the login names the list
                    self.stops(g, f"lacks {mk.NEEDS}")
                else:
                    self.stops(g, f"lacks {len(lost)} of", *lost)

    def test_one_path_gone_or_a_link(self):
        f, d = f"{sd.APKG}/tables/rosters/setA-139-b3.tsv", "nd-unfolding/ensemble"
        self.stops(self.deploy(plant=f'rm "$W/{f}"'), "lacks 1 of", f)
        self.stops(self.deploy(plant=f'ln -sf /dev/null "$W/{f}"'), "lacks 1 of", f)
        self.stops(self.deploy(plant=f'mv "$W/{d}" "$W/gone"'), f"{d}/ ", f"{d}/ensemble_common.py")
        self.stops(self.deploy(plant=f'rm "$W/{mk.NEEDS}"'), mk.NEEDS)
        self.stops(self.deploy(plant=f': > "$W/{mk.NEEDS}"'), mk.NEEDS)

    def test_a_shortened_list_is_not_the_bound_one(self):
        rc, out = self.deploy(plant=f'sed -i 1d "$W/{mk.NEEDS}"')
        self.assertEqual(rc, 2, out[-2000:])
        self.assertIn("STOP bound blobs differ", out)

    def test_the_gate_receipt_the_go_names(self):
        here = sorted(p.parent.name for p in (PKG.parent / "f0-20261213/gates").glob("preverdict-run-*/out.txt"))
        self.assertTrue(here)
        rc, out = self.deploy(mode="f0", gd=here[-1])
        self.assertEqual(rc, 0, out[-2000:])
        self.stops(self.deploy(mode="f0", gd="preverdict-run-19990101"), "gates/preverdict-run-19990101/out.txt")


if __name__ == "__main__":
    unittest.main()
