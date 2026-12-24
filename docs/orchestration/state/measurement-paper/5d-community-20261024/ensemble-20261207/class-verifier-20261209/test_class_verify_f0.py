"""Tests of class_verify_f0.py, the F0 gate consumer (F0 pre-verdict read 1, finding 16; DIR-RULING-F0-VERDICT-SCOPE-1219).

The members are (B) reproduction members written by ens_capture.finish_run (the release suite's Fixture) in the F0
gate's layout: ``out-gpu-<m>/<m>.npz``, ``out-gpu-<m>/ensemble-union/<m>.union.npz``, one ``RUN-*.done`` directly in
``out-gpu-<m>`` and the rerun result at ``rerun-gpu-<m>.json``. The gate receipt is written in f0_preverdict.py's
output form (C-BIND-CLASS, BIND lines, MEMBER lines, FAILED, VERDICT, GATE-RESULT) from the bytes on disk; every other case moves one thing in it. Every
refusal and failure asserts its reason as well as its exit code.

    python3 -B test_class_verify_f0.py
"""
import hashlib
import importlib.util
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zlib
from argparse import Namespace
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
import class_verify_f0 as f  # noqa: E402
import test_ensemble_class_verify as T  # noqa: E402

v = f.v
COPY = HERE.parent / "copy-20261209"
SHIM = ("import sys; from pathlib import Path; sys.path.insert(0, sys.argv[1]); import class_verify_f0 as f; "
        "f.v.ROSTER, f.v.ROSTER_SHA = Path(sys.argv[2]), sys.argv[3]; sys.exit(f.main(sys.argv[4:]))")
CODE = "c0de" * 16


def sha(b):
    return hashlib.sha256(b).hexdigest()


class F0Fixture(T.Fixture):
    """n gated members of F0_CLASS in the gate's layout, plus ``extra`` roster rows of the class with no run (rows 5-6
    stand-ins), so the release class is larger than the gate's scope."""

    def __init__(self, d, n=3, extra=1, rows=None, tasks=None, twin=None, mode="reproduction", writers=None,
                 codes=None, base=None, roles=None):
        """``writers``: member i's writer (default pvl_unfold, the base code set); ``codes``: {i: code set} for
        member i, else its writer's (``code_of``). ``writer_code`` collects each writer's set; ``group_code`` each
        (writer, role)'s, for argv()'s map. ``roles``: {i: role} written in member i's run record, else its writer's
        F0 rows 1-4 role (ROLE_OF); None leaves the record with no role.
        ``base``: the shared set instead of the data wrapper's two modules (REAL_SHAPE: ens_capture.code_digests'
        keys); with it EVERY writer, pvl_unfold too, adds its own module, as a real (B) member records."""
        self.d, self.klass, self.kind, self.mode = d, f.F0_CLASS, "B", mode
        self.twin = twin or {}                     # {member: other}: member's product and side are other's bytes
        self.record_changes, self.side_changes = {}, {}
        self.base_code = self.code = dict(base) if base else T.data.wrapper_code_digests()
        self.real_shape = base is not None
        self.writer_code, self.group_code = {}, {}
        self.root = d / "root"
        self.root.mkdir()
        self.rows, self.roster_rows = [], []
        self.row_of = {}
        for i in range(n):
            m = f"f0m{i}"
            twin_i = int(self.twin[f"{m}.npz"][3:-4]) if f"{m}.npz" in self.twin else i
            w = (writers or ["pvl_unfold"] * n)[i]
            self.code = (codes or {}).get(i) or self.code_of(w)
            self.writer_code.setdefault(w, dict(self.code))
            role = (roles or {}).get(i, ROLE_OF.get(w, "closure"))
            self.record_changes["role"] = role                    # RunMode.record()'s role (DIR-RULING-F0-ROLE-1220)
            if role:
                self.group_code.setdefault(w, {}).setdefault(role, dict(self.code))
            self.add_b_members([f"{m}.npz"], twin_i, task=(tasks or {}).get(m, f"out-gpu-{m}"), writer=w)
            self.row_of[m] = (rows or [1] * n)[i]
        for k in range(extra):
            self.roster_rows.append({"ensemble": self.klass, "set": "s", "replica_id": str(100 + k),
                                     "content": "fine-grid unfold", "file_name": f"r56_{k}.npz",
                                     "sha256": sha(f"reference r56_{k}".encode()), "bytes": "1", "location": "x",
                                     "verification": "v", "pin": "p", "bytes_record": "r"})
        self.write()
        self.fetch, self.submit = d / "fetch.s.out", d / "submit.s.out"
        self.fetch.write_bytes(b"== FETCH s.out (fixture)\n")
        self.submit.write_bytes(b"== SUBMIT s.out (fixture)\n")
        self.anchor = d / "anchor.s.out"
        self.anchor.write_bytes(b"== ANCHOR FETCH s.out (fixture)\n")
        self.n_gate = 0

    def code_of(self, writer):
        """the writer's code set: the base set (the shared modules) plus its own module, ens_<writer>.py; pvl_unfold,
        the suite's historic writer, keeps the base set as it is"""
        if writer == "pvl_unfold" and not self.real_shape:
            return dict(self.base_code)
        return dict(self.base_code, **{f"ens_{writer}.py": sha(f"module {writer}".encode())})

    def code_map(self, changes=None, drop=(), drop_roles=(), roles_as=None):
        """--expect-code-sha256: writer -> {role -> its validation's code set} (group_code), ``changes``
        {writer: {file: sha}} applied to each of the writer's roles, ``drop`` writers and ``drop_roles`` (writer, role)
        left out, ``roles_as`` {(writer, role): other role}: that set filed under another role"""
        doc = {}
        for w, by_role in self.group_code.items():
            for role, c in by_role.items():
                if w not in drop and (w, role) not in drop_roles:
                    doc.setdefault(w, {})[(roles_as or {}).get((w, role), role)] = dict(c, **(changes or {}).get(w, {}))
        path = self.d / f"code-map-{len(list(self.d.glob('code-map-*.json')))}.json"
        path.write_text(json.dumps(doc, indent=1, sort_keys=True) + "\n")
        return path

    def b_product(self, where, name, i, job="1000", per_run=True):
        if name not in self.twin:
            return super().b_product(where, name, i, job, per_run)
        # A rerun of `other` published under `name`: another slurm_job, so other product bytes, and a side file with
        # other bytes, but the same product identity. Only the identity scan pairs the two (no shared file digest).
        other = self.twin[name]
        w = super().b_product(where, other, i, f"{job}9", per_run)
        (where / other).rename(where / name)
        side = f"{name[:-4]}.union.npz"
        old = where / T.cap.SIDE_DIR / w["side"]
        with T.np.load(old) as z:
            meta = z["meta"].copy()
        old.unlink()
        s_sha = T.common.write_npz_x(where / T.cap.SIDE_DIR / side, {"union_xsec": T.np.ones(4) * 2, "meta": meta})
        w.update(product=name, stem=name[:-4], side=side, side_sha256=s_sha)
        return w

    def rerun_result(self, member, saved, remade, **changes):
        """The rerun result where the gate reads it: rerun-gpu-<m>.json at the PW's top."""
        doc = {"schema": v.RERUN_SCHEMA, "pass": True, "n_checked": 1, "member_set": {"missing": [], "extra": []},
               "rows": [{"product": member, "pass": True, "saved_sha256": saved, "remade_sha256": remade,
                         "a3": {}}]}
        doc.update(changes)
        rel = f"rerun-gpu-{member[:-4]}.json"
        (self.root / rel).write_text(json.dumps(doc, indent=1) + "\n")
        return rel

    def bind_line(self, r, **moved):
        m = r["member"][:-4]
        done = json.loads((self.root / r["done"]).read_bytes())
        got = {"product": r["product_sha256"], "side": r["side_sha256"],
               "record": done["products"][done["run_record"]], "done": r["done_sha256"],
               "sums": done["sha256sums_sha256"], "rerun": r["rerun_sha256"],
               "tsv": sha(f"{r['member']}\t{r['reference_sha256']}\n".encode())}
        got.update(moved)
        return f"BIND {m} " + " ".join(f"{k}={got[k]}" for k in f.FIELDS)

    def gate(self, rows=None, verdict="PASS", code=CODE, binds=None, bind=None, fetch=None, submit=None, anchor=None,
             header=("F0 pre-verdict (fixture)", "PASS R-FETCH run : ok"), tail=(), crlf=False, before=None,
             summary=None):
        """A receipt in f0_preverdict.py's output form (run() at 58b31a9e: the C-BIND-CLASS line, the BIND block,
        one MEMBER line per member, FAILED criteria, VERDICT, GATE-RESULT); returns its path."""
        rows = sorted(self.rows if rows is None else rows, key=lambda r: r["member"])
        binds = [self.bind_line(r) for r in rows] if binds is None else binds
        bind = bind or sha("".join(f"{b}\n" for b in binds).encode())
        n = len(binds)                                     # the gate prints these for the members it bound
        before = [f"PASS C-BIND-CLASS run : {n}/{n} roster members PASS C-BIND"] if before is None else before
        summary = ([f"MEMBER {b.split(' ')[1]} PASS (9/9 criteria)" for b in binds] + ["FAILED criteria: none",
                   f"VERDICT PASS ({n}/{n} members; R-FETCH, R-ROSTER, R-DEPLOY, R-RUNREC, C-BIND-CLASS)"]
                   if summary is None else summary)
        last = (f"GATE-RESULT code={code} fetch={fetch or sha(self.fetch.read_bytes())} "
                f"submit={submit or sha(self.submit.read_bytes())} anchor={anchor or sha(self.anchor.read_bytes())} "
                f"bind={bind} verdict={verdict}")
        lines = [*header, *before, *binds, *summary, last, *tail]
        self.n_gate += 1
        path = self.d / f"gate-{self.n_gate}.txt"
        path.write_bytes(("\r\n" if crlf else "\n").join(lines).encode() + (b"\r\n" if crlf else b"\n"))
        return path

    def members_table(self, changes=None):
        out = []
        for r in self.rows:
            m = r["member"][:-4]
            x = {"name": m, "product": r["member"], "reference": {"sha256": r["reference_sha256"]},
                 "row": self.row_of[m]}
            x.update((changes or {}).get(m, {}))
            out.append(x)
        path = self.d / "f0-members.json"
        path.write_text(json.dumps({"members": out}, indent=1) + "\n")
        return path

    def argv(self, scope="rows", gates=None, codes=None, fetches=None, submits=None, anchors=None, gate_shas=None,
             members="table",
             klass=None, report=None, manifest_sha=None, inputs=None, code="map"):
        gates = [self.gate()] if gates is None else gates
        report = report or self.d / "report.json"
        argv = ["--scope", scope, "--class", klass or self.klass, "--manifest", str(self.manifest),
                "--expect-manifest-sha256", manifest_sha or sha(self.manifest.read_bytes()), "--root", str(self.root),
                "--input-table", str(inputs or self.inputs_table), "--expect-input-table-sha256",
                sha(Path(inputs or self.inputs_table).read_bytes()), "--report", str(report)]
        for i, g in enumerate(gates):
            argv += ["--gate", str(g), "--expect-gate-sha256", (gate_shas or {}).get(i) or sha(Path(g).read_bytes()),
                     "--expect-gate-code-sha256", (codes or {}).get(i, CODE),
                     "--gate-fetch", str((fetches or {}).get(i, self.fetch)),
                     "--gate-submit", str((submits or {}).get(i, self.submit)),
                     "--gate-anchor", str((anchors or {}).get(i, self.anchor))]
        if members == "table":
            members = self.members_table()
        if members is not None:
            argv += ["--f0-members", str(members), "--expect-f0-members-sha256", sha(Path(members).read_bytes())]
        code = self.code_map() if code == "map" else code
        if code is not None:
            argv += ["--expect-code-sha256", str(code)]
        return argv

    def run_f0(self, argv, fresh=True):
        report = Path(argv[argv.index("--report") + 1])
        if fresh and report.exists():
            report.unlink()
        r = subprocess.run([sys.executable, "-I", "-B", "-c", SHIM, str(HERE), str(self.roster),
                            sha(self.roster.read_bytes()), *argv], capture_output=True, text=True, timeout=120)
        try:
            rep = json.loads(report.read_text()) if report.exists() else None
        except ValueError:
            rep = None
        return r, rep


