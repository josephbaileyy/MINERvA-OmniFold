#!/usr/bin/env python3
"""Tests of verify_guard.py (local; no NERSC).  Run: python3 -B tests/test_verify_guard.py [-v]

The audit hook cannot be removed once installed, so every case runs the guard in a subprocess.

Most cases use a SANDBOX: a temporary copy of the ensemble layout holding
- the guard's own bytes, at verify-arrays-20261211/verify_guard.py;
- two stub callees at the paths the guard loads (arrays-a-20261210/class_manifest_arrays_a.py and
  class-verifier-20261209/ensemble_class_verify.py).
A JSON plan (env VG_PLAN) tells the stubs what to print, what to return, and which write to attempt. Each stub
catches OSError, as the real callees do, so only the guard's record decides the exit.

One case (RealCallees) runs the REAL class_manifest and verifier, unmodified, on a fixture production PW built by
arrays-a's own test helpers.
"""
from __future__ import annotations

import contextlib
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path

PKG = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
GUARD = PKG / "verify_guard.py"
ENS = PKG.parent
CLS = "universes"
PY = sys.executable

STUB_COMMON = r'''
import json, os, sys, time, shutil
import numpy  # noqa: F401 - imported at load, as the real callees do
from pathlib import Path
PLAN = json.loads(Path(os.environ["VG_PLAN"]).read_text())

def note(out, name, text):
    try:
        with open(Path(out) / name, "x") as fh:
            fh.write(text)
    except OSError as exc:
        print(f"note {name} failed: {exc}", file=sys.stderr)

def wait_for(p, secs=20):
    t0 = time.time()
    while not os.path.lexists(p):
        if time.time() - t0 > secs:
            return False
        time.sleep(0.02)
    return True

def act(stage, out, pw):
    for a in PLAN.get("acts", []):
        if a.get("stage", "cm") != stage:
            continue
        op, prod = a["op"], PLAN["product"]
        try:
            if op == "open_w": open(prod, "w").close()
            elif op == "open_a": open(prod, "a").close()
            elif op == "open_rplus": open(prod, "r+").close()
            elif op == "open_x_pw": open(Path(pw) / "new-in-pw", "x").close()
            elif op == "os_open_wronly": os.close(os.open(prod, os.O_WRONLY))
            elif op == "os_open_creat_pw": os.close(os.open(str(Path(pw) / "creat"), os.O_WRONLY | os.O_CREAT))
            elif op == "os_open_relative":
                os.chdir(out); os.close(os.open("rel", os.O_WRONLY | os.O_CREAT))
            elif op == "open_dotdot": open(str(Path(out) / ".." / ".." / "escape"), "w").close()
            elif op == "np_save_product":
                import numpy as np; np.save(PLAN["product_npy"], np.zeros(3))
            elif op == "np_save_out":
                import numpy as np; np.save(str(Path(out) / "ok.npy"), np.zeros(3))
            elif op == "np_tofile_product":
                import numpy as np; np.zeros(3).tofile(prod)
            elif op == "remove": os.remove(prod)
            elif op == "unlink": os.unlink(prod)
            elif op == "rename": os.rename(prod, prod + ".moved")
            elif op == "replace": os.replace(prod, prod + ".moved")
            elif op == "rename_into_out": os.rename(prod, str(Path(out) / "stolen"))
            elif op == "shutil_move": shutil.move(prod, prod + ".moved")
            elif op == "mkdir_pw": os.mkdir(Path(pw) / "newdir")
            elif op == "makedirs_pw": os.makedirs(Path(pw) / "a" / "b")
            elif op == "rmdir_pw": os.rmdir(Path(pw) / "emptydir")
            elif op == "chmod": os.chmod(prod, 0o600)
            elif op == "chmod_fd":
                fd = os.open(prod, os.O_RDONLY)
                try: os.chmod(fd, 0o600)
                finally: os.close(fd)
            elif op == "utime": os.utime(prod, (0, 0))
            elif op == "truncate": os.truncate(prod, 0)
            elif op == "symlink_pw": os.symlink(prod, Path(pw) / "lnk")
            elif op == "link_pw": os.link(prod, Path(pw) / "hl")
            elif op == "rmtree": shutil.rmtree(Path(pw) / "main")
            elif op == "mkdir_dirfd":
                fd = os.open(out, os.O_RDONLY)
                try: os.mkdir("sub", dir_fd=fd)
                finally: os.close(fd)
            elif op == "unlink_outside_link_into_out": os.unlink(Path(pw) / "lnk-into-out")
            elif op == "symlink_in_out_then_write":
                os.symlink(prod, Path(out) / "ln")
                open(Path(out) / "ln", "w").close()
            elif op == "hardlink_in_out_then_write":
                note(out, "ready", "1")
                wait_for(Path(out) / "hl")
                open(Path(out) / "hl", "r+").close()
            elif op == "subprocess":
                import subprocess; subprocess.run(["/usr/bin/true"])
            elif op == "os_system": os.system("true")
            elif op == "ctypes":
                import ctypes; ctypes.CDLL(None)
            elif op == "lazy_import_ctypes_user":
                import ctypes.util; import ctypes; ctypes.CDLL(None)     # no find_library: see the test docstring
            elif op == "setxattr": os.setxattr(prod, "user.x", b"1")
            elif op == "removexattr": os.removexattr(prod, "user.x")     # the audit event fires before the call
            elif op == "out_dotdot":
                os.mkdir(Path(out) / "sub"); open(f"{out}/sub/../x", "w").close()
            elif op.startswith("leaf_"):                       # leaf_<symlink|hardlink>_<chmod|chown|utime|truncate>
                _, kind, fn = op.split("_", 2)
                if kind == "symlink":
                    leaf = Path(out) / "ln"; os.symlink(prod, leaf)
                else:                                          # os.link is refused in-process: the harness links
                    a1, leaf = Path(out) / "a1", Path(out) / "a2"
                    open(a1, "x").close(); note(out, "ready", "1")
                    wait_for(leaf)
                note(out, "leaf-made", "1")
                {"chmod": lambda: os.chmod(leaf, 0o600), "chown": lambda: os.chown(leaf, -1, -1),
                 "utime": lambda: os.utime(leaf, (0, 0)), "truncate": lambda: os.truncate(leaf, 0)}[fn]()
            elif op == "dlopen_named":
                import ctypes
                ctypes.CDLL("/usr/lib/libSystem.B.dylib" if sys.platform == "darwin" else "libc.so.6")
            elif op == "symlink_guard_json": os.symlink(prod, Path(out) / "guard.json")
            elif op == "link_in_out":
                open(Path(out) / "a", "x").close(); os.link(Path(out) / "a", Path(out) / "b")
            elif op == "chflags": os.chflags(prod, 0)
            elif op == "lchflags": os.lchflags(prod, 0)
            elif op == "execv": os.execv("/usr/bin/true", ["true"])
            elif op == "posix_spawn": os.waitpid(os.posix_spawn("/usr/bin/true", ["true"], {}), 0)
            elif op == "spawnv": os.spawnv(os.P_WAIT, "/usr/bin/true", ["true"])
            elif op == "fork":
                pid = os.fork()
                if pid == 0:
                    os._exit(0)
                os.waitpid(pid, 0)
            elif op == "forkpty":
                pid, _fd = os.forkpty()
                if pid == 0:
                    os._exit(0)
                os.waitpid(pid, 0)
            elif op == "pty_spawn":
                import pty; pty.spawn(["/usr/bin/true"])
            elif op == "write_inherited_fd":
                try:
                    os.write(PLAN["fd"], b"PWNED")
                    note(out, "fdres", "WROTE")
                except OSError as exc:
                    note(out, "fdres", f"{type(exc).__name__} {exc.errno}")
            elif op == "out_mkdir": os.mkdir(Path(out) / "sub")
            elif op == "out_write": open(Path(out) / "extra.txt", "x").close()
            elif op == "out_remove":
                open(Path(out) / "tmp.txt", "x").close(); os.remove(Path(out) / "tmp.txt")
            elif op == "take_guard_json": open(Path(out) / "guard.json", "x").close()
            elif op == "mkdir_dirfd_abs":                     # an absolute path in out: only the dir_fd rule refuses
                fd = os.open(out, os.O_RDONLY)
                try: os.mkdir(str(Path(out) / "sub"), dir_fd=fd)
                finally: os.close(fd)
            elif op == "vdir_write": open(Path(out).parent / "esc", "w").close()
            elif op == "out_sibling_write": open(str(out) + "-sib", "w").close()
            elif op == "dirlink_escape":
                os.symlink(Path(out).parent, Path(out) / "up"); open(Path(out) / "up" / "esc", "w").close()
            elif op == "dirfd_escape":
                os.chdir(out); fd = os.open(Path(out).parent, os.O_RDONLY)
                try: os.close(os.open("esc", os.O_WRONLY | os.O_CREAT, dir_fd=fd))
                finally: os.close(fd)
            elif op.startswith("os_open_flag_"):              # os.open audits mode None: the flags alone decide
                path, fl = {"rdwr": (prod, os.O_RDWR), "creat": (str(Path(out).parent / "esc"), os.O_RDONLY | os.O_CREAT),
                            "append": (prod, os.O_RDONLY | os.O_APPEND),
                            "trunc": (prod, os.O_RDONLY | os.O_TRUNC)}[op[len("os_open_flag_"):]]
                os.close(os.open(path, fl))
            elif op.startswith("audit_open_mode_"):           # the hook's contract: a write mode alone refuses
                sys.audit("open", prod, op[len("audit_open_mode_"):], 0)
            elif op == "take_guard_tmp":
                with open(Path(out) / ".guard.json.tmp", "x") as fh: fh.write("planted")
            elif op == "pause_for_census_change":
                note(out, "ready", "1")
                wait_for(Path(out) / "go")
            elif op == "raise": raise RuntimeError("planted")
            elif op == "sysexit0": raise SystemExit(0)
            else: raise AssertionError("unknown op " + op)
            note(out, f"done-{op}", "1") if op not in ("take_guard_json", "take_guard_tmp") else None
        except OSError as exc:
            print(f"{op}: {type(exc).__name__}: {exc}", file=sys.stderr)
'''

STUB_CM = STUB_COMMON + r'''
import hashlib
act("import", PLAN.get("out", "/nonexistent"), PLAN.get("pw", "/nonexistent"))
VERIFIER = Path(__file__).resolve().parent.parent / "class-verifier-20261209" / "ensemble_class_verify.py"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main(argv=None):
    a = dict(zip(argv[::2], argv[1::2]))
    out, pw, cls = Path(a["--out"]), a["--pw"], a["--class"]
    pr = PLAN.get("cm", {})
    act("cm-early", out, pw)
    if pr.get("rc", 0) != 0:
        return pr["rc"]
    man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
    for p in (man, rep):
        with open(p, "x") as fh:
            fh.write("# stub\n")
    ms, rs = sha(man), sha(rep)
    want = ["python3", "-I", "-B", str(VERIFIER), "--class", cls, "--manifest", str(man),
            "--expect-manifest-sha256", ms, "--root", pw, "--repeats", str(rep),
            "--expect-repeats-sha256", rs, "--report", str(out / "class-verify.json")]
    info = {"members": 1, "witnesses": 1, "manifest": f"{man}:{ms}", "repeats": f"{rep}:{rs}"}
    for k, v in pr.get("info_override", {}).items():
        info[k] = v
    line2 = " ".join(want)
    if "argv_edit" in pr:
        i, v = pr["argv_edit"]
        w = list(want); w[i] = v; line2 = " ".join(w)
    lines = [pr.get("line1", json.dumps(info)), line2] + pr.get("extra_lines", [])
    if pr.get("print_nothing"):
        lines = []
    for l in lines:
        print(l)
    act("cm", out, pw)
    return pr.get("rc_after", 0)
'''

STUB_VER = STUB_COMMON + r'''
def main(argv=None):
    a = dict(zip(argv[::2], argv[1::2]))
    out = Path(a["--report"]).parent
    note(out, "verifier-called", json.dumps(argv))
    act("ver", out, a["--root"])
    with open(a["--report"], "x") as fh:
        fh.write("{}\n")
    rc = PLAN.get("ver", {}).get("rc", 0)
    return True if rc == "bool" else False if rc == "false" else rc
'''


def unlock(root):
    """The guard's write lock is never restored; give the owner write back so a fixture can be removed."""
    root = Path(root)
    if not root.exists():
        return
    for top, dirs, files in os.walk(root):
        for n in dirs + files:
            q = os.path.join(top, n)
            if not os.path.islink(q):
                try:
                    mode = stat.S_IMODE(os.lstat(q).st_mode)
                    os.chmod(q, mode | 0o700 if os.path.isdir(q) else mode | 0o200)
                except FileNotFoundError:       # KI 173: an entry that vanished during the walk needs nothing
                    continue
    os.chmod(root, stat.S_IMODE(os.lstat(root).st_mode) | 0o700)


def writable(p):
    """Out of process, as the owner: give one entry (and its directory) its write bit back before a planted change."""
    for q in (Path(p).parent, Path(p)):
        if q.exists() and not q.is_symlink():
            os.chmod(q, stat.S_IMODE(os.lstat(q).st_mode) | 0o200)


