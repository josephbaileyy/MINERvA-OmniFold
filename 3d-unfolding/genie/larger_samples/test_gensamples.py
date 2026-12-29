#!/usr/bin/env python3
"""Tests of the main job with stand-ins for the generators, ROOT and the filling program, and of plan_pieces.py.   python3 -I -B test_gensamples.py"""
import hashlib
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import plan_pieces as pp  # noqa: E402

GEN = "code/3d-unfolding/genie"
BIG = "105"          # the stand-in for the generator with this seed really holds 100 MB
CARD = "code/docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh"
ARG = 'arg() { local k w=$1; shift; for ((k=1;k<=$#;k++)); do [ "${!k}" = "$w" ] && { k=$((k+1)); echo "${!k}"; return; }; done; }\n'
STAND = {
    "git": 'case "$*" in *rev-parse*) echo "${HEAD:-abc}" ;; esac',
    "squeue": 'echo "${ME:-gensamples 3:00:00}"',
    "gspl2root": '[ -n "${NOGRAPHS:-}" ] || echo graphs > "$(arg -o "$@")"; [ "$GENERATOR" = genie ]',
    "gevgen": 'echo "gevgen $*" >> "$T/calls"; [ "$GENERATOR" = genie ] || exit 7; s=$(arg --seed "$@"); f=$(arg -f "$@"); [ -f "${f%,*}" ] || exit 7; '
              '[ "$s" != "${BADSEED:-x}" ] || exit 9; [ "$s" != "${HANG:-x}" ] || sleep 60; [ "$s" != "$BIG" ] || head -c 100000000 /dev/zero | tail -c 100000000 > /dev/null; echo "$(arg -n "$@")" > "gntp.$s.ghep.root"; ls "$T"/shm/gensamples.*/events | wc -l >> "$T/together"; sleep 0.05',
    "gntpc": '[ -f "$2" ] || exit 8; case "${GST:-}" in none) ;; bad) cp "$2" flat.root; exit 5 ;; *) cp "$2" flat.root ;; esac',
    "root": '[ "$GENERATOR" = nuwro ] && cp nuwro.root flat.root',
    "python3": 'echo "python3 $*" >> "$T/calls"; [ "$GENERATOR" = fill ] || exit 7; case "$*" in\n'
               '*slice_flux.py*) mkdir "${@: -1}"; for s in 0_10 10_50 50_100 0.5_10; do echo x > "${@: -1}/slice_$s.root"; done; exit "${FLUXRC:-0}" ;;\n'
               '*"fill_sums.py --help") exit "${FILLRC:-0}" ;;\n'
               '*"fill_sums.py fill"*) [ -s "$(arg --pools "$@")/pool_b5.npy" ] || exit 7; [ "$(cat "$(arg --flat "$@")")" = "$(arg --asked "$@")" ] || exit 1; echo piece > "$(arg --out "$@")"; '
               '[ "$(arg --generator "$@").$(arg --piece "$@")" != "${BADFILL:-x}" ] || exit 1 ;;\n'
               '*"fill_sums.py merge"*) [ -s "$(arg --graphs "$@")" ] && [ -f "$(arg --flux "$@")" ] || exit 7; [ "$(arg --generator "$@")" != "${BADMERGE:-x}" ] || exit 1; '
               'n=0; for a in "$@"; do case "$a" in */pieces/*.npz) [ -s "$a" ] && n=$((n+1)) ;; esac; done; echo "$n of $(arg --planned "$@")" > "$(arg --out "$@")" ;;\n'
               '*) exit 7 ;; esac',
}
PLAN = [("nuwro", "0.5", "10", 5, 40), ("genie_cv", "0", "10", 4, 30), ("genie_mec", "0", "10", 4, 30), ("nuwro", "10", "50", 2, 40), ("genie_cv", "10", "50", 3, 20),
        ("genie_mec", "10", "50", 3, 20), ("nuwro", "50", "100", 1, 10), ("genie_cv", "50", "100", 1, 10), ("genie_mec", "50", "100", 1, 10)]


