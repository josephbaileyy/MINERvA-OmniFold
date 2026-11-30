"""Mutation run for the pscratch removal manifest: each mutant must make the test suite fail.

Each mutant is applied to a COPY of the package laid out at the repository depth (nothing in this directory is
edited). The copy holds the package, IBUCOV-F's decide and jobs (the driver's fence), and a link to the repository's
nd-unfolding (the committed PET digests). A template mutant re-renders the driver in the copy.
The runner refuses (exit 7, CLASS-LIST) unless the test file's TestCase classes are exactly CLASSES.
usage: OMP_NUM_THREADS=1 nice -n 10 python3 -I -B mutants_ibucovf_manifest.py [NAME ...]
"""
import ast
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REL = HERE.relative_to(HERE.parents[7])
CLASSES = ("Job", "Config", "Sums", "Check", "Driver")
PKG = ("ibucovf_manifest_job.py", "ibucovf_manifest_check.py", "config.json", "ibucovf_manifest.template.sh",
       "make_driver.py", "ibucovf_manifest.sh", "test_ibucovf_manifest.py")
J, C, T = "ibucovf_manifest_job.py", "ibucovf_manifest_check.py", "ibucovf_manifest.template.sh"

MUTANTS = [
    # the job: flags and identity
    ("j-noatime-off", J, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | os.O_NOFOLLOW"),
    ("j-nofollow-off", J, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | na"),
    ("j-dir-follows", J, "dflags = flags | os.O_DIRECTORY", "dflags = (flags & ~os.O_NOFOLLOW) | os.O_DIRECTORY"),
    ("j-ident-weak", J, "return (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns)", "return (st.st_dev, st.st_ino)"),
    ("j-open-check-off", J, "if not stat.S_ISREG(st_open.st_mode) or ident(st_open) != ident(st_walk):",
     "if not stat.S_ISREG(st_open.st_mode):"),
    ("j-after-read-off", J, "if ident(st_after) != ident(st_walk):", "if False:"),
    ("j-read-error-swallowed", J, 'return None, "READ_ERROR open: %s" % (e.strerror or type(e).__name__)',
     'return "0" * 64, None'),
    ("j-walk-follows", J, "st = os.stat(name, dir_fd=dfd, follow_symlinks=False)", "st = os.stat(name, dir_fd=dfd)"),
    ("j-dir-replaced-off", J, "if (sst.st_dev, sst.st_ino) != (st.st_dev, st.st_ino):", "if False:"),
    ("j-rewalk-off", J, "for rel in drift(sides[side], again):", "for rel in []:"),
    ("j-drift-blind", J, "if x is None or y is None or x[0] != y[0] or x[2] != y[2] or y[4] or x[1] is None or y[1] is None:",
     "if False:"),
    ("j-rewalk-errors-off", J, "if x is None or y is None or x[0] != y[0] or x[2] != y[2] or y[4] or x[1] is None or y[1] is None:",
     "if x is None or y is None or x[0] != y[0] or x[2] != y[2]:"),
    ("j-anchor-off", J, "fd = open_anchored(top, dflags)", "fd = os.open(top, dflags)"),
    ("j-anchor-follows", J, "nfd = os.open(c, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)",
     "nfd = os.open(c, os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)"),
    ("j-manifest-anchor-off", J, 'mbytes = read_small(it["manifest"], flags, anchored=True)',
     'mbytes = read_small(it["manifest"], flags)'),
    ("j-mtwin-off", J, 'if it["manifest_twin"] and mtwin != mbytes:', "if False:"),
    ("j-ltwin-off", J, 'if it["links_twin"] and ltwin != lbytes:', "if False:"),
    ("j-conflict-off", J, 'p.append(("LIST_CONFLICT", "in both the manifest and the link list"))', "pass"),
    ("j-badname-off", J, r'if any(c in name for c in "\t\n\\"):', "if False:"),
    ("j-hashcfs-notfile-off", J, 'p.append(("CFS_NOT_FILE", "the CFS counterpart of an unlisted file is kind %s" % c[0]))',
     "pass"),
    ("j-hashcfs-missing-off", J, 'p.append(("CFS_MISSING", "no CFS counterpart for an unlisted file"))', "pass"),
    ("j-walk-problems-off", J, "            if e[4]:", "            if False:"),
    ("j-inside-check-off", J, 'if e is None or e[0] != "f" or e[3] != mdig:', "if False:"),
    ("j-out-anchor-off", J, "self.fd = open_anchored(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)",
     "self.fd = os.open(d, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)"),
    ("j-target-tab-off", J, r'if "\t" in target or "\n" in target:', "if False:"),
    # the job: the manifest
    ("j-digest-off", J, 'if mdig != it["manifest_sha256"]:', "if False:"),
    ("j-files-count-off", J, 'if len(man) != it["files"]:', "if False:"),
    ("j-links-count-off", J, 'if len(links_cfs) != it["links"]:', "if False:"),
    ("j-path-check-off", J, 'probs.append(("MANIFEST_PATH", key, "not a plain relative path below the prefix %r" % pre))',
     "pass"),
    ("j-repeat-manifest-off", J, '        if p in out:\n            raise Refuse("a repeated manifest path',
     '        if False:\n            raise Refuse("a repeated manifest path'),
    # the job: classification
    ("j-cfs-only-off", J, 'p.append(("CFS_ONLY", "in the manifest, not a regular file on scratch"))', "pass"),
    ("j-hash-diff-off", J, "elif s[1] is not None and s[1] != m:", "elif False:"),
    ("j-cfs-missing-off", J, 'p.append(("CFS_MISSING", "no CFS counterpart"))', "pass"),
    ("j-cfs-notfile-off", J, 'p.append(("CFS_NOT_FILE", "the CFS counterpart is kind %s" % c[0]))', "pass"),
    ("j-cfs-hash-off", J, "elif c[1] is not None and c[1] != m:", "elif False:"),
    ("j-link-target-off", J, "elif s[2] != lt:", "elif False:"),
    ("j-cfs-link-off", J, 'if c is None or c[0] != "l" or c[2] != lt:', "if False:"),
    ("j-cfs-extra-off", J, 'p.append(("DIR_CFS_ONLY" if c[0] == "d" else "CFS_EXTRA", "on CFS only (kind %s)" % c[0]))',
     "pass"),
    ("j-dir-scratch-only-off", J, 'if c is None or c[0] != "d":', "if False:"),
    ("j-link-scratch-only-off", J, 'p.append(("LINK_SCRATCH_ONLY", "a link not in the link list: %s" % s[2]))', "pass"),
    ("j-other-off", J, 'p.append(("OTHER_TYPE", "neither a file, a link nor a directory"))', "pass"),
    ("j-scratch-only-off", J, 'p.append(("SCRATCH_ONLY", "a regular file not in the manifest"))', "pass"),
    ("j-hashcfs-always", J, 'if policy != "hash-cfs":', "if False:"),
    ("j-unlisted-diff-off", J, "elif s[1] is not None and c[1] is not None and s[1] != c[1]:", "elif False:"),
    ("j-verdict-always", J, '"verdict": "ELIGIBLE" if not probs else "INELIGIBLE"', '"verdict": "ELIGIBLE"'),
    # the job: outputs, config, version
    ("j-out-nonempty-off", J, "if os.listdir(self.fd):", "if False:"),
    ("j-seal-off", J, "        out.seal()", "        pass"),
    ("j-pyver-off", J, "if sys.version_info[:2] < MIN_PY:", "if False:"),
    ("j-normpath-off", J, "return isinstance(v, str) and os.path.isabs(v) and os.path.normpath(v) == v",
     "return isinstance(v, str) and os.path.isabs(v)"),
    ("j-src-under-off", J, 'if not _norm_abs(it["src_dir"]) or not _under(it["src_dir"], cfg["src_area"]):',
     'if not _norm_abs(it["src_dir"]):'),
    ("j-overlap-off", J, 'if it["src_dir"] == other or _under(it["src_dir"], other) or _under(other, it["src_dir"]):',
     "if False:"),
    ("j-policy-check-off", J, 'if it["unlisted"] not in POLICIES:', "if False:"),
    ("j-name-regex-loose", J, 're.match(r"^[A-Za-z0-9._-]+$", it["name"])', 're.match(r"^.+$", it["name"])'),
    # the re-check
    ("c-sums-set-off", C, "if set(listed) != present:", "if False:"),
    ("c-sums-digest-off", C, "if hashlib.sha256(rd(d, n)).hexdigest() != h:", "if False:"),
    ("c-coverage-off", C, 'if e[0] == "f" and key not in shas[side]', 'if False and key not in shas[side]'),
    ("c-problems-equal-off", C, "if got_redone != want:", "if False:"),
    ("c-digest-off", C, 'if hashlib.sha256(mbytes).hexdigest() != it["manifest_sha256"]:', "if False:"),
    ("c-hash-diff-off", C, "elif s[1] is not None and s[1] != m:", "elif False:"),
    ("c-cfs-hash-off", C, "elif c[1] is not None and c[1] != m:", "elif False:"),
    ("c-dir-scratch-off", C, 'if not c or c[0] != "d":', "if False:"),
    ("c-dir-cfs-off", C, 'k.add("DIR_CFS_ONLY" if c[0] == "d" else "CFS_EXTRA")', "pass"),
    ("c-unlisted-off", C, 'if set(unl) != unl_want or any(unl[k] != shas["s"].get(k) or unl[k] != shas["c"].get(k) for k in unl):',
     "if False:"),
    ("c-counts-off", C, 'if (js["regular"], js["links"], js["dirs"], js["other"]) != (count["f"], count["l"], count["d"], count["o"]):',
     "if False:"),
    ("c-verdict-off", C, 'if js["verdict"] != ("ELIGIBLE" if not got else "INELIGIBLE") or js["unlisted_matched"] != len(unl):',
     "if False:"),
    ("c-items-off", C, 'if [s["item"] for s in summ["items"]] != [it["name"] for it in cfg["items"]]:', "if False:"),
    ("c-exit8-off", C, "    return 8\n", "    return 0\n"),
    ("c-mtwin-off", C, 'if it["manifest_twin"] and mtwin != mbytes:', "if False:"),
    ("c-ltwin-off", C, 'if it["links_twin"] and ltwin != lbytes:', "if False:"),
    ("c-conflict-off", C, 'k.add("LIST_CONFLICT")', "pass"),
    ("c-count-off", C, 'if js["problems"] != n_lines:', "if False:"),
    ("c-paths-off", C, 'if (js["src_dir"], js["cfs_dir"], js["cfs_manifest_sha256"]) != (it["src_dir"], it["cfs_dir"],',
     'if False and (js["src_dir"], js["cfs_dir"], js["cfs_manifest_sha256"]) != (it["src_dir"], it["cfs_dir"],'),
    # the driver template
    ("t-fence-off", T, '|| refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"', "|| true"),
    ("t-test-only-off", T, '|| refuse 6 "sbatch --test-only refused the job script; see test-only.txt"', "|| true"),
    ("t-remote-sha-off", T, '[ "$(cat "$OUT/remote-sha.txt")" = "$want" ] || refuse 7', 'true || refuse 7'),
    ("t-ns-exists-off", T, "test ! -e $NS; mkdir -m 700 $NS $NS/out", "mkdir -p -m 700 $NS $NS/out"),
    ("t-log-append-off", T, 'echo "$jid $LIMIT_S $NAME" >> "$LOG" || refuse 7', 'true || refuse 7'),
    ("t-sbatch-regex-loose", T, '[[ "$raw" =~ ^([0-9]+)(;[A-Za-z0-9_-]+)?$ ]]', '[[ "$raw" =~ ([0-9]+) ]]'),
    ("t-completed-off", T, 'and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"', "and True"),
    ("t-xfer-account-off", T, ' and rows[0][6] == "xfer" and rows[0][7] == "m3246"', ""),
    ("t-recheck-off", T, '[ "$crc" = 0 ] || [ "$crc" = 8 ] || refuse 7', 'true || refuse 7'),
    ("t-exit8-off", T, "    exit 8\n", "    exit 0\n"),
    ("t-result-match-off", T, '|| refuse 7 "the RESULT line does not match summary.json and the config"', "|| true"),
    ("t-fetch-symlink-off", T, "test -d $NS && test ! -L $NS && test -d $NS/out && test ! -L $NS/out || exit 1; cd $NS/out",
     "cd $NS/out"),
    ("t-stdout-symlink-off", T, "test -d $NS && test ! -L $NS || exit 1; test -f $NS/job-$JID.$x && test ! -L $NS/job-$JID.$x || exit 1; cat",
     "cat"),
    ("t-canonical-off", T, '|| refuse 7 "a configured path is missing or not canonical; see canonical.txt"', "|| true"),
    ("t-decide-pin-off", T, 'pin "$DECIDE" "$DECIDE_SHA"', "true"),
    ("t-cert-off", T, '[ "$left" -gt "$NEED" ] 2>/dev/null', "true"),
    ("t-cert-submit-30min", T, 'NEED=1800; [ "$MODE" = submit ] && NEED=7200', "NEED=1800"),
    ("t-job-pin-off", T, 'pin "$JOB" "$JOB_SHA"; ', ""),
    ("t-jobs-pin-off", T, 'pin "$JOBS" "$JOBS_SHA"', "true"),
    ("t-logged-job-off", T, '|| refuse 3 "job $JID is not a logged $NAME submission"', "|| true"),
    ("t-clean-off", T, '[ -z "$st" ] || refuse 3', "true || refuse 3"),
    ("t-check-only-off", T, '[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }',
     "true"),
    ("t-result-line-off", T, "grep -q '^RESULT ' \"$OUT/job.out\" || refuse 7", "true || refuse 7"),
    ("t-python-swap", T, "exec env -i PATH=/usr/bin:/bin nice -n 19 ionice -c 2 -n 7 /usr/bin/python3 -I -B",
     "exec /usr/bin/python3 -I -B"),
    ("t-xfer-off", T, "#SBATCH -q xfer", "#SBATCH -q regular"),
    ("t-requeue", T, "#SBATCH --no-requeue", "#SBATCH --requeue"),
    ("t-bash-wrap-off", T, "RB=(/usr/bin/env -i PATH=/usr/bin:/bin HOME=/tmp /bin/bash --noprofile --norc -c)",
     "RB=(bash --noprofile --norc -c)"),
    ("t-export-all", T, "#SBATCH --export=NONE", "#SBATCH --export=ALL"),
    ("t-job-path-off", T, "export PATH=/usr/bin:/bin\n", ""),
    ("t-job-cd-check-off", T, "test -d $NS && test ! -L $NS || exit 3\n", ""),
]


def test_classes(path):
    """Every TestCase subclass defined in the test file (by ast, through local bases)."""
    tree = ast.parse(Path(path).read_text())
    found, local = [], {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            local[node.name] = [b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "") for b in node.bases]

    def is_case(name, seen=()):
        if name in seen:
            return False
        return any(b == "TestCase" or (b in local and is_case(b, seen + (name,))) for b in local.get(name, []))
    for name in local:
        if is_case(name) and name != "Base":
            found.append(name)
    return tuple(found)


def mirror(td):
    root = Path(td)
    d = root / REL
    d.mkdir(parents=True)
    for f in PKG:
        shutil.copy2(HERE / f, d)
    for f in ("ibucov_f_decide.py", "ibucov_f_jobs.py"):
        shutil.copy2(HERE.parent / f, d.parent)
    os.symlink(HERE.parents[7] / "nd-unfolding", root / "nd-unfolding")
    (root / "docs/orchestration/state").mkdir(parents=True, exist_ok=True)
    os.symlink(HERE.parents[7] / "docs/orchestration/state/2d-closeout", root / "docs/orchestration/state/2d-closeout")
    return d


def run_suite(d):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "test_ibucovf_manifest.py"), *CLASSES], cwd=d, env=env,
                       capture_output=True, timeout=1800)
    return r.returncode, r.stdout.decode()[-300:] + r.stderr.decode()[-600:]


