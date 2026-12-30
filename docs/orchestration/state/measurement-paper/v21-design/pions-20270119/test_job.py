"""Tests of job.sh with stand-ins for the two environments and the three programs. python3 -B -m unittest test_job"""
import hashlib
import os
import re
import shutil
import subprocess
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
STUB = """#!/bin/bash
# stands for python: -c answers; a program writes its --out (and --events for the reader) and ends with the code in rc.<name>
[ "$3" = -c ] || [ "$2" = -c ] && { case "$*" in *sys.prefix*) echo "$PREFIX" ;; *) echo versions; exit $(cat $HOLD/rc.env 2>/dev/null || echo 0) ;; esac; exit 0; }
echo "$*" >> $HOLD/calls; name=$3; shift 3
while [ $# -gt 0 ]; do case "$1" in --out) out=$2 ;; --events) ev=$2 ;; esac; shift 2; done
rc=$(cat $HOLD/rc.$name 2>/dev/null || echo 0)
[ -e $HOLD/slow.$name ] && sleep $(cat $HOLD/slow.$name)
echo "$name" > "$out"; [ $name = pp_read.py ] && [ ! -e $HOLD/no_events ] && echo data > "$ev"
[ -e $HOLD/change.$name ] && echo x >> $(cat $HOLD/change.$name)
exit $rc
"""


class Job(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.d)
        self.pw, self.hold = self.d + "/pions-20270126T120000Z", self.d + "/hold"
        os.makedirs(self.pw)
        os.makedirs(self.hold)
        os.makedirs(self.d + "/bin")
        for p in ("bin/python3", "python"):
            with open(self.d + "/" + p, "w") as fh:
                fh.write(STUB)
            os.chmod(self.d + "/" + p, 0o755)
        with open(self.d + "/conda", "w") as fh:
            fh.write("#!/bin/bash\necho 'conda() { PATH=%s/bin:$PATH; }'\n" % self.d)
        os.chmod(self.d + "/conda", 0o755)
        s = open(HERE + "/job.sh").read()
        for name, value in (("PY", self.d + "/python"), ("ENVF", self.d + "/env"), ("CONDA", self.d + "/conda"), ("TIME_BIN", self.d + "/time")):
            s, n = re.subn(r"(?m)^%s=.*$" % name, "%s=%s" % (name, value), s)
            self.assertEqual(n, 1)
        s = s.replace("^/pscratch/sd/j/josephrb/pions-", "^%s/pions-" % self.d)
        with open(self.d + "/time", "w") as fh:
            fh.write('#!/bin/bash\nshift 3\nexec "$@"\n')
        os.chmod(self.d + "/time", 0o755)
        self.s = s
        self.put()

    def put(self, **limits):
        s = self.s
        for k, v in limits.items():
            s, n = re.subn(r"(?m)^%s=\d+" % k, "%s=%d" % (k, v), s)
            self.assertEqual(n, 1)
        open(self.pw + "/job.sh", "w").write(s)
        open(self.pw + "/sent.sha256", "w").write("%s  job.sh\n" % hashlib.sha256(s.encode()).hexdigest())

    def hold_(self, name, text=""):
        open(self.hold + "/" + name, "w").write(str(text))

    def go(self, pw=None):
        r = subprocess.run(["bash", self.pw + "/job.sh", pw or self.pw], capture_output=True, text=True, env={"PATH": os.environ["PATH"], "HOLD": self.hold, "PREFIX": self.d + "/env"})
        self.out = r.stdout + r.stderr
        self.assertIn("PIONS rc=%d" % r.returncode, r.stdout)
        try:
            self.calls = [c.split()[2] for c in open(self.hold + "/calls")]
        except FileNotFoundError:
            self.calls = []
        return r.returncode

    def test_all_three_in_order(self):
        self.assertEqual(self.go(), 0, self.out)
        self.assertEqual(self.calls, ["pp_lists.py", "pp_read.py", "pp_fit.py"])
        lists, read, fit = open(self.hold + "/calls").read().splitlines()
        self.assertIn("--lists out/lists.txt", read)
        self.assertIn("--events events.npz --carried carried --out out/fit.txt", fit)
        self.assertIn("--sums s1_npz_sha256.txt --out out/lists.txt", lists)
        self.assertEqual(sorted(os.listdir(self.pw + "/out")), ["between.sha256", "fit.err", "fit.txt", "lists.err", "lists.txt", "read.err", "read.txt"])

    def test_each_stop(self):
        for name, code, calls in (("pp_lists.py", 3, 1), ("pp_read.py", 4, 2), ("pp_fit.py", 5, 3)):
            with self.subTest(name):
                self.setUp()
                self.hold_("rc." + name, 1)
                self.assertEqual((self.go(), len(self.calls)), (code, calls), self.out)

    def test_no_events_file(self):
        self.hold_("no_events")
        self.assertEqual((self.go(), len(self.calls)), (4, 2))

    def test_guards(self):
        self.assertEqual(self.go(self.d), 2)
        open(self.pw + "/sent.sha256", "w").write("0" * 64 + "  job.sh\n")
        self.assertEqual(self.go(), 2)
        self.setUp()
        self.hold_("rc.env", 1)
        self.assertEqual((self.go(), self.calls), (2, []))

    def test_a_file_changed(self):
        for name in ("job.sh", "out/lists.txt", "events.npz"):
            with self.subTest(name):
                self.setUp()
                self.hold_("change.pp_fit.py", name)
                self.assertEqual(self.go(), 9, self.out)

    def test_times(self):
        self.put(LISTS=1)
        self.hold_("slow.pp_lists.py", 3)
        self.assertEqual(self.go(), 3)
        self.setUp()
        self.put(MINFIT=1741)
        self.assertEqual((self.go(), len(self.calls)), (5, 2))
        self.setUp()
        self.put(LIMIT=62, MINFIT=1)
        self.hold_("slow.pp_fit.py", 5)
        self.assertEqual((self.go(), len(self.calls)), (5, 3))


if __name__ == "__main__":
    unittest.main()
