#!/usr/bin/env python3
"""check_batch_tables.py on tables built HERE, from the frozen rosters: neither the checker nor this file uses the tables' generator.
Run: python3 -B tests/test_check_batch_tables.py"""
import copy
import hashlib
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_batch_tables", PKG / "check_batch_tables.py")
C = importlib.util.module_from_spec(spec)
spec.loader.exec_module(C)
ROOT = PKG.parents[6]
NPZ, BKG = "/pscratch/sd/j/josephrb/eav139-b1-run2/out/of_inputs_5d_v2.npz", "/pscratch/sd/j/josephrb/eav139-u1a/lane4/out/bkg/bkg_dump.npz"
SN, SB = "3fcf34c28da5c79ed174a87b2e4342a37d448c64721712c09333402e7685aa0f", "d1ea28f5b593bf1fe2682c47b5fe76a26cb0a9898c422fbf58d19a2df7f6500a"
TMPL = ["--npz", NPZ, "--bkg", BKG, "--expect-npz-sha256", SN, "--expect-bkg-sha256", SB, "--config", "R", "--iters", "5", "--construction", "data",
        "--pairs={PAIR}", "--tag", "data", "--threads", "32", "--out", "$OUT/product"]
CODE = {"nd-unfolding/a.py": b"a\n", "nd-unfolding/b.py": b"b\n"}
FETCH, FIX = f"{C.ENS}/run/fetch/s.out", f"{C.ENS}/fix.json"
P2 = "a" * 40
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
dump = lambda x: (json.dumps(x, indent=1, sort_keys=True) + "\n").encode()  # noqa: E731


def base_files():
    rosters = [f"{C.TABLES}/rosters/{v[2]}" for v in C.BATCHES.values()]
    files = {p: (ROOT / p).read_bytes() for p in [*rosters, C.INPUTS[0], C.RELEASE[0]]}
    return {**files, C.TEMPLATE[0]: json.dumps(TMPL, separators=(",", ":")).encode(), FETCH: b"a fetch\n", FIX: b"{}\n"}


def tables(files, producer=P2):
    out, code = {}, {p: sha(b) for p, b in CODE.items()}
    done, dsha = "/pscratch/x/ensemble_data.done", "1" * 64
    for cls, (lo, hi, rname, rsha) in C.BATCHES.items():
        rpath = f"{C.TABLES}/rosters/{rname}"
        rows = [r.split("\t") for r in files[rpath].decode().splitlines()[2:]]
        members = []
        for b, row in zip(range(lo, hi + 1), rows):
            n = f"data_b{b}_j{100 + b}"
            cmd = ["{W}/run.py", "--fix-files", f"{{W}}/{FIX}", "--expect-fix-files-sha256", sha(files[FIX]), "--", "--writer", "s5p_numerics",
                   "--argv-json", f"{{ARGV}}/{n}.argv.json", "--table", "{TABLE}", "--out", "{OUT}", "--out-root", "{ROOT}", "--definition", "139",
                   "--input-manifest", f"{{W}}/{C.INPUTS[0]}", "--expect-input-manifest-sha256", C.INPUTS[1], "--validation", done,
                   "--expect-validation-sha256", dsha, "--roster", f"{{W}}/{rpath}", "--expect-roster-sha256", rsha,
                   "--input-root", NPZ.rsplit("/", 1)[0], "--input-root", BKG.rsplit("/", 1)[0]]
            members.append({"name": n, "stem": n, "pair": f"{b}:{100 + b}", "writer": "s5p_numerics", "cmd": cmd, "task_argv_sha256": row[4],
                            "reads": {NPZ: SN, BKG: SB}, "code_sha256": dict(code), "producer_commit": producer, "validation": "setA",
                            "inputs_sha256": {rpath: rsha, C.INPUTS[0]: C.INPUTS[1], C.TEMPLATE[0]: C.TEMPLATE[1], FIX: sha(files[FIX])}})
        out[cls] = {"class": cls, "roster": {"path": rpath, "sha256": rsha}, "input_manifest": {"path": C.INPUTS[0], "sha256": C.INPUTS[1]},
                    "argv_template": {"path": C.TEMPLATE[0], "sha256": C.TEMPLATE[1]}, "producer_commit": producer, "fix": {"path": FIX, "sha256": sha(files[FIX])},
                    "input_roots": [NPZ.rsplit("/", 1)[0], BKG.rsplit("/", 1)[0]],
                    "validations": {"setA": {"done": done, "sha256": dsha, "executed": dict(code), "fetch": FETCH, "fetch_sha256": sha(files[FETCH])}},
                    "table": {"cmd": ["{W}/make.py", "--argv-json", f"{{ARGV}}/data_b{lo}_j{100 + lo}.argv.json"]}, "members": members}
    return out