def run_guard(guard, pw, vdir, env_plan=None, cls=CLS, pass_fds=(), timeout=120, during=None, closed=False,
              argv=None, path="/usr/bin:/bin", extra_env=None):
    """closed: stdout and stderr are the write end of a pipe whose read end is already closed (every write EPIPEs)"""
    env = {"PATH": path, "HOME": os.environ.get("HOME", "/tmp")}
    env.update(extra_env or {})
    if env_plan:
        env["VG_PLAN"] = str(env_plan)
    out = err = subprocess.PIPE
    if closed:
        r, w = os.pipe()
        os.close(r)
        out = err = w
    p = subprocess.Popen([PY, "-I", "-B", str(guard)] + (argv if argv is not None else
                         ["--pw", str(pw), "--class", cls, "--vdir", str(vdir)]),
                         stdout=out, stderr=err, text=True, env=env, pass_fds=pass_fds,
                         cwd=str(Path(pw).parent))
    if closed:
        os.close(w)
    t = None
    if during:
        t = threading.Thread(target=during, daemon=True)
        t.start()
    try:
        so, se = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        p.kill()                                       # a stalled guard leaves no orphan behind the failed case
        try:
            p.communicate(timeout=30)
        except subprocess.TimeoutExpired:
            pass
        raise
    if t:
        t.join(timeout=30)
    return p.returncode, so, se



STUB_CM_REAL_WRITE = STUB_COMMON + r'''
import importlib.util as _ilu
_spec = _ilu.spec_from_file_location("cm_real", PLAN["real_cm"])
CM = _ilu.module_from_spec(_spec)
_spec.loader.exec_module(CM)

def main(argv=None):
    a = dict(zip(argv[::2], argv[1::2]))
    out = Path(a["--out"])
    try:                                   # the real write_pair; its second file cannot be created
        CM.write_pair(((out / "class-manifest.tsv", "# m"), (out / "no-such-dir" / "class-repeats.tsv", "# r")))
    except OSError as exc:
        print(f"STOP: {exc}", file=sys.stderr)
        return 2
    return 0
'''


SHALLOW_IMPORT = r"""
import sys, types
src = open(sys.argv[1], encoding="utf-8").read()
fake = sys.argv[2]
m = types.ModuleType("shallow")
m.__file__ = fake
sys.modules["shallow"] = m
exec(compile(src, fake, "exec"), m.__dict__)
try:
    getattr(m, sys.argv[3])()
except m.Refused as exc:
    print("REFUSED:", exc)
"""


def shallow_import(src: Path, fake: str, root_fn: str) -> subprocess.CompletedProcess:
    """Import a module's bytes as if it sat at a shallow path (fewer parents than its checkout-root lookup needs), in
    a fresh interpreter, then call its root function: the import must succeed whatever TMPDIR's depth, and the
    lookup must refuse rather than raise IndexError."""
    return subprocess.run([sys.executable, "-I", "-B", "-c", SHALLOW_IMPORT, str(src), fake, root_fn],
                          capture_output=True, text=True)


