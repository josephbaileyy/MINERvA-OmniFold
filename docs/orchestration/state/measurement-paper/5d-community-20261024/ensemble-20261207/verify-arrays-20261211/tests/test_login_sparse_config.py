#!/usr/bin/env python3
"""The clone login_verify.sh deploys is one verify_guard.py admits (L39's job 63674962, 2026-12-22).

That job stopped on "the clone's .git/config sets 'worktree'": the login's sparse checkout writes a setting and a second
config file that the guard refuses. The guard's tests used a small fixture repo and the sparse tests never called the
guard, so no test joined the two. Here the login's own lines, from its git gate to its last clone check, run under bash
with real git on a real clone of this repo at HEAD, and the guard's own git_setup reads the result. The stops use a
small repo with the same cone.

    python3 -B tests/test_login_sparse_config.py

LOGIN_UNDER_TEST=<file> replaces the login's text (mutants_login_sparse_config.py uses it); nothing else does.
"""
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PKG = Path(__file__).resolve().parents[1]
REPO = PKG.parents[6]
sys.path.insert(0, str(PKG))
import verify_guard as guard  # noqa: E402

LOGIN = Path(os.environ.get("LOGIN_UNDER_TEST") or PKG / "login_verify.sh").read_text()
START, END = "gv=$(git --version) ", "# --- BOUND (written by fill_verify_pins.py"
MOVE = ("# ONE CONFIG FILE", 'rm -- "$CW" || stop "could not remove $CW"\n')
CHECK = ("# what verify_guard.py's git_setup refuses", 'stop "the clone\'s .git has $k"\ndone\n')
SPARSE = "  && git -C \"$W\" -c core.hooksPath=/dev/null checkout --quiet --detach \"$M\" || stop clone\n"
ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")}, **guard.GIT_ENV}


def git(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, env=ENV, capture_output=True, text=True, check=True).stdout


def without(text, block):
    i = text.index(block[0])
    return text[:i] + text[text.index(block[1], i) + len(block[1]):]


class Case(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp(prefix="login-sparse-"))
        cls.addClassCleanup(shutil.rmtree, cls.tmp, True)
        cls.source()

    @classmethod
    def source(cls):
        """A small repo with one file in each cone directory and one outside: the stops need no real tree."""
        src = cls.tmp / "src.git"
        for d in [*(PKG / "deploy-cone.txt").read_text().split(), "2d-unfolding"]:
            (src / d).mkdir(parents=True)
            (src / d / "x").write_text(d)
        git("init", "--quiet", str(src))
        git("add", "-A", cwd=src)
        git("-c", "user.name=t", "-c", "user.email=t@invalid", "commit", "--quiet", "-m", "x", cwd=src)
        cls.m = git("rev-parse", "HEAD", cwd=src).strip()

    def deploy(self, text=LOGIN, plant=""):
        """Run the login's lines. ``plant`` is bash run just after the checkout, on the clone as git left it."""
        self.vdir = Path(tempfile.mkdtemp(prefix="vdir-", dir=self.tmp))
        self.addCleanup(shutil.rmtree, self.vdir, True)
        self.w = self.vdir / "deploy" / "wrapper"
        self.w.parent.mkdir()
        body = text[text.index(START):text.index(END)]
        self.assertEqual(body.count(SPARSE), 1)
        body = body.replace(SPARSE, SPARSE + plant)
        pre = (f'stop() {{ echo "STOP $*"; exit 2; }}\nVDIR={shlex.quote(str(self.vdir))}; W=$VDIR/deploy/wrapper\n'
               f'URL={shlex.quote(str(self.tmp / "src.git"))}; M={self.m}\n')
        r = subprocess.run(["bash", "--noprofile", "--norc", "-c", pre + body + 'echo CHECKS-PASSED\n'], cwd=self.tmp,
                           env=ENV, capture_output=True, text=True, timeout=120)
        self.out = r.stdout + r.stderr
        return r.returncode

    def guard_says(self):
        """'admitted', or the guard's own refusal, from the real git_setup (its table pins aside)."""
        env = {k: v for k, v in ENV.items() if k not in guard.GIT_ENV}
        with mock.patch.object(guard, "clone_root", lambda: self.w), mock.patch.dict(os.environ, env, clear=True), \
                mock.patch.object(guard, "roster_pins", lambda pw, cls: ("x.tsv", "a" * 64, "b" * 64)):
            try:
                guard.git_setup(Path("/nowhere"), "laterals139")
            except guard.Refused as exc:
                return str(exc)
        return "admitted"

    def stops(self, why, **k):
        self.assertEqual(self.deploy(**k), 2, self.out)
        self.assertIn(f"STOP {why}", self.out)
        self.assertNotIn("CHECKS-PASSED", self.out)


