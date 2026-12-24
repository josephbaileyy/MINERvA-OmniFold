"""Fix study step (iv), T0: what every queue row opens, and whether the smoke covers every class of row.

(i) STATIC. Every path a queue row names, and every path its JSON inputs name for opening, must be staged and outside
every ``fs4_t0_entry.forbidden()`` root once the entry's ratio map (``roots()["ratios"]``) is applied:

* argv: an absolute input is under relocation's ``stage_root``. There are two exceptions: ``--out``, which is under
  the run root ``fs4_t0_queue.ROOT``, and the one cluster-held ``--alternative`` that the bound truth-control line
  names (ADDENDUM-A1's real-input path, which the smoke runs under the hook). A relative path is a tracked file of
  this tree.
* JSON inputs (``--hypothesis``, ``--alternative``, ``--eavail-ratio``): the fields of ``OPENED_FIELDS[schema]``. A
  mapped original must carry the map's digest (the JSON's own sha256 field), and its staged path must be under
  ``ratios_root`` and in the readout's staged map with the same digest (LR: one pinned map, the one
  ``fs4_readout.opened_problems`` checks).
* No path a row opens is under a forbidden root, mapped or not.

(ii) CLASSES. A row's class is (family, hypothesis schema, alternative truth), derived from the queue. The smoke must
hold at least one row of each class. Each class's opens go through the bound ``fs4_t0_entry.audit_hook`` with the
map: none is refused, each staged ratio is recorded, and each original ratio is refused.

(iii) THE SMOKE'S READOUT (tier3's item 4). ``fs4_manifest build --mode smoke --queue`` and ``fs4_readout smoke`` accept
every row the fixed smoke runs, closures included, on the readout tests' stand-in products. An F-null closure
that opened its pinned staged ratio passes; an unpinned one stops.

The GUARD on (i). ``OPENED_FIELDS`` is checked against the code, not just asserted. In a subprocess, every committed
JSON input of every row goes through the bound consumer call its runner makes (pinned below by source text). Every
absolute ``path`` in the JSON is redirected to a temp file, and an audit hook records which fields are opened. The
declared fields must equal the recorded ones, and every consumer call must complete.

The bound code is used by import: ``fs4_t0_queue.build`` for the rows, ``fs4_t0_entry.parse``/``roots``/``touches``/
``audit_hook`` for the entry's own reading, and the runners' consumer functions for the opens.
"""
from __future__ import annotations

import copy
import hashlib
import inspect
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ND = Path(__file__).resolve().parents[1]
REPO = ND.parent
sys.path.insert(0, str(ND))
import fs4_t0_entry as E  # noqa: E402
import fs4_t0_queue as Q  # noqa: E402

JSON_OPTS = ("--hypothesis", "--alternative", "--eavail-ratio")
# Per schema, the fields its bound consumer opens (key path to the path string). The guard checks this list against
# the code. A schema missing from this table refuses.
OPENED_FIELDS = {
    "s5p-fine-ratio/1": (("rho_npz", "path"),),
    "s5p-coarse-ratio/1": (),
    "s5p-cond-ratio/1": (),
    "s5e-shape-ratio/1": (),
    "s5n-eavail-ratio/1": (),
    "estimator-stability-probe-no-ratio/1": (),
}
# The runners' consumer calls, by their own source text. The guard repeats these calls, so if one changes the guard
# must change with it.
RUNNER_CALLS = {
    "s5p_nullexp.main": ("s5e_candidate.install(a.config)", "s5p_truths.install(s5n_pseudo)",
                         "hyp = json.loads(a.hypothesis.read_text())",
                         'r_h = s5p_truths.hypothesis_weight(inputs["MCgen"], inputs["edges"], inputs["w_truth"], hyp, 1.0)',
                         "alt = json.loads(a.alternative.read_text())",
                         'base = dict(inputs, w_truth=np.asarray(inputs["w_truth"], float) * r_h)',
                         "r_h = r_h * s5n_pseudo.truth_weight(a.alternative_truth, base, a.alternative_amplitude, alt)"),
    "s5p_numerics.main": ("s5e_candidate.install(a.config)", "s5p_truths.install(s5n_pseudo)",
                          "ratio, ratio_sha = json.loads(a.eavail_ratio.read_text()), s5n_pseudo.sha256_path(a.eavail_ratio)",
                          "s5n_pseudo.build_pseudo(ji, jb, a.truth, a.amplitude, split_key, seed, ratio)"),
    "s5n_pseudo.build_pseudo": ("r = truth_weight(truth, inputs, amplitude, ratio)",),
    "estimator_stability_probe.main": ("rest[i] = closure_truth_kind(Path(rest[rest.index(\"--alternative\") + 1]), rest[i])",),
}
GRID_SOURCE = "docs/orchestration/state/s5p/ratios/nullsF/null-genie_cv-F.json"  # its fine_edges are the 5D grid's


