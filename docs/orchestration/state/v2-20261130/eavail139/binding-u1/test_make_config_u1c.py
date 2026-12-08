#!/usr/bin/env python3
"""Tests for make_config_u1c.py (U-C, 2b; EAVAIL139-BINDING-U1.md section 9) and the filler's uc phase.

The builder needs a clean checkout at HEAD, so each test builds from one shared clone of HEAD (refused under 10 GB).
Expected values are computed here from the committed records independently of the builder: the historical task rows,
binding 1 run2's manifest, the S1 deploy's log and s1_assemble's universe table."""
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
S1 = "docs/orchestration/state/measurement-paper/5d-community-20261024/s1"
ROOT_C = "/pscratch/sd/j/josephrb/eav139-u1c"          # typed here on purpose: the expected value, not the code's
RUN2 = "/pscratch/sd/j/josephrb/eav139-b1-run2/out"
SHARED = {}


def setUpModule():
    if shutil.disk_usage(tempfile.gettempdir()).free < 10 * 10**9:
        raise SystemExit("REFUSED: under 10 GB free for the clone")
    SHARED["td"] = tempfile.TemporaryDirectory(prefix="u1c-make-config-")
    clone = Path(SHARED["td"].name) / "repo"
    subprocess.run(["git", "clone", "-q", "--shared", str(WT), str(clone)], check=True)
    head = subprocess.run(["git", "-C", str(WT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "-C", str(clone), "-c", "advice.detachedHead=false", "checkout", "-q", head], check=True)
    SHARED["clone"], SHARED["head"] = clone, head
    out = Path(SHARED["td"].name) / "built"
    rc, log = build(str(clone), str(out))
    # a refused HEAD build fails every test by name (setUp), never the module: a builder refusal is a finding
    SHARED["built"], SHARED["build_err"] = out, (None if rc == 0 else log)


def tearDownModule():
    if "td" in SHARED:
        SHARED["td"].cleanup()


def build(repo, out, clone=None):
    clone = clone or SHARED["clone"]
    p = subprocess.run([sys.executable, "-I", "-B", str(clone / REL / "make_config_u1c.py"), repo, out],
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def tree(d):
    return {f.name: f.read_bytes() for f in sorted(Path(d).iterdir())}


def cfgs():
    t = tree(SHARED["built"])
    return {n: json.loads(v) for n, v in t.items() if n.startswith("config-")}


def lane_of(name):
    return int(re.fullmatch(r"config-uc-lane(\d+)\.json", name).group(1))


def historical():
    out = {}
    for f in ("tasks-prod.tsv", "tasks-seed.tsv"):
        for line in (WT / S1 / f).read_text().splitlines():
            t = line.split("\t")
            if t[0].startswith(("s1_prod_", "s1_seed")):
                out[t[0]] = (t[1], t[2:])
    return out


B1 = "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203"
OLD_BANK = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware"


def recorded_pins():
    """{path: sha} for bank_v2 and bank_detector_v2 members, parsed here from the records (not via the builder):
    the original bank's sf1 manifest (bank_v2 holds byte copies), binding 1's A2 receipt for cv.npz, and A3's
    detector-dump.json"""
    out = {}
    for line in (WT / "docs/orchestration/state/2d-closeout/stageF/methods/sf1/manifest/inputs-sha256.txt"
                 ).read_text().splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  (\S+)", line)
        if m and m.group(2).startswith(OLD_BANK + "/"):
            out[f"{RUN2}/bank_v2/{m.group(2)[len(OLD_BANK) + 1:]}"] = m.group(1)
    a2 = json.loads((WT / B1 / "fetch-run2-20261203/out/A2.stdout.txt").read_text())
    out[f"{RUN2}/bank_v2/cv.npz"] = a2["cv_sha256"]
    dj = json.loads((WT / B1 / "fetch-run2-20261203/out/bank_detector_v2/detector-dump.json.txt").read_text())
    for name, sha in dj["files_sha256"].items():
        out[f"{RUN2}/bank_detector_v2/{name}"] = sha
    return out


def a1_sha():
    rows = [l.split("\t") for l in (WT / "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/"
                                    "fetch-run2-20261203/manifest.txt").read_text().splitlines()]
    hit = [r[2] for r in rows if len(r) == 3 and r[0] == "fetch-run2-20261203/out/of_inputs_5d_v2.npz"]
    assert len(hit) == 1
    return hit[0]


class TestBuild(unittest.TestCase):
    def setUp(self):
        if SHARED.get("build_err"):
            self.fail(f"the HEAD build refused: {SHARED['build_err'][-400:]}")

    def out(self, name):
        d = Path(SHARED["td"].name) / name
        self.assertFalse(d.exists())
        return str(d)

    def test_deterministic_and_equal_to_the_committed_configs(self):
        b = self.out("again")
        self.assertEqual(build(str(SHARED["clone"]), b)[0], 0)
        ta, tb = tree(SHARED["built"]), tree(b)
        self.assertEqual(ta, tb)
        self.assertEqual(len(ta), 25, sorted(ta))                      # 24 lane configs and protected-list.txt
        for n, data in ta.items():
            self.assertEqual((HERE / n).read_bytes(), data, n)
        committed = sorted(p.name for p in HERE.glob("config-uc-lane*.json"))
        self.assertEqual(committed, sorted(n for n in ta if n.startswith("config-")))

    def test_one_lane_per_historical_line_in_order(self):
        hist = historical()
        names = [f"s1_prod_{i}" for i in range(16)] + [f"s1_seed{s}_{h}" for s in (45, 48, 51, 54) for h in (0, 1)]
        self.assertEqual(sorted(hist), sorted(names))
        for n, c in cfgs().items():
            k = lane_of(n)
            self.assertEqual(c["ns"], f"{ROOT_C}/lane{k}")
            rr = [s for s in c["steps"] if s["kind"] == "rerun"]
            self.assertEqual([s["name"] for s in rr], ["rerun-bkg", f"rerun-{names[k]}"], n)

    def test_rows_change_only_inputs_pins_and_the_output_directory(self):
        hist, a1 = historical(), a1_sha()
        allowed = {"--npz", "--bkg", "--bank", "--weights-dir", "--flux-universe-file", "--expect-npz-sha256",
                   "--expect-bkg-sha256", "--out"}
        for n, c in cfgs().items():
            ns = c["ns"]
            s = [s for s in c["steps"] if s["kind"] == "rerun"][1]
            entry, h = hist[s["name"][len("rerun-"):]]
            a = s["argv"]
            self.assertTrue(s["tool"].endswith(f"/nd-unfolding/{entry}"), n)
            self.assertEqual(len(a), len(h), n)
            for i, (x, y) in enumerate(zip(h, a)):
                if x != y:
                    self.assertIn(h[i - 1], allowed, f"{n}: token {i} ({x!r} -> {y!r}) is not an input, pin or --out")
            val = lambda k: a[a.index(k) + 1]
            self.assertEqual(val("--npz"), f"{RUN2}/of_inputs_5d_v2.npz")
            self.assertEqual(val("--bkg"), f"{ns}/out/bkg/bkg_dump.npz")
            self.assertEqual(val("--expect-npz-sha256"), a1)
            self.assertEqual(val("--expect-bkg-sha256"), "__SHA__")
            self.assertEqual(val("--out"), f"{ns}/out/{s['name'][len('rerun-'):]}")
            if entry == "s5p_universe.py":
                self.assertEqual(val("--bank"), f"{RUN2}/bank_v2")
                self.assertEqual(val("--flux-universe-file"), f"{ns}/stage/flux_integral_universes_MEFHC.root")
                if "--weights-dir" in a:
                    self.assertEqual(val("--weights-dir"), f"{RUN2}/bank_detector_v2")

    def test_producers_run_at_the_s1_deploy_pin(self):
        log = (WT / S1 / "receipts-S1/logs/deploy.log").read_text().splitlines()
        head = log[1].split()[1]
        self.assertTrue(head.startswith("d5617470"))
        for job in ("s1prodA_60233152", "s1prodB_60233153", "s1seed_60233154"):
            first = (WT / S1 / f"receipts-S1/logs/{job}.out").read_text().splitlines()[0]
            self.assertIn(f"pin={head}", first)
        for n, c in cfgs().items():
            self.assertIn(f"{ROOT_C}/deploy-d5617470", c["hist_pins"])
            self.assertEqual(c["hist_pins"][f"{ROOT_C}/deploy-d5617470"], head)
            for s in c["steps"]:
                if s["kind"] != "rerun":
                    continue
                want = "fc8d1ee8" if s["name"] == "rerun-bkg" else "d5617470"
                self.assertTrue(s["tool"].startswith(f"{ROOT_C}/deploy-{want}/"), (n, s["tool"]))
                self.assertEqual(s["tool_cwd"], f"{ROOT_C}/deploy-{want}")

    def test_universes_with_the_pilot_are_s1s_175_and_the_seed_block_is_complete(self):
        sys.path.insert(0, str(WT / "nd-unfolding"))
        import s1_assemble as sa
        full = {f"{b}:{i}" for b, k in sa.EXPECT.items() for i in range(k)}
        self.assertEqual(len(full), 175)
        pilot = []
        for line in (WT / S1 / "tasks-pilot.tsv").read_text().splitlines():
            t = line.split("\t")
            if t[0].startswith("s1_pilot_"):
                u = t[t.index("--universes") + 1]
                if u != "CV":
                    pilot += u.split(",")
        uc, seeds = [], set()
        for n, c in cfgs().items():
            s = [s for s in c["steps"] if s["kind"] == "rerun"][1]
            if s["tool"].endswith("/s5p_universe.py"):
                us = s["argv"][s["argv"].index("--universes") + 1].split(",")
                uc += us
                self.assertEqual(s["outputs"], [f"{s['out_dir']}/S1_{u.replace(':', '_')}.npz" for u in us])
            else:
                for o in s["outputs"]:
                    m = re.fullmatch(r".*/S1seed(\d+)_b(\d+)_j(\d+)\.npz", o)
                    self.assertTrue(m, o)
                    self.assertEqual(int(m.group(3)), 100 + int(m.group(2)))
                    seeds.add((int(m.group(1)), int(m.group(2))))
        self.assertEqual(len(uc), 168)
        self.assertEqual(len(set(uc)), 168)
        self.assertFalse(set(uc) & set(pilot))
        self.assertEqual(set(uc) | set(pilot), full)
        self.assertEqual(seeds, {(s, b) for s in sa.SEEDS if s != 42 for b in sa.SEED_REPLICAS})

    def test_every_rerun_passes_the_drivers_own_binding_checks(self):
        sys.path.insert(0, str(HERE))
        import eavail139_u1_job as u1
        n = 0
        for c in cfgs().values():
            for s in c["steps"]:
                if s["kind"] == "rerun":
                    u1.check_binding(c, s, u1.parse_flags(s))
                    n += 1
        self.assertEqual(n, 48)

    def test_s1_steps_declare_exactly_the_pinned_loaders_files(self):
        """as test_make_config_u1's read u1-r3 test: s5p_universe @d5617470:86, 184, 221"""
        n = 0
        for name, cfg in cfgs().items():
            for s in cfg["steps"]:
                if s["kind"] != "rerun" or not s["tool"].endswith("/s5p_universe.py"):
                    continue
                v = s["argv"]
                val = lambda k: v[v.index(k) + 1]
                self.assertNotIn("--prior", v)
                bank = val("--bank")
                wdir = val("--weights-dir") if "--weights-dir" in v else bank
                want, absent = {bank + "/cv.npz"}, set()
                for item in val("--universes").split(","):
                    tag = item.replace(":", "_")
                    x = "denom_nd" if wdir != bank else "tdw"
                    want |= {f"{wdir}/{tag}_{k}.npy" for k in ("wt", "wr", x, "bkgw")}
                    if wdir == bank:
                        absent.add(f"{bank}/{tag}_denom_nd.npy")
                self.assertEqual(set(s["input_files"]), want, name)
                self.assertEqual(set(s["absent_files"]), absent, name)
                self.assertEqual(set(s["input_dirs"]), {f.rsplit("/", 1)[0] for f in want}, name)
                n += 1
            self.assertEqual(set(cfg["reused_dirs"]), {d for s in cfg["steps"] for d in s.get("input_dirs", [])}, name)
        self.assertEqual(n, 16)

    def test_every_input_is_verified_at_a_recorded_pin_in_its_lane(self):
        a1, rec = a1_sha(), recorded_pins()
        checked = 0
        for n, c in cfgs().items():
            ver = {s["path"]: s["sha256"] for s in c["steps"] if s["kind"] == "verify"}
            self.assertEqual(ver[f"{RUN2}/of_inputs_5d_v2.npz"], a1, n)
            for p, sha in ver.items():          # read uc-r1: each bank/detector pin is the RECORDED sha, not any hex
                if p.startswith((f"{RUN2}/bank_v2/", f"{RUN2}/bank_detector_v2/")):
                    self.assertEqual(sha, rec.get(p), f"{n}: {p}")
                    checked += 1
            fu = f"{c['ns']}/stage/flux_integral_universes_MEFHC.root"
            bkg = f"{c['ns']}/out/bkg/bkg_dump.npz"
            for s in c["steps"]:
                for p in s.get("inputs", []):
                    if p in (fu, bkg) or s["kind"] == "tool":
                        continue
                    self.assertRegex(ver.get(p, ""), r"^[0-9a-f]{64}$", f"{n}: {s['name']} reads {p} unverified")
            self.assertEqual(sorted(ver), c["reused_unprotected"], n)
        # 162 bank universes x wt/wr/tdw/bkgw + 6 detector x wt/wr/denom_nd/bkgw + cv.npz in each of 16 universe lanes
        self.assertEqual(checked, 162 * 4 + 6 * 4 + 16)

    def test_refuses_a_task_table_that_is_not_the_s1_deploys_copy(self):
        clone = SHARED["clone"]
        f = clone / S1 / "tasks-seed.tsv"
        f.write_text(f.read_text() + "# edited\n")
        subprocess.run(["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "t"],
                       check=True)
        try:
            rc, out = build(str(clone), self.out("bad-tasks"))
            self.assertNotEqual(rc, 0)
            self.assertIn("is not the S1 deploy's copy", out)
        finally:
            subprocess.run(["git", "-C", str(clone), "-c", "advice.detachedHead=false", "checkout", "-q",
                            SHARED["head"]], check=True)

    def test_refuses_a_job_log_that_does_not_name_the_s1_deploy(self):
        clone = SHARED["clone"]
        f = clone / S1 / "receipts-S1/logs/s1seed_60233154.out"
        lines = f.read_text().split("\n")
        lines[0] = lines[0].replace("pin=d5617470", "pin=00000000")
        f.write_text("\n".join(lines))
        subprocess.run(["git", "-C", str(clone), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-am", "t"],
                       check=True)
        try:
            rc, out = build(str(clone), self.out("bad-joblog"))
            self.assertNotEqual(rc, 0)
            self.assertIn("does not name the S1 deploy", out)
        finally:
            subprocess.run(["git", "-C", str(clone), "-c", "advice.detachedHead=false", "checkout", "-q",
                            SHARED["head"]], check=True)

    def test_refuses_a_dirty_checkout(self):
        clone = SHARED["clone"]
        f = clone / S1 / "tasks-prod.tsv"
        orig = f.read_bytes()
        f.write_bytes(orig + b"\n")
        try:
            rc, out = build(str(clone), self.out("dirty"))
            self.assertNotEqual(rc, 0)
        finally:
            f.write_bytes(orig)

    def fill_check(self):
        clone = SHARED["clone"]
        fill = [sys.executable, "-I", "-B", str(clone / REL / "fill_connect_u1.py"), "check", "uc", str(clone / REL)]
        p = subprocess.run(fill, capture_output=True, text=True)
        return p.returncode, p.stdout + p.stderr

    def test_fill_uc_matches_in_numeric_lane_order(self):
        clone = SHARED["clone"]
        for ph in ("uc", "ua"):
            p = subprocess.run([sys.executable, "-I", "-B", str(clone / REL / "fill_connect_u1.py"), "check", ph,
                                str(clone / REL)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
            self.assertIn("FILL-CHECK OK", p.stdout)
        text = (clone / REL / "eavail139_u1_connect_uc.sh").read_text()
        for line in ("ROOT=/pscratch/sd/j/josephrb/eav139-u1c", "NAME=eav139_u1c", "LIMIT=12:00:00", "LIMIT_S=43200",
                     "PAR=8"):
            self.assertIn("\n" + line + "\n", text)
        configs = re.search(r'\nCONFIGS="([^"]*)"\n', text).group(1).split()
        # read uc-r1 MAJOR 2: the supervisor launches in CONFIGS order; uc_schedule's makespan assumes lane order
        self.assertEqual(configs, [f"config-uc-lane{k}.json" for k in range(24)])

    def test_fill_refuses_an_extra_lane(self):
        extra = SHARED["clone"] / REL / "config-uc-lane24.json"
        shutil.copy(SHARED["clone"] / REL / "config-uc-lane0.json", extra)
        try:
            rc, out = self.fill_check()
            self.assertNotEqual(rc, 0)
            self.assertIn("not exactly lanes 0-23", out)
        finally:
            extra.unlink()

    def test_fill_refuses_an_omitted_lane(self):
        f = SHARED["clone"] / REL / "config-uc-lane7.json"
        aside = f.with_name("lane7.aside")
        f.rename(aside)
        try:
            rc, out = self.fill_check()
            self.assertNotEqual(rc, 0)
            self.assertIn("not exactly lanes 0-23", out)
        finally:
            aside.rename(f)

    def test_fill_refuses_a_substituted_lane(self):
        f, g = SHARED["clone"] / REL / "config-uc-lane5.json", SHARED["clone"] / REL / "config-uc-lane6.json"
        orig = f.read_bytes()
        f.write_bytes(g.read_bytes())
        try:
            rc, out = self.fill_check()
            self.assertNotEqual(rc, 0)
            self.assertIn("names family 'lane6'", out)
        finally:
            f.write_bytes(orig)

    def test_fill_wave_bound_refuses_more_lanes_than_par_x_waves(self):
        f = SHARED["clone"] / REL / "fill_connect_u1.py"
        orig = f.read_text()
        anchor = '"WAVES": "3", "LANES": "24"}'
        self.assertEqual(orig.count(anchor), 1)
        f.write_text(orig.replace(anchor, '"WAVES": "3", "LANES": "25"}'))
        try:
            rc, out = self.fill_check()
            self.assertNotEqual(rc, 0)
            self.assertIn("25 lanes but PAR 8 x WAVES 3", out)
        finally:
            f.write_text(orig)

    def test_schedule_fits_the_limit_with_headroom(self):
        p = subprocess.run([sys.executable, "-I", "-B", str(SHARED["clone"] / REL / "uc_schedule.py"),
                            str(SHARED["clone"] / REL)], capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stdout + p.stderr)
        m = re.search(r"^MAKESPAN (\d+) s; x1.15 = (\d+) s; LIMIT_S 43200: OK$", p.stdout, re.M)
        self.assertIsNotNone(m, p.stdout)
        self.assertLessEqual(int(m.group(2)), 43200)
        self.assertEqual(len(re.findall(r"^config-uc-lane\d+\.json start ", p.stdout, re.M)), 24)
        # the U-A maxima (universe 1059.8 s, unfold 914.1 s, B5 51.6 s, other 12.9 s) in lane order give 32650 s
        self.assertEqual(int(m.group(1)), 32650)

    def test_schedule_refuses_a_limit_without_headroom(self):
        f = SHARED["clone"] / REL / "eavail139_u1_connect_uc.sh"
        orig = f.read_text()
        self.assertEqual(orig.count("\nLIMIT_S=43200\n"), 1)
        f.write_text(orig.replace("\nLIMIT_S=43200\n", "\nLIMIT_S=36000\n"))   # above 32650, below 32650 x 1.15
        try:
            p = subprocess.run([sys.executable, "-I", "-B", str(SHARED["clone"] / REL / "uc_schedule.py"),
                                str(SHARED["clone"] / REL)], capture_output=True, text=True)
            self.assertEqual(p.returncode, 1, p.stdout + p.stderr)
            self.assertIn("LIMIT_S 36000: OVER", p.stdout)
        finally:
            f.write_text(orig)


if __name__ == "__main__":
    unittest.main(verbosity=2)
