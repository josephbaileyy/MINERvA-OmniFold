"""Tests of check_reval.py. The good receipt is the REAL one of final-members' `submit` (2026-12-11, m5 m6 m7 m7b m7g),
turned into a smoke-r or submit-r receipt: m7b becomes m4e, m7g is dropped, and M, PW, tables, code set and
identities become the kind's. Each fault then changes one thing, with every sha256 in the receipt re-made, so only the
rule under test can refuse it. Run: /home/agent/miniconda3/bin/python3 test_check_reval.py  (numpy for Identity)."""
import base64
import hashlib
import io
import json
import re
import sys
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_reval as cr  # noqa: E402

E = HERE.parent
OLD = E / "final-members-run-20261211/fetch-20261211T094714Z/s.out"
OLD_M, OLD_PW, M = "07d8a932f1511d632035bf8e659b518098e0bfb7", "ensemble-final-20261211", "ab" * 20
CSR = cr.load()


def table_flags(member):
    """The flags the writer records for the member's command in the committed table (ens_s5p_nullexp.py:48, :63)."""
    row = [m for m in json.loads((cr.FM / "tables/reval-members.json").read_text())["attempts"] if m["attempt"] == member][0]
    argv = row["cmd"][row["cmd"].index("--") + 1:]
    return sorted(f for f in ("--no-nuisance", "--expectation", "--mc-fraction", "--alternative") if f in argv)


def build(kind, edit=None, raw=None):
    """edit(path, record) may change a JSON FILE section; raw(text) the free lines' text."""
    prefix, pw, roster, tables = cr.mode(kind)
    items = CSR.frame(OLD.read_bytes())
    cut = next(i for i, x in enumerate(items) if isinstance(x, str) and x.endswith(CSR.MANIFEST_HDR))
    body, rows = items[:cut], dict((x.split("\t")[2], x.split("\t")[:2]) for x in items[cut + 1:-1])

    def sub(s):
        s = s.replace(OLD_PW, pw.rsplit("/", 1)[1]).replace(OLD_M, M).replace("m7b", "m4e")
        return re.sub(r"\benspilotf_", prefix + "_", s)
    out, new, drop = [], {}, False
    for x in body:
        if isinstance(x, str):
            if x.startswith("== TAIL"):
                drop = "/m7g." in x
            if drop or re.match(r"\d+\.\d+\|m7g\|", x):
                continue
            out.append(sub(x))
            continue
        drop = False
        if "/m7g/" in x[0]:
            continue
        path, text = sub(x[0]), sub(x[2].decode())
        if path.endswith(".out"):
            text = text.replace(" m7g=rc0", "")
        if path.endswith(".json"):
            d = json.loads(text)
            if path.endswith(("pilot-run.json", "c-repeat.json")):
                d["attempts"].pop("m7g")
            if path.endswith("pilot-run.json"):
                d["tables"] = [{**d["tables"][0], "path": f"{pw}/deploy/wrapper/{t.rsplit(':', 1)[0]}",
                                "sha256": t.rsplit(":", 1)[1]} for t in tables.split()]
            if "/RUN-" in path:
                a = path[len(pw) + 1:].split("/")[1]
                d["writer"], d["role"] = cr.MEMBERS[a]
                if d["writer"] == "s5p_nullexp":
                    d["development_flags"] = table_flags(a)
                d["class"], d["code_sha256"] = cr.CLASS, dict(cr.CODE[d["writer"]])
                if a in cr.IDENTITY[kind]:
                    d["side_files"][0]["product_identity_sha256"] = cr.IDENTITY[kind][a]
            if edit:
                edit(path[len(pw) + 1:], d)
            text = json.dumps(d)
        out.append((path, text.encode()))
        new[path[len(pw) + 1:]] = text.encode()
    man = {sub(k): v for k, v in rows.items() if "m7g" not in k}
    man.update({k: [hashlib.sha256(v).hexdigest(), str(len(v))] for k, v in new.items()})
    buf = b""
    for x in out:
        buf += (x.encode() + b"\n") if isinstance(x, str) else (
            f"== FILE {x[0]} sha256={hashlib.sha256(x[1]).hexdigest()} bytes={len(x[1])}\n".encode() + x[1] + b"\n")
    buf += (CSR.MANIFEST_HDR + "\n" + "".join(f"{h}\t{n}\t{k}\n" for k, (h, n) in sorted(man.items()))
            + items[-1] + "\n").encode()
    return raw(buf) if raw else buf


