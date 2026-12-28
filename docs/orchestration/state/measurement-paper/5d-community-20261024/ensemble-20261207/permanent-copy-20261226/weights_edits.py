"""What permcopy4's package has beside the others': after the copy, its job reads the new runs' weight files in the project space and compares them with their list.
mk_perm.py applies these edits to the derived files; each old text must be there exactly once ("four files" as often as it stands)."""
SENT = b'SENT = ["copy_inputs.py", "files.tsv", "job.sh", "test_copy_inputs.py"]'
STORE = b"/global/cfs/cdirs/m3246/josephrb/missed-weights-20261226"
COPIED = b'[ "$rc" -eq 0 ] && [[ $last == "DONE files="* ]] && end DONE "job=$SLURM_JOB_ID ${last#DONE }"\nend STOP "job=$SLURM_JOB_ID rc=$rc $last"\n'
CHECKED = b'''[ "$rc" -eq 0 ] && [[ $last == "DONE files="* ]] || end STOP "job=$SLURM_JOB_ID rc=$rc $last"
# The copy is complete. Now the new runs' weight files, which stay where they are: each is read once and compared with its accepted size and sum.
list=$(awk '$2 == "weights.tsv" {print $1}' "$PW/code/SHA256SUMS")
"$PY" -I -B -S "$PW/code/check_weights.py" "$PW/code/weights.tsv" "$list" "$WEIGHTS" "$PW/run/WEIGHTS-$SLURM_JOB_ID.tsv" > "$PW/run/weights.log" 2> "$PW/run/weights.err"
rc=$?
w=$(tail -n 1 "$PW/run/weights.log")
[ "$rc" -eq 0 ] && [[ $w == "DONE weights="* ]] && end DONE "job=$SLURM_JOB_ID ${last#DONE } ${w#DONE }"
end STOP "job=$SLURM_JOB_ID the copy is complete: ${last#DONE }; the weights: rc=$rc $w"
'''
MADE_UP = b'''        self.store, self.heavy = self.d / "store", {"r/own/a.w.npz": b"w" * 7000, "r/own/a.push.txt": b"1.5\\n" * 9}
        (self.store / "r/own").mkdir(parents=True)
        for n, b in self.heavy.items():
            (self.store / n).write_bytes(b)
        self.files["weights.tsv"] = ("path\\tbytes\\tsha256\\n" + "".join(f"{n}\\t{len(b) if n.endswith('.npz') else '-'}\\t{hashlib.sha256(b).hexdigest()}\\n"
                                                                    for n, b in self.heavy.items())).encode()
'''
WEIGHT_TEST = b'''    def test_the_weights(self):
        _, pw = self.submitted()
        npz, txt = self.store / "r/own/a.w.npz", self.store / "r/own/a.push.txt"
        good, note = npz.read_bytes(), txt.read_bytes()
        os.utime(npz, ns=(10**18, 10**18))
        os.utime(txt, ns=(10**18, 10**18))

        def job(n, wrong, *results):
            j = self.job(n)
            said = (pw / "run/STOP").read_text() if wrong else (pw / "run/DONE").read_text()
            self.assertEqual(j.returncode, 2 if wrong else 0, j.stdout + j.stderr)
            self.assertRegex(said, rf"^job={n} (the copy is complete: )?files=2 bytes=14000 copied=.*weights=2 weight_bytes=\\d+ wrong={wrong}\\n$")
            table = (pw / f"run/WEIGHTS-{n}.tsv").read_text().splitlines()
            self.assertEqual(len(table), 3)
            for line, want in zip(table[1:], results):
                self.assertRegex(line.split("\\t")[4], want)
            for x in ("STOP", "DONE"):
                (pw / "run" / x).unlink(missing_ok=True)
            subprocess.run(["chmod", "-R", "u+w", str(self.cfs)], check=True)
            [made] = self.cfs.iterdir()
            shutil.rmtree(made)

        job("777", 0, "^right$", "^right$")
        self.assertEqual([p.stat().st_atime_ns for p in (npz, txt)], [10**18] * 2)            # reading moved no access time
        npz.write_bytes(b"W" + good[1:])
        job("778", 1, "^another sha256$", "^right$")
        npz.write_bytes(good + b"w")
        txt.write_bytes(note + b"2\\n")
        job("779", 2, r"has 7001 bytes, not 7000$", "^another sha256$")
        npz.unlink()
        txt.write_bytes(note)
        job("780", 1, "No such file", "^right$")
        (self.store / "other").write_bytes(good)
        npz.symlink_to(self.store / "other")
        job("781", 1, "is not a plain file, or a link leads to it$", "^right$")

'''
FOUR = tuple((b"four files", b"six files", n) for n in ("job.sh", "submit.tmpl.sh", "mk_launch.py"))
ONCE = (
    (SENT, SENT[:-1] + b', "check_weights.py", "weights.tsv"]', "mk_launch.py"),
    (b"which does all reading and writing outside the run folder.", b"which does all reading and writing outside the run folder. After it,\n# check_weights.py reads the new runs' weight files in the project space and writes only a table into the run folder.", "job.sh"),
    (b"\nPW=$1; RUN=$2; SUMS=$3\n", b"\nWEIGHTS=" + STORE + b"\nPW=$1; RUN=$2; SUMS=$3\n", "job.sh"),
    (COPIED, CHECKED, "job.sh"),
    (b' run/REPORT-"$id".tsv; do send', b' run/REPORT-"$id".tsv run/weights.log run/weights.err run/WEIGHTS-"$id".tsv; do send', "fetch_remote.sh"),
    (b'        self.files["job.sh"] = subst(', MADE_UP + b'        self.files["job.sh"] = subst(', "test_launch.py"),
    (b'(f"\\nDEST={PARENT}/", f"\\nDEST={self.cfs}/")).encode()', b'(f"\\nDEST={PARENT}/", f"\\nDEST={self.cfs}/"),\n'
     b'                                     ("\\nWEIGHTS=' + STORE + b'\\n", f"\\nWEIGHTS={self.store}\\n")).encode()', "test_launch.py"),
    (b'        self.assertIn("== ABSENT run/STOP", f.stdout)\n', b'        self.assertIn("== ABSENT run/STOP", f.stdout)\n'
     b'        self.assertRegex(f.stdout, r"== cat run/WEIGHTS-777\\.tsv sha256=\\S+ bytes=\\d+\\npath\\t.*\\nr/own/a\\.w\\.npz\\t7000\\t(\\w{64})\\t\\1\\tright\\n")\n', "test_launch.py"),
    (b"    def test_the_job_stops(self):\n", WEIGHT_TEST + b"    def test_the_job_stops(self):\n", "test_launch.py"))


def apply(out):
    for old, new, name in FOUR + ONCE:
        n = out[name].count(old)
        if n < 1 or (n > 1 and old != b"four files"):
            raise SystemExit(f"{old[:60]!r} is {n} times in {name}")
        out[name] = out[name].replace(old, new)
    if b"four files" in out["fetch_remote.sh"]:
        raise SystemExit("the fetch names four files")
