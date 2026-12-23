#!/usr/bin/env python3
"""Login gates for the roster-keyed 139 classes' verify rollout (DIR-RULING-CLASS-ADMISSION-TO-EAV139-1220; eav139,
2026-12-20; universes139, setA139 and its batches b2-b4, and periods139r added 2026-12-22).

`login_verify.sh`'s SUPPORTED list names laterals139, periods139, periods139r, seeds139, universes139, setA139 and setA139b2-b4, and their job tag
comes from run_arrays_a.job_names' `job_tag` (l39, p39, p39r, s39, u39, a39, a39b2-a39b4), not the first three letters, which would name no
job of theirs. setA139 and its batches have no fetched production records
yet: theirs are MADE here, to each class's member count. Each case runs the REAL text cut from the shipped login under bash (the harness of
test_scripts_ll5d.py) on the REAL records of each class's production PW, taken from its committed arrays-a fetch:
- the argument and PW-name block, through the job names it sets;
- the preflight check, on the fetched preflight/preflight.json (its bytes checked against the fetch's sha256);
- the sacct accounting check, on the fetch's own sacct rows for the PW's three jobs.
"""
from __future__ import annotations

import ast
import hashlib
import json
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_scripts_verify import PKG, Shell  # noqa: E402
from test_scripts_second_reader import cut, q  # noqa: E402
from test_scripts_ll5d import span  # noqa: E402

LOGIN = (PKG / "login_verify.sh").read_text()
ENS = PKG.parent
RUN = ENS / "arrays-a-run-20261211"
M = "f" * 40

#: each class's production PW and the committed arrays-a fetch that read it (the fetch's own host line names the PW)
REAL = {"laterals139": ("ensemble-arraysa-laterals139-20261218T142603Z", "fetch-20261218T152426Z"),
        "periods139": ("ensemble-arraysa-periods139-20261219T061733Z", "fetch-20261219T130251Z"),
        "seeds139": ("ensemble-arraysa-seeds139-20261219T223544Z", "fetch-20261220T020920Z"),
        "universes139": ("ensemble-arraysa-universes139-20261221T031354Z", "fetch-20261221T172333Z"),
        "setA139": ("ensemble-arraysa-setA139-20261222T091021Z", "setA139-fetch-20261222T104103Z")}
TAGS = {"laterals139": "l39", "periods139": "p39", "periods139r": "p39r", "seeds139": "s39", "universes139": "u39", "setA139": "a39",
        "setA139b2": "a39b2", "setA139b3": "a39b3", "setA139b4": "a39b4"}
#: set A's PW names, of the form its launcher gives, and each class's (members, tasks) at batch 1's real
#: 16 members per task (its plan_summary, fetch dccdd2e1); the stamps are made up
SIZES = {"setA139": (50, 4), "setA139b2": (640, 40), "setA139b3": (640, 40), "setA139b4": (670, 42)}
#: the periods' rerun: 30 members in 3 tasks of 10 (its submit form), MADE as set A's batches are
RERUN = {"periods139r": (30, 3)}
MADE = {c: f"ensemble-arraysa-{c}-20261223T000000Z" for c in {**SIZES, **RERUN}}


def classes() -> dict:
    """run_arrays_a.CLASSES, read from the source's literal (the module is not imported)."""
    src = (ENS / "arrays-a-20261210" / "run_arrays_a.py").read_text()
    (node,) = [n for n in ast.parse(src).body if isinstance(n, ast.Assign)
               and any(isinstance(t, ast.Name) and t.id == "CLASSES" for t in n.targets)]
    return ast.literal_eval(node.value)


def job_tags() -> dict:
    return {c: spec["job_tag"] for c, spec in classes().items() if "job_tag" in spec}


