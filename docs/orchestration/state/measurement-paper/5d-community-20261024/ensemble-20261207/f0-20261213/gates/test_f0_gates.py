#!/usr/bin/env python3
"""Tests for the F0 rows 1-4 gates package (eav139, 2026-12-13).  python3 -I test_f0_gates.py

They read the committed sources through git at HEAD (the generator) and build fixture roots in a private temp dir
(credit, census, postfetch, job). Nothing touches NERSC. numpy is used only to WRITE fixture npz files; the gates
read them without it."""
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
import zipfile
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import f0_gates as g  # noqa: E402
import make_f0_tables as mk  # noqa: E402

REPO = os.environ.get("F0_REPO") or subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], check=True,
                                                   stdout=subprocess.PIPE).stdout.decode().strip()   # a mutant copy sets it
HEAD = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], check=True, stdout=subprocess.PIPE).stdout.decode().strip()
TABLE = os.path.join(HERE, "tables", "f0-members.json")
RECEIPT = os.path.join(HERE, "tables", "delete-receipt-1123db85.tsv")
PROT = g.load_prot()
TICK = 0.05   # s: ext4 stamps times from a coarse clock (a few ms); a rewrite inside one tick keeps every lstat field.
              # Lustre's tick is 1 s. The census cannot see a same-size rewrite within one tick (README, Census).
_REAL_SHOW, _SHOW_CACHE = mk.show, {}


def SHOW(repo, commit, path):
    """mk.show, cached for this process: the generator tests rebuild from the same commit many times."""
    k = (repo, commit, path)
    if k not in _SHOW_CACHE:
        _SHOW_CACHE[k] = _REAL_SHOW(repo, commit, path)
    return _SHOW_CACHE[k]


mk.show = SHOW


def sha(b):
    return hashlib.sha256(b).hexdigest()


def table_sha():
    with open(TABLE, "rb") as fh:
        return sha(fh.read())


def fetch_text(pool, members, walls, jid="5001", state="COMPLETED", rcs=None, pack_rc=0, fetch_rc=0, error=False,
               pw="eav139-f0-packsmoke-20261217T070000Z", start_members=None, bound_members=None, bound=None):
    """fetch_f0.sh's output for a packed-smoke PW (its section form: header, exactly `bytes` bytes, a newline). The bound
    line is fetch_f0.sh:129's form, copied from the real packsmoke fetch (packsmoke-run-20261218/fetch-20261218T160255Z
    s.out:5); BOUND replaces the whole line."""
    t0 = datetime.datetime(2026, 12, 17, 7, 0, 0)
    name = f"eav139_f0k_{pool}"

    def sec(rel, body):
        return f"== FILE {rel} sha256={'0' * 64} bytes={len(body.encode())}\n{body}\n"
    out = [f"host=login01 start=2026-12-17T08:00:00Z PW=/pscratch/sd/j/josephrb/{pw}\n",
           f"== FILE jobids.txt sha256={'1' * 64} lines=1\n{jid} {name}\n\n",
           (bound if bound is not None else f"job {jid} {name} bound to this PW (members "
            + " ".join(f"{pool}:{m}" for m in (bound_members if bound_members is not None else members)) + ")") + "\n",
           f"== sacct {jid}\nJobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES\n"
           f"{jid}|{name}|{state}|0:0|x|y|1|nid1||cpu=1\n"]
    sm = " ".join(start_members if start_members is not None else members)
    out.append(sec(f"logs/{name}_{jid}.out", f"host=nid1 node=nid1 job={jid} members={sm} pool={pool} "
                                            f"start={t0:%Y-%m-%dT%H:%M:%SZ}\nmember lines\npack rc={pack_rc} end=x\n"))
    for m in members:
        end = t0 + datetime.timedelta(seconds=walls[m])
        out.append(sec(f"status/member-{pool}-{m}.rc", f"rc={(rcs or {}).get(m, 0)} end={end:%Y-%m-%dT%H:%M:%SZ}\n"))
    if error:
        out.append("FETCH-ERROR job 9 x is not bound to this PW\n")
    out.append(f"end=2026-12-17T08:01:00Z rc={fetch_rc}\n")
    return "".join(out).encode()


def tmpdir(prefix):
    base = os.environ.get("TMPDIR") or None
    return os.path.realpath(tempfile.mkdtemp(prefix=prefix, dir=base))


def patched_show(path_key, transform):
    """mk.show with the bytes of SRC[path_key] replaced by transform(bytes); the pins are relaxed for that key."""
    target = mk.SRC[path_key]

    def fake(repo, commit, path):
        raw = SHOW(repo, commit, path)
        return transform(raw) if path == target else raw
    return fake


def build_with(path_key, transform, unpin=True):
    pins = dict(mk.PINS)
    if unpin and path_key in pins:
        pins.pop(path_key)
    with mock.patch.object(mk, "show", patched_show(path_key, transform)), mock.patch.object(mk, "PINS", pins):
        return mk.build(REPO, HEAD)