class Sandbox(unittest.TestCase):
    """The guard's real bytes with stub callees."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        ens = self.t / "ens"
        (ens / "verify-arrays-20261211").mkdir(parents=True)
        (ens / "arrays-a-20261210").mkdir()
        (ens / "class-verifier-20261209").mkdir()
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_CM)
        (ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_VER)
        self.pw = self.t / f"ensemble-arraysa-{CLS}-20261211T010000Z"
        (self.pw / "main" / "task-0" / "S1_Flux_0").mkdir(parents=True)
        (self.pw / "first" / "table").mkdir(parents=True)
        (self.pw / "emptydir").mkdir()
        self.product = self.pw / "main" / "task-0" / "S1_Flux_0" / "unfold.npz"
        self.product.write_bytes(b"PRODUCT-BYTES")
        (self.pw / "first" / "table" / "kin.npz").write_bytes(b"KIN")
        (self.pw / "main.jobid").write_text("123\n")
        self.vdir = self.pw / "verify-20261211T020000Z"
        self.vdir.mkdir()
        self.out = self.vdir / "out"
        self.plan_path = self.t / "plan.json"
        self.product_bytes = self.product.read_bytes()
        self.product_stat = os.lstat(self.product)
        self.n_writable = sum(1 for q in [self.pw] + [x for x in self.pw.rglob("*") if self.vdir not in x.parents
                                                      and x != self.vdir]
                              if os.lstat(q).st_mode & 0o222)

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def plan(self, **kw):
        doc = {"product": str(self.product), "product_npy": str(self.product.with_suffix(".npy")),
               "out": str(self.out), "pw": str(self.pw)}
        doc.update(kw)
        self.plan_path.write_text(json.dumps(doc))
        return self.plan_path

    def go(self, pass_fds=(), during=None, **kw):
        self.rc, self.so, self.se = run_guard(self.guard, self.pw, self.vdir, self.plan(**kw), pass_fds=pass_fds,
                                              during=during)
        gj = self.out / "guard.json"
        ok = os.path.lexists(gj) and stat.S_ISREG(os.lstat(gj).st_mode) and os.lstat(gj).st_size
        self.rec = json.loads(gj.read_text()) if ok else None
        return self.rc

    def assertProductIntact(self):
        self.assertTrue(self.product.is_file(), "the product was moved or removed")
        self.assertEqual(self.product.read_bytes(), self.product_bytes)
        s = os.lstat(self.product)
        self.assertEqual((s.st_mode & ~0o222, s.st_mtime_ns, s.st_ino, s.st_nlink),      # the lock clears w bits
                         (self.product_stat.st_mode & ~0o222, self.product_stat.st_mtime_ns,
                          self.product_stat.st_ino, self.product_stat.st_nlink))

    def assertBlocked(self, op, contains=None):
        self.assertEqual(self.rc, 4, f"{op}: rc {self.rc}\n{self.so}\n{self.se}")
        self.assertIsNotNone(self.rec, f"{op}: no guard.json")
        self.assertTrue(self.rec["blocked"], f"{op}: nothing recorded as blocked")
        if contains:
            self.assertTrue(any(contains in b for b in self.rec["blocked"]), self.rec["blocked"])
        self.assertEqual(self.rec["verdict"], "NOT PASS")
        self.assertEqual(self.rec["exit"], 4)
        self.assertFalse((self.out / f"done-{op}").exists(), f"{op} completed")

    # ------------------------------------------------------------------------------------------ the clean path
    def test_the_real_manifest_cleanup_runs_under_the_guard(self):
        # KI 159 / D01 (director 2026-12-18): class_manifest_arrays_a runs UNDER this guard, so its no-partial cleanup
        # must be "x" + unlink (the guard admits a removal in out/), never os.link (refused outright)
        (self.guard.parent.parent / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_CM_REAL_WRITE)
        plan = self.plan(real_cm=str(ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py"))
        rc, so, se = run_guard(self.guard, self.pw, self.vdir, plan)
        rec = json.loads((self.out / "guard.json").read_text())
        self.assertEqual(rec["class_manifest_rc"], 2, so + se)
        self.assertEqual(rec["blocked"], [], "the cleanup's unlink was blocked")
        self.assertFalse((self.out / "class-manifest.tsv").exists(), "the first manifest was left behind")
        self.assertEqual(rc, 2, so + se)

    def test_a_clean_run_passes_and_records_everything(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        r = self.rec
        self.assertEqual(r["schema"], "verify-arrays-guard/3")
        self.assertEqual(r["write_lock_changed"], self.n_writable)
        self.assertEqual(r["python"], sys.version.split()[0])
        self.assertTrue(r["numpy"])
        self.assertEqual((r["class_manifest_rc"], r["verifier_rc"], r["blocked"], r["census_unchanged"]),
                         (0, 0, [], True))
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["census_before"], r["census_after"])
        self.assertIsNone(r["census_error"])
        self.assertIsNone(r["argv_mismatch"])
        for f in ("class-manifest.tsv", "class-repeats.tsv", "class-verify.json", "guard.json"):
            self.assertTrue((self.out / f).is_file(), f)
        last = json.loads(self.so.strip().splitlines()[-1])
        self.assertEqual((last["guard"], last["exit"]), ("PASS", 0))
        self.assertProductIntact()

    def test_the_verifier_gets_exactly_the_computed_argv(self):
        self.go()
        argv = json.loads((self.out / "verifier-called").read_text())
        self.assertEqual(argv[0:2], ["--class", CLS])
        self.assertEqual(argv[argv.index("--root") + 1], str(self.pw))
        self.assertEqual(argv[argv.index("--report") + 1], str(self.out / "class-verify.json"))

    def test_allowed_writes_inside_out_pass(self):
        acts = [{"op": o} for o in ("out_mkdir", "out_write", "out_remove", "np_save_out")]
        self.assertEqual(self.go(acts=acts), 0, self.so + self.se)
        self.assertEqual(self.rec["blocked"], [])
        self.assertTrue((self.out / "ok.npy").is_file())
        self.assertTrue((self.out / "sub").is_dir())

    # -------------------------------------------------------------------------- every planted write is refused
    def check_blocked(self, op, contains=None, stage="cm", intact=True):
        self.go(acts=[{"op": op, "stage": stage}])
        self.assertBlocked(op, contains)
        if intact:
            self.assertProductIntact()

    def test_planted_writes_on_a_product_are_blocked(self):
        for op in ("open_w", "open_a", "open_rplus", "os_open_wronly", "np_save_product", "np_tofile_product",
                   "remove", "unlink", "rename", "replace", "rename_into_out", "shutil_move", "chmod", "chmod_fd",
                   "utime", "truncate", "symlink_pw", "link_pw", "rmtree"):
            with self.subTest(op=op):
                self.tearDown(); self.setUp()
                self.check_blocked(op)

    def test_planted_writes_elsewhere_in_the_pw_are_blocked(self):
        for op, path in (("open_x_pw", "new-in-pw"), ("os_open_creat_pw", "creat"), ("mkdir_pw", "newdir"),
                         ("makedirs_pw", "a"), ("open_dotdot", None)):
            with self.subTest(op=op):
                self.tearDown(); self.setUp()
                self.check_blocked(op)
                if path:
                    self.assertFalse((self.pw / path).exists(), path)
                self.assertFalse((self.pw / "escape").exists())
                self.assertFalse((self.vdir / "escape").exists())

    def test_writes_into_vdir_outside_out_are_blocked(self):
        """VDIR is natively writable, so only the hook stands here: VDIR itself, a sibling whose name starts with
        out's, a directory symlink in out that points back up, and a relative path under a dir_fd on VDIR"""
        for op in ("vdir_write", "out_sibling_write", "dirlink_escape", "dirfd_escape", "os_open_flag_creat"):
            with self.subTest(op=op):
                self.tearDown(); self.setUp()
                self.check_blocked(op)
                self.assertFalse(os.path.lexists(self.vdir / "esc"), op)
                self.assertFalse(os.path.lexists(str(self.out) + "-sib"), op)

    def test_each_write_flag_alone_refuses_an_os_open(self):
        """os.open's event carries mode None; O_TRUNC matters on its own (Linux truncates an O_RDONLY|O_TRUNC open)"""
        for fl in ("rdwr", "append", "trunc"):
            with self.subTest(flag=fl):
                self.tearDown(); self.setUp()
                self.check_blocked(f"os_open_flag_{fl}")

    def test_each_write_mode_char_alone_refuses_an_open_event(self):
        for c in "wax+":
            with self.subTest(mode=c):
                self.tearDown(); self.setUp()
                self.check_blocked(f"audit_open_mode_{c}")

    def test_rmdir_of_an_empty_pw_dir_is_blocked(self):
        self.check_blocked("rmdir_pw")
        self.assertTrue((self.pw / "emptydir").is_dir())

    def test_the_verifier_is_confined_too(self):
        self.check_blocked("open_w", stage="ver")
        self.assertEqual(self.rec["verifier_rc"], 0)

    def test_a_relative_write_is_blocked_even_from_inside_out(self):
        self.check_blocked("os_open_relative")
        self.assertFalse((self.out / "rel").exists())

    def test_an_explicit_dir_fd_is_blocked(self):
        self.check_blocked("mkdir_dirfd")
        self.assertTrue(any("dir_fd" in b or "'sub'" in b for b in self.rec["blocked"]), self.rec["blocked"])
        self.assertFalse((self.out / "sub").exists())

    def test_an_explicit_dir_fd_is_refused_even_with_an_absolute_path_in_out(self):
        """the docstring's "any explicit dir_fd": a relative path is refused by the relative-path rule anyway, so this
        is the case that only the dir_fd rule decides"""
        self.check_blocked("mkdir_dirfd_abs", contains="dir_fd")
        self.assertFalse((self.out / "sub").exists())

    def test_an_outside_symlink_into_out_cannot_be_unlinked(self):
        os.symlink(self.out / "target", self.pw / "lnk-into-out")
        self.product_stat = os.lstat(self.product)
        self.check_blocked("unlink_outside_link_into_out")
        self.assertTrue(os.path.islink(self.pw / "lnk-into-out"))

    def test_a_symlink_in_out_to_a_product_cannot_be_written_through(self):
        self.check_blocked("symlink_in_out_then_write", contains="symlink")

    def test_a_hard_link_in_out_to_a_product_cannot_be_opened_for_writing(self):
        def plant():
            ready, hl = self.out / "ready", self.out / "hl"
            for _ in range(1000):
                if ready.exists():
                    os.link(self.product, hl)                   # out of process: the hook cannot see this
                    return
                time.sleep(0.02)
        self.go(acts=[{"op": "hardlink_in_out_then_write"}], during=plant)
        self.assertTrue((self.out / "hl").exists(), "the planted hard link was not made")
        self.assertEqual(self.rc, 5, self.so + self.se)          # blocked (4) and the product's nlink changed (5)
        self.assertTrue(any("multiply linked" in b for b in self.rec["blocked"]), self.rec["blocked"])
        self.assertFalse(self.rec["census_unchanged"])
        self.assertEqual(self.product.read_bytes(), self.product_bytes)

    def test_process_launch_and_late_ctypes_are_blocked(self):
        for op, ev in (("subprocess", "subprocess.Popen"), ("os_system", "os.system"), ("ctypes", "ctypes."),
                       ("execv", "os.exec"), ("posix_spawn", "os.posix_spawn"), ("spawnv", "os.fork"),
                       ("fork", "os.fork"), ("forkpty", "os.forkpty"), ("pty_spawn", "pty.spawn")):
            with self.subTest(op=op):
                self.tearDown(); self.setUp()
                self.check_blocked(op, contains=ev)

    def test_ctypes_after_the_load_is_blocked_but_during_the_load_is_recorded(self):
        """The stub must not call ctypes.util.find_library: on Linux it runs ldconfig through subprocess (opening
        /dev/null read-write) and then gcc through tempfile, whose temp-dir probes the guard refuses first. The stub
        then raises before CDLL, no ctypes event is recorded, and the test fails on Linux only (macOS uses dyld)."""
        self.check_blocked("lazy_import_ctypes_user", contains="ctypes.")
        self.assertTrue(any(e.startswith("ctypes.") for e in self.rec["load_events_allowed"]),
                        self.rec["load_events_allowed"])            # numpy's import, inside the load window

    def test_each_refused_event_is_the_one_recorded(self):
        """The first refusal must be the call's own event, not a lower layer that happens to catch it too."""
        self.check_blocked("rmtree", contains="shutil.rmtree")
        self.assertTrue(self.rec["blocked"][0].startswith("shutil.rmtree"), self.rec["blocked"])
        self.tearDown(); self.setUp()
        self.check_blocked("pty_spawn")
        self.assertTrue(self.rec["blocked"][0].startswith("pty.spawn"), self.rec["blocked"])

    @unittest.skipUnless(hasattr(os, "chflags"), "no os.chflags on this platform")
    def test_file_flag_changes_are_blocked(self):
        for op in ("chflags", "lchflags"):                   # CPython audits lchflags as "os.chflags"
            with self.subTest(op=op):
                self.tearDown(); self.setUp()
                self.check_blocked(op, contains="os.chflags")
                self.assertTrue(self.rec["blocked"][0].startswith("os.chflags"), self.rec["blocked"])

    def test_a_hard_link_is_refused_even_inside_out(self):
        self.check_blocked("link_in_out", contains="os.link")
        self.assertFalse((self.out / "b").exists())

    def test_the_lock_refuses_a_multiply_linked_pw_file_before_any_chmod(self):
        os.link(self.product, self.t / "outside-hl")             # a second name OUTSIDE the PW
        modes = {q: stat.S_IMODE(os.lstat(q).st_mode) for q in [self.pw, *self.pw.rglob("*")]}
        self.refused_early()
        self.assertEqual({q: stat.S_IMODE(os.lstat(q).st_mode) for q in modes}, modes, "the PW was touched")

    @unittest.skipUnless(hasattr(os, "setxattr"), "no os.setxattr on this platform")
    def test_an_xattr_change_is_blocked(self):
        self.check_blocked("setxattr", contains="os.setxattr")

    @unittest.skipUnless(hasattr(os, "removexattr"), "no os.removexattr on this platform")
    def test_an_xattr_removal_is_blocked(self):
        """The VM run of the mutants at 3432ea2a showed refused-event-dropped:os.removexattr surviving on Linux, where
        the call exists: the suite planted only setxattr (LR, 2026-12-11)."""
        self.check_blocked("removexattr", contains="os.removexattr")

    def test_an_inherited_write_descriptor_is_closed_before_the_callees_run(self):
        fd = os.open(self.product, os.O_WRONLY | os.O_APPEND)
        try:
            self.go(acts=[{"op": "write_inherited_fd"}], fd=fd, pass_fds=(fd,))
        finally:
            os.close(fd)
        self.assertEqual((self.out / "fdres").read_text().split()[0], "OSError")
        self.assertEqual(self.rc, 0, self.so + self.se)
        self.assertProductIntact()

    # ------------------------------------------------------------------------ the census is the backstop
    def census_change(self, change):
        def plant():
            ready = self.out / "ready"
            for _ in range(1000):
                if ready.exists():
                    change()
                    (self.out / "go").write_text("1")
                    return
                time.sleep(0.02)
        self.go(acts=[{"op": "pause_for_census_change"}], during=plant)
        self.assertEqual(self.rc, 5, self.so + self.se)
        self.assertFalse(self.rec["census_unchanged"])
        self.assertTrue(self.rec["census_changed_rows"])
        self.assertEqual(self.rec["blocked"], [])

    def test_an_out_of_process_size_change_is_a_stop(self):
        self.census_change(lambda: (writable(self.product), self.product.write_bytes(b"PRODUCT-BYTES-AND-MORE")))

    def test_an_out_of_process_rewrite_with_mtime_restored_is_caught_by_ctime(self):
        st = os.lstat(self.product)

        def rewrite():
            time.sleep(0.05)
            locked = stat.S_IMODE(os.lstat(self.product).st_mode)        # as the guard's lock left it
            writable(self.product)
            self.product.write_bytes(b"PRODUCT-BYTEX")                  # same size
            os.chmod(self.product, locked)                                # mode restored (writable() added u+w)
            os.utime(self.product, ns=(st.st_atime_ns, st.st_mtime_ns))  # mtime restored: only ctime moved
        self.census_change(rewrite)
        rows = self.rec["census_changed_rows"]
        self.assertTrue(all(r.split("\t")[3] == str(st.st_mtime_ns) for r in rows if "unfold.npz" in r), rows)
        prod = [r.split("\t") for r in rows if "unfold.npz" in r]
        self.assertEqual(len(prod), 2, rows)                              # before and after: only ctime differs
        self.assertEqual([i for i in range(len(prod[0])) if prod[0][i] != prod[1][i]], [4], prod)

    def test_a_change_to_the_pw_root_alone_is_a_stop(self):
        """the root's own row: a mode change on the PW directory, nothing below it touched"""
        self.census_change(lambda: os.chmod(self.pw, stat.S_IMODE(os.lstat(self.pw).st_mode) ^ 0o004))
        self.assertTrue(all(r.startswith("'.'\t") for r in self.rec["census_changed_rows"]),
                        self.rec["census_changed_rows"])

    def test_an_out_of_process_new_file_and_removal_are_stops(self):
        for change in (lambda: (writable(self.pw / "main" / "new"), (self.pw / "main" / "new").write_bytes(b"x")),
                       lambda: (writable(self.pw / "main.jobid"), (self.pw / "main.jobid").unlink()),
                       lambda: (writable(self.pw / "new-in-root"), (self.pw / "new-in-root").write_bytes(b"x")),
                       lambda: os.chmod(self.product, 0o600)):
            with self.subTest():
                self.tearDown(); self.setUp()
                self.census_change(change)

    def test_a_change_inside_vdir_is_not_a_census_difference(self):
        def change():
            (self.vdir / "sibling.txt").write_text("x")
        def plant():
            for _ in range(1000):
                if (self.out / "ready").exists():
                    change(); (self.out / "go").write_text("1"); return
                time.sleep(0.02)
        self.go(acts=[{"op": "pause_for_census_change"}], during=plant)
        self.assertEqual(self.rc, 0, self.so + self.se)

    # ------------------------------------------------------------------------------ callee results and output
    def test_verifier_incomplete_is_exit_3(self):
        self.assertEqual(self.go(ver={"rc": 3}), 3)
        self.assertEqual(self.rec["verdict"], "NOT PASS")

    def test_a_verifier_refusal_or_odd_return_is_exit_2(self):
        for rc in (2, 1, 4, "bool", "false", None):          # False == 0 in Python: only is_int keeps it a 2
            with self.subTest(rc=rc):
                self.tearDown(); self.setUp()
                self.assertEqual(self.go(ver={"rc": rc}), 2, self.so + self.se)

    def test_a_class_manifest_refusal_is_exit_2_and_the_verifier_does_not_run(self):
        self.assertEqual(self.go(cm={"rc": 2}), 2)
        self.assertFalse((self.out / "verifier-called").exists())
        self.assertEqual(self.rec["class_manifest_rc"], 2)
        self.assertIsNone(self.rec["verifier_rc"])

    def test_a_callee_exception_is_recorded_and_the_guard_finishes(self):
        for op, stage in (("raise", "cm"), ("sysexit0", "cm"), ("raise", "ver"), ("sysexit0", "ver")):
            with self.subTest(op=op, stage=stage):
                self.tearDown(); self.setUp()
                self.assertEqual(self.go(acts=[{"op": op, "stage": stage}]), 2, self.so + self.se)
                rc = self.rec["class_manifest_rc" if stage == "cm" else "verifier_rc"]
                self.assertTrue(isinstance(rc, str) and rc.startswith("exception"), rc)
                self.assertIsNotNone(self.rec["census_after"])
                if stage == "cm":
                    self.assertFalse((self.out / "verifier-called").exists())

    def test_every_printed_mismatch_refuses_without_running_the_verifier(self):
        cases = {"line2_token": {"argv_edit": [6, "--manifest-x"]},
                 "line2_root": {"argv_edit": [10, "/elsewhere"]},
                 "line2_report": {"argv_edit": [16, "/tmp/r.json"]},
                 "third_line": {"extra_lines": ["more"]},
                 "manifest_sha": {"info_override": {"manifest": "x:0"}},
                 "repeats_missing": {"info_override": {"repeats": None}},
                 "empty_stdout": {"print_nothing": True}}
        for name, cm in cases.items():
            with self.subTest(name=name):
                self.tearDown(); self.setUp()
                self.assertEqual(self.go(cm=cm), 2, self.so + self.se)
                self.assertFalse((self.out / "verifier-called").exists())
                self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")
                self.assertTrue(self.rec["argv_mismatch"])

    def test_guard_json_is_exclusive(self):
        """79337896: a guard.json already in out is never replaced (checked before the rename); no temporary left"""
        self.assertEqual(self.go(acts=[{"op": "take_guard_json", "stage": "ver"}]), 2, self.so + self.se)
        self.assertIn("STOP: guard.json not written: FileExistsError", self.se)
        self.assertEqual((self.out / "guard.json").read_text(), "")
        self.assertFalse(os.path.lexists(self.out / ".guard.json.tmp"))
        self.assertNotIn('"guard": "PASS"', self.so)
        self.assertIn('"exit": 2', self.so)

    def test_a_planted_temporary_is_neither_used_nor_removed(self):
        """79337896: the temporary is opened "x"; one this run did not create is left as it is, and nothing is
        published"""
        self.assertEqual(self.go(acts=[{"op": "take_guard_tmp", "stage": "ver"}]), 2, self.so + self.se)
        self.assertIn("STOP: guard.json not written: FileExistsError", self.se)
        self.assertEqual((self.out / ".guard.json.tmp").read_text(), "planted")
        self.assertFalse(os.path.lexists(self.out / "guard.json"))
        self.assertProductIntact()

    def test_the_exit_survives_closed_output_streams(self):
        """79337896: os._exit keeps the computed exit when stdout and stderr are a closed pipe (never 120)"""
        for plan, want in (({}, 0), ({"ver": {"rc": 3}}, 3)):
            with self.subTest(want=want):
                self.tearDown(); self.setUp()
                rc, _, _ = run_guard(self.guard, self.pw, self.vdir, self.plan(**plan), closed=True)
                self.assertEqual(rc, want)
                self.assertTrue(os.path.isfile(self.out / "guard.json"))
                self.assertEqual(json.loads((self.out / "guard.json").read_text())["exit"], want)
        rc, _, _ = run_guard(self.guard, self.pw, self.vdir, closed=True, argv=["--pw", str(self.pw)])
        self.assertEqual(rc, 2)                       # an argparse usage error, through the same exit

    def test_the_highest_code_wins(self):
        self.assertEqual(self.go(ver={"rc": 3}, acts=[{"op": "open_w", "stage": "ver"}]), 4)
        self.tearDown(); self.setUp()

        def plant():
            for _ in range(1000):
                if (self.out / "ready").exists():
                    writable(self.product); self.product.write_bytes(b"CHANGED-CHANGED")
                    (self.out / "go").write_text("1"); return
                time.sleep(0.02)
        self.go(ver={"rc": 3}, acts=[{"op": "open_w"}, {"op": "pause_for_census_change"}], during=plant)
        self.assertEqual(self.rc, 5)

    def test_a_symlinked_guard_json_is_never_followed(self):
        """79337896: a planted guard.json symlink counts as an existing report (lexists): refused before any open,
        so exit 2 (not the earlier blocked-open 4), the link and the product untouched"""
        self.go(acts=[{"op": "symlink_guard_json", "stage": "ver"}])
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertIn("STOP: guard.json not written: FileExistsError", self.se)
        self.assertTrue(os.path.islink(self.out / "guard.json"))
        self.assertFalse(os.path.lexists(self.out / ".guard.json.tmp"))
        self.assertProductIntact()

    def test_a_first_line_that_is_not_a_json_object_is_a_mismatch(self):
        for line1 in ("[1]", "1", "null", '"s"'):
            with self.subTest(line1=line1):
                self.tearDown(); self.setUp()
                self.assertEqual(self.go(cm={"line1": line1}), 2, self.so + self.se)
                self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")
                self.assertFalse((self.out / "verifier-called").exists())

    def test_a_census_that_fails_after_the_run_is_exit_5(self):
        bad = self.pw / "main" / "task-0"
        def plant():
            for _ in range(1000):
                if (self.out / "ready").exists():
                    os.chmod(bad, 0); (self.out / "go").write_text("1"); return
                time.sleep(0.02)
        try:
            self.go(acts=[{"op": "pause_for_census_change"}], during=plant)
            if os.access(bad, os.R_OK):
                self.skipTest("running as a user who can read mode-0 dirs")
            self.assertEqual(self.rc, 5, self.so + self.se)
            self.assertTrue(self.rec["census_error"])
            self.assertFalse(self.rec["census_unchanged"])
            self.assertIsNone(self.rec["census_after"])
        finally:
            os.chmod(bad, 0o700)

    # --------------------------------------------------------------------- the write lock (director, 2026-12-11)
    @unittest.skipIf(os.geteuid() == 0, "root ignores permission bits: the lock protects nothing for root")
    def test_the_write_lock_refuses_native_writes_after_the_run(self):
        outside = self.t / "outside.txt"
        outside.write_text("o"); os.chmod(outside, 0o644)
        os.chmod(self.pw / "main.jobid", 0o666)                 # group and other write bits must go too
        os.symlink(outside, self.pw / "link-out")               # the lock must not follow a symlink
        self.assertEqual(self.go(), 0, self.so + self.se)
        self.assertEqual(self.rec["write_lock_changed"], self.n_writable)
        for q in [self.pw] + [x for x in self.pw.rglob("*") if self.vdir not in x.parents and x != self.vdir]:
            if not q.is_symlink():
                self.assertEqual(os.lstat(q).st_mode & 0o222, 0, f"{q} kept a write bit")
        self.assertEqual(stat.S_IMODE(os.stat(outside).st_mode), 0o644, "the lock followed a symlink")
        self.assertTrue(os.lstat(self.vdir).st_mode & 0o200, "the lock entered VDIR")
        prod = str(self.product)
        with self.assertRaises(PermissionError) as cm:
            os.open(prod, os.O_WRONLY)                          # outside any hook: the kernel refuses
        self.assertEqual(cm.exception.errno, 13)
        for cmd in (f"echo x >> '{prod}'", f"rm -f '{prod}'", f"mv '{prod}' '{prod}.m'",
                    f"mv '{self.pw}/main' '{self.pw}/main2'", f"touch '{self.pw}/new-in-root'",
                    f"ln '{prod}' '{self.pw}/hl'"):
            with self.subTest(cmd=cmd):
                r = subprocess.run(["/bin/sh", "-c", cmd], capture_output=True, text=True)
                self.assertNotEqual(r.returncode, 0, cmd)
        self.assertProductIntact()
        self.assertTrue((self.pw / "main").is_dir())
        self.assertFalse((self.pw / "new-in-root").exists())
        self.assertFalse((self.pw / "hl").exists())

    def test_a_lock_failure_refuses_before_the_census(self):
        bad = self.pw / "main" / "noread"
        bad.mkdir(); os.chmod(bad, 0o300)                      # writable but not listable: the lock cannot enter
        try:
            if os.access(bad, os.R_OK):
                self.skipTest("running as a user who can read mode-0300 dirs")
            self.refused_early()
        finally:
            os.chmod(bad, 0o700)

    # ------------------------------------------------------------------------------- read-2 hook additions
    def test_dotdot_inside_out_is_blocked(self):
        self.check_blocked("out_dotdot")
        self.assertFalse((self.out / "x").exists())

    def test_following_ops_on_a_symlink_or_multiply_linked_leaf_in_out_are_blocked(self):
        for kind in ("symlink", "hardlink"):
            for fn in ("chmod", "chown", "utime", "truncate"):
                with self.subTest(kind=kind, fn=fn):
                    self.tearDown(); self.setUp()
                    op = f"leaf_{kind}_{fn}"

                    def plant():
                        for _ in range(1000):
                            if (self.out / "ready").exists():
                                os.link(self.out / "a1", self.out / "a2"); return
                            time.sleep(0.02)
                    self.go(acts=[{"op": op}], during=plant if kind == "hardlink" else None)
                    self.assertTrue((self.out / "leaf-made").exists(), self.se)
                    self.assertBlocked(op, contains="a symlink or a multiply linked file")
                    self.assertProductIntact()

    def test_the_load_window_admits_only_dlopen_none(self):
        self.go(acts=[{"op": "dlopen_named", "stage": "import"}])
        self.assertBlocked("dlopen_named", contains="ctypes.dlopen")
        self.assertTrue(self.rec["load_events_allowed"])
        self.assertTrue(all(e == "ctypes.dlopen (None,)" for e in self.rec["load_events_allowed"]),
                        self.rec["load_events_allowed"])

    def test_a_write_at_callee_import_is_blocked(self):
        self.check_blocked("open_w", stage="import")

    def test_an_inherited_descriptor_above_65535_is_closed(self):
        import resource
        soft, hard = resource.getrlimit(resource.RLIMIT_NOFILE)
        want = 65700
        if hard != resource.RLIM_INFINITY and hard < want + 1:
            self.skipTest(f"RLIMIT_NOFILE hard {hard}")
        try:
            resource.setrlimit(resource.RLIMIT_NOFILE, (max(soft, want + 1), hard))
        except (ValueError, OSError) as exc:
            self.skipTest(f"cannot raise RLIMIT_NOFILE: {exc}")
        fd = os.open(self.product, os.O_WRONLY | os.O_APPEND)
        try:
            try:
                os.dup2(fd, want)
            except OSError as exc:            # macOS: kern.maxfilesperproc (61440) caps every descriptor number
                self.skipTest(f"no descriptor {want} on this platform: {exc}")
            self.go(acts=[{"op": "write_inherited_fd"}], fd=want, pass_fds=(want,))
        finally:
            for f in (fd, want):
                try: os.close(f)
                except OSError: pass
            resource.setrlimit(resource.RLIMIT_NOFILE, (soft, hard))
        self.assertEqual((self.out / "fdres").read_text().split()[0], "OSError", self.so + self.se)
        self.assertEqual(self.rc, 0, self.so + self.se)
        self.assertProductIntact()

    def run_wrapped(self, prelude):
        """The guard run as __main__ by runpy after a prelude that installs an earlier audit hook."""
        code = (f"import sys, runpy\n{prelude}\nsys.argv = [{str(self.guard)!r}, '--pw', {str(self.pw)!r}, "
                f"'--class', {CLS!r}, '--vdir', {str(self.vdir)!r}]\n"
                f"runpy.run_path({str(self.guard)!r}, run_name='__main__')\n")
        env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/tmp"), "VG_PLAN": str(self.plan())}
        return subprocess.run([PY, "-I", "-B", "-c", code], capture_output=True, text=True, env=env,
                              cwd=str(self.t), timeout=120)

    def test_a_guard_hook_that_cannot_register_refuses(self):
        r = self.run_wrapped("def h(e, a):\n    if e == 'sys.addaudithook': raise RuntimeError('no')\n"
                             "sys.addaudithook(h)")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("audit hook is not running", r.stderr)
        self.assertFalse(self.out.exists(), "out/ was made without a running hook")
        self.assertProductIntact()

    def test_an_earlier_hook_that_raises_on_the_sentinel_stops_before_out(self):
        r = self.run_wrapped("def h(e, a):\n    if e == 'verify_guard.sentinel': raise RuntimeError('swallow')\n"
                             "sys.addaudithook(h)")
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)      # 82cc9d39: Refused, not an uncaught rc 1
        self.assertNotIn("Traceback", r.stderr)
        self.assertFalse(self.out.exists(), "out/ was made although the sentinel failed")
        self.assertNotIn('"guard": "PASS"', r.stdout)

    # ----------------------------------------------------------------------------------- refusals before work
    def refused_early(self, pw=None, vdir=None, cls=CLS):
        rc, so, se = run_guard(self.guard, pw or self.pw, vdir or self.vdir, self.plan(), cls=cls)
        self.assertEqual(rc, 2, so + se)
        self.assertIn("STOP", se)
        self.assertFalse((self.vdir / "out").exists(), "out/ was made before a refusal")
        return se

    def test_a_debug_pw_refuses(self):
        dbg = self.t / "ensemble-debug-universes-20261211T010000Z"
        (dbg / "verify-20261211T020000Z").mkdir(parents=True)
        rc, so, se = run_guard(self.guard, dbg, dbg / "verify-20261211T020000Z", self.plan())
        self.assertEqual(rc, 2, se)
        self.assertFalse((dbg / "verify-20261211T020000Z" / "out").exists())
        for make in (lambda p: p.write_text("{}"), lambda p: os.symlink("/nonexistent", p)):
            with self.subTest():
                m = self.pw / "ENS-DEBUG-PW.json"
                if os.path.lexists(m):
                    m.unlink()
                make(m)
                self.assertIn("debug PW", self.refused_early())

    def test_a_symlinked_pw_or_vdir_refuses(self):
        lp = self.t / "pwlink"
        os.symlink(self.pw, lp)
        self.refused_early(pw=lp, vdir=lp / self.vdir.name)
        lv = self.pw / "verify-20261211T030000Z"
        os.symlink(self.vdir, lv)
        self.refused_early(vdir=lv)

    def test_a_bad_vdir_refuses(self):
        for name in ("verify-20261211T02000Z", "verify-20261211T020000Zx", "xverify-20261211T020000Z",
                     "verify-2026121aT020000Z"):
            with self.subTest(name=name):
                v = self.pw / name
                v.mkdir()
                self.refused_early(vdir=v)
        nested = self.pw / "main" / "verify-20261211T020000Z"
        nested.mkdir()
        self.refused_early(vdir=nested)
        self.refused_early(vdir=self.pw / "verify-20261211T040000Z")       # does not exist

    def test_an_existing_out_refuses_and_is_left_alone(self):
        self.out.mkdir()
        (self.out / "old").write_text("keep")
        rc, so, se = run_guard(self.guard, self.pw, self.vdir, self.plan())
        self.assertEqual(rc, 2)
        self.assertEqual((self.out / "old").read_text(), "keep")
        self.assertFalse((self.out / "guard.json").exists())

    def test_a_census_that_cannot_complete_before_the_run_refuses(self):
        bad = self.pw / "main" / "locked"
        bad.mkdir()
        os.chmod(bad, 0)
        try:
            if os.access(bad, os.R_OK):
                self.skipTest("running as a user who can read mode-0 dirs")
            self.refused_early()
        finally:
            os.chmod(bad, 0o700)