def opt(args: list[str], name: str, default=None):
    return args[args.index(name) + 1] if name in args else default


def dig(d: dict, keys: tuple):
    for k in keys:
        d = d[k]
    return d


def runner_args(cols: list[str]) -> list[str]:
    """The runner's own argv, through the bound entry's parse."""
    _install, _so, entry, rest = E.parse(cols[3:])
    return rest[4:] if entry == E.PROBE else rest[3:]


def path_tokens(args: list[str]) -> tuple[list[tuple[str, str]], list[str]]:
    """(option, value) for every path-like token, and the tokens that look like paths with no option before them."""
    out, orphans = [], []
    for i, t in enumerate(args):
        if t.startswith("--") and "=" in t and "/" in t.split("=", 1)[1]:
            out.append(tuple(t.split("=", 1)))
        elif not t.startswith("--") and "/" in t:
            if i == 0 or not args[i - 1].startswith("--"):
                orphans.append(t)
            else:
                out.append((args[i - 1], t))
    return out, orphans


def row_class(row: dict) -> tuple:
    args = runner_args(row["cols"])
    hyp = opt(args, "--hypothesis")
    schema = json.loads((REPO / hyp).read_text()).get("schema") if hyp else None
    return row["family"], schema, opt(args, "--alternative-truth")


class World:
    """The bound queue, roots and records, built once."""
    _w = None

    @classmethod
    def get(cls):
        if cls._w is None:
            q = Q.build(REPO, Q.ROOT)
            staged = E.roots(REPO)
            rel = json.loads(E._pinned(REPO, E.RELOCATION, E.RELOCATION_SHA256).read_text())
            tracked = set(subprocess.run(["git", "-C", str(REPO), "ls-files", "-z"], check=True, capture_output=True,
                                         text=True).stdout.split("\0"))
            tc_alt = opt(q["truth_control"], "--alternative")
            cls._w = {"q": q, "staged": staged, "stage_root": rel["stage_root"].rstrip("/"), "tracked": tracked,
                      "tc_alt": tc_alt}
        return cls._w


def json_opens(w: dict, rel: str) -> tuple[list[str], list[str]]:
    """(the effective paths a committed JSON input's consumer opens, the problems)."""
    d = json.loads((REPO / rel).read_text())
    schema = d.get("schema")
    if schema not in OPENED_FIELDS:
        return [], [f"{rel}: schema {schema!r} has no declared opened fields"]
    ratios, out, why = w["staged"].get("ratios", {}), [], []
    for keys in OPENED_FIELDS[schema]:
        orig = dig(d, keys)
        if orig in ratios:
            staged, sha = ratios[orig]
            if sha != dig(d, keys[:-1] + ("sha256",)):
                why.append(f"{rel}: {'.'.join(keys)} is mapped with sha256 {sha}, the file pins "
                           f"{dig(d, keys[:-1] + ('sha256',))}")
            if not E.under(staged, str(w["staged"].get("ratios_root"))):
                why.append(f"{rel}: {'.'.join(keys)} is staged at {staged}, not under ratios_root")
            eff = staged
        else:
            eff = orig
            if not (E.under(orig, w["stage_root"]) or E.under(orig, str(w["staged"].get("ratios_root")))):
                why.append(f"{rel}: {'.'.join(keys)} {orig} is unmapped and not staged")
        if E.touches(eff, w["staged"]["forbid"]):
            why.append(f"{rel}: {'.'.join(keys)} opens {eff}, under a forbidden root")
        out.append(eff)
    return out, why


