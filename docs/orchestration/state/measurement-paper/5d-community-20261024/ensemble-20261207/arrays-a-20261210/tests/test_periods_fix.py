"""periodsfix: the run periods' KI-113 fix validation (DIR-RULING PERIODS139-RERUN-1222, PERIODFIX-WRAPPER-1222). The
committed table is what make_periods_fix_table.py builds from committed records, the driver runs it through
ens_period_fix.py only, and no other class may name that route."""
from __future__ import annotations

import contextlib
import copy
import hashlib
import io
import json
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PKG))
import make_arrays_a_tables as mt  # noqa: E402
import make_periods_fix_table as mp  # noqa: E402
import run_arrays_a as ra  # noqa: E402
sys.path.insert(0, str(PKG / "tests"))
import test_setA139 as ts  # noqa: E402  (its fetched() runs the REAL fetch_arrays_a.sh on a PW's files)

REPO = PKG
while not (REPO / ".git").exists():
    REPO = REPO.parent
HIST = str(ts.REPO)        # git history: the real repository (a mutant's mirror has none; ARRAYSA_TABLES_REPO names it)
C, NAME = "periodsfix", "5b_PC_b3001_j-"
RAW = (PKG / "tables" / "arrays-a-periodsfix.json").read_bytes()
TABLE = json.loads(RAW)
STAGE = "/pscratch/sd/j/josephrb/ensemble-periodsfix-stage-20261222"
sha = lambda b: hashlib.sha256(b).hexdigest()      # noqa: E731


class Generator(unittest.TestCase):
    def build(self, **over):
        """build() at the committed table's own commit, with some committed files' bytes replaced"""
        real = mt.mpt.show

        def show(repo, commit, path, binary=False):
            raw = over.get(path)
            if raw is None:
                return real(repo, commit, path, binary=binary)
            return raw if binary else raw.decode()
        with unittest.mock.patch.object(mt.mpt, "show", show):
            return mp.build(HIST, TABLE["commit"], TABLE["producer_commit"])

    def test_the_committed_files_are_the_generated_ones(self):
        table, files = self.build()
        self.assertEqual((json.dumps(table, indent=1, sort_keys=True) + "\n").encode(), RAW)
        for rel, text in files.items():
            self.assertEqual((REPO / rel).read_text(), text)
        sums = dict(reversed(ln.split("  ")) for ln in (PKG / "tables" / "SHA256SUMS").read_text().splitlines())
        self.assertEqual(sums["arrays-a-periodsfix.json"], sha(RAW))

    def test_the_member_is_the_135_step_on_the_staged_files(self):
        [m] = TABLE["members"]
        child, _, line, _ = mt.period_children(HIST, TABLE["commit"])["ct5b_unfold_PC_b3001"]
        moved = {a: (b, c) for a, b, c in zip(child, child[1:], m["producer_argv"][1:]) if b != c}
        self.assertEqual({k: v[1] for k, v in moved.items()},
                         {"--npz": f"{STAGE}/lat_PC.npz", "--bkg": f"{STAGE}/lat_PC_bkg.npz", "--out": "$OUT/product"})
        self.assertEqual((m["name"], m["task_line"], len(child)), (NAME, line, len(m["producer_argv"])))
        self.assertEqual(sorted(m["reads_receipted"]), [f"{STAGE}/{n}" for n in (f"{NAME}.npz", "lat_PC.npz", "lat_PC_bkg.npz")])
        self.assertEqual((m["reference"], m["cmd"][0]), (f"{STAGE}/{NAME}.npz", f"{{W}}/{ra.PERIODFIX}"))
        self.assertNotIn("fd-ct-5b-20261030", RAW.decode())             # the protected source is named nowhere

    def test_other_records_refuse(self):
        out = mt.mpt.show(HIST, TABLE["commit"], mp.STAGE_OUT, binary=True)
        with self.assertRaisesRegex(mt.Refused, "is not the pinned staging receipt"):
            self.build(**{mp.STAGE_OUT: out + b"\n"})
        meta = next(ln for ln in out.split(b"\n") if ln.startswith(b"META\t"))
        row = next(ln for ln in out.split(b"\n") if ln.startswith(b"RECEIPT\t") and NAME.encode() in ln)
        ref = row.split(b"\t")[4]
        for why, new, needle in (
                ("no META", out.replace(meta + b"\n", b""), "has 0 META lines"),
                ("two META", out.replace(meta, meta + b"\n" + meta), "has 2 META lines"),
                ("another file", out.replace(b"/lat_PC_bkg.npz\t", b"/lat_PB_bkg.npz\t"), "not the spec's three"),
                ("another reference", out.replace(row, row.replace(ref, b"0" * 64)), "not the frozen release's"),
                ("another seed", out.replace(b'"bootstrap_seed": 3001', b'"bootstrap_seed": 3002'), "meta is not"),
                ("another input", out.replace(b'"input_npz_sha256": "1ba4', b'"input_npz_sha256": "0ba4'), "staged inputs")):
            self.assertNotEqual(new, out)
            with self.subTest(why), unittest.mock.patch.object(mp, "STAGE_OUT_SHA", sha(new)), \
                    self.assertRaisesRegex(mt.Refused, needle):
                self.build(**{mp.STAGE_OUT: new})

    def test_an_unfixed_producer_or_a_fenced_stage_refuses(self):
        with self.assertRaises(mt.Refused):
            mp.build(HIST, TABLE["commit"], mt.PER139_PRODUCER)
        with unittest.mock.patch.object(mt.mpt, "fence", lambda *a: [STAGE]), \
                self.assertRaisesRegex(mt.Refused, "under a cov2d protected path"):
            mp.build(HIST, TABLE["commit"], TABLE["producer_commit"])


