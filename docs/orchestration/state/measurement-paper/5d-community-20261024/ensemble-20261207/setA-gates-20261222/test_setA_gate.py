"""setA_gate.py against REAL connect outputs: cresp135's debug connect and fetch (2026-12-16), submit, production fetch
(2026-12-17), relabelled as setA and re-hashed. The untouched cresp135 outputs must refuse; each test breaks one thing."""
import hashlib
import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import setA_gate as g  # noqa: E402

RUNS = HERE.parent / "arrays-a-run-20261211"
DBG, DF, SUB, PF = (RUNS / n for n in ("debug-20261216T072503Z", "fetch-20261216T074504Z", "submit-20261216T122338Z",
                                       "fetch-20261217T132458Z"))
OLD_M = "4f5e7267caa2aaef68fda991a94832ee77c5d12d"
MEM = "mp1s1_zero_b-_j-"
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731


def relabel(b: bytes) -> bytes:
    for old, new in ((MEM, g.MEMBER), ("arrays-a-cresp135", "arrays-a-setA"), ("arraysa-cresp135", "arraysa-setA"),
                     ("cresp135", "setA"), ("ensarradbg_cre", "ensarradbg_set"), ("ensarra_first_cre", "ensarra_first_set"),
                     ("ensarra_main_cre", "ensarra_main_set"), ("ensarra_rep_cre", "ensarra_rep_set"), (OLD_M, g.M),
                     ("dd13a0f237e983bcd9e848c029a14236d3b6f157c7dc112153c6f5bccc3b4829", g.TABLE),
                     ("83df77018fe0cdb774c34e1305a47a0611b2a9101ea39f951a67ac3c6152a879", g.PLAN),
                     ("c1cba7bfb214a82abde5580c72c9ef3c4704e73f", g.PRODUCER)):
        b = b.replace(old.encode(), new.encode())
    return b


class Fetch:
    """A fetch taken apart (preamble, blocks, log tails, manifest) and put together again with true hashes."""
    def __init__(self, d: Path):
        cp = g.packing()
        raw = (d / "s.out").read_bytes()
        pre, blocks, end = cp.fetch_sections(raw)
        self.pre = [relabel(x) for x in pre]
        self.blocks = {relabel(k.encode()).decode(): relabel(v) for k, v in blocks.items()}
        rest = relabel(raw[end:])
        i = rest.index(b"== MANIFEST")
        self.tails = rest[:i]
        lines = rest[i:].split(b"\n")
        self.head, self.rows, self.foot = lines[0], [ln.split(b"\t", 2) for ln in lines[1:-2]], lines[-2]
        self.unlist = set()

    def json(self, path, fn):
        rec = json.loads(self.blocks[path])
        fn(rec)
        self.blocks[path] = json.dumps(rec, indent=1).encode() + b"\n"

    def sacct(self, old, new):
        self.pre = [x.replace(old.encode(), new.encode()) for x in self.pre]

    def bytes(self) -> bytes:
        out = [b"\n".join(self.pre) + b"\n"]
        for p, b in self.blocks.items():
            out.append(b"== FILE %s sha256=%s bytes=%d\n" % (p.encode(), sha(b).encode(), len(b)) + b + b"\n")
        rows = {r[2]: r for r in self.rows}
        rows.update({p.encode(): [sha(b).encode(), b"%d" % len(b), p.encode()] for p, b in self.blocks.items()})
        body = [b"\t".join(r) for k, r in rows.items() if k.decode() not in self.unlist]
        return b"".join(out) + self.tails + b"\n".join([self.head, *body, self.foot, b""])


