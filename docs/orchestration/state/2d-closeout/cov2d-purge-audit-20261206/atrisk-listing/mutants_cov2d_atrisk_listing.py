#!/usr/bin/env python3
"""Mutation driver for cov2d_atrisk_listing.py and connect_atrisk_listing.sh: each mutant is one exact-string
replacement in a temporary copy of one file (the old string must occur exactly once); the test runs against the copy
(MOD=<copy> for the script; for the launcher, the test is copied beside the mutated launcher and the real script);
KILLED iff the test exits non-zero. A baseline run of the unmutated test must pass first.
Usage: python3 -I -B mutants_cov2d_atrisk_listing.py"""
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cov2d_atrisk_listing.py")
LAUNCHER = os.path.join(HERE, "connect_atrisk_listing.sh")
TEST = os.path.join(HERE, "test_cov2d_atrisk_listing.py")
S, L = "script", "launcher"
MUTANTS = [
    # the protected listing's 19, carried (the root-gate pair is replaced by the inverted gate's mutants below)
    (S, "entries stat'ed following links", "s = e.stat(follow_symlinks=False)", "s = e.stat(follow_symlinks=True)"),
    (S, "descend into links too", "        if stat.S_ISDIR(s.st_mode):\n            subs.append((e.name, r))",
     "        if e.is_dir(follow_symlinks=True):\n            subs.append((e.name, r))"),
    (S, "directory opens lose O_NOATIME", "return os.O_RDONLY | os.O_DIRECTORY | NOATIME | os.O_NOFOLLOW",
     "return os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW"),
    (S, "directory opens lose O_NOFOLLOW", "return os.O_RDONLY | os.O_DIRECTORY | NOATIME | os.O_NOFOLLOW",
     "return os.O_RDONLY | os.O_DIRECTORY | NOATIME"),
    (S, "hook allows any open", "        if (flags & need) != need or flags & WRITE_FLAGS:", "        if False:"),
    (S, "hook allows write-flag directory opens", "if (flags & need) != need or flags & WRITE_FLAGS:", "if (flags & need) != need:"),
    (S, "hook allows listdir", '    elif event == "os.listdir":\n        TRIPS.append(event)\n        raise PermissionError("listing guard: os.listdir refused")\n', ""),
    (S, "hook allows scandir of a path", "        if not (args and isinstance(args[0], int)):", "        if False:"),
    (S, "guard self-test skipped", "    try:\n        open(os.devnull, \"rb\").close()\n    except PermissionError:\n        TRIPS.pop()\n        return True\n    raise Refusal(\"the guard did not refuse a plain open\")",
     "    return True"),
    (S, "subdirectory atime move not recorded", "            moved.append(srel)", "            pass"),
    (S, "root atime move not recorded", '        moved.append(".")', "        pass"),
    (S, "root type not checked", '    if not stat.S_ISDIR(st0.st_mode):\n        raise Refusal("root %s is not a directory" % root)\n', ""),
    (S, "budget not enforced", "        if len(out) >= budget:", "        if False:"),
    (S, "no O_NOATIME accepted", "    if NOATIME is None:\n        print(", "    if False:\n        print("),
    (S, "list sha not checked", "    if hashlib.sha256(PROTECTED.encode()).hexdigest() != PROTECTED_SHA256:", "    if False:"),
    (S, "symlinked root allowed", "        if os.path.realpath(r) != r:", "        if False:"),
    (S, "row drops nlink", "st.st_ctime_ns, st.st_nlink]", "st.st_ctime_ns]"),
    # the inverted root gate
    (S, "duplicate roots allowed", "    if len(set(ROOTS)) != len(ROOTS):", "    if False:"),
    (S, "roots outside P allowed", '    bad = [r for r in ROOTS if not r.startswith(P + "/")]', "    bad = []"),
    (S, "P itself allowed as a root", 'if not r.startswith(P + "/")]', 'if not r.startswith(P)]'),
    (S, "relation check dropped", "    bad = [[r, p] for r in ROOTS for p in prot if related(r, p)]", "    bad = []"),
    (S, "relation: equality not checked", 'return r == p or r.startswith(p + "/") or p.startswith(r + "/")',
     'return r.startswith(p + "/") or p.startswith(r + "/")'),
    (S, "relation: under not checked", 'return r == p or r.startswith(p + "/") or p.startswith(r + "/")',
     'return r == p or p.startswith(r + "/")'),
    (S, "relation: above not checked", 'return r == p or r.startswith(p + "/") or p.startswith(r + "/")',
     'return r == p or r.startswith(p + "/")'),
    (S, "relation: bare prefix counts as under", 'r.startswith(p + "/") or', 'r.startswith(p) or'),
    (S, "relation: bare prefix counts as above", 'p.startswith(r + "/")', 'p.startswith(r)'),
    (S, "missing root not recorded", '            rec["roots"][r] = {"missing": True}', '            pass'),
    (S, "a root added", '"fd-ct-5b-20261030/dumps", "fd-ct-5b-20261030/merged")]',
     '"fd-ct-5b-20261030/dumps", "fd-ct-5b-20261030/merged", "fd-ct-5b-20261030/runs")]'),
    (S, "main does not install the guard", "    try:\n        guard()\n    except Refusal as e:",
     "    try:\n        pass\n    except Refusal as e:"),
    (S, "budget does not carry across roots", "list_root(r, rows, MAX_ENTRIES - total, moved)",
     "list_root(r, rows, MAX_ENTRIES, moved)"),
    (S, "overflow not reported", 'rec["roots"][r] = {"overflow": True, "n": len(rows)}', 'rec["roots"][r] = {"n": len(rows)}'),
    (S, "other OSError not recorded", '        except OSError as e:                              # e.g. EACCES/EPERM on a root: record it, list the others\n            rec["roots"][r] = {"error": "%s: %s" % (type(e).__name__, e)}\n            continue\n', ""),
    (S, "protected count not checked", "    if len(prot) != 36:", "    if False:"),
    # the launcher
    (L, "launcher lists the protected script", "SCRIPT=$HERE/cov2d_atrisk_listing.py", "SCRIPT=$HERE/cov2d_protected_listing.py"),
    (L, "launcher writes under purge-audit", "OUT=/Users/josephbailey/cov2d-data/atrisk-listing/listing-$TS",
     "OUT=/Users/josephbailey/cov2d-data/purge-audit/listing-$TS"),
    (L, "launcher drops cfsquota", '; timeout 60 cfsquota m3246; echo "cfsquota m3246 rc=$?"', ""),
    (L, "launcher GO sha not compared", '[ "${s%% *}" = "$GOSHA" ] ||', 'true ||'),
    (L, "launcher sha format not checked", '[[ "$GOSHA" =~ ^[0-9a-f]{64}$ ]] ||', 'true ||'),
    (L, "launcher token format not checked", '[[ "$TOKEN" =~ ^ACK-COV2D-[A-Z0-9-]+$ ]] ||', 'true ||'),
    (L, "launcher usage not checked", '[ "$#" -eq 2 ] || { [ "$#" -eq 3 ] && [ "$3" = --check-only ]; } ||', 'true ||'),
    (L, "launcher remote timeout dropped", "RCMD='exec timeout -k 10 900 env -i", "RCMD='exec env -i"),
    (L, "launcher cert margin 1 s", '[ "$left" -ge 1800 ]', '[ "$left" -ge 1 ]'),
    (L, "launcher check-only connects", '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; exit 0; }',
     '[ "$FLAG" = --check-only ] && { echo "check-only: no connect made"; }'),
    (L, "launcher quota ssh reads the script", "  < /dev/null > \"$OUT/quota.txt\"", "  < \"$SCRIPT\" > \"$OUT/quota.txt\""),
]
# declared expected survivors (name -> reason): none
EXPECTED = []


