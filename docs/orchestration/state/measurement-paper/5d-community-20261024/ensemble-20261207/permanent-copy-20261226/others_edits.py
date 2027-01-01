"""What permcopy6's and permcopy7's package has beside the others': a source that isn't the recorded file doesn't stop the copy of the rest.
Such a file (missing, of another size, with another sum, a link or not ours) is named and never gets its name in the copy; the job goes on with the others and ends with STOP and
the names. mk_perm.py applies these edits to the derived files; each old text must be there exactly once."""
PROGRAM = (
    (b'''Exit 0: done, last line DONE. Exit 9: stopped before anything was written. Exit 1: stopped later; what is there stays."""
''', b'''A source that isn't the recorded file (missing, of another size, with another sum, a link, not ours) doesn't stop the others: it is named, it never gets its final
name in the copy, and the last line is STOP with all such names. If none is the recorded file, nothing is written. A source that changes while the job runs
stops everything.

Exit 0: done, last line DONE. Exit 9: stopped before anything was written. Exit 1: stopped later, or some sources aren't the recorded files; what is there stays."""
'''),
    (b'''class Stop(Exception):
    pass
''', b'''class Stop(Exception):
    pass


class Other(Stop):
    """This source isn't the recorded file. The others go on."""
'''),
    (b'''        need(got == r["sha256"], f"{src}: the sha256 read at the source is {got}, not the accepted one; the bytes stay in {part}")
''', b'''        r["read"] = got
        if got != r["sha256"]:
            raise Other(f"{src}: the sha256 read at the source is {got}, not the accepted one; the bytes stay in {part}")
'''),
    (b'''def run(mode, list_path''', b'''def other(r, why):
    r["why"] = str(why)
    say("NOT THE RECORDED FILE", order=int(r["order"]), path=r["path"], why=r["why"])


def run(mode, list_path'''),
    (b'''        st = plain_file(r["src"], r["bytes"], "source")
        r["key"], r["atime"] = key(st), st.st_atime_ns
''', b'''        r["why"], r["key"], r["read"] = "", None, "-"
        try:
            st = plain_file(r["src"], r["bytes"], "source")
        except Stop as e:
            other(r, e)                                          # it is never opened
            continue
        r["key"], r["atime"] = key(st), st.st_atime_ns
    need(any(r["key"] for r in rows), "none of the sources is the recorded file")
'''),
    (b'''    todo = [r for r in rows if not r["there"]]
''', b'''    todo = [r for r in rows if not r["there"] and r["key"]]
'''),
    (b'''already_there=len(rows) - len(todo), to_copy=len(todo))
''', b'''already_there=sum(r["there"] for r in rows), to_copy=len(todo))
'''),
    (b'''    for r in rows:
        if r["there"]:
            r["read"], st = read_sum(r["src"], os.O_NOATIME)
            need(key(st) == r["key"], f"{r['src']} changed since the first look")
            need(r["read"] == r["sha256"], f"{r['src']}: the sha256 read at the source is {r['read']}, not the accepted one")
        else:
            r["read"] = copy_one(r, r["src"], r["dst"], dest, job)
''', b'''    for r in rows:
        if not r["key"]:
            continue
        if r["there"]:
            r["read"], st = read_sum(r["src"], os.O_NOATIME)
            need(key(st) == r["key"], f"{r['src']} changed since the first look")
            if r["read"] != r["sha256"]:
                other(r, f"{r['src']}: the sha256 read at the source is {r['read']}, not the accepted one; the copy is the right file")
                continue
        else:
            try:
                copy_one(r, r["src"], r["dst"], dest, job)
            except Other as e:
                other(r, e)
                continue
'''),
    (b'''        plain_file(r["dst"], r["bytes"], "copy")
        back, _ = read_sum(r["dst"])
        need(back == r["sha256"], f"{r['dst']}: the second reading gives {back}, not the accepted sha256")
        st = os.lstat(r["src"])
        need(key(st) == r["key"], f"{r['src']} changed during the job")
        moved += st.st_atime_ns != r["atime"]
''', b'''        back = "-"
        if r["there"] or not r["why"]:
            plain_file(r["dst"], r["bytes"], "copy")
            back, _ = read_sum(r["dst"])
            need(back == r["sha256"], f"{r['dst']}: the second reading gives {back}, not the accepted sha256")
        if r["key"]:
            st = os.lstat(r["src"])
            need(key(st) == r["key"], f"{r['src']} changed during the job")
            moved += st.st_atime_ns != r["atime"]
'''),
    (b'''                                "already there" if r["there"] else "copied"]))
''', b'''                                "NOT THE RECORDED FILE" if r["why"] else "already there" if r["there"] else "copied"]))
'''),
    (b'''    sync_folder(dest)
    print(f"DONE''', b'''    sync_folder(dest)
    bad = [r for r in rows if r["why"]]
    need(not bad, f"{len(bad)} of {len(rows)} sources are not the recorded files; the copies of all others are right; access_times_moved={moved} "
                  f"report_sha256={hashlib.sha256(report).hexdigest()}; " + "; ".join(r["why"] for r in bad))
    print(f"DONE'''))