class Fetch:
    """One committed arrays-a fetch s.out: its PW, job ids, sacct rows and the preflight.json bytes."""

    def __init__(self, name: str):
        (raw,) = {p.read_bytes() for p in (RUN / name / "s.out", RUN / name / "s.out.txt") if p.is_file()}   # both: equal
        self.text = raw.decode()
        self.lines = self.text.split("\n")
        m = re.match(r"host=\S+ start=\S+ PW=/pscratch/sd/j/josephrb/(\S+)$", self.lines[0])
        assert m, self.lines[0]
        self.pw = m.group(1)
        self.ids = [re.fullmatch(rf"{k} job ([0-9]+)", self.lines[i]).group(1)
                    for i, k in ((1, "first"), (2, "main"), (3, "repeat"))]
        (h,) = [i for i, l in enumerate(self.lines) if l.startswith("== sacct ")]
        assert self.lines[h] == "== sacct " + ",".join(self.ids), self.lines[h]
        assert self.lines[h + 1].startswith("JobID|JobName|State|"), self.lines[h + 1]
        self.sacct = []                  # as the login's `sacct -n -P -X -o JobID,JobName,State` gives them
        for l in self.lines[h + 2:]:
            if not l or l.startswith("== "):
                break
            f = l.split("|")
            if "." not in f[0]:          # -X: allocations only, no steps
                self.sacct.append("|".join(f[:3]))

    def file_bytes(self, rel: str) -> bytes:
        (i,) = [k for k, l in enumerate(self.lines) if l.startswith(f"== FILE {rel} ")]
        m = re.fullmatch(rf"== FILE {re.escape(rel)} sha256=([0-9a-f]{{64}}) bytes=([0-9]+)", self.lines[i])
        want, n = m.group(1), int(m.group(2))
        body = "\n".join(self.lines[i + 1:]).encode()[:n]
        assert hashlib.sha256(body).hexdigest() == want, f"{rel}: the fetched bytes do not hash to the fetch's sha256"
        return body


class Made:
    """A class's records as its production PW will hold them (16 members per task, the periods' rerun 10), MADE, not
    fetched."""
    ids = ["70000001", "70000002", "70000003"]

    def __init__(self, cls: str = "setA139", pre_cls: str = ""):
        (n, k), tag = {**SIZES, **RERUN}[cls], TAGS[cls]
        self.pre = json.dumps({"class": pre_cls or cls, "pass": "preflight", "pass_all": True, "schema": "ensemble-arrays-a-run/1",
                               "plan_summary": {"n_tasks": k, "n_members": n, "members_per_task": 10 if cls in RERUN else 16}}).encode()
        self.sacct = [f"{self.ids[0]}|ensarra_first_{tag}|COMPLETED"] + [
            f"{j}_{t}|ensarra_{p}_{tag}|COMPLETED" for j, p in ((self.ids[1], "main"), (self.ids[2], "rep"))
            for t in range(k)]

    def file_bytes(self, rel: str) -> bytes:
        assert rel == "preflight/preflight.json", rel
        return self.pre


class TheTagsAreRunArraysAs(unittest.TestCase):
    def test_the_login_map_is_job_tag_for_each_class(self):
        tags = job_tags()
        for cls, tag in TAGS.items():
            with self.subTest(cls=cls):
                self.assertEqual(tags[cls], tag)
                self.assertIn(f"{cls}) TAG={tag} ;;", LOGIN)
                self.assertIn(f" {cls} ", LOGIN.split('SUPPORTED="', 1)[1].split('"', 1)[0])

    def test_the_fetches_are_each_classes_production_pw(self):
        for cls, (pw, fetch) in REAL.items():
            with self.subTest(cls=cls):
                self.assertEqual(Fetch(fetch).pw, pw)


class LoginArgs139(Shell):
    BLOCK = span(LOGIN, '{ [ "$MODE" = verify ] && [ "$#" -eq 4 ]; }', "  JFIRST=ensarra_first_$TAG") + "fi\n"

    def run_args(self, *args):
        script = ("set -- " + " ".join(q(a) for a in args) + "\nM=$1; MODE=$2; CLS=$3; PWN=${4:-}; MV=${5:-}; "
                  "MSHA=${6:-}; TN=${7:-}; TSHA=${8:-}\n" + self.BLOCK +
                  'echo "OK $MODE TAG=$TAG J=$JFIRST,$JMAIN,$JREP"\n')
        return self.bash(script)

    def test_each_139_class_is_supported_with_its_job_tag(self):
        self.assertEqual({**REAL, **MADE}.keys(), TAGS.keys())
        for cls, pw in {**{c: r[0] for c, r in REAL.items()}, **MADE}.items():
            tag = job_tags()[cls]
            with self.subTest(cls=cls):
                rc, so, se = self.run_args(M, "verify", cls, pw)
                self.assertEqual(rc, 0, so + se)
                self.assertEqual(so.strip(), f"OK verify TAG={tag} J=ensarra_first_{tag},ensarra_main_{tag},"
                                             f"ensarra_rep_{tag}")

    def test_the_old_classes_keep_their_three_letter_tags(self):
        for cls, tag in (("universes", "uni"), ("seeds", "see")):
            with self.subTest(cls=cls):
                rc, so, se = self.run_args(M, "verify", cls, f"ensemble-arraysa-{cls}-20261211T033148Z")
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f"TAG={tag} ", so)

    def test_unlisted_139_classes_still_stop(self):
        """cresp139's own hook certifies it; the DEF 135 classes outside the hook stop too."""
        for cls in ("cresp139", "cresp135", "setA", "setA139b1", "setA139b5", "setA139b", "laterals", "periods"):
            with self.subTest(cls=cls):
                rc, so, _ = self.run_args(M, "verify", cls, f"ensemble-arraysa-{cls}-20261219T061733Z")
                self.assertEqual(rc, 2, so)
                self.assertIn(f"STOP class {cls} has no class-manifest hook yet", so)

    def test_a_pw_of_another_class_stops(self):
        for cls, pw in (("seeds139", REAL["periods139"][0]), ("universes139", MADE["setA139"]),
                        ("setA139", REAL["universes139"][0]), ("setA139", MADE["setA139b2"]),
                        ("setA139b2", MADE["setA139"]), ("setA139b3", MADE["setA139b4"]), ("universes", REAL["universes139"][0]),
                        ("periods139", MADE["periods139r"]), ("periods139r", REAL["periods139"][0])):
            with self.subTest(cls=cls):
                rc, so, _ = self.run_args(M, "verify", cls, pw)
                self.assertEqual(rc, 2, so)
                self.assertIn(f"is not an ensemble-arraysa-{cls}-<UTC> PW", so)


