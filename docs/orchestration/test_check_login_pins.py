"""Tests of check_login_pins.py: fixture repositories for each rule, and the real repository at HEAD.

    python3 docs/orchestration/test_check_login_pins.py

LOGIN_PINS_REPO names the real repository (default: the one holding this file), so a mutant mirror can test it.
"""
from __future__ import annotations

import hashlib
import io
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import check_login_pins as clp  # noqa: E402

REPO = Path(os.environ.get("LOGIN_PINS_REPO", HERE.parents[1]))
PKG = "pkg/launch-a"
LIST = "docs/orchestration/login-pins.txt"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def git(root, *args, inp=None):
    p = subprocess.run(["git", "-C", str(root), *args], capture_output=True, input=inp)
    if p.returncode:
        raise AssertionError("git %s: %s" % (args, p.stderr.decode()))
    return p.stdout.decode()


class Fixture(unittest.TestCase):
    """A repository with one ACTIVE package: a connect, a login pinning three blobs (two share a basename) and a
    fetch, plus a FROZEN directory."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="lp-")
        self.root = Path(self.tmp.name)
        git(self.root, "init", "-q")
        git(self.root, "config", "user.name", "t")
        git(self.root, "config", "user.email", "t@invalid")
        self.files = {
            "lib/a/x.py": b"print('a')\n",
            "lib/b/x.py": b"print('b')\n",
            "lib/run.py": b"print('run')\n",
            PKG + "/fetch.sh": b"#!/bin/bash\necho fetch\n",
            "old/frozen_login.sh": b"cat > x <<'SUMS'\n" + b"0" * 64 + b"  lib/gone.py\nSUMS\n",
        }
        self.pins = ["lib/a/x.py", "lib/b/x.py", "lib/run.py"]
        self.list_lines = ["ACTIVE %s/connect.sh" % PKG, "FROZEN old/ history"]
        self.write_all()
        self.commit()

    def tearDown(self):
        self.tmp.cleanup()

    def login(self, pins=None, lines=None):
        lines = lines if lines is not None else ["%s  %s" % (sha(self.files[p]), p) for p in (pins or self.pins)]
        return ("#!/bin/bash\ncat > \"$PW/bound.sha256\" <<'SUMS'\n" + "".join(l + "\n" for l in lines)
                + "SUMS\nsha256sum -c \"$PW/bound.sha256\"\n").encode()

    def connect(self, sl=None, sf=None):
        sl = sl or sha(self.files[PKG + "/login.sh"])
        sf = sf or sha(self.files[PKG + "/fetch.sh"])
        return ("#!/bin/bash\nHERE=$(dirname \"$0\")\nSL=$HERE/login.sh\nSF=$HERE/fetch.sh\nSL_SHA=%s\nSF_SHA=%s\n"
                % (sl, sf)).encode()

    def write_all(self, login=None, connect=None):
        """Write every file. A new login is kept until replaced; the connect is re-pinned to the current login and
        fetch unless one is given."""
        if login is not None or PKG + "/login.sh" not in self.files:
            self.files[PKG + "/login.sh"] = login if login is not None else self.login()
        self.files[PKG + "/connect.sh"] = connect if connect is not None else self.connect()
        self.files[LIST] = ("\n".join(["# test list"] + self.list_lines) + "\n").encode()
        for p, b in self.files.items():
            f = self.root / p
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(b)

    def commit(self, msg="c"):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", msg, "--allow-empty")
        return git(self.root, "rev-parse", "HEAD").strip()

    def edit(self, path, data):
        self.files[path] = data
        (self.root / path).parent.mkdir(parents=True, exist_ok=True)
        (self.root / path).write_bytes(data)

    def check(self, rev="HEAD"):
        return clp.run(self.root, rev, LIST)

    def assertFails(self, needle, rev="HEAD"):
        fails, _ = self.check(rev)
        self.assertTrue(any(needle in f for f in fails), "no %r in %s" % (needle, fails))
        return fails


class Rules(Fixture):
    def test_the_clean_fixture_passes(self):
        fails, report = self.check()
        self.assertEqual(fails, [])
        self.assertEqual(report, ["ACTIVE %s/connect.sh: login %s/login.sh, 3 pins" % (PKG, PKG)])

    def test_a_moved_pinned_blob_fails_naming_its_exact_path(self):
        self.edit("lib/run.py", b"print('moved')\n")
        self.commit()
        fails = self.assertFails("STALE lib/run.py")
        self.assertEqual(len(fails), 1, fails)

    def test_same_basename_in_two_directories_is_two_blobs(self):
        self.edit("lib/b/x.py", b"print('b moved')\n")
        self.commit()
        fails = self.assertFails("STALE lib/b/x.py")
        self.assertFalse(any("lib/a/x.py" in f for f in fails), fails)

    def test_same_basename_pins_swapped_between_directories_fail(self):
        a, b = sha(self.files["lib/a/x.py"]), sha(self.files["lib/b/x.py"])
        self.write_all(login=self.login(lines=["%s  lib/a/x.py" % b, "%s  lib/b/x.py" % a,
                                               "%s  lib/run.py" % sha(self.files["lib/run.py"])]))
        self.commit()
        self.assertFails("STALE lib/a/x.py")
        self.assertFails("STALE lib/b/x.py")

    def test_a_stale_login_pin_in_the_connect_fails(self):
        self.write_all(login=self.login() + b"# edited\n", connect=self.connect(sl=sha(self.login())))
        self.commit()
        self.assertFails("STALE SL_SHA")

    def test_a_stale_fetch_pin_in_the_connect_fails(self):
        self.edit(PKG + "/fetch.sh", b"#!/bin/bash\necho edited\n")
        self.commit()
        self.assertFails("STALE SF_SHA")

    def test_a_connect_without_exactly_one_sl_pin_fails(self):
        self.write_all(connect=self.connect() + b"SL_SHA=" + b"1" * 64 + b"\n")
        self.commit()
        self.assertFails("needs exactly one SL=")

    def test_a_pin_of_an_absent_path_fails(self):
        self.write_all(login=self.login(lines=["%s  lib/none.py" % ("2" * 64)]))
        self.commit()
        self.assertFails("pins lib/none.py, which is not a blob")

    def test_a_pin_of_a_symlink_fails(self):
        os.symlink("run.py", self.root / "lib/link.py")
        self.write_all(login=self.login(lines=["%s  lib/link.py" % sha(b"run.py")]))
        self.commit()
        self.assertFails("pins lib/link.py, which is not a blob")

    def test_a_login_without_a_sums_block_fails(self):
        self.write_all(login=b"#!/bin/bash\necho nothing pinned\n")
        self.commit()
        self.assertFails("no SUMS block")

    def test_an_empty_sums_block_fails(self):
        self.write_all(login=self.login(lines=[]))
        self.commit()
        self.assertFails("an empty SUMS block")

    def test_an_unclosed_sums_block_fails(self):
        self.write_all(login=self.login()[:-len(b"SUMS\nsha256sum -c \"$PW/bound.sha256\"\n")])
        self.commit()
        self.assertFails("never closed")

    def test_a_malformed_pin_line_fails(self):
        self.write_all(login=self.login(lines=["%s lib/run.py" % sha(self.files["lib/run.py"])]))
        self.commit()
        self.assertFails("not '<sha256>  <repo path>'")

    def test_a_path_pinned_twice_fails(self):
        line = "%s  lib/run.py" % sha(self.files["lib/run.py"])
        self.write_all(login=self.login(lines=[line, line]))
        self.commit()
        self.assertFails("lib/run.py is pinned twice")


class Coverage(Fixture):
    def test_an_unlisted_connect_script_fails(self):
        self.edit("pkg/launch-b/connect.sh", b"SL=$HERE/l.sh\nSL_SHA=" + b"3" * 64 + b"\n")
        self.commit()
        self.assertFails("pkg/launch-b/connect.sh: a connect script (SL_SHA=) that login-pins.txt does not list")

    def test_an_unlisted_script_with_a_sums_block_fails(self):
        self.edit("pkg/launch-b/login.sh", self.login())
        self.commit()
        self.assertFails("pkg/launch-b/login.sh: holds a SUMS block")

    def test_a_frozen_directory_covers_its_scripts(self):
        fails, _ = self.check()
        self.assertFalse(any("old/" in f for f in fails), fails)
        self.list_lines = ["ACTIVE %s/connect.sh" % PKG]
        self.write_all()
        self.commit()
        self.assertFails("old/frozen_login.sh: holds a SUMS block")

    def test_a_frozen_file_entry_covers_only_that_file(self):
        self.list_lines = ["ACTIVE %s/connect.sh" % PKG, "FROZEN old/frozen_login.sh history"]
        self.edit("old/frozen_login.sh.d/other.sh", self.login())
        self.write_all()
        self.commit()
        fails = self.assertFails("old/frozen_login.sh.d/other.sh: holds a SUMS block")
        self.assertFalse(any(f.startswith("old/frozen_login.sh:") for f in fails), fails)

    def test_an_active_entry_that_is_not_a_blob_fails(self):
        self.list_lines.append("ACTIVE pkg/none/connect.sh")
        self.write_all()
        self.commit()
        self.assertFails("ACTIVE pkg/none/connect.sh is not a blob")

    def test_a_frozen_entry_that_does_not_exist_fails(self):
        self.list_lines += ["FROZEN gone/ removed", "FROZEN gone.sh removed"]
        self.write_all()
        self.commit()
        self.assertFails("FROZEN gone/ holds nothing")
        self.assertFails("FROZEN gone.sh is not at")

    def test_a_path_listed_twice_fails(self):
        self.list_lines.append("FROZEN old/ again")
        self.write_all()
        self.commit()
        self.assertFails("old/ is listed twice")

    def test_a_malformed_list_line_fails(self):
        self.list_lines.append("FROZEN old/x.sh")
        self.write_all()
        self.commit()
        self.assertFails("not 'ACTIVE <connect>' or 'FROZEN <path> <reason>'")

    def test_a_missing_list_fails(self):
        fails, _ = clp.run(self.root, "HEAD", "docs/none.txt")
        self.assertTrue(any("docs/none.txt: not a blob" in f for f in fails), fails)


class Revisions(Fixture):
    def test_the_check_reads_the_commit_not_the_working_tree(self):
        self.edit("lib/run.py", b"print('uncommitted')\n")
        self.assertEqual(self.check()[0], [])
        good = git(self.root, "rev-parse", "HEAD").strip()
        self.commit()
        self.assertFails("STALE lib/run.py")
        self.assertEqual(self.check(good)[0], [])

    def test_main_exits_1_on_a_defect_and_0_when_clean(self):
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(clp.main(["--root", str(self.root), "--list", LIST]), 0)
        self.assertIn("LOGIN-PINS: OK (1 active package(s))", out.getvalue())
        self.edit("lib/a/x.py", b"print('a moved')\n")
        self.commit()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(clp.main(["--root", str(self.root), "--list", LIST]), 1)
        self.assertIn("FAIL %s/login.sh: STALE lib/a/x.py" % PKG, out.getvalue())


FPKG = "pkg/launch-f"


class FilesMode(Fixture):
    """ACTIVE-FILES (the director, 2026-12-17): a connect with no login whose FILES_SHA block pins three blobs (two
    share a basename); the list pins the connect's own sha256."""

    def setUp(self):
        super().setUp()
        self.frows = ["lib/a/x.py", "lib/b/x.py", "lib/run.py"]
        self.put_files()
        self.commit()

    def fconnect(self, rows=None, lines=None, extra=b""):
        lines = lines if lines is not None else ["%s %s" % (sha(self.files[p]), p) for p in (rows or self.frows)]
        body = "\n".join(lines)
        return ('#!/bin/bash\nR=$(git rev-parse --show-toplevel)\nFILES_SHA="%s"\nHOST=h\n' % body).encode() + extra

    def put_files(self, connect=None, pin=None):
        """Write the FILES connect and the list, pinning the connect's sha256 (or the one given)."""
        self.edit(FPKG + "/connect.sh", connect if connect is not None else self.fconnect())
        self.list_lines = ["ACTIVE %s/connect.sh" % PKG, "FROZEN old/ history",
                           "ACTIVE-FILES %s/connect.sh %s" % (FPKG, pin or sha(self.files[FPKG + "/connect.sh"]))]
        self.write_all()

    def test_the_clean_files_fixture_passes(self):
        fails, report = self.check()
        self.assertEqual(fails, [])
        self.assertEqual(report[-1], "ACTIVE-FILES %s/connect.sh: connect %s, 3 FILES_SHA pins"
                         % (FPKG, sha(self.files[FPKG + "/connect.sh"])[:12]))

    def test_every_row_is_checked_by_its_exact_path(self):
        for p in self.frows:
            self.edit(p, self.files[p] + b"# moved\n")
        self.write_all(login=self.login())                       # the SL package re-pinned: only FILES rows fail
        self.commit()
        fails, _ = self.check()
        for p in self.frows:
            self.assertTrue(any(f.startswith("%s/connect.sh: STALE %s in FILES_SHA " % (FPKG, p)) for f in fails),
                            (p, fails))
        self.assertEqual(sum("in FILES_SHA" in f for f in fails), 3, fails)

    def test_a_moved_blob_fails_naming_only_its_exact_path(self):
        self.edit("lib/b/x.py", b"print('b moved')\n")
        self.write_all(login=self.login())
        self.commit()
        fails = self.assertFails("%s/connect.sh: STALE lib/b/x.py in FILES_SHA" % FPKG)
        self.assertFalse(any("lib/a/x.py in FILES_SHA" in f for f in fails), fails)

    def test_a_wrong_sha_in_a_row_fails(self):
        lines = ["%s %s" % (sha(self.files[p]), p) for p in self.frows]
        lines[1] = "%s lib/b/x.py" % sha(self.files["lib/a/x.py"])
        self.put_files(self.fconnect(lines=lines))
        self.commit()
        self.assertFails("STALE lib/b/x.py in FILES_SHA")

    def test_a_moved_connect_fails_until_re_pinned(self):
        old = sha(self.files[FPKG + "/connect.sh"])
        self.put_files(self.fconnect(extra=b"# edited\n"), pin=old)
        self.commit()
        self.assertFails("%s/connect.sh: STALE connect, login-pins.txt pins %s" % (FPKG, old[:12]))
        self.put_files(self.fconnect(extra=b"# edited\n"))
        self.commit()
        self.assertEqual(self.check()[0], [])

    def test_a_row_of_an_absent_path_or_a_symlink_fails(self):
        os.symlink("run.py", self.root / "lib/link.py")
        self.put_files(self.fconnect(lines=["%s lib/none.py" % ("2" * 64), "%s lib/link.py" % sha(b"run.py")]))
        self.commit()
        self.assertFails("FILES_SHA pins lib/none.py, which is not a blob")
        self.assertFails("FILES_SHA pins lib/link.py, which is not a blob")

    def test_a_malformed_row_fails(self):
        for bad in ("%s  lib/run.py", "%s lib/run.py extra", "%s"):
            self.put_files(self.fconnect(lines=[bad % sha(self.files["lib/run.py"])]))
            self.commit()
            self.assertFails("not a FILES_SHA row")

    def test_a_path_in_the_block_twice_fails(self):
        line = "%s lib/run.py" % sha(self.files["lib/run.py"])
        self.put_files(self.fconnect(lines=[line, line]))
        self.commit()
        self.assertFails("lib/run.py is in FILES_SHA twice")

    def test_an_empty_unclosed_unquoted_or_doubled_block_fails(self):
        cases = [(b'FILES_SHA=""\n', "an empty FILES_SHA block"),
                 (b'FILES_SHA="' + b"1" * 64 + b" lib/run.py\nHOST=h\n", "never closed"),
                 (b"FILES_SHA=$(cat pins)\n", "not opened by a double quote"),
                 (self.fconnect() + self.fconnect(), "needs exactly one FILES_SHA= assignment (found 2)")]
        for text, needle in cases:
            self.put_files(text)
            self.commit()
            self.assertFails(needle)

    def test_a_second_assignment_in_any_form_fails(self):
        for extra in (b'  FILES_SHA="$FILES_SHA' + b"6" * 64 + b' lib/run.py"\n',
                      b'FILES_SHA+=" ' + b"7" * 64 + b' lib/run.py"\n', b"readonly FILES_SHA=x\n"):
            self.put_files(self.fconnect(extra=extra))
            self.commit()
            self.assertFails("needs exactly one FILES_SHA= assignment (found 2)")

    def test_the_name_outside_a_dollar_expansion_fails(self):
        for extra in (b"unset FILES_SHA\n", b"read -r FILES_SHA < f\n", b"export FILES_SHA\n", b"declare -r FILES_SHA\n"):
            self.put_files(self.fconnect(extra=extra))
            self.commit()
            self.assertFails("FILES_SHA is named outside its assignment other than as a $-expansion (line 7)")

    def test_dollar_expansions_of_the_block_pass(self):
        self.put_files(self.fconnect(extra=b'while read -r w r; do :; done <<< "$FILES_SHA"\n'
                                           b'echo "${FILES_SHA%%x}" ${#FILES_SHA} $FILES_SHA\n'))
        self.commit()
        self.assertEqual(self.check()[0], [])

    def test_unlisted_export_indented_or_appended_forms_are_covered(self):
        for n, text in enumerate((b'export FILES_SHA="x"\n', b'f() {\n  FILES_SHA="x"\n}\n', b'FILES_SHA+="x"\n')):
            self.edit("pkg/launch-h%d/connect.sh" % n, text)
        self.commit()
        for n in range(3):
            self.assertFails("pkg/launch-h%d/connect.sh: a FILES_SHA connect that login-pins.txt does not list" % n)

    def test_a_row_path_with_shell_syntax_fails(self):
        # read 1 #3: bash would expand or unquote these before the gate reads them; CI hashes the literal spelling
        for path in ("lib/$X.py", "lib/`id`.py", "lib/'q'.py", 'lib/"q".py', "lib/\\n.py", "lib/*.py", "lib/~a.py"):
            self.put_files(self.fconnect(lines=["%s %s" % ("8" * 64, path)]))
            self.commit()
            self.assertFails("not a FILES_SHA row")

    def test_a_carriage_return_in_the_block_fails(self):
        lines = ["%s %s" % (sha(self.files[p]), p) for p in self.frows]
        lines[0] += "\r"
        self.put_files(self.fconnect(lines=lines))
        self.commit()
        self.assertFails("a carriage return in the FILES_SHA block")

    def test_an_assigning_expansion_fails(self):
        for extra, needle in ((b': "${FILES_SHA:=x}"\n', "an assigning expansion"),
                              (b'echo ${FILES_SHA=x}\n', "needs exactly one FILES_SHA= assignment (found 2)")):
            self.put_files(self.fconnect(extra=extra))
            self.commit()
            self.assertFails(needle)

    def test_a_here_document_before_the_block_fails_a_here_string_does_not(self):
        body = self.fconnect().split(b"\n", 2)[2]               # from the FILES_SHA= line on
        self.put_files(b"#!/bin/bash\ncat > /dev/null <<'X'\n" + body + b"X\n")
        self.commit()
        self.assertFails("a here-document opener comes before the FILES_SHA assignment")
        self.put_files(b'#!/bin/bash\nread -r a <<< "b"\n' + body)
        self.commit()
        self.assertEqual(self.check()[0], [])

    def test_a_longer_name_ending_in_files_sha_is_not_coverage(self):
        self.edit("pkg/launch-i/connect.sh", b'MY_FILES_SHA="x"\n')
        self.commit()
        self.assertEqual(self.check()[0], [])

    def test_the_same_path_as_active_and_active_files_fails_in_either_order(self):
        a = "ACTIVE %s/connect.sh" % FPKG
        f = [l for l in self.list_lines if l.startswith("ACTIVE-FILES")][0]
        base = [l for l in self.list_lines if not l.startswith("ACTIVE-FILES")]
        for order in ([a, f], [f, a]):
            self.list_lines = base + order
            self.write_all()
            self.commit()
            self.assertFails("%s/connect.sh is listed twice" % FPKG)

    def test_an_unlisted_files_connect_fails_and_frozen_covers_it(self):
        self.edit("pkg/launch-g/connect.sh", self.fconnect())
        self.commit()
        self.assertFails("pkg/launch-g/connect.sh: a FILES_SHA connect that login-pins.txt does not list")
        self.list_lines.append("FROZEN pkg/launch-g/ history")
        self.write_all()
        self.commit()
        self.assertEqual(self.check()[0], [])

    def test_a_listed_files_connect_is_not_reported_unlisted(self):
        fails, _ = self.check()
        self.assertFalse(any("does not list" in f for f in fails), fails)

    def test_malformed_or_absent_files_entries_fail(self):
        for line, needle in (("ACTIVE-FILES pkg/none/connect.sh " + "4" * 64, "ACTIVE-FILES pkg/none/connect.sh is not"),
                             ("ACTIVE-FILES %s/c2.sh" % FPKG, "or 'ACTIVE-FILES <connect> <sha256>'"),
                             ("ACTIVE-FILES %s/c3.sh %s" % (FPKG, "5" * 63), "or 'ACTIVE-FILES <connect> <sha256>'")):
            keep = list(self.list_lines)
            self.list_lines.append(line)
            self.write_all()
            self.commit()
            self.assertFails(needle)
            self.list_lines = keep

    def test_main_exits_1_on_a_files_defect(self):
        self.edit("lib/run.py", b"print('moved')\n")
        self.write_all(login=self.login())
        self.commit()
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(clp.main(["--root", str(self.root), "--list", LIST]), 1)
        self.assertIn("FAIL %s/connect.sh: STALE lib/run.py in FILES_SHA" % FPKG, out.getvalue())