def row_problems(w: dict, row: dict) -> list[str]:
    args = runner_args(row["cols"])
    toks, orphans = path_tokens(args)
    why = [f"a path-like token with no option: {t}" for t in orphans]
    for o, v in toks:
        if v.startswith("/"):
            if E.touches(v, w["staged"]["forbid"]):
                why.append(f"{o} {v} is under a forbidden root")
            elif o == "--out":
                if not E.under(v, Q.ROOT):
                    why.append(f"--out {v} is not under the run root {Q.ROOT}")
            elif o == "--alternative" and v == w["tc_alt"]:
                pass  # the cluster-held pv-ladder ratio the bound truth-control line names
            elif not E.under(v, w["stage_root"]):
                why.append(f"{o} {v} is an absolute input outside stage_root {w['stage_root']}")
        else:
            if v not in w["tracked"]:
                why.append(f"{o} {v} is not a tracked file")
            elif v.endswith(".json"):
                if o not in JSON_OPTS:
                    why.append(f"{o} {v}: a JSON input with no declared consumer")
                else:
                    why += json_opens(w, v)[1]
    return why


class I_Static(unittest.TestCase):
    def test_every_row_opens_only_staged_paths_outside_every_forbidden_root(self):
        w = World.get()
        bad = {tid: p for tid in w["q"]["order"] if (p := row_problems(w, w["q"]["rows"][tid]))}
        self.assertEqual(bad, {}, f"{len(bad)} rows: " + json.dumps(bad, indent=1))

    def test_the_truth_control_line_is_checked_too(self):
        w = World.get()
        tc = {"id": "truth-control", "family": "B", "cols": ["tc", "1", E.__name__ + ".py", "--install", "R", "--",
                                                              *w["q"]["truth_control"][2:]]}
        self.assertEqual(row_problems(w, tc), [])

    def test_every_mapped_ratio_is_in_the_readouts_pinned_map_with_the_same_digest(self):
        import fs4_readout as R
        w = World.get()
        ratios = w["staged"].get("ratios", {})
        self.assertTrue(ratios, "fs4_t0_entry.roots() carries no ratio map")
        self.assertTrue(hasattr(R, "readout_staged"), "fs4_readout has no readout_staged(repo): its map is not checkable")
        rs = R.readout_staged(REPO)
        self.assertEqual(rs["roots"].get("ratios"), w["staged"]["ratios_root"])
        for orig, (staged, sha) in ratios.items():
            self.assertEqual(rs["digest"].get(staged), sha, f"{orig} -> {staged}")
        self.assertEqual(E.opened_roots(w["staged"]), rs["roots"])
        self.assertEqual((R.RELOCATION, R.RELOCATION_SHA256), (E.RELOCATION, E.RELOCATION_SHA256))
        self.assertEqual((R.RATIO_RELOCATION, R.RATIO_RELOCATION_SHA256), (E.RATIO_RELOCATION, E.RATIO_RELOCATION_SHA256))

    def test_the_map_covers_every_fine_ratio_a_row_names_and_nothing_else(self):
        w = World.get()
        want = set()
        for tid in w["q"]["order"]:
            for o, v in path_tokens(runner_args(w["q"]["rows"][tid]["cols"]))[0]:
                if o in JSON_OPTS and not v.startswith("/"):
                    d = json.loads((REPO / v).read_text())
                    want |= {dig(d, k) for k in OPENED_FIELDS.get(d.get("schema"), ())}
        self.assertEqual(set(w["staged"].get("ratios", {})), want)