class LoginOnRealRecords139(Shell):
    PRE = span(LOGIN, 'nt=$("$PYL" -I -B -c', "print(n)' ")
    SACCT = span(LOGIN, '"$PYL" -I -B -c \'import re, sys', '  "${ids[0]}" "${ids[1]}" "${ids[2]}"')

    def preflight(self, f: Fetch, cls: str):
        pf = self.t / "preflight.json"
        pf.write_bytes(f.file_bytes("preflight/preflight.json"))
        script = (f"PYL={q(sys.executable)}; PF={q(str(pf))}; MODE=verify; CLS={q(cls)}; PSHA=\n"
                  + self.PRE + 'echo "NT=$nt"\n')
        return self.bash(script)

    def sacct(self, f: Fetch, nt: str, tag: str, rows=None):
        script = (f"PYL={q(sys.executable)}; ids=({' '.join(f.ids)}); nt={nt}; JFIRST=ensarra_first_{tag}; "
                  f"JMAIN=ensarra_main_{tag}; JREP=ensarra_rep_{tag}\n"
                  f"st={q(chr(10).join(f.sacct if rows is None else rows))}\n" + self.SACCT)
        return self.bash(script)

    def test_each_class_passes_preflight_and_sacct_on_its_fetched_records(self):
        for cls, (_, fetch) in REAL.items():
            f, tag = Fetch(fetch), job_tags()[cls]
            with self.subTest(cls=cls):
                rc, so, se = self.preflight(f, cls)
                self.assertEqual(rc, 0, so + se)
                nt = re.fullmatch(r"NT=([0-9]+)", so.strip()).group(1)
                rc, so, se = self.sacct(f, nt, tag)
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f"PW jobs ended: first 1, main {nt} tasks, repeat {nt} tasks", so)

    def test_setA139_passes_on_its_made_records(self):
        spec = job_tags()
        rc, so, se = self.preflight(Made(), "setA139")
        self.assertEqual((rc, so.strip()), (0, "NT=4"), so + se)
        rc, so, se = self.sacct(Made(), "4", spec["setA139"])
        self.assertEqual(rc, 0, so + se)
        self.assertIn("PW jobs ended: first 1, main 4 tasks, repeat 4 tasks", so)
        rc, so, se = self.sacct(Made(), "4", "set")
        self.assertEqual(rc, 2, so)
        self.assertIn("the name is not ensarra_first_set", se)
        rc, so, _ = self.preflight(Made(pre_cls="setA"), "setA139")
        self.assertEqual(rc, 2, so)
        self.assertIn("is not a PASS of setA139", so)

    def test_the_made_batches_have_batch_1s_real_layout(self):
        """Batch 1's own fetched plan: 50 members, 16 per task, 4 tasks. The made records copy its members per task."""
        real = json.loads(Fetch(REAL["setA139"][1]).file_bytes("preflight/preflight.json"))["plan_summary"]
        self.assertEqual((real["n_members"], real["members_per_task"], real["n_tasks"]), (50, 16, 4))
        for cls, (n, k) in SIZES.items():
            with self.subTest(cls=cls):
                made = json.loads(Made(cls).file_bytes("preflight/preflight.json"))["plan_summary"]
                self.assertEqual(made["members_per_task"], real["members_per_task"])
                self.assertEqual((n, k), (made["n_members"], -(-n // real["members_per_task"])))

    def test_each_set_A_batch_passes_on_its_made_records(self):
        for cls, (n, k) in SIZES.items():
            f, tag = Made(cls), job_tags()[cls]
            with self.subTest(cls=cls):
                self.assertEqual(classes()[cls]["n_members"], n)
                rc, so, se = self.preflight(f, cls)
                self.assertEqual((rc, so.strip()), (0, f"NT={k}"), so + se)
                rc, so, se = self.sacct(f, str(k), tag)
                self.assertEqual(rc, 0, so + se)
                self.assertIn(f"PW jobs ended: first 1, main {k} tasks, repeat {k} tasks", so)
                for other in SIZES:
                    if other != cls:                    # a batch's jobs are no other batch's
                        rc, so, se = self.sacct(f, str(k), job_tags()[other])
                        self.assertEqual(rc, 2, so)
                        self.assertIn(f"the name is not ensarra_first_{job_tags()[other]}", se)

    def test_the_periods_rerun_passes_on_its_made_records_and_not_on_the_first_runs(self):
        [(n, k)], tag = RERUN.values(), job_tags()["periods139r"]
        self.assertEqual(classes()["periods139r"]["n_members"], n)
        rc, so, se = self.preflight(Made("periods139r"), "periods139r")
        self.assertEqual((rc, so.strip()), (0, f"NT={k}"), so + se)
        rc, so, se = self.sacct(Made("periods139r"), str(k), tag)
        self.assertEqual(rc, 0, so + se)
        self.assertIn(f"PW jobs ended: first 1, main {k} tasks, repeat {k} tasks", so)
        first = Fetch(REAL["periods139"][1])
        for f, cls, t in ((first, "periods139r", tag), (Made("periods139r"), "periods139", "p39")):
            with self.subTest(cls=cls):
                rc, so, _ = self.preflight(f, cls)
                self.assertEqual(rc, 2, so)
                self.assertIn(f"is not a PASS of {cls}", so)
                rc, so, se = self.sacct(f, "3", t)
                self.assertEqual(rc, 2, so)
                self.assertIn(f"the name is not ensarra_first_{t}", se)

    def test_the_three_letter_tag_would_have_stopped_every_class(self):
        """The trap the rollout closes: ${CLS:0:3} names none of these PWs' jobs."""
        for cls, (_, fetch) in REAL.items():
            f = Fetch(fetch)
            with self.subTest(cls=cls):
                rc, so, _ = self.preflight(f, cls)
                nt = so.strip()[3:]
                rc, so, se = self.sacct(f, nt, cls[:3])
                self.assertEqual(rc, 2, so)
                self.assertIn(f"the name is not ensarra_first_{cls[:3]}", se)

    def test_another_classes_preflight_stops(self):
        rc, so, _ = self.preflight(Fetch(REAL["seeds139"][1]), "periods139")
        self.assertEqual(rc, 2, so)
        self.assertIn("is not a PASS of periods139", so)

    def test_a_missing_or_unended_task_stops(self):
        f = Fetch(REAL["laterals139"][1])
        rc, so, _ = self.preflight(f, "laterals139")
        nt = so.strip()[3:]
        drop = [r for r in f.sacct if not r.startswith(f.ids[2] + "_0|")]
        unended = [r.replace("|COMPLETED", "|RUNNING") if r.startswith(f.ids[1] + "_0|") else r for r in f.sacct]
        for rows in (drop, unended):
            with self.subTest(n=len(rows)):
                rc, so, _ = self.sacct(f, nt, "l39", rows)
                self.assertEqual(rc, 2, so)



class TheVerifyJobsNames(Shell):
    """The login stops unless its own job name matches NAME_RE, and cancels by name only what matches it."""
    RE = next(l for l in LOGIN.split("\n") if l.startswith("NAME_RE="))

    def ok(self, name: str) -> bool:
        return self.bash(f"{self.RE}\n[[ {q(name)} =~ $NAME_RE ]]\n")[0] == 0

    def test_every_supported_class_has_an_admitted_job_name(self):
        for tag in [*TAGS.values(), "uni", "see", "sr", "f0", "l5r", "lat"]:
            with self.subTest(tag=tag):
                self.assertTrue(self.ok(f"ensvrfy_{tag}"))

    def test_any_other_name_is_refused(self):
        for name in ("ensvrfy_", "ensvrfy_a39b22", "ensvrfy_a39b2 ", "ensvrfy_A39", "ensvrfy_a,b", "ensarra_main_a39b2",
                     "xensvrfy_a39"):
            with self.subTest(name=name):
                self.assertFalse(self.ok(name))


if __name__ == "__main__":
    unittest.main()