class Base(unittest.TestCase):
    n, extra = 3, 1

    def setUp(self):
        self.d = Path(tempfile.mkdtemp(prefix="f0-"))
        self.fx = F0Fixture(self.d, n=self.n, extra=self.extra, rows=[1, 1, 2][:self.n] if self.n <= 3 else None)

    def tearDown(self):
        shutil.rmtree(self.d)

    def refused(self, needle, **kw):
        r, rep = self.fx.run_f0(self.fx.argv(**kw))
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn(needle, r.stderr)
        self.assertIsNone(rep)
        return r

    def gate_failed(self, needle, member="f0m1.npz", **kw):
        r, rep = self.fx.run_f0(self.fx.argv(**kw))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn(needle, rep["failed"][member])
        self.assertIn(member, rep["C-GATE"]["failed"])
        self.assertFalse(rep["C-GATE"]["pass"])
        self.assertFalse(rep["C-COMPLETE-SCOPED"]["pass"])
        self.assertTrue(r.stdout.startswith("verdict=SCOPED_INCOMPLETE "), r.stdout)
        return rep


class RowsScope(Base):
    def test_the_rows_scope_passes_as_scoped_never_as_the_class(self):
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(r.stdout.splitlines()[0].split(":")[0],
                         "verdict=SCOPED_PASS mode=f0-gate-rows n_class=4 n_scope=3 rows=1-2")
        self.assertIn("rows 1-2 (3 of 4) 3/3 verified", r.stdout)
        self.assertEqual(rep["schema"], f.SCOPED_SCHEMA)
        self.assertEqual(rep["mode"], "f0-gate-rows")
        self.assertNotIn("C-COMPLETE", rep)                       # ruling (a): no class key a reader could take
        self.assertTrue(rep["C-COMPLETE-SCOPED"]["pass"])
        self.assertEqual(rep["scope"]["n_class"], 4)
        self.assertEqual(rep["scope"]["n_scope"], 3)
        self.assertEqual(rep["C-GATE"], {"pass": True, "n_bound": 3, "failed": {}})
        self.assertEqual(rep["gates"][0]["n_bind"], 3)
        self.assertEqual(rep["gates"][0]["code"], CODE)

    def test_the_scoped_output_has_no_bare_pass_token(self):
        """Ruling (a): no PASS a reader could match, with or without word boundaries, and no C-COMPLETE line."""
        r, _ = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stderr)
        for pat in (r"\bPASS\b", r"(?<![A-Z_])PASS(?![A-Z_])", r"C-COMPLETE", r"C-REPEAT PASS", r"C-GATE PASS",
                    r"verdict=PASS"):
            self.assertIsNone(re.search(pat, r.stdout), pat)

    def test_a_bind_member_missing_from_the_manifest_is_scoped_incomplete(self):
        self.fx.write(rows=self.fx.rows[:2])
        r, rep = self.fx.run_f0(self.fx.argv(gates=[self.fx.gate(rows=self.fx.rows)]))
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertEqual(rep["missing"], ["f0m2.npz"])
        self.assertTrue(r.stdout.startswith("verdict=SCOPED_INCOMPLETE "))

    def test_a_manifest_member_outside_the_gate_s_scope_is_refused(self):
        self.refused("not members of this run's roster", gates=[self.fx.gate(rows=self.fx.rows[:2])])

    def test_rows_needs_the_members_table(self):
        self.refused("--scope rows needs --f0-members", members=None)

    def test_the_members_table_must_list_each_member_at_its_reference(self):
        for changes in ({"f0m1": {"reference": {"sha256": "e" * 64}}}, {"f0m1": {"product": "other.npz"}},
                        {"f0m1": {"row": "1"}}, {"f0m1": {"name": "zz"}}):
            with self.subTest(changes=changes):
                self.refused("does not list f0m1 once", members=self.fx.members_table(changes))

    def test_another_class_is_refused(self):
        # "model spread" is another (B) class: the KIND check alone would let it through (mutant G22).
        for klass in ("laterals", "model spread"):
            with self.subTest(klass=klass):
                self.refused(f"verifies 'closure and coverage (F0, 8,545)' ((B) in the declaration) only, not {klass!r}",
                             klass=klass)

    def test_a_deeply_nested_members_table_is_refused(self):
        deep = self.d / "deep.json"                    # read 1, MINOR 1: RecursionError, not a traceback
        deep.write_text("[" * 100000 + "]" * 100000)
        self.refused("RecursionError", members=deep)

    def test_bad_deflate_data_is_a_member_error(self):
        self.assertIn(zlib.error, f.MEMBER_ERRORS)      # read 1, MINOR 1: not in the release tuple
        self.assertIn(RecursionError, f.MEMBER_ERRORS)

    def test_the_claim_wording(self):
        self.assertEqual(f.claim({"rows": "1-4", "n_scope": 222, "n_class": 8545}), "rows 1-4 (222 of 8,545)")

    def test_the_rows_label(self):
        self.assertEqual(f.rows_label([1, 2, 3, 4, 2]), "1-4")
        self.assertEqual(f.rows_label([1, 2, 4]), "1-2,4")
        self.assertEqual(f.rows_label([5]), "5")


