#!/usr/bin/env python3
"""Tests for make_config_u1.py: U-A is built from committed records only and deterministically; U-B is built
deterministically from a COMMITTED P fetch (here the SYNTHETIC fixture test-fixtures/p-fetch-SYNTHETIC), and refuses a
fetch whose receipt and SHA256SUMS disagree or that is not committed (binding 3 section 5b's builder condition).
The builder needs a clean checkout at HEAD, so each test builds from one shared clone of HEAD (refused under 10 GB)."""
import hashlib
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
WT = Path(subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip())
REL = HERE.relative_to(WT)
FETCH = str(REL / "test-fixtures" / "p-fetch-SYNTHETIC")
P_ROOT_REV3 = "/pscratch/sd/j/josephrb/eav139-b3-p3"     # typed here on purpose: the expected value, not the code's
# the real P rev 3 fetch (job 63052658, PASS in every family; binding 3 section 11), committed unread
REAL_FETCH = "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/fetch-20261212-p3"
SHARED = {}


def setUpModule():
    if shutil.disk_usage(tempfile.gettempdir()).free < 10 * 10**9:
        raise SystemExit("REFUSED: under 10 GB free for the clone")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="u1-make-config-")
    clone = Path(SHARED["td"].name) / "repo"
    subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
    head = subprocess.run(["git", "-C", str(WT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "-C", str(clone), "-c", "advice.detachedHead=false", "checkout", "-q", head], check=True)
    SHARED["clone"], SHARED["head"] = clone, head
    # P rev 2 (#1848): U-A ran (job 62732369) at its bound M; its committed configs are that M's builder output, so
    # they are re-derived there, not at HEAD (HEAD's patch tool sha moved). M is read from the submit receipt.
    ms = [ln for ln in (HERE / "receipts/submit-ua-20261206/code.txt").read_text().splitlines() if ln.startswith("M ")]
    if len(ms) != 1 or not re.fullmatch(r"M [0-9a-f]{40}", ms[0]):
        raise SystemExit(f"REFUSED: U-A's M line in receipts/submit-ua-20261206/code.txt is {ms!r}")
    ms = [ms[0][2:]]
    clone_ua = Path(SHARED["td"].name) / "repo-ua-m"
    subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone_ua)], check=True)
    subprocess.run(["git", "-C", str(clone_ua), "-c", "advice.detachedHead=false", "checkout", "-q", ms[0]], check=True)
    SHARED["clone_ua"], SHARED["ua_m"] = clone_ua, ms[0]


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