class RealCallees(unittest.TestCase):
    """The unmodified class_manifest and verifier, under the guard, on a fixture production PW."""

    def test_the_real_callees_run_confined_and_change_nothing(self):
        sys.path.insert(0, str(ENS / "arrays-a-20261210" / "tests"))
        sys.path.insert(0, str(ENS / "arrays-a-20261210"))
        import test_class_manifest_arrays_a as tcm  # noqa: E402
        roster = (ENS.parent / "release-finegrid-20261207" / "RELEASE-MANIFEST.tsv").read_text().splitlines()
        rows = [r.split("\t") for r in roster[1:]]
        real = [(r[4][:-len(".npz")], r[5]) for r in rows if r[0] == CLS and r[3] == "fine-grid unfold"][:5]
        self.assertEqual(len(real), 5)
        tcm.NAMES[:] = [n for n, _ in real]                 # real roster members, so the verifier gets past
        h = tcm.Hook("test_a_complete_pw_gives_tsvs_the_verifier_reads")   # its roster refusal and does work
        h.setUp()
        h.table["members"] = [{"name": n, "reference": f"refs/{n}.npz", "reference_sha256": s} for n, s in real]
        shutil.rmtree(h.pw)
        h.build()
        try:
            vdir = h.pw / "verify-20261211T020000Z"
            vdir.mkdir()
            before = sorted((str(p.relative_to(h.pw)), p.stat().st_size, p.stat().st_mtime_ns)
                            for p in h.pw.rglob("*") if vdir not in p.parents and p != vdir)
            rc, so, se = run_guard(GUARD, h.pw, vdir)
            rec = json.loads((vdir / "out" / "guard.json").read_text())
            self.assertEqual(rec["class_manifest_rc"], 0, so + se)
            self.assertIsNone(rec["argv_mismatch"], so + se)
            self.assertIsInstance(rec["verifier_rc"], int, so + se)
            self.assertEqual(rec["blocked"], [], rec["blocked"])
            self.assertTrue(rec["census_unchanged"])
            self.assertEqual(rc, 3, so + se)               # 5 of 175 roster members: INCOMPLETE, not refused
            self.assertEqual(rec["verifier_rc"], 3)
            report = json.loads((vdir / "out" / "class-verify.json").read_text())
            self.assertTrue(report, "the verifier wrote an empty report")
            for f in ("class-manifest.tsv", "class-repeats.tsv", "class-verify.json", "guard.json"):
                self.assertTrue((vdir / "out" / f).is_file(), f)
            after = sorted((str(p.relative_to(h.pw)), p.stat().st_size, p.stat().st_mtime_ns)
                           for p in h.pw.rglob("*") if vdir not in p.parents and p != vdir)
            self.assertEqual(before, after)
            self.real_rc = rc
        finally:
            unlock(h.pw)
            h.tearDown()


LAT_PW = "ensemble-latredump-20261210b"
#: loading the arrays hook in latredump mode is an exception at import (recorded; exit 2), never a quiet success
STUB_RAISES = "raise RuntimeError('the arrays-a hook was loaded in latredump mode')\n"
GUARD_LAT_LINE = 'LAT_PW_PATH = f"/pscratch/sd/j/josephrb/{LAT_PW}"'
HOOK_LAT_LINE = "PW_PATH = RECORD_PW "