class FullScope(Base):
    n, extra = 4, 0

    def test_two_disjoint_receipts_covering_the_class_pass(self):
        g1, g2 = self.fx.gate(rows=self.fx.rows[:2]), self.fx.gate(rows=self.fx.rows[2:])
        r, rep = self.fx.run_f0(self.fx.argv(scope="full", gates=[g1, g2], members=None))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("C-COMPLETE PASS: closure and coverage (F0, 8,545) 4/4 verified", r.stdout)
        self.assertIn("C-GATE PASS: 4 member(s) held to 2 gate receipt(s), 0 failed", r.stdout)
        self.assertEqual(rep["schema"], "ensemble-class-verify/1")
        self.assertEqual(rep["mode"], "f0-gate-full")
        self.assertEqual(rep["roster"]["sha256"], sha(self.fx.roster.read_bytes()))

    def test_a_union_short_of_the_class_is_refused(self):
        """Ruling (b): C-COMPLETE over the release class."""
        self.refused("bind 3 of the class's 4 roster members", scope="full", members=None,
                     gates=[self.fx.gate(rows=self.fx.rows[:3])])

    def test_overlapping_receipts_are_refused(self):
        """Ruling (b)."""
        self.refused("gate receipts overlap: 1 member(s)", scope="full", members=None,
                     gates=[self.fx.gate(rows=self.fx.rows[:3]), self.fx.gate(rows=self.fx.rows[2:])])

    def test_full_takes_no_members_table(self):
        self.refused("--f0-members is for --scope rows", scope="full",
                     gates=[self.fx.gate(rows=self.fx.rows[:2]), self.fx.gate(rows=self.fx.rows[2:])])

    def test_each_receipt_holds_its_own_code_pin(self):
        g1, g2 = self.fx.gate(rows=self.fx.rows[:2]), self.fx.gate(rows=self.fx.rows[2:], code="d" * 64)
        r, _ = self.fx.run_f0(self.fx.argv(scope="full", gates=[g1, g2], members=None, codes={1: "d" * 64}))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.refused("made by gate code " + "d" * 64, scope="full", members=None, gates=[g1, g2])


class GateResult(Base):
    """G1: the receipt itself."""

    def test_a_gate_fail_is_refused(self):
        self.refused("says verdict=FAIL", gates=[self.fx.gate(verdict="FAIL")])

    def test_another_gate_revision_is_refused(self):
        self.refused(f"made by gate code {'d' * 64}, not --expect-gate-code-sha256", gates=[self.fx.gate(code="d" * 64)])

    def test_fetch_submit_and_anchor_must_be_the_files_read(self):
        other = self.d / "other.s.out"
        other.write_bytes(b"another fetch\n")
        self.refused("names fetch=", fetches={0: other})
        self.refused("names submit=", submits={0: other})
        self.refused("names anchor=", anchors={0: other})

    def test_the_receipt_pin(self):
        self.refused("the gate receipt", gate_shas={0: "e" * 64})

    def test_pins_must_be_hex(self):
        self.refused("a gate pin is not 64 hex", codes={0: "XYZ"})

    def test_the_options_repeat_together(self):
        argv = self.fx.argv()
        for opt in ("--gate-fetch", "--gate-submit", "--gate-anchor"):
            with self.subTest(opt=opt):
                i = argv.index(opt)
                r, _ = self.fx.run_f0(argv[:i] + argv[i + 2:])
                self.assertEqual(r.returncode, 2)
                self.assertIn("repeat together", r.stderr)
        for opt in ("--gate-fetch", "--gate-submit", "--gate-anchor"):   # every list present, one a value longer
            with self.subTest(extra=opt):
                i = argv.index(opt)
                r, _ = self.fx.run_f0(argv[:i + 2] + argv[i:i + 2] + argv[i + 2:])
                self.assertEqual(r.returncode, 2)
                self.assertIn("repeat together", r.stderr)

    def test_an_edited_bind_line_breaks_bind(self):
        binds = [self.fx.bind_line(x) for x in sorted(self.fx.rows, key=lambda x: x["member"])]
        good = sha("".join(f"{b}\n" for b in binds).encode())
        binds[1] = self.fx.bind_line(self.fx.rows[1], product="e" * 64)
        self.refused("BIND lines hash to", gates=[self.fx.gate(binds=binds, bind=good)])

    def test_bind_order_and_repeats(self):
        binds = [self.fx.bind_line(x) for x in sorted(self.fx.rows, key=lambda x: x["member"])]
        self.refused("strictly increasing member order", gates=[self.fx.gate(binds=[binds[1], binds[0], binds[2]])])
        self.refused("strictly increasing member order", gates=[self.fx.gate(binds=[binds[0], binds[0], binds[1]])])

    def test_the_bind_grammar(self):
        good = self.fx.bind_line(self.fx.rows[0])
        for bad in (good.replace(" tsv=", " tsv=x"), good + " extra=1", good.replace("product=", "PRODUCT="),
                    good.replace("BIND f0m0", "BIND f0m0/x"), re.sub(r"side=([0-9a-f]{64})", lambda m: "side=" +
                                                                       m.group(1).upper(), good)):
            with self.subTest(bad=bad[:40]):
                binds = [bad] + [self.fx.bind_line(x) for x in self.fx.rows[1:]]
                self.refused("outside the grammar", gates=[self.fx.gate(binds=binds)])

    def test_the_bind_block_is_one_block_before_gate_result(self):
        binds = [self.fx.bind_line(x) for x in self.fx.rows]
        self.refused("not one block", gates=[self.fx.gate(binds=binds[:1] + ["MEMBER f0m0 PASS"] + binds[1:])])
        self.refused("not one block", gates=[self.fx.gate(header=("BIND early", "PASS R-FETCH run : ok"), binds=binds)])
        late = [f"MEMBER {x['member'][:-4]} PASS (9/9 criteria)" for x in self.fx.rows] + ["BIND late"]
        self.refused("not one block", gates=[self.fx.gate(summary=late)])
        self.refused("not one block", gates=[self.fx.gate(binds=[])])

    def test_the_gate_s_own_lines_around_the_block(self):
        rows = sorted(self.fx.rows, key=lambda r: r["member"])
        n = len(rows)
        member = [f"MEMBER {r['member'][:-4]} PASS (9/9 criteria)" for r in rows]
        failed, verdict = "FAILED criteria: none", f"VERDICT PASS ({n}/{n} members; R-FETCH, R-ROSTER, R-DEPLOY, " \
                                                   f"R-RUNREC, C-BIND-CLASS)"
        for summary, needle in (
                ([], "line(s) between its BIND block"),
                (member[:-1] + [failed, verdict], "line(s) between its BIND block"),
                (member + [failed, verdict, "extra"], "line(s) between its BIND block"),
                ([member[1], member[0]] + member[2:] + [failed, verdict], "MEMBER line for f0m0"),
                (member[:1] + [member[1].replace(" PASS ", " FAIL ")] + member[2:] + [failed, verdict],
                 "MEMBER line for f0m1"),
                (member[:1] + [member[1].replace("9/9", "8/9")] + member[2:] + [failed, verdict], "MEMBER line for f0m1"),
                (member[:1] + [member[1].replace("9/9", "0/0")] + member[2:] + [failed, verdict], "MEMBER line for f0m1"),
                (member[:1] + [member[1] + " x"] + member[2:] + [failed, verdict], "MEMBER line for f0m1"),
                (member + ["FAILED criteria: R-RUNREC 1", verdict], "not FAILED criteria: none"),
                (member + [failed, verdict.replace("VERDICT PASS", "VERDICT FAIL")], "VERDICT line"),
                (member + [failed, verdict.replace(f"({n}/{n}", f"({n}/{n + 1}")], "VERDICT line"),
                (member + [failed, verdict.replace(f"({n}/{n}", f"({n + 1}/{n + 1}")], "VERDICT line")):
            with self.subTest(summary=summary):
                self.refused(needle, gates=[self.fx.gate(summary=summary)])
        for before in ([], [f"PASS C-BIND-CLASS run : {n}/{n + 1} roster members PASS C-BIND"],
                       [f"FAIL C-BIND-CLASS run : {n}/{n} roster members PASS C-BIND"]):
            with self.subTest(before=before):
                self.refused("does not follow PASS C-BIND-CLASS", gates=[self.fx.gate(before=before)])
        self.refused("does not follow PASS C-BIND-CLASS", gates=[self.fx.gate(header=(), before=[])])

    def test_the_last_line_is_gate_result(self):
        self.refused("last line is not GATE-RESULT", gates=[self.fx.gate(tail=("trailing",))])

    def test_nothing_may_follow_the_verdict(self):
        g = self.fx.gate()
        g.write_bytes(g.read_bytes()[:-1] + b" extra\n")
        self.refused("last line is not GATE-RESULT", gates=[g])

    def test_crlf_is_refused(self):
        self.refused("not LF-terminated", gates=[self.fx.gate(crlf=True)])
        # read 1: a CR only in the preamble, so the final-line rule cannot refuse it instead
        self.refused("not LF-terminated", gates=[self.fx.gate(header=("F0 pre-verdict (fixture)\r", "PASS R-FETCH run : ok"))])
        g = self.fx.gate()
        g.write_bytes(g.read_bytes()[:-1])             # no final LF
        self.refused("not LF-terminated", gates=[g])

    def test_a_bind_member_outside_the_release_class_is_refused(self):
        binds = [self.fx.bind_line(x) for x in self.fx.rows] + [self.fx.bind_line(self.fx.rows[2]).replace(
            "BIND f0m2", "BIND zz9")]
        self.refused("not release roster members", gates=[self.fx.gate(binds=binds)])


