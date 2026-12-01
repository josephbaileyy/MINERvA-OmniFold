"""Mutation run for the pscratch removal: each mutant must make the test suite fail.

Each mutant is applied to a COPY of the package laid out at the repository depth (nothing in this directory is
edited). The copy holds the package, the manifest package beside it (the tests run the bound manifest job to make the
removal's inputs), IBUCOV-F's decide and jobs (the driver's fence), and a link to the repository's nd-unfolding (the
layout check). The driver tests render the driver from the copy's template themselves.
The runner refuses (exit 7, CLASS-LIST) unless the test file's TestCase classes are exactly CLASSES.
usage: OMP_NUM_THREADS=1 nice -n 10 python3 -I -B mutants_ibucovf_remove.py [--jobs N] [NAME ...]
    --jobs N runs N mutants at once (each in its own copy); results print in the list's order.
"""
import ast
import concurrent.futures
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
REL = HERE.relative_to(HERE.parents[7])
CLASSES = ("Builder", "Job", "Check", "Driver")
PKG = ("ibucovf_remove_job.py", "ibucovf_remove_check.py", "build_removal_list.py", "ibucovf_remove.template.sh",
       "make_driver.py", "test_ibucovf_remove.py")
MPKG = ("ibucovf_manifest_job.py", "ibucovf_manifest_check.py", "test_ibucovf_manifest.py")
J, B, C, T = "ibucovf_remove_job.py", "build_removal_list.py", "ibucovf_remove_check.py", "ibucovf_remove.template.sh"