def fault(member, key, value, passes=("main", "repeat")):
    def edit(rel, d):
        p = rel.split("/")
        if "/RUN-" in rel and p[1] == member and p[0] in passes:
            if key == "identity":
                d["side_files"][0]["product_identity_sha256"] = value
            elif key.endswith(".py"):
                d["code_sha256"][key] = value
            else:
                d[key] = value
    return edit


class Rule(unittest.TestCase):
    def refused(self, blob, text, kind="smoke-r", m=M):
        with self.assertRaises(Exception) as c:
            cr.check(blob, kind, m)
        self.assertIn(text, str(c.exception))

    def test_good(self):
        for kind in cr.IDENTITY:
            self.assertEqual(sorted(cr.check(build(kind), kind, M)), ["main", "repeat"])

    def test_the_real_december_receipt_is_refused(self):
        self.refused(OLD.read_bytes(), "is not under", m=OLD_M)

    def test_pilot_code_is_refused(self):           # what the December pilot ran: the reason for the re-validation
        old = "fde4651f64f8063e4df6a28cf912b3595042f951c7552b0e2be87470e47e5ef5"
        for a in cr.MEMBERS:
            self.refused(build("smoke-r", fault(a, "ens_capture.py", old)), f"main/{a}: C-SAMECODE: ['ens_capture.py']")
        self.refused(build("smoke-r", fault("m6", "ens_capture.py", old, ["repeat"])), "repeat/m6: C-SAMECODE")

    def test_an_extra_code_file(self):
        self.refused(build("smoke-r", fault("m7", "ens_extra.py", "0" * 64)), "C-SAMECODE: ['ens_extra.py']")

    def test_identity(self):
        f0 = "7500c16672196e667d7d64b2db96652dd4b58b280f27b01f7f857454f5e64f7d"
        for a in ("m6", "m7", "m4e"):
            self.refused(build("smoke-r", fault(a, "identity", f0)), f"main/{a}: product identity {f0}")
        self.refused(build("smoke-r", fault("m4e", "identity", f0, ["repeat"])), "repeat/m4e: product identity")

    def test_the_other_kinds_identity(self):
        self.refused(build("submit-r", fault("m4e", "identity", cr.IDENTITY["smoke-r"]["m4e"])), "product identity",
                     "submit-r")

    def test_record_fields(self):
        for key, v in (("role", "null"), ("writer", "s5n_pseudo"), ("verdict", "FAIL"), ("refused", "x"),
                       ("mode", "reference-free"), ("definition", "139"), ("class", "model spread"),
                       ("slurm_job", "1")):
            self.refused(build("smoke-r", fault("m4e", key, v)), "main/m4e: the run record has {")
        for a in cr.MEMBERS:
            self.refused(build("smoke-r", fault(a, "development_flags", ["x"])), f"main/{a}: the run record has devel")

    def test_development_flags(self):
        want = table_flags("m4e")
        self.assertEqual(want, ["--expectation", "--mc-fraction", "--no-nuisance"])
        for v in ([], *([f for f in want if f != x] for x in want), sorted(want + ["--alternative"])):
            for p in ("main", "repeat"):
                self.refused(build("smoke-r", fault("m4e", "development_flags", v, [p])), f"{p}/m4e: the run record has devel")
        for a in ("m4e", "m5"):                     # the writer always records the key: a record without it is refused
            for p in ("main", "repeat"):
                def edit(rel, d, a=a, p=p):
                    if "/RUN-" in rel and rel.split("/")[:2] == [p, a]:
                        del d["development_flags"]
                self.refused(build("smoke-r", edit), f"{p}/{a}: the run record has development_flags ABSENT")
        for a in ("m5", "m6", "m7"):
            self.refused(build("smoke-r", fault(a, "development_flags", want)), f"main/{a}: the run record has devel")
        for a in ("m6", "m7"):
            self.refused(build("smoke-r", fault(a, "development_flags", [])), f"main/{a}: the run record has devel")

    def test_side_files(self):
        self.refused(build("smoke-r", fault("m5", "side_files", [])), "main/m5: 0 side files")

    def test_receipt_rule_is_applied(self):
        self.refused(build("smoke-r"), "head line", m="cd" * 20)
        self.refused(build("smoke-r", raw=lambda b: b.replace(b"|COMPLETED|0:0|", b"|TIMEOUT|0:0|", 1)), "sacct")
        self.refused(build("smoke-r"), "", kind="submit-r")

    def test_a_missing_run_record(self):
        def raw(b):
            i = b.index(b"== FILE " + cr.mode("smoke-r")[1].encode() + b"/main/m4e/ensemble-union/RUN-")
            nl = b.index(b"\n", i)
            n = int(b[i:nl].rsplit(b"=", 1)[1])
            return b[:i] + b[nl + n + 2:]
        self.refused(build("smoke-r", raw=raw), "main/m4e: 0 run records")

    def test_the_pins(self):
        for name in cr.PINS:
            with mock.patch.dict(cr.PINS, {name: "0" * 64}):
                with self.assertRaises(SystemExit) as c:
                    cr.pinned(name)
                self.assertIn("not the pinned", str(c.exception))

    def test_one_member_per_f0_writer_and_role(self):
        self.assertEqual(sorted(cr.MEMBERS.values()), [("pvl_unfold", "closure"), ("s5n_pseudo", "pseudo"),
                                                       ("s5p_nullexp", "expectation"), ("s5p_nullexp", "null")])