# Written out, not f.CONSUMED: a loop over the module's own tuple skips a field the module stops consuming
# (mutants G27-G32 survived run 15 that way).
CONSUMED = ("product", "side", "record", "done", "sums", "rerun")


class CGate(Base):
    """G3: each consumed digest the gate bound must be the one this run read."""

    def test_the_consumed_fields(self):
        self.assertEqual(f.CONSUMED, CONSUMED)

    def test_each_moved_digest_fails_its_member(self):
        for k in CONSUMED:
            with self.subTest(field=k):
                binds = [self.fx.bind_line(x, **({k: "e" * 64} if x["member"] == "f0m1.npz" else {}))
                         for x in self.fx.rows]
                self.gate_failed(f"C-GATE: the gate bound f0m1's {k} at {'e' * 64}", gates=[self.fx.gate(binds=binds)])

    def test_a_dash_in_a_consumed_field_fails(self):
        for k in CONSUMED:
            with self.subTest(field=k):
                binds = [self.fx.bind_line(x, **({k: "-"} if x["member"] == "f0m1.npz" else {})) for x in self.fx.rows]
                self.gate_failed(f"has no {k} digest (-)", gates=[self.fx.gate(binds=binds)])

    def test_a_reference_free_member_s_dash_rerun_fails(self):
        """Read 1 (G26): a reference-free (B) member has rerun_sha256 "-" and the release checks hash no rerun result,
        so with the gate's rerun path in the input table and rerun=- in its BIND line, digest equality alone would
        hold it. The dash rule fails it."""
        (self.d / "rf").mkdir()
        self.fx = F0Fixture(self.d / "rf", mode="reference-free", rows=[1, 1, 2])
        self.fx.rows = [dict(r, rerun=f"rerun-gpu-{r['member'][:-4]}.json") for r in self.fx.rows]
        self.fx.write()
        self.assertEqual(self.fx.rows[1]["rerun_sha256"], "-")
        self.gate_failed("has no rerun digest (-)")

    def test_tsv_is_not_consumed(self):
        binds = [self.fx.bind_line(x, tsv="-") for x in self.fx.rows]
        r, _ = self.fx.run_f0(self.fx.argv(gates=[self.fx.gate(binds=binds)]))
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_the_rerun_path_must_be_the_gate_s(self):
        r1 = self.fx.rows[1]
        (self.fx.root / "reruns").mkdir()
        shutil.copyfile(self.fx.root / r1["rerun"], self.fx.root / "reruns/f0m1.json")
        r1["rerun"] = "reruns/f0m1.json"
        self.fx.write()
        self.gate_failed("not the gate's rerun-gpu-f0m1.json")

    def test_the_product_must_be_in_the_gate_s_out_dir(self):
        shutil.rmtree(self.d)
        self.d.mkdir()
        self.fx = F0Fixture(self.d, n=3, extra=1, rows=[1, 1, 2], tasks={"f0m1": "out-gpu-f0m1x"})
        self.gate_failed("the manifest's product is out-gpu-f0m1x/f0m1.npz, not the gate's out-gpu-f0m1/f0m1.npz")

    def test_the_release_b_bindings_still_run(self):
        """The gate bound these bytes, but bind_b refuses them: a rerun whose saved digest is not the reference."""
        r1 = self.fx.rows[1]
        p = self.fx.root / r1["rerun"]
        doc = json.loads(p.read_text())
        doc["rows"][0]["saved_sha256"] = "e" * 64
        p.write_text(json.dumps(doc, indent=1) + "\n")
        r1["rerun_sha256"] = sha(p.read_bytes())
        self.fx.write()
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 3, r.stderr)
        self.assertIn("the rerun result's row", rep["failed"]["f0m1.npz"])
        self.assertEqual(rep["C-GATE"]["failed"], {})

    def test_the_one_run_check_comes_before_c_gate(self):
        """Read 1, MAJOR: two gate-bound members of one run (f0m1 made with f0m0's content) both pass the release
        checks and C-GATE alone; the one-run check removes both, so C-GATE must not count them as held."""
        (self.d / "one-run").mkdir()
        self.fx = F0Fixture(self.d / "one-run", twin={"f0m1.npz": "f0m0.npz"}, rows=[1, 1, 2])
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        for name, other in (("f0m0.npz", "f0m1.npz"), ("f0m1.npz", "f0m0.npz")):
            self.assertIn(f"is also member(s) ['{other}']'s", rep["failed"][name])
        self.assertEqual(sorted(rep["members"]), ["f0m2.npz"])
        self.assertEqual(rep["C-GATE"]["n_bound"], 1)
        self.assertEqual(rep["C-GATE"]["failed"], {})
        self.assertFalse(rep["C-GATE"]["pass"])
        self.assertFalse(rep["C-COMPLETE-SCOPED"]["pass"])

    def test_a_c_gate_failure_still_enters_the_one_run_check(self):
        """A member that fails C-GATE is still scanned by product identity (the release verifier scans every member
        its checks passed): f0m1, run from f0m0's content, with a moved BIND digest, fails both rules and takes f0m0
        with it."""
        (self.d / "one-run").mkdir()
        self.fx = F0Fixture(self.d / "one-run", twin={"f0m1.npz": "f0m0.npz"}, rows=[1, 1, 2])
        r0, r1 = self.fx.rows[0], self.fx.rows[1]
        self.assertNotEqual(r0["product_sha256"], r1["product_sha256"])     # only the identity pairs them
        self.assertNotEqual(r0["side_sha256"], r1["side_sha256"])
        binds = [self.fx.bind_line(x, **({"rerun": "e" * 64} if x["member"] == "f0m1.npz" else {}))
                 for x in self.fx.rows]
        r, rep = self.fx.run_f0(self.fx.argv(gates=[self.fx.gate(binds=binds)]))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertIn("is also member(s) ['f0m1.npz']'s", rep["failed"]["f0m0.npz"])
        self.assertNotIn("f0m0.npz", rep["members"])

    def test_a_release_failure_is_not_a_c_gate_failure(self):
        """A member the release checks fail is failed there, before C-GATE."""
        r1 = self.fx.rows[1]
        p = self.fx.root / r1["product"]
        os.chmod(p, 0o644)
        p.write_bytes(p.read_bytes() + b"x")
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 3)
        self.assertIn("f0m1.npz", rep["failed"])
        self.assertEqual(rep["C-GATE"]["failed"], {})
        self.assertEqual(rep["C-GATE"]["n_bound"], 2)
        self.assertFalse(rep["C-GATE"]["pass"])                # f0m1 was never held to the gate