class Generator(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = mk.build(REPO, HEAD)
        cls.doc = json.loads(cls.files["f0-members.json"])

    def test_committed_tables_regenerate_byte_identical(self):
        for name, text in self.files.items():
            with open(os.path.join(HERE, "tables", name), "rb") as fh:
                self.assertEqual(fh.read(), text.encode("utf-8"), name)

    def test_check_compares_bytes(self):
        out = tmpdir("f0gk-")
        try:
            with mock.patch.object(mk, "build", lambda repo, commit: self.files):
                self.assertEqual(mk.main(["--repo", REPO, "--commit", HEAD, "--out", out]), 0)
                self.assertEqual(mk.main(["--repo", REPO, "--commit", HEAD, "--out", out, "--check"]), 0)
                p = os.path.join(out, "f0-reads.tsv")
                with open(p, "rb") as fh:
                    raw = fh.read()
                with open(p, "wb") as fh:
                    fh.write(raw.replace(b"\n", b"\r\n"))
                self.assertEqual(mk.main(["--repo", REPO, "--commit", HEAD, "--out", out, "--check"]), 1)
        finally:
            shutil.rmtree(out, ignore_errors=True)

    def test_dot_paths_refused_by_the_generator(self):
        self.assertEqual(mk.odd_paths(["--hypothesis", "{OUT}/../../cov2d-run-20261104/x.json"]),
                         ["{OUT}/../../cov2d-run-20261104/x.json"])
        self.assertEqual(mk.odd_paths(["--x=/pscratch/sd/j/josephrb/a/./b", "a,/p/q/../r"]),
                         ["/p/q/../r", "/pscratch/sd/j/josephrb/a/./b"])
        self.assertEqual(mk.odd_paths(["--out", "{OUT}/f.npz", "/pscratch/sd/j/josephrb/a/b", "{OUT}"]), [])
        self.assertEqual(mk.odd_paths(["--h", "{OUT}-hypothesis.json", "a{OUT}/x", "{OUT}//x"]),
                         ["a{OUT}/x", "{OUT}-hypothesis.json", "{OUT}//x"])

    def test_opened_reads_carry_the_inplace_digest(self):
        n = 0
        for m in self.doc["members"]:
            for r in m["reads"]:
                if r["kind"] == "indirect":
                    self.assertEqual("sha256" in r, r["opened"], r)
                    n += r["opened"]
        self.assertEqual(n, 64)

    def test_counts_names_and_fence(self):
        ms = self.doc["members"]
        self.assertEqual(len(ms), 222)
        self.assertEqual({c: sum(m["class"] == c for m in ms) for c in g.CLASSES},
                         {"f0r1": 120, "f0r2": 20, "f0r3": 2, "f0r4": 80})
        self.assertEqual(len({m["name"] for m in ms}), 222)
        for m in ms:
            self.assertEqual(mk.fence(m["argv"], PROT), [], m["name"])
            self.assertIn("{OUT}", " ".join(m["argv"]))
            k = m["argv"].index("--pseudo-seeds") if "--pseudo-seeds" in m["argv"] else None
            if k is not None:
                a, b = m["argv"][k + 1].split(":")
                self.assertEqual(a, b, m["name"])
                self.assertTrue(m["product"].endswith(f"_s{a}.npz"), m["name"])

    def test_generator_fence_catches_every_plant_form(self):
        for form in PLANTS + ("{parent}",):
            tok = form.format(p=PROT[0], parent=os.path.dirname(PROT[0]))
            self.assertTrue(mk.fence(["--x", tok], PROT), form)
        self.assertEqual(mk.fence(["--x", "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213/bank"], PROT), [])

    def test_opened_indirect_reads_are_the_four_rho(self):
        op = {(r["field"], r["path"]) for m in self.doc["members"] for r in m["reads"]
              if r["kind"] == "indirect" and r["opened"]}
        self.assertEqual({f for f, _ in op}, {"rho_npz.path"})
        self.assertEqual(len({p for _, p in op}), 4)
        lab = {r["field"] for m in self.doc["members"] for r in m["reads"] if r["kind"] == "indirect" and not r["opened"]}
        self.assertIn("control.s5n_ratio.path", lab)

    def test_every_member_passes_the_gate(self):
        t = g.load_table(TABLE, table_sha())
        for m in t["members"]:
            g.check_member(t, m["name"], m["class"], PROT)

    def test_threads_32_on_every_member(self):
        for m in self.doc["members"]:
            a = m["argv"]
            self.assertEqual(a.count("--threads"), 1, m["name"])
            self.assertEqual(a[a.index("--threads") + 1], "32", m["name"])

    def test_row4_threads_not_32_refused(self):
        def tr(raw):
            return raw.replace(b"--threads\t32", b"--threads\t16", 1)
        with self.assertRaisesRegex(mk.Refused, "--threads is not 32"):
            build_with("s3r_f4b", tr)

    def test_row1_line_with_threads_refused(self):
        def tr(raw):
            return raw.replace(b"--bkg-mode\tnegweight-refined", b"--threads\t8\t--bkg-mode\tnegweight-refined", 1)
        with self.assertRaisesRegex(mk.Refused, "sets --threads"):
            build_with("cand_assess", tr)

    def test_nuwro_precedence_s3v(self):
        nu = [m for m in self.doc["members"] if m["name"] in {f"f4_nuwro_cv_half_s{s}" for s in range(970000, 970004)}]
        self.assertEqual(len(nu), 4)
        for m in nu:
            self.assertEqual(m["source"]["table"], mk.SRC["s3v_f4"])
            self.assertEqual(m["source"]["also"], [mk.SRC["s3r_f4b"] + ":6"])
            self.assertEqual(m["source"]["options_differ"], ["--detector-dir"])
            self.assertNotIn("--detector-dir", m["argv"])
        others = [m for m in self.doc["members"] if m["source"]["also"]]
        self.assertEqual(sorted(m["name"] for m in others), sorted(m["name"] for m in nu))

    def test_precedence_only_for_the_four_named_seeds(self):
        with mock.patch.object(mk, "PRECEDENCE_NAMES", mk.PRECEDENCE_NAMES - {"f4_nuwro_cv_half_s970003.npz"}):
            with self.assertRaisesRegex(mk.Refused, "precedence rule covers only"):
                mk.build(REPO, HEAD)

    def test_relative_opened_path_refused(self):
        real = mk.show
        rho = b"/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-genie_cv-F.npz"

        def fake(repo, commit, path):
            raw = real(repo, commit, path)
            return raw.replace(rho, b"../../../cov2d-run-20261104/x.npz") if path.endswith("null-genie_cv-F.json") else raw
        self.assertIn(rho, real(REPO, HEAD, "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"))
        with mock.patch.object(mk, "show", fake):
            with self.assertRaisesRegex(mk.Refused, "not an absolute normal path"):
                mk.build(REPO, HEAD)

    def test_non_normal_label_in_a_json_read_refused(self):
        real = mk.show
        lab = b"/pscratch/sd/j/josephrb/s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"

        def fake(repo, commit, path):
            raw = real(repo, commit, path)
            return raw.replace(lab, b"/pscratch/sd/j/josephrb/s5p-20260926/./gen5d/mnvtune_v1_xsec5d.npz") \
                if path.endswith("null-genie_cv-F.json") else raw
        self.assertIn(lab, real(REPO, HEAD, "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"))
        with mock.patch.object(mk, "show", fake):
            with self.assertRaisesRegex(mk.Refused, "non-normal path"):
                mk.build(REPO, HEAD)

    def test_generator_refuses_an_odd_value_in_the_argv(self):
        real = mk.map_reads

        def plant(pairs, ctx, where):
            out, reads = real(pairs, ctx, where)
            return out + [("--hypothesis", "{OUT}/../x.json")], reads
        with mock.patch.object(mk, "map_reads", plant):
            with self.assertRaisesRegex(mk.Refused, r"\. or \.\. components"):
                mk.build(REPO, HEAD)

    def test_precedence_only_for_nuwro_detector_dir(self):
        def tr(raw):                                                   # s3v gets a GENIE line that differs in --iters
            line = SHOW(REPO, HEAD, mk.SRC["s3r_f4b"]).decode().splitlines()[1]
            return raw.rstrip(b"\n") + b"\n" + line.replace("--iters\t5", "--iters\t6").encode() + b"\n"
        line = SHOW(REPO, HEAD, mk.SRC["s3r_f4b"]).decode().splitlines()[1]
        self.assertIn("genie", line)
        self.assertIn("--iters\t5", line)
        with self.assertRaisesRegex(mk.Refused, "precedence rule covers only"):
            build_with("s3v_f4", tr)

    def test_two_lines_outside_row4_refused(self):
        def tr(raw):                                                   # line 3 (800005:800009) now also holds 800000-4
            return raw.replace(b"800005:800009", b"800000:800009", 1)
        with self.assertRaisesRegex(mk.Refused, "no rule picks one"):
            build_with("cand_assess", tr)

    def test_row2_ratio_from_committed_copy(self):
        r2 = [m for m in self.doc["members"] if m["class"] == "f0r2"]
        for m in r2:
            self.assertIn(mk.FLUXFIX_REPO, m["argv"])
            self.assertNotIn(mk.FLUXFIX_PSCRATCH, m["argv"])
            self.assertIn({"path": mk.FLUXFIX_REPO, "kind": "repo", "original": mk.FLUXFIX_PSCRATCH,
                           "sha256": mk.FLUXFIX_SHA}, m["reads"])

    def test_row2_ratio_pin_refused(self):
        with mock.patch.object(mk, "FLUXFIX_SHA", "0" * 64):
            with self.assertRaisesRegex(mk.Refused, "is not 00000000"):
                mk.build(REPO, HEAD)

    def test_unlisted_absolute_read_refused(self):
        def tr(raw):
            return raw.replace(b"/pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz",
                               b"/pscratch/sd/j/josephrb/elsewhere/bkg_dump.npz", 1)
        with self.assertRaisesRegex(mk.Refused, "neither staged nor in place"):
            build_with("cand_assess", tr)

    def test_protected_path_in_a_json_read_refused(self):
        real = mk.show

        def fake(repo, commit, path):
            raw = real(repo, commit, path)
            if path.endswith("null-genie_cv-F.json"):
                d = json.loads(raw)
                d["extra"] = {"path": PROT[0]}
                return json.dumps(d).encode()
            return raw
        with mock.patch.object(mk, "show", fake):
            with self.assertRaisesRegex(mk.Refused, "names protected"):
                mk.build(REPO, HEAD)

    def test_pinned_source_change_refused(self):
        with self.assertRaisesRegex(mk.Refused, "re-scope"):
            build_with("read_set", lambda raw: raw + b"\n", unpin=False)

    def test_staged_reads_under_root_and_protected_originals_mapped(self):
        for m in self.doc["members"]:
            for r in m["reads"]:
                if r["kind"] in ("staged", "staged-dir"):
                    self.assertTrue(r["path"].startswith(mk.ROOT + "/"), r)
                    self.assertTrue(any(mk.under(r["original"], q) for q in PROT), r)
        kinds = {r["path"]: r["kind"] for m in self.doc["members"] for r in m["reads"]}
        self.assertEqual(kinds[mk.ROOT + "/bank"], "staged-dir")
        self.assertEqual(kinds[mk.ROOT + "/inputs/of_inputs_5d.npz"], "staged")

    def test_row3_argv_is_sbatch_pvl_command(self):
        m = [m for m in self.doc["members"] if m["name"] == "L-5D-PV_e_closure_tune_v1"][0]
        w = m["argv"][m["argv"].index("--") + 1:]
        self.assertEqual(w[:6], ["--rung", "L-5D-PV", "--arm", "e", "--features", "all"])
        self.assertEqual(w[w.index("--expect-ratio-sha256") + 1],
                         "13bb1eae4ce0db4023bb29a5b98ca8b7e1e22288a1547f6a31a735fa1445435b")
        self.assertIn("--closure", w)
        self.assertEqual(w[-2:], ["--out", "{OUT}/L-5D-PV_e_closure_tune_v1.npz"])


PLANTS = ("{p}", "--x={p}", "a,{p}/sub", "d1=eavail_shape:1.0:{p}", "'{p}'", " {p}")


def parent_plant():
    return os.path.dirname(PROT[0])


class Gates(unittest.TestCase):
    def setUp(self):
        self.t = g.load_table(TABLE, table_sha())

    def mutated(self, name, fn):
        t = json.loads(json.dumps(self.t))
        m = g.member(t, name)
        fn(m)
        return t, m

    def test_class_gate(self):
        with self.assertRaisesRegex(g.Refused, "is not one of"):
            g.check_member(self.t, "f4_genie_cv_half_s970000", "f0r5", PROT)
        with self.assertRaisesRegex(g.Refused, "is class f0r4, not f0r1"):
            g.check_member(self.t, "f4_genie_cv_half_s970000", "f0r1", PROT)
        with self.assertRaisesRegex(g.Refused, "0 members named"):
            g.check_member(self.t, "nobody", "f0r1", PROT)

    def test_read_back_plants_refused(self):
        for q in (PROT[0], [p for p in PROT if "bank_sweep_5d_bkgaware" in p][0]):
            for form in PLANTS:
                t, m = self.mutated("f4_genie_cv_half_s970000",
                                    lambda m: m["argv"].extend(["--extra", form.format(p=q)]))
                with self.assertRaisesRegex(g.Refused, "read-back fence", msg=form):
                    g.check_member(t, m["name"], m["class"], PROT)

    def test_parent_of_a_protected_path_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000", lambda m: m["argv"].extend(["--extra", parent_plant()]))
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_original_bank_in_place_of_staged_refused(self):
        def fn(m):
            k = m["argv"].index("--bank")
            m["argv"][k + 1] = mk.BANKDIR
        t, m = self.mutated("f4_genie_cv_half_s970000", fn)
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_unrecorded_absolute_path_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000",
                            lambda m: m["argv"].extend(["--extra", "/pscratch/sd/j/josephrb/other/x.npz"]))
        with self.assertRaisesRegex(g.Refused, "does not record"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_protected_read_record_refused(self):
        t, m = self.mutated("f4_genie_cv_half_s970000",
                            lambda m: m["reads"].append({"path": PROT[1], "kind": "indirect", "via": "x"}))
        with self.assertRaisesRegex(g.Refused, "read-back fence"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_wrapper_head_bound(self):
        for fn in (lambda m: m["argv"].__setitem__(2, "139"),
                   lambda m: m["argv"].__setitem__(8, "/pscratch/sd/j/josephrb/eav139-f0-stage-20261213/f0b/x.npz"),
                   lambda m: m["argv"].__setitem__(6, "universes")):
            t, m = self.mutated("f4_genie_cv_half_s970000", fn)
            with self.assertRaisesRegex(g.Refused, "reproduction head"):
                g.check_member(t, m["name"], m["class"], PROT)

    def test_reference_outside_f0b_refused(self):
        def fn(m):
            m["reference"]["staged"] = g.ROOT + "/inputs/x.npz"
        t, m = self.mutated("f4_genie_cv_half_s970000", fn)
        with self.assertRaisesRegex(g.Refused, "under ROOT/f0b"):
            g.check_member(t, m["name"], m["class"], PROT)

    def test_dot_components_refused_by_the_member_gate(self):
        for fn in (lambda m: m["argv"].__setitem__(m["argv"].index("--out") + 1,
                                                  "{OUT}/../../cov2d-run-20261104/x.json"),
                   lambda m: m["reference"].__setitem__("staged", g.ROOT + "/f0b/../../cov2d-run-20261104/x.npz"),
                   lambda m: m["reads"].append({"path": g.ROOT + "/inputs/./of.npz", "kind": "inplace"}),
                   lambda m: m["argv"].extend(["--hypothesis", "{OUT}-hypothesis.json"])):
            t, m = self.mutated("f4_genie_cv_half_s970000", fn)
            with self.assertRaisesRegex(g.Refused, r"\. or \.\.|normal path"):
                g.check_member(t, m["name"], m["class"], PROT)

    def test_concrete_fence(self):
        m = g.member(self.t, "f4_genie_cv_half_s970000")
        self.assertGreater(g.concrete_fence(g.concrete_argv(m, "/pw/out", "/pw/prod"), PROT), 3)
        with self.assertRaisesRegex(g.Refused, r"\. or \.\."):
            g.concrete_fence(["--hypothesis", "/pw/out/../../x.json"], PROT)
        with self.assertRaisesRegex(g.Refused, "protected"):
            g.concrete_fence(["--hypothesis", PROT[0] + "/x.json"], PROT)

    def test_concrete_argv(self):
        m = g.member(self.t, "f4_genie_cv_half_s970000")
        a = g.concrete_argv(m, "/pw/out", "/pw/prod")
        self.assertIn("/pw/out", a)
        self.assertIn("/pw/prod", a)
        self.assertFalse(any("{" in x for x in a))
        with self.assertRaises(g.Refused):
            g.concrete_argv(m, "relative", "/pw/prod")

    def test_table_pin_refused(self):
        with self.assertRaisesRegex(g.Refused, "is not 00000000"):
            g.load_table(TABLE, "0" * 64)


class Sbatch(unittest.TestCase):
    OK = ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "00:15:00", "job.sh", "-C", "x"]

    def test_ok_forms(self):
        self.assertEqual(g.sbatch_ok(self.OK), "gpu")
        self.assertEqual(g.sbatch_ok(["sbatch", "--account=m3246_g", "--constraint=gpu", "--qos=debug",
                                      "--time=0:15:00", "j.sh"]), "gpu")
        self.assertEqual(g.sbatch_ok(["sbatch", "-Am3246_g", "-Cgpu", "-qdebug", "-t1", "j.sh"]), "gpu")

    def test_refusals(self):
        bad = {
            "no -C": ["sbatch", "-A", "m3246_g", "-q", "debug", "-t", "1", "j.sh"],
            "two -C": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-C", "gpu", "-q", "debug", "-t", "1", "j.sh"],
            "gpu with cpu account": ["sbatch", "-A", "m3246", "-C", "gpu", "-q", "debug", "-t", "1", "j.sh"],
            "cpu with gpu account": ["sbatch", "-A", "m3246_g", "-C", "cpu", "-q", "debug", "-t", "1", "j.sh"],
            "other constraint": ["sbatch", "-A", "m3246_g", "-C", "knl", "-q", "debug", "-t", "1", "j.sh"],
            "compound": ["sbatch", "-A", "m3246_g", "-C", "gpu&hbm80g", "-q", "debug", "-t", "1", "j.sh"],
            "no qos": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-t", "1", "j.sh"],
            "no time": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "j.sh"],
            "variable": ["sbatch", "-A", "m3246_g", "-C", "$POOL", "-q", "debug", "-t", "1", "j.sh"],
            "after the script": ["sbatch", "-A", "m3246_g", "-q", "debug", "-t", "1", "j.sh", "-C", "gpu"],
            "no account": ["sbatch", "-C", "gpu", "-q", "debug", "-t", "1", "j.sh"],
            "-N value hides a second -C": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "1", "-N", "1",
                                           "-C", "gpu", "job.sh"],
            "unknown option": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "1", "--wrap=x", "j.sh"],
            "unknown flag swallows": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "1", "-x", "j.sh"],
            "no script": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "1"],
            "value is an option": ["sbatch", "-A", "-C", "gpu", "-q", "debug", "-t", "1", "j.sh"],
            "cpu node (DIR-RULING-F0-CPU-LEG-POOL-1217)": ["sbatch", "-A", "m3246", "-C", "cpu", "-q", "debug", "-t", "1",
                                                           "j.sh"],
            "gpus value": ["sbatch", "-A", "m3246_g", "-C", "gpu", "-q", "debug", "-t", "1", "--gpus-per-node=8", "j"],
        }
        for why, a in bad.items():
            with self.assertRaises(g.Refused, msg=why):
                g.sbatch_ok(a)

    def test_scan(self):
        good = 'x=1\n# sbatch -A nothing here\nid=$(sbatch --parsable -A m3246_g -C gpu -q debug -t 0:15:00 -o "$PW/l" j.sh "$PW")\n'
        self.assertEqual(g.scan(good, "good"), 1)
        self.assertEqual(g.scan('sbatch -A m3246_g -C gpu -q debug -t 1 -o "$PW/l" "$PW/job.sh" $PW x\n', "q"), 1)
        self.assertEqual(g.scan("sbatch -A m3246_g -C gpu \\\n  -q debug -t 1 j.sh\n", "continued"), 1)
        for text in ('sbatch "${SB[@]}" -q debug -t 1 j.sh\n',
                     "sbatch -A m3246_g -q debug -t 1 j.sh\n",
                     "sbatch -A m3246_g -C 'gpu' -q debug -t 1 j.sh\n",
                     'sbatch -A m3246_g -C gpu -q debug -t 1 j.sh\nsbatch -A m3246_g -q debug -t 1 j.sh\n',
                     '"sbatch" job.sh\n',
                     "\\sbatch job.sh\n",
                     'echo " #"; sbatch job.sh\n',
                     "x=1 # then sbatch job.sh\n",
                     "sba\\\ntch job.sh\n",
                     "s''batch job.sh\n",
                     'sb""atch job.sh\n',
                     "$'sbatch' job.sh\n",
                     "eval sbatch -A m3246_g -C gpu -q debug -t 1 j.sh\n",
                     'sbatch -A m3246_g -C gpu -q debug -t 1 "${SB[@]}" job.sh\n',
                     "sbatch -A m3246_g -C gpu -q debug -t 1 $OPTS job.sh\n",
                     'sbatch -A m3246_g -C gpu -q debug -t 1 "$@"\n'):
            with self.assertRaises(g.Refused, msg=text):
                g.scan(text, "bad")

    def test_package_shell_files_carry_explicit_C(self):
        n = {}
        for f in sorted(os.listdir(HERE)):
            if f.endswith(".sh"):
                with open(os.path.join(HERE, f), encoding="utf-8") as fh:
                    n[f] = g.scan(fh.read(), f)
        self.assertEqual(n, {"sbatch_f0_member.sh": 0, "sbatch_f0_pack.sh": 0})   # the jobs submit nothing
        two = "sbatch -A m3246_g -C gpu -q debug -t 1 j.sh\nid=$(sbatch -A m3246_g -C gpu -q debug -t 1 j.sh)\n"
        self.assertEqual(g.scan(two, "control"), 2)              # the same scan counts real calls

    def test_smoke_pair(self):
        s = g.smoke_lines(g.load_table(TABLE, table_sha()))
        self.assertEqual(s["member"], "f4_genie_cv_half_s970000")
        self.assertEqual(sorted(s["lines"]), ["cpu", "gpu"])
        for pool, a in s["lines"].items():                      # the cpu leg is the CPU-code leg, on a GPU node
            self.assertEqual(g.sbatch_ok(a), "gpu")
            self.assertEqual((a[a.index("-A") + 1], a[a.index("-C") + 1]), ("m3246_g", "gpu"))
            self.assertIn("--gpus-per-node=4", a[:a.index("-J")])
            self.assertEqual(a[a.index("-J") + 1], f"eav139_f0s_{pool}")
            self.assertEqual(a[-2:], ["f4_genie_cv_half_s970000", pool])
            self.assertEqual(a[a.index("-t") + 1], "00:15:00")
            self.assertEqual(a[a.index("-N") + 1], "1")
        self.assertLessEqual(s["gpu_node_h_max"], 0.25)

    # ---- production (step 4)
    def prod_table(self):
        t = g.load_table(TABLE, table_sha())
        t["producer_commit"] = {k: f"{i + 1}" * 40 for i, k in enumerate(sorted(t["producer_commit"]))}
        return t

    PARAMS = {"schema": "f0-step4-params/2", "pool": "gpu", "pack": 2, "time_limit": "01:30:00",
              "need_kib": 104857600, "smoke_verdict": "docs/orchestration/state/x/packsmoke-verdict.json"}

    def params_file(self, t=None, v=None, f=None, **kw):
        """(params path, its sha256, verdict path, table, fetch path): a packed-smoke verdict for the params' pool (PASS,
        the full pack by name, 3000 s per member) unless V overrides its fields, and its fetch measuring the verdict's
        walls (F: fetch_text overrides)."""
        t = t if t is not None else self.prod_table()
        d = tmpdir("f0p-")
        self.addCleanup(shutil.rmtree, d, True)
        pool = kw.get("pool", self.PARAMS["pool"])
        mem = g.packsmoke_lines(t, pool)["members"] if pool == "gpu" else []
        vd = {"schema": "f0-packsmoke-verdict/1", "verdict": "PASS", "pool": pool, "pack": g.PACK_MAX.get(pool, 0),
              "members": mem, "walls_s": {m: 3000 for m in mem}, "fetch": "a" * 40 + ":docs/orchestration/state/x/f"}
        vd.update(v or {})
        vraw = json.dumps(vd).encode()
        vp = os.path.join(d, "v.json")
        with open(vp, "wb") as fh:
            fh.write(vraw)
        prm = {**self.PARAMS, "smoke_verdict_sha256": sha(vraw), **kw}
        raw = json.dumps(prm).encode()
        pp = os.path.join(d, "p.json")
        with open(pp, "wb") as fh:
            fh.write(raw)
        fp = os.path.join(d, "fetch.out")
        ok = isinstance(vd.get("walls_s"), dict) and all(type(x) is int and x > 0 for x in vd["walls_s"].values()) \
            and sorted(vd["walls_s"]) == sorted(mem)
        with open(fp, "wb") as fh:
            fh.write(fetch_text(pool, mem, vd["walls_s"] if ok else {m: 3000 for m in mem}, **(f or {})) if mem else b"")
        return pp, sha(raw), vp, t, fp

    def test_production_packs_every_member_once_per_class(self):
        t = self.prod_table()
        for pool, k, jobs in (("gpu", 1, 222), ("gpu", 2, 60 + 10 + 1 + 8 + 32)):     # f0r4 packs per group: 16 + 64
            out = g.production_lines(t, g.load_params(*self.params_file(t, pool=pool, pack=k)))
            self.assertEqual((out["jobs"], out["members"]), (jobs, 222), (pool, k))
            seen = [n for ln in out["lines"] for n in ln["members"]]
            self.assertEqual(sorted(seen), sorted(m["name"] for m in t["members"]))
            for ln in out["lines"]:
                a = ln["argv"]
                self.assertEqual(g.sbatch_ok(a), pool)
                self.assertTrue(g.PROD_NAME.fullmatch(ln["name"]))
                self.assertIn("--hold", a[:a.index("-J")])                   # submitted held, released after read-back
                self.assertEqual(a[a.index("-q") + 1], "regular")
                self.assertEqual(a[a.index("-t") + 1], "01:30:00")
                self.assertEqual(a[a.index("-A") + 1], g.POOLS[pool])
                self.assertIn("--gpus-per-node=4", a)
                self.assertLessEqual(len(ln["members"]), k)
                self.assertEqual({m["class"] for m in t["members"] if m["name"] in ln["members"]}, {ln["class"]})
                self.assertEqual({m["pkey"] for m in t["members"] if m["name"] in ln["members"]}, {ln["pkey"]})
                pc = t["producer_commit"][ln["pkey"]]
                if k == 1:
                    self.assertEqual(a[-6:], ["{PW}/job/sbatch_f0_member.sh", "{PW}", "{M}", pc, ln["members"][0], pool])
                else:
                    i = a.index("{PW}/job/sbatch_f0_pack.sh")
                    self.assertEqual(a[i:i + 5], ["{PW}/job/sbatch_f0_pack.sh", "{PW}", "{M}", pc, pool])
                    self.assertEqual(a[i + 5:], ln["members"])
            self.assertEqual(out["node_h_max"], round(jobs * 1.5, 4))
            self.assertEqual(out["node_h_exact"], f"{jobs * 5400}/3600")      # exact: the iris gate reads this one

    def test_packsmoke_one_node_full_pack(self):
        t = g.load_table(TABLE, table_sha())
        for pool, k in (("gpu", 2),):
            s = g.packsmoke_lines(t, pool)
            a = s["line"]
            self.assertEqual(g.sbatch_ok(a), pool)
            self.assertIn("--hold", a[:a.index("-J")])
            self.assertEqual((len(s["members"]), s["members"][0], s["name"]), (k, g.SMOKE_MEMBER, f"eav139_f0k_{pool}"))
            self.assertEqual({m["class"] for m in t["members"] if m["name"] in s["members"]}, {"f0r4"})
            self.assertEqual({m["pkey"] for m in t["members"] if m["name"] in s["members"]}, {s["pkey"]})
            self.assertEqual(s["pkey"], "f0r4-1")                       # the smoke member's group
            self.assertEqual((a[a.index("-A") + 1], a[a.index("-C") + 1]), ("m3246_g", "gpu"))
            self.assertEqual((a[a.index("-q") + 1], a[a.index("-t") + 1], a[a.index("-N") + 1]), ("debug", "00:15:00", "1"))
            i = a.index("{PW}/job/sbatch_f0_pack.sh")
            self.assertEqual(a[i + 1:i + 5] + a[i + 5:], ["{PW}", "{M}", "{PRODUCER_COMMIT}", pool, *s["members"]])
            self.assertLessEqual(s["node_h_max"], 0.25)
        with self.assertRaisesRegex(g.Refused, "pool"):
            g.packsmoke_lines(t, "knl")
        # DIR-RULING-F0-CPU-LEG-POOL-1217: the POOL check refuses first, before any line is built (sbatch_parse would
        # refuse the -C cpu line later with "-C 'cpu' is not gpu (F0 runs on GPU nodes only)": mutant C5)
        with self.assertRaisesRegex(g.Refused, r"^pool 'cpu': packs run on GPU nodes only"):
            g.packsmoke_lines(t, "cpu")

    def test_packsmoke_starts_at_the_smoke_member_even_when_a_name_sorts_before_it(self):
        t = g.load_table(TABLE, table_sha())
        m = dict(next(m for m in t["members"] if m["class"] == "f0r4"), name="f4_aaa_s1")   # sorts first (mutant P11)
        t["members"].append(m)
        for pool in ("gpu",):
            s = g.packsmoke_lines(t, pool)
            self.assertEqual(s["members"][0], g.SMOKE_MEMBER)
            self.assertEqual(s["members"][-1] == "f4_aaa_s1", False)   # wraps only after the names that follow it

    def test_production_refuses_an_unresolved_producer(self):
        t = self.prod_table()
        t["producer_commit"]["f0r3"] = None
        with self.assertRaisesRegex(g.Refused, "f0r3: no producer commit"):
            g.production_lines(t, g.load_params(*self.params_file(t)))

    def test_production_refuses_a_table_that_is_not_the_222(self):
        t = self.prod_table()
        base = next(m for m in t["members"] if m["class"] == "f0r1")
        for why, extra, msg in (("dup name", dict(base), "names a member twice"),
                                ("one more in a class", dict(base, name="f1_extra_s1"), "f0r1 has 121 members"),   # P7
                                ("an unknown class", dict(base, name="f9_x_s1", pkey="f0r9", **{"class": "f0r9"}),
                                 "is not its class")):                  # its group is refused first (pkey_of)
            with self.subTest(why):
                pcs = dict(t["producer_commit"], **({extra["pkey"]: "9" * 40} if extra["pkey"] not in t["producer_commit"] else {}))
                tt = dict(t, members=t["members"] + [extra], producer_commit=pcs)
                prm = g.load_params(*self.params_file(t))
                with self.assertRaisesRegex(g.Refused, msg):
                    g.production_lines(tt, prm)
        # P8: the cover check stays a second line: with the group form widened to admit f0r9, it still refuses
        extra = dict(base, name="f9_x_s1", pkey="f0r9", **{"class": "f0r9"})
        tt = dict(t, members=t["members"] + [extra], producer_commit=dict(t["producer_commit"], f0r9="9" * 40))
        with mock.patch.object(g, "PKEY", re.compile(r"(f0r[1-9])(-[1-9])?")), \
                self.assertRaisesRegex(g.Refused, "do not cover every member"):
            g.production_lines(tt, g.load_params(*self.params_file(t)))

    def test_production_params_refusals(self):
        # the first gate's own message (P1): the later k <= the verdict's pack refuses the same packs
        bad = {"pack": ({"pack": 3}, "pack 3 is not 1..2 for gpu"), "gpu pack": ({"pool": "gpu", "pack": 4}, "pack 4 is not 1..2 for gpu"),
               "cpu pool": ({"pool": "cpu", "pack": 4}, "PARAMS may not select CPU nodes"),   # Joseph 12-15
               "cpu pool k1": ({"pool": "cpu", "pack": 1}, "PARAMS may not select CPU nodes"),
               "pack 0": ({"pack": 0}, "pack 0"), "pack bool": ({"pack": True}, "pack True"),
               "pool": ({"pool": "knl"}, "pool"), "kib": ({"need_kib": 0}, "need_kib"),
               "kib float": ({"need_kib": 1.5}, "need_kib"), "short tl": ({"time_limit": "01:14:00"}, "under 1.5"),
               "tl seconds": ({"time_limit": "01:30:30"}, "whole number of minutes"),
               "tl zero": ({"time_limit": "00:00:00"}, "whole number of minutes"),
               "tl form": ({"time_limit": "1:30:00"}, "HH:MM:SS"),
               "verdict abs": ({"smoke_verdict": "/abs/x"}, "plain docs/orchestration/state path"),
               "verdict dots": ({"smoke_verdict": "docs/orchestration/state/../x"}, "plain docs/orchestration/state path"),
               "verdict outside state": ({"smoke_verdict": "docs/orchestration/x.json"}, "plain docs/orchestration/state"),
               "verdict elsewhere": ({"smoke_verdict": "nd-unfolding/x.json"}, "plain docs/orchestration/state"),   # P5
               "verdict sha": ({"smoke_verdict_sha256": "0" * 64}, "is not 00000000"),
               "no wall field allowed": ({"wall_s_max": 1}, "not exactly the schema")}
        for why, (kw, msg) in bad.items():
            with self.subTest(why), self.assertRaisesRegex(g.Refused, msg):
                g.load_params(*self.params_file(**kw))
        pp, h, vp, t, fp = self.params_file(extra=1)
        with self.assertRaisesRegex(g.Refused, "not exactly the schema"):
            g.load_params(pp, h, vp, t, fp)
        pp, h, vp, t, fp = self.params_file()
        with self.assertRaisesRegex(g.Refused, "is not"):
            g.load_params(pp, "0" * 64, vp, t, fp)
        self.assertEqual(g.load_params(*self.params_file(time_limit="01:15:00"))["wall_s_max"], 3000)   # exactly 1.5 x

    def test_the_wall_comes_from_the_packed_smoke_verdict(self):
        t = self.prod_table()
        mem = g.packsmoke_lines(t, "gpu")["members"]
        walls = {m: 3000 for m in mem}
        walls[mem[-1]] = 3600                                                  # the largest measured wall binds
        self.assertEqual(g.load_params(*self.params_file(t, v={"walls_s": walls}))["wall_s_max"], 3600)
        with self.assertRaisesRegex(g.Refused, "under 1.5 x the measured 3600"):
            g.load_params(*self.params_file(t, v={"walls_s": walls}, time_limit="01:29:00"))
        bad = {"FAIL": ({"verdict": "FAIL"}, "not PASS"), "pool": ({"pool": "cpu"}, "ran on 'cpu'"),
               "schema": ({"schema": "x"}, "not f0-packsmoke-verdict/1"),
               "short pack": ({"pack": 1, "members": mem[:1], "walls_s": {m: 1 for m in mem[:1]}}, "full packed smoke"),
               "members": ({"members": mem[::-1]}, "full packed smoke"),
               "wall missing": ({"walls_s": {m: 1 for m in mem[:-1]}}, "one positive finite wall"),
               "wall zero": ({"walls_s": {**walls, mem[0]: 0}}, "one positive finite wall"),
               "wall nan": ({"walls_s": {**walls, mem[0]: float("nan")}}, "one positive finite wall"),
               "wall bool": ({"walls_s": {**walls, mem[0]: True}}, "one positive finite wall"),
               "wall str": ({"walls_s": {**walls, mem[0]: "3000"}}, "one positive finite wall"),
               "fetch": ({"fetch": "somewhere"}, "fetch is not"),
               "extra": ({"note": "x"}, "not exactly the schema")}
        for why, (v, msg) in bad.items():
            with self.subTest(why), self.assertRaisesRegex(g.Refused, msg):
                g.load_params(*self.params_file(t, v=v))

    def test_production_re_derives_the_walls_from_the_packed_smoke_fetch(self):
        # read 4 finding 1 (BLOCKER): the verdict's walls must be the ones its committed fetch measures
        t = self.prod_table()
        mem = g.packsmoke_lines(t, "gpu")["members"]
        self.assertEqual(g.load_params(*self.params_file(t))["wall_s_max"], 3000)
        bad = {"not completed": ({"state": "FAILED"}, "not COMPLETED 0:0"),
               "timeout": ({"state": "TIMEOUT"}, "not COMPLETED 0:0"),
               "member rc": ({"rcs": {mem[1]: 3}}, f"member {mem[1]}'s status in the fetch is not rc=0"),
               "pack rc": ({"pack_rc": 1}, "did not end pack rc=0"),
               "fetch rc": ({"fetch_rc": 3}, "did not end rc=0"),
               "fetch error": ({"error": True}, "FETCH-ERROR"),
               "other pw": ({"pw": "eav139-f0-smoke-20261217T070000Z"}, "not of a packsmoke PW"),
               "other members": ({"start_members": mem[::-1]}, "start line does not name exactly"),
               "bound other members": ({"bound_members": mem[::-1]}, "bound job does not run exactly"),
               "bound one member": ({"bound_members": mem[:1]}, "bound job does not run exactly"),
               "bound other pool": ({"bound": "job 5001 eav139_f0k_gpu bound to this PW (members "
                                     + " ".join(f"cpu:{m}" for m in mem) + ")"}, "bound job does not run exactly"),
               "bound no members": ({"bound": "job 5001 eav139_f0k_gpu bound to this PW"}, "bind exactly one"),
               "bound other name": ({"bound": "job 5001 eav139_f0s_gpu bound to this PW (members "
                                     + " ".join(f"gpu:{m}" for m in mem) + ")"}, "bind exactly one"),
               "bound twice": ({"bound": "\n".join(["job 5001 eav139_f0k_gpu bound to this PW (members "
                                                     + " ".join(f"gpu:{m}" for m in mem) + ")"] * 2)}, "bind exactly one")}
        for why, (kw, msg) in bad.items():
            with self.subTest(why), self.assertRaisesRegex(g.Refused, msg):
                g.load_params(*self.params_file(t, f=kw))
        with self.assertRaisesRegex(g.Refused, "are not the ones its fetch measures"):   # walls declared, not measured
            pp, h, vp, tt, fp = self.params_file(t)
            with open(fp, "wb") as fh:
                fh.write(fetch_text("gpu", mem, {m: 1000 for m in mem}))
            g.load_params(pp, h, vp, tt, fp)
        pp, h, vp, tt, fp = self.params_file(t)
        with open(fp, "wb") as fh:
            fh.write(fetch_text("gpu", mem, {m: 3000 for m in mem})[:-40])      # a cut fetch
        with self.assertRaises(g.Refused):
            g.load_params(pp, h, vp, tt, fp)

    REAL_FETCH = ("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/"
                  "packsmoke-run-20261218/fetch-20261218T160255Z/s.out")
    REAL_FETCH_SHA = "cc6da2c6a70a1d0d5f313904902e3279901e2d1b76b25f900103a530af13bc56"

    def test_the_committed_real_packsmoke_fetch(self):
        # DIR-RULING-F0-FETCH-REGEX-1218: the parser on fetch_f0.sh's real output (job 63428213, committed unread as
        # f1f74829), not only on the typed fixture. Walls by hand from s.out: the job's start line "start=2026-12-18T15:50:54Z"
        # and both status files "rc=0 end=2026-12-18T15:59:34Z" give 520 s each.
        with open(os.path.join(REPO, self.REAL_FETCH), "rb") as fh:
            raw = fh.read()
        self.assertEqual(sha(raw), self.REAL_FETCH_SHA)
        mem = g.packsmoke_lines(self.prod_table(), "gpu")["members"]
        self.assertEqual(mem, ["f4_genie_cv_half_s970000", "f4_genie_cv_half_s970001"])
        self.assertEqual(g.smoke_fetch_walls(raw, "gpu", mem), {"f4_genie_cv_half_s970000": 520, "f4_genie_cv_half_s970001": 520})
        with self.assertRaisesRegex(g.Refused, "bound job does not run exactly"):
            g.smoke_fetch_walls(raw.replace(b"(members gpu:f4_genie_cv_half_s970000 gpu:f4_genie_cv_half_s970001)",
                                            b"(members gpu:f4_genie_cv_half_s970000)"), "gpu", mem)
        with self.assertRaisesRegex(g.Refused, "bind exactly one"):              # the suffix-less form the fixture had
            g.smoke_fetch_walls(raw.replace(b" (members gpu:f4_genie_cv_half_s970000 gpu:f4_genie_cv_half_s970001)", b""),
                                "gpu", mem)

    def test_pack_check(self):
        t = self.prod_table()
        f1 = sorted(m["name"] for m in t["members"] if m["class"] == "f0r1")
        f4 = sorted(m["name"] for m in t["members"] if m["pkey"] == "f0r4-1")
        f42 = sorted(m["name"] for m in t["members"] if m["pkey"] == "f0r4-2")
        pc1 = t["producer_commit"]["f0r1"]
        self.assertEqual(g.pack_check(t, "gpu", pc1, f1[:2])["class"], "f0r1")
        self.assertEqual(g.pack_check(t, "gpu", t["producer_commit"]["f0r4-2"], f42[:2])["pkey"], "f0r4-2")
        t2 = dict(t, producer_commit=dict(t["producer_commit"], **{"f0r4-1": pc1}))   # two classes, one commit
        t3 = dict(t, producer_commit=dict(t["producer_commit"], **{"f0r4-2": t["producer_commit"]["f0r4-1"]}))
        for why, args, msg in (("mixed classes", (t2, "gpu", pc1, [f1[0], f4[0]]), "mixes classes"),
                               ("mixed groups", (t3, "gpu", t3["producer_commit"]["f0r4-1"], [f4[0], f42[0]]), "group"),
                               ("wrong commit", (t, "gpu", "f" * 40, f1[:2]), "not group f0r1's producer commit"),
                               ("other group's commit", (t, "gpu", t["producer_commit"]["f0r4-1"], f42[:1]), "producer commit"),
                               ("dup", (t, "gpu", pc1, [f1[0], f1[0]]), "distinct"),
                               ("too many gpu", (t, "gpu", pc1, f1[:3]), "not 1..2"),
                               ("none", (t, "gpu", pc1, []), "not 1..2"),
                               ("unknown", (t, "gpu", pc1, ["nope"]), "0 members named"),
                               ("cpu", (t, "cpu", pc1, f1[:1]), "GPU nodes only"),
                               ("pool", (t, "knl", pc1, f1[:1]), "pool")):
            with self.subTest(why), self.assertRaisesRegex(g.Refused, msg):
                g.pack_check(*args)

    def test_production_refuses_a_group_count_off_the_declaration(self):
        # read 1 of 7aef9bc9, finding 1: production checks each group's count against GROUP_N, not only each class's
        t = self.prod_table()
        g.production_lines(t, g.load_params(*self.params_file(t, pack=2)))
        # ONE group off: the count loop walks a set, so with two groups off the first refusal would follow the
        # string-hash order (PYTHONHASHSEED; the d29d2c61 mutant baseline hit f0r4-2 first)
        with mock.patch.dict(g.GROUP_N, {"f0r4-1": 17}):
            with self.assertRaisesRegex(g.Refused, "group f0r4-1 has 16 members, not 17"):
                g.production_lines(t, g.load_params(*self.params_file(t, pack=2)))

    def test_production_refuses_a_class_missing_a_whole_declared_group(self):
        # each PRESENT group can match GROUP_N while a whole declared group is absent: only the per-class count sees it
        # (f0r4 with no f0r4-1 member and no f0r4-1 producer key: 64 members, not 80; mutant P7)
        t = self.prod_table()
        params = g.load_params(*self.params_file(t, pack=2))     # bound to the whole table (its smoke member is f0r4-1)
        g.production_lines(t, params)
        t["members"] = [m for m in t["members"] if m["pkey"] != "f0r4-1"]
        t["producer_commit"] = {k: v for k, v in t["producer_commit"].items() if k != "f0r4-1"}
        with self.assertRaisesRegex(g.Refused, "^f0r4 has 64 members, not 80$"):
            g.production_lines(t, params)

    def test_the_postfetch_cli_refuses_a_table_that_is_not_the_roster(self):
        # read 1 of 7aef9bc9, finding 7: a PASS over a subset table is never printed; refused before any file is read
        t = g.load_table(TABLE, table_sha())
        t["members"] = t["members"][:1]
        d = tmpdir("f0pf-")
        try:
            f = os.path.join(d, "t.json")
            with open(f, "w") as fh:
                json.dump(t, fh)
            with open(f, "rb") as fh:
                fs = hashlib.sha256(fh.read()).hexdigest()
            err, out = io.StringIO(), io.StringIO()
            called = []
            with mock.patch.object(sys, "stderr", err), mock.patch.object(sys, "stdout", out), \
                    mock.patch.object(g, "load_table", lambda *a: t), mock.patch.object(g, "load_receipt", lambda *a: {}), \
                    mock.patch.object(g, "postfetch", lambda *a, **k: called.append(1) or (True, [])):
                rc = g.main(["postfetch", "--table", f, "--expect-table-sha256", fs, "--receipt", f])
            self.assertEqual((rc, called), (2, []))
            self.assertNotIn("PASS", out.getvalue())
            self.assertIn("f0r1 has 1 members, not 120", err.getvalue())
        finally:
            shutil.rmtree(d, ignore_errors=True)

    def test_no_f0_sbatch_line_charges_the_cpu_account(self):
        # DIR-RULING-F0-CPU-LEG-POOL-1217: every line F0 can generate (both smoke legs, the packed smoke, production at
        # K=1 and K=2) is -C gpu under -A m3246_g; and no gates or launch source writes -A m3246 without _g
        t = self.prod_table()
        lines = list(g.smoke_lines(g.load_table(TABLE, table_sha()))["lines"].values())
        lines.append(g.packsmoke_lines(t, "gpu")["line"])
        for k in (1, 2):
            lines += [ln["argv"] for ln in g.production_lines(t, g.load_params(*self.params_file(t, pack=k)))["lines"]]
        self.assertEqual(len(lines), 2 + 1 + 222 + 111)
        for a in lines:
            acct = [a[i + 1] for i, x in enumerate(a) if x == "-A"] + [x[10:] for x in a if x.startswith("--account=")]
            self.assertEqual(acct, ["m3246_g"], a)
            self.assertEqual(g.sbatch_ok(a), "gpu")
        rx = re.compile(r"(?:-A\s*|--account[= ])['\"]?m3246(?!_g)")
        self.assertTrue(rx.search("sbatch -A m3246 -C cpu") and rx.search("--account=m3246 ") and
                        not rx.search("sbatch -A m3246_g -C gpu"))            # the scan sees what it must
        n = 0
        # gates from HERE (a mutant copy's own gates), launch from the checkout REPO (F0_REPO): a gates-only copy has no
        # launch/ beside it (read 1 of 7aef9bc9, finding 10)
        for root in (HERE, os.path.join(REPO, mk.PRODUCERS.split("/gates/")[0], "launch")):
            for f in sorted(os.listdir(root)):
                if f.endswith((".sh", ".py")) and not f.startswith(("test_", "mutants_")):
                    with open(os.path.join(root, f), encoding="utf-8") as fh:
                        self.assertEqual(rx.findall(fh.read()), [], f)
                    n += 1
        self.assertGreaterEqual(n, 8)

    def test_policy_excerpt_states_separate_pools(self):
        with open(os.path.join(HERE, "nersc-policy-excerpt.txt"), encoding="utf-8") as fh:
            text = fh.read()
        self.assertIn("separate pools that can be used only on the respective resource", text)
        self.assertIn("https://docs.nersc.gov/jobs/policy/", text)