class II_Classes(unittest.TestCase):
    def test_the_smoke_holds_a_row_of_every_class(self):
        w = World.get()
        rows = w["q"]["rows"]
        every = {row_class(rows[t]) for t in w["q"]["order"]}
        smoke = {row_class(rows[t]) for t in w["q"]["smoke"]}
        self.assertEqual(sorted(every - smoke, key=str), [], f"{len(every)} classes, the smoke holds {len(smoke & every)}")

    def test_each_class_opens_through_the_bound_hook_with_the_map(self):
        w = World.get()
        rows, staged = w["q"]["rows"], w["staged"]
        by_class: dict[tuple, str] = {}
        for t in w["q"]["smoke"] + w["q"]["order"]:
            by_class.setdefault(row_class(rows[t]), t)
        for cls, tid in sorted(by_class.items(), key=str):
            with self.subTest(cls=cls, row=tid):
                args = runner_args(rows[tid]["cols"])
                opens = [v for o, v in path_tokens(args)[0] if v.startswith("/") and o != "--out"]
                opens += [str(REPO / v) for o, v in path_tokens(args)[0] if not v.startswith("/")]
                ratio_opens = []
                for o, v in path_tokens(args)[0]:
                    if o in JSON_OPTS and not v.startswith("/"):
                        ratio_opens += json_opens(w, v)[0]
                st = {"opened": set(), "forbidden": []}
                hook = E.audit_hook(staged, st)
                for p in opens + ratio_opens:
                    try:
                        hook("open", (p, "r", 0))
                    except PermissionError:
                        pass
                self.assertEqual(st["forbidden"], [])
                for p in ratio_opens:
                    self.assertIn(p, st["opened"], "the hook does not record the staged ratio")
                for orig in staged.get("ratios", {}):
                    st2 = {"opened": set(), "forbidden": []}
                    with self.assertRaises(PermissionError):
                        E.audit_hook(staged, st2)("open", (orig, "r", 0))


class III_SmokeReadout(unittest.TestCase):
    """tier3's item 4 (2026-12-10): fs4_manifest build --mode smoke --queue smoke.tsv and fs4_readout smoke must accept
    every row the fixed smoke runs, closures included. The products are the readout tests' stand-in world
    (test_fs4_readout's fixture); the rows, their task ids and their classes are the real queue's."""

    @classmethod
    def setUpClass(cls):
        if str(Path(__file__).resolve().parent) not in sys.path:
            sys.path.insert(0, str(Path(__file__).resolve().parent))
        import test_fs4_readout as T
        cls.T = T
        T.setUpModule()
        cls.addClassCleanup(T.tearDownModule)

    def test_the_smoke_manifest_and_readout_accept_every_smoke_row(self):
        import contextlib
        import io
        from unittest import mock
        T, w = self.T, World.get()
        q, rows = w["q"], w["q"]["rows"]
        real = [tuple(p[:5]) for p in q["products"] if p[4] in q["smoke"]]
        self.assertEqual({t for *_, t in real}, set(q["smoke"]))
        f = T.Fx(self)
        full = [x.split("\t") for x in f.lines(smoke=False)]
        base = [x.split("\t") for x in f.lines(smoke=True)]
        have = {tuple(c[:3]) for c in full} | {tuple(c[:3]) for c in base}
        self.assertEqual(sorted(set(r[:3] for r in real) - have), [], "the stand-in world lacks a smoke product")
        added = [c for c in full if tuple(c[:3]) in {r[:3] for r in real} - {tuple(c[:3]) for c in base}]
        self.assertGreater(len(added), 0)
        ids = [c[4] for c in base] + [c[4] for c in added]
        qf = f.root / "smoke.tsv"
        qf.write_text("# the smoke queue\n" + "\n".join(f"{i}\t1\tfs4_t0_entry.py\t--candidate\tcontrol" for i in ids)
                      + "\n")
        out = f.root / "read" / "fs4-manifest-smoke.json"
        argv = ["build", "--root", str(f.root), "--products", str(f.products_file(smoke=False)), "--mode", "smoke",
                "--queue", str(qf), "--repo", str(f.repo), "--out", str(out)]
        with mock.patch.object(T.M, "FD_ROOT", str(f.fd)), mock.patch.object(T.M, "C3_DIR", str(f.c3)), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            rc = T.M.main(argv)
        man = json.loads(out.read_text())
        self.assertEqual((rc, man["verdict"], man["refusals"], man["missing"]), (0, "BUILT", [], []))
        kept = {r["task_id"] for r in man["rows"] if r["origin"] == "new"}
        self.assertLessEqual({c[4] for c in added}, kept, "the smoke manifest dropped a smoke row")
        res = T.R.smoke(man, T.staged())
        self.assertEqual(res["verdict"], "PASS", {k: v["problems"][:3] for k, v in res["checks"].items() if not v["pass"]})
        # an F-null closure of the smoke opens its staged ratio: pinned passes, unpinned stops (opened_files)
        fnull = sorted(r[2] for r in real if r[1] == "B" and row_class(rows[r[4]])[1] == "s5p-fine-ratio/1")
        self.assertTrue(fnull, "the smoke runs no F-null closure")
        extra = ["\t".join(c) for c in added]
        for name in fnull:
            f.change(f.new("T0B0", "B", name), meta=lambda m: m["fs4"]["opened"].append(f"{T.RATIOS}/rho-x-F.npz"))
        self.assertEqual(T.R.smoke(f.manifest("smoke", extra=extra), T.staged())["verdict"], "PASS")
        f.change(f.new("T0B0", "B", fnull[0]), meta=lambda m: m["fs4"]["opened"].append(f"{T.RATIOS}/rho-unpinned.npz"))
        res = T.R.smoke(f.manifest("smoke", extra=extra), T.staged())
        self.assertEqual(res["verdict"], "STOP")
        self.assertIn("rho-unpinned.npz has no pinned digest", " ".join(res["checks"]["opened_files"]["problems"]))