def committed(files, tabs):
    raw = {f"{C.TABLES}/arrays-a-{c}.json": dump(t) for c, t in tabs.items()}
    return {**files, **raw, f"{C.TABLES}/SHA256SUMS": "".join(f"{sha(b)}  {p.rsplit('/', 1)[1]}\n" for p, b in raw.items()).encode()}


FILES = base_files()
TABS = tables(FILES)


def run(files):
    return C.check(lambda p, rev=None: CODE[p] if rev == P2 else files[p])


class Check(unittest.TestCase):
    def bad(self, text, change, files=None):
        """``change(tables)`` must stop the check with a message holding ``text``."""
        tabs = {c: {**copy.deepcopy({k: v for k, v in t.items() if k != "members"}), "members": list(t["members"])} for c, t in TABS.items()}
        change(tabs)
        with self.assertRaises(C.Bad) as e:
            run(committed({**FILES, **(files or {})}, tabs))
        self.assertIn(text, str(e.exception))
        return str(e.exception)

    def member(self, text, change, cls="setA139b3", i=5, name="data_b696_j796"):
        def f(tabs):
            m = tabs[cls]["members"][i] = copy.deepcopy(tabs[cls]["members"][i])
            change(m)
        self.assertTrue(self.bad(text, f).startswith(name + ":"))

    def test_good_tables_pass_and_print_one_row(self):
        lines = run(committed(FILES, TABS))
        self.assertEqual(lines[-1], "ALL PASS")
        row = json.loads(lines[lines.index("== THE ONE MEMBER ROW") + 1])
        self.assertEqual((row["name"], row["stem"], row["pair"], row["task_argv_sha256"]), ("<NAME>", "<NAME>", "<PAIR>", "<ARGV SHA256>"))
        self.assertNotRegex(json.dumps(row), r"b[0-9]+_j[0-9]+")

    def test_every_field_of_a_member_is_held(self):
        """Changing, removing or adding any one value anywhere in a row names that member."""
        def paths(x, at=()):
            for k, v in x.items() if isinstance(x, dict) else enumerate(x) if isinstance(x, list) else ():
                yield (*at, k)
                yield from paths(v, (*at, k))
        for path in paths(TABS["setA139b3"]["members"][5]):
            for drop in (False, True):
                def change(m):
                    for k in path[:-1]:
                        m = m[k]
                    if drop:
                        del m[path[-1]]
                    else:
                        m[path[-1]] = "wrong"
                with self.subTest(path=path, drop=drop):
                    if path == ("name",):
                        self.bad("wrong" if not drop else "None", lambda t: self._set(t, change))
                    else:
                        self.member("", change)
        self.member("extra", lambda m: m.update(extra=1))
        self.member("--threads", lambda m: m["cmd"].append("--threads"))

    def _set(self, tabs, change):
        m = tabs["setA139b3"]["members"][5] = copy.deepcopy(tabs["setA139b3"]["members"][5])
        change(m)

    def test_a_neighbours_values_are_caught(self):
        other = TABS["setA139b3"]["members"][6]
        for k in ("stem", "pair", "task_argv_sha256"):
            self.member("", lambda m: m.update({k: other[k]}))
        self.member("--argv-json", lambda m: m.update(cmd=list(other["cmd"])))
        self.member("--out is", lambda m: m["cmd"].__setitem__(m["cmd"].index("{OUT}"), "/pscratch/shared"))
        self.member("argv of its own", lambda m: m.update(producer_argv=TMPL))

    def test_missing_repeated_misplaced_and_reordered_members(self):
        self.bad("data_b696_j796: is missing from setA139b3", lambda t: t["setA139b3"]["members"].pop(5))
        self.bad("data_b696_j796: appears twice", lambda t: t["setA139b3"]["members"].insert(5, t["setA139b3"]["members"][5]))
        self.bad("data_b51_j151: is in setA139b3", lambda t: t["setA139b3"]["members"].append(t["setA139b2"]["members"][0]))

        def swap(t):
            m = t["setA139b4"]["members"]
            m[0], m[1] = m[1], m[0]
        self.bad("data_b1332_j1432: is out of order", swap)

    def test_a_whole_batch_that_differs_is_named(self):
        def f(t):
            t["setA139b2"]["members"] = [{**m, "dtype": "float64"} for m in t["setA139b2"]["members"]]
        self.assertIn("(640 do", self.bad("data_b51_j151: differs", f))

    def test_a_change_made_to_all_rows_still_meets_the_pins(self):
        def f(key, val):
            def g(t):
                for c in t:
                    t[c]["members"] = [{**m, key: val} for m in t[c]["members"]]
            return g
        self.bad("data_b51_j151: its input files", f("reads", {NPZ: SB, BKG: SN}))
        self.bad("data_b51_j151: its validation or code set", f("code_sha256", {"nd-unfolding/a.py": "0" * 64}))
        self.bad("producer commit", f("producer_commit", "b" * 40))

    def test_table_fields(self):
        self.bad("setA139b3: the table's class", lambda t: t["setA139b3"].update({"class": "setA139b2"}))
        self.bad("setA139b3: the table's argv template", lambda t: t["setA139b3"].update(argv_template={}))
        self.bad("setA139b3: the table's input list", lambda t: t["setA139b3"].update(input_manifest={}))
        self.bad("setA139b3: its table step", lambda t: t["setA139b3"].update(table={"cmd": ["--argv-json", "{ARGV}/data_b692_j792.argv.json"]}))
        self.bad("setA139b3: differs", lambda t: t["setA139b3"].update(dtype="float64"))
        self.bad("setA139b2: its setA validation's fetch", lambda t: None, {FETCH: b"another\n"})

    def test_the_pinned_files_and_sums(self):
        for p in [C.TEMPLATE[0], C.INPUTS[0], C.RELEASE[0], f"{C.TABLES}/rosters/setA-139-b3.tsv"]:
            self.bad(p, lambda t: None, {p: FILES[p] + b"\n"})
        files = committed(FILES, TABS)
        files[f"{C.TABLES}/arrays-a-setA139b4.json"] += b"\n"
        with self.assertRaisesRegex(C.Bad, "setA139b4: the table is not the one SHA256SUMS names"):
            run(files)
        with self.assertRaisesRegex(C.Bad, "repeats a key"):
            C.strict(b'{"a": 1, "a": 2}', "x")

    def test_from_a_commit(self):
        with tempfile.TemporaryDirectory() as d:
            def git(*a):
                return subprocess.run(["git", "-C", d, "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false", *a],
                                      check=True, capture_output=True, text=True).stdout.strip()

            def commit(files):
                for p, b in files.items():
                    (Path(d) / p).parent.mkdir(parents=True, exist_ok=True)
                    (Path(d) / p).write_bytes(b)
                git("add", "-A")
                git("commit", "-qm", "x")
                return git("rev-parse", "HEAD")
            git("init", "-q")
            producer = commit(CODE)
            tabs = tables(FILES, producer)
            good = commit({**committed(FILES, tabs), "nd-unfolding/a.py": b"changed since\n"})
            tabs["setA139b3"]["members"][5]["pair"] = "1:101"
            bad = commit(committed(FILES, tabs))

            def cli(rev):
                return subprocess.run([sys.executable, "-I", "-B", str(PKG / "check_batch_tables.py"), "--repo", d, "--rev", rev], capture_output=True, text=True)
            r = cli(good)
            self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (0, "ALL PASS"), r.stdout[-500:] + r.stderr)
            r = cli(bad)
            self.assertEqual(r.returncode, 1)
            self.assertIn("MISMATCH data_b696_j796: its stem or pair", r.stdout)
            self.assertEqual((cli("HEAD").returncode, cli("0" * 40).returncode), (2, 1))


if __name__ == "__main__":
    unittest.main()