def main(argv):
    got = test_classes(HERE / "test_ibucovf_manifest.py")
    if set(got) != set(CLASSES):
        print("CLASS-LIST: the test file defines %s, the runner runs %s" % (sorted(got), sorted(CLASSES)))
        return 7
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names):
        print("REFUSED: duplicate mutant names")
        return 2
    chosen = [m for m in MUTANTS if not argv or m[0] in argv]
    with tempfile.TemporaryDirectory() as td:
        rc, tail = run_suite(mirror(td))
    if rc != 0:
        print("REFUSED: the unmutated suite fails:\n" + tail)
        return 7
    print("baseline suite passes (%s); %d mutants; start %s" % (", ".join(CLASSES), len(chosen),
                                                                 time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())))
    survivors = []
    for name, f, old, new in chosen:
        with tempfile.TemporaryDirectory() as td:
            d = mirror(td)
            text = (d / f).read_text()
            if text.count(old) != 1:
                print("REFUSED: %s: the target occurs %d times in %s" % (name, text.count(old), f))
                return 2
            (d / f).write_text(text.replace(old, new))
            if f == T:
                r = subprocess.run([sys.executable, "-I", "-B", str(d / "make_driver.py"), str(d)], capture_output=True)
                if r.returncode != 0:
                    print("REFUSED: %s: the driver did not re-render" % name)
                    return 2
            rc, tail = run_suite(d)
        print("%-28s %s" % (name, "killed" if rc != 0 else "SURVIVED"), flush=True)
        if rc == 0:
            survivors.append(name)
    print("end %s: %d/%d killed%s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), len(chosen) - len(survivors),
                                     len(chosen), "" if not survivors else "; survivors: " + ", ".join(survivors)))
    return 0 if not survivors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