MUTANTS = [
    # the job: flags, traversal, identity
    ("j-noatime-off", J, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | os.O_NOFOLLOW"),
    ("j-nofollow-off", J, "return os.O_RDONLY | na | os.O_NOFOLLOW", "return os.O_RDONLY | na"),
    ("j-noatime-missing-ok", J, 'raise Refuse("O_NOATIME is not available on this host")', "na = 0"),
    ("j-anchored-follows", J, "nfd = os.open(c, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)",
     "nfd = os.open(c, os.O_RDONLY | os.O_DIRECTORY, dir_fd=fd)"),
    ("j-open-check-off", J, "if not stat.S_ISREG(st_open.st_mode) or ident(st_open) != ident(st_list):",
     "if not stat.S_ISREG(st_open.st_mode):"),
    ("j-after-read-off", J, "if ident(st_after) != ident(st_list):", "if False:"),
    # the job: the decisions before an unlink
    ("j-size-mtime-off", J, "if st.st_size != size or st.st_mtime_ns != mt:", "if False:"),
    ("j-scratch-digest-off", J, "        if h != digest:\n", "        if False:\n"),
    ("j-cfs-digest-off", J, "        if ch != digest:\n", "        if False:\n"),
    ("j-not-regular-ok", J, '            self.record("KEEP", r, "not a regular file")\n            return\n',
     "            pass\n"),
    ("j-link-target-off", J, "if t != target or ct != target:", "if False:"),
    ("j-link-cfs-off", J, "if t != target or ct != target:", "if t != target:"),
    ("j-unlisted-off", J, "            self.unlisted(sub, r)\n", "            pass\n"),
    ("j-root-unlisted-off", J, '            self.unlisted(sfd, "")\n', ""),
    ("j-keep-stop-off", J, 'if action == "KEEP" and self.c["KEEP"] > KEEP_STOP_FRACTION * self.nondir:', "if False:"),
    ("j-keep-stop-ge", J, 'self.c["KEEP"] > KEEP_STOP_FRACTION * self.nondir', 'self.c["KEEP"] >= KEEP_STOP_FRACTION * self.nondir'),
    ("j-notreached-off", J, '            self.log.line("NOTREACHED", self.name, self.ent[rel][0], rel, "")\n', "            pass\n"),
    ("j-rmdir-root-off", J, "                os.rmdir(base, dir_fd=pfd)\n", "                pass\n"),
    ("j-absent-as-keep", J, "        if st is None:\n            self.record(\"ABSENT\" if why == \"ABSENT\" else \"KEEP\", r, \"\" if why == \"ABSENT\" else why)\n            return\n        if not stat.S_ISREG",
     "        if st is None:\n            self.record(\"KEEP\", r, why)\n            return\n        if not stat.S_ISREG"),
    ("j-exit-always-0", J, 'return 0 if closed and all(r["result"] == "COMPLETE" for r in results) else 8', "return 0"),
    # the job: the inputs
    ("j-list-sha-off", J, 'if sha256_bytes(lbytes) != cfg.get("list_sha256"):', "if False:"),
    ("j-summary-sha-off", J, 'if sha256_bytes(sbytes) != cfg.get("summary_sha256"):', "if False:"),
    ("j-eligible-off", J, 'if s is None or s.get("verdict") != "ELIGIBLE":', "if s is None:"),
    ("j-dirs-match-off", J, "            if s.get(k) != it[k]:\n", "            if False:\n"),
    ("j-counts-off", J, 'if (got["f"], got["l"], got["d"]) != (s["regular"], s["links"], s["dirs"]) or s.get("other", 0) != 0:',
     "if False:"),
    ("j-bad-rel-off", J, "if item not in lst or kind not in KINDS or bad_rel(rel) or rel in lst[item]:",
     "if item not in lst or kind not in KINDS or rel in lst[item]:"),
    ("j-parent-off", J, 'if parent and ent.get(parent, ("",))[0] != "d":', "if False:"),
    ("j-out-empty-off", J, "        if os.listdir(out_fd):\n", "        if False:\n"),
    ("j-relstat-off", J, "        if st2 is None or ident(st2) != ident(st):\n", "        if False:\n"),
    ("j-bad-name-off", J, "        if any(bad_name(n) for n in names):\n", "        if False:\n"),
    ("j-walk-names-off", J, "        self.check_names(os.listdir(sfd), rel)\n", ""),
    ("j-error-stop-off", J, '        except Exception as e:                    # an I/O error mid-walk', '        except ZeroDivisionError as e:  # an I/O error mid-walk'),
    ("j-short-write", J, "            b = b[n:]\n", "            b = b\"\"\n"),
    ("j-nocfs-unlisted-off", J, "                            self.unlisted(s2, c)\n", ""),
    ("j-parent-missing-absent", J, '            return self.not_reached("the scratch root\'s parent cannot be opened: %s"\n                                    % (getattr(e, "strerror", None) or e))\n',
     '            for rel in sorted(self.ent):\n                self.record("ABSENT", rel)\n            self.log.line("ROOT", self.name, "d", ".", "ABSENT")\n            return "COMPLETE"\n'),
    ("j-fstat-unguarded", J, '        except OSError as e:\n            if stopped is None:\n                stopped = "error: fstat of the root',
     '        except ZeroDivisionError as e:\n            if stopped is None:\n                stopped = "error: fstat of the root'),
    ("j-tick-before-done", J, "        if rel in self.ent:\n            self.done.add(rel)\n        self.log.tick()\n",
     "        self.log.tick()\n        if rel in self.ent:\n            self.done.add(rel)\n"),
    ("j-rmdir-inode-off", J, "if now is None or not stat.S_ISDIR(now.st_mode) or (now.st_dev, now.st_ino) != (st.st_dev, st.st_ino):", "if False:"),
    ("j-link-relstat-off", J, "if st2 is None or not stat.S_ISLNK(st2.st_mode) or ident(st2) != ident(st):", "if False:"),
    ("j-nocfs-absent-off", J, '                if w == "ABSENT":\n                    self.absent_below(c)', '                if False:\n                    self.absent_below(c)'),
    ("j-close-exit-0", J, "return 0 if closed and all(", "return 0 if all("),
    ("j-stop-fsync-unguarded", J, "            try:\n                self.log.tick()\n            except OSError:                       # the key has its one line; keep logging the rest\n                pass\n",
     "            self.log.tick()\n"),
    ("j-torn-unmarked", J, "            if wrote:\n                self.torn = True\n", "            pass\n"),
    ("j-absent-loop-unguarded", J, 'except Exception as e:\n                if self.log.torn:\n                    raise\n                return self.not_reached("error: %s %s"',
     'except ZeroDivisionError as e:\n                if self.log.torn:\n                    raise\n                return self.not_reached("error: %s %s"'),
    ("j-root-line-unguarded", J, "        except Exception as e:                    # the ROOT line could not be written",
     "        except ZeroDivisionError as e:  # the ROOT line could not be written"),
    ("j-summary-unguarded", J, "    except OSError as e:                          # the log is closed and fetchable: exit 8, never 1",
     "    except ZeroDivisionError as e:  # the log is closed and fetchable: exit 8, never 1"),
    # the builder
    ("b-sums-pin-off", B, "    if receipt != sums_sha:\n", "    if False:\n"),
    ("b-sums-verify-off", B, "if p.is_symlink() or not p.is_file() or sha(p.read_bytes()) != h:", "if False:"),
    ("b-eligible-off", B, 'if s["verdict"] != "ELIGIBLE" or probs or s["problems"] != 0:', "if False:"),
    ("b-cfs-digest-off", B, 'if key not in sd or sd[key] != cd.get(key) or c is None or c[0] != "f":',
     "if key not in sd:"),
    ("b-link-off", B, 'if c is None or c[0] != "l" or c[3] != target or not target:', "if False:"),
    ("b-counts-off", B, 'if got != (s["regular"], s["links"], s["dirs"]) or s["other"] != 0:', "if False:"),
    ("b-gz-mtime", B, "compresslevel=9, mtime=0)", "compresslevel=9)"),
    ("b-overwrite", B, 'with open(dest / "removal-list.tsv", "xb") as f:', 'with open(dest / "removal-list.tsv", "wb") as f:'),
    # the checker
    ("c-missing-off", C, "        if missing:\n", "        if False:\n"),
    ("c-dup-off", C, '        if rel in r["acts"]:\n', "        if False:\n"),
    ("c-kind-act-off", C, 'if act not in (DIR_ACTS if kind == "d" else FILE_ACTS):', "if False:"),
    ("c-unlisted-listed-off", C, "            if rel in lst[item]:\n", "            if False:\n"),
    ("c-counts-off", C, 'if summ[item]["counts"] != r["counts"] or summ[item]["listed"] != len(lst[item]):', "if False:"),
    ("c-result-off", C, 'if summ[item]["result"] != implied:', "if False:"),
    ("c-sums-off", C, "if sums.get(n) != sha((out / n).read_bytes()):", "if False:"),
    ("c-trunc-off", C, '    if text and not text.endswith("\\n"):\n        raise Bad(f"{out}: removal.log', '    if False:\n        raise Bad(f"{out}: removal.log'),
    ("c-after-close-off", C, '        if r["closing"] is not None:\n', "        if False:\n"),
    ("c-union-twice-off", C, "                    if rel in removed:\n", "                    if False:\n"),
    ("c-list-sha-off", C, 'if sha(lb) != cfg["list_sha256"]:', "if False:"),
    ("c-unlisted-dup-off", C, '            if rel in r["unlisted"]:\n', "            if False:\n"),
    ("c-rmdir-kept-off", C, 'if a == "RMDIR" and any(k.startswith(rel + "/") for k in kept):', "if False:"),
    ("c-root-kept-off", C, 'if r["closing"] == "ROOT" and r["root"] == "RMDIR" and kept:', "if False:"),
    ("c-root-absent-off", C, 'if r["closing"] == "ROOT" and r["root"] == "ABSENT" and (', "if False and ("),
    ("c-dir-absent-off", C, '            if any(k in r["unlisted"] or r["acts"].get(k) not in ("ABSENT", "NOTREACHED") for k in below):',
     "            if False:"),
    ("c-stop-root", C, '            if r["closing"] == "ROOT":\n                if root_removed', '            if True:\n                if root_removed'),
    # the driver template
    ("t-dirty-off", T, '[ -z "$st" ] || refuse 3 "the local checkout is dirty: ${st:0:200}"', ":"),
    ("t-run-required-off", T, '[[ "$RUN" =~ ^[1-9][0-9]?$ ]] || { echo "REFUSED: IBUCOVF_REMOVE_RUN must be 1..99"; exit 2; }', ":"),
    ("t-ns-fresh-off", T, "set -eC; test ! -e $NS; mkdir -m 700 $NS $NS/out;", "set -eC; mkdir -p -m 700 $NS $NS/out;"),
    ("t-fence-off", T, '|| refuse 5 "the fence: $(tail -1 "$OUT/fence.txt")"', "|| :"),
    ("t-canonical-off", T, '|| refuse 7 "a configured path is missing or not canonical; see canonical.txt"', "|| :"),
    ("t-testonly-off", T, '|| refuse 6 "sbatch --test-only refused the job script; see test-only.txt"', "|| :"),
    ("t-xfer-off", T, "#SBATCH -q xfer", "#SBATCH -q regular"),
    ("t-requeue", T, "#SBATCH --no-requeue", "#SBATCH --requeue"),
    ("t-name", T, "NAME=ibucovf_remove\n", "NAME=ibucovf_rm\n"),
    ("t-sacct-state-off", T, 'and rows[0][2] == "COMPLETED" and rows[0][3] == "0:0"', 'and rows[0][3] == "0:0"'),
    ("t-prior-count-off", T, '|| refuse 3 "run $RUN needs', '|| : "run $RUN needs'),
    ("t-unlogged-off", T, '|| refuse 3 "job $JID is not a logged $NAME submission"', "|| :"),
    ("t-jobrc-08", T, '[ "\\$rc" = 0 ] || [ "\\$rc" = 8 ]', '[ "\\$rc" = 0 ]'),
    ("t-jobrc-check-off", T, '[ "$jrc" = 1 ] || refuse 7 "the job\'s stdout has no single JOB-RC 0 or 8 line"', ":"),
    ("t-one-removal-off", T, '[ "$live" = 0 ] || refuse 5', ': || refuse 5'),
    ("t-lock-off", T, 'mkdir "$LOCK" 2>/dev/null || refuse 3', ': || refuse 3'),
    ("t-lock-never-released", T, '  rmdir "$LOCK" || refuse 7 "job $jid is submitted and logged', '  : || refuse 7 "job $jid is submitted and logged'),
    ("t-lock-released-after-sbatch", T, '[ -n "$LOCKED" ] && [ -z "$SBATCHED" ] && rmdir "$LOCK"', '[ -n "$LOCKED" ] && rmdir "$LOCK"'),
    ("t-lock-kept-on-refusal", T, '[ -n "$LOCKED" ] && [ -z "$SBATCHED" ] && rmdir "$LOCK"', ':'),
    ("t-check-only-off", T, '[ "$FLAG" = --check-only ] && { echo "check-only: every local gate passed; no connect made"; exit 0; }', ":"),
]


def test_classes(path):
    """Every TestCase subclass defined in the test file (by ast, through local bases)."""
    tree = ast.parse(Path(path).read_text())
    local = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            local[node.name] = [b.attr if isinstance(b, ast.Attribute) else getattr(b, "id", "") for b in node.bases]

    def is_case(name, seen=()):
        if name in seen:
            return False
        return any(b == "TestCase" or (b in local and is_case(b, seen + (name,))) for b in local.get(name, []))
    return tuple(n for n in local if is_case(n) and n != "Base")


def mirror(td):
    root = Path(td)
    d = root / REL
    d.mkdir(parents=True)
    for f in PKG:
        shutil.copy2(HERE / f, d)
    (d.parent / "pscratch-manifest").mkdir()
    for f in MPKG:
        shutil.copy2(HERE.parent / "pscratch-manifest" / f, d.parent / "pscratch-manifest")
    for f in ("ibucov_f_decide.py", "ibucov_f_jobs.py"):
        shutil.copy2(HERE.parent / f, d.parent)
    os.symlink(HERE.parents[7] / "nd-unfolding", root / "nd-unfolding")
    return d


def run_suite(d):
    env = dict(os.environ, OMP_NUM_THREADS="1", OPENBLAS_NUM_THREADS="1", MKL_NUM_THREADS="1",
               VECLIB_MAXIMUM_THREADS="1")
    r = subprocess.run([sys.executable, "-I", "-B", str(d / "test_ibucovf_remove.py"), *CLASSES], cwd=d, env=env,
                       capture_output=True, timeout=1800)
    return r.returncode, r.stdout.decode()[-300:] + r.stderr.decode()[-600:]


def one(m):
    name, f, old, new = m
    with tempfile.TemporaryDirectory() as td:
        d = mirror(td)
        text = (d / f).read_text()
        (d / f).write_text(text.replace(old, new))
        rc, tail = run_suite(d)
    return name, rc


def main(argv):
    jobs = 1
    if argv[:1] == ["--jobs"]:
        if len(argv) < 2 or not argv[1].isdigit() or not 1 <= int(argv[1]) <= 8:
            print("REFUSED: --jobs N, 1 <= N <= 8")
            return 2
        jobs, argv = int(argv[1]), argv[2:]
    got = test_classes(HERE / "test_ibucovf_remove.py")
    if set(got) != set(CLASSES):
        print("CLASS-LIST: the test file defines %s, the runner runs %s" % (sorted(got), sorted(CLASSES)))
        return 7
    names = [m[0] for m in MUTANTS]
    if len(set(names)) != len(names):
        print("REFUSED: duplicate mutant names")
        return 2
    chosen = [m for m in MUTANTS if not argv or m[0] in argv]
    for name, f, old, new in chosen:
        n = (HERE / f).read_text().count(old)
        if n != 1:
            print("REFUSED: %s: the target occurs %d times in %s" % (name, n, f))
            return 2
    with tempfile.TemporaryDirectory() as td:
        rc, tail = run_suite(mirror(td))
    if rc != 0:
        print("REFUSED: the unmutated suite fails:\n" + tail)
        return 7
    print("baseline suite passes (%s); %d mutants; %d at once; start %s" % (
        ", ".join(CLASSES), len(chosen), jobs, time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())), flush=True)
    survivors = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=jobs) as ex:
        for name, rc in ex.map(one, chosen):
            print("%-28s %s" % (name, "killed" if rc != 0 else "SURVIVED"), flush=True)
            if rc == 0:
                survivors.append(name)
    print("end %s: %d/%d killed%s" % (time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), len(chosen) - len(survivors),
                                     len(chosen), "" if not survivors else "; survivors: " + ", ".join(survivors)))
    return 0 if not survivors else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
