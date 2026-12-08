"""Mutants of the ENSEMBLE staging package: each is one exact substitution in a temp copy of this directory, after
which the launcher's script pins are recomputed in the copy (so a script mutant is judged by behaviour, not by its
pin) and test_ensemble_stage.py runs there (ENS_REPO points the static checks at this checkout). The unmutated copy
runs first (BASELINE) and must pass. Run: python3 -B mutants_ensemble_stage.py > mutants-ensemble-stage.txt"""
import hashlib, os, re, shutil, subprocess, sys, tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = subprocess.run(["git", "-C", HERE, "rev-parse", "--show-toplevel"], capture_output=True, text=True,
                      check=True).stdout.strip()
FILES = ["stage_bank_dtn.py", "stage_tape_login.py", "stage_receipt_login.py", "connect_ensemble_stage.sh",
         "make_stage_tables.py", "test_ensemble_stage.py", "carryover-697e3099.txt",
         "make_fence_paths.py", "fence-paths.txt"]
A, B, C, L = FILES[:4]
M = [
    ("A1 namespace: realpath test dropped", A, "and real in [r + \"/\" + name for r in ROOTS]\n    if not ok:\n        end(9 if not WROTE[0] else 1, \"namespace", "\n    if not ok:\n        end(9 if not WROTE[0] else 1, \"namespace"),
    ("A2 guarded_unlink: inode test dropped", A, "            or (cur.st_dev, cur.st_ino) != (made.st_dev, made.st_ino):", "            or False:"),
    ("A3 stage_one: plain unlink restored", A, "                guarded_unlink(dst, made)", "                os.unlink(dst)"),
    ("A4 link replaced by rename", A, "            os.link(part, final)", "            os.rename(part, final)"),
    ("A5 resume re-hash not compared", A, "            if got != sha:\n                end(1, \"%s exists and is not the table's file", "            if False:\n                end(1, \"%s exists and is not the table's file"),
    ("A6 partial verify dropped", A, "        if got != sha:\n            end(1, \"%s: the staged partial", "        if False:\n            end(1, \"%s: the staged partial"),
    ("A7 pass-1 size not checked", A, "        if not st.S_ISREG(s.st_mode) or s.st_size != size:\n            end(9, \"%s/%s: mode", "        if not st.S_ISREG(s.st_mode):\n            end(9, \"%s/%s: mode"),
    ("A8 end listing not compared", A, "    if names != sorted(b[0] for b in BANK):", "    if False:"),
    ("A9 rc 9 kept after a write", A, "    if rc == 9 and WROTE[0]:\n        rc = 1\n    try:\n        print(\"ENS-STAGE-A", "    if False:\n        rc = 1\n    try:\n        print(\"ENS-STAGE-A"),
    ("A10 carried atime check dropped", A, "            if after.st_atime_ns != before.st_atime_ns:", "            if False:"),
    ("A11 own_dir accepts any directory", A, "    if not st.S_ISDIR(s.st_mode) or s.st_uid != os.getuid() or os.path.realpath(p) != want:", "    if not st.S_ISDIR(s.st_mode):"),
    ("A12 swap guard: parent test dropped", A, "    if not (parent == real_s or parent.startswith(real_s + \"/\")) or not st.S_ISREG(cur.st_mode) \\\n            or (cur.st_dev", "    if not st.S_ISREG(cur.st_mode) \\\n            or (cur.st_dev"),
    ("A13 pre-link inode check dropped", A, "        if not same(os.lstat(part), made):\n            end(1, \"%s is no longer", "        if False:\n            end(1, \"%s is no longer"),
    ("A14 post-link unlink trusts lstat(final)", A, "        guarded_unlink(part, made)\n        copied += 1", "        guarded_unlink(part, os.lstat(final))\n        copied += 1"),
    ('A15 lift interpreter guard dropped', A, '    if v != PY_WANT:\n', '    if False:\n'),
    ('A16 lift mount fstype not checked', A, '        rows.append((unesc(fl[4]), unesc(fl[k + 1]), raw))\n', '        rows.append((unesc(fl[4]), b"gpfs", raw))\n'),
    ('A17 lift mount: first match, not deepest', A, '    deepest = max(len(r[0]) for _, r in cands)\n', '    deepest = len(cands[0][1][0])\n'),
    ('A18 lift interpreter pin loosened', A, 'PY_WANT = (3, 9, 25) ', 'PY_WANT = tuple(sys.version_info[:3]) '),
    ('A19 mount line not recorded', A, '        python=".".join(map(str, sys.version_info[:3])), cfs_mount=mount)\n', '        python=".".join(map(str, sys.version_info[:3])))\n'),
    ('A20 lift_check not called', A, '    mount = lift_check()\n    say(step="start"', '    mount = None\n    say(step="start"'),
    ('A21 a CFS lstat before the lift check', A, '    mount = lift_check()\n', '    os.lstat(CFS)\n    mount = lift_check()\n'),
    ('A22 only the visible row at the mount point is checked', A, '    if any(r[1] != b"gpfs" for _, r in at):\n', '    if at[-1][1][1] != b"gpfs":\n'),
    ('A23 B1: a later covering mount accepted', A, '    if covering:\n        end(9,', '    if False:\n        end(9,'),
    ('A24 B2: rows split by splitlines()', A, '    for raw in data.split(b"\\n"):\n', '    for raw in data.splitlines():\n'),
    ('A25 B2: fields split on any whitespace', A, '        fl = raw.split(b" ")\n', '        fl = raw.split()\n'),
    ('A26 B2: field count not checked', A, '        if k < 0 or len(fl) != k + 4 or b"" in fl', '        if k < 0 or b"" in fl'),
    ('A27 B2: mount point not unescaped', A, '        rows.append((unesc(fl[4]), unesc(fl[k + 1]), raw))\n', '        rows.append((fl[4], unesc(fl[k + 1]), raw))\n'),
    ('A28 B2: empty field accepted', A, '        if k < 0 or len(fl) != k + 4 or b"" in fl or', '        if k < 0 or len(fl) != k + 4 or'),
    ("B1 hard links allowed in a tar", B, "    if kinds.get(\"link\") or kinds.get(\"sym\"):", "    if kinds.get(\"sym\"):"),
    ("B2 member size not checked", B, "        if len(got) != 1 or not got[0].isreg() or got[0].size != r[\"size\"]:", "        if len(got) != 1 or not got[0].isreg():"),
    ("B3 hsi rc ignored", B, "    if r.returncode != 0:\n        end(1, \"hsi get", "    if False:\n        end(1, \"hsi get"),
    ("B4 tar size not checked", B, "    if not st.S_ISREG(s.st_mode) or s.st_size != spec[\"size\"]:\n        end(1, \"%s: %d bytes, the archiving", "    if not st.S_ISREG(s.st_mode):\n        end(1, \"%s: %d bytes, the archiving"),
    ("B5 member digest not checked", B, "    if h.hexdigest() != sha or n != size:", "    if False:"),
    ("B6 existing final accepted unchecked", B, "        if got != sha:\n            end(1, \"%s exists and is not the table's file", "        if False:\n            end(1, \"%s exists and is not the table's file"),
    ("B7 embedded flux text not checked", B, "    if hashlib.sha256(data).hexdigest() != flux[\"sha256\"] or len(data) != flux[\"size\"]:", "    if False:"),
    ("B8 dest prefix not checked", B, "    if not p.startswith(TABLE_S + \"/\"):\n        end(9, \"table destination", "    if False:\n        end(9, \"table destination"),
    ("B9 hsi executable not checked", B, "    if not (os.path.isfile(HSI) and os.access(HSI, os.X_OK)):", "    if False:"),
    ("B10 member name '..' allowed", B, "        if nm.startswith(\"/\") or \"..\" in PurePosixPath(nm).parts:", "        if False:"),
    ("B11 tape part existence not checked", B, "    if os.path.lexists(part):\n        end(1, \"%s exists (a human looks)\" % part)", "    if False:\n        end(1, \"%s exists (a human looks)\" % part)"),
    ("B12 pre-link inode check dropped", B, "    if not same(os.lstat(part), made):\n        end(1, \"%s is no longer", "    if False:\n        end(1, \"%s is no longer"),
    ("B13 hsi part unlinked again", B, "        end(1, \"%s appeared before its link; a human looks\" % local)\n", "        end(1, \"%s appeared before its link; a human looks\" % local)\n    os.unlink(part)\n"),
    ("C6 staged directories not checked", C, "    for d in sorted(want, key=lambda x: (x.count(\"/\"), x)):   # parents first", "    for d in []:   # parents first"),
    ("C7 mode 0444 not checked", C, "            or st.S_IMODE(s.st_mode) != 0o444:", "            or False:"),
    ("C1 nlink not checked", C, " or s.st_nlink != 1 or", " or"),
    ("C2 exactness not checked", C, "        if names != want[d]:", "        if False:"),
    ("C3 a differing digest passes", C, "    if bad:\n        end(1, \"%d staged files differ", "    if False:\n        end(1, \"%d staged files differ"),
    ("C4 RECEIPT prints the expected sha", C, "s.st_size, s.st_mtime_ns, got), flush=True)", "s.st_size, s.st_mtime_ns, sha), flush=True)"),
    ("C5 measure: change during read ignored", C, "    if key(a) != key(s) or key(z) != key(s) or n != size:", "    if n != size:"),
    ("L1 AC gate dropped", L, "*) echo \"REFUSED: not on AC power\"; exit 3 ;;", "*) ;;"),
    ("L2 window lock gate dropped", L, "[ -f \"$LOCK\" ] && /usr/bin/grep -qx \"token=$TOKEN\" \"$LOCK\" ||", "true ||"),
    ("L3 step b failure does not stop", L, "step b \"$HOST_L\" \"$RCMD_B\" \"$SNAP_B\" 5700 || exit $?", "step b \"$HOST_L\" \"$RCMD_B\" \"$SNAP_B\" 5700"),
    ("L4 cert gate zero", L, "[ \"$left\" -ge 15600 ]", "[ \"$left\" -ge 0 ]"),
    ("L5 GO sha gate dropped", L, "[ \"${l%% *}\" = \"$GOSHA\" ] ||", "true ||"),
    ("L6 script pin gate dropped", L, "  [ \"${s%% *}\" = \"$3\" ] ||", "  true ||"),
    ("L7 remote command loses env -i on C", L, "RCMD_C=\"exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19", "RCMD_C=\"exec timeout -k 10 3600 nice -n 19"),
    ('L8 the checkout is sent, not the snapshot', L, 'step a "$HOST_A" "$RCMD_A" "$SNAP_A" 5700', 'step a "$HOST_A" "$RCMD_A" "$SA" 5700'),
    ('L9 the checkout is hashed, not the snapshot', L, '  s=$(shasum -a 256 "$2") ||', '  s=$(shasum -a 256 "$1") ||'),
    ('L10 snapshots left behind', L, 'trap \'[ -n "$SNAPDIR" ] && { rm -f -- "$SNAPDIR/a.py" "$SNAPDIR/b.py" "$SNAPDIR/c.py"; rmdir -- "$SNAPDIR"; }\' EXIT\n', "trap '' EXIT\n"),
    ('L11 ssh ProxyJump from the config', L, '-o ProxyJump=none ', ''),
    ('L12 ssh agent forwarding from the config', L, '-o ForwardAgent=no ', ''),
    ('L13 ssh cert not pinned', L, '-o CertificateFile="$CERT" ', ''),
    ('L14 snapshot parent: owner not checked', L, '    { [ "${BASH_REMATCH[1]}" = 0 ] || [ "${BASH_REMATCH[1]}" = "$ME" ]; } || { echo "$cur"; return 1; }\n', '\n'),
    ('L15 ssh reads the user config', L, '"$SSH" -F /dev/null -T', '"$SSH" -T'),
    ('L16 ssh stdin can be nulled by config', L, '-o StdinNull=no ', ''),
    ('L17 snapshot parent: g/o write not checked', L, '    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "$cur"; return 1; }\n', '\n'),
    ('L18 snapshot parent: symlink accepted', L, '    [ -d "$cur" ] && [ ! -L "$cur" ] || { echo "$cur"; return 1; }\n', '    [ -d "$cur" ] || { echo "$cur"; return 1; }\n'),
    ('L19 snapshot parent: ancestors not checked', L, '    [ -d "$cur" ] && [ ! -L "$cur" ] || { echo "$cur"; return 1; }\n', '    [ "$cur" = "$p" ] || continue\n    [ -d "$cur" ] && [ ! -L "$cur" ] || { echo "$cur"; return 1; }\n'),
    ('L20 snapshot parent: sticky exception', L, '    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "$cur"; return 1; }\n', '    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || [ $(( 8#${BASH_REMATCH[2]} & 8#1000 )) -ne 0 ] || { echo "$cur"; return 1; }\n'),
    ('L21 snapshot made under $TMPDIR', L, 'SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/ens.XXXXXX")', 'SNAPDIR=$(/usr/bin/mktemp -d "${TMPDIR:-/tmp}/ens.XXXXXX")'),
    ('L22 perl from PATH', L, '  $CAFF "$PERL" -e ', '  $CAFF perl -e '),
    ('L23 caffeinate from PATH', L, 'CAFF="/usr/bin/caffeinate -is"\n', 'CAFF="caffeinate -is"\n'),
]


