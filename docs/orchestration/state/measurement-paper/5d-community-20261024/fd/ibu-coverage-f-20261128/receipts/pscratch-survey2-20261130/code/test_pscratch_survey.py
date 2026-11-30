"""Tests of pscratch survey version 2 (the wrapper under /bin/bash against a fake login node).

The fake ssh rewrites /pscratch/sd/j/josephrb into a temp tree, in the remote command AND in the walker read from
stdin (the wrapper has already checked the walker's sha256 locally), and runs the walker under a Python audit hook
that records every os.scandir and every open beneath the tree; the test fails on any open, and on any listing
beneath an excluded directory.
usage: python3 -I -B test_pscratch_survey.py
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
GIB = 1 << 30

FAKE_SSH = r"""#!/bin/bash
set -o pipefail
cmd=${@: -1}
printf '%s\n' "$cmd" > "$FAKE/cmd.txt"
[ -n "${FAKE_FAIL:-}" ] && exit 255
p="/pscratch/sd/j/josephrb"; r="$FAKE/area"
cmd=${cmd//"$p"/$r}
args=${cmd#*python3 -I -B - }
sed "s#$p#$r#g" | eval python3 -I -B "$FAKE/hook.py" $args | { if [ -n "${FAKE_TRUNC:-}" ]; then head -3; else cat; fi; }
"""
HOOK = r"""import json, os, sys
area = os.environ["FAKE"] + "/area"
seen = {"scandir": [], "open": []}
def hook(ev, args):
    if ev == "os.scandir" and args and str(args[0]).startswith(area):
        seen["scandir"].append(str(args[0]))
    if ev == "open" and args and isinstance(args[0], str) and args[0].startswith(area):
        seen["open"].append(args[0])
sys.addaudithook(hook)
src = sys.stdin.read()
sys.argv = ["-"] + sys.argv[1:]
rc = 0
try:
    exec(compile(src, "survey", "exec"), {"__name__": "__main__"})
except SystemExit as e:
    rc = e.code if isinstance(e.code, int) else (print(e.code) or 1)
json.dump(seen, open(os.environ["FAKE"] + "/audit.json", "w"))
sys.exit(rc)
"""
FAKE_KEYGEN = "#!/bin/bash\necho '        Valid: from 2026-01-01T00:00:00 to 2099-01-01T00:00:00'\n"


class Survey(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.root = Path(os.path.realpath(self.td.name))
        self.fake = self.root / "fake"
        (self.fake / "bin").mkdir(parents=True)
        (self.fake / "bin" / "ssh").write_text(FAKE_SSH)
        (self.fake / "bin" / "ssh-keygen").write_text(FAKE_KEYGEN)
        for n in ("ssh", "ssh-keygen"):
            (self.fake / "bin" / n).chmod(0o755)
        (self.fake / "hook.py").write_text(HOOK)
        a = self.fake / "area" / "MINERvA-OmniFold"
        self.nd, self.td2 = a / "nd-unfolding", a / "2d-unfolding"
        files = {
            self.nd / "big" / "deep1" / "deep2" / "deep3" / "deep4" / "huge.bin": 3 * GIB,     # sparse
            self.nd / "big" / "deep1" / "deep2" / "deep3" / "deep4" / "small.txt": 10,
            self.nd / "big" / "side.txt": 5,
            self.nd / "small" / "a" / "b" / "c" / "d" / "e.txt": 7,
            self.nd / "bank_sweep_5d_bkgaware" / "x" / "secret.npz": 2 * GIB,
            self.nd / "of_inputs_5d.npz": 100,
            self.td2 / "baseline_flux" / "flux.root": GIB,
            self.td2 / "runEventLoopOmniFold_MEFHC_universes_full.root": 50,
            self.td2 / "minerva_paper_anc" / "cov_ptpl_minerva_inclusive_6GeV.root": 20,
            self.td2 / "re2" / "out.root": 30,
        }
        for p, n in files.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            with open(p, "wb") as f:
                f.truncate(n)
        os.symlink(self.td2 / "baseline_flux", self.nd / "link-to-flux")      # never followed
        self.out = self.root / "out"

    def tearDown(self):
        self.td.cleanup()

    def run_s(self, *args, script=HERE / "pscratch_survey.sh", env_extra=None):
        env = dict(os.environ, FAKE=str(self.fake), PATH="%s:%s" % (self.fake / "bin", os.environ["PATH"]),
                   **(env_extra or {}))
        r = subprocess.run(["/bin/bash", str(script), *args], env=env, capture_output=True)
        return r.returncode, (r.stdout + r.stderr).decode()

    def ok_run(self):
        rc, out = self.run_s(str(self.out), "4", "1", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding",
                             "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding")
        self.assertEqual(rc, 0, out)
        rows = [ln.split("\t") for ln in (self.out / "raw.tsv").read_text().splitlines()]
        return rows, json.loads((self.fake / "audit.json").read_text())

    def test_rows_depth_expansion_and_totals(self):
        rows, audit = self.ok_run()
        area = str(self.fake / "area")
        got = {r[6].replace(area, ""): (int(r[1]), int(r[2]), int(r[3])) for r in rows if r[0] == "ROW"}
        nd = "/MINERvA-OmniFold/nd-unfolding"
        self.assertEqual(got[nd][0], 0)
        # the excluded subtree (2 GiB) is in no total; the symlink counts as one entry at its own size
        link = os.lstat(self.nd / "link-to-flux").st_size
        self.assertEqual(got[nd][1], 3 * GIB + 10 + 5 + 7 + 100 + link)
        self.assertIn(nd + "/small/a/b/c", got)                  # depth 4
        self.assertNotIn(nd + "/small/a/b/c/d", got)             # depth 5, small parent: not printed
        self.assertIn(nd + "/big/deep1/deep2/deep3/deep4", got)  # depth 5, printed: its parent exceeds 1 GiB
        self.assertEqual(got[nd + "/big/deep1/deep2/deep3/deep4"], (5, 3 * GIB + 10, 2))
        self.assertNotIn(nd + "/bank_sweep_5d_bkgaware", got)
        self.assertEqual(got["/MINERvA-OmniFold/2d-unfolding"][1], 50 + 20 + 30)

    def test_exclusion_list_first_and_excl_rows(self):
        rows, audit = self.ok_run()
        kinds = [r[0] for r in rows]
        self.assertEqual(kinds[:5], ["EXCLUDE", "EXCLUDE", "PROTECTED", "PROTECTED", "PROTECTED"])
        excl = [(r[1], r[2].rsplit("/", 1)[1], r[3]) for r in rows if r[0] == "EXCL"]
        self.assertEqual(sorted(excl), [("1", "bank_sweep_5d_bkgaware", "dir"), ("1", "baseline_flux", "dir")])
        st = (self.out / "sorted.txt").read_text().splitlines()
        area = str(self.fake / "area")                     # the fake rewrote the area in the walker it ran
        self.assertEqual(st[0], "EXCLUDE\t%s/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware\tno-descent" % area)
        self.assertEqual([ln.split("\t")[0] for ln in st[:7]], ["EXCLUDE"] * 2 + ["PROTECTED"] * 3 + ["EXCL"] * 2)

    def test_no_listing_beneath_an_excluded_directory_and_no_open(self):
        rows, audit = self.ok_run()
        self.assertTrue(audit["scandir"])
        for p in audit["scandir"]:
            self.assertNotIn("bank_sweep_5d_bkgaware", p)
            self.assertNotIn("baseline_flux", p)
        self.assertEqual(audit["open"], [])

    def test_exact_remote_command(self):
        self.ok_run()
        self.assertEqual((self.fake / "cmd.txt").read_text().strip(),
                         "env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 3 /usr/bin/python3 -I -B - --depth 4 "
                         "--expand-gib 1 /pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding "
                         "/pscratch/sd/j/josephrb/MINERvA-OmniFold/2d-unfolding")

    def test_wrapper_argument_refusals(self):
        nd = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding"
        for args in (("o",), ("o", "4", "1"), ("o", "x", "1", nd), ("o", "13", "1", nd), ("o", "4", "0", nd),
                     ("o", "4", "1", "/global/cfs/cdirs/m3246"), ("o", "4", "1", nd + "/../x"),
                     ("o", "4", "1", nd + "/a b"), ("o", "4", "1", nd + ";id"), ("o", "4", "1", "relative")):
            rc, out = self.run_s(*args)
            self.assertEqual(rc, 2, (args, out))
            self.assertFalse((self.fake / "cmd.txt").exists(), args)

    def test_root_under_an_excluded_directory_refuses_remotely(self):
        rc, out = self.run_s(str(self.out), "4", "1",
                             "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding/bank_sweep_5d_bkgaware/x")
        self.assertEqual(rc, 6, out)
        self.assertEqual(json.loads((self.fake / "audit.json").read_text())["scandir"], [])

    def test_walker_argument_refusals(self):
        sys.path.insert(0, str(HERE))
        src = (HERE / "pscratch_survey.py").read_text()
        g = {"__name__": "x"}
        exec(compile(src, "survey", "exec"), g)
        for argv in (["--depth", "4", "/pscratch/sd/j/josephrb"], ["--depth", "4", "--expand-gib", "1"],
                     ["--depth", "-1", "--expand-gib", "1", "/pscratch/sd/j/josephrb"],
                     ["--depth", "4", "--expand-gib", "1", "/pscratch/sd/j/josephrbX"],
                     ["--depth", "4", "--expand-gib", "1", "/pscratch/sd/j/josephrb/a/../b"],
                     ["--depth", "4", "--expand-gib", "1", "/pscratch/sd/j/josephrb/a", "/pscratch/sd/j/josephrb/a"],
                     ["--depth", "4", "--expand-gib", "1", "--x", "/pscratch/sd/j/josephrb"]):
            with self.assertRaises(SystemExit, msg=argv):
                g["parse"](argv)

    def test_tampered_walker_refuses(self):
        d = self.root / "copy"
        d.mkdir()
        shutil.copy2(HERE / "pscratch_survey.sh", d)
        (d / "pscratch_survey.py").write_text((HERE / "pscratch_survey.py").read_text() + "#\n")
        rc, out = self.run_s(str(self.out), "4", "1", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding",
                             script=d / "pscratch_survey.sh")
        self.assertEqual(rc, 3, out)

    def test_truncated_output_refuses(self):
        rc, out = self.run_s(str(self.out), "4", "1", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding",
                             env_extra={"FAKE_TRUNC": "1"})
        self.assertEqual(rc, 7, out)

    def test_connect_failure_and_existing_out(self):
        rc, out = self.run_s(str(self.out), "4", "1", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding",
                             env_extra={"FAKE_FAIL": "1"})
        self.assertEqual(rc, 6, out)
        rc, out = self.run_s(str(self.out), "4", "1", "/pscratch/sd/j/josephrb/MINERvA-OmniFold/nd-unfolding")
        self.assertEqual(rc, 3, out)


if __name__ == "__main__":
    unittest.main()
