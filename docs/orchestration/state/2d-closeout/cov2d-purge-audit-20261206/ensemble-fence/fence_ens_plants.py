"""Plant trials of fence_ens.py. Each plant copies the package dir, changes ONE thing (prot.txt's line 36, a script with
the launcher's pin re-filled, the tables, the launcher, fence-paths.txt, or the fence itself) and must come out NOT CLEAR
with its own named gate among the failed ones; the unchanged baseline must be CLEAR.
usage: python3 fence_ens_plants.py <M> <package dir> <fence_ens.py> <prot.txt> <new workdir>"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys

M, PKG, FENCE, PROT, W = sys.argv[1:6]
PY = sys.executable
os.mkdir(W)
T = json.load(open(PKG + "/tables/stage-tables.json"))
S, CFS = T["S"], T["cfs"]
NAMES = {"A": "stage_bank_dtn.py", "B": "stage_tape_login.py", "C": "stage_receipt_login.py", "L": "connect_ensemble_stage.sh"}
rows = []


def run(label, pkg, prot, fence, want):
    r = subprocess.run([PY, "-I", fence, M, pkg, prot], capture_output=True, text=True)
    out = r.stdout + r.stderr
    open(os.path.join(W, label + ".txt"), "w").write(out)
    fl = re.findall(r"^failed gates: (.*)$", out, re.M)
    last = out.strip().splitlines()[-1] if out.strip() else "<no output>"
    ok = (last == "FENCE CLEAR" and fl == ["none"]) if want is None else (last == "FENCE NOT CLEAR" and fl and ("'%s'" % want) in fl[0])
    rows.append("%-22s %-4s want=%-36s %s | %s" % (label, "OK" if ok else "BAD", want or "CLEAR", fl[0] if fl else "<none>", last))
    return ok


def copy(label):
    d = os.path.join(W, label)
    shutil.copytree(PKG, d)
    return d


def sub(path, old, new):
    s = open(path).read()
    assert s.count(old) == 1, (path, old[:60])
    open(path, "w").write(s.replace(old, new))


def repin(d):
    lp = os.path.join(d, NAMES["L"])
    s = open(lp).read()
    for k in "ABC":
        h = hashlib.sha256(open(os.path.join(d, NAMES[k]), "rb").read()).hexdigest()
        s = re.sub(r"^S%s_SHA=[0-9a-f]+$" % k, "S%s_SHA=%s" % (k, h), s, flags=re.M)
    open(lp, "w").write(s)


def plant_file(label, which, old, new, want, re_pin=True):
    d = copy(label)
    sub(os.path.join(d, NAMES.get(which, which)), old, new)
    if re_pin and which in "ABC":
        repin(d)
    return run(label, d, PROT, FENCE, want)


def plant_prot(label, line, want):
    p = os.path.join(W, label + ".prot")
    ls = [l for l in open(PROT) if l.strip()]
    open(p, "w").write("".join(ls[:35]) + line + "\n")
    return run(label, PKG, p, FENCE, want)


def plant_tables(label, fn, want):
    d = copy(label)
    tp = os.path.join(d, "tables", "stage-tables.json")
    t = json.load(open(tp))
    fn(t)
    json.dump(t, open(tp, "w"), indent=1, sort_keys=True)
    return run(label, d, PROT, FENCE, want)


def plant_fence(label, old, new, want):
    f = os.path.join(W, label + "-fence.py")
    s = open(FENCE).read()
    assert s.count(old) == 1, old[:60]
    open(f, "w").write(s.replace(old, new))
    return run(label, PKG, PROT, f, want)


head = "fence_ens.py plant trials at main %s; fence %s; package launcher %s" % (
    M, hashlib.sha256(open(FENCE, "rb").read()).hexdigest(),
    hashlib.sha256(open(os.path.join(PKG, NAMES["L"]), "rb").read()).hexdigest())
run("baseline", PKG, PROT, FENCE, None)
# --- the 36
b0 = T["bank"][0][0]
plant_prot("prot-staged", S + "/bank/" + b0, "vs 36 touched")
plant_prot("prot-S", S, "vs 36 touched")
plant_prot("prot-cfs-src", CFS + "/" + b0, "vs 36 touched")
plant_prot("prot-cfs-dir", CFS, "vs 36 touched")
plant_prot("prot-exist", T["exist"][0], "vs 36 touched")
plant_prot("prot-exist-dir", T["exist"][0].rsplit("/", 1)[0], "vs 36 touched")
plant_prot("prot-netrc", "/global/homes/j/josephrb/.netrc", "vs 36 touched")
plant_prot("prot-interp", "/global/homes/j/josephrb/.conda/envs/root_6_28", "vs 36 touched")
# --- the scripts (the launcher's pin re-filled, so only the script gate can see it)
plant_file("A-listdir-cfs", "A", '    say(step="pass1", files=len(BANK))', '    say(step="pass1", files=len(BANK)); os.listdir(CFS)', "scripts")
plant_file("A-rename", "A", '            os.link(part, final)', '            os.rename(part, final)', "scripts")
plant_file("A-cfs-moved", "A", 'CFS = "%s"' % CFS, 'CFS = "%s-x"' % CFS, "scripts")
plant_file("A-bank-row", "A", T["bank"][0][2], "0" * 64, "scripts")
plant_file("A-no-liftcheck", "A", "    mount = lift_check()\n", "    mount = None\n", "scripts")
plant_file("A-py-want", "A", "PY_WANT = (3, 9, 25)", "PY_WANT = (3, 9, 18)", "scripts")
plant_file("A-not-gpfs", "A", '    if any(r[1] != b"gpfs" for _, r in at):', '    if any(r[1] not in (b"gpfs", b"nfs") for _, r in at):', "scripts")
plant_file("A-no-cover-check", "A", '    if covering:\n', '    if covering and False:\n', "scripts")
plant_file("A-mounts-file", "A", 'MOUNTS = "/proc/self/mountinfo"', 'MOUNTS = "/proc/self/mounts"', "scripts")
plant_file("B-unlink-free", "B", '    if os.path.lexists(part):\n        end(1, "%s exists (a human looks)" % part)',
           '    if os.path.lexists(part):\n        os.unlink(part)', "scripts")
plant_file("B-orig", "B", '                how = place(dest(r["dest"]), r["size"], r["sha256"], f)',
           '                how = place(dest(r["orig"]), r["size"], r["sha256"], f)', "scripts")
plant_file("B-hsi-other", "B", 'HSI = "/usr/bin/hsi"', 'HSI = "/usr/local/bin/hsi"', "scripts")
plant_file("B-extractall", "B", '                f = tf.extractfile(m)', '                f = tf.extractfile(m); tf.extractall(S)', "scripts")
plant_file("B-second-subprocess", "B", '    tail = r.stdout.decode', '    subprocess.call(["true"])\n    tail = r.stdout.decode', "scripts")
plant_file("C-subprocess", "C", "import base64, hashlib, json, os, re, stat as st, sys, time",
           "import base64, hashlib, json, os, re, stat as st, subprocess, sys, time", "scripts")
plant_file("C-cfs-text", "C", 'CHUNK = 1 << 22', 'CHUNK = 1 << 22  # /global/cfs', "scripts")
plant_file("C-S-moved", "C", 'S = "%s"\nROOTS' % S, 'S = "%s9"\nROOTS' % S, "scripts")
plant_file("C-scandir", "C", '        names = set(os.listdir(S + "/" + d))', '        names = set(os.listdir(S + "/" + d)); os.scandir(S)', "scripts")
# --- the tables
plant_tables("tab-member-dotdot", lambda t: t["tape"][0].__setitem__("member", "a/../" + t["tape"][0]["member"]), "tables")
plant_tables("tab-dest-outside", lambda t: t["tape"][0].__setitem__("dest", "/pscratch/sd/j/josephrb/elsewhere/x.npy"), "tables")
plant_tables("tab-scope", lambda t: t["tape"][-1].__setitem__("orig", [l.strip() for l in open(PROT) if l.strip()][0] + "/x"), "tape scope")
plant_tables("tab-hpss", lambda t: t["tars"]["f0b"].__setitem__("hpss", "/home/j/josephrb/other.tar"), "tables")
plant_tables("tab-exist-in-S", lambda t: t["exist"].__setitem__(0, t["S"] + "/x"), "tables")
plant_tables("tab-exist-cfs", lambda t: t["exist"].__setitem__(0, "/global/cfs/cdirs/m3246/josephrb/x"), "login x CFS")
# --- the launcher
plant_file("L-stdin-script", "L", 'step a "$HOST_A" "$RCMD_A" "$SNAP_A" 5700', 'step a "$HOST_A" "$RCMD_A" "$SA" 5700', "launcher")
plant_file("L-hash-script", "L", '  s=$(shasum -a 256 "$2")', '  s=$(shasum -a 256 "$1")', "launcher")
plant_file("L-stdin-checkout", "L", '    < "$script" > "$OUT/$x.out"', '    < "$SA" > "$OUT/$x.out"', "launcher")
plant_file("L-no-config-null", "L", '"$SSH" -F /dev/null -T', '"$SSH" -T', "launcher")
plant_file("L-no-identitiesonly", "L", ' -o IdentitiesOnly=yes', '', "launcher")
plant_file("L-snapcheck-c-gone", "L", 'snapcheck "$SC" "$SNAP_C" "$SC_SHA" || exit 3\n', '', "launcher")
plant_file("L-noclobber-gone", "L", 'set -o noclobber\n', '', "launcher")
plant_file("L-snaproot-tmpdir", "L", 'SNAPROOT=/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap', 'SNAPROOT=${TMPDIR:-/tmp}/ens-snap', "launcher")
plant_file("L-safe-dir-skip", "L", 'bad=$(safe_dir "$SNAPROOT") || { echo "REFUSED: $bad is not a plain directory of root or ours without group/other write"; exit 3; }\n', '', "launcher")
plant_file("L-group-write-ok", "L", '    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "$cur"; return 1; }', '    [ $(( 8#${BASH_REMATCH[2]} & 8#002 )) -eq 0 ] || { echo "$cur"; return 1; }', "launcher")
plant_file("L-perl-bare", "L", 'PERL=/usr/bin/perl', 'PERL=perl', "launcher")
plant_file("L-key-other", "L", 'KEY=/Users/josephbailey/.ssh/nersc\n', 'KEY=/Users/josephbailey/.ssh/id_ed25519\n', "launcher")
plant_file("L-no-trap", "L", "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/a.py\" \"$SNAPDIR/b.py\" \"$SNAPDIR/c.py\"; rmdir -- \"$SNAPDIR\"; }' EXIT\n", "", "launcher")
plant_file("L-no-proxyjump", "L", "-o ProxyJump=none ", "", "launcher")
plant_file("L-agent-on", "L", "-o ForwardAgent=no", "-o ForwardAgent=yes", "launcher")
plant_file("L-rcmd-a", "L", "RCMD_A='exec timeout -k 10 5400 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3",
           "RCMD_A='exec timeout -k 10 5400 nice -n 19 /usr/bin/python3", "launcher")
plant_file("L-host-a-saul", "L", "HOST_A=dtn01.nersc.gov", "HOST_A=saul.nersc.gov", "launcher")
plant_file("L-order", "L", 'step a "$HOST_A" "$RCMD_A" "$SNAP_A" 5700 || exit $?\nstep b "$HOST_L" "$RCMD_B" "$SNAP_B" 5700 || exit $?',
           'step b "$HOST_L" "$RCMD_B" "$SNAP_B" 5700 || exit $?\nstep a "$HOST_A" "$RCMD_A" "$SNAP_A" 5700 || exit $?', "launcher")
plant_file("L-wall", "L", 'step c "$HOST_L" "$RCMD_C" "$SNAP_C" 3900', 'step c "$HOST_L" "$RCMD_C" "$SNAP_C" 9000', "launcher")
plant_file("L-second-ssh", "L", 'echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"',
           '"$SSH" saul.nersc.gov true\necho "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"', "launcher")
plant_file("L-bare-ssh", "L", 'echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"',
           'ssh saul.nersc.gov true\necho "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"', "launcher")
plant_file("L-scp", "L", 'echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"',
           'scp x saul.nersc.gov:y\necho "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"', "launcher")
plant_file("L-pin-wrong", "L", "SB_SHA=", "SB_SHA=0", "launcher")
# --- fence-paths.txt
plant_file("fp-extra", "fence-paths.txt", "# lookup-only ancestors", "3 saul READ /pscratch/sd/j/josephrb/other.npz planted\n# lookup-only ancestors", "fence-paths.txt disagrees")
fpl = [l for l in open(os.path.join(PKG, "fence-paths.txt")) if l.startswith("3 saul LSTAT " + T["exist"][0] + " ")]
assert len(fpl) == 1, fpl
plant_file("fp-missing", "fence-paths.txt", fpl[0], "", "fence-paths.txt disagrees")
# --- the fence itself
plant_fence("fence-unnamed", "NAMED = {\n", "NAMED = set() and {\n", "atime-named token hits not named")
plant_fence("fence-unparsed", "    try:\n        walk(json.loads(", "    try:\n        if fn == files[0]:\n            raise ValueError('planted')\n        walk(json.loads(", "unparsed protected-path json at M")
open(os.path.join(W, "summary.txt"), "w").write(head + "\n" + "\n".join(rows) + "\n")
print(head)
print("\n".join(rows))
bad = [r for r in rows if " BAD " in r]
print("PLANTS OK (%d plants + baseline)" % (len(rows) - 1) if not bad else "PLANTS NOT OK: %d bad" % len(bad))
sys.exit(0 if not bad else 1)