class Guard(unittest.TestCase):
    """OPENED_FIELDS against the code: the recorded opens of every committed JSON input's bound consumer call."""

    @classmethod
    def setUpClass(cls):
        w = World.get()
        cases = set()
        for tid in w["q"]["order"]:
            args = runner_args(w["q"]["rows"][tid]["cols"])
            for o, v in path_tokens(args)[0]:
                if o not in JSON_OPTS or v.startswith("/"):
                    continue
                if o == "--hypothesis":
                    cases.add(("hypothesis", v, "", 1.0))
                elif o == "--alternative":
                    cases.add(("alternative", v, opt(args, "--alternative-truth"),
                               float(opt(args, "--alternative-amplitude", 1.0))))
                else:
                    cases.add(("eavail", v, opt(args, "--truth"), float(opt(args, "--amplitude", 1.0))))
        cls.cases = sorted(cases)
        r = subprocess.run([sys.executable, "-B", __file__, "--record"], input=json.dumps(cls.cases),
                           capture_output=True, text=True, cwd=str(ND))
        if r.returncode != 0:
            raise RuntimeError(f"the recorder failed: {r.stderr[-2000:]}")
        cls.rec = json.loads(r.stdout)

    def test_the_runners_still_make_the_consumer_calls_the_guard_repeats(self):
        import estimator_stability_probe
        import s5n_pseudo
        import s5p_nullexp
        import s5p_numerics
        mods = {"s5p_nullexp": s5p_nullexp, "s5p_numerics": s5p_numerics, "s5n_pseudo": s5n_pseudo,
                "estimator_stability_probe": estimator_stability_probe}
        for name, lines in RUNNER_CALLS.items():
            m, f = name.split(".")
            src = inspect.getsource(getattr(mods[m], f))
            for line in lines:
                self.assertIn(line, src, f"{name} no longer makes: {line}")

    def test_every_consumer_call_completed(self):
        self.assertEqual({k: v["error"] for k, v in self.rec.items() if v["error"]}, {})

    def test_the_declared_fields_are_exactly_the_recorded_opens(self):
        got: dict[str, set] = {}
        for v in self.rec.values():
            got.setdefault(v["schema"], set()).update(v["opened"])
        for schema, fields in got.items():
            with self.subTest(schema=schema):
                self.assertIn(schema, OPENED_FIELDS)
                self.assertEqual(fields, {".".join(k) for k in OPENED_FIELDS[schema]})

    def test_the_recorder_saw_every_committed_json_input(self):
        self.assertEqual(len(self.rec), len(self.cases))
        self.assertTrue(any(v["opened"] for v in self.rec.values()), "the recorder recorded no open at all")