class Job(unittest.TestCase):
    def go(self, plan=PLAN, lanes=6, last=9000, change=None, **env):
        d = Path(tempfile.mkdtemp())
        self.addCleanup(subprocess.run, ["rm", "-r", str(d)])
        for x in ("bin", GEN + "/larger_samples", os.path.dirname(CARD), "p/g", "p/pool", "genie/config", "nh/bin", "shm", "out"):
            (d / x).mkdir(parents=True)
        for n, b in STAND.items():
            (d / "bin" / n).write_text(f"#!/bin/bash\n{ARG}{b}\n")
            (d / "bin" / n).chmod(0o755)
        (d / "nh/bin/nuwro").write_text('#!/bin/bash\n[ "$GENERATOR" = nuwro ] && [ -f "$(sed -n "s/^beam_inputroot = //p" params.txt)" ] || exit 7\n'
                                        'echo "nuwro $(tr "\\n" " " < params.txt)" >> "$T/calls"; sed -n "s/^number_of_events = //p" params.txt > nuwro.root\n')
        (d / "nh/bin/nuwro").chmod(0o755)
        inputs = [d / "p/g/gxspl_CH.xml.gz"] + [d / f"p/pool/pool_b{i}.npy" for i in range(6)]
        for f in inputs:
            f.write_text(f.name)
            os.utime(f, (1e9, 1.1e9))
        LS = d / GEN / "larger_samples"
        (LS / "inputs.sha256").write_text("".join(f"{hashlib.sha256(f.name.encode()).hexdigest()}  {'g' if f.suffix == '.gz' else 'pools'}/{f.name}\n" for f in inputs))
        seed, lines = 100, ["# a comment"]
        for *x, k, n in plan:
            lines.append("\t".join(map(str, (*x, k, n, seed))))
            seed += k
        (LS / "plan.tsv").write_text("\n".join(lines) + "\n")
        (d / GEN / "setup_genie.sh").write_text('export GENERATOR=genie GENIE=$T/genie GENIE_SPLINES=$(dirname "${BASH_SOURCE[0]}")/gxspl_CH.xml.gz ONLY_GENIE=1; [ -s "$GENIE_SPLINES" ] && [ -L "$GENIE_COMPAT/libssl.so.10" ]\n')
        (d / GEN / "setup_nuwro.sh").write_text('export GENERATOR=nuwro NUWRO_HOME=$T/nh; [ -z "${ONLY_GENIE:-}" ] && { [ -n "${NOXX:-}" ] || : > "$GENIE_COMPAT/libxxhash.so.0"; }\n')
        (d / "code/setup_salloc_env.sh").write_text('export GENERATOR=fill PYTHONPATH=/no\n')
        (d / GEN / "nuwro_to_flat_5d.C").write_text("")
        flux = d / "code/docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json"
        flux.parent.mkdir(parents=True)
        flux.write_text("{}")
        (d / CARD).write_text('write_card() { echo "random_seed = $1" > params.txt; echo "number_of_events = $2" >> params.txt; echo "beam_inputroot = $3" >> params.txt; }\n')
        libs = [d / "old" / x for x in ("usr/lib64/libpcreposix.so.0", "usr/lib64/libpcreposix.so.0.0.0", "lib64/libpcre.so.0", "lib64/libpcre.so.0.0.1", "usr/lib64/libssl.so.10", "usr/lib64/libcrypto.so.10")]
        for x in libs:
            x.parent.mkdir(parents=True, exist_ok=True)
            x.write_text("")
        src = (HERE / "sbatch_gensamples.sh").read_text()
        for a, b in ((r"\nSPLINES=\S+", f"\nSPLINES={inputs[0]}"), (r"\nPOOLS=\S+", f"\nPOOLS={d}/p/pool"), (r"\nSHM=\S+", f"\nSHM={d}/shm"), (r"\nLANES=\d+", f"\nLANES={lanes}"),
                     (r"LAST=\d+", f"LAST={last}"), (r"\nOLD_LIBS=\S+", f"\nOLD_LIBS={d}/old")):
            src, n = re.subn(a, b, src)
            self.assertEqual(n, 1, a)
        if change:
            change(d, LS)
        r = subprocess.run(["bash", "-c", src, "job", str(d / "code"), "abc", str(d / "out")], capture_output=True, text=True, timeout=100,
                           env={"PATH": f"{d}/bin:/usr/bin:/bin", "HOME": str(d), "T": str(d), "BIG": BIG, "SLURM_JOB_ID": "5", **env})
        self.assertEqual(list((d / "shm").iterdir()), [], "the node's memory isn't empty")
        return d, r

    def table(self, d):
        rows = [x.split("\t") for x in (d / "out/log/table.tsv").read_text().splitlines()]
        return {r[0]: r[1:] for r in rows[1:]}

    def test_a_good_run(self):
        d, r = self.go()
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        t = self.table(d)
        self.assertEqual(len(t), 24)
        self.assertEqual({x[2] for x in t.values()}, {"0"})
        self.assertEqual(sorted(int(x[0]) for x in t.values()), list(range(100, 124)))
        # The kernel can report 0 KiB for a process as small as these stand-ins (login node, 28 December 2026). So each one needs a whole number, and the
        # process with 100 MB (97,656 KiB) shows that memory is measured, and in KiB.
        self.assertEqual([x for x in t.values() if not re.fullmatch(r"\d+", x[4])], [])
        big, = [int(x[4]) for x in t.values() if x[0] == BIG]
        self.assertTrue(80000 <= big <= 200000, big)
        for g, lo, hi, k, n in PLAN:
            self.assertEqual((d / f"out/{g}.{lo}-{hi}.npz").read_text(), f"{k} of {k}\n")
            self.assertEqual({t[f"{g}.{lo}-{hi}.{i}"][1] for i in range(k)}, {str(n)})
        self.assertEqual(len((d / "out/log/slices.sha256").read_text().splitlines()), 10)
        self.assertTrue((d / "out/log/DONE").exists())
        calls = (d / "calls").read_text().splitlines()
        gev = [c for c in calls if c.startswith("gevgen")]
        self.assertEqual(len(gev), 16)
        self.assertEqual(sum("--event-generator-list Default+CCMEC" in c for c in gev), 8)
        self.assertTrue(all(re.search(r"--seed (\d+) -r \1 ", c) for c in gev))
        self.assertTrue(all(re.search(r"-e ([\d.]+),(\d+) .*slice_\1_\2\.root,flux_numu", c) for c in gev))
        nu = [c for c in calls if c.startswith("nuwro")]
        self.assertEqual(sum("slice_0.5_10.root" in c for c in nu), 5)
        self.assertEqual({c.split("--seed ")[1].split()[0] for c in calls if " fill " in c}, {"20270105"})
        self.assertLessEqual(max(map(int, (d / "together").read_text().split())), 6)
        for f in [d / "p/g/gxspl_CH.xml.gz", *(d / "p/pool").iterdir()]:
            self.assertEqual(f.stat().st_atime, 1e9, "the access time of an input changed")

    def test_the_options_are_those_of_fill_sums(self):
        d, _ = self.go()
        for mode in ("fill", "merge"):
            used = {o for c in (d / "calls").read_text().splitlines() if f" {mode} " in c for o in re.findall(r" (--[a-z]+)", c)}
            text = (HERE / "fill_sums.py").read_text()
            both = set(re.findall(r'        p\.add_argument\("(--\w+)"', text.split('if mode == "fill"')[0]))
            own = text.split('if mode == "fill"')[1].split("        else:\n")[0 if mode == "fill" else 1]
            self.assertEqual(used, both | set(re.findall(r'add_argument\("(--\w+)"', own)), mode)

    def test_failed_processes_are_left_out_and_named(self):
        for env, name, rc in (({"BADSEED": "106"}, "genie_cv.0-10.1", "3"), ({"BADFILL": "nuwro.4"}, "nuwro.0.5-10.4", "6")):
            d, r = self.go(**env)
            self.assertEqual(r.returncode, 0, r.stdout)      # whether too many are missing is merge's decision
            self.assertEqual([k for k, v in self.table(d).items() if v[2] != "0"], [name])
            self.assertEqual(self.table(d)[name][2], rc)
            self.assertEqual([x.name for x in (d / "out/log/failed").iterdir()], [name + ".txt"])
            s, k = name.rsplit(".", 1)[0], {"3": 4, "6": 5}[rc]
            self.assertEqual((d / f"out/{s}.npz").read_text(), f"{k - 1} of {k}\n")
            self.assertEqual(sum(f"--seed {env.get('BADSEED')} " in c for c in (d / "calls").read_text().splitlines()), int(rc == "3"), "started again")

    def test_a_bad_conversion_counts_as_failed(self):
        for how in ("none", "bad"):
            d, r = self.go(GST=how)
            self.assertEqual({v[2] for k, v in self.table(d).items() if k.startswith("genie")}, {"4"})
            self.assertEqual({v[2] for k, v in self.table(d).items() if k.startswith("nuwro")}, {"0"})

    def test_the_time_limit(self):
        d, r = self.go(last=4, HANG="106")
        t = self.table(d)
        self.assertEqual(t["genie_cv.0-10.1"][2], "3")
        self.assertEqual(len(t), 24)
        d, r = self.go(last=0)
        self.assertEqual({x[2] for x in self.table(d).values()}, {"5"})
        self.assertNotIn("gevgen", (d / "calls").read_text())

    def test_stops(self):
        def drop(d, ls):
            t = (ls / "inputs.sha256").read_text().splitlines()
            (ls / "inputs.sha256").write_text("\n".join(t[1:]) + "\n")
        for kw, word in (({"HEAD": "x"}, "clone"), ({"ME": "gensamples 2:00:00"}, "limit"), ({"FLUXRC": "1"}, "flux"), ({"FILLRC": "1"}, "filling"), ({"NOXX": "1"}, "NuWro's set-up"), ({"change": drop}, "seven"), ({"plan": PLAN[:8]}, "not 9"),
                         ({"change": lambda d, ls: (d / "p/pool/pool_b3.npy").write_text("y")}, "listed"), ({"change": lambda d, ls: (d / "p/pool/pool_b3.npy").unlink()}, "input"),
                         ({"change": lambda d, ls: (d / "old/usr/lib64/libssl.so.10").unlink()}, "libssl"), ({"change": lambda d, ls: (d / "out/log").mkdir()}, "never continued"),
                         ({"NOGRAPHS": "1"}, "see graphs.log"), ({"BADMERGE": "nuwro"}, "nuwro.0.5-10 nuwro.10-50 nuwro.50-100")):
            d, r = self.go(**kw)
            self.assertEqual(r.returncode, 2, kw)
            self.assertIn("STOP", r.stdout)
            self.assertIn(word, r.stdout)
            self.assertFalse((d / "out/log/DONE").exists())
            if word in ("clone", "limit", "flux", "filling", "seven", "not 9", "listed", "input", "libssl", "NuWro's set-up"):
                self.assertNotIn("gevgen", (d / "calls").read_text() if (d / "calls").exists() else "")