class Base(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.t = Path(t.name)

    def put(self, raw: bytes, rc="0", name="s.out"):
        d = self.t / "out"
        d.mkdir(exist_ok=True)
        (d / name).write_bytes(raw)
        (d / "s-rc.txt").write_text(rc + "\n")
        return d

    def ok(self, fn, *a):
        return fn(*a)

    def no(self, why, fn, *a):
        with self.assertRaisesRegex(g.Refused, why):
            fn(*a)


class DebugPass(Base):
    def f(self):
        return Fetch(DF)

    def test_the_relabelled_smoke_passes_and_names_its_receipt(self):
        f = self.f()
        got = g.debug_pass(self.put(f.bytes()))
        self.assertEqual(got[-1], "RECEIPT=/pscratch/sd/j/josephrb/ensemble-debug-arraysa-setA-20261216T072506Z/debug/"
                                  f"debug-run.json:{sha(f.blocks['debug/debug-run.json'])}")
        self.ok(g.debug_pass, self.put(f.bytes(), name="s.out"))

    def test_the_receipt_line_is_the_submit_launchers_argument(self):
        rec = g.debug_pass(self.put(self.f().bytes()))[-1].removeprefix("RECEIPT=")
        launcher = (HERE.parent / "arrays-a-20261210" / "connect_arrays_a.sh").read_text()
        self.assertIn(r'"$REC" =~ ^$PS/ensemble-debug-arraysa-$DCLS-[0-9]{8}T[0-9]{6}Z/debug/debug-run[.]json:[0-9a-f]{64}$',
                      launcher)
        self.assertIn('DCLS=$5; case "$5" in setA139b[34]) DCLS=setA139b2 ;; esac', launcher)      # setA: its own debug PW
        self.assertRegex(rec, r"^/pscratch/sd/j/josephrb/ensemble-debug-arraysa-setA-[0-9]{8}T[0-9]{6}Z/debug/"
                              r"debug-run[.]json:[0-9a-f]{64}$")

    def test_another_class_refuses(self):
        self.no("PW line", g.debug_pass, DF)

    def test_a_renamed_out_reads_the_same(self):
        self.ok(g.debug_pass, self.put(self.f().bytes(), name="s.out.txt"))

    def test_two_outs_refuse(self):
        self.put(self.f().bytes(), name="s.out.txt")
        self.no("not one", g.debug_pass, self.put(self.f().bytes()))

    def test_a_connect_rc_refuses(self):
        self.no("s-rc", g.debug_pass, self.put(self.f().bytes(), rc="3"))

    def test_the_job_and_every_step_must_complete(self):
        for old, new in (("|ensarradbg_set|COMPLETED|0:0|", "|ensarradbg_set|FAILED|1:0|"),
                         (f"|{g.MEMBER}|COMPLETED|0:0|", f"|{g.MEMBER}|FAILED|1:0|"),
                         ("|make-table|COMPLETED|0:0|", "|make-table|COMPLETED|0:9|"),
                         ("|ensarradbg_set|COMPLETED|", "|ensarradbg_set|RUNNING|")):
            f = self.f()
            f.sacct(old, new)
            with self.subTest(new):
                self.no("COMPLETED 0:0", g.debug_pass, self.put(f.bytes()))

    def test_the_jobid_file_must_be_sacct_s_job(self):
        f = self.f()
        f.pre = [b"debug job 63318069" if x.startswith(b"debug job") else x for x in f.pre]
        self.no("debug.jobid", g.debug_pass, self.put(f.bytes()))

    def test_each_record_field(self):
        row = lambda d: d["attempts"][g.MEMBER]                                        # noqa: E731
        cases = {"schema": lambda d: d.update(schema="x"), "class": lambda d: d.update({"class": "seeds"}),
                 "pass_all": lambda d: d.update(pass_all=1), "table": lambda d: d["table"].update(sha256="0" * 64),
                 "table path": lambda d: d["table"].update(path="/x"),
                 "producer": lambda d: d.update(producer_commit="0" * 40), "deploy": lambda d: d.update(deploy_commit="0" * 40),
                 "pass": lambda d: d.update({"pass": "main"}), "job": lambda d: d.update(slurm_job="1"),
                 "plan": lambda d: d["committed_plan"].update(sha256="0" * 64),
                 "table step": lambda d: d["table_step"].update(rc=1), "rc": lambda d: row(d).update(rc=1),
                 "verdict": lambda d: row(d).update(verdict="FAIL"), "error": lambda d: row(d).update(error="x"),
                 "one check": lambda d: row(d)["checks"].update(digests=False),
                 "a missing check": lambda d: row(d)["checks"].pop("exact_product"),
                 "node": lambda d: row(d).update(node="nid000001"), "node number": lambda d: row(d).update(node=7),
                 "slow": lambda d: row(d).update(seconds=999), "no seconds": lambda d: row(d).pop("seconds"),
                 "another member": lambda d: d["attempts"].update(x=dict(row(d)))}
        for what, fn in cases.items():
            f = self.f()
            f.json("debug/debug-run.json", fn)
            with self.subTest(what), self.assertRaises(g.Refused):
                g.debug_pass(self.put(f.bytes()))

    def test_a_cut_fetch_or_a_forged_manifest_line_refuses(self):
        f = self.f()
        whole = f.bytes()
        self.no("whole fetch", g.debug_pass, self.put(whole[:whole.rindex(b"end=")]))
        f.foot = f.foot.replace(b"rc=0", b"rc=3")
        self.no("whole fetch", g.debug_pass, self.put(f.bytes()))
        f = self.f()                                    # the review's D2: the word MANIFEST in a log line is no manifest
        i = whole.index(b"== MANIFEST (every")
        self.no("whole fetch", g.debug_pass, self.put(whole[:i] + b"log mentions == MANIFEST here\n" + self.f().foot + b"\n"))

    def test_a_block_the_manifest_does_not_list_refuses(self):
        f = self.f()
        f.unlist = {"debug/debug-run.json"}
        self.no("not in the manifest", g.debug_pass, self.put(f.bytes()))

    def test_a_missing_exit_code_refuses(self):
        d = self.put(self.f().bytes())
        (d / "s-rc.txt").unlink()
        self.no("no s-rc.txt", g.debug_pass, d)

    def test_a_malformed_repeated_or_empty_manifest_refuses(self):
        whole = self.f().bytes()
        i = whole.index(b"\n", whole.index(b"== MANIFEST (every")) + 1
        foot = whole.rindex(b"end=")
        first = whole[i:whole.index(b"\n", i) + 1]
        self.no("malformed", g.debug_pass, self.put(whole[:i] + b"x\n" + whole[i:]))
        self.no("malformed", g.debug_pass, self.put(whole[:i] + first + whole[i:]))
        self.no("manifest is empty", g.debug_pass, self.put(whole[:i] + whole[foot:]))

    def test_a_missing_record_or_marker_refuses(self):
        for p in ("debug/debug-run.json", "ENS-DEBUG-PW.json"):
            f = self.f()
            f.blocks.pop(p)
            with self.subTest(p), self.assertRaises(g.Refused) as e:
                g.debug_pass(self.put(f.bytes()))
            if p.startswith("ENS"):
                self.assertIn("debug marker", str(e.exception))

    def test_a_failed_or_empty_packing_check_refuses(self):
        real = g.packing
        self.addCleanup(setattr, g, "packing", real)
        for res in ((False, ["x"], 1), (True, ["x"], 0)):
            cp = real()
            cp.check = lambda _t, res=res: res
            g.packing = lambda cp=cp: cp
            with self.subTest(res):
                self.no("packing check does not pass", g.debug_pass, self.put(self.f().bytes()))

    def test_the_accounting_table(self):
        pre = [x.decode() for x in self.f().pre]
        want = {"ensarradbg_set"}
        self.assertEqual(g.sacct(pre, want), {"ensarradbg_set": ("63318068", "nid001141")})
        k = next(i for i, x in enumerate(pre) if x.startswith("JobID|"))
        self.no("not one sacct", g.sacct, pre + [pre[k]], want)
        self.no("not one sacct", g.sacct, pre[:k], want)
        self.no("malformed", g.sacct, pre[:k + 1], want)
        self.no("malformed", g.sacct, [*pre, "9|ensarradbg_set|COMPLETED|0:0"], want)
        self.no("allocations", g.sacct, pre, {"ensarradbg_see"})
        self.no("allocations", g.sacct, [*pre, pre[k + 1].replace("63318068", "9")], want)

    def test_a_changed_block_refuses(self):
        raw = self.f().bytes().replace(b'"pass_all": true', b'"pass_all": True', 1)
        self.no("unreadable", g.debug_pass, self.put(raw))

    def test_a_fetch_error_refuses(self):
        f = self.f()
        f.pre.append(b"FETCH-ERROR sacct rc 1")
        self.no("reported an error", g.debug_pass, self.put(f.bytes()))

    def test_the_budget_is_the_drivers(self):
        src = (HERE.parent / "arrays-a-20261210" / "run_arrays_a.py").read_text()
        self.assertEqual(re.findall(r"(?m)^MEMBER_BUDGET_S = (\d+)", src), [str(g.BUDGET_S)])

    def test_the_pins_are_the_files(self):
        pk = HERE.parent / "arrays-a-20261210"
        self.assertEqual(sha((pk / "tables" / "arrays-a-setA.json").read_bytes()), g.TABLE)
        self.assertEqual(json.loads((pk / "tables" / "arrays-a-setA.json").read_text())["producer_commit"], g.PRODUCER)


class ProdRan(Base):
    R = f"main/task-0/{g.MEMBER}/run.json"

    def f(self):
        f = Fetch(PF)
        f.blocks[self.R] = json.dumps({"verdict": "PASS", "controls": {
            "C-BIND": {"pass": True, "kind": "fix-validation"}, "C-PINS": {"pass": True}}}).encode()
        f.blocks[f"main/task-0/{g.MEMBER}/ensemble_data.done"] = b"{}"
        f.blocks[f"main/task-0/{g.MEMBER}/SHA256SUMS"] = b"x\n"
        return f

    def test_the_relabelled_chain_ran(self):
        got = g.prod_ran(self.put(self.f().bytes()))
        self.assertEqual(got[1], "IDS=63339809,63339810,63339811")
        self.assertIn("not decided here", got[-1])

    def test_each_break_refuses(self):
        m, r = "main/task-0/arrays-run.json", "repeat/task-0/arrays-run.json"
        cases = {"main failed": lambda f: f.sacct("|ensarra_main_set|COMPLETED|0:0|", "|ensarra_main_set|FAILED|1:0|"),
                 "repeat missing": lambda f: setattr(f, "pre", [x for x in f.pre if not x.startswith(b"63339811")]),
                 "deploy": lambda f: f.json(r, lambda d: d.update(deploy_commit="0" * 40)),
                 "plan": lambda f: f.json(m, lambda d: d["plan"].update(sha256="0" * 64)),
                 "pass_all": lambda f: f.json(m, lambda d: d.update(pass_all=False)),
                 "c_repeat": lambda f: f.json(r, lambda d: d["c_repeat"].update({"pass": False})),
                 "c_repeat member": lambda f: f.json(r, lambda d: d["c_repeat"]["attempts"][g.MEMBER].update({"pass": False})),
                 "c_repeat nodes": lambda f: f.json(r, lambda d: d["c_repeat"]["attempts"][g.MEMBER]["nodes"].reverse()),
                 "one control": lambda f: f.json(self.R, lambda d: d["controls"]["C-PINS"].update({"pass": False})),
                 "no control": lambda f: f.json(self.R, lambda d: d.update(controls={})),
                 "run verdict": lambda f: f.json(self.R, lambda d: d.update(verdict="FAIL")),
                 "bind kind": lambda f: f.json(self.R, lambda d: d["controls"]["C-BIND"].update(kind="x")),
                 "no run.json": lambda f: f.blocks.pop(self.R),
                 "main job id": lambda f: f.pre.__setitem__(slice(None), [
                     b"main job 1" if x.startswith(b"main job") else x for x in f.pre])}
        for what, fn in cases.items():
            f = self.f()
            fn(f)
            with self.subTest(what), self.assertRaises(g.Refused):
                g.prod_ran(self.put(f.bytes()))

    def test_one_node_for_both_refuses(self):
        f = self.f()
        f.sacct("nid001001", "nid001036")
        self.no("one node", g.prod_ran, self.put(f.bytes()))

    def test_a_debug_fetch_is_no_production_fetch(self):
        self.no("PW line", g.prod_ran, self.put(Fetch(DF).bytes()))


class Submitted(Base):
    def test_the_real_outs(self):
        got = g.submitted("debug", self.put(relabel((DBG / "s.out").read_bytes())))
        self.assertEqual(got[1:], ["IDS=63318068", "FETCH=ensemble-debug-arraysa-setA-20261216T072506Z"])
        got = g.submitted("prod", self.put(relabel((SUB / "s.out").read_bytes())))
        self.assertEqual(got[1:], ["IDS=63339809,63339810,63339811", "FETCH=ensemble-arraysa-setA-20261216T122341Z"])

    def test_refusals(self):
        raw = relabel((SUB / "s.out").read_bytes())
        self.no("SUBMITTED line", g.submitted, "prod", SUB)                                      # cresp135's
        self.no("SUBMITTED line", g.submitted, "debug", self.put(raw))
        self.no("s-rc", g.submitted, "prod", self.put(raw, rc="8"))
        self.no("STOP", g.submitted, "prod", self.put(b"STOP x\n" + raw))
        self.no("the last", g.submitted, "prod", self.put(raw + b"more\n"))
        self.no("the last", g.submitted, "prod", self.put(raw + raw.splitlines()[-1] + b"\n"))
        self.no("SUBMITTED line", g.submitted, "prod", self.put(raw.replace(b"array=0-0%1", b"array=0-9%1")))
        self.no("distinct", g.submitted, "prod", self.put(raw.replace(b"main=63339810", b"main=63339809")))


class Terminal(Base):
    ROW = "{}|n|gpu_ss11|gpu_regular|{}|0:0|a|b|c|d|e|None"

    def st(self, *rows, end="== rc 0", tail="== end\n"):
        p = self.t / "status.txt"
        p.write_text("\n".join(["status host=x", "== sacct", g.STATUS_HEAD, *(self.ROW.format(*r) for r in rows), end, tail]))
        return p

    def test_terminal_rows(self):
        self.assertEqual(len(g.terminal("1,2", self.st(("1", "COMPLETED"), ("2_0", "FAILED")))), 2)
        self.ok(g.terminal, "1", self.st(("1", "CANCELLED by 5")))

    def test_refusals(self):
        self.no("is PENDING", g.terminal, "1,2", self.st(("1", "COMPLETED"), ("2_[0%1]", "PENDING")))
        self.no("is RUNNING", g.terminal, "1", self.st(("1_0", "COMPLETED"), ("1_1", "RUNNING")))
        self.no("no row", g.terminal, "1,2", self.st(("1", "COMPLETED"), ("22", "COMPLETED")))
        self.no("sacct ended", g.terminal, "1", self.st(("1", "COMPLETED"), end="== rc 1"))
        p = self.st(("1", "COMPLETED"))
        p.write_text(p.read_text().replace("|QOS|State|", "|State|QOS|"))
        self.no("sacct header", g.terminal, "1", p)
        self.no("whole status", g.terminal, "1", self.st(("1", "COMPLETED"), tail=""))
        self.no("not numbers", g.terminal, "1;x", self.st(("1", "COMPLETED")))


class Main(Base):
    def test_exit_codes(self):
        self.assertEqual(g.main(["debug-pass", str(self.put(Fetch(DF).bytes()))]), 0)
        self.assertEqual(g.main(["debug-pass", str(DF)]), 1)
        self.assertEqual(g.main(["debug-pass", str(self.t / "none")]), 1)
        self.assertEqual(g.main(["terminal", "1", str(self.t / "none")]), 1)
        self.assertEqual(g.main(["debug-pass"]), 2)
        self.assertEqual(g.main(["submitted", "x", "y"]), 2)


if __name__ == "__main__":
    unittest.main()