DECLARED = {   # survivors, each with the reason no local test can kill it
    "A11 own_dir accepts any directory": "equivalent here: the uid test needs a second user (not available locally), and "
        "the realpath test is implied by ns_check (realpath of $S) plus lstat S_ISDIR of each child, which a symlinked "
        "child fails before the realpath is reached",
    "A12 swap guard: parent test dropped": "unreachable: guarded_unlink is only called with $S/.partial/<name> paths built "
        "by the script itself; the inode test (A2, killed) is the guard cov2d asked for",
}


def pin(d):
    p = d + "/" + L
    s = open(p).read()
    for var, f in (("SA_SHA", A), ("SB_SHA", B), ("SC_SHA", C)):
        h = hashlib.sha256(open(d + "/" + f, "rb").read()).hexdigest()
        s = re.sub(r"^%s=[0-9a-f]{64}$" % var, "%s=%s" % (var, h), s, flags=re.M)
    open(p, "w").write(s)


def trial(name, f=None, old=None, new=None):
    d = tempfile.mkdtemp(prefix="ensmut-")
    try:
        for x in FILES:
            shutil.copy(HERE + "/" + x, d + "/" + x)
        shutil.copytree(HERE + "/tables", d + "/tables")
        if f:
            s = open(d + "/" + f).read()
            if s.count(old) != 1:
                return "NOT-APPLIED (%d matches)" % s.count(old)
            open(d + "/" + f, "w").write(s.replace(old, new))
            if f != L:
                pin(d)
        r = subprocess.run([sys.executable, "-B", d + "/test_ensemble_stage.py"], capture_output=True, text=True,
                           env=dict(os.environ, ENS_REPO=REPO), timeout=1800)
        fails = re.findall(r"^(?:FAIL|ERROR): (\S+)", r.stderr, re.M)
        return ("PASS" if r.returncode == 0 else "KILLED by %s" % ", ".join(sorted(set(fails))[:4]))
    finally:
        for dp, dn, fn in os.walk(d):
            for x in dn + fn:
                try:
                    os.chmod(os.path.join(dp, x), 0o755)
                except OSError:
                    pass
        shutil.rmtree(d)


def main():
    base = trial("BASELINE")
    print("BASELINE", base, flush=True)
    if base != "PASS":
        print("STOP: the unmutated copy does not pass")
        return 2
    k = s = n = 0
    for name, f, old, new in M:
        v = trial(name, f, old, new)
        if v == "PASS" and name in DECLARED:
            v = "SURVIVED (declared: %s)" % DECLARED[name]
        print("%-45s %s" % (name, v), flush=True)
        k += v.startswith("KILLED"); s += v == "PASS"; n += v.startswith("NOT-APPLIED")
    print("mutants=%d killed=%d declared_survivors=%d undeclared_survivors=%d not_applied=%d"
          % (len(M), k, len(M) - k - s - n, s, n))
    return 0 if s == 0 and n == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