class Sources(unittest.TestCase):
    def test_flags_are_the_tables(self):
        root = next(p for p in HERE.parents if (p / "nd-unfolding").is_dir())
        writer = (root / "nd-unfolding/ensemble/ens_s5p_nullexp.py").read_text()
        self.assertIn('DEV_FLAGS = ("--no-nuisance", "--expectation", "--mc-fraction", "--alternative")', writer)
        self.assertEqual(cr.FLAGS, {a: table_flags(a) for a, (w, _) in cr.MEMBERS.items() if w == "s5p_nullexp"})

    def test_code_and_identities_are_f0s(self):
        t = (E / "arrays-a-run-20261211/f0-fetch-20261220T142728Z/s.out.txt").read_text()
        rows = [json.loads(x) for x in re.findall(r'"[\w.\-]+\.npz": (\{\s*"attempt".*?"writer": "\w+"\s*\})', t, re.S)]
        self.assertEqual(len(rows), 222)
        for r in rows:
            self.assertEqual(r["code_sha256"], cr.CODE[r["writer"]])
        for a, name in (("m6", "nominal_a0_s800000.npz"), ("m7", "L-5D-PV_e_closure_nuwro.npz")):
            row = json.loads(re.search(rf'"{re.escape(name)}": (\{{\s*"attempt".*?"writer": "\w+"\s*\}})', t, re.S)[1])
            self.assertEqual(row["product_identity_sha256"], cr.BOTH[a])

    def test_m4e_identity_from_the_reference(self):
        import numpy as np
        root = next(p for p in HERE.parents if (p / "nd-unfolding").is_dir())
        sys.path.insert(0, str(root / "nd-unfolding/ensemble"))
        import ensemble_common as ec
        ref = "a1fa35bc6bf4d3bb0126918d75ea712e6823b222e16b7174133b051ecd7db689"
        with open(E / "staging-20261208/run-20261208T094415Z/c.out") as fh:
            blobs = [base64.b64decode(json.loads(x)["b64"]) for x in fh if x.startswith('{"b64"')]
        blob = [b for b in blobs if hashlib.sha256(b).hexdigest() == ref]
        self.assertEqual(len(blob), 1)
        z = np.load(io.BytesIO(blob[0]), allow_pickle=False)
        arrays = {k: z[k] for k in z.files}
        self.assertEqual(ec.product_identity_sha256(arrays),        # control: the identity F0's member recorded
                         "7500c16672196e667d7d64b2db96652dd4b58b280f27b01f7f857454f5e64f7d")
        meta = json.loads(str(arrays["meta"]))
        rel = meta["hypothesis"]["path"]
        for kind in cr.IDENTITY:
            meta["hypothesis"]["path"] = f"{cr.mode(kind)[1]}/deploy/wrapper/{rel}"
            self.assertEqual(ec.product_identity_sha256({**arrays, "meta": np.array(json.dumps(meta))}),
                             cr.IDENTITY[kind]["m4e"])
        row = [m for m in json.loads((cr.FM / "tables/reval-members.json").read_text())["attempts"]
               if m["attempt"] == "m4e"][0]
        self.assertEqual(row["cmd"][row["cmd"].index("--hypothesis") + 1], "{W}/" + rel)


if __name__ == "__main__":
    unittest.main()
