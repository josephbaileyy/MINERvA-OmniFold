"""Targeted mutants of the removal package, run on a temp copy outside the tree, baseline first. A mutant of the
template is followed by a regenerated payload and a re-pinned driver, so the tests see only the intended change.

    python3 -I -B mutants_ibucovf_run2_remove.py <this folder>
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile

SRC = sys.argv[1]
PY, GEN, SH, T = "ibucovf_run2_remove.py", "make_removal_manifest.py", "ibucovf_run2_remove.sh", "test_ibucovf_run2_remove.py"
OUTS = ("REMOVAL-MANIFEST.tsv", "HELD.tsv", "REMOVAL-TOTALS.txt", "ibucovf_run2_remove_payload.py")
M = [
 ("py", "O_NOFOLLOW dropped", "OPEN_DIR = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW", "OPEN_DIR = os.O_RDONLY | os.O_DIRECTORY"),
 ("py", "kind check dropped", '            if not KINDS[kind](s.st_mode):\n                out("STOP", "kind", rel)\n                stopped = 1\n                break', '            pass'),
 ("py", "size check dropped", '            if kind in "fl" and s.st_size != size:', '            if False:'),
 ("py", "size checked for files only", '            if kind in "fl" and s.st_size != size:', '            if kind == "f" and s.st_size != size:'),
 ("py", "device check dropped", '            if s.st_dev != rst.st_dev:', '            if False:'),
 ("py", "lstat follows links", "                s = os.lstat(name, dir_fd=pfd)", "                s = os.stat(name, dir_fd=pfd)"),
 ("py", "no stop: continue", '                out("STOP", f"size:{s.st_size}", rel)\n                stopped = 1\n                break', '                out("STOP", f"size:{s.st_size}", rel)\n                stopped = 1\n                continue'),
 ("py", "recursive delete of dirs", "                    os.rmdir(name, dir_fd=pfd)", "                    __import__('shutil').rmtree(name, dir_fd=pfd)"),
 ("py", "path-based unlink", "                    os.unlink(name, dir_fd=pfd)", "                    os.unlink(os.path.join(ROOT, rel))"),
 ("py", "manifest sha check dropped", '    if hashlib.sha256(raw).hexdigest() != MANIFEST_SHA256:', '    if False:'),
 ("py", "dotdot allowed", '        if rel != "." and (rel.startswith("/") or any(p in ("", ".", "..") for p in parts)):', '        if rel != "." and rel.startswith("/"):'),
 ("py", "repeat allowed", '    if len({r[2] for r in rows}) != len(rows):', '    if False:'),
 ("py", "root anywhere", '    if roots and (roots != [len(rows) - 1] or rows[-1][0] != "d"):', '    if False:'),
 ("py", "root realpath check dropped", "    if not stat.S_ISDIR(st.st_mode) or os.path.realpath(ROOT) != ROOT:", "    if not stat.S_ISDIR(st.st_mode):"),
 ("py", "root removed though held", '    if not stopped and rows[-1][2] == ".":', '    if not stopped:'),
 ("py", "STOP exits 1", "    return 3 if stopped else 0\n", "    return 1 if stopped else 0\n"),
 ("py", "check order dropped", '        if f[2] != rel:', '        if False:'),
 ("py", "check STOP-last dropped", '            if i != len(body) - 1:', '            if False:'),
 ("py", "check kind dropped", '        elif f[0] in ("DONE", "ABSENT") and f[1] == kind:', '        elif f[0] in ("DONE", "ABSENT"):'),
 ("py", "check END counts dropped", '    if [int(x) for x in end[1:]] != [done, absent, stopped, len(rows)]:', '    if False:'),
 ("py", "lstat error crashes", '            except OSError as e:\n                out("STOP", f"lstat:{type(e).__name__}", rel)\n                stopped = 1\n                break\n', ''),
 ("py", "root lstat error crashes", '        except OSError as e:\n            out("STOP", f"lstat:{type(e).__name__}", ".")\n            stopped = 1\n', ''),
 ("py", "rows written as text", '    sys.stdout.buffer.write(("\\t".join(str(x) for x in fields) + "\\n").encode("utf-8"))', '    sys.stdout.write("\\t".join(str(x) for x in fields) + "\\n")'),
 ("py", "check truncation allowed", '    if not stopped and len(body) != len(rows):', '    if False:'),
 ("py", "check STOP reason dropped", '            if not f[1]:', '            if False:'),
 ("sh", "summary vs exit dropped", 'if (s["complete"], s["stopped"]) != want:', 'if False:'),
 ("gen", "stage equality dropped", '              and any(src in l and sha in l for l in records[rec]))', '              )'),
 ("gen", "unmatched outputs kept", '        if f[2] == "matched":', '        if True:'),
 ("gen", "deploy git-set check dropped", ' or gitset != listed_git or ', ' or '),
 ("gen", "held ancestors not blocked", '            raise SystemExit(f"REFUSED: the held path {h} is not listed")\n        blocked.update(ancestors(h))', '            raise SystemExit(f"REFUSED: the held path {h} is not listed")'),
 ("gen", "unlisted held allowed", '        if h not in rows:\n            raise', '        if False:\n            raise'),
 ("gen", "dirs shallowest first", 'key=lambda r: (-r.count("/"), r))', 'key=lambda r: (r.count("/"), r))'),
 ("gen", "errors/xdev allowed", '    if len(end) != 6 or end[0] != "END" or end[3] != "0" or end[4] != "0":', '    if len(end) != 6 or end[0] != "END":'),
 ("gen", "kind o allowed", '        if kind not in ("d", "f", "l") or not size.isdigit() or enc != "raw":', '        if not size.isdigit() or enc != "raw":'),
 ("gen", "repeat allowed", '        if rel in rows:\n            raise', '        if False:\n            raise'),
 ("gen", "input pin dropped", '    if hashlib.sha256(data).hexdigest() != PINS[path]:', '    if False:'),
 ("py", "held overlap dropped", '        if rel in hs or rel in above or (rel == "." and hs):', '        if False:'),
 ("py", "held-above dropped", '        if rel in hs or rel in above or (rel == "." and hs):', '        if rel in hs or (rel == "." and hs):'),
 ("py", "held at run time dropped", '        if rel in hs:\n            out("STOP", "held", rel)', '        if False:\n            out("STOP", "held", rel)'),
 ("py", "held sha check dropped", '    if hashlib.sha256(raw).hexdigest() != HELD_SHA256:', '    if False:'),
 ("sh", "GO sha check dropped", '[ "$SELF" = "$GOSHA" ] || { echo "REFUSED: this script is $SELF, not the GO\'s $GOSHA"; exit 3; }', 'true'),
 ("sh", "payload pin dropped", '[ "${s%% *}" = "$PY_SHA" ] || { echo', 'true || { echo'),
 ("sh", "token lock check dropped", '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" || { echo "REFUSED: no held cov2d window with token $TOKEN"; exit 3; }', 'true'),
 ("sh", "launch_by check dropped", '    || { echo "REFUSED: the window lock has no single launch_by_utc still in the future"; exit 3; }', '    || true'),
 ("sh", "check-only connects", '[ "$FLAG" = --check-only ] && exit 0', 'true'),
 ("sh", "remote rc 1 taken as a stop", '[ "$rc" -eq 0 ] || [ "$rc" -eq 3 ] ||', '[ "$rc" -eq 0 ] || [ "$rc" -eq 3 ] || [ "$rc" -eq 1 ] ||'),
 ("sh", "stop reported OK", '[ "$rc" -eq 0 ] || { echo "STOPPED', 'true || { echo "STOPPED'),
 ("py", "remote wall dropped", "    signal.alarm(WALL_S)\n", "    signal.alarm(0)\n"),
 ("py", "root swap check dropped", "    if (rst.st_dev, rst.st_ino) != (st.st_dev, st.st_ino):", "    if False:"),
 ("py", "root gone before rmdir crashes", '        except FileNotFoundError:\n            out("ABSENT", "d", ".")\n            absent += 1\n', ''),
 ("py", "malformed held line allowed", "        if len(f) != 4 or f[0] not in KINDS or not f[1].isdigit() or not plain(f[2]) or not f[3]:", "        if len(f) != 4:"),
 ("sh", "pmset failure ignored", 'batt=$("$PMSET" -g batt) || { echo "REFUSED: pmset failed"; exit 3; }', 'batt=$("$PMSET" -g batt)'),
 ("sh", "AC gate dropped", 'case "$batt" in "Now drawing from \'AC Power\'"*) ;; *) echo "REFUSED: not on AC power"; exit 3 ;; esac', 'true'),
 ("sh", "ioreg failure ignored", 'lid=$("$IOREG" -r -k AppleClamshellState -d 4) || { echo "REFUSED: ioreg failed"; exit 3; }', 'lid=$("$IOREG" -r -k AppleClamshellState -d 4)'),
 ("sh", "lid gate dropped", 'case "$lid" in *\'"AppleClamshellState" = No\'*) ;; *) echo "REFUSED: the lid is not open"; exit 3 ;; esac', 'true'),
 ("sh", "cert time gate dropped", '[ "$left" -gt 1800 ] 2>/dev/null ||', 'true ||'),
 ("sh", "existing OUT reused", 'mkdir "$OUT" ||', 'mkdir -p "$OUT" ||'),
 ("sh", "check failure ignored", '    || { echo "REFUSED: the output check failed (see check.txt)"; exit 7; }', '    || true'),
 ("sh", "local wall dropped", 'caffeinate -i /usr/bin/perl -e \'alarm shift; exec @ARGV or exit 127\' "$SSH_WALL_S" \\\n    "$SSH"', 'caffeinate -i "$SSH"'),
]


def run(d):
    return subprocess.run([sys.executable, "-I", "-B", T], cwd=d, capture_output=True, text=True,
                          timeout=900).returncode


def regenerate(d):
    for o in OUTS:
        os.unlink(os.path.join(d, o))
    subprocess.run([sys.executable, "-I", "-B", GEN], cwd=d, check=True, capture_output=True)
    h = hashlib.sha256(open(os.path.join(d, OUTS[3]), "rb").read()).hexdigest()
    s = open(os.path.join(d, SH)).read()
    open(os.path.join(d, SH), "w").write(re.sub(r"^PY_SHA=[0-9a-f]{64}$", "PY_SHA=" + h, s, flags=re.M))


with tempfile.TemporaryDirectory() as base:
    def copy(name):
        d = os.path.join(base, name, "run2-removal", "package")
        shutil.copytree(SRC, d)
        # the generator reads committed inputs outside the package: copy each to the same relative place
        for r in (os.path.join("..", "..", "receipts", "connects-20261207", "run2-list-20261207T131558Z", "raw.tsv"),
                  os.path.join("..", "..", "receipts", "connects-20261202", "stage-20261202T130521Z", "staged.txt"),
                  os.path.join("..", "..", "..", "receipts-cov2d", "staging", "manifest.tsv"),
                  os.path.join("..", "..", "..", "receipts-ibub", "connect", "run-61924744", "connect-run.log.txt")):
            dst = os.path.normpath(os.path.join(d, r))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copy2(os.path.normpath(os.path.join(SRC, r)), dst)
        return d
    b = copy("baseline")
    rc0 = run(b)
    print("baseline rc", rc0)
    if rc0 != 0:
        sys.exit("the baseline fails: no mutant result means anything")
    killed = 0
    for i, (f, name, a, c) in enumerate(M):
        d = copy("m%02d" % i)
        fn = os.path.join(d, {"py": PY, "gen": GEN, "sh": SH}[f])
        t = open(fn).read()
        assert t.count(a) == 1, (name, t.count(a))
        open(fn, "w").write(t.replace(a, c))
        if f in ("py", "gen"):
            try:
                regenerate(d)
            except subprocess.CalledProcessError:
                print("%-34s %s" % (name, "KILLED (the generator refuses)"))
                killed += 1
                continue
        k = run(d) != 0
        killed += k
        print("%-34s %s" % (name, "KILLED" if k else "SURVIVED"))
    print("killed %d of %d" % (killed, len(M)))