class Driver(unittest.TestCase):
    def test_the_committed_table_passes(self):
        [m] = ra.check_table(copy.deepcopy(TABLE), C, REPO)
        self.assertEqual((m["name"], ra.DEBUG_MEMBERS[C]), (NAME, (NAME,)))
        ra.check_inputs(TABLE["members"], REPO)
        self.assertEqual({k: v.rsplit("_", 1)[1] for k, v in ra.job_names(C).items()}, dict.fromkeys(
            ("debug", "first", "main", "repeat"), "pfx"))
        self.assertEqual(ra.CLASSES[C]["staged_reference"], f"{STAGE}/{NAME}.npz")

    def test_refusals(self):
        m0 = lambda t: t["members"][0]                                              # noqa: E731
        other = f"/pscratch/sd/j/josephrb/x/{NAME}.npz"

        def moved(t):
            m = m0(t)
            m["cmd"][m["cmd"].index(m["reference"])] = m["reference"] = other
        for why, fn, needle in (
                ("ens_data_fix.py", lambda t: m0(t)["cmd"].__setitem__(0, f"{{W}}/{ra.FIXVAL}"), "is not ens_period_fix.py"),
                ("plain ensemble_data", lambda t: m0(t)["cmd"].__setitem__(slice(0, 7), [f"{{W}}/{ra.DATA_WRAPPER}"]),
                 "is not ens_period_fix.py"),
                ("the reference elsewhere, coherently", moved, "is not the staged copy"),
                ("the reference not receipted", lambda t: m0(t)["reads_receipted"].pop(m0(t)["reference"]),
                 "is not the staged copy"),
                ("the cmd's reference alone", lambda t: m0(t)["cmd"].__setitem__(m0(t)["cmd"].index(m0(t)["reference"]), other),
                 "does not run the table's writer, reference"),
                ("the unfixed reference digest", lambda t: m0(t).update(reference_sha256="0" * 64), "frozen roster's")):
            t = copy.deepcopy(TABLE)
            fn(t)
            with self.subTest(why), self.assertRaisesRegex(ra.Refused, needle):
                ra.check_table(t, C, REPO)

    def test_no_other_class_takes_the_period_route(self):
        self.assertEqual([c for c, s in ra.CLASSES.items() if "staged_reference" in s], [C])
        self.assertEqual([c for c, s in ra.CLASSES.items() if "fix_route" in s], [C, "periods139r"])
        others = [c for c, s in ra.CLASSES.items() if "fix_route" not in s]
        self.assertEqual(len(others), len(ra.CLASSES) - 2)
        for cls in others:                                                      # every one of them (review, D18)
            t = json.loads((PKG / "tables" / ra.table_name(cls)).read_text())
            t["members"][-1]["cmd"][0] = f"{{W}}/{ra.PERIODFIX}"
            with self.subTest(cls), self.assertRaisesRegex(ra.Refused, "the run periods' own fix route"):
                ra.check_table(t, cls, REPO)
        self.assertEqual(ra.fixval_free_head({"fix": {"path": "x.json", "sha256": "0" * 64}})[0], f"{{W}}/{ra.FIXVAL}")

    def test_the_staged_files_are_checked_at_their_receipt(self):
        """check_reads: size and mtime_ns of all three staged files, the reference among them"""
        class St:
            def __init__(self, row):
                self.st_size, self.st_mtime_ns, self.st_mode = row["size"], row["mtime_ns"], 0o100644
        rows = TABLE["members"][0]["reads_receipted"]
        real = ra.os.lstat                         # every other path (the repo's own) is looked up as it is
        for bad in (None, *rows):
            seen = {p: {**r, "size": r["size"] + (p == bad)} for p, r in rows.items()}
            with self.subTest(bad), unittest.mock.patch.object(
                    ra.os, "lstat", lambda p, **k: St(seen[p]) if str(p) in seen else real(p, **k)), \
                    unittest.mock.patch.object(ra.rp, "check_blinding", lambda *a: None):
                if bad is None:
                    self.assertEqual(ra.check_reads(TABLE, TABLE["members"], REPO, REPO, C), 3)
                else:
                    with self.assertRaisesRegex(ra.Refused, "is not the receipted file"):
                        ra.check_reads(TABLE, TABLE["members"], REPO, REPO, C)

    def test_the_deploy_binds_the_route(self):
        self.assertIn(ra.PERIODFIX, ra.code_files(REPO))
        login = (PKG / "login_arrays_a.sh").read_text()
        self.assertIn(f"{sha((REPO / ra.PERIODFIX).read_bytes())}  {ra.PERIODFIX}\n", login)
        self.assertIn(f'if [[ "$CLS" =~ ^periods(fix|139r)$ ]]; then PRODUCER={TABLE["producer_commit"]}; fi\n', login)