WRITERS3 = ["s5p_nullexp", "s5n_pseudo", "pvl_unfold"]       # rows 1-4's three writers (F0 R2, job 63539428)
# each writer's role in rows 1-4 (DIR-RULING-F0-ROLE-1220: pseudo 140, expectation 80, closure 2); rows 5-6 are
# s5p_nullexp in role null (ens_s5p_nullexp.py: "expectation" if --expectation else "null")
ROLE_OF = {"s5p_nullexp": "expectation", "s5n_pseudo": "pseudo", "pvl_unfold": "closure"}
#: the shared set a real F0 (B) member records (ens_capture.code_digests' keys; F0 R2's s5n_pseudo member,
#: f0-20261213/fetch-run-20261220/fetch-20261220T023345Z/s.out :30582-30587 without its own module); digests from there
REAL_SHAPE = {
    "ens_capture.py": "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f",
    "ensemble_common.py": "6ea6b9feda843707254f98f59614c9ab829754a84ac53866fc0a1e666587ea70",
    "ensemble_data.py": "cbf4d99c61b1dd98540723129a087766350d3ca06bc4b97e2bf7108c75a7eac6",
    "ess_capture.py": "4755681f6ba8bd5060fe6ed4902e940b71e3b641d87c978a1f8016faaec468da",
    "evw5d.py": "f6f5bbb5ea1c0c7a704dfcd64e1f214c587db1e64db3d9c9ae4e943ac01ad990",
}
#: ens_capture.py: F0 ran 5bd80211 (the BOUND_MOVED fix); the final pilot's m5/m6/m7 recorded fde4651f
#: (final-members-20261210/make_final_c.py :424-425 on this branch, BOUND_MOVED's key and value)
ENS_CAPTURE_F0 = "5bd80211121a10fcd62bb0040da802c672e95a380351636064ea078900b78b1f"
ENS_CAPTURE_PILOT = "fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5"


class SameCode(Base):
    """G5, C-SAMECODE per writer (DIR-RULING-F0-SAMECODE-1220 (a); DIR-RULING-F0-SAMECODE-REF-1220 (i))."""

    def setUp(self):
        super().setUp()
        (self.d / "w3").mkdir()
        self.fx = F0Fixture(self.d / "w3", n=3, rows=[1, 1, 2], writers=WRITERS3)

    def incomplete(self, needle, **kw):
        r, rep = self.fx.run_f0(self.fx.argv(**kw))
        self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("verdict=SCOPED_INCOMPLETE "), r.stdout)
        self.assertIn(needle, rep["code_error"])
        self.assertIn("(C-SAMECODE)" if "--expect-code-sha256" not in needle else "", rep["code_error"])
        self.assertFalse(rep["C-COMPLETE-SCOPED"]["pass"])
        self.assertEqual(rep["C-COMPLETE-SCOPED"]["n_failed"], 0)          # C-SAMECODE fails the class, no member
        self.assertTrue(rep["C-GATE"]["pass"])
        return rep

    def test_three_writers_each_at_its_validation_pass(self):
        """the R2 shape: three writers, each one code set equal to its validation's, the shared modules one blob"""
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("verdict=SCOPED_PASS "), r.stdout)
        self.assertNotIn("code_error", rep)
        self.assertTrue(rep["code_uniform"])
        self.assertEqual(rep["code_sha256"], {w: {ROLE_OF[w]: self.fx.code_of(w)} for w in WRITERS3})
        self.assertEqual(len({json.dumps(c, sort_keys=True) for r in rep["code_sha256"].values() for c in r.values()}),
                         3)
        self.assertEqual({m["writer"]: m["role"] for m in rep["members"].values()}, ROLE_OF)

    def test_stop_a_writer_validated_in_another_role_fails(self):
        """STOP (DIR-RULING-F0-ROLE-1220): s5p_nullexp's members run in role expectation; a validation of
        s5p_nullexp in role null (pilot m5's), at the very same code set, does not stand in, so the class FAILS"""
        rep = self.incomplete("names no validation for (writer, role) ['s5p_nullexp/expectation']",
                              code=self.fx.code_map(roles_as={("s5p_nullexp", "expectation"): "null"}))
        self.assertEqual(rep["code_sha256"]["s5p_nullexp"], {"expectation": self.fx.code_of("s5p_nullexp")})

    def test_one_writer_in_two_roles_needs_both_validations(self):
        """rows 4 and 5 shape: s5p_nullexp in roles expectation and null, one code set; the map names both: PASS;
        without the null role's validation: FAIL"""
        (self.d / "roles2").mkdir()
        self.fx = F0Fixture(self.d / "roles2", n=3, rows=[4, 4, 5], writers=["s5p_nullexp"] * 3, roles={2: "null"})
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(set(rep["code_sha256"]["s5p_nullexp"]), {"expectation", "null"})
        self.incomplete("names no validation for (writer, role) ['s5p_nullexp/null']",
                        code=self.fx.code_map(drop_roles=(("s5p_nullexp", "null"),)))

    def test_a_run_record_with_no_role_fails(self):
        for i, role in enumerate((None, "")):
            (self.d / f"norole{i}").mkdir()
            self.fx = F0Fixture(self.d / f"norole{i}", n=3, rows=[1, 1, 2], writers=WRITERS3, roles={1: role})
            with self.subTest(role=role):
                self.incomplete("f0m1.npz's run record names no role: the check is per writer and role")

    def test_stop_a_writer_blob_off_its_validation_fails(self):
        """STOP (the director): a member whose writer blob is not its writer's validation's FAILS"""
        rep = self.incomplete("is not that (writer, role)'s validation's",
                              code=self.fx.code_map({"s5n_pseudo": {"ens_s5n_pseudo.py": "9" * 64}}))
        self.assertIn("['s5n_pseudo/pseudo']", rep["code_error"])
        self.assertIn("ens_s5n_pseudo.py", rep["code_error"])

    def test_a_shared_module_off_the_validation_fails(self):
        rep = self.incomplete("is not that (writer, role)'s validation's",
                              code=self.fx.code_map({"s5p_nullexp": {"ensemble_common.py": "9" * 64}}))
        self.assertIn("ensemble_common.py", rep["code_error"])

    def test_a_shared_module_differing_between_writers_fails_even_at_each_validation(self):
        """the shared modules are one blob across ALL members: a map that matches each writer cannot excuse it"""
        (self.d / "split").mkdir()
        odd = dict(F0Fixture.code_of(self.fx, "s5n_pseudo"), **{"ensemble_common.py": "8" * 64})
        self.fx = F0Fixture(self.d / "split", n=3, rows=[1, 1, 2], writers=WRITERS3, codes={1: odd})
        self.assertEqual(self.fx.group_code["s5n_pseudo"]["pseudo"], odd)  # the map holds the odd set: it matches
        self.incomplete("['ensemble_common.py'] have more than one digest across the members")

    def test_a_writer_whose_members_record_two_module_blobs_fails(self):
        (self.d / "two").mkdir()
        self.fx = F0Fixture(self.d / "two", n=3, rows=[1, 1, 2], writers=["s5n_pseudo"] * 3,
                            codes={2: dict(F0Fixture.code_of(self.fx, "s5n_pseudo"), **{"ens_s5n_pseudo.py": "7" * 64})})
        self.incomplete("['ens_s5n_pseudo.py'] have more than one digest")

    def test_a_writer_whose_members_record_two_file_sets_fails(self):
        (self.d / "sets").mkdir()
        short = {k: x for k, x in F0Fixture.code_of(self.fx, "s5n_pseudo").items() if k != "ens_s5n_pseudo.py"}
        self.fx = F0Fixture(self.d / "sets", n=3, rows=[1, 1, 2], writers=["s5n_pseudo"] * 3, codes={2: short})
        self.incomplete("(writer, role) ['s5n_pseudo/pseudo']: their members record more than one code set")

    def test_a_writer_absent_from_the_map_fails(self):
        self.incomplete("names no validation for (writer, role) ['pvl_unfold/closure']",
                        code=self.fx.code_map(drop=("pvl_unfold",)))

    def test_an_extra_file_in_the_validation_fails(self):
        rep = self.incomplete("is not that (writer, role)'s validation's",
                              code=self.fx.code_map({"pvl_unfold": {"ens_extra.py": "6" * 64}}))
        self.assertIn("ens_extra.py", rep["code_error"])

    def test_no_reference_cannot_pass(self):
        self.incomplete("no --expect-code-sha256: C-SAMECODE needs each (writer, role)'s PASSING 135 validation",
                        code=None)

    def test_the_one_set_and_the_per_writer_maps_are_refused(self):
        """the one-set map and the role-less writer -> {file -> sha256} map (#2452 before DIR-RULING-F0-ROLE-1220)"""
        for name, doc in (("flat", self.fx.code_of("s5n_pseudo")),
                          ("writer", {w: self.fx.code_of(w) for w in WRITERS3})):
            path = self.d / f"{name}.json"
            path.write_text(json.dumps(doc) + "\n")
            with self.subTest(map=name):
                self.refused("is not a JSON object of writer -> {role -> {file -> sha256}}", code=path)

    def test_malformed_maps_are_refused(self):
        ok = {"a.py": "0" * 64}
        for i, doc in enumerate(({}, {"s5n_pseudo": {}}, {"": {"pseudo": ok}}, {"s5n_pseudo": {"": ok}},
                                 {"s5n_pseudo": {"pseudo": {}}}, {"s5n_pseudo": {"pseudo": {"a.py": "0" * 63}}},
                                 {"s5n_pseudo": {"pseudo": {"": "0" * 64}}}, {"s5n_pseudo": ["pseudo"]},
                                 ["s5n_pseudo"])):
            bad = self.d / f"bad{i}.json"
            bad.write_text(json.dumps(doc) + "\n")
            with self.subTest(doc=doc):
                self.refused("is not a JSON object of writer -> {role -> {file -> sha256}}", code=bad)

    def test_samecode_unit_cases(self):
        m = lambda w, c, role="r": {"writer": w, "role": role, "code_sha256": c}
        a, b = {"x.py": "1" * 64, "w1.py": "2" * 64}, {"x.py": "1" * 64, "w2.py": "3" * 64}
        self.assertEqual(f.samecode({}, None), (None, False, None))
        self.assertEqual(f.samecode({"p": m("w1", a), "q": m("w2", b)}, {"w1": {"r": a}, "w2": {"r": b}}),
                         ({"w1": {"r": a}, "w2": {"r": b}}, True, None))
        self.assertEqual(f.samecode({"p": m("w1", a, "s"), "q": m("w1", a, "t")}, {"w1": {"s": a, "t": a}}),
                         ({"w1": {"s": a, "t": a}}, True, None))
        self.assertIn("records no writer", f.samecode({"p": m(None, a)}, {"w1": {"r": a}})[2])
        self.assertIn("records no writer", f.samecode({"p": m("", a)}, {"w1": {"r": a}})[2])
        self.assertIn("names no role", f.samecode({"p": m("w1", a, None)}, {"w1": {"r": a}})[2])
        self.assertIn("names no role", f.samecode({"p": m("w1", a, "")}, {"w1": {"r": a}})[2])
        self.assertIn("['w1/t']", f.samecode({"p": m("w1", a, "s"), "q": m("w1", a, "t")}, {"w1": {"s": a}})[2])
        self.assertIsNotNone(f.samecode({"p": m("w1", a), "q": m("w2", b)}, {"w1": {"r": a}, "w2": {"r": a}})[2])