class TheGuardAdmitsTheLoginsClone(Case):
    @classmethod
    def source(cls):
        """This repo at HEAD, as the login clones it."""
        cls.m = git("rev-parse", "HEAD", cwd=REPO).strip()
        git("clone", "--quiet", "--bare", "--shared", str(REPO), str(cls.tmp / "src.git"))

    def test_the_deploy_as_shipped(self):
        self.assertEqual(self.deploy(), 0, self.out)
        self.assertTrue(self.out.endswith("CHECKS-PASSED\n"), self.out)
        self.assertEqual(self.guard_says(), "admitted")
        # and it is the same checkout: sparse, on the bound cone, full index, clean at M'
        cfg = self.w / ".git" / "config"
        for k in ("core.sparseCheckout", "core.sparseCheckoutCone"):
            self.assertEqual(git("config", "--file", str(cfg), "--get", k).strip(), "true")
        self.assertEqual(git("config", "--file", str(cfg), "--get", "index.sparse").strip(), "false")
        self.assertEqual(git("sparse-checkout", "list", cwd=self.w), (PKG / "deploy-cone.txt").read_text())
        self.assertEqual(git("status", "--porcelain", cwd=self.w), "")
        self.assertEqual(git("rev-parse", "HEAD", cwd=self.w).strip(), self.m)
        self.assertFalse((self.w / "2d-unfolding").exists(), "not a sparse tree")
        self.assertIn("config.worktree=[core.sparsecheckout=true core.sparsecheckoutcone=true index.sparse=false ]", self.out)

    def test_the_old_lines_make_a_clone_the_guard_refuses(self):
        """L39's failure: the login without this change passes its own checks, and the guard refuses its clone."""
        self.assertEqual(self.deploy(without(without(LOGIN, MOVE), CHECK)), 0, self.out)
        self.assertEqual(self.guard_says(),
                         "the clone's .git/config sets 'worktree': refused before the one git launch")


class TheLoginStopsBeforeAnyJob(Case):
    def test_the_self_check_alone_catches_the_old_clone(self):
        text = without(LOGIN, MOVE).replace('nw=$(grep', 'CF=$W/.git/config\nnw=$(grep')
        self.stops("the clone's .git/config names a worktree on [1] lines", text=text)

    def test_a_worktree_key_left_in_the_config(self):
        for key in ("extensions.worktreeConfigX", "core.WorkTree"):
            with self.subTest(key=key):
                self.stops("the clone's .git/config names a worktree on [1] lines",
                           plant=f'git config --file "$W/.git/config" {key} "$W"\n')

    def test_an_unreadable_config_is_not_a_clean_one(self):
        text = LOGIN.replace('nw=$(grep -ci worktree "$CF")', 'nw=$(grep -ci worktree "$CF.gone")')
        self.assertNotEqual(text, LOGIN)
        self.stops("the clone's .git/config names a worktree on [] lines", text=text)

    def test_a_second_config_or_a_common_dir(self):
        # planted as the last clone command runs, as a later git might write one
        for name, make in (("config.worktree", 'echo x >'), ("config.worktree", "ln -s /nowhere"), ("commondir", "echo . >"),
                           ("commondir", "ln -s /nowhere")):
            with self.subTest(name=name, make=make):
                text = LOGIN.replace("# what verify_guard.py's git_setup refuses", f'{make} "$W/.git/{name}"\n#', 1)
                self.stops(f"the clone's .git has {name}", text=text)

    def test_a_setting_git_did_not_write(self):
        for key in ("core.sparseCheckout", "core.sparseCheckoutCone", "index.sparse"):
            with self.subTest(key=key):
                self.stops(f"the sparse checkout set no {key}\n",
                           plant=f'git config --file "$W/.git/config.worktree" --unset {key}\n')
        self.stops("the sparse checkout set no core.sparseCheckout\n", plant='rm "$W/.git/config.worktree"\n')

    def test_a_step_that_fails(self):
        self.stops("could not unset extensions.worktreeConfig",
                   plant='git config --file "$W/.git/config" --unset extensions.worktreeConfig\n')
        self.stops("could not write core.sparseCheckout to the clone's config", plant='touch "$W/.git/config.lock"\n')
        self.stops("could not remove", text=LOGIN.replace('rm -- "$CW"', 'chmod a-w "$W/.git"; rm -- "$CW"'))
        (self.w / ".git").chmod(0o755)               # or the cleanup leaves the folder behind

    def test_a_sparse_index_still_stops(self):
        self.stops("the clone is not the bound cone, or its index is sparse",
                   plant='git config --file "$W/.git/config.worktree" index.sparse true\n')


if __name__ == "__main__":
    unittest.main()