class PackScript(unittest.TestCase):
    """sbatch_f0_pack.sh itself (read 3 finding 7), its PY constant pointed at a fake env; git, srun, scontrol and
    python3 are fakes. The fake f0_gates job sleeps for a member named *slow*, fails fast (rc 3) for *fail*."""
    M, PC = "c" * 40, "d" * 40
    PKG = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/f0-20261213/gates"

    def setUp(self):
        self.d = os.path.realpath(tmpdir("f0pk-"))
        self.addCleanup(shutil.rmtree, self.d, True)
        d = self.d
        env, b = os.path.join(d, "env/bin"), os.path.join(d, "bin")
        os.makedirs(env)
        os.makedirs(b)

        def put(path, text, mode=0o755):
            with open(path, "w") as fh:
                fh.write(text)
            os.chmod(path, mode)
        put(os.path.join(env, "python3"), '#!/bin/bash\n'
            'case "$*" in *" -c "*|-c*) echo 3.11; exit 0 ;; esac\n'
            'case "$*" in *packcheck*) exit ${T_PACKRC:-0} ;; esac\n'
            'n=; p=; for a in "$@"; do [ "$p" = --name ] && n=$a; p=$a; done\n'
            'case "$*" in *--in-step*) ;; *) echo "no --in-step" >&2; exit 9 ;; esac\n'
            '[ "${T_IN_SRUN:-}" = 1 ] || { echo "not inside an srun step" >&2; exit 7; }\n'
            'case "$n" in *slow*) sleep ${T_SLOW:-2}; exit 0 ;; *fail*) exit 3 ;; *) exit 0 ;; esac\n')
        put(os.path.join(b, "git"), f'#!/bin/bash\ncase "$*" in *rev-parse*) case "$2" in *producer-*) echo {self.PC} ;; '
            f'*) echo {self.M} ;; esac ;; esac\nexit 0\n')
        put(os.path.join(b, "srun"), '#!/bin/bash\n'
            '[ "$1 $2 $3 $4 $5 $6 $7" = "--exact -n1 -c 32 --mem 56G --gres=none" ] || { echo "srun $*" >&2; exit 8; }\n'
            'case "$*" in *_gone_*) kill -9 $PPID; exit 0 ;; esac\n'   # the member's subshell dies: no rc file
            'shift 7; export T_IN_SRUN=1; exec "$@"\n')
        put(os.path.join(b, "date"), '#!/bin/bash\n[ -n "${T_DATEEMPTY:-}" ] && exit 1\nexec /bin/date "$@"\n')
        put(os.path.join(b, "scontrol"), "#!/bin/bash\nexit 0\n")
        self.pw = os.path.join(d, "pw")
        w = os.path.join(self.pw, "deploy/wrapper")
        os.makedirs(os.path.join(w, "MINERvA101/opt"))
        os.makedirs(os.path.join(w, self.PKG, "tables"))
        os.makedirs(os.path.join(self.pw, f"deploy/producer-{self.PC}"))
        os.makedirs(os.path.join(self.pw, "logs"))
        put(os.path.join(w, "setup_salloc_env.sh"),
            f"export MINERVA_PREFIX={w}/MINERvA101/opt CONDA_PREFIX={d}/env\n", 0o644)
        put(os.path.join(w, self.PKG, "tables/f0-members.json"), "{}\n", 0o644)
        put(os.path.join(w, self.PKG, "tables/SHA256SUMS"), f"{'1' * 64}  f0-members.json\n", 0o644)
        put(os.path.join(w, "x"), "x\n", 0o644)
        put(os.path.join(self.pw, "bound.sha256"), f"{sha(b'x' + bytes([10]))}  x\n", 0o644)
        put(os.path.join(self.pw, "census.sha256"), "2" * 64 + "\n", 0o644)
        with open(os.path.join(HERE, "sbatch_f0_pack.sh")) as fh:
            text = fh.read()
        line = "PY=/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
        self.assertEqual(text.count(line + "\n"), 1)
        self.script = os.path.join(d, "pack.sh")
        put(self.script, text.replace(line, f"PY={env}/python3"))
        self.path = f"{env}:{b}:/usr/bin:/bin"

    def go(self, *members, kill_after=None, **env):
        e = {"PATH": self.path, "HOME": self.d, "SLURM_JOB_ID": "77", **env}
        cmd = ["bash", self.script, self.pw, self.M, self.PC, "cpu", *members]
        if kill_after is None:
            return subprocess.run(cmd, capture_output=True, text=True, env=e, timeout=60, stdin=subprocess.DEVNULL)
        pr = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=e,
                              stdin=subprocess.DEVNULL, start_new_session=True)   # as Slurm kills a batch at its limit
        time.sleep(kill_after)
        import signal
        os.killpg(pr.pid, signal.SIGKILL)
        return pr.wait(timeout=30)

    def rc_of(self, name):
        p = os.path.join(self.pw, "status", f"member-cpu-{name}.rc")
        return open(p).read().split()[0] if os.path.exists(p) else None

    def test_a_fast_failure_behind_a_slow_member_is_recorded_and_fails_the_pack(self):
        r = self.go("f1_slow_s1", "f1_fail_s2", "f1_ok_s3")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual([self.rc_of(n) for n in ("f1_slow_s1", "f1_fail_s2", "f1_ok_s3")], ["rc=0", "rc=3", "rc=0"])
        self.assertIn("member=f1_fail_s2 status=[rc=3 end=", r.stdout)
        self.assertIn("pack rc=1", r.stdout)
        r = self.go("f1_ok_s4", "f1_ok_s5")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("pack rc=0", r.stdout)

    def test_a_batch_killed_while_waiting_keeps_the_finished_members_status(self):
        t0 = time.time()
        rc = self.go("f1_slow_s1", "f1_fail_s2", kill_after=1, T_SLOW="4")
        self.assertNotEqual(rc, 0)
        self.assertLess(time.time() - t0, 3.5)
        self.assertEqual(self.rc_of("f1_fail_s2"), "rc=3")                    # on disk before the batch died
        self.assertIsNone(self.rc_of("f1_slow_s1"))                           # no file: failed or interrupted

    def test_a_member_whose_log_cannot_open_fails(self):
        os.mkdir(os.path.join(self.pw, "logs/member-cpu-f1_ok_s1.log"))       # a directory: the redirection fails
        r = self.go("f1_ok_s1", "f1_ok_s2")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((self.rc_of("f1_ok_s1"), self.rc_of("f1_ok_s2")), ("rc=1", "rc=0"))

    def test_a_member_with_no_status_file_fails_the_pack(self):
        r = self.go("f1_ok_s1", "f1_gone_s2")                                  # its subshell killed before the rc file
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual((self.rc_of("f1_ok_s1"), self.rc_of("f1_gone_s2")), ("rc=0", None))
        self.assertIn("member=f1_gone_s2 status=[none: failed or interrupted]", r.stdout)
        self.assertIn("pack rc=1", r.stdout)

    def test_a_truncated_or_unwritten_status_is_a_failure(self):
        r = self.go("f1_ok_s1", "f1_ok_s2", T_DATEEMPTY="1")                  # read 4 finding 11: `rc=0 end=` is not a record
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("member=f1_ok_s1 status=[rc=0 end=]", r.stdout)
        if os.geteuid() != 0:
            for f in os.listdir(os.path.join(self.pw, "status")):
                os.unlink(os.path.join(self.pw, "status", f))
            os.chmod(os.path.join(self.pw, "status"), 0o500)                   # the status write fails
            self.addCleanup(os.chmod, os.path.join(self.pw, "status"), 0o700)
            r = self.go("f1_ok_s3", "f1_ok_s4")
            self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
            self.assertIn("member=f1_ok_s3: its status write failed", r.stdout)
            self.assertIn("member=f1_ok_s3 status=[none: failed or interrupted]", r.stdout)

    def test_a_refused_packcheck_starts_no_member(self):
        r = self.go("f1_ok_s1", "f1_ok_s2", T_PACKRC="2")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("STOP packcheck", r.stdout)
        self.assertFalse(os.path.exists(os.path.join(self.pw, "status")))

    def test_an_existing_status_file_refuses(self):
        os.makedirs(os.path.join(self.pw, "status"))
        with open(os.path.join(self.pw, "status/member-cpu-f1_ok_s1.rc"), "w") as fh:
            fh.write("rc=0 end=x\n")
        r = self.go("f1_ok_s1")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("exists before the run", r.stdout)