# ------------------------------------------------------------------------------------- the recorder (subprocess)
def record(cases: list) -> dict:
    """Each case's consumer call, as its runner makes it, with every absolute "path" in the JSON redirected to a temp
    file (and its sibling sha256 set to that file's), under an audit hook that records what is opened."""
    import numpy as np
    import estimator_stability_probe as P
    import s5e_candidate
    import s5n_pseudo
    import s5p_truths

    grid = json.loads((REPO / GRID_SOURCE).read_text())["fine_edges"]
    edges = [np.asarray(e, float) for e in grid]
    n_fine = int(np.prod([len(e) - 1 for e in edges]))
    rng = np.random.default_rng(0)
    gen = np.stack([rng.uniform(e[0], e[-1], 4000) for e in edges], axis=1)
    inputs = {"MCgen": gen, "edges": edges, "w_truth": np.ones(len(gen))}
    st = {"live": False, "opens": []}

    def hook(event, args):
        if st["live"] and event == "open" and args and isinstance(args[0], (str, bytes, Path)):
            st["opens"].append(str(args[0]))
    sys.addaudithook(hook)
    tmp = Path(tempfile.mkdtemp())

    def redirect(d):
        d, fmap = copy.deepcopy(d), {}

        def walk(x, key):
            if isinstance(x, dict):
                for k, v in list(x.items()):
                    if isinstance(v, str) and v.startswith("/"):
                        t = tmp / f"f{len(fmap)}.npz"
                        np.savez(t, rho=np.ones(n_fine))
                        x[k] = str(t)
                        fmap[str(t)] = f"{key}.{k}".lstrip(".")
                        if "sha256" in x:
                            x["sha256"] = hashlib.sha256(t.read_bytes()).hexdigest()
                    else:
                        walk(v, f"{key}.{k}")
            elif isinstance(x, list):
                for i, v in enumerate(x):
                    walk(v, f"{key}[{i}]")
        walk(d, "")
        return d, fmap

    s5e_candidate.install("R")  # as the runners do (a.config is R on every T0 row)
    s5p_truths.install(s5n_pseudo)
    out = {}
    for kind, rel, truth, amp in cases:
        d = json.loads((REPO / rel).read_text())
        r, fmap = redirect(d)
        if truth == "SCHEMA":
            truth = P.SCHEMA_TRUTH.get(d.get("schema"), truth)
        st["opens"], err = [], None
        st["live"] = True
        try:
            with P.pvl_truth():
                if kind == "hypothesis":
                    s5p_truths.hypothesis_weight(inputs["MCgen"], inputs["edges"], inputs["w_truth"], r, 1.0)
                else:
                    s5n_pseudo.truth_weight(truth, inputs, amp, r)
        except Exception as exc:  # recorded: a call that stops early could hide a later open
            err = f"{type(exc).__name__}: {exc}"
        finally:
            st["live"] = False
        out[f"{kind}:{rel}:{truth}:{amp}"] = {"schema": d.get("schema"), "error": err,
                                              "opened": sorted({fmap[o] for o in st["opens"] if o in fmap})}
    return out


if __name__ == "__main__":
    if sys.argv[1:] == ["--record"]:
        print(json.dumps(record(json.loads(sys.stdin.read()))))
        sys.exit(0)
    unittest.main()
