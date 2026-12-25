"""The rows 5-6 member table: against the committed records, against rows 1-4's own builder, and with planted faults.
    python3 -B tests/test_make_rows56_tables.py"""
import contextlib
import io
import json
import os
import random
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG))
import make_rows56_tables as M  # noqa: E402

T = M.T
REPO = subprocess.run(["git", "-C", str(PKG), "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
HEAD = subprocess.run(["git", "-C", REPO, "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
SHOW = T.show


class Table(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.files = M.build(REPO, HEAD)
        cls.doc = json.loads(cls.files["rows56-groups.json"])
        cls.rows = M.read_members(cls.files["rows56-members.tsv"])

    def test_the_committed_tables_are_these(self):
        for name, text in self.files.items():
            self.assertEqual((PKG / "tables" / name).read_text(), text, name)

    def test_every_retained_reference_once_with_its_own_digest(self):
        sums = [ln.split("  ", 1) for ln in SHOW(REPO, HEAD, T.SRC["f0b_sums"]).decode().splitlines()][142:8465]
        got = [(x["reference"]["sha256"], x["reference"]["original"]) for x in (M.expand(self.doc, r) for r in self.rows)]
        self.assertEqual(got, [tuple(x) for x in sums])
        self.assertEqual({c: sum(self.doc["groups"][r["group"]]["class"] == c for r in self.rows) for c in ("f0r5", "f0r6")}, {"f0r5": 7176, "f0r6": 1147})
        self.assertEqual({g: d["n_members"] for g, d in self.doc["groups"].items()},
                         {g: sum(r["group"] == g for r in self.rows) for g in self.doc["groups"]})
        self.assertEqual(self.doc["producer_commit"], {"f0r5": None, "f0r6": None})

    def test_expand_agrees_with_the_rows_1_to_4_builder(self):
        """make_f0_tables.seed_lines finds a member's line and cuts it by its own code: the argv must be the same."""
        prot = SHOW(REPO, HEAD, T.SRC["prot"]).decode().split()
        rng, by = random.Random(56), {}
        for r in self.rows:
            by.setdefault(r["group"], []).append(r)
        staged = {r[0]: {"read_from": r[1], "sha256": r[2]} for r in T.tsv(SHOW(REPO, HEAD, T.SRC["read_set"]), ["protected_original", "read_from", "sha256", "bytes"])}
        ctx = {"staged": staged, "inplace": {}, "repo_sha": lambda p: "x"}
        for g, rows in by.items():
            for r in (rows[0], rows[-1], *rng.sample(rows, 3)):
                m = M.expand(self.doc, r)
                spec = {"writer": "s5p_nullexp", "tables": ((r["table"], None),)}
                with mock.patch.dict(T.SRC, {r["table"]: M.S5P + r["table"]}):
                    pairs, src = T.seed_lines(m["class"], spec, {r["table"]: SHOW(REPO, HEAD, M.S5P + r["table"])}, {"original": m["reference"]["original"]})
                self.assertEqual((src["table"], src["line"]), (m["source"]["table"], m["source"]["line"]))
                pairs, _ = T.map_reads(pairs, ctx, r["name"])
                self.assertEqual(m["argv"][m["argv"].index("--") + 1:], T.flat(pairs))
                self.assertEqual(m["argv"][m["argv"].index("--code-reference") + 1], m["reference"]["staged"])
                self.assertFalse(T.fence(m["argv"], prot) or T.odd_paths(m["argv"]))
                self.assertFalse([t for t in m["argv"] if "{" in t and t not in (T.OUT, T.PRODUCER)])

    def test_no_new_input(self):
        """Every file a member opens is staged or in place for rows 1-4 already, or is in the repo."""
        known = {(r["path"], r["kind"], r.get("sha256")) for m in json.loads((PKG.parent / "f0-20261213/gates/tables/f0-members.json").read_text())["members"]
                 for r in m["reads"] if m["class"] == "f0r4" and (r["kind"] != "indirect" or r["opened"])}
        for g in self.doc["groups"].values():
            for r in g["reads"]:
                if r["kind"] in ("staged", "staged-dir", "inplace") or r.get("opened"):
                    self.assertIn((r["path"], r["kind"], r.get("sha256")), known)

    def test_a_stale_table_fails_the_check(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for n, t in self.files.items():
                Path(d, n).write_text(t)
            for want in (0, 1):
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(M.main(["--repo", REPO, "--commit", HEAD, "--out", d, "--check"]), want)
                p = Path(d, "rows56-members.tsv")
                p.write_text(p.read_text().replace("1220000", "1220001", 1))


class Faults(unittest.TestCase):
    CAL, POW = M.S5P + "cal-GiBUU_2019-b3.tsv", M.S5P + "pow-P2_a1.0.tsv"

    def refused(self, path, change, why):
        def show(repo, commit, p):
            b = SHOW(repo, commit, p)
            if p == path:
                new = change(b.decode())
                self.assertNotEqual(new, b.decode())
                return new.encode()
            return b
        with mock.patch.object(T, "show", show), self.assertRaisesRegex(M.Refused, why):
            M.build(REPO, HEAD)

    def test_task_lines(self):
        drop = lambda s: "\n".join(x for i, x in enumerate(s.split("\n")) if i != 1)  # noqa: E731
        twice = lambda s: s + s.split("\n")[1] + "\n"  # noqa: E731
        self.refused(self.CAL, drop, "no task line makes it")
        self.refused(self.CAL, twice, "a second line for")
        self.refused(self.CAL, lambda s: s.replace("--threads\t32", "--threads\t16", 1), "--threads is not 32")
        self.refused(self.CAL, lambda s: s.replace("--iters\t5", "--iters\t4", 1), "two different commands")
        self.refused(self.POW, lambda s: s.replace("--iters\t5", "--iters\t4"), "options outside VARY")
        self.refused(self.POW, lambda s: s.replace("--config", "--no-nuisance\t--config", 1), "nuisance draw")
        self.refused(self.POW, lambda s: s.replace("altR/p2r", "altR/p9r"), "git show")
        self.refused(self.POW, lambda s: s.replace("s5p_nullexp.py", "s5n_pseudo.py", 1), "not an s5p_nullexp.py line")

    def test_paths(self):
        self.refused(self.POW, lambda s: s.replace("/bank_detector", "/bank_other"), "options outside VARY")
        self.refused(self.POW, lambda s: s.replace("docs/orchestration/state/s5p/ratios/altR/", "/pscratch/sd/j/josephrb/altR/"), "neither staged nor in place")
        null = "docs/orchestration/state/s5p/ratios/nullsF/null-gibuu_cv-F.json"
        self.refused(null, lambda s: s.replace("rho-gibuu_cv-F.npz", "rho-other.npz"), "not in place")
        prot = SHOW(REPO, HEAD, T.SRC["prot"]).decode().split()[0]
        self.refused(null, lambda s: s.replace("/pscratch/sd/j/josephrb/s5p-20260926/gen5d_fluxfix/", prot + "/"), "odd or protected")

    def test_records(self):
        sums, one = T.SRC["f0b_sums"], "runs/prod/pow/P2_a1.0/pow_P2_a1.0_s"
        self.refused(sums, lambda s: s + "x  y\n", "07d248ef")
        self.refused(sums, lambda s: ("0" if s[0] != "0" else "1") + s[1:], "07d248ef")
        self.refused(M.HTAR, lambda s: s.replace(one, "gone/x_s"), "no size")
        self.refused(T.SRC["inplace"], lambda s: s + "\n", "re-scope")

    def test_an_argv_with_an_odd_or_protected_path(self):
        """map_reads refuses such paths first, so the last look at the whole argv is tested by itself."""
        for name in ("odd_paths", "fence"):
            with mock.patch.object(T, name, lambda *a: ["/x"]), self.assertRaisesRegex(M.Refused, "odd paths"):
                M.build(REPO, HEAD)

    def test_the_producers_file(self):
        good = {"schema": "f0-rows56-producers/1", "classes": {c: {"producer_commit": M.PRODUCER, "n_members": M.CLASSES[c]["n"]} for c in M.CLASSES}}
        self.assertEqual(M.producers(json.dumps(good)), {"f0r5": M.PRODUCER, "f0r6": M.PRODUCER})
        for c in M.CLASSES:
            for k, v in (("producer_commit", "a" * 40), ("n_members", M.CLASSES[c]["n"] - 1)):
                bad = json.loads(json.dumps(good))
                bad["classes"][c][k] = v
                with self.assertRaisesRegex(M.Refused, "members at"):
                    M.producers(json.dumps(bad))
        for bad in (good | {"schema": "x"}, good | {"classes": {"f0r5": good["classes"]["f0r5"]}}):
            with self.assertRaisesRegex(M.Refused, "for both rows"):
                M.producers(json.dumps(bad))

    def test_a_reference_listed_twice(self):
        """The manifest is pinned, so this plant lifts the pin: the distinct-name check stands on its own."""
        def show(repo, commit, p):
            b = SHOW(repo, commit, p)
            if p == T.SRC["f0b_sums"]:
                x = b.decode().split("\n")
                x[8000] = x[8001]
                b = "\n".join(x).encode()
            return b
        with mock.patch.object(T, "show", show), mock.patch.object(T, "F0B_SHA", ""), self.assertRaisesRegex(M.Refused, "second member"):
            M.build(REPO, HEAD)


if __name__ == "__main__":
    os.chdir(REPO)
    unittest.main()