class SameCodeEnsCapture(Base):
    """DIR-RULING-2452-ENSCAPTURE-TEST-1220: C-SAMECODE on a real-shaped code set. F0's members record ens_capture.py at
    5bd80211; a validation that recorded the final pilot's fde4651f is not their writer's, so the class is INCOMPLETE."""

    incomplete = SameCode.incomplete

    def setUp(self):
        super().setUp()
        (self.d / "real").mkdir()
        self.fx = F0Fixture(self.d / "real", n=3, rows=[1, 1, 2], writers=WRITERS3, base=REAL_SHAPE)

    def test_the_fixture_records_the_real_key_set(self):
        for w in WRITERS3:
            self.assertEqual(set(self.fx.code_of(w)), {"ens_capture.py", "ensemble_common.py", "ensemble_data.py",
                                                       "evw5d.py", "ess_capture.py", f"ens_{w}.py"}, w)
            self.assertEqual(self.fx.writer_code[w]["ens_capture.py"], ENS_CAPTURE_F0, w)

    def test_stop_members_at_5bd80211_against_a_validation_at_fde4651f(self):
        """STOP: the map gives s5n_pseudo the final pilot's ens_capture.py, its members recorded F0's"""
        rep = self.incomplete("is not that (writer, role)'s validation's",
                              code=self.fx.code_map({"s5n_pseudo": {"ens_capture.py": ENS_CAPTURE_PILOT}}))
        self.assertIn("ens_capture.py", rep["code_error"])
        self.assertIn("['s5n_pseudo/pseudo']", rep["code_error"])

    def test_every_writer_at_fde4651f_names_all_three(self):
        rep = self.incomplete("is not that (writer, role)'s validation's",
                              code=self.fx.code_map({w: {"ens_capture.py": ENS_CAPTURE_PILOT} for w in WRITERS3}))
        self.assertIn("ens_capture.py", rep["code_error"])
        for w in WRITERS3:
            self.assertIn(w, rep["code_error"])

    def test_control_the_map_at_5bd80211_passes(self):
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue(r.stdout.startswith("verdict=SCOPED_PASS "), r.stdout)
        self.assertNotIn("code_error", rep)
        self.assertTrue(rep["C-GATE"]["pass"])
        self.assertEqual({w: c[ROLE_OF[w]]["ens_capture.py"] for w, c in rep["code_sha256"].items()},
                         {w: ENS_CAPTURE_F0 for w in WRITERS3})


class RepeatNA(Base):
    """C-REPEAT's print with nothing to witness (the director, tier3's finding, 2026-12-20); the verdict unchanged."""

    def test_an_all_reproduction_roster_prints_na_and_passes(self):
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(rep["C-REPEAT"]["n_reference_free"], 0)
        self.assertTrue(r.stdout.rstrip("\n").endswith("; " + f.REPEAT_NA), r.stdout)
        self.assertNotIn("witness(es)", r.stdout)

    def test_the_full_scope_prints_na_too(self):
        g1 = self.fx.gate(rows=self.fx.rows)
        self.fx.roster_rows = [x for x in self.fx.roster_rows if not x["file_name"].startswith("r56_")]
        self.fx.write()
        r, rep = self.fx.run_f0(self.fx.argv(scope="full", gates=[g1], members=None))
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(r.stdout.splitlines()[1], f.REPEAT_NA)

    def report(self, scope="rows", **repeat):
        rep = {"C-REPEAT": dict({"pass": True, "witnesses": [], "failed": {}, "missing_nodes": [],
                                 "missing_writers": [], "n_reference_free": 0}, **repeat),
               "C-GATE": {"pass": True, "n_bound": 1, "failed": {}}, "gates": [{}]}
        c = {"pass": True, "n_roster": 1, "n_verified": 1, "n_missing": 0, "n_failed": 0}
        if scope == "rows":
            rep.update({"C-COMPLETE-SCOPED": c, "scope": {"n_class": 2, "n_scope": 1, "rows": "1"}})
        else:
            rep["C-COMPLETE"] = c
        return rep

    def test_an_unwitnessed_reference_free_member_is_exit_3_never_na(self):
        """one reference-free member and no witness: C-REPEAT FAILS (exit 3), and the print is never N/A"""
        for scope in ("rows", "full"):
            rep = self.report(scope, **{"pass": False, "n_reference_free": 1, "missing_nodes": ["nid00100"],
                                        "missing_writers": ["s5n_pseudo"]})
            with self.subTest(scope=scope):
                lines, code = f.verdict(Namespace(scope=scope, repeats=None, klass=f.F0_CLASS), rep)
                self.assertEqual(code, 3)
                self.assertNotIn("N/A", "\n".join(lines))
                self.assertIn("C-REPEAT FAIL" if scope == "full" else "C-REPEAT 0 witness(es)", "\n".join(lines))

    def test_given_repeats_are_never_na(self):
        for scope in ("rows", "full"):
            lines, code = f.verdict(Namespace(scope=scope, repeats=Path("r.tsv"), klass=f.F0_CLASS), self.report(scope))
            self.assertEqual(code, 0)
            self.assertNotIn("N/A", "\n".join(lines))

    def test_na_changes_no_verdict(self):
        for scope in ("rows", "full"):
            for ok in (True, False):
                rep = self.report(scope)
                rep["C-GATE"]["pass"] = ok
                lines, code = f.verdict(Namespace(scope=scope, repeats=None, klass=f.F0_CLASS), rep)
                self.assertEqual(code, 0 if ok else 3)
                self.assertIn(f.REPEAT_NA, "\n".join(lines))


