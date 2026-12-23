"""C6 M2 (K3, the real-callee harness) for the FINAL-MEMBERS job package. TEST-ONLY; changes no bound file.

    python3 -I -B c6/test_c6_roots.py

Every attempt of the package's committed tables goes through its REAL callee, on a local fixture, re-rooted as
the pilot part's RealDataRoots does (each staged root moved under one temporary directory, the same paths below it):
* ``ensemble_data.py`` rows (``tables/period-members.json`` mP): ``parse_cli``, the real fence (``FENCE`` at its pin),
  ``cli_paths``, ``check_paths``, then ``allowed_roots`` and ``check_reads_within`` as ``ensemble_data.main`` calls them
  (``:1250-1282``), with the derived table root. Its twin drops the ``inputs-periods`` root, which holds every read
  that mP makes: the real check must stop, as LL5D smoke 62995317 stopped on ``{REF}``;
* wrapper rows (``tables/smoke-final.json`` m5, m6, m7g): ``ens_capture.split_run_args`` and the module's own
  ``parse_writer_argv``, the parse that the wrapper's ``main`` makes first. The twin drops the writer's ``--out``, and
  the parse must exit. A RATCHET records that these modules have no roots guard (F3): the day one gains
  ``allowed_roots``/``check_reads_within``, this test goes red so that a K3 roots check is added for its rows;
* the package's own ``check_input_roots_f.ROOTS`` are the mP row's ``--input-root`` values, in order.
"""
import importlib.util
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import c6_kit as kit  # noqa: E402

PKG, REPO = kit.PKG, kit.REPO
ENS = REPO / "nd-unfolding/ensemble"
REL = PKG.relative_to(REPO).as_posix()
WRAPPERS = {"m5": "ens_s5p_nullexp", "m6": "ens_s5n_pseudo", "m7g": "ens_pvl_unfold"}
READS = (f"{REL}/tables/period-members.json", f"{REL}/tables/smoke-final.json", f"{REL}/tables/attempts/mP/argv.json",
         f"{REL}/check_input_roots_f.py", "nd-unfolding/ensemble/ensemble_data.py",
         "nd-unfolding/ensemble/ens_capture.py", "nd-unfolding/ensemble/ensemble_common.py",
         *(f"nd-unfolding/ensemble/{m}.py" for m in WRAPPERS.values()))
M = {}


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def setUpModule():
    kit.assert_bound("connect_f.sh", "login_f.sh", READS)
    sys.path.insert(0, str(ENS))
    import ensemble_data
    import ens_capture
    M["ed"], M["cap"] = ensemble_data, ens_capture
    for m in WRAPPERS.values():
        M[m] = load(f"c6_{m}", ENS / f"{m}.py")
    M["cir"] = load("c6_cir", PKG / "check_input_roots_f.py")
    M["period"] = {a["attempt"]: a for a in json.loads((PKG / "tables/period-members.json").read_text())["attempts"]}
    M["smoke"] = {a["attempt"]: a for a in json.loads((PKG / "tables/smoke-final.json").read_text())["attempts"]}


