"""Tests of hp_inputs.py and sbatch_hp.sh on made-up files, with stand-ins for Slurm, conda, ROOT and the counting programs."""
import contextlib
import hashlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import hp_inputs as I

HERE, GIT = Path(__file__).resolve().parent, shutil.which("git")
sha = lambda b: hashlib.sha256(b).hexdigest()  # noqa: E731
NAMES = ("sim", "genie_cv", "genie_mec", "nuwro", "gibuu")

COUNT = '''import os, sys
from pathlib import Path
a = dict(zip(sys.argv[1::2], sys.argv[2::2]))
name = a.get("--generator", "sim")
files = [a["--event"], a["--particles"]] if name == "sim" else [x.split("  ")[1] for f in ("--files", "--flat") if f in a for x in open(a[f]).read().splitlines()]
assert all(f.startswith(os.environ["SHM_"]) and Path(f).stat().st_size for f in files)
if name in os.environ.get("BAD", "").split():
    sys.exit("refusing: made up")
Path(a["--out"]).write_text("%s %d\\n" % (name, len(files)))
print("written; control passes")
'''
ROOT = '''#!/bin/bash
case "${ROOT_:-}" in term) kill -TERM 0 ;; silent) exit 0 ;; fails) exit 1 ;; lib) echo "cannot open shared object file" ;; esac
a=${!#}; a=${a#*(\\"}; in=${a%%\\"*}; out=${a#*\\",\\"}; out=${out%%\\"*}
cat "$in" > "$out"; [ "${ROOT_:-}" != half ] || exit 0; echo "nuwro_particles: wrote $out with 9 events"
'''


class Inputs(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name).resolve()

    def made(self):
        """The real table's places, with made-up files."""
        rows = []
        for i, (place, _, _) in enumerate(I.table(HERE / "inputs.tsv")):
            f = self.d / "from" / place.replace("/", "-")
            f.parent.mkdir(exist_ok=True)
            f.write_bytes(b"%d\n" % i)
            rows.append([place, sha(f.read_bytes()), str(f)])
        return rows

    def table(self, rows, head="place\tsha256\tpath"):
        (self.d / "t.tsv").write_text("\n".join([head, *map("\t".join, rows)]) + "\n")
        return self.d / "t.tsv"

    def run_(self, rows, to="to", **k):
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            return I.main(["--table", str(self.table(rows, **k)), "--to", str(self.d / to)]), said.getvalue()

    def test_the_real_table(self):
        rows = I.table(HERE / "inputs.tsv")
        self.assertEqual(len(rows), 102)
        self.assertEqual(len({r[1] for r in rows}), 102)
        of = lambda s: [r[0] for r in rows if r[0].startswith(s)]  # noqa: E731
        self.assertEqual([len(of(s)) for s in ("sim/", "genie/", "nuwro_raw/", "nuwro_flat/", "gibuu/")], [2, 4, 8, 8, 80])
        self.assertEqual(of("nuwro_flat/"), [f"nuwro_flat/nuwro_flat5d_p{i}.root" for i in range(1, 9)])
        self.assertEqual(of("nuwro_raw/"), [f"nuwro_raw/nuwro_p{i}.root" for i in range(1, 9)])
        import hp_sim as S
        self.assertEqual([r[1] for r in rows[:2]], [S.EVENT_SHA256, S.PARTICLE_SHA256])

    def test_copies_and_lists(self):
        rows = self.made()
        for _, _, f in rows:
            os.utime(f, (1, 1))
        rc, said = self.run_(rows)
        self.assertEqual((rc, said), (0, "copied: 102 files, 0.0 GB, every sha256 as in the table\n"))
        for place, s, f in rows:
            self.assertEqual(os.stat(f).st_atime, 1)
            self.assertEqual(sha((self.d / "to" / place).read_bytes()), s)
        for name, n in (("genie_cv", 1), ("genie_mec", 1), ("nuwro_flat", 8), ("gibuu", 80)):
            want = [f"{s}  {self.d / 'to' / p}" for p, s, _ in rows if p.startswith(I.LISTS[name])]
            self.assertEqual((self.d / f"to/{name}.list").read_text().splitlines(), want)
            self.assertEqual(len(want), n)

    def test_a_look_reads_and_writes_nothing(self):
        rows = self.made()
        for _, _, f in rows:
            os.utime(f, (1, 1))
        def look():
            said = io.StringIO()
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                return I.main(["--table", str(self.table(rows)), "--look"]), said.getvalue()
        self.assertEqual(look(), (0, "there: 102 files, 0.0 GB; none was read\n"))
        self.assertEqual({os.stat(f).st_atime for _, _, f in rows}, {1.0})
        self.assertEqual({p.name for p in self.d.iterdir()}, {"from", "t.tsv"})
        os.unlink(rows[50][2])
        self.assertEqual(look(), (2, f"refusing: Refused: {rows[50][0]}: no file\n"))

    def test_refusals(self):
        good = self.made()
        self.assertEqual(self.run_(good, to="x0")[0], 0)
        self.assertEqual(self.run_(good, to="x0")[0], 2)
        def bad(row, col, value):
            return [[value if (i, j) == (row, col) else x for j, x in enumerate(r)] for i, r in enumerate(good)]
        cases = [bad(5, 1, "0" * 64), bad(5, 2, str(self.d / "none")), bad(5, 0, "../out"), bad(5, 0, "/out"), bad(5, 0, good[6][0]),
                 bad(5, 1, "xyz"), bad(5, 2, "relative"), [r for r in good if not r[0].startswith("gibuu")], []]
        for i, rows in enumerate(cases, 1):
            self.assertEqual(self.run_(rows, to=f"x{i}")[0], 2, i)
            self.assertFalse(list(self.d.glob(f"x{i}/gibuu.list")), i)
        self.assertEqual(self.run_(good, to="y", head="sha256\tplace\tpath")[0], 2)
        self.assertFalse((self.d / "out").exists())