PW = "ensemble-arraysa-periodsfix-20261222T000000Z"
PWABS = f"/pscratch/sd/j/josephrb/{PW}"
FETCH = ra.P139R_FETCH           # the accepted fetch's path; overlay_show puts SYNTHETIC bytes there and accepts their digest
KIN = {"path": f"{PWABS}/first/{TABLE['table']['path']}", "sha256": "d" * 64}
P139 = json.loads((PKG / "tables" / "arrays-a-periods139.json").read_text())
OVERLAY = {f"{mt.HERE}/tables/arrays-a-periodsfix.json", ra.PERIODFIX, *TABLE["members"][0]["inputs_sha256"]}


@contextlib.contextmanager
def overlay_show(raw=None, accepted=None, **over):
    """mpt.show at the periodsfix table's commit, with this package's not yet committed files and the synthetic fetch,
    whose digest is the accepted one (``accepted``: another)"""
    real = mt.mpt.show

    def show(repo, commit, path, binary=False):
        if path in over:
            data = over[path]
        elif path == FETCH and raw is not None:
            data = raw
        elif path in OVERLAY and commit == TABLE["commit"]:
            data = (REPO / path).read_bytes()
        else:
            return real(repo, commit, path, binary=binary)
        return data if binary else data.decode()
    if raw is not None:
        accepted = accepted or sha(raw)
    with unittest.mock.patch.object(mt.mpt, "show", show), \
            unittest.mock.patch.object(ra, "P139R_FETCH_SHA", accepted or ra.P139R_FETCH_SHA):
        yield


COLUMN, UNION, PRODUCT = (f"product/ensemble-columns/{NAME}.w.npz", f"product/ensemble-union/{NAME}.union.npz",
                          f"product/{NAME}.npz")


def pw_files(edit=None):
    """The files of a periodsfix production PW whose one member PASSed, as the driver and ens_period_fix.py write them;
    ``edit(run, main, repeat)`` changes the three records first. The products are stand-ins with their true digests."""
    m, com = TABLE["members"][0], TABLE["commit"]
    with overlay_show():
        read = lambda path: mt.mpt.show(HIST, com, path, binary=True)       # noqa: E731
        fix, fsha = mt.fix_record(HIST, com)
        _, meta = mp.stage(HIST, com)
        wrapper = {**mt.fixval_digests(HIST, com), "periodfix/ens_period_fix.py": sha(read(ra.PERIODFIX))}
        plan = sha(read(f"{mt.HERE}/plan.json"))
        stage1 = sha(mt.mpt.show(HIST, TABLE["producer_commit"], mt.SA139_STAGE1, binary=True))
    argv_sha = next(v for k, v in m["inputs_sha256"].items() if k.endswith("/argv.json"))
    products = {COLUMN: b"the column\n", PRODUCT: b"the product\n", UNION: b"the union\n"}
    listed = {k: sha(v) for k, v in products.items()}
    run = {"verdict": "PASS", "mode": "reproduction", "definition": "135", "writer": "s5p_numerics",
           "reference": m["reference"], "reference_sha256": m["reference_sha256"],
           "reference_code_sha256": meta["code_sha256"], "node": "nid1", "table": KIN["path"], "table_sha256": KIN["sha256"],
           "data_classes": ["C_PL,5D"], "task_argv": m["producer_argv"], "task_argv_sha256": argv_sha,
           "controls": {"C-BIND": {"pass": True, "kind": "fix-validation", "completeness_check": {"argv_sha256": argv_sha},
                                   "fix": {"path": f"{PWABS}/deploy/wrapper/{mt.FIX_FILES}", "sha256": fsha,
                                           **{k: fix[k] for k in ("pr", "head", "files")}}},
                        "C-PINS": {"pass": True}, "C-REHASH": {"pass": True}},
           "wrapper_code_sha256": wrapper, "stem": NAME, "slurm_job": "102",
           "code": {f"{PWABS}/deploy/producer-{TABLE['producer_commit']}/{k}": v
                    for k, v in {**m["code_sha256"], mt.SA139_STAGE1: stage1}.items()}}
    rec = {"schema": "ensemble-arrays-a-run/1", "class": C, "task": 0, "producer_commit": TABLE["producer_commit"],
           "table": {"path": f"{PWABS}/tables/arrays-a-{C}.json", "sha256": sha(RAW)}, "deploy_commit": com,
           "plan": {"path": f"{PWABS}/deploy/wrapper/{mt.HERE}/plan.json", "sha256": plan},
           "preflight": {"job": "100", "pass": True}, "kinematics_table": KIN, "pass_all": True, "members": [NAME]}
    row = {"rc": 0, "verdict": "PASS", "checks": {"pass": True}}
    main = {**rec, "pass": "main", "slurm_job": "102", "attempts": {NAME: {**row, "node": "nid1"}}}
    rep = {**rec, "pass": "repeat", "slurm_job": "103", "attempts": {NAME: {**row, "node": "nid2"}},
           "c_repeat": {"pass": True, "attempts": {NAME: {
               "pass": True, "nodes": ["nid1", "nid2"], "products": {f"product/{NAME}.npz": {"pass": True}},
               "bitwise": {k: [v, v] for k, v in listed.items() if k != f"product/{NAME}.npz"}}}}}
    if edit:
        edit(run, main, rep)
    dump = lambda d: json.dumps(d, indent=1, sort_keys=True).encode() + b"\n"       # noqa: E731
    listed["run.json"] = sha(dump(run))
    sums = "".join(f"{v}  {k}\n" for k, v in sorted(listed.items())).encode()
    base, again = f"main/task-0/{NAME}", f"repeat/task-0/{NAME}"
    return {f"tables/arrays-a-{C}.json": RAW, "main/task-0/arrays-run.json": dump(main),
            "repeat/task-0/arrays-run.json": dump(rep), f"{base}/run.json": dump(run), f"{base}/SHA256SUMS": sums,
            f"{base}/ensemble_data.done": dump({"schema": "ensemble-data/1", "verdict": "PASS", "products": listed,
                                                "sha256sums": "SHA256SUMS", "sha256sums_sha256": sha(sums)}),
            **{f"{base}/{k}": v for k, v in products.items()},
            # the repeat's column and union are bitwise main's; its product and records are its own (node, job, times)
            **{f"{again}/{k}": v if k != PRODUCT else b"the repeat's product\n" for k, v in products.items()},
            **{f"{again}/{k}": f"the repeat's {k}\n".encode() for k in ("run.json", "SHA256SUMS", "ensemble_data.done")}}