class EnsembleDataRows(unittest.TestCase):
    def argv(self, t: Path, cmd: list[str]) -> list[str]:
        stage = M["cir"].STAGE
        for r in M["cir"].ROOTS:
            (t / "stage" / Path(r).relative_to(stage)).mkdir(parents=True, exist_ok=True)
        for d in ("root/table", "prod"):
            (t / d).mkdir(parents=True, exist_ok=True)
        src = [c for i, c in enumerate(cmd) if i and cmd[i - 1] == "--argv-json"][0]
        moved = t / "root/argv.json"
        moved.write_text((REPO / src.replace("{W}/", "")).read_text().replace(stage, str(t / "stage")))
        vals = {"{W}": str(REPO), "{OUT}": str(t / "root/mP"), "{ROOT}": str(t / "root"),
                "{TABLE}": str(t / "root/table/of_inputs_5d.table.npz"), "{PROD}": str(t / "prod")}
        out = []
        for i, c in enumerate(cmd[1:], 1):
            if cmd[i - 1] == "--argv-json":
                c = str(moved)
            for k, v in vals.items():
                c = c.replace(k, v)
            out.append(c.replace(stage, str(t / "stage")))
        return out

    def roots_check(self, argv):
        """ensemble_data.main's sequence up to its guard (:1250-1282), with nothing created or opened for writing."""
        ed = M["ed"]
        a = ed.parse_cli(argv)
        protected = tuple(Path(p) for p in ed.evw.strict_json(ed.pinned_bytes(ed.FENCE, ed.FENCE_SHA))
                          ["cov2d_protected_paths"])
        protected = tuple(dict.fromkeys([*protected, *(p.resolve() for p in protected)]))
        named = ed.cli_paths(a)
        ed.check_paths([ed.REPO, *named], protected)
        derived = [] if a.make_table else [Path(os.path.abspath(a.table)).parent]
        roots = ed.allowed_roots(a.out_root, a.producer_repo, [*a.input_root, *derived], protected)
        ed.check_reads_within(a, roots, protected)
        return a

    def test_the_period_row_reads_lie_inside_the_real_roots(self):
        row = M["period"]["mP"]
        self.assertTrue(row["cmd"][0].endswith("/nd-unfolding/ensemble/ensemble_data.py"))
        with tempfile.TemporaryDirectory() as t:
            t = Path(t).resolve()
            a = self.roots_check(self.argv(t, row["cmd"]))
            self.assertTrue(str(a.reference).startswith(str(t / "stage/inputs-periods") + "/"))

    def test_the_rows_input_roots_are_the_packages_check_list(self):
        cmd = M["period"]["mP"]["cmd"]
        got = [cmd[i + 1] for i in range(len(cmd) - 1) if cmd[i] == "--input-root"]
        self.assertEqual(got, list(M["cir"].ROOTS))

    def test_without_the_periods_root_the_real_check_stops(self):
        cmd = list(M["period"]["mP"]["cmd"])
        periods = M["cir"].ROOTS[-1]
        self.assertTrue(periods.endswith("/inputs-periods"))
        k = [i for i in range(len(cmd) - 1) if cmd[i] == "--input-root" and cmd[i + 1] == periods]
        self.assertEqual(len(k), 1)
        del cmd[k[0]:k[0] + 2]
        with tempfile.TemporaryDirectory() as t, \
                self.assertRaisesRegex(M["ed"].Stop, r"outside the allowed roots.*/stage/inputs-periods/"):
            self.roots_check(self.argv(Path(t).resolve(), cmd))


class WrapperRows(unittest.TestCase):
    def filled(self, t: Path, cmd: list[str]) -> list[str]:
        vals = {"{W}": str(REPO), "{PROD}": str(t / "prod"), "{REF}": str(t / "refs"), "{OUT}": str(t / "out")}
        out = []
        for c in cmd:
            for k, v in vals.items():
                c = c.replace(k, v)
            out.append(c)
        return out

    def writer_argv(self, name):
        cmd = M["smoke"][name]["cmd"]
        self.assertEqual(Path(cmd[0]).name, f"{WRAPPERS[name]}.py")
        with tempfile.TemporaryDirectory() as t:
            argv = self.filled(Path(t), cmd)[1:]
        self.assertEqual(argv[0], "run")
        refs, wargv, opts = M["cap"].split_run_args(argv[1:])
        self.assertEqual(opts.get("definition"), "135")
        self.assertTrue(refs)
        return wargv

    @staticmethod
    def writer_parse(mod, wargv):
        """As the module's ``main`` parses the writer argv: ens_s5n_pseudo first takes its candidate split
        (``ens_s5n_pseudo.py:227-228``); ens_s5p_nullexp (``:176``) and ens_pvl_unfold (``:164``) parse it directly."""
        m = M[mod]
        return m.parse_writer_argv(m.split_candidate(wargv) if mod == "ens_s5n_pseudo" else wargv)

    def test_each_wrapper_row_parses_in_its_real_module(self):
        for name, mod in WRAPPERS.items():
            with self.subTest(name):
                a = self.writer_parse(mod, self.writer_argv(name))
                self.assertTrue(str(a.out))

    def test_split_candidate_is_only_s5n_pseudos(self):
        """The writer_parse routing matches the modules: only ens_s5n_pseudo defines split_candidate."""
        self.assertEqual({m for m in WRAPPERS.values() if hasattr(M[m], "split_candidate")}, {"ens_s5n_pseudo"})

    def test_without_out_the_real_parse_exits(self):
        for name, mod in WRAPPERS.items():
            with self.subTest(name):
                wargv = self.writer_argv(name)
                self.assertEqual(wargv.count("--out"), 1)
                k = wargv.index("--out")
                with self.assertRaises(SystemExit):
                    self.writer_parse(mod, wargv[:k] + wargv[k + 2:])

    def test_ratchet_the_wrappers_have_no_roots_guard(self):
        """F3. Red means a wrapper gained a roots guard: add a K3 roots check for its rows, then move this line."""
        for mod in WRAPPERS.values():
            src = (ENS / f"{mod}.py").read_text()
            with self.subTest(mod):
                self.assertNotIn("allowed_roots", src)
                self.assertNotIn("check_reads_within", src)


if __name__ == "__main__":
    unittest.main()