class Readers(Base):
    """Ruling (a), the census: every reader of class-verify output refuses a scoped report."""

    def test_ensemble_copy_list_refuses_a_scoped_report(self):
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stderr)
        sys.path.insert(0, str(COPY))
        try:
            import ensemble_copy_list as cl
        finally:
            sys.path.remove(str(COPY))
        here = Path(cl.__file__).resolve()                       # in a mutant mirror: the mirror's own copy (director)
        self.assertTrue(here.is_relative_to(HERE.parent.resolve()), here)
        rows = v.manifest_rows(self.fx.manifest.read_bytes(), "B")
        with self.assertRaises(cl.Refused) as cm:
            cl.check_report(rep, Namespace(klass=f.F0_CLASS), rows, [], sha(self.fx.manifest.read_bytes()))
        self.assertIn("schema", str(cm.exception))
        forged = dict(rep, schema="ensemble-class-verify/1")       # even renamed, it has no C-COMPLETE to pass
        with self.assertRaises(cl.Refused):
            cl.check_report(forged, Namespace(klass=f.F0_CLASS), rows, [], sha(self.fx.manifest.read_bytes()))

    def scoped(self):
        """A scoped report, the same renamed to the class schema (it still has no C-COMPLETE), and its manifest's pin."""
        r, rep = self.fx.run_f0(self.fx.argv())
        self.assertEqual(r.returncode, 0, r.stderr)
        raw = self.fx.manifest.read_bytes()
        self.assertEqual(rep["manifest"]["sha256"], sha(raw))
        return rep, dict(rep, schema="ensemble-class-verify/1"), {"path": str(self.fx.manifest), "sha256": sha(raw), "root": str(self.d)}

    def module(self, path):
        """A reader imported from this tree (in a mutant mirror: the mirror's)."""
        spec = importlib.util.spec_from_file_location(path.stem, path)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        return m

    def pin(self, rep):
        raw = json.dumps(rep).encode()
        out = self.d / f"{sha(raw)}.json"
        out.write_bytes(raw)
        return {"path": str(out), "sha256": sha(raw)}

    def test_the_class_join_refuses_a_scoped_report(self):
        import class_join_roster139 as cj
        scoped, renamed, _ = self.scoped()
        for rep, why in ((scoped, "the report's schema is"), (renamed, "the report's class is"),
                         (dict(renamed, **{"class": "C_seed"}), "the report's kind is")):
            with self.assertRaises(cj.Incomplete) as cm:
                cj.check_part_report("C_seed", {}, rep, b"", None)
            self.assertIn(why, str(cm.exception))

    def test_the_v2_assembly_refuses_a_scoped_report(self):
        va = self.module(REPO / "nd-unfolding/v2_s1_assemble.py")
        scoped, renamed, man = self.scoped()
        for rep in (scoped, renamed):
            with self.assertRaises(va.uc.Refused) as cm:
                va.load_class("x", {"manifests": [dict(man, report=self.pin(rep))], "rosters": []}, self.d, "139")
            self.assertIn("the class verifier did not pass this manifest", str(cm.exception))

    def test_the_v2_assembly_checker_refuses_a_scoped_report(self):
        ck = self.module(HERE.parent / "v2-assembly-checker-20261222/check_v2_assembly.py")
        scoped, renamed, man = self.scoped()
        for rep, why in ((scoped, "schema"), (renamed, "C-COMPLETE.pass")):
            with self.assertRaises(ck.Refusal) as cm:
                ck.read_class(self.d, {"manifests": [dict(man, report=self.pin(rep))], "rosters": []}, "x", "139")
            self.assertIn(f"manifest: report: {why}", str(cm.exception))

    def test_the_v2_projection_check_refuses_a_scoped_report(self):
        rd = self.module(REPO / "nd-unfolding/v2_projection_check_read.py")
        scoped, renamed, man = self.scoped()
        why = "the verifier did not pass this manifest"

        def read(rep):
            one = {"manifests": [dict(man, report=self.pin(rep))], "rosters": []}
            with self.assertRaises(rd.Stop) as cm:
                rd.assembly_classes(rd.Files(), {"classes": {k: one for k in rd.expected()}}, self.d)
            return str(cm.exception)
        full = dict(renamed, **{"C-COMPLETE": {"pass": True}, "C-REPEAT": {"pass": True}})
        for rep in (scoped, renamed, dict(full, schema=scoped["schema"])):
            self.assertIn(why, read(rep))
        self.assertNotIn(why, read(full))                 # with the class keys it gets past the report, to the made-up members

    def test_the_census_of_readers(self):
        """The readers of ``ensemble-class-verify/1`` reports in the tree, read-ban paths excluded. A new reader must
        be added to this test with its own scoped-report case. It searches the COMMITTED tree (HEAD), so a mutant
        mirror, which holds only this package, gives the same answer. Test files and mutant runners are not readers. The six
        class_verify modules WRITE the schema (each builds its report) and read none. The five readers are the class
        join, ensemble_copy_list.py, version 2's assembly and its checker, and the independent projection check; each has a
        test above on a scoped report.
        Run it on a COMMIT: it cannot see a reader that is only in the working tree."""
        p = subprocess.run(["git", "-C", str(REPO), "grep", "-l", "-F", "ensemble-class-verify/1", "HEAD", "--", "*.py",
                            "*.sh", ":!*s5p*", ":!*ibu-coverage-*", ":!*receipts-cov2d*", ":!*t2a*", ":!*regrade-*",
                            ":!*COV2D-*", ":!*/read-*", ":!*/reads/*", ":!*/test_*.py", ":!*/mutants_*.py"], capture_output=True, text=True, check=True)
        got = sorted(x.removeprefix("HEAD:").split("/ensemble-20261207/", 1)[-1] for x in p.stdout.split())   # HEAD:<path>, committed
        self.assertEqual(got, ["class-verifier-20261209/class_join_roster139.py",
                               "class-verifier-20261209/class_verify_central139.py",
                               "class-verifier-20261209/class_verify_f0.py",
                               "class-verifier-20261209/class_verify_fixfree.py",
                               "class-verifier-20261209/class_verify_ms139.py",
                               "class-verifier-20261209/class_verify_roster139.py",
                               "class-verifier-20261209/ensemble_class_verify.py",
                               "copy-20261209/ensemble_copy_list.py",
                               "nd-unfolding/v2_projection_check_read.py",
                               "nd-unfolding/v2_s1_assemble.py",
                               "v2-assembly-checker-20261222/check_v2_assembly.py"])