TESTS = (
    (b'''        third = self.src / "a/out/third.json"
        third.write_bytes(b"3\\n4")
        nothing("has 3 bytes, not 2")
        third.rename(self.d / "elsewhere")
        nothing("No such file")
        third.symlink_to(self.d / "elsewhere")
        nothing("is not a plain file")
        third.unlink()
        (self.d / "elsewhere").write_bytes(b"3\\n")
        (self.d / "elsewhere").rename(third)
''', b'''        for n in self.files:
            (self.src / n).rename(self.src / (n + ".away"))
        nothing("none of the sources is the recorded file")
        for n in self.files:
            (self.src / (n + ".away")).rename(self.src / n)
'''),
    (b'''        (self.src / "a/out/second.npz").write_bytes(b"TWO" * 5000)
        self.stops(1, "the sha256 read at the source is")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})     # no final name for it, no later file
        self.assertEqual(self.tree(self.out), {})
''', b'''        (self.src / "a/out/second.npz").write_bytes(b"TWO" * 5000)
        os.utime(self.src / "a/out/second.npz", ns=(10**18, 15 * 10**17))
        before = self.state()
        text = self.stops(1, "1 of 3 sources are not the recorded files; the copies of all others are right; access_times_moved=0 ")
        self.assertIn(f"{self.src}/a/out/second.npz: the sha256 read at the source is {sha(b'TWO' * 5000)}, not the accepted one", text.splitlines()[-1])
        got = self.tree(self.dest)
        report = got.pop("REPORT-101.tsv")
        self.assertEqual(got, {"b/z/first.npz": b"1" * 9000, "a/out/second.npz.part-101": b"TWO" * 5000, "a/out/third.json": b"3\\n"})     # no final name for it
        self.assertEqual((self.tree(self.out), self.state()), ({"REPORT-101.tsv": report}, before))
        rows = [x.split("\\t") for x in report.decode().splitlines()[1:]]
        self.assertEqual([r[-1] for r in rows], ["copied", "NOT THE RECORDED FILE", "copied"])
        self.assertEqual(rows[1][6:9], [sha(b"TWO" * 5000), "-", sha(b"two" * 5000)])
        text = self.stops(1, "1 of 3 sources are not the recorded files", "repeat")                     # a repeat leaves it out again and uses no old part
        self.assertIn('"already_there": 2, "to_copy": 1', text)
        self.assertEqual({n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}, {**got, "a/out/second.npz.part-102": b"TWO" * 5000})

    def test_sources_that_are_missing_or_another_kind_of_file(self):
        first, second, third = (self.src / n for n in self.files)
        keep = {n: (self.src / n).read_bytes() for n in self.files}
        for why, spoil in (("has 3 bytes, not 2", lambda: third.write_bytes(b"3\\n4")), ("No such file", third.unlink),
                           ("is not a plain file, or a link leads to it", lambda: (third.unlink(missing_ok=True), third.symlink_to(self.d / "files.tsv")))):
            with self.subTest(why):
                spoil()
                text = self.stops(1, why)
                self.assertIn("1 of 3 sources are not the recorded files", text.splitlines()[-1])
                got = self.tree(self.dest)
                report = got.pop(f"REPORT-{self.job}.tsv")
                self.assertEqual(got, {n: b for n, b in self.files.items() if not n.endswith("third.json")})      # never opened, so no temporary file
                self.assertEqual(report.decode().splitlines()[3].split("\\t")[6:], ["-", "-", sha(b"3\\n"), "docs/record.json", "NOT THE RECORDED FILE"])
                subprocess.Popen(["chmod", "-R", "u+w", str(self.dest)]).wait()
                shutil.rmtree(self.dest)
        second.write_bytes(b"TWO" * 5000)
        text = self.stops(1, "2 of 3 sources are not the recorded files")                                       # two at once, of two kinds
        self.assertEqual(text.count('"NOT THE RECORDED FILE"'), 2)
        self.assertEqual(text.splitlines()[-1].count(str(self.src)), 2)

    def test_a_repeat_when_a_source_has_changed_since(self):
        rc, text = self.go()
        self.assertEqual(rc, 0, text)
        (self.src / "b/z/first.npz").write_bytes(b"0" * 9000)
        (self.src / "a/out/third.json").unlink()
        before = {n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}
        text = self.stops(1, "the copy is the right file", "repeat")
        self.assertIn("2 of 3 sources are not the recorded files", text)
        self.assertEqual({n: b for n, b in self.tree(self.dest).items() if not n.startswith("REPORT-")}, before)            # the good copies stay
        rows = [x.split("\\t") for x in (self.out / f"REPORT-{self.job}.tsv").read_text().splitlines()[1:]]
        self.assertEqual([(r[7] == r[8], r[10]) for r in rows], [(True, "NOT THE RECORDED FILE"), (True, "already there"), (True, "NOT THE RECORDED FILE")])

    def test_a_source_that_changes_while_the_job_runs_stops_everything(self):
        real = C.copy_one

        def copy_one(r, *a):
            if r["order"] == "1":
                os.utime(self.src / "a/out/second.npz")
            return real(r, *a)
        self.addCleanup(setattr, C, "copy_one", real)
        C.copy_one = copy_one
        self.stops(1, "changed since the first look")
        self.assertEqual(set(self.tree(self.dest)), {"b/z/first.npz", "a/out/second.npz.part-101"})
'''))
LAUNCH = (
    (b'r"Ran 8 tests in ', b'r"Ran 11 tests in '),
    (b'("\\nNTESTS=8\\n", "\\nNTESTS=9\\n")', b'("\\nNTESTS=11\\n", "\\nNTESTS=12\\n")'),
    (b'''r"^job=777 rc=1 STOP after the first write: .*x\\.npz: the sha256 read at the source")''', b'''r"^job=777 rc=1 STOP after the first write: 1 of 2 sources are not the recorded files; .*x\\.npz: the sha256 read at the source")'''))


def apply(out):
    for name, edits in (("copy_inputs.py", PROGRAM), ("test_copy_inputs.py", TESTS), ("test_launch.py", LAUNCH)):
        for old, new in edits:
            if out[name].count(old) != 1:
                raise SystemExit(f"{old[:60]!r} is {out[name].count(old)} times in {name}")
            out[name] = out[name].replace(old, new)