class Job(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        t = tempfile.TemporaryDirectory()
        cls.addClassCleanup(t.cleanup)
        cls.base = b = Path(t.name).resolve()
        hp = b / "deploy/nd-unfolding/hidden_property"
        hp.mkdir(parents=True)
        (b / "deploy/3d-unfolding/genie").mkdir(parents=True)
        (b / "deploy/3d-unfolding/genie/setup_nuwro.sh").write_text('[ -z "${SETUP_BAD:-}" ] || return 1\nls "$GENIE_COMPAT" | tr "\\n" " "\n')
        rows = ["place\tsha256\tpath"]
        for i, (place, _, _) in enumerate(I.table(HERE / "inputs.tsv")):
            f = b / "from" / place
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b"%d\n" % i)
            rows.append(f"{place}\t{sha(f.read_bytes())}\t{f}")
        (hp / "inputs.tsv").write_text("\n".join(rows) + "\n")
        for n in ("hp_sim.py", "hp_gen.py"):
            (hp / n).write_text(COUNT)
        (hp / "hp_inputs.py").write_text(f"import sys\nsys.path.insert(0, {str(HERE)!r})\nimport hp_inputs as I\n"
                                         f"sys.exit(I.main(['--table', {str(hp / 'inputs.tsv')!r}, *sys.argv[1:]]))\n")
        (b / "mc/usr/lib64").mkdir(parents=True)
        for n in ("ssl", "crypto"):
            (b / f"mc/usr/lib64/lib{n}.so.1.0.1e").write_text(n)
        (b / "bin").mkdir()
        for n, text in (("squeue", '#!/bin/bash\n[ -z "${SQ_BAD:-}" ] || exit 1\nprintf "%s\\n" "hidden_count|RUNNING|777" "${SQ:-}"\n'),
                        ("conda", "#!/bin/bash\necho 'conda() { :; }'\n"), ("root", ROOT),
                        ("rm", '#!/bin/bash\n[ -z "${RM_TERM:-}" ] || kill -TERM 0\nexec /bin/rm "$@"\n')):
            (b / "bin" / n).write_text(text)
            (b / "bin" / n).chmod(0o755)
        g = [GIT, "-C", str(b / "deploy"), "-c", "user.name=t", "-c", "user.email=t@t"]
        for a in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "x"]):
            subprocess.run(g + a, check=True, capture_output=True)
        cls.pin = subprocess.run(g + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
        cls.script = (HERE / "sbatch_hp.sh").read_text()
        for name, value in (("ENVP", sys.prefix), ("CONDA", b / "bin/conda"), ("MC", b / "mc"), ("SSL_SHA", sha(b"ssl")), ("CRYPTO_SHA", sha(b"crypto")), ("SHM", b / "shm")):
            line, = [x for x in cls.script.splitlines() if x.startswith(f"{name}=")]
            cls.script = cls.script.replace(f"\n{line}\n", f"\n{name}={value}\n")

    def setUp(self):
        self.out, self.shm = Path(tempfile.mkdtemp(dir=self.base)), self.base / "shm"
        shutil.rmtree(self.shm, ignore_errors=True)
        self.shm.mkdir()
        (self.out / "fence.txt").write_text("met_\n\ncov2d\n")

    def job(self, *args, script=None, **env):
        env = {"PATH": f"{self.base / 'bin'}:{Path(sys.executable).parent}:/usr/bin:/bin", "SLURM_JOB_ID": "777", "SLURM_JOB_NAME": "hidden_count", "SHM_": str(self.shm), "HOME": str(self.base), **env}
        return subprocess.run(["bash", "-c", script or self.script, "sbatch_hp.sh", *map(str, args or (self.base / "deploy", self.pin, self.out))],
                              env=env, capture_output=True, text=True, timeout=60, start_new_session=True)

    def ended(self, r, rc, tables):
        log = self.out / "log-hidden_count"
        self.assertEqual(r.returncode, rc, r.stdout + r.stderr)
        self.assertEqual((log / "DONE").exists(), rc == 0)
        self.assertEqual((log / "STOP").exists(), rc != 0)
        self.assertEqual(sorted(p.stem for p in (self.out / "tables").glob("*")), sorted(tables))
        self.assertEqual((log / "SHA256SUMS").read_text(), "".join(f"{sha((self.out / f'tables/{n}.npz').read_bytes())}  tables/{n}.npz\n" for n in sorted(tables)))
        self.assertEqual(list(self.shm.iterdir()), [])
        return log

    def test_a_good_job(self):
        r = self.job()
        log = self.ended(r, 0, NAMES)
        self.assertEqual({n: (self.out / f"tables/{n}.npz").read_text() for n in NAMES},
                         {n: f"{n} {k}\n" for n, k in (("sim", 2), ("genie_cv", 1), ("genie_mec", 1), ("nuwro", 16), ("gibuu", 80))})
        self.assertIn("MemAvailable", (log / "memory.log").read_text())
        self.assertIn("libcrypto.so.10 libssl.so.10", (log / "setup_nuwro.log").read_text())
        self.assertRegex(r.stdout, r"inputs rc=0 seconds=\d+: copied: 102 files")
        again = self.job()
        self.assertEqual((again.returncode, "already started" in again.stderr), (2, True))
        self.ended(r, 0, NAMES)

    def test_one_count_stops(self):
        r = self.job(BAD="gibuu")
        self.ended(r, 1, [n for n in NAMES if n != "gibuu"])
        self.assertRegex(r.stdout, r"gibuu rc=1 seconds=\d+: refusing: made up")

    def test_nuwro_stops(self):
        for env in ({"ROOT_": "silent"}, {"ROOT_": "fails"}, {"ROOT_": "lib"}, {"ROOT_": "half"}, {"SETUP_BAD": "1"}):
            self.setUp()
            self.ended(self.job(**env), 1, [n for n in NAMES if n != "nuwro"])

    def test_the_inputs_stop_everything(self):
        f = self.base / "from/gibuu/task7.dat"
        old = f.read_bytes()
        self.addCleanup(f.write_bytes, old)
        f.write_bytes(b"other")
        self.ended(self.job(), 2, [])

    def test_a_signal_cannot_cut_off_the_clean_up(self):
        """Each signal goes to the job's whole process group. The one in RM_TERM comes while finish removes the inputs' copies."""
        for env in ({"ROOT_": "term"}, {"ROOT_": "term", "RM_TERM": "1"}):
            self.setUp()
            r = self.job(**env)
            self.ended(r, 143, [])
            self.assertIn("[hp] end rc=143 ", r.stdout)
        self.setUp()
        self.ended(self.job(RM_TERM="1"), 0, NAMES)

    def test_another_library_stops(self):
        self.ended(self.job(script=self.script.replace(sha(b"ssl"), "0" * 64)), 1, [])

    def test_refusals(self):
        d = self.base / "deploy"
        def refused(why, *args, **env):
            r = self.job(*args, **env)
            self.assertEqual((r.returncode, why in r.stderr), (2, True), r.stderr)
            self.assertEqual([x.name for x in self.out.iterdir()], [x for x in ["fence.txt"] if (self.out / x).exists()])
            self.assertEqual(list(self.shm.iterdir()), [])
        refused("expected deploy", d, self.pin)
        refused("absolute", "deploy", self.pin, self.out)
        refused("Slurm job", SLURM_JOB_ID="")
        refused("job name", SLURM_JOB_NAME="x")
        refused("pinned commit", d, "0" * 40, self.out)
        refused("fenced jobs", SQ="met_main|PENDING|5")
        refused("another hidden_count", SQ="hidden_count|PENDING|5")
        refused("Slurm queue", SQ_BAD="1")
        (d / "extra").write_text("x")
        self.addCleanup((d / "extra").unlink)
        refused("pinned commit")
        (d / "extra").rename(self.base / "extra")
        (self.out / "fence.txt").write_text(" \n")
        refused("fence.txt")
        (self.base / "extra").rename(d / "extra")

    def test_limits(self):
        for line in ("--account=m5425", "--time=01:30:00", "--nodes=1", "--no-requeue", "--constraint=cpu", "--job-name=hidden_count"):
            self.assertIn(f"\n#SBATCH {line}\n", self.script)


if __name__ == "__main__":
    unittest.main(verbosity=1)