def write_npz(path, meta, extra_meta=False, obj=False):
    import numpy as np
    arrs = {"xsec_flat": np.zeros(3), "meta": np.array(json.dumps(meta, sort_keys=True))}
    if obj:
        arrs["meta"] = np.array([meta], dtype=object)
        np.savez(path, **arrs, allow_pickle=True) if False else np.savez(path, **arrs)
        return
    np.savez(path, **arrs)
    if extra_meta:
        with zipfile.ZipFile(path, "a") as z:
            z.writestr("meta", b"x")


class Fixture(unittest.TestCase):
    """A fixture ROOT: inputs/, bank/ (2 files), bank_detector/ (1), f0b/<one reference>, RECEIPT.json PASS."""

    def setUp(self):
        self.d = tmpdir("f0g-")
        self.root = os.path.join(self.d, "root")
        self.patch = mock.patch.object(g, "ROOT", self.root)
        self.patch.start()
        for sub in ("inputs", "bank", "bank_detector", "f0b/runs"):
            os.makedirs(os.path.join(self.root, sub))
        self.files = {}

        def put(rel, data):
            p = os.path.join(self.root, rel)
            with open(p, "wb") as fh:
                fh.write(data)
            os.chmod(p, 0o444)
            self.files[rel] = sha(data)
            return p
        self.put = put
        put("inputs/of.npz", b"of")
        put("bank/a.npy", b"a")
        put("bank/b.npy", b"b")
        put("bank_detector/d.npy", b"d")
        self.ref = os.path.join(self.root, "f0b/runs/f4_x_half_s970000.npz")
        write_npz(self.ref, {"code_sha256": {"s5p_nullexp.py": "1" * 64}, "hypothesis": {"path": "docs/x.json"},
                             "detector": "/pscratch/sd/j/josephrb/s5p-20260926/ratios/nullsF/rho-x.npz"})
        os.chmod(self.ref, 0o444)
        with open(self.ref, "rb") as fh:
            self.files["f0b/runs/f4_x_half_s970000.npz"] = sha(fh.read())
        self.write_receipt("PASS")
        self.verdict = "line\nENS-STAGE-A DONE files=701 bytes=71581937610 copied=700 resume_skips=1\n"

    def tearDown(self):
        self.patch.stop()
        for dp, dn, fn in os.walk(self.d):
            for x in dn + fn:
                try:
                    os.chmod(os.path.join(dp, x), 0o700)
                except OSError:
                    pass
        shutil.rmtree(self.d, ignore_errors=True)

    def write_receipt(self, verdict, mode=0o444, drop=None):
        p = os.path.join(self.root, "RECEIPT.json")
        if os.path.exists(p):
            os.chmod(p, 0o600)
            os.unlink(p)
        members = [{"dest": k, "sha256": v} for k, v in self.files.items() if not k.startswith("bank/") and k != drop]
        with open(p, "w") as fh:
            json.dump({"schema": "tapestage-receipt/1", "verdict": verdict, "dest_top": self.root,
                       "groups": {"all": {"members": members}}}, fh)
        os.chmod(p, mode)

    def path(self, rel):
        return os.path.join(self.root, rel)

    # ---- credit
    def test_credit_ok(self):
        for rel, s in self.files.items():
            self.assertTrue(g.credit(self.path(rel), s, self.root, bank_verdict=self.verdict))

    def test_credit_wrong_mode(self):
        os.chmod(self.path("inputs/of.npz"), 0o600)
        with self.assertRaisesRegex(g.Refused, "not 0444"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_link(self):
        os.chmod(self.path("inputs"), 0o700)
        os.rename(self.path("inputs/of.npz"), self.path("inputs/real.npz"))
        os.symlink(self.path("inputs/real.npz"), self.path("inputs/of.npz"))
        with self.assertRaisesRegex(g.Refused, "is a link|not a regular file"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_link_in_a_directory_component(self):
        os.symlink(self.path("inputs"), self.path("in2"))
        self.files["in2/of.npz"] = self.files["inputs/of.npz"]
        self.write_receipt("PASS")
        with self.assertRaisesRegex(g.Refused, "is a link"):
            g.credit(self.path("in2/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_dotdot_through_bank_refused(self):
        with self.assertRaisesRegex(g.Refused, "normal path|is a link"):     # normal() and realpath both refuse it
            g.credit(self.path("bank/../inputs/of.npz"), self.files["inputs/of.npz"], self.root,
                     bank_verdict=self.verdict)

    def test_hash_refuses_another_inode_than_the_lstat(self):
        other = os.lstat(self.path("bank/a.npy"))
        with self.assertRaisesRegex(g.Refused, "changed between lstat and open"):
            g.sha256_file(self.path("inputs/of.npz"), like=other)
        os.chmod(self.path("inputs/of.npz"), 0o644)
        with self.assertRaisesRegex(g.Refused, "changed between lstat and open"):
            g.sha256_file(self.path("inputs/of.npz"), like=os.lstat(self.path("inputs/of.npz")))

    def test_credit_wrong_digest(self):
        with self.assertRaisesRegex(g.Refused, "does not list|hashes to"):
            g.credit(self.path("inputs/of.npz"), "2" * 64, self.root)

    def test_credit_bytes_differ_from_a_consistent_pin(self):
        self.files["inputs/of.npz"] = "3" * 64                 # receipt and caller agree; the bytes do not
        self.write_receipt("PASS")
        with self.assertRaisesRegex(g.Refused, "hashes to"):
            g.credit(self.path("inputs/of.npz"), "3" * 64, self.root)

    def test_credit_receipt_not_pass(self):
        self.write_receipt("STOP")
        with self.assertRaisesRegex(g.Refused, "not a PASS"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_receipt_missing_or_open(self):
        self.write_receipt("PASS", mode=0o644)
        with self.assertRaisesRegex(g.Refused, "not 0444"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)
        os.unlink(self.path("RECEIPT.json"))
        with self.assertRaises(FileNotFoundError):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_receipt_link_refused(self):
        real = os.path.join(self.d, "receipt-elsewhere.json")
        os.rename(self.path("RECEIPT.json"), real)
        os.symlink(real, self.path("RECEIPT.json"))
        with self.assertRaisesRegex(g.Refused, "not a regular file"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_not_listed(self):
        self.write_receipt("PASS", drop="inputs/of.npz")
        with self.assertRaisesRegex(g.Refused, "does not list"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_credit_bank_needs_step_a_verdict(self):
        p, s = self.path("bank/a.npy"), self.files["bank/a.npy"]
        for v in (None, "", "ENS-STAGE-A FAIL x\n", "ENS-STAGE-A DONE files=700 bytes=1 copied=1 resume_skips=0\n",
                  "ENS-STAGE-A DONE files=701 bytes=0 copied=0 resume_skips=0\n",
                  "ENS-STAGE-A DONE files=701 bytes=71581937610 copied=700 resume_skips=0\n",
                  "ENS-STAGE-A DONE files=701 bytes=71581937610 copied=700 resume_skips=1\nlater line\n",   # not LAST
                  "ENS-STAGE-A DONE files=701 bytes=0 copied=700 resume_skips=1\n"):
            with self.assertRaisesRegex(g.Refused, "step a's verdict", msg=repr(v)):
                g.credit(p, s, self.root, bank_verdict=v)

    def test_credit_refuses_a_tape_path_listed_with_its_digest(self):
        os.makedirs(self.path("inputs/.tape"))
        self.put("inputs/.tape/t.npz", b"t")
        self.write_receipt("PASS")
        with self.assertRaisesRegex(g.Refused, "never credited"):
            g.credit(self.path("inputs/.tape/t.npz"), self.files["inputs/.tape/t.npz"], self.root)
        self.assertTrue(g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root))

    def test_credit_refuses_a_root_that_resolves_into_a_tape_tree(self):
        real = os.path.join(self.d, "hpss", ".tape", "stage")
        os.makedirs(os.path.dirname(real))
        os.rename(self.root, real)
        os.symlink(real, self.root)       # the ROOT name has no .tape; the tree it resolves to does
        self.write_receipt("PASS")
        with self.assertRaisesRegex(g.Refused, "never credited"):
            g.credit(self.path("inputs/of.npz"), self.files["inputs/of.npz"], self.root)

    def test_tape_free_is_a_whole_component_match(self):
        for p in ("/a/.tape/b", "/a/.tape", ".tape"):
            self.assertFalse(g.tape_free(p), p)
        for p in ("/a/x.tape/b", "/a/.tapes/b", "/a/tape/b", "/a/.tape.x"):
            self.assertTrue(g.tape_free(p), p)

    def test_credit_outside_root(self):
        with self.assertRaisesRegex(g.Refused, "under"):
            g.credit(self.d, "0" * 64, self.root)

    # ---- npz meta and postfetch
    def test_npz_meta_reads_without_numpy_pickle(self):
        m = g.npz_meta(self.ref)
        self.assertEqual(m["code_sha256"], {"s5p_nullexp.py": "1" * 64})

    def test_npz_meta_object_refused(self):
        import numpy as np
        p = os.path.join(self.d, "obj.npz")
        np.savez(p, meta=np.array([{"a": 1}], dtype=object))
        with self.assertRaisesRegex(g.Refused, "not a little-endian unicode scalar"):
            g.npz_meta(p)

    def test_npz_meta_short_member_refused_not_crashed(self):
        p = os.path.join(self.d, "short.npz")
        with zipfile.ZipFile(p, "w") as z:
            z.writestr("meta.npy", b"\x93NUMPY")
        with self.assertRaisesRegex(g.Refused, "not .npy"):
            g.npz_meta(p)

    def test_credit_member_covers_staged_dirs(self):
        m = self.member()
        self.assertEqual(g.credit_member(m, self.read_set(), self.root, self.verdict), 4)
        os.chmod(self.path("bank"), 0o700)
        with open(self.path("bank/extra.npy"), "wb") as fh:
            fh.write(b"x")
        with self.assertRaisesRegex(g.Refused, "does not list exactly"):
            g.credit_member(m, self.read_set(), self.root, self.verdict)

    def test_credit_cli_bank_verdict_needs_its_pin(self):
        v = os.path.join(self.d, "a.out")
        with open(v, "w") as fh:
            fh.write(self.verdict)
        err = io.StringIO()
        with mock.patch.object(sys, "stderr", err), mock.patch.object(g, "ROOT", mk.ROOT):   # the table's own ROOT
            rc = g.main(["credit", "--table", TABLE, "--expect-table-sha256", table_sha(), "--name",
                         "f4_genie_cv_half_s970000", "--read-set", "x", "--expect-read-set-sha256", "0" * 64,
                         "--bank-verdict", v])
        self.assertEqual(rc, 2)
        self.assertIn("needs --expect-bank-verdict-sha256", err.getvalue())

    def test_npz_meta_two_members_refused(self):
        p = os.path.join(self.d, "two.npz")
        write_npz(p, {"a": 1}, extra_meta=True)
        with self.assertRaisesRegex(g.Refused, "2 meta members"):
            g.npz_meta(p)

    def test_path_verdicts(self):
        gone = [("/pscratch/sd/j/josephrb/a/deploy-1", "DELETED"), ("/pscratch/sd/j/josephrb/b", "INCOMPLETE")]
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/a/deploy-1/x.py", gone), "deploy-dir")
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/c/deploy/x.py", gone), "deploy-dir")
        self.assertTrue(g.path_verdict("/pscratch/sd/j/josephrb/b/x.npz", gone).startswith("incomplete:"))
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/bc/x.npz", gone), "clear")
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/deployed/x.npz", gone), "clear")

    def fixture_table(self):
        return {"members": [{"name": "f4_x_half_s970000", "class": "f0r4", "pkey": "f0r4-2",
                             "reference": {"staged": self.ref, "sha256": self.files["f0b/runs/f4_x_half_s970000.npz"]},
                             "reads": [{"path": "/pscratch/sd/j/josephrb/gen5d/x.npz", "kind": "indirect", "via": "j",
                                        "field": "rho_npz.path", "opened": True},
                                       {"path": "/pscratch/sd/j/josephrb/lab/y.npz", "kind": "indirect", "via": "j",
                                        "field": "numerator.path", "opened": False}]}]}

    def test_postfetch_clear(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/zzz", "DELETED")])
        self.assertTrue(ok, rows)
        self.assertEqual(rows[0]["code_sha256"], {"s5p_nullexp.py": "1" * 64})
        self.assertEqual(len(rows[0]["paths"]), 3)

    def test_postfetch_label_under_deleted_root_is_noted_not_blocking(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/lab", "DELETED")])
        self.assertTrue(ok, rows)
        self.assertEqual([x["path"] for x in rows[0]["noted"]], ["/pscratch/sd/j/josephrb/lab/y.npz"])

    def test_postfetch_meta_path_under_deleted_root(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root,
                               [("/pscratch/sd/j/josephrb/s5p-20260926/ratios", "DELETED")])
        self.assertFalse(ok)
        self.assertEqual([p["verdict"][:8] for p in rows[0]["paths"] if p["verdict"] != "clear"], ["deleted:"])

    def test_postfetch_indirect_path_incomplete(self):
        ok, rows = g.postfetch(self.fixture_table(), self.root, [("/pscratch/sd/j/josephrb/gen5d", "INCOMPLETE")])
        self.assertFalse(ok)

    def test_postfetch_meta_without_code_record(self):
        os.chmod(self.ref, 0o600)
        os.unlink(self.ref)
        write_npz(self.ref, {"hypothesis": {"path": "docs/x.json"}})
        os.chmod(self.ref, 0o444)
        with open(self.ref, "rb") as fh:
            self.files["f0b/runs/f4_x_half_s970000.npz"] = sha(fh.read())
        self.write_receipt("PASS")
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIsNone(rows[0]["code_sha256"])

    def rewrite_ref(self, meta=None, raw_meta=None):
        os.chmod(self.ref, 0o600)
        os.unlink(self.ref)
        if raw_meta is None:
            write_npz(self.ref, meta)
        else:
            with zipfile.ZipFile(self.ref, "w") as z:
                z.writestr("meta.npy", raw_meta)
        os.chmod(self.ref, 0o444)
        with open(self.ref, "rb") as fh:
            self.files["f0b/runs/f4_x_half_s970000.npz"] = sha(fh.read())
        self.write_receipt("PASS")

    def test_postfetch_dot_and_space_paths_under_a_deleted_root(self):
        gone = [("/pscratch/sd/j/josephrb/5d-stage0-20261023/repo", "DELETED")]
        self.assertEqual(g.path_verdict("/pscratch/sd/j/josephrb/5d-stage0-20261023/./repo/x.npz", gone), "not-normal")
        for p in ("/pscratch/sd/j/josephrb/5d-stage0-20261023/./repo/x.npz",
                  "/pscratch/sd/j/josephrb/5d-stage0-20261023/repo/x y.npz"):
            self.rewrite_ref({"code_sha256": {"s5p_nullexp.py": "1" * 64}, "detector": p})
            ok, rows = g.postfetch(self.fixture_table(), self.root, gone)
            self.assertFalse(ok, p)

    def test_postfetch_empty_code_record_and_short_meta(self):
        self.rewrite_ref({"code_sha256": {}})
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIsNone(rows[0]["code_sha256"])
        self.rewrite_ref(raw_meta=b"\x93NUMPY")
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIn("not .npy", rows[0]["why"])

    def test_postfetch_uncredited_reference(self):
        os.chmod(self.ref, 0o600)
        ok, rows = g.postfetch(self.fixture_table(), self.root, [])
        self.assertFalse(ok)
        self.assertIn("not 0444", rows[0]["why"])

    def test_receipt_copy_and_load(self):
        gone = g.load_receipt(RECEIPT)
        self.assertEqual(sorted({w for _, w in gone}), ["DELETED", "INCOMPLETE"])
        self.assertEqual(len(gone), 163)
        r = subprocess.run(["git", "-C", REPO, "cat-file", "-e", "1123db85e070c471f2c4968a6f728732b8f513d0"],
                           capture_output=True)
        if r.returncode == 0:
            raw = SHOW(REPO, "1123db85e070c471f2c4968a6f728732b8f513d0", "docs/orchestration/state/pscratch-listing-"
                       "20261212/delete-receipts/run-20261212T160424Z/delete/delete-receipt.tsv")
            with open(RECEIPT, "rb") as fh:
                self.assertEqual(fh.read(), raw)
        hdr = os.path.join(self.d, "header-only.tsv")
        with open(RECEIPT, "rb") as fh, open(hdr, "wb") as out:
            out.write(fh.read().split(b"\n", 1)[0] + b"\n")
        with self.assertRaisesRegex(g.Refused, "is not 6cffc197"):
            g.load_receipt(hdr)                                  # the pin is the constant: no caller can swap it

    def test_real_table_reads_clear_of_deleted_roots(self):
        gone = g.load_receipt(RECEIPT)
        with open(TABLE, encoding="utf-8") as fh:
            t = json.load(fh)
        noted = set()
        for m in t["members"]:
            for r in m["reads"]:
                if r["path"].startswith("/"):
                    v = g.path_verdict(r["path"], gone)
                    if r["kind"] == "indirect" and not r["opened"]:
                        if v != "clear":
                            noted.add((r["field"], r["path"], v))
                    else:
                        self.assertEqual(v, "clear", r["path"])
        # the one label under a deleted root: row 2's ratio JSON names its control's source in a removed deploy repo
        self.assertEqual(noted, {("control.s5n_ratio.path", "/pscratch/sd/j/josephrb/5d-stage0-20261023/repo/docs/"
                                  "orchestration/state/s5n/eavail-ratio-gibuu-over-genie.json",
                                  "deleted:/pscratch/sd/j/josephrb/5d-stage0-20261023/repo")})

    # ---- preflight, census, job
    def read_set(self):
        rows = [("/orig/" + rel, self.path(rel), s, str(os.path.getsize(self.path(rel))))
                for rel, s in self.files.items() if rel.split("/")[0] in ("inputs", "bank", "bank_detector")]
        return rows

    def member(self):
        return {"name": "f4_x_half_s970000", "class": "f0r4", "pkey": "f0r4-2", "product": "f4_x_half_s970000.npz",
                "wrapper": "w.py",
                "argv": ["run", "--out", "{OUT}", "--producer-repo", "{PRODUCER}"],
                "reference": {"staged": self.ref, "sha256": self.files["f0b/runs/f4_x_half_s970000.npz"]},
                "reads": [{"path": self.path("inputs/of.npz"), "kind": "staged", "sha256": self.files["inputs/of.npz"]},
                          {"path": self.path("bank"), "kind": "staged-dir", "files": 2}]}

    def census(self):
        return g.preflight({"members": [self.member()]}, self.read_set(), self.root, self.verdict)

    def test_preflight_and_census(self):
        c = self.census()
        self.assertEqual(len(c["files"]), 5)
        self.assertEqual(g.census_check(c, self.member(), self.root), 4)

    def test_preflight_extra_name_in_bank(self):
        os.chmod(self.path("bank"), 0o700)
        with open(self.path("bank/extra.npy"), "wb") as fh:
            fh.write(b"x")
        with self.assertRaisesRegex(g.Refused, "other names"):
            self.census()

    def test_census_change_detected(self):
        c = self.census()
        os.utime(self.path("inputs/of.npz"), ns=(1, 1))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            g.census_check(c, self.member(), self.root)

    def with_opened(self):
        os.makedirs(os.path.join(self.d, "inplace"))
        rho = os.path.join(self.d, "inplace", "rho.npz")
        with open(rho, "wb") as fh:
            fh.write(b"rho")
        os.chmod(rho, 0o444)
        m = self.member()
        m["reads"].append({"path": rho, "kind": "indirect", "via": "j", "field": "rho_npz.path", "opened": True,
                           "sha256": sha(b"rho")})
        m["reads"].append({"path": "/nowhere/label.npz", "kind": "indirect", "via": "j", "field": "x.path",
                           "opened": False})
        return m, rho

    def test_census_covers_opened_indirect_reads(self):
        m, rho = self.with_opened()
        c = g.preflight({"members": [m]}, self.read_set(), self.root, self.verdict)
        self.assertIn(rho, c["files"])
        self.assertEqual(g.census_check(c, m, self.root), 5)
        os.utime(rho, ns=(3, 3))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            g.census_check(c, m, self.root)

    def test_census_in_place_rewrite_with_mtime_restored(self):
        c = self.census()
        p = self.path("inputs/of.npz")
        s = os.lstat(p)
        time.sleep(TICK)
        os.chmod(p, 0o644)
        with open(p, "r+b") as fh:
            fh.write(b"OF")
        os.chmod(p, 0o444)
        os.utime(p, ns=(s.st_atime_ns, s.st_mtime_ns))
        self.assertEqual((os.lstat(p).st_size, os.lstat(p).st_mtime_ns, os.lstat(p).st_ino),
                         (s.st_size, s.st_mtime_ns, s.st_ino))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            g.census_check(c, self.member(), self.root)

    def test_census_new_name_in_bank_detected(self):
        c = self.census()
        os.chmod(self.path("bank"), 0o700)
        with open(self.path("bank/extra.npy"), "wb") as fh:
            fh.write(b"x")
        with self.assertRaisesRegex(g.Refused, "lists other names"):
            g.census_check(c, self.member(), self.root)

    PC = "a" * 40

    def run_job(self, run, member=None, table_pc=PC, producer="/pw/producer-" + "a" * 40, head=None, in_step=False,
                pcmap=None):
        m = member or self.member()
        head = head or (lambda repo: (table_pc, True))
        pcmap = {"f0r4-2": table_pc} if pcmap is None else pcmap
        with mock.patch.object(g, "check_member", lambda *a, **k: m):
            return g.job({"members": [m], "producer_commit": pcmap}, self.census(), m, "cpu", self.d,
                         self.d, producer, run=run, head=head, in_step=in_step)

    def test_job_producer_checkout_head_and_clean(self):
        for h in (lambda r: ("b" * 40, True), lambda r: (self.PC, False), lambda r: (None, True)):
            with self.assertRaisesRegex(g.Refused, "not a clean"):
                self.run_job(self.fake_run(), head=h)

    def test_job_fence_runs_before_anything_is_written(self):
        m = self.member()
        m["argv"] = m["argv"] + ["--hypothesis", PROT[0] + "/x.json"]
        with self.assertRaisesRegex(g.Refused, "protected"):
            self.run_job(self.fake_run(), member=m)
        self.assertFalse(os.path.exists(os.path.join(self.d, "out-cpu-f4_x_half_s970000")))
        keep, self.d = self.d, PROT[0]
        try:
            with self.assertRaisesRegex(g.Refused, "protected"):
                self.run_job(self.fake_run())
        finally:
            self.d = keep

    def test_job_rerun_json_written_by_the_wrapper_refused(self):
        def touch():
            with open(os.path.join(self.d, "rerun-cpu-f4_x_half_s970000.json"), "w") as fh:
                json.dump({"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1}, fh)
        with self.assertRaisesRegex(g.Refused, "appeared during"):
            self.run_job(self.fake_run(touch=touch))

    def test_preflight_refuses_a_swap_during_the_hash(self):
        m, rho = self.with_opened()
        real = g.sha256_file

        def swap(path, like=None):
            got = real(path, like)
            if path == rho:
                os.chmod(os.path.dirname(rho), 0o700)
                os.rename(rho, rho + ".old")
                with open(rho, "wb") as fh:
                    fh.write(b"new")
            return got
        with mock.patch.object(g, "sha256_file", swap):
            with self.assertRaisesRegex(g.Refused, "changed while it was hashed"):
                g.preflight({"members": [m]}, self.read_set(), self.root, self.verdict)

    def test_preflight_refuses_an_in_place_write_during_credit(self):
        real = g.sha256_file
        target = self.path("inputs/of.npz")

        def write(path, like=None):
            got = real(path, like)
            if path == target:
                time.sleep(TICK)                                 # past the filesystem's timestamp tick (see TICK)
                os.chmod(target, 0o644)
                with open(target, "r+b") as fh:
                    fh.write(b"OF")
                os.chmod(target, 0o444)
            return got
        with mock.patch.object(g, "sha256_file", write):
            with self.assertRaisesRegex(g.Refused, "changed while it was credited"):
                self.census()

    def test_job_stale_rerun_json_refused(self):
        with open(os.path.join(self.d, "rerun-cpu-f4_x_half_s970000.json"), "w") as fh:
            json.dump({"schema": "ensemble-rerun/1", "pass": True, "n_checked": 1}, fh)
        with self.assertRaisesRegex(g.Refused, "exists before the run"):
            self.run_job(self.fake_run())

    def test_job_change_during_rerun_check_refused(self):
        def touch():
            os.utime(self.path("inputs/of.npz"), ns=(4, 4))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            self.run_job(self.fake_run(touch_rerun=touch))

    def test_job_takes_its_own_groups_producer_from_an_explicit_map(self):
        # read 1 of 7aef9bc9, finding 11: f0r4-1 unresolved (None) beside a valid f0r4-2 binds the f0r4-2 member
        self.assertEqual(self.run_job(self.fake_run(), pcmap={"f0r4-1": None, "f0r4-2": self.PC})["rerun"], "PASS")
        with self.assertRaisesRegex(g.Refused, "no producer commit"):
            self.run_job(self.fake_run(), pcmap={"f0r4-1": self.PC, "f0r4-2": None})
        m = dict(self.member(), pkey="f0r4-1")                  # the member moved to the other group: refused
        with self.assertRaisesRegex(g.Refused, "not its declared group 'f0r4-2'"):
            self.run_job(self.fake_run(), member=m, pcmap={"f0r4-1": self.PC, "f0r4-2": self.PC})

    def test_job_needs_the_tables_producer(self):
        with self.assertRaisesRegex(g.Refused, "no producer commit"):
            self.run_job(self.fake_run(), table_pc=None)
        with self.assertRaisesRegex(g.Refused, "is not the table's"):
            self.run_job(self.fake_run(), producer="/pw/producer-" + "b" * 40)

    def fake_run(self, rc=0, rerun_rc=0, passed=True, n=1, schema="ensemble-rerun/1", touch=None, touch_rerun=None):
        calls = []

        def run(cmd, cwd=None):
            calls.append(cmd)
            if "rerun-check" in cmd:
                if touch_rerun:
                    touch_rerun()
                out = cmd[cmd.index("--out") + 1]
                with open(out, "w") as fh:
                    json.dump({"schema": schema, "pass": passed, "n_checked": n}, fh)
                return mock.Mock(returncode=rerun_rc)
            if touch:
                touch()
            return mock.Mock(returncode=rc)
        run.calls = calls
        return run

    def test_job_pass(self):
        run = self.fake_run()
        res = self.run_job(run)
        self.assertEqual(res["rerun"], "PASS")
        self.assertEqual(run.calls[0][:8], g.SRUN)
        self.assertIn(os.path.join(self.d, "out-cpu-f4_x_half_s970000"), run.calls[0])
        run2 = self.fake_run()
        os.rename(os.path.join(self.d, "out-cpu-f4_x_half_s970000"), os.path.join(self.d, "out-a"))
        os.remove(os.path.join(self.d, "rerun-cpu-f4_x_half_s970000.json"))
        os.remove(os.path.join(self.d, "manifest-cpu-f4_x_half_s970000.tsv"))
        self.assertEqual(self.run_job(run2, in_step=True)["rerun"], "PASS")    # inside the pack's own srun step
        self.assertEqual(run2.calls[0][0], sys.executable)
        self.assertNotIn("srun", run2.calls[0])
        self.assertIn("/pw/producer-" + "a" * 40, run.calls[0])
        rc = run.calls[1]
        self.assertEqual(rc[rc.index("--saved") + 1], os.path.dirname(self.ref))
        with open(rc[rc.index("--manifest") + 1]) as fh:
            self.assertEqual(fh.read(), f"f4_x_half_s970000.npz\t{self.files['f0b/runs/f4_x_half_s970000.npz']}\n")

    def test_job_fail_modes(self):
        for kw in ({"rc": 1}, {"rerun_rc": 1}, {"passed": False}, {"n": 0}, {"n": True}, {"schema": "other/1"}):
            sub = tmpdir("f0gj-")
            self.d, keep = sub, self.d
            try:
                self.assertEqual(self.run_job(self.fake_run(**kw))["rerun"], "FAIL", kw)
            finally:
                self.d = keep
                shutil.rmtree(sub, ignore_errors=True)

    def test_job_out_must_be_fresh(self):
        os.mkdir(os.path.join(self.d, "out-cpu-f4_x_half_s970000"))
        with self.assertRaises(FileExistsError):
            self.run_job(self.fake_run())

    def test_job_input_changed_during_run_refused(self):
        def touch():
            os.utime(self.path("inputs/of.npz"), ns=(2, 2))
        with self.assertRaisesRegex(g.Refused, "changed since the census"):
            self.run_job(self.fake_run(touch=touch))

    def test_job_bad_pool(self):
        with mock.patch.object(g, "check_member", lambda *a, **k: None):
            with self.assertRaisesRegex(g.Refused, "pool"):
                g.job({}, {}, self.member(), "knl", self.d, self.d, "/p", run=self.fake_run())


class Producers(unittest.TestCase):
    """resolve_producers.py on row 1's committed reference metas (w_truth_meta.json, job 58891652)."""

    @classmethod
    def setUpClass(cls):
        import resolve_producers as rp
        cls.rp = rp
        with open(os.path.join(REPO, mk.THREADS_EVIDENCE), encoding="utf-8") as fh:
            d = json.load(fh)
        cls.rows = [{"name": k, "class": "f0r1", "pass": True, "code_sha256": json.loads(v["meta"])["code_sha256"]}
                    for k, v in d.items()]
        cls.lines = cls.pf(cls.rows)

    def cr(self, lines):
        return self.rp.class_records(lines, expected={"f0r1": len(self.rows)})

    def test_every_reference_once(self):
        with self.assertRaisesRegex(self.rp.Refused, "rows per class"):
            self.rp.class_records(self.lines)                    # the CLI default wants all 222
        with self.assertRaisesRegex(self.rp.Refused, "rows per class"):
            self.cr(self.pf(self.rows[:1]))
        with self.assertRaisesRegex(self.rp.Refused, "appears twice"):
            self.cr(self.pf(self.rows + self.rows[:1]))

    @staticmethod
    def pf(rows, verdict="PASS"):
        return [json.dumps(r) for r in rows] + [json.dumps({"postfetch": verdict, "n": len(rows),
                                                              "failed": sum(not r.get("pass") for r in rows)})]

    def test_row1_resolves_and_every_file_matches(self):
        recs = self.cr(self.lines)
        r = self.rp.resolve(REPO, "HEAD", recs["f0r1"])
        c = r["producer_commit"]
        names = SHOW(REPO, c, "").decode() if False else subprocess.run(
            ["git", "-C", REPO, "ls-tree", "-r", "--name-only", c], capture_output=True).stdout.decode().splitlines()
        for key, want in recs["f0r1"].items():
            hits = [n for n in names if n.rsplit("/", 1)[-1] == key]
            self.assertEqual(len(hits), 1, key)
            self.assertEqual(sha(SHOW(REPO, c, hits[0])), want, key)
        self.assertEqual(c, "700797e3623f85611975fe2e8981915ff22ddbf0")

    def test_refusals(self):
        with self.assertRaisesRegex(self.rp.Refused, "not PASS"):
            self.cr(self.pf(self.rows, "FAIL"))
        with self.assertRaisesRegex(self.rp.Refused, "end with its verdict"):
            self.cr(self.lines[:-1])
        with self.assertRaisesRegex(self.rp.Refused, "does not count"):
            self.cr([json.dumps({"postfetch": "PASS"})])
        with self.assertRaisesRegex(self.rp.Refused, "does not count"):
            self.cr(self.lines[1:])
        failed = [dict(self.rows[0], **{"pass": False})] + self.rows[1:]
        with self.assertRaisesRegex(self.rp.Refused, "did not pass"):
            self.cr([json.dumps(r) for r in failed] + [json.dumps({"postfetch": "PASS", "n": len(failed),
                                                                                  "failed": 0})])
        for extra in ({"s5n_pseudo.py": "0" * 64}, {"note": "other"}):
            two = dict(self.rows[0], name="other", code_sha256=dict(self.rows[0]["code_sha256"], **extra))
            with self.assertRaisesRegex(self.rp.Refused, "different code records"):
                self.cr(self.pf([two] + self.rows))
        with self.assertRaisesRegex(self.rp.Refused, "no first-parent commit"):
            self.rp.resolve(REPO, "HEAD", {"s5n_pseudo.py": "0" * 64})


class DeclaredGroups(unittest.TestCase):
    """f0_gates.SPLITS / GROUP_N: the ONE declaration of the producer groups (read 1 of 7aef9bc9, findings 1, 7, 11)."""

    # DIR-RULING-F0R4-TWO-PRODUCERS-1217, written out here independently of SPLITS: the 16 s3r F4 half members
    F0R4_1 = sorted(f"f4_{n}_half_s{s}" for n in ("genie_cv", "genie_mec", "gibuu_cv", "mnvtune")
                    for s in (970000, 970001, 970002, 970003))

    def table(self):
        with open(TABLE, encoding="utf-8") as fh:
            return json.load(fh)

    def test_the_declaration_is_the_rulings_roster(self):
        self.assertEqual(sorted(g.SPLITS), ["f0r4"])
        self.assertEqual(sorted(g.SPLITS["f0r4"]), ["f0r4-1"])
        self.assertEqual(sorted(g.SPLITS["f0r4"]["f0r4-1"]), self.F0R4_1)
        self.assertEqual(g.GROUP_N, {"f0r1": 120, "f0r2": 20, "f0r3": 2, "f0r4-1": 16, "f0r4-2": 64})
        t = self.table()
        f4 = sorted(m["name"] for m in t["members"] if m["class"] == "f0r4")
        self.assertTrue(set(self.F0R4_1) <= set(f4))
        self.assertEqual({m["name"]: m["pkey"] for m in t["members"]},
                         {m["name"]: ("f0r4-1" if m["name"] in self.F0R4_1 else "f0r4-2" if m["class"] == "f0r4"
                                      else m["class"]) for m in t["members"]})
        self.assertEqual(g.roster(t), 222)

    def test_the_resolver_and_the_generator_use_the_same_declaration(self):
        import resolve_producers as rp
        self.assertIs(rp.SPLITS, g.SPLITS)
        self.assertIs(rp.EXPECTED, g.GROUP_N)
        self.assertIs(mk.f0_gates, g)

    def test_the_roster_refuses_an_incomplete_or_regrouped_table(self):
        t = self.table()
        ms = t["members"]
        f41 = next(i for i, m in enumerate(ms) if m["pkey"] == "f0r4-1")
        f42 = next(i for i, m in enumerate(ms) if m["pkey"] == "f0r4-2")
        for edit, why in ((lambda x: x.pop(0), "f0r1 has 119 members"),
                          (lambda x: x.append(dict(x[0])), "names are not distinct"),
                          (lambda x: x[f41].update(pkey="f0r4-2"), "not its declared group 'f0r4-1'"),
                          (lambda x: x[f42].update(pkey="f0r4-1"), "not its declared group 'f0r4-2'"),
                          (lambda x: x[f42].update(pkey="f0r4-3"), "not its declared group 'f0r4-2'")):
            with self.subTest(why=why):
                c = json.loads(json.dumps(t))
                edit(c["members"])
                with self.assertRaisesRegex(g.Refused, why):
                    g.roster(c)
        c = json.loads(json.dumps(t))                           # 222 rows, a group count off: refused
        with mock.patch.dict(g.GROUP_N, {"f0r4-1": 15, "f0r4-2": 65}):
            with self.assertRaisesRegex(g.Refused, "members per producer group"):
                g.roster(c)

    def test_the_generator_refuses_a_producers_file_that_moves_a_member(self):
        names = {m["name"]: m["class"] for m in self.table()["members"]}
        groups = {}
        for n, c in names.items():
            k = g.group_of(c, n)
            groups.setdefault(k, {"class": c, "producer_commit": "a" * 40, "members": []})["members"].append(n)
        ok = {"schema": "f0-producers/2", "groups": groups}
        moved = json.loads(json.dumps(ok))
        x = moved["groups"]["f0r4-1"]["members"].pop()
        moved["groups"]["f0r4-2"]["members"].append(x)
        done = subprocess.CompletedProcess([], 0, b"", b"")
        for doc, why in ((ok, None), (moved, f"f0r4-2 names {x}, whose declared group is f0r4-1")):
            with self.subTest(why=why), mock.patch.object(mk.subprocess, "run", lambda *a, **k: done), \
                    mock.patch.object(mk, "show", lambda *a: json.dumps(doc)):
                if why is None:
                    pk, pcs = mk.producers("/nonexistent", "c" * 40, names)
                    self.assertEqual(sorted(pcs), sorted(g.GROUP_N))
                    self.assertEqual(pk[self.F0R4_1[0]], "f0r4-1")
                else:
                    with self.assertRaisesRegex(mk.Refused if hasattr(mk, "Refused") else Exception, why):
                        mk.producers("/nonexistent", "c" * 40, names)

    def test_two_records_split_by_the_declaration_resolve_and_one_group_with_two_refuses(self):
        import resolve_producers as rp
        r1 = {"a.py": "1" * 64}
        r2 = {"a.py": "2" * 64}

        def lines(rows):
            return [json.dumps(r) for r in rows] + [json.dumps({"postfetch": "PASS", "n": len(rows), "failed": 0})]
        rows = [{"name": n, "class": "f0r4", "pass": True, "code_sha256": r1} for n in self.F0R4_1[:2]]
        rows += [{"name": f"f4_s3v_{i}", "class": "f0r4", "pass": True, "code_sha256": r2} for i in range(2)]
        recs = rp.class_records(lines(rows), expected={"f0r4-1": 2, "f0r4-2": 2})
        self.assertEqual(recs, {"f0r4-1": r1, "f0r4-2": r2})
        rows[1]["code_sha256"] = r2                             # two records inside f0r4-1
        with self.assertRaisesRegex(rp.Refused, "f0r4-1: members carry different code records"):
            rp.class_records(lines(rows), expected={"f0r4-1": 2, "f0r4-2": 2})

    def test_the_resolver_reads_the_committed_login_transcript(self):
        # read 1 of 7aef9bc9, finding 6: the s.out as committed, or the block alone; anything else refuses
        import resolve_producers as rp
        block = ['{"name": "x"}', '{"postfetch": "PASS", "n": 1, "failed": 0}']
        tr = "\n".join(["start", "table 9f tables/f0-members.json", *block, "postfetch rc=0", "POSTFETCH PASS PW=x"])
        self.assertEqual(rp.postfetch_lines(tr), block)
        self.assertEqual(rp.postfetch_lines("\n" + "\n".join(block) + "\n"), ["", *block])
        for bad, why in ((tr.replace("postfetch rc=0", "postfetch rc=3"), "is not postfetch rc=0"),
                         (tr.replace("table 9f", "tables 9f"), "'table ': 0"),
                         (tr + "\ntable again", "'table ': 2"),
                         (tr + "\npostfetch rc=0", "'postfetch rc=': 2"),
                         ("postfetch rc=0\ntable x\n" + block[0], "does not hold ONE")):
            with self.subTest(why=why), self.assertRaisesRegex(rp.Refused, why):
                rp.postfetch_lines(bad)

    def test_the_resolver_type_checks_a_row_before_using_it(self):
        # read 1 of 7aef9bc9, finding 9: a row that is not an object, or a non-string name, refuses (no TypeError)
        import resolve_producers as rp
        for row in ([1], {"class": "f0r1", "name": ["x"], "pass": True, "code_sha256": {"a.py": "1" * 64}}, "x"):
            with self.subTest(row=row), self.assertRaises(rp.Refused):
                rp.class_records([json.dumps(row), json.dumps({"postfetch": "PASS", "n": 1, "failed": 0})],
                                 expected={"f0r1": 1})


class ProducersToyRepo(unittest.TestCase):
    """resolve() on a small first-parent history: a rename, a gap, and the earliest commit."""

    def setUp(self):
        import resolve_producers as rp
        self.rp = rp
        self.d = tmpdir("f0gr-")
        self.c = []
        self.git("init", "-q", "-b", "main")

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def git(self, *a):
        env = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_AUTHOR_EMAIL="t@t", GIT_COMMITTER_NAME="t",
                   GIT_COMMITTER_EMAIL="t@t", GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
        return subprocess.run(["git", "-C", self.d, *a], check=True, capture_output=True, env=env).stdout.decode()

    def commit(self, files, mv=None):
        if mv:
            os.makedirs(os.path.join(self.d, os.path.dirname(mv[1])), exist_ok=True)
            self.git("mv", *mv)
        for rel, data in files.items():
            p = os.path.join(self.d, rel)
            os.makedirs(os.path.dirname(p), exist_ok=True)
            with open(p, "wb") as fh:
                fh.write(data)
            self.git("add", rel)
        self.git("commit", "-q", "-m", str(len(self.c)))
        self.c.append(self.git("rev-parse", "HEAD").strip())

    def test_rename_does_not_carry_an_old_digest_forward(self):
        self.commit({"a/foo.py": b"X", "bar.py": b"Z0"})
        self.commit({}, mv=("a/foo.py", "b/foo.py"))
        self.commit({"b/foo.py": b"Y", "bar.py": b"Z"})
        with self.assertRaises(self.rp.Refused):
            self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X"), "bar.py": sha(b"Z")})

    def test_run_stops_at_a_commit_that_fails_whole(self):
        self.commit({"foo.py": b"X"})
        self.commit({"sub/foo.py": b"X"})                     # B: two foo.py, the original still X
        self.commit({}, mv=("sub/foo.py", "sub/bar.py"))
        r = self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X")})
        self.assertEqual((r["producer_commit"], r["interval"], r["n_commits"]), (self.c[0], [self.c[0], self.c[0]], 1))

    def test_rename_ends_the_old_paths_interval(self):
        self.commit({"a/foo.py": b"X"})
        self.commit({}, mv=("a/foo.py", "b/foo.py"))           # still X, new path
        self.commit({"b/foo.py": b"Y"})
        r = self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X")})
        self.assertEqual((r["producer_commit"], r["interval"], r["n_commits"]), (self.c[0], self.c[:2], 2))
        self.assertEqual(r["n_nominated"], 2)                  # with rename detection, a/foo.py's X would run on to C

    def test_gap_ends_the_interval(self):
        self.commit({"foo.py": b"X"})
        self.commit({"foo.py": b"Y"})
        self.commit({"foo.py": b"X"})
        r = self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X")})
        self.assertEqual((r["producer_commit"], r["interval"], r["n_commits"]), (self.c[0], [self.c[0], self.c[0]], 1))

    def test_two_files_with_one_basename_skip_to_the_next_commit(self):
        self.commit({"a/foo.py": b"X", "b/foo.py": b"X"})
        self.commit({"bar.py": b"1"}, mv=("b/foo.py", "c/other.py"))
        r = self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X")})
        self.assertEqual(r["producer_commit"], self.c[1])
        self.assertEqual(r["lineage"], "first-parent")

    # ---- DIR-RULING-F0-RESOLVER-LINEAGE-1217: the ancestor fallback, only when no first-parent commit holds the record
    def branch(self, name, at):
        self.git("checkout", "-q", "-b", name, at)

    def merge(self, name):
        self.git("checkout", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", f"merge {name}", name)
        self.c.append(self.git("rev-parse", "HEAD").strip())

    def test_a_record_held_only_on_a_merged_branch_resolves_to_its_earliest_commit(self):
        self.commit({"foo.py": b"Y", "bar.py": b"B"})                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1: the record first holds
        self.commit({}, mv=("foo.py", "lib/foo.py"))                         # c2: touches foo.py, still holds
        self.commit({"lib/foo.py": b"Z"})                                     # c3: no longer
        self.git("checkout", "-q", "main")
        self.commit({"other.txt": b"1"})                                      # c4 (main)
        self.merge("side")                                                    # c5: the merge
        r = self.rp.resolve(self.d, "main", {"foo.py": sha(b"X"), "bar.py": sha(b"B")})
        self.assertEqual((r["producer_commit"], r["interval"], r["n_commits"]), (self.c[1], [self.c[1], self.c[2]], 2))
        self.assertEqual((r["lineage"], r["merge"]), ("second-parent", self.c[5]))
        self.assertIn("no first-parent commit", r["first_parent"])
        self.assertEqual(r["n_nominated"], 3)                                 # c1, c2, c3 touch a foo.py off main's line

    def test_a_branch_that_never_reached_ref_is_not_a_candidate(self):
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1: holds, but is never merged
        self.git("checkout", "-q", "main")
        self.commit({"other.txt": b"1"})                                      # c2 (main)
        with self.assertRaisesRegex(self.rp.Refused, "no ancestor of main holds the whole record"):
            self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})
        self.assertEqual(self.rp.resolve(self.d, "side", {"foo.py": sha(b"X")})["producer_commit"], self.c[1])

    def test_two_disjoint_intervals_on_one_branch_line_stop(self):
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1 holds
        self.commit({"foo.py": b"W"})                                         # c2 fails
        self.commit({"foo.py": b"X"})                                         # c3 holds again
        self.commit({"foo.py": b"V"})                                         # c4
        self.merge("side")
        with self.assertRaisesRegex(self.rp.Refused, "two disjoint intervals"):
            self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})

    def test_a_record_held_on_two_merged_branches_is_ambiguous(self):
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("a", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1 holds (branch a)
        self.commit({"foo.py": b"W"})                                         # c2
        self.merge("a")                                                       # c3
        self.branch("b", self.c[3])
        self.commit({"foo.py": b"X"})                                         # c4 holds (branch b)
        self.commit({"foo.py": b"V"})                                         # c5
        self.merge("b")                                                       # c6
        with self.assertRaisesRegex(self.rp.Refused, "outside .* interval: ambiguous"):
            self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})

    # ---- read 1 of 7aef9bc9 (findings 3, 4, 5)
    def test_a_branch_that_restores_the_bytes_before_its_merge_is_still_a_candidate(self):
        # the merge leaves foo.py as main had it, so history simplification would drop the branch (--full-history)
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1 holds
        self.commit({"foo.py": b"Y"})                                         # c2 restores main's bytes
        self.git("checkout", "-q", "main")
        self.commit({"other.txt": b"1"})                                      # c3 (main)
        self.merge("side")                                                    # c4
        r = self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})
        self.assertEqual((r["producer_commit"], r["interval"], r["lineage"], r["merge"]),
                         (self.c[1], [self.c[1], self.c[1]], "second-parent", self.c[4]))

    def test_a_producer_behind_a_nested_merge_stops(self):
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"bar.txt": b"1"})                                        # c1 (side)
        self.branch("inner", self.c[1])
        self.commit({"foo.py": b"X"})                                         # c2 (inner) holds
        self.commit({"foo.py": b"W"})                                         # c3 (inner)
        self.git("checkout", "-q", "side")
        self.commit({"bar.txt": b"2"})                                        # c4 (side)
        self.git("merge", "-q", "--no-ff", "-m", "merge inner", "inner")      # nested merge on side
        self.merge("side")
        with self.assertRaisesRegex(self.rp.Refused, "is not on the first-parent line"):
            self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})

    def test_a_producer_at_the_side_tip_resolves(self):
        # the old empty-chain path: the producer IS the merge's second parent
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("side", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1 holds, the side tip
        self.git("checkout", "-q", "main")
        self.commit({"foo.py": b"Z"})                                         # c2 (main)
        self.git("merge", "-q", "--no-ff", "-s", "ours", "-m", "merge side", "side")   # main keeps Z
        self.c.append(self.git("rev-parse", "HEAD").strip())                  # c3
        r = self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})
        self.assertEqual((r["producer_commit"], r["interval"], r["merge"]), (self.c[1], [self.c[1], self.c[1]], self.c[3]))

    def test_an_octopus_merge_stops(self):
        self.commit({"foo.py": b"Y"})                                         # c0 (main)
        self.branch("a", self.c[0])
        self.commit({"foo.py": b"X"})                                         # c1 holds (a)
        self.commit({"foo.py": b"W"})                                         # c2 (a)
        self.branch("b", self.c[0])
        self.commit({"b.txt": b"1"})                                          # c3 (b)
        self.git("checkout", "-q", "main")
        self.commit({"m.txt": b"1"})                                          # c4 (main)
        self.git("merge", "-q", "--no-ff", "-s", "ours", "-m", "octopus", "a", "b")
        with self.assertRaisesRegex(self.rp.Refused, "with 3 parents, not a two-parent merge"):
            self.rp.resolve(self.d, "main", {"foo.py": sha(b"X")})

    def test_a_path_git_would_quote_is_read_as_its_bytes(self):
        # -z: a tab in a directory name; quoted output would hide this second foo.py (two files, one basename)
        self.commit({"a\tb/foo.py": b"X", "foo.py": b"X"})
        self.commit({"bar.py": b"1"}, mv=("a\tb/foo.py", "c/other.py"))
        r = self.rp.resolve(self.d, "HEAD", {"foo.py": sha(b"X")})
        self.assertEqual(r["producer_commit"], self.c[1])
        self.assertEqual([p for p in self.rp.tree_paths(self.d, self.c[0]) if "\t" in p], ["a\tb/foo.py"])


if __name__ == "__main__":
    unittest.main(verbosity=1)