_GOOD = {}


def good():
    """(the synthetic fetch, the periods139r table built from it), once"""
    if not _GOOD:
        _GOOD["raw"] = ts.fetched(pw_files(), PW)
        with overlay_show(_GOOD["raw"]):
            _GOOD["table"], _GOOD["files"] = mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)
    return _GOOD["raw"], copy.deepcopy(_GOOD["table"])


class Rerun(unittest.TestCase):
    """periods139r: periods139's 30 bootstrap replicas on the fix"""

    def test_the_table_is_periods139s_replicas_rerun(self):
        raw, t = good()
        self.assertEqual(_GOOD["files"], {})                                  # periods139's own argv files are used
        old = {m["name"]: m for m in P139["members"]}
        names = [f"5b_P{p}_b{b}_j-" for p, lo in (("A", 1001), ("B", 2001), ("C", 3001)) for b in range(lo, lo + 10)]
        self.assertEqual([m["name"] for m in t["members"]], names)
        [val] = t["validations"].values()
        self.assertEqual((val["done"], val["fetch"], val["fetch_sha256"]),
                         (f"{PWABS}/main/task-0/{NAME}/ensemble_data.done", FETCH, sha(raw)))
        head = [f"{{W}}/{ra.PERIODFIX}", "--reference-free", "--fix-files", f"{{W}}/{mt.FIX_FILES}",
                "--expect-fix-files-sha256", ra.SA139_FIX[1], "--"]
        for m in t["members"]:
            was = old[m["name"]]
            self.assertEqual({k for k in was if was[k] != m[k]},
                             {"cmd", "code_sha256", "inputs_sha256", "producer_commit", "validation"})
            self.assertEqual(set(m), set(was))
            self.assertEqual(m["cmd"][:7], head)
            diff = [(a, b) for a, b in zip(was["cmd"][1:], m["cmd"][7:]) if a != b]
            self.assertEqual((len(m["cmd"]) - 7, [b for _, b in diff]), (len(was["cmd"]) - 1, [val["done"], val["sha256"]]))
            changed = {Path(k).name for k in m["code_sha256"] if m["code_sha256"][k] != was["code_sha256"].get(k)}
            self.assertEqual(changed, {"s5c_unfold.py", "s5c_pseudo.py", "s5n_pseudo.py"})     # the fix's files, only
        self.assertEqual([(s["path"], len(s["members"]), s["cmd"][4].split("/")[-2]) for s in t["tables"]],
                         [(f"table/b5_{p}_v2.table.npz", 10, f"5b_{p}_b{b}_j-") for p, b in (("PA", 1001), ("PB", 2001), ("PC", 3001))])
        self.assertNotIn("anchors", t)

    def check(self, t, raw=None, fetches=(FETCH,), swap=None):
        raw = raw or good()[0]
        real = ra.plain_committed

        def plain(wrapper, rel, digest, what):
            if rel in (swap or {}):
                return swap[rel]
            if rel not in fetches:
                return real(wrapper, rel, digest, what)
            if sha(raw) != digest:
                raise ra.Refused(f"{what}: {rel} is not {digest}")
            return raw
        with unittest.mock.patch.object(ra, "plain_committed", plain), \
                unittest.mock.patch.object(ra, "P139R_FETCH_SHA", sha(good()[0])):
            return ra.check_table(t, "periods139r", REPO)

    def test_the_driver_accepts_it_and_refuses_any_other(self):
        _, t0 = good()
        self.assertEqual(len(self.check(t0)), 30)
        self.assertTrue(set(ra.DEBUG_MEMBERS["periods139r"]) <= {m["name"] for m in t0["members"]})
        self.assertEqual(ra.debug_table_steps(t0, "periods139r"), {"b5_PA_v2", "b5_PB_v2", "b5_PC_v2"})
        old = {m["name"]: m for m in P139["members"]}
        swap = lambda t, opt, new: [m["cmd"].__setitem__(m["cmd"].index(opt) + 1, new) for m in t["members"]]   # noqa: E731
        m0 = lambda t: t["members"][0]                                                          # noqa: E731

        def unfixed(t):                              # a mixed class: one replica of the superseded run
            t["members"][3] = copy.deepcopy(old[t["members"][3]["name"]])

        def central(t):
            t["members"][0] = copy.deepcopy(old["5b_PA_b-_j-"])

        def another_first(t):                        # the step made from another replica's argv file: the same dump
            s = t["tables"][0]
            was = s["members"][0]
            s["members"].reverse()
            s["cmd"] = [c.replace(f"/{was}/argv.json", f"/{s['members'][0]}/argv.json") for c in s["cmd"]]

        def old_code(t):
            for x in [*t["members"], t["validations"]["periodsfix"]]:
                x["code_sha256" if "name" in x else "executed"] = old[NAME]["code_sha256"]
        for why, fn, needle in (
                ("an unfixed replica among them", unfixed, "another producer or writer"),
                ("a central", central, "are not the frozen roster's 30 rows"),
                ("the plain fix route", lambda t: m0(t)["cmd"].__setitem__(0, f"{{W}}/{ra.FIXVAL}"), "its cmd is not"),
                ("no fix route", lambda t: m0(t)["cmd"].__setitem__(slice(0, 7), [f"{{W}}/{ra.DATA_WRAPPER}"]), "its cmd is not"),
                ("the unfixed producer", lambda t: [x.update(producer_commit=P139["producer_commit"])
                                                    for x in [t, *t["members"]]], "producer or fix record is not"),
                ("the unfixed code everywhere", old_code, "is not the periodsfix table's plus"),
                ("another PW's marker", lambda t: (t["validations"]["periodsfix"].update(
                    done=t["validations"]["periodsfix"]["done"].replace("T000000Z", "T000001Z")),
                    swap(t, "--validation", t["validations"]["periodsfix"]["done"])), "is not the done marker"),
                ("a setA marker", lambda t: (t["validations"]["periodsfix"].update(
                    done=t["validations"]["periodsfix"]["done"].replace("periodsfix", "setA")),
                    swap(t, "--validation", t["validations"]["periodsfix"]["done"])), "not a periodsfix production PW's"),
                ("another marker digest", lambda t: (t["validations"]["periodsfix"].update(sha256="0" * 64),
                                                     swap(t, "--expect-validation-sha256", "0" * 64)), "is not the done marker"),
                ("another fetch digest", lambda t: t["validations"]["periodsfix"].update(fetch_sha256="0" * 64), "from the accepted fetch"),
                ("an option on every member", lambda t: [m["cmd"].append("--x") for m in t["members"]], "table's, rerun"),
                ("the repeat flag", lambda t: m0(t).update(repeat={}), "table's, rerun"),
                ("two members in another order", lambda t: t["members"].reverse(), "table's, rerun"),
                ("another roster file", lambda t: t["roster"].update(path=ra.REBIND139["laterals139"]["roster"]), "is not"),
                ("a renamed table step", lambda t: t["tables"][0].update(member="renamed"), "table's, rerun"),
                ("the table steps in another order", lambda t: t["tables"].reverse(), "table's, rerun"),
                ("another replica of the dump first", another_first, "table's, rerun"),
                ("an anchor", lambda t: t.update(anchors=P139["anchors"]), "names anchors")):
            t = copy.deepcopy(t0)
            fn(t)
            with self.subTest(why), self.assertRaisesRegex(ra.Refused, needle):
                self.check(t)

    def test_the_tables_fix_fetch_and_shared_records_are_the_committed_ones(self):
        """check_periods139r's own refusals, each reached by an otherwise coherent table (the read of #2581)"""
        raw, t0 = good()

        def another_fix(t):
            old, new = t["fix"]["sha256"], "0" * 64
            t["fix"]["sha256"] = new
            for m in t["members"]:
                m["cmd"] = [new if c == old else c for c in m["cmd"]]
                m["inputs_sha256"][t["fix"]["path"]] = new

        def fetch_at(path):
            return lambda t: t["validations"]["periodsfix"].update(fetch=path)
        cases = [("another fix record", another_fix, "producer or fix record is not"),
                 ("a fetch at another path", fetch_at(FETCH.replace("/s.out", "/s.out.txt")), "from the accepted fetch"),
                 ("another periodsfix fetch", fetch_at(FETCH.replace("T135445Z", "T135446Z")), "from the accepted fetch"),
                 ("another class's fetch folder", fetch_at(FETCH.replace("periodsfix-fetch-", "fetch-")), "from the accepted fetch"),
                 ("a fetch outside the run folders", fetch_at(f"{mt.HERE}/s.out"), "from the accepted fetch")]
        cases += [(f"another {k}", lambda t, k=k: t[k].update(x=1), "are not the committed periods139 table's")
                  for k in ("fence", "stage1", "manifest")]
        cases += [("another shared dtype", lambda t: t.update(dtype="float64"), "table's dtype, roster, inputs or fence")]
        for why, fn, needle in cases:
            t = copy.deepcopy(t0)
            fn(t)
            rel = t["validations"]["periodsfix"]["fetch"]
            with self.subTest(why), self.assertRaisesRegex(ra.Refused, needle):
                self.check(t, fetches={rel, FETCH})

    def test_a_fetch_that_is_not_the_accepted_one_is_refused_whatever_it_dumps(self):
        """review of #2638, D1: a digest-consistent table on a fetch at the accepted path, whose marker is the validation's
        and which holds no repeat, no manifest and no end, or one byte more"""
        raw, t0 = good()
        rel = f"main/task-0/{NAME}/ensemble_data.done"
        block, at = ra.cp.fetch_sections(raw)[1][rel], raw.index(f"== FILE {rel} ".encode())
        bare = raw[:raw.index(b"\n") + 1] + raw[at:raw.index(b"\n", at) + 1] + block + b"\n"
        self.assertEqual(ra.cp.fetch_sections(bare)[1], {rel: block})
        for why, new in (("the marker alone", bare), ("one byte more", raw + b"\n")):
            t = copy.deepcopy(t0)
            t["validations"]["periodsfix"]["fetch_sha256"] = sha(new)
            with self.subTest(why), self.assertRaisesRegex(ra.Refused, "from the accepted fetch"):
                self.check(t, raw=new)
            with self.subTest(why, builder=True), overlay_show(new, accepted=sha(raw)), \
                    self.assertRaisesRegex(mt.Refused, "is not the accepted fetch"):
                mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)

    def test_only_the_30_replicas_make_the_table(self):
        """review of #2638, D6: a source table, at the digest its SHA256SUMS gives, that lacks a replica"""
        rel, sums = f"{mt.HERE}/tables/arrays-a-periods139.json", f"{mt.HERE}/tables/SHA256SUMS"
        gone = "5b_PB_b2004_j-"

        def member(t):
            t["members"] = [m for m in t["members"] if m["name"] != gone]

        def step(t):
            for s in t["tables"]:
                s["members"] = [n for n in s["members"] if n != gone]
        for why, edits in (("in neither", (member, step)), ("no member", (member,)), ("in no table step", (step,))):
            t = json.loads((REPO / rel).read_bytes())
            was = sha((REPO / rel).read_bytes())
            for fn in edits:
                fn(t)
            new = json.dumps(t).encode()
            over = {rel: new, sums: (REPO / sums).read_bytes().replace(was.encode(), sha(new).encode())}
            with self.subTest(why), overlay_show(good()[0], **over), \
                    self.assertRaisesRegex(mt.Refused, "bootstrap replicas are not the 30"):
                mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)

    def test_both_source_tables_pass_their_own_checks_again(self):
        """a committed table whose own class check fails is no source, even at the digest SHA256SUMS gives"""
        _, t0 = good()
        for name, edit in (("arrays-a-periods139.json", lambda t: t["members"][0].update(producer_commit="0" * 40)),
                           ("arrays-a-periodsfix.json", lambda t: t["members"][0].update(reference_sha256="0" * 64))):
            bad = json.loads((PKG / "tables" / name).read_text())
            self.assertIn(bad["members"][0]["name"], ("5b_PA_b-_j-", NAME))              # not one of the rerun's rows
            edit(bad)
            with self.subTest(name), self.assertRaises(ra.Refused):
                self.check(copy.deepcopy(t0), swap={f"{ra.PKG}/tables/{name}": json.dumps(bad).encode()})
        self.assertEqual(len(self.check(copy.deepcopy(t0), swap={})), 30)

    def test_a_validation_that_is_not_a_whole_pass_makes_no_table(self):
        def wrapper(run, main, rep):
            del run["wrapper_code_sha256"]["periodfix/ens_period_fix.py"]
        for why, fn, needle in (
                ("ran without the periods route", wrapper, "wrapper"),
                ("another route file", lambda run, *_: run["wrapper_code_sha256"].update(
                    {"periodfix/ens_period_fix.py": "0" * 64}), "wrapper"),
                ("a set A run", lambda run, *_: run.update(data_classes=["C_stat set A"]), "class"),
                ("the source file as reference", lambda run, *_: run.update(reference="/x/5b_PC_b3001_j-.npz"), "reference"),
                ("the unfixed code", lambda run, *_: run.update(code={k: "0" * 64 for k in run["code"]}), "executed set"),
                ("a failed verdict", lambda run, *_: run.update(verdict="FAIL"), "verdict"),
                ("no repeat pass", lambda run, main, rep: rep["c_repeat"].update({"pass": False}), "C-REPEAT"),
                ("another class's record", lambda run, main, rep: main.update({"class": "setA"}), "is not a PASS of")):
            raw = ts.fetched(pw_files(fn), PW)
            with self.subTest(why), overlay_show(raw), self.assertRaisesRegex(mt.Refused, needle):
                mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)

    def test_a_validation_whose_files_are_gone_or_changed_makes_no_table(self):
        """the fetch's MANIFEST must still list both runs' files (review of #2581, D2): every record here is a PASS"""
        main, rep = f"main/task-0/{NAME}", f"repeat/task-0/{NAME}"
        files = pw_files()

        def build(files, sub=()):
            raw = ts.fetched(files, PW)
            for path, row in sub:                    # a bigger file's row, as fetch_arrays_a.sh prints it: size only
                was = f"{sha(files[path])}\t{len(files[path])}\t{path}\n".encode()
                self.assertEqual(raw.count(was), 1)
                raw = raw.replace(was, f"{row}\t{path}\n".encode())
            with overlay_show(raw):
                return mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)[0]
        without = lambda gone: {k: v for k, v in files.items() if not k.startswith(gone)}       # noqa: E731
        for why, new, needle in (
                ("no main product", without(f"{main}/{PRODUCT}"), "is absent or empty"),
                ("no main column", without(f"{main}/{COLUMN}"), "is absent or empty"),
                ("an empty repeat product", {**files, f"{rep}/{PRODUCT}": b""}, "is absent or empty"),
                ("no repeat marker", without(f"{rep}/ensemble_data.done"), "is absent or empty"),
                ("no repeat at all", without(f"{rep}/"), "is absent or empty"),
                ("another main union", {**files, f"{main}/{UNION}": b"another\n"}, "not its recorded"),
                ("another main product", {**files, f"{main}/{PRODUCT}": b"another\n"}, "not its recorded"),
                ("another repeat union", {**files, f"{rep}/{UNION}": b"another\n"}, "not its recorded"),
                ("another repeat column", {**files, f"{rep}/{COLUMN}": b"another\n"}, "not its recorded")):
            with self.subTest(why), self.assertRaisesRegex(mt.Refused, needle):
                build(new)
        big, small = f"size-only\t{mp.SIZE_ONLY}", f"size-only\t{mp.SIZE_ONLY - 1}"
        cols = (f"{main}/{COLUMN}", f"{rep}/{COLUMN}")
        self.assertEqual(len(build(files, [(p, big) for p in cols])["members"]), 30)
        for why, sub, needle in (
                ("columns of two sizes", [(cols[0], big), (cols[1], f"size-only\t{mp.SIZE_ONLY + 1}")], "size differs"),
                ("a column the fetch would have hashed", [(p, small) for p in cols], "not its recorded"),
                ("a union size-only", [(f"{main}/{UNION}", big)], "not its recorded"),
                ("a hard-linked repeat product", [(f"{rep}/{PRODUCT}", "hard-linked-not-read\t21")], "not its recorded")):
            with self.subTest(why), self.assertRaisesRegex(mt.Refused, needle):
                build(files, sub)

    def test_each_of_the_three_records_must_agree_on_the_step_and_its_inputs(self):
        """build: the 135 task line names this member, and its inputs are the receipt's in the task's record and argv"""
        real = mt.period_children(HIST, TABLE["commit"])
        other = "0" * 64

        def built(edit):
            kids = copy.deepcopy(real)
            child, rec, line, period = kids[mp.STEP]
            kids[mp.STEP] = (child, rec, line, edit(child, rec) or period)
            with unittest.mock.patch.object(mt, "period_children", lambda *a: kids):
                return self.build()
        self.assertEqual(built(lambda c, r: None)[0], TABLE)

        def opt(name, value):
            return lambda c, r: c.__setitem__(c.index(name) + 1, value)
        for why, fn, needle in (
                ("another period", lambda c, r: "PB", "is not 5b_PC_b3001_j-'s task line"),
                ("another tag", opt("--tag", "5b_PB"), "is not 5b_PC_b3001_j-'s task line"),
                ("the record's signal", lambda c, r: r["files"].update(lat_npz=[r["files"]["lat_npz"][0], other]), "staged inputs"),
                ("the record's background", lambda c, r: r["files"].update(lat_bkg=[r["files"]["lat_bkg"][0], other]), "staged inputs"),
                ("the argv's signal pin", opt("--expect-npz-sha256", other), "staged inputs"),
                ("the argv's background pin", opt("--expect-bkg-sha256", other), "staged inputs")):
            with self.subTest(why), self.assertRaisesRegex(mt.Refused, needle):
                built(fn)

    build = Generator.build

    def test_another_pw_deploy_route_or_reference_digest_makes_no_table(self):
        raw, _ = good()
        with overlay_show(raw), unittest.mock.patch.dict(
                mp.VALIDATION, reference=lambda *a: (*mp.staged_ref(*a)[:2], "0" * 64)), \
                self.assertRaisesRegex(mt.Refused, "reference is not the release's"):
            mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)
        for name in (PW.replace("arraysa-periodsfix", "debug-arraysa-periodsfix"), PW.replace("periodsfix", "setA")):
            self.assertIsNone(mp.VALIDATION["pw"].fullmatch(f"/pscratch/sd/j/josephrb/{name}"))
        self.assertIsNotNone(mp.VALIDATION["pw"].fullmatch(PWABS))
        # the deploy ran another ens_period_fix.py than this commit's
        moved = "e" * 40
        fetched = ts.fetched(pw_files(lambda run, main, rep: [r.update(deploy_commit=moved) for r in (main, rep)]), PW)
        with overlay_show(fetched):
            inner = mt.mpt.show

            def show(repo, commit, path, binary=False):
                data = inner(repo, TABLE["commit"] if commit == moved else commit, path, binary=True)
                if commit == moved and path == ra.PERIODFIX:
                    data += self.extra
                return data if binary else data.decode()
            digests = mt.fixval_digests
            with unittest.mock.patch.object(mt.mpt, "show", show), unittest.mock.patch.object(
                    mt, "fixval_digests", lambda repo, c: digests(repo, TABLE["commit"] if c == moved else c)):
                self.extra = b""
                table, _ = mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)
                self.assertEqual(len(table["members"]), 30)
                self.extra = b"\n"
                with self.assertRaisesRegex(mt.Refused, "wrapper digests are not"):
                    mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)

    def test_another_producer_reference_or_periods139_table_refuses(self):
        raw, _ = good()
        with overlay_show(raw), self.assertRaisesRegex(mt.Refused, "producer is"):
            mp.build_rerun(HIST, TABLE["commit"], mt.PER139_PRODUCER, FETCH)
        with self.assertRaisesRegex(mt.Refused, "is not the staged reference"):
            mp.staged_ref(HIST, TABLE["commit"], f"/x/{NAME}.npz")
        rel = f"{mt.HERE}/tables/arrays-a-periods139.json"
        with overlay_show(raw, **{rel: (REPO / rel).read_bytes() + b"\n"}), \
                self.assertRaisesRegex(mt.Refused, "SHA256SUMS names"):
            mp.build_rerun(HIST, TABLE["commit"], TABLE["producer_commit"], FETCH)

    def test_the_plans_reserve_no_more_than_the_batches_code_counts(self):
        """#2560's login prices these two classes at fixed figures, pfx 1.5 and p39r 4.0 node-h (the director, 2026-12-22:
        if a plan needs more, stop and ask; never raise the figure)."""
        plan = json.loads((PKG / "plan.json").read_text())
        for cls, tag, most in ((C, "pfx", 1.5), ("periods139r", "p39r", 4.0)):
            s, n_tasks, held, _ = ra.plan_fields(plan, cls, ra.CLASSES[cls]["n_members"], REPO)
            self.assertEqual((s["run_tag"], n_tasks), (tag, 1 if cls == C else 3))
            self.assertLessEqual(held, s["reservation_node_h"])
            self.assertLessEqual(s["reservation_node_h"], most)