@unittest.skipUnless((REPO / LIST).exists(), "not in the repository")
class RealRepository(unittest.TestCase):
    def test_every_active_package_is_current_at_head(self):
        fails, report = clp.run(REPO, "HEAD", LIST)
        self.assertEqual(fails, [])
        # one report line per ACTIVE entry, counted here from the list's text at HEAD, not by the code under test (a
        # fixed count broke when pilot-c moved to FROZEN, 2026-12-10)
        text = subprocess.run(["git", "-C", str(REPO), "show", "HEAD:" + str(LIST)], capture_output=True, text=True,
                              check=True).stdout
        n_active = sum(1 for line in text.splitlines() if line.split()[:1] in (["ACTIVE"], ["ACTIVE-FILES"]))
        self.assertGreaterEqual(n_active, 1)
        self.assertEqual(len(report), n_active)

    def test_moving_one_pinned_blob_in_a_synthetic_commit_fails(self):
        """The director's mutant on real inputs: a commit (never checked out, no ref) whose tree is HEAD's with one
        pinned blob of each ACTIVE login moved; the check must name each one."""
        repo = clp.Repo(REPO, "HEAD")
        self.addCleanup(repo.close)
        fails = []
        active, _frozen, files = clp.read_list(repo, LIST, fails)
        self.assertEqual(fails, [])
        targets, ftargets = [], []
        for connect in active:
            text = repo.blob(connect).decode()
            login = os.path.join(os.path.dirname(connect), clp.assigned(text, "SL")[0][len("$HERE/"):])
            first = clp.sums_blocks(repo.blob(login).decode())[0][0]
            targets.append((login, first.split("  ", 1)[1]))
        for connect, _sha in files:                       # ACTIVE-FILES: the first FILES_SHA row of each connect
            rows, why = clp.files_block(repo.blob(connect).decode())
            self.assertIsNone(why, connect)
            ftargets.append((connect, rows[0].split(" ", 1)[1]))
        moved = sorted({p for _, p in targets + ftargets})
        with tempfile.TemporaryDirectory(prefix="lpi-") as d:
            env = dict(os.environ, GIT_INDEX_FILE=os.path.join(d, "index"))
            run = lambda *a, inp=None: subprocess.run(["git", "-C", str(REPO), *a], env=env, input=inp,  # noqa: E731
                                                      capture_output=True, check=True).stdout.decode().strip()
            run("read-tree", "HEAD")
            for path in moved:
                oid = run("hash-object", "-w", "--stdin", inp=repo.blob(path) + b"\n# moved\n")
                run("update-index", "--cacheinfo", "100644,%s,%s" % (oid, path))
            tree = run("write-tree")
            rev = run("commit-tree", tree, "-p", "HEAD", "-m", "login-pins mutant: moved pinned blobs")
        fails, _ = clp.run(REPO, rev, LIST)
        for login, path in targets:
            self.assertTrue(any(f.startswith("%s: STALE %s " % (login, path)) for f in fails), (login, path, fails))
        for connect, path in ftargets:
            self.assertTrue(any(f.startswith("%s: STALE %s in FILES_SHA " % (connect, path)) for f in fails),
                            (connect, path, fails))

    def test_the_retired_eav139_connects_are_frozen(self):
        """Pinned in FILES mode on the director's ask of 2026-12-17; retired and frozen on 2026-12-23 (STOP-FILE-1223)."""
        repo = clp.Repo(REPO, "HEAD")
        self.addCleanup(repo.close)
        fails = []
        active, frozen, files = clp.read_list(repo, LIST, fails)
        self.assertEqual(fails, [])
        base = "docs/orchestration/state/v2-20261130/eavail139/"
        for name in ("binding-order3/eav139_order3_connect.sh", "binding-order3/eav139_order3_stage_connect.sh",
                     "binding-2k/eav139_2k_prep_connect.sh"):
            self.assertIn(base + name, [f[0] if isinstance(f, (tuple, list)) else f for f in frozen])
            self.assertNotIn(base + name, {c for c, _ in files})
            self.assertNotIn(base + name, [x[0] if isinstance(x, (tuple, list)) else x for x in active])


if __name__ == "__main__":
    unittest.main()