class Plan(unittest.TestCase):
    def rows(self, per=0.004, start=100, peak=600_000, size=9000, **change):
        out = []
        for s, base in (("genie_cv", 10000), ("genie_mec", 10000), ("nuwro", 5000)):
            for sl in ("0.5-10" if s == "nuwro" else "0-10", "10-50"):
                for lane in range(4):
                    n = base * (1 + lane % 2)
                    for step, share in (("generate", 0.75), ("convert", 0.25)):
                        out.append({"sample": s, "slice_GeV": sl, "lane": str(lane), "step": step, "rc": "0", "seconds": str(share * (start + per * n)), "peak_KiB": str(peak),
                                    "bytes": str(size * n // 2), "events_asked": str(n), "events_made": str(n)})
        out[5].update(change)
        return out

    def test_the_numbers(self):
        m = pp.measured(self.rows())
        start, per, peak, files = m["genie_cv", "0-10"]
        self.assertAlmostEqual(start, 100, 6)
        self.assertAlmostEqual(per, 0.004, 9)
        self.assertEqual(peak, 600_000)
        self.assertAlmostEqual(files, 9000 / 1024, 2)
        rows = pp.plan(m)
        self.assertEqual(len(rows), 9)
        for s in pp.SAMPLES:
            self.assertEqual(sorted(r[3] * r[4] for r in rows if r[0] == s), sorted(pp.EVENTS))
        seeds = [r[5] + k for r in rows for k in range(r[3])]
        self.assertEqual(seeds, list(range(7200000, 7200000 + len(seeds))))
        self.assertEqual([r[6] for r in rows], sorted((r[6] for r in rows), reverse=True))
        for r in rows:
            per_event = 0.004 * (2 if r[1] == "50" else 1) + 2.5e-5
            self.assertAlmostEqual(r[6], 130 + r[4] * per_event, 3)
            self.assertLessEqual(r[6], 1500)
        self.assertAlmostEqual(pp.hours(rows), sum(r[3] * r[6] for r in rows) / 120 / 3600 + rows[0][6] / 3600 + 0.25, 9)

    def test_a_conversion_that_got_faster_counts_in_full(self):
        """As in the real table: NuWro's 5,000 events took 26 s to convert, 10,000 took 22 s."""
        rows = self.rows()
        for r in rows:
            if r["sample"] == "nuwro" and r["step"] == "convert":
                r["seconds"] = "26" if r["events_asked"] == "5000" else "22"
        start, per, _, _ = pp.measured(rows)["nuwro", "10-50"]
        self.assertAlmostEqual(per, 0.75 * 0.004 + 22 / 10000, 9)
        self.assertAlmostEqual(start, 75 + 26, 6)
        for r in rows:
            if r["sample"] == "nuwro" and r["step"] == "generate":
                r["seconds"] = "30"
        with self.assertRaises(SystemExit):
            pp.measured(rows)

    def test_growing_memory_counts_for_each_event(self):
        rows = self.rows()
        for r in rows:
            r["peak_KiB"] = str(600_000 + int(r["events_asked"]) * (3 if r["step"] == "generate" else 1))
        _, _, peak, more = pp.measured(rows)["genie_cv", "0-10"]
        self.assertEqual(peak, 660_000)
        self.assertAlmostEqual(more, 9000 / 1024 + 3, 2)

    def test_a_missing_step_stops(self):
        with self.assertRaises(SystemExit):
            pp.measured([r for r in self.rows() if r["step"] == "generate"])
        with self.assertRaises(SystemExit):
            pp.measured([r for r in self.rows() if r["lane"] in "02"])

    def test_the_memory_limits_the_size(self):
        rows = pp.plan(pp.measured(self.rows(size=200_000)))
        for r in rows:
            k = 2 if r[1] == "50" else 1
            self.assertLessEqual(600_000 * k + r[4] * k * 200_000 / 1024, 400 * 1024 ** 2 / 120)

    def test_the_first_slice_shrinks_to_the_price(self):
        def run(rows):
            with tempfile.NamedTemporaryFile("w", suffix=".tsv") as f:
                f.write("\t".join(rows[0]) + "\n" + "".join("\t".join(r.values()) + "\n" for r in rows))
                f.flush()
                o, e = io.StringIO(), io.StringIO()
                with redirect_stdout(o), redirect_stderr(e):
                    pp.main([f.name])
            return [x.split("\t") for x in o.getvalue().splitlines()[1:]], e.getvalue()
        rows, text = run(self.rows())
        self.assertEqual({int(r[3]) * int(r[4]) for r in rows if r[1] in ("0", "0.5")}, {20_000_000})
        rows, text = run(self.rows(per=0.12))
        firsts = {int(r[3]) * int(r[4]) for r in rows if r[1] in ("0", "0.5")}
        self.assertEqual(len(firsts), 1)
        self.assertLess(firsts.pop(), 20_000_000)
        self.assertEqual({int(r[3]) * int(r[4]) for r in rows if r[1] == "10"}, {10_000_000})
        self.assertTrue(14 < float(re.search(r"([\d.]+) node-hours", text)[1]) <= 15, text)
        with self.assertRaises(SystemExit):
            run(self.rows(per=0.5))

    def test_a_bad_table_stops(self):
        for change in ({"rc": "1"}, {"events_made": "7"}, {"events_made": "none"}, {"bytes": "none"}, {"peak_KiB": "0"}, {"peak_KiB": "none"}):
            with self.assertRaises(SystemExit, msg=change):
                pp.measured(self.rows(**change))
        with self.assertRaises(SystemExit):
            pp.measured(self.rows(per=-0.001))


if __name__ == "__main__":
    unittest.main()