def build(*args, clone=None):
    clone = clone or SHARED["clone"]
    p = subprocess.run([sys.executable, "-I", "-B", str(clone / REL / "make_config_u1.py"), *args],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def tree(d):
    return {f.name: f.read_bytes() for f in sorted(Path(d).iterdir())}


class TestBuild(unittest.TestCase):
    def out(self, name):
        d = Path(SHARED["td"].name) / name
        self.assertFalse(d.exists())
        return str(d)

    def test_ua_is_deterministic_and_equals_the_committed_configs(self):
        a, b = self.out("ua1"), self.out("ua2")
        self.assertEqual(build("ua", str(SHARED["clone"]), a)[0], 0)
        self.assertEqual(build("ua", str(SHARED["clone"]), b)[0], 0)
        self.assertEqual(tree(a), tree(b))                       # deterministic at HEAD
        m = self.out("ua-at-m")
        rc, out = build("ua", str(SHARED["clone_ua"]), m, clone=SHARED["clone_ua"])
        self.assertEqual(rc, 0, out)
        self.assertEqual(len(tree(m)), 9, sorted(tree(m)))      # eight lane configs and protected-list.txt
        for n, data in tree(m).items():                          # the committed configs are U-A's M's output
            self.assertEqual((HERE / n).read_bytes(), data, f"{n} at U-A's M {SHARED['ua_m']}")
        # read downstream-r1: HEAD's builder against that baseline. Only code shas of deploy/ files whose bytes moved
        # between U-A's M and HEAD may differ (git computes that set independently); every other field is equal.
        head, ua_m, root = SHARED["head"], SHARED["ua_m"], "/pscratch/sd/j/josephrb/eav139-u1a"
        moved = set(subprocess.run(["git", "-C", str(WT), "diff", "--name-only", ua_m, head], capture_output=True,
                                   text=True, check=True).stdout.split())
        ta, tm = tree(a), tree(m)
        self.assertEqual(sorted(ta), sorted(tm))
        self.assertEqual(ta["protected-list.txt"], tm["protected-list.txt"])
        changed = set()
        for n in ta:
            if n == "protected-list.txt":
                continue
            ca, cm = json.loads(ta[n]), json.loads(tm[n])
            self.assertEqual({k: v for k, v in ca.items() if k != "code"}, {k: v for k, v in cm.items() if k != "code"}, n)
            self.assertEqual(sorted(ca["code"]), sorted(cm["code"]), n)
            for k in ca["code"]:
                if ca["code"][k] == cm["code"][k]:
                    continue
                self.assertTrue(k.startswith(root + "/deploy/"), f"{n}: a pinned-tree sha moved: {k}")
                rel = k[len(root + "/deploy/"):]
                self.assertIn(rel, moved, f"{n}: {rel} changed sha but not bytes")
                self.assertEqual(ca["code"][k], hashlib.sha256((SHARED["clone"] / rel).read_bytes()).hexdigest(), k)
                changed.add(rel)
        self.assertEqual(changed, {"nd-unfolding/eavail139_patch.py"}, "measured 2026-12-08: P rev 2's tool only")

    def test_ub_is_deterministic_from_the_committed_fetch(self):
        a, b = self.out("ub1"), self.out("ub2")
        rc, out = build("ub", str(SHARED["clone"]), FETCH, a)
        self.assertEqual(rc, 0, out)
        self.assertEqual(build("ub", str(SHARED["clone"]), FETCH, b)[0], 0)
        self.assertEqual(tree(a), tree(b))
        cfgs = [json.loads(v) for k, v in tree(a).items() if k.startswith("config-ub-")]
        self.assertEqual(len(cfgs), 8)
        reruns = [s for c in cfgs for s in c["steps"] if s["kind"] == "rerun"]
        self.assertEqual(sorted(s["name"] for s in reruns if s["name"].startswith("rerun-mp1s1_")),
                         sorted(f"rerun-mp1s1_{v}" for v in ["zero", "proton_m1", "proton_p1", "meson_m1", "meson_p1",
                                                              "em_m1", "em_p1", "other_m1", "other_p1", "xtalk_m1",
                                                              "xtalk_p1"]))
        lane0 = [s["name"] for s in cfgs[0]["steps"] if s["kind"] == "rerun"]
        self.assertEqual(lane0, ["rerun-check_PA", "rerun-check_PB", "rerun-check_PC", "rerun-check_ALL",
                                 "rerun-bkg_ALL", "rerun-unfold_ALL"])
        for c in cfgs:                                   # read u1-r1: every unfold reads a re-paired background
            for s in c["steps"]:
                if s["kind"] == "rerun" and s["tool"].endswith("/s5p_numerics.py"):
                    bkg = s["argv"][s["argv"].index("--bkg") + 1]
                    self.assertIn(f"/out/bkg_", bkg, s["name"])
                    self.assertEqual(s["argv"][s["argv"].index("--expect-bkg-sha256") + 1], "__SHA__")
        sums = {}
        for fam in ("mp1", "b5"):
            for line in (HERE / "test-fixtures/p-fetch-SYNTHETIC/out" / fam / "out/SHA256SUMS").read_text().splitlines():
                s, n = line.split("  ")
                sums[f"{P_ROOT_REV3}/{fam}/out/{n}"] = s
        seen = set()
        for c in cfgs:                                   # every P product is verified at the fetch's sha
            for s in c["steps"]:
                if s["kind"] == "verify" and s["path"].startswith("/pscratch/sd/j/josephrb/eav139-b3-p"):
                    self.assertTrue(s["path"].startswith(P_ROOT_REV3 + "/"), s["path"])     # never rev 1's root
                    self.assertEqual(s["sha256"], sums[s["path"]])
                    seen.add(s["path"])
        products = {f"{P_ROOT_REV3}/mp1/out/mp1_{v}_v2.npz" for v in ["zero", "proton_m1", "proton_p1", "meson_m1",
                    "meson_p1", "em_m1", "em_p1", "other_m1", "other_p1", "xtalk_m1", "xtalk_p1"]}
        products |= {f"{P_ROOT_REV3}/b5/out/b5_{x}_v2.npz" for x in ["PA", "PB", "PC", "ALL"]}
        self.assertLessEqual(products, seen, "every one of the 15 P products is verified (fails closed on 0)")
        n_read = 0
        for c in cfgs:                    # read downstream-r1: per lane, each P path a step reads is verified IN that lane
            verified = {s["path"] for s in c["steps"] if s["kind"] == "verify"}
            for s in c["steps"]:
                for x in s.get("argv", []):
                    if isinstance(x, str) and x.startswith(P_ROOT_REV3 + "/"):
                        self.assertIn(x, verified, f"{c.get('family')}: {s['name']} reads {x} unverified in its lane")
                        n_read += 1
        self.assertGreater(n_read, 0)
        # the receipts verified are the five the check steps read (5B's four and MP-1 zero's), measured 2026-12-08
        self.assertEqual(sorted(p for p in seen - products), sorted(f"{p}.eavail139.json" for p in products
                         if p.endswith("_zero_v2.npz") or "/b5/" in p))

    def test_the_committed_ub_configs_are_heads_build_from_the_real_p3_fetch(self):
        """U-B binds at HEAD: the committed config-ub-*.json and protected-list.txt are HEAD's builder output from the
        committed P rev 3 fetch, byte for byte"""
        d = self.out("ub-real")
        rc, out = build("ub", str(SHARED["clone"]), REAL_FETCH, d)
        self.assertEqual(rc, 0, out)
        t = tree(d)
        self.assertEqual(sorted(t), sorted(["protected-list.txt"] + [f"config-ub-lane{k}.json" for k in range(8)]))
        for n, data in t.items():
            self.assertEqual((HERE / n).read_bytes(), data, n)

    def test_the_ub_configs_pin_p3s_products_at_the_fetchs_own_sums(self):
        """every P product a U-B config verifies sits under eav139-b3-p3 with the sha its family's SHA256SUMS row
        gives (parsed here, not by the builder); nothing names p2, whose cv/mp1 are SUPERSEDED (binding 3 section 11)"""
        sums = {}
        for fam in ("mp1", "b5"):
            for line in (WT / REAL_FETCH / "out" / fam / "out" / "SHA256SUMS").read_text().splitlines():
                h, name = line.split("  ", 1)
                sums[f"{P_ROOT_REV3}/{fam}/out/{name}"] = h
        seen = set()
        for k in range(8):
            text = (HERE / f"config-ub-lane{k}.json").read_text()
            self.assertNotIn("eav139-b3-p2", text, k)
            for s in json.loads(text)["steps"]:
                if s["kind"] == "verify" and s["path"].startswith(P_ROOT_REV3 + "/"):
                    self.assertEqual(s["sha256"], sums.get(s["path"]), s["path"])
                    seen.add(s["path"])
        # the products U-B reads: MP-1's eleven patched variants and 5B's four periods, each with its receipt
        prods = {f"{P_ROOT_REV3}/mp1/out/mp1_{v}_v2.npz" for v in ("zero", "proton_m1", "proton_p1", "meson_m1",
                 "meson_p1", "em_m1", "em_p1", "other_m1", "other_p1", "xtalk_m1", "xtalk_p1")}
        prods |= {f"{P_ROOT_REV3}/b5/out/b5_{x}_v2.npz" for x in ("PA", "PB", "PC", "ALL")}
        self.assertTrue(prods <= seen, sorted(prods - seen))
        self.assertTrue(seen <= prods | {p + ".eavail139.json" for p in prods}, sorted(seen - prods))

    def test_p_rev2_ub_reads_binding_3s_own_root(self):
        """P rev 2 (#1848), P rev 3: U-B reads P's products where binding 3 writes them, eav139-b3-p3, by binding 3's
        constant"""
        sys.path.insert(0, str(HERE))
        sys.path.insert(0, str(HERE.parent / "binding3"))
        import make_config_b3 as mb3
        import make_config_u1 as mcu
        self.assertEqual(mb3.ROOT, P_ROOT_REV3)
        self.assertIs(mcu.P_ROOT, mb3.ROOT)

    def test_read_u1_r2_every_built_rerun_passes_the_drivers_own_binding_checks(self):
        """read u1-r2: a built step the driver would refuse at run time (U-B check_PA did) fails here first"""
        sys.path.insert(0, str(HERE))
        import eavail139_u1_job as u1
        a, b = self.out("ua-bind"), self.out("ub-bind")
        self.assertEqual(build("ua", str(SHARED["clone"]), a)[0], 0)
        self.assertEqual(build("ub", str(SHARED["clone"]), FETCH, b)[0], 0)
        n = 0
        for d in (a, b):
            for name, data in tree(d).items():
                if not name.startswith("config-"):
                    continue
                cfg = json.loads(data)
                for s in cfg["steps"]:
                    if s["kind"] == "rerun":
                        u1.check_binding(cfg, s, u1.parse_flags(s))
                        n += 1
        self.assertGreater(n, 40)

    def test_read_u1_r3_s1_steps_declare_exactly_the_pinned_loaders_files(self):
        """read u1-r3: each S1 (s5p_universe @d5617470) step declares exactly the files that loader opens: --bank/cv.npz
        (line 184) and, per non-CV universe of --universes, <wdir>/<tag>_{wt,wr,X,bkgw}.npy with wdir = --weights-dir
        or --bank (221) and X = denom_nd if that file exists else tdw (86); a bank universe must then declare
        <tag>_denom_nd.npy absent. No --prior (its ratio file would be one more read). input_dirs are exactly the
        directories of those files, and the config's reused_dirs exactly the steps' input_dirs."""
        a = self.out("ua-s1")
        self.assertEqual(build("ua", str(SHARED["clone"]), a)[0], 0)
        n = 0
        for name, data in tree(a).items():
            if not name.startswith("config-"):
                continue
            cfg = json.loads(data)
            dirs_all = set()
            for s in cfg["steps"]:
                if s["kind"] != "rerun" or not s["tool"].endswith("/s5p_universe.py"):
                    continue
                v = s["argv"]
                val = lambda k: v[v.index(k) + 1]
                self.assertNotIn("--prior", v)
                bank = val("--bank")
                wdir = val("--weights-dir") if "--weights-dir" in v else bank
                want, absent = {bank + "/cv.npz"}, set()
                for item in [u for u in val("--universes").split(",") if u]:
                    if item == "CV":
                        continue
                    tag = item.replace(":", "_")
                    x = "denom_nd" if wdir != bank else "tdw"
                    want |= {f"{wdir}/{tag}_{k}.npy" for k in ("wt", "wr", x, "bkgw")}
                    if wdir == bank:
                        absent.add(f"{bank}/{tag}_denom_nd.npy")
                self.assertEqual(set(s["input_files"]), want, s["name"])
                self.assertEqual(set(s["absent_files"]), absent, s["name"])
                self.assertEqual(set(s["input_dirs"]), {f.rsplit("/", 1)[0] for f in want}, s["name"])
                dirs_all |= set(s["input_dirs"])
                n += 1
            self.assertEqual(set(cfg.get("reused_dirs", [])),
                             {d for s in cfg["steps"] for d in s.get("input_dirs", [])}, name)
            self.assertTrue(dirs_all <= set(cfg.get("reused_dirs", [])), name)
        self.assertGreaterEqual(n, 8)

    def test_ub_refuses_a_receipt_that_disagrees_with_sha256sums(self):
        clone = SHARED["clone"]
        d = clone / FETCH / "out/mp1/out"
        rec = d / "mp1_zero_v2.npz.eavail139.json"
        orig = rec.read_text()
        r = json.loads(orig); r["out_sha256"] = "0" * 64
        rec.write_text(json.dumps(r, indent=1, sort_keys=True) + "\n")
        head = subprocess.run(["git", "-C", str(clone), "rev-parse", "HEAD"], capture_output=True, text=True,
                              check=True).stdout.strip()
        subprocess.run(["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "t"],
                       check=True)
        try:
            rc, out = build("ub", str(clone), FETCH, self.out("ub-bad"))
            self.assertNotEqual(rc, 0)
            self.assertIn("the receipt and SHA256SUMS disagree", out)
        finally:
            subprocess.run(["git", "-C", str(clone), "-c", "advice.detachedHead=false", "checkout", "-q", head],
                           check=True)

    def test_ub_refuses_an_uncommitted_fetch(self):
        clone = SHARED["clone"]
        alt = clone / REL / "test-fixtures" / "p-fetch-UNTRACKED"
        shutil.copytree(clone / FETCH, alt)
        subprocess.run(["git", "-C", str(clone), "update-index", "--refresh"], capture_output=True)
        try:
            rc, out = build("ub", str(clone), str(REL / "test-fixtures" / "p-fetch-UNTRACKED"), self.out("ub-untracked"))
            self.assertNotEqual(rc, 0)
            self.assertRegex(out, "is not a committed file|is dirty")
        finally:
            shutil.rmtree(alt)


if __name__ == "__main__":
    unittest.main(verbosity=2)