def point_at(path: Path, line: str, name: str, pw: Path) -> None:
    """Rewrite the one `line` of the copy at `path` so that `name` is the sandbox PW (the shipped value is the
    /pscratch path); every other byte stays the shipped one."""
    text = path.read_text()
    assert text.count(line) == 1, (path, line)
    new = text.replace(line, f"{name} = {str(pw)!r} ")
    assert sum(a != b for a, b in zip(text.splitlines(), new.splitlines())) == 1
    path.write_text(new)


class Latredump(unittest.TestCase):
    """--mode latredump (ibu-chi 6e1a2bcf): the guard's real bytes, stub callees, run 3's PW name."""
    setUp_sandbox, tearDown, plan = Sandbox.setUp, Sandbox.tearDown, Sandbox.plan

    def setUp(self):
        self.setUp_sandbox()
        ens = self.guard.parent.parent
        (ens / "verify-arrays-20261211" / "class_manifest_latredump.py").write_text(STUB_CM)
        (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_RAISES)
        rel = self.product.relative_to(self.pw)
        lat = self.pw.rename(self.pw.parent / LAT_PW)
        self.pw, self.vdir = lat, lat / self.vdir.name
        self.out, self.product = self.vdir / "out", lat / rel
        self.lat_hook = ens / "verify-arrays-20261211" / "class_manifest_latredump.py"
        point_at(self.guard, GUARD_LAT_LINE, "LAT_PW_PATH", lat)     # ibu-chi read 1 (95243b1c): the resolved PW

    def go(self, pw=None, cls="laterals", extra=("--mode", "latredump"), **kw):
        pw = pw or self.pw
        vdir = pw / self.vdir.name
        self.rc, self.so, self.se = run_guard(self.guard, pw, vdir, self.plan(**kw),
                                              argv=["--pw", str(pw), "--class", cls, "--vdir", str(vdir), *extra])
        gj = vdir / "out" / "guard.json"
        self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        return self.rc

    def test_a_clean_latredump_run_records_its_mode_and_hook(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        r = self.rec
        self.assertEqual((r["mode"], r["class"], r["class_manifest"]), ("latredump", "laterals", str(self.lat_hook)))
        self.assertEqual((r["class_manifest_rc"], r["verifier_rc"], r["blocked"], r["census_unchanged"], r["verdict"]),
                         (0, 0, [], True, "PASS"))
        last = json.loads(self.so.strip().splitlines()[-1])
        self.assertEqual((last["mode"], last["exit"], last["class_manifest_rc"]), ("latredump", 0, 0))
        argv = json.loads((self.out / "verifier-called").read_text())
        self.assertEqual(argv[0:2], ["--class", "laterals"])
        self.assertEqual(argv[argv.index("--root") + 1], str(self.pw))

    def test_a_hook_refusal_is_exit_2_and_the_verifier_does_not_run(self):
        self.assertEqual(self.go(cm={"rc": 2}), 2, self.so + self.se)
        self.assertEqual(self.rec["class_manifest_rc"], 2)
        self.assertFalse((self.out / "verifier-called").exists())

    def test_mode_pw_and_class_must_pair(self):
        arrays = self.pw.parent / "ensemble-arraysa-laterals-20261211T010000Z"
        arrays.mkdir()
        (arrays / self.vdir.name).mkdir()
        for what, pw, cls, extra in (
                ("latredump on an arrays PW", arrays, "laterals", ("--mode", "latredump")),
                ("verify on run 3's PW", None, "laterals", ()),
                ("verify on run 3's PW, class universes", None, "universes", ()),
                ("latredump, class universes", None, "universes", ("--mode", "latredump")),
                ("latredump, class seeds", None, "seeds", ("--mode", "latredump")),
                ("latredump with second-reader args", None, "laterals",
                 ("--mode", "latredump", "--manifest", "m", "--expect-manifest-sha256", "0" * 64, "--table", "t",
                  "--expect-table-sha256", "0" * 64)),
                ("latredump with a plan sha", None, "laterals", ("--mode", "latredump", "--expect-plan-sha256", "0" * 64)),
                # one second-reader argument alone (all four are refused by the second-reader pairing already)
                ("latredump with --manifest only", None, "laterals", ("--mode", "latredump", "--manifest", "m")),
                ("latredump with --expect-table-sha256 only", None, "laterals",
                 ("--mode", "latredump", "--expect-table-sha256", "0" * 64)),
                ("latredump on another dir named as run 3's PW", "other", "laterals", ("--mode", "latredump"))):
            with self.subTest(what):
                if pw == "other":
                    pw = self.pw.parent / "elsewhere" / LAT_PW
                    (pw / self.vdir.name).mkdir(parents=True)
                self.assertEqual(self.go(pw=pw, cls=cls, extra=extra), 2, self.so + self.se)
                self.assertIsNone(self.rec)
                self.assertFalse((self.out).exists())

    def test_verify_mode_is_unchanged(self):
        """an arrays PW in verify mode loads the ARRAYS hook and its guard.json has no mode field"""
        ens = self.guard.parent.parent
        (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_CM)
        (ens / "verify-arrays-20261211" / "class_manifest_latredump.py").write_text(STUB_RAISES)
        arrays = self.pw.rename(self.pw.parent / f"ensemble-arraysa-{CLS}-20261211T010000Z")
        self.pw, self.out = arrays, arrays / self.vdir.name / "out"
        self.assertEqual(self.go(pw=arrays, cls=CLS, extra=()), 0, self.so + self.se)
        self.assertNotIn("mode", self.rec)
        self.assertEqual(self.rec["class_manifest"], str(ens / "arrays-a-20261210" / "class_manifest_arrays_a.py"))

    def test_verify_mode_takes_class_laterals_on_an_arrays_pw(self):
        """only latredump REQUIRES laterals (ibu-chi read 1): verify mode, class laterals, an arrays PW loads the
        ARRAYS hook and records no mode"""
        ens = self.guard.parent.parent
        (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_CM)
        (ens / "verify-arrays-20261211" / "class_manifest_latredump.py").write_text(STUB_RAISES)
        arrays = self.pw.rename(self.pw.parent / "ensemble-arraysa-laterals-20261211T010000Z")
        self.pw, self.out = arrays, arrays / self.vdir.name / "out"
        self.assertEqual(self.go(pw=arrays, cls="laterals", extra=()), 0, self.so + self.se)
        self.assertNotIn("mode", self.rec)
        self.assertEqual((self.rec["class"], self.rec["class_manifest"]),
                         ("laterals", str(ens / "arrays-a-20261210" / "class_manifest_arrays_a.py")))


class RealLatredump(unittest.TestCase):
    """The real laterals hook and the real verifier, under the guard, on run 3's PW rebuilt from the fetch (products
    are placeholders: the verifier refuses their bytes, so the class is not PASS, but nothing is blocked or changed)."""

    def test_the_real_hook_runs_confined_and_changes_nothing(self):
        import test_class_manifest_latredump as tl  # noqa: E402
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            pw = tl.build_pw(root)
            # the guard and the hook as shipped except their one resolved-PW line (now the /pscratch path, ibu-chi
            # read 1); the arrays hook a byte copy (it prints the verifier's path from its own place); the verifier
            # the real directory, symlinked (it finds the repo by resolving its own path)
            ens = root / "ens"
            (ens / "verify-arrays-20261211").mkdir(parents=True)
            (ens / "arrays-a-20261210").mkdir()
            (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_bytes(
                (PKG.parent / "arrays-a-20261210" / "class_manifest_arrays_a.py").read_bytes())
            (ens / "class-verifier-20261209").symlink_to(PKG.parent / "class-verifier-20261209")
            guard, hook = ens / "verify-arrays-20261211" / "verify_guard.py", ens / "verify-arrays-20261211" / "class_manifest_latredump.py"
            guard.write_bytes(GUARD.read_bytes())
            hook.write_bytes((PKG / "class_manifest_latredump.py").read_bytes())
            point_at(guard, GUARD_LAT_LINE, "LAT_PW_PATH", pw)
            point_at(hook, HOOK_LAT_LINE, "PW_PATH", pw)
            for done in pw.rglob("ensemble_data.done"):
                for rel in json.loads(done.read_text())["products"]:
                    p = done.parent / rel
                    if not p.exists():
                        p.parent.mkdir(parents=True, exist_ok=True)
                        p.write_bytes(b"PLACEHOLDER")
            vdir = pw / "verify-20261211T020000Z"
            vdir.mkdir()
            before = sorted((str(p.relative_to(pw)), p.stat().st_size, p.stat().st_mtime_ns)
                            for p in pw.rglob("*") if vdir not in p.parents and p != vdir)
            try:
                rc, so, se = run_guard(guard, pw, vdir, argv=["--pw", str(pw), "--class", "laterals", "--vdir",
                                                              str(vdir), "--mode", "latredump"])
                rec = json.loads((vdir / "out" / "guard.json").read_text())
                self.assertEqual((rec["mode"], rec["class_manifest_rc"]), ("latredump", 0), so + se)
                self.assertEqual(rec["class_manifest"], str(hook))
                self.assertIsNone(rec["argv_mismatch"], so + se)
                self.assertIsInstance(rec["verifier_rc"], int)
                self.assertNotEqual(rec["verifier_rc"], 0)          # placeholder products are not the class
                self.assertEqual(rec["blocked"], [])
                self.assertTrue(rec["census_unchanged"])
                man = (vdir / "out" / "class-manifest.tsv").read_text()
                self.assertEqual(sum(1 for l in man.splitlines() if l and not l.startswith(("#", "member"))), 10)
                after = sorted((str(p.relative_to(pw)), p.stat().st_size, p.stat().st_mtime_ns)
                               for p in pw.rglob("*") if vdir not in p.parents and p != vdir)
                self.assertEqual(before, after)
            finally:
                unlock(pw)


# ------------------------------------------------------------------------------------------------ roster-139 classes
ENS_REL = Path("docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207")
ROSTER_REL = (ENS_REL / "arrays-a-20261210/tables/rosters/laterals-139.tsv").as_posix()

STUB_RCM = STUB_COMMON + r'''
import hashlib, shlex
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
RVER = HERE.parent / "class-verifier-20261209" / "class_verify_roster139.py"

def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def main(argv=None):
    a = dict(zip(argv[::2], argv[1::2]))
    out, pw = Path(a["--out"]), a["--pw"]
    pr = PLAN.get("cm", {})
    if pr.get("launch"):                               # read_tracked's exact argv, from the HOOK (not the verifier)
        import subprocess
        try:
            subprocess.run(["git", "-C", str(REPO.resolve()), "--literal-pathspecs", "ls-files", "-s", "-z", "--",
                            pr["launch"]], capture_output=True)
        except OSError as exc:
            print(f"hook launch: {exc}", file=sys.stderr)
    man, rep = out / "class-manifest.tsv", out / "class-repeats.tsv"
    for p in (man, rep):
        with open(p, "x") as fh:
            fh.write("# stub\n")
    ms, rs = sha(man), sha(rep)
    r = PLAN["roster"]
    want = ["python3", "-I", "-B", str(RVER), "--kind", "A", "--class", r["key"], "--manifest", str(man),
            "--expect-manifest-sha256", ms, "--root", pw, "--roster-139", str(REPO / r["rel"]),
            "--expect-roster-sha256", r["sha256"], "--definition", "139", "--expect-input-manifest-sha256",
            r["inputs"], "--repeats", str(rep), "--expect-repeats-sha256", rs, "--report", str(out / "class-verify.json")]
    if "--part" in a and not pr.get("part_argv_dropped"):
        want += ["--part", a["--part"], "--expect-part-sha256", a["--expect-part-sha256"]]
    if "argv_edit" in pr:
        i, v = pr["argv_edit"]
        want[i] = v
    said = {"part_sha256": pr.get("part_said", a.get("--expect-part-sha256"))}
    print(json.dumps({"members": 1, "witnesses": 1, "manifest": f"{man}:{ms}", "repeats": f"{rep}:{rs}",
                      **{k: v for k, v in said.items() if v is not None}}))
    print(" ".join(want) if pr.get("plain_join") else shlex.join(want))
    return 0
'''

STUB_RVER = STUB_COMMON + r'''
import subprocess
HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
if PLAN.get("rver", {}).get("launch_at_import"):
    try:                                               # read_tracked's exact (admitted) argv, but while loading
        subprocess.run(["git", "-C", str(REPO.resolve()), "--literal-pathspecs", "ls-files", "-s", "-z", "--",
                        PLAN["rver"]["launch_at_import"]], capture_output=True)
    except OSError as exc:
        print(f"import launch: {exc}", file=sys.stderr)

def _env(k, v, raw):
    if raw:                                            # os.environ's mapping only: no os.putenv/os.unsetenv event
        if v is None:
            os.environ._data.pop(os.environ.encodekey(k), None)
        else:
            os.environ._data[os.environ.encodekey(k)] = os.environ.encodevalue(v)
    elif v is None:
        os.environ.pop(k, None)
    else:
        os.environ[k] = v

def main(argv=None):
    a = dict(zip(argv[::2], argv[1::2]))
    out = Path(a["--report"]).parent
    pr = PLAN.get("rver", {})
    rel = Path(a["--roster-139"]).relative_to(REPO).as_posix()
    note(out, "path-env", os.environ.get("PATH", ""))
    for c in pr.get("calls", [{}]):
        args = ["git", "-C", str(REPO.resolve()), "--literal-pathspecs", "ls-files", "-s", "-z", "--", rel]
        if "argv_drop" in c:
            del args[c["argv_drop"]]
        kw = {"capture_output": True}
        if c.get("cwd"):
            kw["cwd"] = "/"
        if c.get("executable"):
            kw["executable"] = c["executable"]
        if c.get("env"):
            kw["env"] = dict(os.environ)
        try:
            if c.get("path"):
                _env("PATH", c["path"], c.get("raw"))
            if c.get("unset"):
                _env(c["unset"], None, c.get("raw"))
            for k, v in c.get("setenv", {}).items():
                _env(k, v, c.get("raw"))
            if c.get("putenv"):
                k, v = c["putenv"]
                os.putenv(*((k.encode(), v.encode()) if c.get("bytes") else (k, v)))
            if c.get("unsetenv"):
                os.unsetenv(c["unsetenv"])
        except OSError as exc:
            print(f"env change refused: {exc}", file=sys.stderr)
        if c.get("strsub"):
            S = type("S", (str,), {})
            args = args[:1] + [S(x) for x in args[1:]]  # args[0] stays a plain str: only the argv type check refuses
        if c.get("addhook"):
            try:
                sys.addaudithook(lambda ev, ar: None)
            except Exception as exc:
                print(f"addaudithook: {exc}", file=sys.stderr)
        try:
            r = subprocess.run(args, **kw)
        except OSError as exc:
            print(f"launch refused: {exc}", file=sys.stderr)
            return 2
        note(out, "git-out", r.stdout.decode(errors="replace"))
        if r.returncode != 0:
            return 2                                   # read_tracked's refusal path
    if pr.get("pause"):
        note(out, "ready", "1")
        wait_for(Path(out) / "go")
    with open(a["--report"], "x") as fh:
        fh.write("{}\n")
    return pr.get("rc", 0)
'''


# KI 173: a commit starts `git maintenance run --auto` (detached on newer git, maintenance.autoDetach), whose
# objects/maintenance.lock could vanish under tearDown's unlock() walk (FileNotFoundError, seen on CI #2395, #2398).
# The fixture's git never starts it; gc.auto=0 covers a git old enough to run `gc --auto` directly.
GIT_NO_AUTO = ("-c", "maintenance.auto=false", "-c", "gc.auto=0")


def git(repo, *args, trace=None):
    env = {"PATH": "/usr/bin:/bin", "HOME": "/nonexistent", "GIT_CONFIG_NOSYSTEM": "1"}
    if trace is not None:
        env["GIT_TRACE"] = str(trace)
    return subprocess.run(["git", "-C", str(repo), *GIT_NO_AUTO, "-c", "user.name=t", "-c", "user.email=t@t.invalid",
                           *args], check=True, capture_output=True, env=env)


class FixtureGitStop(unittest.TestCase):
    """KI 173 STOP tests: the fixture clone's git starts no background maintenance, and unlock() survives an entry
    that disappears while it walks (either alone would have stopped the RealRosterLaunch tearDown ERROR)."""

    def test_a_fixture_commit_starts_no_auto_maintenance(self):
        with tempfile.TemporaryDirectory() as d:
            repo, trace = Path(d) / "r", Path(d) / "trace.txt"
            repo.mkdir()
            git(repo, "init", "-q")
            (repo / "a").write_text("a\n")
            git(repo, "add", "a")
            git(repo, "commit", "-q", "-m", "x", trace=trace)
            t = trace.read_text()
            self.assertIn("commit", t)                            # the trace was written: the check has power
            self.assertNotIn("maintenance", t)
            self.assertNotIn("gc --auto", t)
            self.assertFalse((repo / ".git" / "objects" / "maintenance.lock").exists())

    def test_unlock_skips_an_entry_that_vanishes_during_the_walk(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "t"
            root.mkdir()
            (root / "kept").write_text("k")
            (root / "kept").chmod(0o400)
            real_walk = os.walk

            def walk(top, *a, **k):                               # the walk lists a lock that is gone by the lstat
                for t, dirs, files in real_walk(top, *a, **k):
                    yield t, dirs, ["maintenance.lock"] + files
            orig, os.walk = os.walk, walk
            try:
                unlock(root)
            finally:
                os.walk = orig
            self.assertEqual(stat.S_IMODE((root / "kept").stat().st_mode) & 0o200, 0o200)


class RosterSandbox(unittest.TestCase):
    """DIR-RULING-GUARD-ONE-GIT-LAUNCH-1218 on the guard's real bytes: a roster-keyed class (laterals139) in a sandbox
    CLONE (a real `git init` whose root is the guard's ENS.parents[5]), with stub callees. The roster verifier stub
    makes read_tracked's exact call; plan keys vary it."""
    CLS, KEY = "laterals139", "laterals"

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name).resolve()
        self.repo = self.t / "repo"
        ens = self.repo / ENS_REL
        for d in ("verify-arrays-20261211", "arrays-a-20261210/tables/rosters", "class-verifier-20261209"):
            (ens / d).mkdir(parents=True)
        self.guard = ens / "verify-arrays-20261211" / "verify_guard.py"
        self.guard.write_bytes(GUARD.read_bytes())
        (ens / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_RCM)
        (ens / "class-verifier-20261209" / "class_verify_roster139.py").write_text(STUB_RVER)
        (ens / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_VER)
        roster = self.repo / ROSTER_REL
        roster.write_bytes(b"# ensemble-roster/1\nstub\n")
        git(self.repo, "init", "-q")
        git(self.repo, "add", ROSTER_REL)
        git(self.repo, "commit", "-q", "-m", "roster")
        self.pw = self.t / f"ensemble-arraysa-{self.CLS}-20261211T010000Z"
        (self.pw / "main" / "task-0").mkdir(parents=True)
        (self.pw / "main" / "task-0" / "x.npz").write_bytes(b"X")
        self.table = {"class": self.CLS, "definition": {"def": "139"},
                      "roster": {"path": ROSTER_REL, "sha256": sha256b(roster.read_bytes())},
                      "input_manifest": {"path": "inputs-139.json", "sha256": sha256b(b"inputs")}}
        self.write_table()
        self.vdir = self.pw / "verify-20261211T020000Z"
        self.vdir.mkdir()
        self.out = self.vdir / "out"
        self.plan_path = self.t / "plan.json"

    def write_table(self):
        traw = json.dumps(self.table).encode()
        (self.t / "table.json").write_bytes(traw)
        (self.pw / "preflight").mkdir(exist_ok=True)
        (self.pw / "preflight" / "preflight.json").write_text(json.dumps(
            {"pass": "preflight", "pass_all": True, "class": self.CLS,
             "table": {"path": str(self.t / "table.json"), "sha256": sha256b(traw)}}))

    def tearDown(self):
        unlock(self.t)
        self.tmp.cleanup()

    def go(self, during=None, **kw):
        doc = {"product": str(self.pw / "main" / "task-0" / "x.npz"), "product_npy": "/nonexistent.npy",
               "out": str(self.out), "pw": str(self.pw),
               "roster": {"rel": ROSTER_REL, "sha256": self.table["roster"].get("sha256"),
                          "inputs": self.table["input_manifest"].get("sha256"), "key": self.KEY}}
        path = kw.pop("path", "/usr/bin:/bin")
        extra_env, timeout = kw.pop("extra_env", None), kw.pop("timeout", 120)
        doc.update(kw)
        self.plan_path.write_text(json.dumps(doc))
        self.rc, self.so, self.se = run_guard(self.guard, self.pw, self.vdir, self.plan_path, cls=self.CLS,
                                              during=during, path=path, extra_env=extra_env, timeout=timeout)
        gj = self.out / "guard.json"
        self.rec = json.loads(gj.read_text()) if gj.is_file() else None
        return self.rc

    def test_the_one_git_launch_is_admitted_and_recorded(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        g = self.rec["git_launch"]
        self.assertEqual(g["git"], os.path.realpath("/usr/bin/git"))
        self.assertEqual(g["argv"], ["git", "-C", str(self.repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--",
                                     ROSTER_REL])
        self.assertEqual(len(g["admitted"]), 1, g)
        self.assertEqual((g["attempts"], g["confirmed"]), (1, True), g)
        self.assertEqual(g["env"], {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1",
                                    "GIT_CONFIG_GLOBAL": os.devnull})
        [run] = g["runs"]
        out = (self.out / "git-out").read_bytes()
        self.assertEqual((run["rc"], run["stdout_bytes"], run["stderr_bytes"]), (0, len(out), 0))
        self.assertIn(ROSTER_REL.encode(), out)                   # the child really listed the tracked roster
        self.assertEqual((self.out / "path-env").read_text(), os.path.dirname(g["git_found"]))   # one place to look
        self.assertTrue(g["clone_unchanged"])
        self.assertEqual(g["clone_before"], g["clone_after"])
        self.assertEqual(self.rec["verifier"], str(self.guard.parent.parent / "class-verifier-20261209" /
                                                   "class_verify_roster139.py"))
        self.assertEqual((self.rec["blocked"], self.rec["exit"], self.rec["verdict"]), ([], 0, "PASS"))

    def test_any_other_launch_is_refused(self):
        fake = "@FAKE@"                                  # made inside each case's sandbox (tearDown removes it)
        P, PUT, UNSET, HOOK = "subprocess.Popen", "os.putenv", "os.unsetenv", "sys.addaudithook"
        cases = {  # why: (the stub's calls, the event the guard must block, the launches it admits)
            "an argv without -z": ([{"argv_drop": 6}], P, 0),
            "a second launch": ([{}, {}], P, 1),
            "an explicit executable": ([{"executable": "/usr/bin/git"}], P, 0),
            "a cwd": ([{"cwd": True}], P, 0),
            "an env": ([{"env": True}], P, 0),
            # read r139-2: a change through os.environ is refused at os.putenv/os.unsetenv (the launch then goes on);
            # one in os.environ's mapping alone (no event) is refused at the launch
            "another git first on PATH": ([{"path": f"{fake}:/usr/bin:/bin"}], PUT, 1),    # a real executable git
            "another git first on os.environ's PATH alone": ([{"path": f"{fake}:/usr/bin:/bin", "raw": True}], P, 0),
            "GIT_OPTIONAL_LOCKS unset": ([{"unset": "GIT_OPTIONAL_LOCKS"}], UNSET, 1),
            "GIT_OPTIONAL_LOCKS unset in os.environ alone": ([{"unset": "GIT_OPTIONAL_LOCKS", "raw": True}], P, 0),
            "GIT_CONFIG_GLOBAL unset in os.environ alone": ([{"unset": "GIT_CONFIG_GLOBAL", "raw": True}], P, 0),
            "GIT_INDEX_FILE set after setup": ([{"setenv": {"GIT_INDEX_FILE": "/nonexistent/index"}}], PUT, 1),
            "GIT_INDEX_FILE set in os.environ alone": ([{"setenv": {"GIT_INDEX_FILE": "/nonexistent/index"},
                                                         "raw": True}], P, 0),
            "GIT_DIR set in os.environ alone": ([{"setenv": {"GIT_DIR": "/nonexistent"}, "raw": True}], P, 0),
            "os.putenv of PATH": ([{"putenv": ["PATH", f"{fake}:/usr/bin:/bin"]}], PUT, 1),
            "os.putenv of GIT_DIR, bytes": ([{"putenv": ["GIT_DIR", "/nonexistent"], "bytes": True}], PUT, 1),
            "os.unsetenv of GIT_CONFIG_GLOBAL": ([{"unsetenv": "GIT_CONFIG_GLOBAL"}], UNSET, 1),
            "an argv of str subclasses": ([{"strsub": True}], P, 0),
            "an audit hook added first": ([{"addhook": True}], HOOK, 1),
        }
        for why, (calls, want, n_admitted) in cases.items():
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                fb = self.t / "fakebin"
                fb.mkdir()
                (fb / "git").write_text("#!/bin/sh\nexit 0\n")
                (fb / "git").chmod(0o755)
                calls = json.loads(json.dumps(calls).replace(fake, str(fb)))
                self.go(rver={"calls": calls})
                self.assertEqual(self.rc, 4, f"{why}: {self.so}{self.se}")
                self.assertTrue(any(b.startswith(want + " ") for b in self.rec["blocked"]), self.rec["blocked"])
                self.assertEqual(self.rec["verdict"], "NOT PASS")
                self.assertEqual(len(self.rec["git_launch"]["admitted"]), n_admitted, self.rec["blocked"])
                if why == "a second launch":                  # the permit test refuses it: one attempt (read r139-3)
                    self.assertEqual(self.rec["git_launch"]["attempts"], 1, self.rec["git_launch"])

    def test_a_concurrent_second_attempt_is_refused(self):
        # read r139-1 #10: two threads can both pass the permit test before either appends. In process, on the
        # sandbox's guard, with an attempt list that always tests empty (both threads past the test): the second
        # attempt is refused, so at most one launch is admitted
        import importlib.util
        spec = importlib.util.spec_from_file_location("vg_race_probe", self.guard)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        class PastTheTest(list):
            def __bool__(self):
                return False
        argv = ["git", "-C", str(self.repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--", ROSTER_REL]
        mod.GIT_ALLOW.append({"git": os.path.realpath(shutil.which("git")), "argv": argv})
        mod.GIT_PHASE.append(1)
        mod.GIT_SEEN = PastTheTest()
        with git_env_only(mod.GIT_ENV):
            mod.hook("subprocess.Popen", ("git", argv, None, None))          # the first: admitted
            with self.assertRaises(PermissionError):
                mod.hook("subprocess.Popen", ("git", argv, None, None))      # the second, exactly the same: refused
        self.assertEqual(len(mod.GIT_ADMITTED), 1)
        self.assertTrue(mod.BLOCKED and "a concurrent launch attempt" in mod.BLOCKED[0], mod.BLOCKED)

    def test_a_name_installed_after_setup_refuses_the_launch(self):
        # read r139-3: setup lists .git's names first; a commondir created after that list is refused at the launch
        import importlib.util
        spec = importlib.util.spec_from_file_location("vg_late_probe", self.guard)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        argv = ["git", "-C", str(self.repo), "--literal-pathspecs", "ls-files", "-s", "-z", "--", ROSTER_REL]
        mod.GIT_ALLOW.append({"git": os.path.realpath(shutil.which("git")), "argv": argv})
        mod.GIT_PHASE.append(1)
        (self.repo / ".git" / "commondir").write_text("/tmp\n")
        with git_env_only(mod.GIT_ENV):
            with self.assertRaises(PermissionError):
                mod.hook("subprocess.Popen", ("git", argv, None, None))
        self.assertEqual(mod.GIT_ADMITTED, [])
        self.assertTrue(mod.BLOCKED and "gained ['commondir']" in mod.BLOCKED[0], mod.BLOCKED)

    def test_the_child_receives_exactly_the_guards_git_environment(self):
        # read r139-1 #10: an independent check of what git itself inherited (not the guard's record, not
        # os.environ): a wrapper found first on PATH writes its own environment, then runs the system git
        fb = self.t / "envbin"
        fb.mkdir()
        dump = self.t / "child-env"
        (fb / "git").write_text(f'#!/bin/sh\n/usr/bin/env > "{dump}"\nexec /usr/bin/git "$@"\n')
        (fb / "git").chmod(0o755)
        self.assertEqual(self.go(path=f"{fb}:/usr/bin:/bin"), 0, self.so + self.se)
        env = dict(x.split("=", 1) for x in dump.read_text().splitlines() if x.startswith(("GIT_", "PATH=")))
        self.assertEqual(env, {"GIT_OPTIONAL_LOCKS": "0", "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
                               "PATH": str(fb)})

    def test_a_callee_may_set_other_variables(self):
        # read r139-2: only GIT_* and PATH are refused at os.putenv/os.unsetenv
        self.assertEqual(self.go(rver={"calls": [{"setenv": {"VG_OTHER": "1"}}]}), 0, self.so + self.se)
        self.assertEqual(self.rec["blocked"], [])

    def test_a_launch_while_the_callees_load_is_refused(self):
        # the exact admitted argv, launched at import: only the LOADING condition can refuse it (main makes no call)
        self.go(rver={"launch_at_import": ROSTER_REL, "calls": []})
        self.assertEqual(self.rc, 4, self.so + self.se)
        self.assertTrue(any("subprocess.Popen" in b and "ls-files" in b for b in self.rec["blocked"]),
                        self.rec["blocked"])
        self.assertEqual(self.rec["git_launch"]["admitted"], [])

    def test_a_launch_before_the_verifier_runs_is_refused(self):
        # read r139-1 B1: the exact admitted argv, from class_manifest's main (after loading, before the verifier):
        # only the verifier phase can refuse it, and the verifier's own launch then has no permit either
        self.go(cm={"launch": ROSTER_REL}, rver={"calls": []})
        self.assertEqual(self.rc, 4, self.so + self.se)
        self.assertTrue(any("subprocess.Popen" in b and "ls-files" in b for b in self.rec["blocked"]),
                        self.rec["blocked"])
        self.assertEqual(self.rec["git_launch"]["admitted"], [])

    def test_a_verifier_that_passes_without_the_launch_is_not_a_pass(self):
        # read r139-1 B1: verifier rc 0 with no C-PINS launch (no admission, no recorded run) is exit 2
        self.go(rver={"calls": []})
        self.assertEqual(self.rc, 2, self.so + self.se)
        g = self.rec["git_launch"]
        self.assertEqual((self.rec["verifier_rc"], g["admitted"], g["runs"], g["confirmed"]), (0, [], [], False))
        self.assertEqual((self.rec["blocked"], self.rec["verdict"]), ([], "NOT PASS"))

    def test_an_inherited_git_variable_refuses_before_any_callee(self):
        # read r139-1 B4: GIT_INDEX_FILE could select an index holding the pinned blob; any inherited GIT_* refuses
        # read r139-2: GIT_OPTIONAL_LOCKS, GIT_CONFIG_GLOBAL and GIT_CONFIG_NOSYSTEM at values not the guard's
        for var in ("GIT_INDEX_FILE", "GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_TRACE2_EVENT",
                    "GIT_CONFIG_PARAMETERS", "GIT_OPTIONAL_LOCKS", "GIT_CONFIG_GLOBAL", "GIT_CONFIG_NOSYSTEM"):
            with self.subTest(var):
                self.tearDown()
                self.setUp()
                self.plan_path.write_text(json.dumps({"out": str(self.out), "pw": str(self.pw)}))
                rc, so, se = run_guard(self.guard, self.pw, self.vdir, self.plan_path, cls=self.CLS,
                                       extra_env={var: {"GIT_OPTIONAL_LOCKS": "1", "GIT_CONFIG_NOSYSTEM": "0"}.get(
                                           var, str(self.t / "x"))})
                self.assertEqual(rc, 2, so + se)
                self.assertIn(f"the environment already sets ['{var}']", se)
                self.assertFalse(self.out.exists(), "a callee ran")

    def test_the_logins_exported_git_variables_are_accepted(self):
        # read r139-2 BLOCKER: login_verify.sh exports GIT_CONFIG_NOSYSTEM=1 and GIT_CONFIG_GLOBAL=/dev/null for its
        # clone, and sbatch passes them on: at the guard's own values they are accepted
        for env in ({"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null"},
                    {"GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_OPTIONAL_LOCKS": "0"}):
            with self.subTest(sorted(env)):
                self.tearDown()
                self.setUp()
                self.assertEqual(self.go(extra_env=env), 0, self.so + self.se)
                self.assertTrue(self.rec["git_launch"]["confirmed"])

    def test_a_config_changed_during_setup_refuses(self):
        # read r139-2: the config scan reads the bytes the baseline hashed. In process, on the sandbox's guard: the
        # baseline reports another config digest, as if the file changed after it was hashed
        import importlib.util
        spec = importlib.util.spec_from_file_location("vg_setup_probe", self.guard)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        real = mod.clone_state

        def moved():
            s = real()
            s["config_sha256"] = "0" * 64
            return s
        mod.clone_state = moved
        with git_env_only(None):
            with self.assertRaises(mod.Refused) as cm:
                mod.git_setup(self.pw, self.CLS)
        self.assertIn("the clone's .git/config changed during setup", str(cm.exception))

    def test_a_fifo_in_the_clone_refuses_without_blocking(self):
        # read r139-2: a FIFO in place of .git/index opens at once (non-blocking) and is refused
        idx = self.repo / ".git" / "index"
        idx.unlink()
        os.mkfifo(idx)
        self.go(timeout=60)
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertIn("is not a regular file", self.se)
        self.assertFalse(self.out.exists(), "a callee ran")

    def test_a_clone_config_the_guard_cannot_fully_read_refuses(self):
        # read r139-1 M5: a BOM before an include header; worktree keys; a second config or a common dir
        cases = {"a BOM, then [include]": (b"\xef\xbb\xbf[include]\n\tpath = /tmp/x\n", None, "byte-order mark"),
                 "core.worktree": (b"[core]\n\tworktree = /tmp\n", None, "'worktree'"),
                 "extensions.worktreeConfig": (b"[extensions]\n\tworktreeConfig = true\n", None, "'worktree'"),
                 "a config.worktree file": (None, "config.worktree", "a config or common dir"),
                 "a commondir file": (None, "commondir", "a config or common dir")}
        for why, (cfg, name, said) in cases.items():
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                c = self.repo / ".git" / "config"
                if cfg is not None:
                    c.write_bytes(cfg + c.read_bytes() if cfg.startswith(b"\xef") else c.read_bytes() + cfg)
                if name:
                    (self.repo / ".git" / name).write_text("x\n")
                self.go()
                self.assertEqual(self.rc, 2, self.so + self.se)
                self.assertIn(said, self.se)
                self.assertFalse(self.out.exists(), "a callee ran")

    def test_a_clone_config_that_can_run_code_refuses_before_any_callee(self):
        for line in ("[core]\n\tfsmonitor = true\n", "[core]\n\thooksPath = /tmp/h\n", "[alias]\n\tls-files = !sh\n",
                     "[include]\n\tpath = /tmp/x\n", '[includeIf "gitdir:/"]\n\tpath = /tmp/x\n',
                     "[CORE]\n\tFSMonitor = /bin/sh\n",
                     # read r139-3: git reads a header right after another's ']' (or a form feed) on the same line
                     "[core] [include]\n\tpath = /tmp/x\n", '[remote "x"]\x0c[alias]\n\tls-files = !sh\n'):
            with self.subTest(line):
                self.tearDown()
                self.setUp()
                with open(self.repo / ".git" / "config", "a") as fh:
                    fh.write(line)
                self.go()
                self.assertEqual(self.rc, 2, self.so + self.se)
                self.assertIn("refused before the one git launch", self.se)
                self.assertFalse(self.out.exists(), "a callee ran")

    def test_a_changed_clone_is_a_stop(self):
        def touch_index():
            if wait_for_file(self.out / "ready"):
                idx = self.repo / ".git" / "index"
                os.utime(idx, ns=(os.lstat(idx).st_atime_ns, os.lstat(idx).st_mtime_ns + 10**9))
            (self.out / "go").write_text("1")

        def add_name():
            if wait_for_file(self.out / "ready"):
                (self.repo / ".git" / "planted").write_text("x")
            (self.out / "go").write_text("1")
        def rewrite_index_keep_mtime():
            if wait_for_file(self.out / "ready"):
                idx = self.repo / ".git" / "index"
                st = os.lstat(idx)
                idx.write_bytes(idx.read_bytes() + b"\0")
                os.utime(idx, ns=(st.st_atime_ns, st.st_mtime_ns))
            (self.out / "go").write_text("1")
        def edit(name):
            def fn():
                if wait_for_file(self.out / "ready"):
                    with open(self.repo / ".git" / name, "a") as fh:
                        fh.write("\n" if name == "HEAD" else "# planted\n")
                (self.out / "go").write_text("1")
            return fn
        for why, fn in (("the index mtime", touch_index), ("a new name in .git", add_name),
                        ("the index bytes, mtime restored", rewrite_index_keep_mtime),
                        ("the config bytes", edit("config")), ("the HEAD bytes", edit("HEAD"))):
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                self.go(rver={"pause": True}, during=fn)
                self.assertEqual(self.rc, 5, self.so + self.se)
                self.assertFalse(self.rec["git_launch"]["clone_unchanged"])
                self.assertTrue(self.rec["census_unchanged"] is False)

    def test_a_failing_child_is_recorded_and_refused(self):
        (self.repo / ".git" / "index").write_bytes(b"not an index")   # git ls-files: fatal, rc 128
        self.go()
        self.assertEqual(self.rc, 2, self.so + self.se)
        [run] = self.rec["git_launch"]["runs"]
        self.assertNotEqual(run["rc"], 0)
        self.assertGreater(run["stderr_bytes"], 0)
        self.assertEqual(self.rec["verifier_rc"], 2)
        self.assertTrue(self.rec["git_launch"]["clone_unchanged"])

    def test_the_argv_must_be_the_guards_own(self):
        cases = {"another roster": {"argv_edit": [15, str(self.repo / "x.tsv")]},
                 "another class": {"argv_edit": [7, "universes"]},
                 "no --kind A": {"argv_edit": [5, "B"]}}
        for why, cm in cases.items():
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                self.go(cm=cm)
                self.assertEqual(self.rc, 2, self.so + self.se)
                self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")
                self.assertEqual(self.rec["git_launch"]["admitted"], [])

    def test_a_bad_table_refuses_before_the_hook(self):
        path_said, def_said, sha_said = "is not a plain path", "at definition 139", "has no sha256"
        d = "/".join(ROSTER_REL.split("/")[:-1])
        for why, (edit, said) in {
                "definition 135": (lambda t: t.__setitem__("definition", {"def": "135"}), def_said),
                "a .. roster path": (lambda t: t["roster"].__setitem__("path", ROSTER_REL + "/../../x.tsv"), path_said),
                "a ./ roster path": (lambda t: t["roster"].__setitem__("path", d + "/./" + ROSTER_REL.split("/")[-1]),
                                     path_said),
                "a // roster path": (lambda t: t["roster"].__setitem__("path", d + "//" + ROSTER_REL.split("/")[-1]),
                                     path_said),
                "another class": (lambda t: t.__setitem__("class", "periods139"), def_said),
                "an absolute roster path": (lambda t: t["roster"].__setitem__("path", "/" + ROSTER_REL), path_said),
                # only the path pattern refuses these two (A' at 3f76f2a2: roster-pins-rel-regex-dropped survived)
                "a roster path outside docs/orchestration/state": (
                    lambda t: t["roster"].__setitem__("path", "nd-unfolding/ensemble/x.tsv"), path_said),
                "a roster path that is not a .tsv": (
                    lambda t: t["roster"].__setitem__("path", ROSTER_REL[:-len(".tsv")] + ".txt"), path_said),
                "a roster digest not hex": (lambda t: t["roster"].__setitem__("sha256", "r" * 64), sha_said),
                "a roster digest as a JSON number": (lambda t: t["roster"].__setitem__("sha256", int("1" * 64)),
                                                     sha_said),
                "no input digest": (lambda t: t["input_manifest"].pop("sha256"), sha_said),
                "no definition": (lambda t: t.pop("definition"), def_said)}.items():
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                edit(self.table)
                self.write_table()
                self.go()
                self.assertEqual(self.rc, 2, self.so + self.se)
                self.assertIn(said, self.se)
                self.assertFalse(self.out.exists())

    def test_a_table_that_is_not_an_object_or_is_a_symlink_refuses(self):
        # read r139-1 MINOR 9: a hash-matching JSON list; a table reached through a symlink (the hook refuses both)
        for why in ("a JSON list", "a symlinked table"):
            with self.subTest(why):
                self.tearDown()
                self.setUp()
                if why == "a JSON list":
                    traw = b"[1, 2]"
                    (self.t / "table.json").write_bytes(traw)
                else:
                    traw = (self.t / "table.json").read_bytes()
                    (self.t / "real-table.json").write_bytes(traw)
                    (self.t / "table.json").unlink()
                    os.symlink(self.t / "real-table.json", self.t / "table.json")
                (self.pw / "preflight" / "preflight.json").write_text(json.dumps(
                    {"pass": "preflight", "pass_all": True, "class": self.CLS,
                     "table": {"path": str(self.t / "table.json"), "sha256": sha256b(traw)}}))
                self.go()
                self.assertEqual(self.rc, 2, self.so + self.se)
                self.assertIn("STOP", self.so + self.se)
                self.assertNotIn("Traceback", self.se)
                self.assertFalse(self.out.exists())

    def test_a_table_not_at_the_preflights_digest_refuses(self):
        pre = json.loads((self.pw / "preflight" / "preflight.json").read_text())
        pre["table"]["sha256"] = "0" * 64
        (self.pw / "preflight" / "preflight.json").write_text(json.dumps(pre))
        self.go()
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertIn("not at its sha256", self.se)
        self.assertFalse(self.out.exists())

    def test_a_git_found_by_a_relative_path_refuses(self):
        rel = self.t / "relbin"
        rel.mkdir()
        os.symlink("/usr/bin/git", rel / "git")
        self.go(path="relbin:/usr/bin:/bin")                     # run_guard's cwd is the PW's parent, self.t
        self.assertEqual(self.rc, 2, self.so + self.se)
        self.assertIn("not on PATH as an absolute path", self.se)
        self.assertFalse(self.out.exists())

    def test_a_non_roster_class_still_refuses_every_launch(self):
        """universes (a release class) gets no admission: GIT_ALLOW stays empty, and the stub's launch is refused"""
        pw = self.t / "ensemble-arraysa-universes-20261211T010000Z"
        (pw / "main").mkdir(parents=True)
        vdir = pw / "verify-20261211T020000Z"
        vdir.mkdir()
        (self.guard.parent.parent / "arrays-a-20261210" / "class_manifest_arrays_a.py").write_text(STUB_CM)
        (self.guard.parent.parent / "class-verifier-20261209" / "ensemble_class_verify.py").write_text(STUB_VER)
        plan = self.t / "plan2.json"
        plan.write_text(json.dumps({"product": str(pw / "p"), "product_npy": "/x.npy", "out": str(vdir / "out"),
                                    "pw": str(pw), "acts": [{"op": "subprocess", "stage": "ver"}]}))
        rc, so, se = run_guard(self.guard, pw, vdir, plan, cls="universes")
        rec = json.loads((vdir / "out" / "guard.json").read_text())
        self.assertEqual(rc, 4, so + se)
        self.assertIsNone(rec["git_launch"])
        self.assertTrue(any("subprocess.Popen" in b for b in rec["blocked"]))

    def test_the_guard_and_the_hook_name_the_same_classes(self):
        import importlib.util as ilu
        spec = ilu.spec_from_file_location("cm_real", ENS / "arrays-a-20261210" / "class_manifest_arrays_a.py")
        cm = ilu.module_from_spec(spec)
        spec.loader.exec_module(cm)
        src = GUARD.read_text()
        start = src.index("ROSTER_CLASSES = {")
        guard_map = eval(src[start + len("ROSTER_CLASSES = "):src.index("}", start) + 1])   # a literal dict
        self.assertEqual(guard_map, cm.ROSTER_CLASSES)


class RosterSandboxSpacedKey(RosterSandbox):
    """The admitted launch again with setA139 (--class "C_stat set A"): the printed line is shlex.join, which a plain
    join would not equal."""
    CLS, KEY = "setA139", "C_stat set A"
    test_any_other_launch_is_refused = test_a_launch_while_the_callees_load_is_refused = None
    test_a_changed_clone_is_a_stop = test_a_failing_child_is_recorded_and_refused = None
    test_a_clone_config_that_can_run_code_refuses_before_any_callee = test_the_argv_must_be_the_guards_own = None
    test_a_bad_table_refuses_before_the_hook = test_a_non_roster_class_still_refuses_every_launch = None
    test_a_launch_before_the_verifier_runs_is_refused = test_a_verifier_that_passes_without_the_launch_is_not_a_pass = None
    test_an_inherited_git_variable_refuses_before_any_callee = None
    test_a_clone_config_the_guard_cannot_fully_read_refuses = None
    test_a_table_that_is_not_an_object_or_is_a_symlink_refuses = None
    test_the_guard_and_the_hook_name_the_same_classes = test_a_table_not_at_the_preflights_digest_refuses = None
    test_a_git_found_by_a_relative_path_refuses = None
    test_a_callee_may_set_other_variables = test_the_logins_exported_git_variables_are_accepted = None
    test_a_config_changed_during_setup_refuses = test_a_fifo_in_the_clone_refuses_without_blocking = None
    test_a_concurrent_second_attempt_is_refused = test_the_child_receives_exactly_the_guards_git_environment = None
    test_a_name_installed_after_setup_refuses_the_launch = None

    def test_the_line_is_shell_quoted(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        self.assertIn("--class 'C_stat set A'", self.so)


class PartSandbox(RosterSandbox):
    """PERIODS-PARTS-1222: a run-period class is verified as one part, with the part file committed beside the guard, or
    not at all. The refusals come before the write lock."""
    CLS, KEY, OTHER = "periods139", "C_PL,5D", "periods139r"
    locals().update({n: None for n in dir(RosterSandbox) if n.startswith("test_")})

    def setUp(self):
        super().setUp()
        self.part = self.guard.parent / "parts" / f"{self.CLS}.json"
        self.part.parent.mkdir()
        (self.part.parent / f"{self.OTHER}.json").write_bytes(b'{"the other": "part"}\n')
        self.part.write_bytes(b'{"a": "part"}\n')

    def stopped_before_the_lock(self, said):
        self.assertEqual(self.go(), 2, self.so + self.se)
        self.assertIn(said, self.so + self.se)
        self.assertFalse(self.out.exists())
        self.assertTrue(os.stat(self.pw / "main" / "task-0" / "x.npz").st_mode & 0o200)

    def test_both_programs_get_the_committed_part_and_the_record_names_it(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        want = {"path": str(self.part), "sha256": sha256b(self.part.read_bytes())}
        self.assertEqual(self.rec["part"], want)
        self.assertIn(f"--part {want['path']} --expect-part-sha256 {want['sha256']}", self.so)

    def test_no_part_file_or_a_linked_one_refuses(self):
        real = self.t / "elsewhere.json"
        self.part.rename(real)
        self.stopped_before_the_lock("the part file ")
        self.part.symlink_to(real)
        self.stopped_before_the_lock("the part file ")

    def test_a_hook_that_leaves_the_part_out_is_a_mismatch(self):
        self.assertEqual(self.go(cm={"part_argv_dropped": True}), 2, self.so + self.se)
        self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")

    def test_a_hook_that_names_another_part_is_a_mismatch(self):
        self.assertEqual(self.go(cm={"part_said": "0" * 64}), 2, self.so + self.se)
        self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")


class PartSandboxRerun(PartSandbox):
    """The same with the rerun, whose part is its own file, never the centrals'."""
    CLS, OTHER = "periods139r", "periods139"


class PartlessSandbox(RosterSandbox):
    """A part class without an entry in PART_FILES refuses. Both have one now, so the sandbox's guard drops the rerun's."""
    CLS, KEY = "periods139r", "C_PL,5D"
    locals().update({n: None for n in dir(RosterSandbox) if n.startswith("test_")})
    stopped_before_the_lock = PartSandbox.stopped_before_the_lock

    def setUp(self):
        super().setUp()
        src, own = self.guard.read_text(), ', "periods139r": "parts/periods139r.json"}'
        self.assertEqual(src.count(own), 1)
        self.guard.write_text(src.replace(own, "}"))

    def test_a_part_class_without_a_part_file_refuses(self):
        self.stopped_before_the_lock("periods139r is verified only as a part of its class, and it has no part file yet")


class WholeClassTakesNoPart(RosterSandbox):
    locals().update({n: None for n in dir(RosterSandbox) if n.startswith("test_")})

    def test_a_whole_class_run_names_no_part(self):
        self.assertEqual(self.go(), 0, self.so + self.se)
        self.assertNotIn("part", self.rec)

    def test_a_part_said_for_a_whole_class(self):
        self.assertEqual(self.go(cm={"part_said": "0" * 64}), 2, self.so + self.se)
        self.assertEqual(self.rec["verifier_rc"], "argv-mismatch")


class RealRosterLaunch(RosterSandbox):
    """The REAL class_verify_roster139.py, ensemble_class_verify.py and ensemble_common.py (and the real release
    roster and laterals-139 roster), copied at their checkout paths into a sandbox clone, run under the guard: the
    verifier's own read_tracked makes the one git launch, which the guard admits and records. The stub manifest then
    refuses (rc 2), after the launch: this case is about the launch, not a PASS."""
    REAL = (str(ENS_REL / "class-verifier-20261209/class_verify_roster139.py"),
            str(ENS_REL / "class-verifier-20261209/ensemble_class_verify.py"),
            "nd-unfolding/ensemble/ensemble_common.py",
            "docs/orchestration/state/measurement-paper/5d-community-20261024/release-finegrid-20261207/"
            "RELEASE-MANIFEST.tsv",
            ROSTER_REL)

    def setUp(self):
        super().setUp()
        src = ENS.parents[5]
        for rel in self.REAL:
            (self.repo / rel).parent.mkdir(parents=True, exist_ok=True)
            (self.repo / rel).write_bytes((src / rel).read_bytes())
        git(self.repo, "add", ROSTER_REL)
        git(self.repo, "commit", "-q", "-m", "the real roster")
        self.table["roster"]["sha256"] = sha256b((self.repo / ROSTER_REL).read_bytes())
        self.write_table()

    def test_the_real_verifier_makes_the_one_admitted_launch(self):
        self.go()
        g = self.rec["git_launch"]
        self.assertEqual(len(g["admitted"]), 1, (self.rec["blocked"], self.se))
        [run] = g["runs"]
        self.assertEqual(run["rc"], 0)
        self.assertGreater(run["stdout_bytes"], len(ROSTER_REL))        # the stage-0 entry of the real roster
        self.assertEqual(self.rec["blocked"], [])
        self.assertTrue(g["clone_unchanged"])
        self.assertEqual(self.rec["verifier_rc"], 2)                    # the stub manifest, after the launch
        self.assertIn("manifest", self.so + self.se)
        self.assertEqual(self.rc, 2)

    # the stub-only cases do not apply to the real verifier
    test_the_one_git_launch_is_admitted_and_recorded = test_any_other_launch_is_refused = None
    test_a_launch_while_the_callees_load_is_refused = test_a_changed_clone_is_a_stop = None
    test_a_launch_before_the_verifier_runs_is_refused = test_a_verifier_that_passes_without_the_launch_is_not_a_pass = None
    test_a_failing_child_is_recorded_and_refused = test_a_clone_config_that_can_run_code_refuses_before_any_callee = None
    test_the_argv_must_be_the_guards_own = test_a_bad_table_refuses_before_the_hook = None
    test_a_non_roster_class_still_refuses_every_launch = test_the_guard_and_the_hook_name_the_same_classes = None
    test_a_callee_may_set_other_variables = test_the_logins_exported_git_variables_are_accepted = None
    test_a_config_changed_during_setup_refuses = test_a_fifo_in_the_clone_refuses_without_blocking = None
    test_a_concurrent_second_attempt_is_refused = test_the_child_receives_exactly_the_guards_git_environment = None
    test_a_name_installed_after_setup_refuses_the_launch = None


@contextlib.contextmanager
def git_env_only(env):
    """For an in-process guard call: the GIT_* variables exactly env (None: left as they are); afterwards only the
    GIT_* variables and PATH are put back (read r139-3: never a cleared environment)."""
    saved = {k: v for k, v in os.environ.items() if k.startswith("GIT_") or k == "PATH"}
    if env is not None:
        for k in [k for k in os.environ if k.startswith("GIT_")]:
            del os.environ[k]
        os.environ.update(env)
    try:
        yield
    finally:
        for k in [k for k in os.environ if (k.startswith("GIT_") or k == "PATH") and k not in saved]:
            del os.environ[k]
        for k, v in saved.items():
            if os.environ.get(k) != v:
                os.environ[k] = v


def sha256b(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


def wait_for_file(p, secs=60):
    t0 = time.time()
    while not os.path.lexists(p):
        if time.time() - t0 > secs:
            return False
        time.sleep(0.02)
    return True


class ShallowImport(unittest.TestCase):
    """ens-build / director 2026-12-18: CLONE = ENS.parents[5] at import killed the guard (IndexError: 5) in every
    sandbox under a shallow TMPDIR (Linux /tmp). The clone root is resolved only when a roster class needs it."""

    def test_the_guard_imports_from_a_shallow_root_and_its_clone_lookup_refuses(self):
        r = shallow_import(GUARD, "/ens/verify-arrays-20261211/verify_guard.py", "clone_root")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertNotIn("IndexError", r.stderr)
        self.assertIn("REFUSED: no clone root above /ens", r.stdout)


if __name__ == "__main__":
    unittest.main()