class ReportWriter(Base):
    def test_the_report_is_exclusive(self):
        argv = self.fx.argv()
        report = Path(argv[argv.index("--report") + 1])
        report.write_text("old\n")
        r, _ = self.fx.run_f0(argv, fresh=False)
        self.assertEqual(r.returncode, 2)
        self.assertIn("exists", r.stderr)
        self.assertEqual(report.read_text(), "old\n")

    def test_publish_never_replaces_a_report(self):
        out = self.d / "r.json"                         # read 1: at publication itself, past main's precheck
        out.write_text("old\n")
        with self.assertRaises(FileExistsError):
            f.publish_report(out, "{}\n")
        self.assertEqual(out.read_text(), "old\n")

    def test_a_write_failure_leaves_no_report(self):
        class Fails(io.StringIO):
            def write(self, t):
                raise OSError("disk full")
        def opener(path, mode="r", *a, **kw):
            if "x" not in mode:
                return io.open(path, mode, *a, **kw)
            io.open(path, mode).close()                 # the exclusive create happens; the write then fails
            return Fails()
        out = self.d / "r.json"
        with mock.patch.object(f, "open", opener, create=True):
            with self.assertRaises(OSError) as cm:
                f.publish_report(out, "{}\n")
        self.assertIn("disk full", str(cm.exception))
        self.assertFalse(out.exists())

    def test_a_close_failure_leaves_no_report(self):
        closed = []

        class Fails:
            def __init__(self, fh):
                self.fh = fh

            def __enter__(self):
                return self

            def write(self, t):
                return self.fh.write(t)

            def flush(self):
                return self.fh.flush()

            def fileno(self):
                return self.fh.fileno()

            def __exit__(self, *exc):
                self.fh.close()
                closed.append(1)
                raise OSError("close failed")

        def opener(path, mode="r", *a, **kw):
            fh = io.open(path, mode, *a, **kw)
            return Fails(fh) if "x" in mode else fh
        out = self.d / "r.json"
        with mock.patch.object(f, "open", opener, create=True):
            with self.assertRaises(OSError):
                f.publish_report(out, "{}\n")
        self.assertEqual(closed, [1])
        self.assertFalse(out.exists())

    def test_the_writer_passes_verify_guard_s_audit_hook(self):
        guard_probe(self, "class_verify_f0", "publish_report")


def guard_probe(case, module, call):
    """``<module>.<call>`` under verify_guard's own audit hook, the guard as COMMITTED at HEAD (KNOWN_ISSUES 159's
    probe): a write, an existing report and a failed write; nothing blocked, one file left."""
    top = subprocess.run(["git", "-C", str(HERE), "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                         check=True).stdout.strip()
    rel = HERE.resolve().relative_to(Path(top).resolve()).parent / "verify-arrays-20261211" / "verify_guard.py"
    guard = subprocess.run(["git", "-C", top, "show", f"HEAD:{rel.as_posix()}"], capture_output=True, check=True).stdout
    case.assertIn(b'"os.link"', guard)
    d = Path(tempfile.mkdtemp(prefix="guard-"))
    try:
        gdir, out = d / "guard", d / "vdir" / "out"
        gdir.mkdir()
        out.mkdir(parents=True)
        (gdir / "verify_guard.py").write_bytes(guard)
        probe = (
            "import json, os, sys; from pathlib import Path\n"
            f"sys.path.insert(0, sys.argv[1]); sys.path.insert(0, sys.argv[4]); import {module} as m\n"
            "sys.path.insert(0, sys.argv[2]); import verify_guard as g\n"
            "out = Path(os.path.realpath(sys.argv[3])); g.OUT_ROOT.append(str(out)); sys.addaudithook(g.hook)\n"
            f"w = m.{call}\n"
            "res = {}\n"
            "w(out / 'a.json', '{}\\n')\n"
            "try:\n    w(out / 'a.json', 'other')\nexcept FileExistsError:\n    res['exists'] = 'refused'\n"
            "try:\n    w(out / 'b.json', '\\ud800')\nexcept UnicodeEncodeError:\n    res['bad'] = 'refused'\n"
            "res['blocked'] = list(g.BLOCKED); res['files'] = sorted(os.listdir(out))\n"
            "res['a'] = (out / 'a.json').read_text(); print(json.dumps(res))\n")
        p = subprocess.run([sys.executable, "-I", "-B", "-c", probe, str(HERE), str(gdir), str(out),
                            str(REPO / "nd-unfolding/ensemble")], capture_output=True, text=True, timeout=120)
        case.assertEqual(p.returncode, 0, p.stderr)
        case.assertEqual(json.loads(p.stdout),
                         {"exists": "refused", "bad": "refused", "blocked": [], "files": ["a.json"], "a": "{}\n"})
    finally:
        shutil.rmtree(d)


# eav139's committed gate stdout, rev 3 (PR #2344).
# Repo-relative: the files are read as COMMITTED (git show HEAD:<path>, test_ensemble_class_verify.committed), so
# the test reads the same bytes in the work tree and in the mutant runner's mirror, which copies only this package.
F0_REL = HERE.relative_to(REPO).parent.as_posix() + "/f0-20261213"
REAL_OUT = F0_REL + "/gates/preverdict-run-20261219/out.txt"
REAL_OUT_SHA = "a41da384657b3854f0b17f712eb4bf87fdfff069116156350385bb22636825c9"
# eav139's gate rev 3 (f0_preverdict.py sha256), PR #2344
REAL_CODE = "ed79fa34cd77a2a34a90f274cb44061b73a6c90eb2331ef2439a9a903ff4f13c"
REAL_FETCH = F0_REL + "/fetch-run-20261218/fetch-20261218T232159Z/s.out"
REAL_SUBMIT = F0_REL + "/submit-run-20261218/submit-20261218T203233Z/s.out"
REAL_ANCHOR = REAL_FETCH                                # the legacy fetch is its own anchor today (eav139)
REAL_MEMBERS = F0_REL + "/gates/tables/f0-members.json"


class RealReceipt(unittest.TestCase):
    """eav139's committed gate stdout (the emitter-to-consumer check read 1's BLOCKER asked for). On the legacy fetch
    its verdict is FAIL, so the consumer refuses it there; the same bytes with only the gate's PASS/FAIL words set to a
    PASS are read whole, so the layout read_gate checks is the one the gate prints."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.files = {}
        for rel in (REAL_OUT, REAL_FETCH, REAL_SUBMIT, REAL_MEMBERS):
            path = Path(cls.tmp.name) / str(len(cls.files)) / Path(rel).name
            path.parent.mkdir()
            path.write_bytes(T.committed(rel))
            cls.files[rel] = path

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def args(self, path, digest):
        return path, digest, REAL_CODE, self.files[REAL_FETCH], self.files[REAL_SUBMIT], self.files[REAL_ANCHOR]

    def test_the_real_receipt_is_refused_at_its_verdict(self):
        with self.assertRaisesRegex(f.Refused, "says verdict=FAIL: no class verdict without a gate PASS"):
            f.read_gate(*self.args(self.files[REAL_OUT], REAL_OUT_SHA))

    def test_the_real_layout_is_the_one_read(self):
        lines = self.files[REAL_OUT].read_text().split("\n")[:-1]
        words = [re.sub(r"^FAIL C-BIND-CLASS run : \d+/(\d+) ", r"PASS C-BIND-CLASS run : \1/\1 ", ln) for ln in lines]
        words = [re.sub(r"^MEMBER (\S+) (?:PASS|FAIL) \(\d+/(\d+) criteria\)$", r"MEMBER \1 PASS (\2/\2 criteria)", ln)
                 for ln in words]
        words = ["FAILED criteria: none" if ln.startswith("FAILED criteria: ") else ln for ln in words]
        words = [re.sub(r"^VERDICT FAIL \(\d+/(\d+) members;", r"VERDICT PASS (\1/\1 members;", ln) for ln in words]
        words[-1] = re.sub(r" verdict=FAIL$", " verdict=PASS", words[-1])
        changed = [(a, b) for a, b in zip(lines, words) if a != b]
        self.assertTrue(changed)
        for a, b in changed:                            # only the gate's verdict words moved; no BIND line
            self.assertRegex(a, r"^(PASS |FAIL |MEMBER |FAILED criteria: |VERDICT |GATE-RESULT )")
            self.assertFalse(a.startswith("BIND"))
        with tempfile.TemporaryDirectory() as d:
            out = Path(d) / "out.txt"
            out.write_text("".join(f"{ln}\n" for ln in words))
            summary, binds = f.read_gate(*self.args(out, sha(out.read_bytes())))
        names = sorted(x["name"] for x in json.loads(self.files[REAL_MEMBERS].read_text())["members"])
        self.assertEqual(len(names), 222)
        self.assertEqual(sorted(binds), names)
        self.assertEqual(summary["n_bind"], 222)
        self.assertEqual(summary["code"], REAL_CODE)
        for m, b in binds.items():
            for k in f.CONSUMED:
                self.assertRegex(b[k], r"^[0-9a-f]{64}$", f"{m} {k}")


if __name__ == "__main__":
    unittest.main()