class Landed(unittest.TestCase):
    """The COMMITTED periods139r table (2026-12-22): built from periodsfix's production fetch, which the director accepted;
    the generator at the table's own commit gives its bytes again, and the driver passes it on this checkout's files."""

    def setUp(self):
        self.raw = (PKG / "tables" / "arrays-a-periods139r.json").read_bytes()
        self.table = json.loads(self.raw)
        self.fetch = f"{mt.ENS}/arrays-a-run-20261211/periodsfix-fetch-20261222T135445Z/s.out"
        if not ts.has_commit(self.table["commit"]):
            self.skipTest(f"{HIST} lacks the table's commit {self.table['commit']}")

    def test_the_validation_is_the_accepted_periodsfix_production(self):
        [v] = self.table["validations"].values()
        self.assertEqual((v["fetch"], v["fetch_sha256"]),
                         (self.fetch, "2766306f6d1102edccc9593932b50cc63f4affd402dcfbe527d1210be46c8aaf"))
        self.assertEqual((v["done"], v["sha256"]),
                         (f"/pscratch/sd/j/josephrb/ensemble-arraysa-periodsfix-20261222T132828Z/main/task-0/{NAME}/ensemble_data.done",
                          "3b8bdc49a7cf84b263fc12af090fd9119d8d3d752bc986c522923cb6d75e469c"))

    def test_the_driver_passes_the_committed_table_on_the_committed_files(self):
        members = ra.check_table(copy.deepcopy(self.table), "periods139r", REPO)
        self.assertEqual([m["name"] for m in members],
                         [f"5b_P{p}_b{b}_j-" for p, lo in (("A", 1001), ("B", 2001), ("C", 3001)) for b in range(lo, lo + 10)])

    def test_the_table_regenerates_byte_for_byte(self):
        table, files = mp.build_rerun(HIST, self.table["commit"], self.table["producer_commit"], self.fetch)
        self.assertEqual(files, {})
        self.assertEqual((json.dumps(table, indent=1, sort_keys=True) + "\n").encode(), self.raw)

    def test_a_fetch_at_another_classs_path_is_not_read(self):
        with self.assertRaisesRegex(mt.Refused, "is not the accepted periodsfix production fetch"):
            mp.build_rerun(HIST, self.table["commit"], self.table["producer_commit"],
                           self.fetch.replace("periodsfix-fetch-20261222T135445Z", "fetch-20261222T052153Z"))

    def test_a_commit_without_the_fetch_is_refused_not_a_traceback(self):
        """review of #2638, D12: the periodsfix table's commit is older than its production fetch"""
        out = io.StringIO()
        with tempfile.TemporaryDirectory() as t, contextlib.redirect_stderr(out), self.assertRaises(SystemExit) as stop:
            mp.main(["--repo", HIST, "--commit", TABLE["commit"], "--producer", ra.P139R_PRODUCER, "--out", t,
                     "--validation-fetch", self.fetch])
        self.assertEqual(str(stop.exception), f"REFUSED: {self.fetch} is not a file of {TABLE['commit']}")


if __name__ == "__main__":
    unittest.main()