def main():
    srcs = {S: open(SRC).read(), L: open(LAUNCHER).read()}
    base = subprocess.run([sys.executable, "-I", "-B", TEST], capture_output=True, text=True)
    print("baseline: rc", base.returncode)
    if base.returncode != 0:
        print("BASELINE FAILED"); print(base.stderr[-2000:]); return 2
    killed, bad = 0, []
    for which, name, old, new in MUTANTS:
        src = srcs[which]
        if src.count(old) != 1:
            print(f"ERROR {name}: old string occurs {src.count(old)} times"); bad.append(name); continue
        with tempfile.TemporaryDirectory() as td:
            if which == S:
                m = os.path.join(td, "cov2d_atrisk_listing.py")
                with open(m, "w") as fh:
                    fh.write(src.replace(old, new))
                r = subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, "MOD": m},
                                   capture_output=True, text=True)
            else:
                shutil.copy2(SRC, td)
                shutil.copy2(TEST, td)
                m = os.path.join(td, "connect_atrisk_listing.sh")
                with open(m, "w") as fh:
                    fh.write(src.replace(old, new))
                env = {k: v for k, v in os.environ.items() if k != "MOD"}
                r = subprocess.run([sys.executable, "-I", "-B", os.path.join(td, os.path.basename(TEST))], env=env,
                                   capture_output=True, text=True)
        if r.returncode != 0:
            killed += 1; print("KILLED", name)
        elif name in EXPECTED:
            print("EXPECTED-SURVIVOR", name)
        else:
            print("SURVIVED", name); bad.append(name)
    print(f"total {len(MUTANTS)} killed {killed}; declared expected survivors {len(EXPECTED)}")
    print("MUTANTS OK" if not bad else "MUTANTS FAILED: " + ", ".join(bad))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
