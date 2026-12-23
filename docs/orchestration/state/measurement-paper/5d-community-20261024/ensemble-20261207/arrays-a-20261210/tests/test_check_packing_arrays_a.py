"""check_packing_arrays_a against synthetic fetches built from the COMMITTED plan and roster (eav139, 2026-12-10).

A fetch here is what fetch_arrays_a.sh prints: an ``== sacct`` block (the columns it asks sacct for) and ``== FILE``
blocks of the run records. The production world is the real plan: 175 members, 16 per task, 11 main tasks and 11
repeat tasks, each member a step named for it, LANES at a time.

    python3 -B tests/test_check_packing_arrays_a.py
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import unittest
from unittest import mock
from datetime import datetime, timedelta
from pathlib import Path

PKG_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PKG_DIR))
sys.path.insert(0, str(PKG_DIR.parent / "pilot-20261208"))

import check_packing_arrays_a as cp  # noqa: E402
import run_arrays_a as ra  # noqa: E402
import run_pilot as rp  # noqa: E402

HEAD = "JobID|JobName|State|ExitCode|Start|End|ElapsedRaw|NodeList|MaxRSS|AllocTRES"
T0 = datetime(2026, 12, 11, 1, 0, 0)
CPU = "billing=128,cpu=128,mem=228G,node=1"
GPU = "billing=128,cpu=128,gres/gpu=4,mem=228G,node=1"
CLS = "universes"
PLAN = json.loads((PKG_DIR / "plan.json").read_text())["classes"][CLS]
NAMES = [m["name"] for m in json.loads((PKG_DIR / "tables" / f"arrays-a-{CLS}.json").read_text())["members"]]
N, TOTAL = PLAN["members_per_task"], len(NAMES)
TASKS = -(-TOTAL // N)
TAG = PLAN["run_tag"]


def ts(t):
    return t.strftime("%Y-%m-%dT%H:%M:%S")


def row(jid, name, state="COMPLETED", start=T0, end=None, elapsed=90, tres=CPU):
    end = end if end is not None else start + timedelta(seconds=elapsed)
    s = start if isinstance(start, str) else ts(start)
    e = end if isinstance(end, str) else ts(end)
    return f"{jid}|{name}|{state}|0:0|{s}|{e}|{elapsed}|nid001|1K|{tres}"


def job_rows(jid, jobname, members, *, state="COMPLETED", start=T0, gap=100, spread=0, step_tres=CPU,
             table_step=False):
    """A job row, its batch step (which holds the job's GPUs, and is never a member step), and the members' numbered
    steps, LANES at a time; wave w starts at start + w*gap, its i-th step i*spread seconds later."""
    out = [row(jid, jobname, state, start, elapsed=gap * len(members), tres=GPU),
           row(f"{jid}.batch", "batch", state, start, elapsed=gap * len(members), tres=GPU)]
    sid = 0
    if table_step:
        out.append(row(f"{jid}.0", cp.TABLE_STEP, "COMPLETED", start - timedelta(seconds=60), elapsed=30))
        sid = 1
    for i, n in enumerate(members):
        w, lane = divmod(i, cp.LANES)
        out.append(row(f"{jid}.{sid + i}", n, "COMPLETED", start + timedelta(seconds=w * gap + lane * spread),
                       elapsed=90, tres=step_tres))
    return out


def record(members):
    return {"members": list(members), "attempts": {n: {"wave": i // cp.LANES + 1} for i, n in enumerate(members)}}


def file_block(rel, data):
    raw = json.dumps(data).encode()
    return f"== FILE {rel} sha256={hashlib.sha256(raw).hexdigest()} bytes={len(raw)}\n{raw.decode()}\n"


def pick(k):
    """Task k if the class's plan has it with a full slice (tasks 0..TASKS-2), else task TASKS-2."""
    return min(k, TASKS - 2)


def slice_of(k, kind):
    names = NAMES[k * N:(k + 1) * N]
    return names[:1] if kind == "repeat" else names


def table_ref(cls):
    """The fetched preflight's table: the committed class table's digest (check_packing binds it; read 4)."""
    return {"path": f"tables/arrays-a-{cls}.json",
            "sha256": hashlib.sha256((PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_bytes()).hexdigest()}


class World:
    """A production fetch: first job 300, main array 301, repeat array 302, every task ended with its record."""

    def __init__(self):
        self.rows = [row("300", f"ensarra_first_{TAG}", tres=GPU), row("301", f"ensarra_main_{TAG}", tres=GPU),
                     row("302", f"ensarra_rep_{TAG}", tres=GPU)]
        self.files = {"preflight/preflight.json": {"class": CLS, "table": table_ref(CLS),
                                                   "plan_summary": {"members_per_task": N, "n_members": TOTAL,
                                                                    "n_tasks": TASKS}}}
        for k in range(TASKS):
            for a, kind, short in (("301", "main", "main"), ("302", "repeat", "rep")):
                mem = slice_of(k, kind)
                self.rows += job_rows(f"{a}_{k}", f"ensarra_{short}_{TAG}", mem)
                self.files[f"{kind}/task-{k}/arrays-run.json"] = record(mem)

    def drop_task(self, jid):
        self.rows = [r for r in self.rows if not (r.startswith(f"{jid}|") or r.startswith(f"{jid}."))]
        kind = "main" if jid.startswith("301") else "repeat"
        self.files.pop(f"{kind}/task-{jid.split('_')[1]}/arrays-run.json", None)

    def text(self):
        return (f"main job 301\n== sacct 300,301,302\n{HEAD}\n" + "\n".join(self.rows) + "\n"
                + "".join(file_block(k, v) for k, v in self.files.items()))


def debug_world(members=None, *, state="COMPLETED", table_step=True, rec=True, **kw):
    members = list(ra.DEBUG_MEMBERS[CLS]) if members is None else members
    rows = job_rows("201", f"ensarradbg_{TAG}", members, state=state, table_step=table_step, **kw)
    files = {"debug/debug-run.json": record(members)} if rec else {}
    return (f"== sacct 201\n{HEAD}\n" + "\n".join(rows) + "\n"
            + "".join(file_block(k, v) for k, v in files.items()))


class Binding(unittest.TestCase):
    def test_the_checker_constants_are_the_drivers(self):
        self.assertEqual(cp.LANES, rp.LANES)
        # every class's smoke: the tag its debug job carries -> the driver's debug members (seeds included)
        self.assertEqual(cp.DEBUG_NAMES, {ra.job_names(c)["debug"].split("_", 1)[1]: set(ra.DEBUG_MEMBERS[c])
                                          for c in ra.CLASSES})
        self.assertEqual(set(cp.KIND), {"main", "rep", "first"})
        self.assertEqual(cp.CLASS_TAGS, {c: ra.job_names(c)["first"].rsplit("_", 1)[1] for c in ra.CLASSES})
        for c in ra.CLASSES:
            for name in ra.job_names(c).values():
                self.assertEqual(cp.ANY_JOB.fullmatch(name)["tag"], cp.CLASS_TAGS[c], name)
        jn = ra.job_names("universes")
        for k in ("debug", "first", "main", "repeat"):          # first: universes139's anchors (others: no member)
            self.assertTrue(cp.JOB.fullmatch(jn[k]), jn[k])

    def test_the_start_tolerance_is_the_readmes(self):
        """the package README states the packing check: a wave's steps start within 5 s; TOL_S is that number"""
        import re as _re
        readme = (Path(cp.__file__).resolve().parent / "README.md").read_text()
        (row,) = [l for l in readme.splitlines() if l.startswith("| `check_packing_arrays_a.py` |")]
        self.assertEqual(cp.TOL_S, int(_re.search(r"start within (\d+) s\b", row).group(1)))

    def test_the_bound_plan_is_the_committed_plan_and_roster(self):
        self.assertEqual(cp.bound_names(CLS), (N, NAMES))
        self.assertEqual(cp.bound_plan({"preflight/preflight.json": {"class": CLS, "table": table_ref(CLS), "plan_summary": {
            "members_per_task": 16, "n_members": 175, "n_tasks": 11}}}), (16, 175, 11))
        self.assertEqual([len(slice_of(k, "main")) for k in range(TASKS)], [16] * 10 + [15])


class Production(unittest.TestCase):
    def go(self, text):
        return cp.check(text)

    def assertPass(self, text, checked=None):
        ok, lines, n = self.go(text)
        self.assertTrue(ok, "\n".join(x for x in lines if x.startswith("FAIL")))
        if checked is not None:
            self.assertEqual(n, checked)
        return lines

    def assertFail(self, text, why):
        ok, lines, _ = self.go(text)
        self.assertFalse(ok)
        fails = [x for x in lines if x.startswith("FAIL")]
        self.assertTrue(any(why in x for x in fails), "\n".join(fails) or "\n".join(lines))

    def test_a_clean_production_fetch_passes_every_wave(self):
        # main: 10 tasks of 4 waves, task 10 of 15 members = 4 waves; repeat: 11 one-member waves
        self.assertPass(World().text(), checked=TASKS * 4 + TASKS)

    def test_the_batch_step_holds_gpus_and_is_no_member_step(self):
        w = World()
        self.assertTrue(any(".batch|" in r and "gres/gpu" in r for r in w.rows))
        self.assertPass(w.text())

    def test_a_member_step_holding_gpus_fails(self):
        w = World()
        w.rows = [r.replace(CPU, GPU) if r.startswith("301_3.5|") else r for r in w.rows]
        self.assertFail(w.text(), "301_3.5")

    def test_a_wave_started_apart_fails(self):
        w = World()
        w.rows = [r for r in w.rows if not r.startswith("301_2")] + job_rows(
            "301_2", f"ensarra_main_{TAG}", slice_of(2, "main"), spread=cp.TOL_S // 2 + 1)
        self.assertFail(w.text(), "wave 1: starts spread")
        w = World()                                           # exactly TOL_S apart is together
        w.rows = [r for r in w.rows if not r.startswith("301_2")] + job_rows(
            "301_2", f"ensarra_main_{TAG}", slice_of(2, "main"), spread=0)
        self.assertPass(w.text())

    def test_a_wave_spread_of_exactly_tol_s_is_together(self):
        for late, passes in ((cp.TOL_S, True), (cp.TOL_S + 1, False)):
            with self.subTest(late=late):
                w = World()
                w.rows = [row("301_2.3", r.split("|")[1], start=T0 + timedelta(seconds=late)) if r.startswith("301_2.3|")
                          else r for r in w.rows]
                if passes:
                    self.assertPass(w.text())
                else:
                    self.assertFail(w.text(), f"301_2 wave 1: starts spread {late} s")

    def test_a_task_outside_the_plan_is_unreadable(self):
        """9e168906 (read 4): roster_slice refuses an index past the plan, never an empty slice."""
        for jid in (f"301_{TASKS}", f"302_{TASKS}"):
            with self.subTest(jid=jid):
                w = World()
                w.rows += job_rows(jid, f"ensarra_{'main' if jid[2] == '1' else 'rep'}_{TAG}", NAMES[:1])
                self.assertRaisesRegex(cp.Unreadable, f"outside the plan's 0..{TASKS - 1}", cp.check, w.text())

    def test_any_row_of_a_task_past_the_plan_fails_in_any_state(self):
        """3b0b01a1: a concrete row <array>_<k>, k >= n_tasks, is a FAIL whatever its state (a pending one too)."""
        for jid, short in ((f"301_{TASKS}", "main"), (f"302_{TASKS + 1}", "rep")):
            with self.subTest(jid=jid):
                w = World()
                w.rows.append(row(jid, f"ensarra_{short}_{TAG}", "PENDING", "Unknown", "Unknown", 0))
                self.assertFail(w.text(), f"name tasks outside the plan's 0..{TASKS - 1}")

    def test_more_steps_than_the_records_members_fails(self):
        w = World()
        k = pick(5)
        w.rows.append(row(f"301_{k}.16", NAMES[0], start=T0 + timedelta(seconds=400)))
        self.assertFail(w.text(), f"301_{k}: 17 steps, 16 members")

    def test_a_wave_started_while_the_previous_one_runs_fails(self):
        w = World()
        del w.files["main/task-0/arrays-run.json"]
        mem = slice_of(0, "main")
        rows = job_rows("301_0", f"ensarra_main_{TAG}", mem[:8], state="RUNNING")
        rows = [row("301_0.2", mem[2], "RUNNING", T0, "Unknown", 300) if r.startswith("301_0.2|") else r for r in rows]
        w.rows = [r for r in w.rows if not r.startswith("301_0")] + rows
        self.assertFail(w.text(), "301_0 wave 2: started while a step of the previous wave has no End")

    def test_an_unknown_start_does_not_hide_an_early_one(self):
        """9e168906 (read 4): the overlap check takes the earliest PARSEABLE start of a wave, an Unknown beside it."""
        w = World()
        del w.files["main/task-0/arrays-run.json"]
        mem = slice_of(0, "main")
        rows = job_rows("301_0", f"ensarra_main_{TAG}", mem[:8], state="RUNNING")
        rows = [row("301_0.4", mem[4], "RUNNING", T0 + timedelta(seconds=30), "Unknown", 1) if r.startswith("301_0.4|")
                else row("301_0.5", mem[5], "PENDING", "Unknown", "Unknown", 0) if r.startswith("301_0.5|")
                else r for r in rows]
        w.rows = [r for r in w.rows if not r.startswith("301_0")] + rows
        self.assertFail(w.text(), "301_0 wave 2: starts")

    def test_overlapping_waves_fail(self):
        w = World()
        w.rows = [r for r in w.rows if not r.startswith("301_4")] + job_rows(
            "301_4", f"ensarra_main_{TAG}", slice_of(4, "main"), gap=60)          # 90-s steps every 60 s
        self.assertFail(w.text(), "before the previous wave ended")

    def test_a_missing_task_fails_and_a_pending_one_is_excused(self):
        w, k = World(), pick(7)
        w.drop_task(f"301_{k}")
        self.assertFail(w.text(), f"301_{k}: the plan's task is not in the accounting")
        w.rows.append(row(f"301_[{k}]", f"ensarra_main_{TAG}", "PENDING", "Unknown", "Unknown", 0))
        lines = self.assertPass(w.text())
        self.assertIn(f"--   main 301_{k}: not in the accounting yet (the array has pending tasks)", lines)

    def test_a_grouped_row_excuses_only_pending_tasks_of_the_plan(self):
        w = World()
        for k in (5, 6, 7, 9):
            w.drop_task(f"301_{k}")
        w.rows.append(row("301_[5-7,9%11]", f"ensarra_main_{TAG}", "PENDING", "Unknown", "Unknown", 0))
        self.assertPass(w.text())
        for bad, why in (("301_[5-7,9,11%11]", "are not PENDING rows of tasks 0..10"),   # a task outside the plan
                         ("301_[5-7]", "301_9: the plan's task is not in the accounting")):
            with self.subTest(bad=bad):
                v = World()
                for k in (5, 6, 7, 9):
                    v.drop_task(f"301_{k}")
                v.rows.append(row(bad, f"ensarra_main_{TAG}", "PENDING", "Unknown", "Unknown", 0))
                self.assertFail(v.text(), why)
        v = World()
        v.drop_task("301_5")
        v.rows.append(row("301_[5]", f"ensarra_main_{TAG}", "RUNNING", "Unknown", "Unknown", 0))
        self.assertFail(v.text(), "are not PENDING rows")

    def test_pending_ids_expand_exactly(self):
        self.assertEqual(cp.pending_ids("301_[1-3,5%11]"), {1, 2, 3, 5})
        self.assertEqual(cp.pending_ids("301_[10]"), {10})
        for bad in ("301_[1-3", "301_1-3", "301_[a]", "_[1]"):
            with self.subTest(bad=bad):
                self.assertRaises(cp.Unreadable, cp.pending_ids, bad)

    def test_a_missing_array_of_a_production_fetch_fails(self):
        w = World()
        w.rows = [r for r in w.rows if not r.startswith("302")]
        w.files = {k: v for k, v in w.files.items() if not k.startswith("repeat/")}
        self.assertFail(w.text(), "the repeat array is not in the sacct block")

    def test_a_record_not_its_roster_slice_is_unreadable(self):
        for what, members in (("the next slice", slice_of(4, "main")),
                              ("one dropped", slice_of(3, "main")[:-1]),
                              ("reordered", slice_of(3, "main")[::-1])):
            with self.subTest(what=what):
                w = World()
                w.files["main/task-3/arrays-run.json"] = record(members)
                self.assertRaisesRegex(cp.Unreadable, "roster's slice", cp.check, w.text())
        w = World()
        w.files["repeat/task-3/arrays-run.json"] = record(slice_of(3, "main")[1:2])
        self.assertRaisesRegex(cp.Unreadable, "roster's slice", cp.check, w.text())

    def test_a_record_whose_waves_are_not_lanes_at_a_time_is_unreadable(self):
        w = World()
        rec = record(slice_of(1, "main"))
        rec["attempts"][slice_of(1, "main")[4]]["wave"] = 1
        w.files["main/task-1/arrays-run.json"] = rec
        self.assertRaisesRegex(cp.Unreadable, "at a time", cp.check, w.text())

    def test_steps_of_another_wave_fail(self):
        w, k = World(), pick(6)
        mem = slice_of(k, "main")
        swapped = [mem[4], *mem[1:4], mem[0], *mem[5:]]                 # wave 1 and 2 trade a member
        w.rows = [r for r in w.rows if not r.startswith(f"301_{k}")] + job_rows(f"301_{k}", f"ensarra_main_{TAG}", swapped)
        self.assertFail(w.text(), "are not the record's wave")

    def test_an_ended_task_without_its_record_fails(self):
        w, k = World(), pick(8)
        del w.files[f"main/task-{k}/arrays-run.json"]
        self.assertFail(w.text(), f"301_{k}: ended COMPLETED and the fetch holds no run record")

    def test_a_missing_wave_fails_in_an_ended_job_and_is_not_reached_in_a_live_one(self):
        w = World()
        w.rows = [r for r in w.rows if not r.startswith("301_0.15|")]  # the last step of wave 4
        self.assertFail(w.text(), "301_0 wave 4: only 3 of 4")
        w = World()                                           # a lost step in wave 1 shifts the later waves' members
        w.rows = [r for r in w.rows if not r.startswith("301_0.1|")]
        self.assertFail(w.text(), "301_0 wave 1: steps")
        w = World()
        mem = slice_of(0, "main")
        w.rows = [r for r in w.rows if not r.startswith("301_0")] + job_rows("301_0", f"ensarra_main_{TAG}", mem[:8],
                                                                            state="COMPLETED")
        self.assertFail(w.text(), "301_0 wave 3: no step in a job that ended COMPLETED")
        w = World()
        del w.files["main/task-0/arrays-run.json"]
        live = job_rows("301_0", f"ensarra_main_{TAG}", mem[:8], state="RUNNING")
        live = [r.replace("|COMPLETED|", "|RUNNING|", 1) if r.startswith("301_0.") and r.split("|")[0] in
                ("301_0.4", "301_0.5", "301_0.6", "301_0.7") else r for r in live]
        w.rows = [r for r in w.rows if not r.startswith("301_0")] + live
        lines = self.assertPass(w.text())
        self.assertIn(f"--   ensarra_main_{TAG} 301_0 wave 3: not reached (RUNNING)", lines)

    def test_a_live_partial_wave_is_starting_only_while_young(self):
        mem = slice_of(0, "main")
        for elapsed, passes in ((cp.TOL_S, True), (cp.TOL_S + 1, False)):
            with self.subTest(elapsed=elapsed):
                w = World()
                del w.files["main/task-0/arrays-run.json"]
                rows = job_rows("301_0", f"ensarra_main_{TAG}", mem[:6], state="RUNNING")
                rows = [row(r.split("|")[0], r.split("|")[1], "RUNNING", T0 + timedelta(seconds=100), "Unknown",
                            elapsed) if r.split("|")[0] in ("301_0.4", "301_0.5") else r for r in rows]
                w.rows = [r for r in w.rows if not r.startswith("301_0")] + rows
                if passes:
                    self.assertIn(f"--   ensarra_main_{TAG} 301_0 wave 2: starting (2 of 4, each <= {cp.TOL_S} s old)",
                                  self.assertPass(w.text()))
                else:
                    self.assertFail(w.text(), "301_0 wave 2: only 2 of 4")

    def test_a_preflight_summary_not_the_committed_plan_is_unreadable(self):
        for summ in ({"members_per_task": 15, "n_members": TOTAL, "n_tasks": TASKS},
                     {"members_per_task": N, "n_members": 174, "n_tasks": TASKS},
                     {"members_per_task": N, "n_members": TOTAL, "n_tasks": 12}):
            with self.subTest(summ=summ):
                w = World()
                w.files["preflight/preflight.json"] = {"class": CLS, "table": table_ref(CLS), "plan_summary": summ}
                self.assertRaisesRegex(cp.Unreadable, "not the committed plan", cp.check, w.text())

    def test_a_preflight_class_not_a_plan_class_is_unreadable(self):
        for cls in (None, "spectators", 1, ["universes"]):
            with self.subTest(cls=cls):
                w = World()
                pre = dict(w.files["preflight/preflight.json"])
                if cls is None:
                    pre.pop("class")
                else:
                    pre["class"] = cls
                w.files["preflight/preflight.json"] = pre
                self.assertRaises(cp.Unreadable, cp.check, w.text())

    def test_a_fetch_is_one_class(self):
        """read 1 (MAJOR 2): every class-naming record names ONE class, and every arrays-a job carries its tag"""
        other = next(c for c in cp.CLASS_TAGS if c != CLS)
        otag = cp.CLASS_TAGS[other]
        w = World()
        self.assertEqual(cp.one_class(cp.sacct_rows(w.text()), cp.fetched_files(w.text())), CLS)
        cases = {}
        w = World(); w.rows.append(row("399", f"ensarra_main_{otag}", tres=GPU)); cases["a job of the other class"] = w
        w = World(); w.rows.append(row("398", f"ensarradbg_{otag}", tres=GPU)); cases["a smoke of the other class"] = w
        w = World()
        w.files["main/task-0/arrays-run.json"] = {**w.files["main/task-0/arrays-run.json"], "class": other}
        cases["a run record of the other class"] = w
        w = World()
        w.rows = [r.replace(f"_{TAG}|", f"_{otag}|") for r in w.rows]
        cases["every job of the other class"] = w
        for what, w in cases.items():
            with self.subTest(what):
                self.assertRaises(cp.Unreadable, cp.check, w.text())
        # a live fetch (no record names a class): the job tags must still be one
        w = World(); w.files = {}
        self.assertIsNone(cp.one_class(cp.sacct_rows(w.text()), {}))
        w.rows.append(row("399", f"ensarra_rep_{otag}", tres=GPU))
        self.assertRaises(cp.Unreadable, cp.one_class, cp.sacct_rows(w.text()), {})

    def test_the_slice_is_the_preflight_classs_roster(self):
        """the roster is read from the class the fetched preflight names, never from member names"""
        other = "seeds" if CLS == "universes" else "universes"
        w = World()
        w.files["preflight/preflight.json"] = {**w.files["preflight/preflight.json"], "class": other}
        self.assertRaises(cp.Unreadable, cp.check, w.text())


class TopLevel(unittest.TestCase):
    """read 2 of setA139, M2, and the director's D01: the packing check reads the fetch at its top level. Its sacct rows
    come from the preamble, its records from the FILE blocks before the first TAIL or MANIFEST, each at its header's
    byte count and sha256; nothing in an unframed log tail is ever evidence"""
    FORGED = file_block("main/task-0/arrays-run.json", {"members": ["FORGED"], "attempts": {}})

    def whole(self, text, tail=""):
        return text + "== TAIL main/task-0/logs/x.out\n" + tail + "== MANIFEST\nabc\tpath\nend=x rc=0\n"

    def test_a_block_in_an_unframed_tail_is_not_evidence(self):
        w = World()
        clean = self.whole(w.text())
        forged = self.whole(w.text(), "member log line\n" + self.FORGED + "== sacct 999\n" + HEAD + "\n999|x\n")
        self.assertEqual(cp.fetched_files(forged), cp.fetched_files(clean))
        self.assertEqual(cp.fetched_files(forged)["main/task-0/arrays-run.json"], w.files["main/task-0/arrays-run.json"])
        self.assertEqual(cp.sacct_rows(forged), cp.sacct_rows(clean))
        self.assertEqual(cp.check(forged)[0], cp.check(clean)[0])
        self.assertTrue(cp.check(clean)[0])

    def test_the_evidence_region_refuses_what_is_not_a_block(self):
        w = World()
        text = w.text()
        blk = file_block("main/task-0/arrays-run.json", w.files["main/task-0/arrays-run.json"])
        head, body = blk.split("\n", 1)
        cases = {
            "a block printed twice": (self.whole(text + blk), "printed twice"),
            "a stray line between blocks": (self.whole(text.replace(blk, "stray\n" + blk, 1)), "a line outside any block"),
            "a block not at its sha256": (self.whole(text.replace(blk, head + "\n" + body.replace("1", "2", 1), 1)),
                                          "does not hash"),
            "a block short of its byte count": (text.replace(blk, head.replace("bytes=", "bytes=9") + "\n" + body, 1),
                                                "bytes and the dump's newline"),
        }
        for what, (bad, why) in cases.items():
            with self.subTest(what=what):
                with self.assertRaises(cp.Unreadable) as cm:
                    cp.fetched_files(bad)
                self.assertIn(why, str(cm.exception))
        ok = self.whole(text.replace(blk, "== SKIPPED x (not a plain file)\nFETCH-ERROR stat y\n" + blk, 1))
        self.assertEqual(cp.fetched_files(ok), cp.fetched_files(self.whole(text)))

    def test_sacct_rows_come_from_the_preamble_only(self):
        w = World()
        text = w.text()
        sacct = text[text.index("== sacct"):text.index("== FILE")]
        moved = text.replace(sacct, "", 1) + file_block("logs/x.json", {"log": sacct})
        log = "== FILE logs/x.out sha256={} bytes={}\n{}\n".format(hashlib.sha256(sacct.encode()).hexdigest(),
                                                                   len(sacct.encode()), sacct)
        for what, bad in (("in a JSON block", moved), ("as a dumped log's bytes", text.replace(sacct, "", 1) + log)):
            with self.subTest(what=what):
                with self.assertRaises(cp.Unreadable) as cm:
                    cp.sacct_rows(bad)
                self.assertIn("no '== sacct' block", str(cm.exception))


class Debug(unittest.TestCase):
    def test_a_smoke_of_mixed_classes_is_unreadable(self):
        """read 1's planted case: a marker naming this class over another class's job and member steps"""
        other = next(c for c in cp.CLASS_TAGS if c != CLS)
        text = debug_world()
        marked = text + file_block("ENS-DEBUG-PW.json", {"schema": "ensemble-debug-pw/1", "class": other})
        self.assertRaises(cp.Unreadable, cp.check, marked)
        swapped = text.replace(f"ensarradbg_{TAG}|", f"ensarradbg_{cp.CLASS_TAGS[other]}|")
        self.assertRaises(cp.Unreadable, cp.check, swapped + file_block("ENS-DEBUG-PW.json", {"class": CLS}))
        ok, lines, _ = cp.check(text + file_block("ENS-DEBUG-PW.json", {"class": CLS}))
        self.assertTrue(ok, lines)

    def test_a_clean_smoke_passes(self):
        ok, lines, n = cp.check(debug_world())
        self.assertTrue(ok, lines)
        self.assertEqual(n, 1)

    def test_the_table_step_holding_gpus_fails(self):
        text = debug_world().replace(f"{cp.TABLE_STEP}|COMPLETED|0:0", f"{cp.TABLE_STEP}|COMPLETED|0:0", 1)
        text = "\n".join(r.replace(CPU, GPU) if r.startswith("201.0|") else r for r in text.split("\n"))
        ok, lines, _ = cp.check(text)
        self.assertFalse(ok)
        self.assertTrue(any("201.0 (make-table) holds GPUs" in x for x in lines), lines)

    def test_a_table_step_among_the_member_steps_fails(self):
        mem = list(ra.DEBUG_MEMBERS[CLS])
        text = debug_world()
        text = text.replace(f"201.4|{mem[3]}|", f"201.4|{cp.TABLE_STEP}|")
        ok, lines, _ = cp.check(text)
        self.assertFalse(ok)
        self.assertTrue(any(f"a {cp.TABLE_STEP} step among the member steps" in x for x in lines), lines)

    def test_an_ended_smoke_without_its_table_step_first_fails(self):
        ok, lines, _ = cp.check(debug_world(table_step=False))
        self.assertFalse(ok)
        self.assertTrue(any("its first step is not the table step" in x for x in lines), lines)

    def test_a_smoke_of_other_members_is_unreadable(self):
        dbg = list(ra.DEBUG_MEMBERS[CLS])
        other = [*dbg[:3], next(n for n in reversed(NAMES) if n not in dbg)]
        self.assertRaisesRegex(cp.Unreadable, "the smoke ran", cp.check, debug_world(other))
        twice = [*dbg, dbg[0]]
        self.assertRaises(cp.Unreadable, cp.check, debug_world(twice))

    def test_an_ended_smoke_without_a_record_fails(self):
        ok, lines, _ = cp.check(debug_world(rec=False))
        self.assertFalse(ok)
        self.assertTrue(any("holds no run record" in x for x in lines), lines)


class Main(unittest.TestCase):
    def run_main(self, text):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "fetch.out"
            p.write_text(text)
            return subprocess.run([sys.executable, "-I", "-B", str(PKG_DIR / "check_packing_arrays_a.py"), str(p)],
                                  capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def test_the_exit_codes(self):
        r = self.run_main(World().text())
        self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (0, "PACKING PASS"), r.stdout[-500:])
        w = World()
        w.rows = [x.replace(CPU, GPU) if x.startswith("301_3.5|") else x for x in w.rows]
        r = self.run_main(w.text())
        self.assertEqual((r.returncode, r.stdout.splitlines()[-1]), (1, "PACKING FAIL"))
        r = self.run_main("no sacct here\n")
        self.assertEqual(r.returncode, 2)
        self.assertIn("UNREADABLE", r.stdout)
        r = self.run_main(f"== sacct 201\n{HEAD}\n" + row("201", f"ensarradbg_{TAG}", "PENDING", "Unknown", "Unknown", 0)
                          + "\n")
        self.assertEqual(r.returncode, 2, r.stdout[-500:])                 # a pending smoke: nothing checked
        self.assertIn("PACKING NOT CHECKED", r.stdout)
        # NIT (sent to ibu-chi 12-10): arrays whose every task is still pending ("A_[0-10%11]" rows) leave no member
        # job, and that is reported as a FAIL (rc 1), not "no wave could be checked" (rc 2) as the docstring says.
        # It fails closed; flip to 2 if the checker changes.
        w = World()
        w.rows = w.rows[:3] + [row("301_[0-10%11]", f"ensarra_main_{TAG}", "PENDING", "Unknown", "Unknown", 0),
                               row("302_[0-10%11]", f"ensarra_rep_{TAG}", "PENDING", "Unknown", "Unknown", 0)]
        w.files = {"preflight/preflight.json": w.files["preflight/preflight.json"]}
        r = self.run_main(w.text())
        self.assertEqual(r.returncode, 1, r.stdout[-500:])
        self.assertIn("no arrays-a member job", r.stdout)


def class_globals(cls):
    """This module's fixture constants for another class (its committed plan entry and table)."""
    plan = json.loads((PKG_DIR / "plan.json").read_text())["classes"][cls]
    names = [m["name"] for m in json.loads((PKG_DIR / "tables" / f"arrays-a-{cls}.json").read_text())["members"]]
    n = plan["members_per_task"]
    return dict(CLS=cls, PLAN=plan, NAMES=names, N=n, TOTAL=len(names), TASKS=-(-len(names) // n), TAG=plan["run_tag"])


class SeedsMixin:
    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], **class_globals("seeds"))
        p.start()
        self.addCleanup(p.stop)
        super().setUp()


class SeedsProduction(SeedsMixin, Production):
    """Every Production test again, on a seeds fetch (80 members, 16 per task: 5 tasks, jobs *_see)."""

    def test_a_grouped_row_excuses_only_pending_tasks_of_the_plan(self):
        self.skipTest("its grouped rows (301_[5-7,9%11]) name universes' 11 tasks; the parse is class-free and "
                      "test_pending_ids_expand_exactly covers it")

    def test_the_seeds_fixture_is_the_committed_plan(self):
        self.assertEqual((CLS, N, TOTAL, TASKS, TAG), ("seeds", 16, 80, 5, "see"))


class SeedsDebug(SeedsMixin, Debug):
    """Every Debug test again, on a seeds smoke (ensarradbg_see, the four seeds debug members)."""


class U139Anchors(unittest.TestCase):
    """universes139's first job runs the committed table's 7 anchors after its table step, LANES at a time (two waves,
    4 + 3): each wave must start within TOL_S (ibu-chi 9af47d80, the gate tier3 asked for: a serialized anchor wave
    would burn the 45-min first job and fail it)."""

    def setUp(self):
        p = mock.patch.multiple(sys.modules[__name__], **class_globals("universes139"))
        p.start()
        self.addCleanup(p.stop)
        self.anchors = [m["name"] for m in json.loads((PKG_DIR / "tables" / "arrays-a-universes139.json").read_text())
                        ["anchors"]["members"]]

    def world(self, anchors=None, *, rec=True, rec_anchors=None, **kw):
        w = World()
        anchors = self.anchors if anchors is None else anchors
        kw.setdefault("table_step", True)
        w.rows = job_rows("300", f"ensarra_first_{TAG}", anchors, **kw) + w.rows[1:]
        if rec:
            names = self.anchors if rec_anchors is None else rec_anchors
            w.files["first/arrays-run.json"] = {"anchors": list(names), "slurm_job": "300",
                                                "table": {"sha256": hashlib.sha256((PKG_DIR / "tables" /
                                                          "arrays-a-universes139.json").read_bytes()).hexdigest()},
                                                "attempts": {n: {"wave": i // cp.LANES + 1} for i, n in enumerate(names)}}
        return w

    def test_a_first_record_of_another_job_or_table_is_unreadable(self):
        """Read 2 of universes139: the fetched first record is THIS allocation's (slurm_job), on the committed
        table the anchors came from (its sha256)."""
        for over in ({"slurm_job": "999"}, {"slurm_job": None}, {"table": {"sha256": "0" * 64}}, {"table": None}):
            with self.subTest(over=over):
                w = self.world()
                w.files["first/arrays-run.json"].update(over)
                self.assertFail(w)

    def test_a_preflight_on_another_table_is_unreadable(self):
        """Read 3 of universes139: the roster and anchors come from the committed table, so the fetched preflight
        must name that table."""
        w = self.world()
        w.files["preflight/preflight.json"]["table"] = {"path": "x", "sha256": "0" * 64}
        with self.assertRaises(cp.Unreadable):
            self.check(w)

    def test_a_preflight_table_that_is_not_an_object_is_unreadable(self):
        for bad in ("x", ["0" * 64], 5, {}):
            with self.subTest(table=bad):
                w = self.world()
                w.files["preflight/preflight.json"]["table"] = bad
                with self.assertRaises(cp.Unreadable):
                    self.check(w)

    def test_a_preflight_without_a_table_is_unreadable_in_every_class(self):
        """Read 4: an absent or null preflight table is no binding (it passed before, in all three classes)."""
        for cls in ("universes", "seeds", "universes139"):
            with mock.patch.multiple(sys.modules[__name__], **class_globals(cls)):
                for how in ("absent", "null"):
                    with self.subTest(cls=cls, how=how):
                        w = World()
                        if how == "absent":
                            w.files["preflight/preflight.json"].pop("table")
                        else:
                            w.files["preflight/preflight.json"]["table"] = None
                        with self.assertRaises(cp.Unreadable):
                            cp.check(w.text())

    def test_a_pending_first_job_with_a_stale_record_fails(self):
        """Read 3 of universes139: a present first record is checked even while its job pends."""
        w = self.world()
        w.rows = [r for r in w.rows if not (r.startswith("300|") or r.startswith("300."))]
        w.rows.insert(0, row("300", f"ensarra_first_{TAG}", "PENDING", "Unknown", "Unknown", 0))
        w.files["first/arrays-run.json"]["slurm_job"] = "299"
        self.assertFail(w)

    def test_a_live_first_job_with_anchor_steps_and_no_table_step_fails(self):
        """Read 2 of universes139: wave 1's order after the table step cannot be checked without the table row."""
        self.assertFail(self.world(state="RUNNING", table_step=False))

    def check(self, w):
        return cp.check(w.text())

    def assertPass(self, w):
        ok, lines, n = self.check(w)
        self.assertTrue(ok, "\n".join(x for x in lines if x.startswith("FAIL")))
        return n

    def assertFail(self, w):
        try:
            ok, lines, _ = self.check(w)
        except cp.Unreadable:
            return
        self.assertFalse(ok, "\n".join(lines))

    def test_the_fixture_is_the_committed_class(self):
        self.assertEqual((CLS, TAG, len(self.anchors)), ("universes139", "u39", 7))
        self.assertEqual(cp.bound_anchors(World().files), self.anchors)

    def test_two_waves_each_within_tol_pass_and_are_counted(self):
        """job_rows starts lane i at i*spread: a wave of LANES spans (LANES-1)*spread"""
        n = self.assertPass(self.world())
        self.assertEqual(self.assertPass(self.world(spread=cp.TOL_S // (cp.LANES - 1))), n)
        w = self.world()
        w.rows = [r for r in w.rows if not r.startswith("300")] + [row("300", f"ensarra_first_{TAG}", tres=GPU)]
        self.assertFail(w)                                   # (the first job without its anchors' steps)

    def test_a_spread_wave_fails(self):
        self.assertFail(self.world(spread=cp.TOL_S // (cp.LANES - 1) + 1))
        self.assertFail(self.world(spread=100))

    def test_one_anchor_a_full_member_time_late_fails(self):
        w = self.world()
        i = next(k for k, r in enumerate(w.rows) if r.split("|")[1] == self.anchors[1])
        f = w.rows[i].split("|")
        late = datetime.strptime(f[4], "%Y-%m-%dT%H:%M:%S") + timedelta(seconds=90)
        f[4], f[5] = ts(late), ts(late + timedelta(seconds=90))
        w.rows[i] = "|".join(f)
        self.assertFail(w)

    def test_fewer_than_seven_anchors_fail(self):
        self.assertFail(self.world(self.anchors[:6]))                              # a step missing, record full
        self.assertFail(self.world(self.anchors[:6], rec_anchors=self.anchors[:6]))  # the record names 6

    def test_a_non_anchor_member_in_the_first_job_fails(self):
        self.assertFail(self.world([*self.anchors[:6], NAMES[0]]))

    def test_no_table_step_fails(self):
        self.assertFail(self.world(table_step=False))

    def test_no_first_record_fails(self):
        self.assertFail(self.world(rec=False))

    def test_a_running_first_job_with_no_record_yet_is_checked_against_the_anchors(self):
        """no record yet (the job still runs): the anchors are the committed table's, so 7 anchor steps pass and a
        non-anchor step fails"""
        self.assertPass(self.world(rec=False, state="RUNNING"))
        self.assertFail(self.world([*self.anchors[:6], NAMES[0]], rec=False, state="RUNNING"))

    def test_the_fetch_must_hold_exactly_one_first_job(self):
        """read 1 of universes139, #6: a missing first job must not leave the anchors unchecked"""
        w = self.world()
        w.rows = [r for r in w.rows if not r.split("|")[0].split(".")[0] == "300"]
        self.assertFail(w)                                                      # no first job at all
        w = self.world()
        w.rows += job_rows("301", f"ensarra_first_{TAG}", self.anchors, table_step=True)
        self.assertFail(w)                    # two first jobs (read 3: the record binds job 300, so 301 is unreadable)
        w = self.world()
        w.rows += [row("300.extern", "extern")]                                   # a job's step is not a second job
        self.assertPass(w)
        w = self.world()
        w.rows += [row("399", f"ensarra_first_{TAG}", state="PENDING", elapsed=0)]  # a second, even pending, fails
        self.assertFail(w)

    def set_table_end(self, w, end):
        i = next(k for k, r in enumerate(w.rows) if r.split("|")[1] == cp.TABLE_STEP)
        f = w.rows[i].split("|")
        f[5] = end if isinstance(end, str) else ts(end)
        w.rows[i] = "|".join(f)

    def test_wave_one_starts_only_after_the_table_step_ended(self):
        """read 1 of universes139, #6: the anchors' first wave may not overlap the table step"""
        for end, good in ((T0 - timedelta(seconds=1), True), (T0, True), (T0 + timedelta(seconds=1), False),
                          (T0 + timedelta(seconds=200), False), ("Unknown", False)):
            with self.subTest(end=end):
                w = self.world()
                self.set_table_end(w, end)
                (self.assertPass if good else self.assertFail)(w)

    def test_a_class_without_anchors_skips_its_first_job(self):
        p = mock.patch.multiple(sys.modules[__name__], **class_globals("universes"))
        p.start()
        self.addCleanup(p.stop)
        self.assertEqual(cp.bound_anchors(World().files), [])
        self.assertTrue(cp.check(World().text())[0])



class Cresp139Smoke(unittest.TestCase):
    """cresp139's smoke (tag c39): one make-table step, then its one member; a second table step among the members
    fails as for every class."""

    def text(self, steps):
        member = ra.DEBUG_MEMBERS["cresp139"][0]
        rows = [row("201", "ensarradbg_c39", tres=GPU), row("201.batch", "batch", tres=GPU)]
        rows += [row(f"201.{i}", n, start=T0 + timedelta(seconds=30 * i), elapsed=20 if n == cp.TABLE_STEP else 90)
                 for i, n in enumerate(steps)]
        return (f"== sacct 201\n{HEAD}\n" + "\n".join(rows) + "\n"
                + file_block("debug/debug-run.json", record([member])))

    def test_a_clean_c39_smoke_passes(self):
        ok, lines, n = cp.check(self.text([cp.TABLE_STEP, ra.DEBUG_MEMBERS["cresp139"][0]]))
        self.assertTrue(ok, lines)
        self.assertEqual(n, 1)

    def test_a_c39_smoke_without_its_table_step_or_with_two_fails(self):
        m = ra.DEBUG_MEMBERS["cresp139"][0]
        for steps in ([m], [cp.TABLE_STEP, cp.TABLE_STEP, m]):
            with self.subTest(steps=steps):
                ok, lines, _ = cp.check(self.text(steps))
                self.assertFalse(ok, lines)


class RebindSmokes(unittest.TestCase):
    """laterals139's and periods139's smokes (tags l39, p39): one make-table step per debug member's dump (2 and 3,
    computed here from the debug members: each lateral and each period is its own dump), then the members' one wave;
    one table step fewer, or one more among the members, fails (read 2 of the rebind classes, MAJOR)"""

    def text(self, tag, members, steps):
        rows = [row("201", f"ensarradbg_{tag}", tres=GPU), row("201.batch", "batch", tres=GPU)]
        n_tab = sum(1 for x in steps if x == cp.TABLE_STEP)    # table steps one after another, then ONE wave together
        rows += [row(f"201.{i}", x, start=T0 + timedelta(seconds=30 * i), elapsed=20) if x == cp.TABLE_STEP else
                 row(f"201.{i}", x, start=T0 + timedelta(seconds=30 * n_tab), elapsed=90) for i, x in enumerate(steps)]
        return (f"== sacct 201\n{HEAD}\n" + "\n".join(rows) + "\n"
                + file_block("debug/debug-run.json", record(list(members))))

    def test_the_rebind_smokes(self):
        for cls, tag in (("laterals139", "l39"), ("periods139", "p39"), ("periods139r", "p39r")):
            members = ra.DEBUG_MEMBERS[cls]
            dumps = {m.split("_b")[0] for m in members}           # lat_<E> / 5b_<P>: one dump each
            self.assertEqual(len(dumps), len(members))
            good = [cp.TABLE_STEP] * len(dumps) + list(members)
            with self.subTest(cls=cls):
                ok, lines, n = cp.check(self.text(tag, members, good))
                self.assertTrue(ok, lines)
                self.assertEqual(n, 1)                          # check's count: the waves checked (one, <= 4 lanes)
            for bad in (good[1:], [cp.TABLE_STEP] + good):
                with self.subTest(cls=cls, steps=bad):
                    ok, lines, _ = cp.check(self.text(tag, members, bad))
                    self.assertFalse(ok, lines)

    def test_periods139s_first_job_builds_its_four_dump_tables(self):
        self.assertEqual(cp.TABLE_STEPS["p39"]["first"], len(("PA", "PB", "PC", "ALL")))
        for tag in ("l39", "p39r"):                              # no anchors: their first job is skipped
            self.assertNotIn("first", cp.TABLE_STEPS[tag])

    def first(self, cls, n_tables, anchors):
        """A whole production fetch of cls whose first job ran n_tables make-table steps, then its anchors"""
        p = mock.patch.multiple(sys.modules[__name__], **class_globals(cls))
        with p:
            w = World()
            steps = [row(f"300.{i}", cp.TABLE_STEP, start=T0 + timedelta(seconds=30 * i), elapsed=20) for i in range(n_tables)]
            steps += [row(f"300.{n_tables + i}", a, start=T0 + timedelta(seconds=30 * n_tables), elapsed=90)
                      for i, a in enumerate(anchors)]
            w.rows = [row("300", f"ensarra_first_{TAG}", tres=GPU), row("300.batch", "batch", tres=GPU), *steps,
                      *(r for r in w.rows if not r.startswith("300"))]
            if anchors:
                w.files["first/arrays-run.json"] = {"anchors": list(anchors), "slurm_job": "300",
                                                    "table": {"sha256": table_ref(cls)["sha256"]},
                                                    "attempts": {a: {"wave": 1} for a in anchors}}
            return cp.check(w.text())

    def test_the_first_job_of_each_periods_class(self):
        """review of #2638, D15: what the check does with the job: periods139's needs a table step for each dump of the
        committed table (the driver's own steps) before its anchor; periods139r has no anchor, so its is skipped"""
        table = json.loads((PKG_DIR / "tables" / "arrays-a-periods139.json").read_text())
        n, anchors = len(table["tables"]), [m["name"] for m in table["anchors"]["members"]]
        self.assertEqual((n, anchors), (4, ["5b_ALL_b-_j-"]))
        for k in (n - 1, n, n + 1):
            with self.subTest(table_steps=k):
                ok, lines, _ = self.first("periods139", k, anchors)
                self.assertEqual(ok, k == n, lines)
        ok, lines, _ = self.first("periods139r", 3, [])
        self.assertTrue(ok, lines)


if __name__ == "__main__":
    unittest.main()
