#!/usr/bin/env python3
"""INCIDENT 2 (section 10): the size of each eavail139 connect's path lists, from that connect's own list code.

Usage: listsize_connects.py [REV]   REV (default HEAD) is read with git show, so a connect at an older commit can be
                                    measured too (U-C before the fix: a0e3c631).
For each connect, the Python block that builds PATHS (the canonical check) and REUSED (the purge-age listing) runs
on that connect's own configs. The size is that of the list joined by single spaces, as it was sent in one argv.
"""
import os
import re
import subprocess
import sys
import tempfile

E = "docs/orchestration/state/v2-20261130/eavail139"
CONNECTS = [f"{E}/binding-u1/eavail139_u1_connect_ua.sh", f"{E}/binding-u1/eavail139_u1_connect_uc.sh",
            f"{E}/binding1/eavail139_b1_connect.sh", f"{E}/binding2/eavail139_b2_connect_pilot.sh",
            f"{E}/binding3/eavail139_b3p_connect.sh"]


def show(repo, rev, path):
    return subprocess.run(["git", "-C", repo, "show", f"{rev}:{path}"], capture_output=True, text=True,
                          check=True).stdout


def main(argv):
    rev = argv[0] if argv else "HEAD"
    repo = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                          check=True).stdout.strip()
    print(f"rev {subprocess.run(['git', '-C', repo, 'rev-parse', rev], capture_output=True, text=True).stdout.strip()}")
    with tempfile.TemporaryDirectory() as td:
        for rel in CONNECTS:
            t = show(repo, rev, rel)
            b = re.search(r"^B=(\S+)$", t, re.M).group(1)
            m = re.search(r'^CONFIGS="([^"]*)"$', t, re.M)
            cfgs = [f"{b}/{c}" for c in m.group(1).split()] if m else [f"{b}/config.json"]    # binding 1: one config
            files = []
            for c in cfgs:
                f = os.path.join(td, f"{len(files)}.json")
                open(f, "w").write(show(repo, rev, c))
                files.append(f)
            for var in ("PATHS", "REUSED"):
                code = re.findall(rf"\n  {var}=\$\((?:cd \"\$R\" && )?python3 -I -B -c '\n(.*?)'", t, re.S)
                if not code:
                    print(f"{rel} {var}: none")
                    continue
                p = subprocess.run([sys.executable, "-I", "-B", "-c", code[0], *files], capture_output=True, text=True)
                if p.returncode:
                    sys.exit(f"{rel} {var}: rc {p.returncode}: {p.stderr.strip()[-200:]}")
                ps = p.stdout.split()
                print(f"{rel} {var}: {len(ps)} paths, {len(' '.join(ps))} bytes ({len(cfgs)} configs)")


if __name__ == "__main__":
    main(sys.argv[1:])
