"""cov2d fence of the ENSEMBLE staging package (limitation-resolver; connect_ensemble_stage.sh + stage_bank_dtn.py +
stage_tape_login.py + stage_receipt_login.py + tables/stage-tables.json). Every path set is derived here from the
tables and the scripts' own constants, not from the package's fence-paths.txt, which is then cross-checked.
 CONNECT 1 dtn01 (the only CFS reader; the director's bac9e099 rev 4 lift, conditional, 12-08):
   READ   the 701 bank files CFS/<name> by exact path (stage_one: O_NOATIME|O_NOFOLLOW, atime refusal);
   LSTAT  CFS (directory, own realpath), each CFS/<name> (pass 1), $S and realpath components;
   LIST   $S/bank, $S/.partial;  WRITE only under $S (bank/, .partial/).
 CONNECT 2 saul: HPSS-GET the 4 tars (hsi -q get, into $S/.tape); WRITE only under $S; READ only own files under $S,
   /usr/bin/hsi, the interpreter and the login shell's dotfiles; no listing.
 CONNECT 3 saul: READ the 751 staged files under $S (O_NOATIME); LIST the staged directories under $S;
   LSTAT the 8 'exist' paths (lstat only) and $S.
Gates (the director, 12-08, in writing: ensemble/director-scope-20261208.txt):
 - the launcher: pins of the three scripts, the exact three remote commands and hosts, the hashed snapshot bytes sent,
   ssh with no proxy, no agent forwarding and the gated cert, exactly one ssh call site, three steps in order;
 - the scripts: constants equal the tables; embedded tables equal the json; listings exactly the named calls; no
   glob/walk/scandir/rename/replace/rmdir/remove/shutil/network/extract; subprocess only connect 2's one hsi get;
   os.unlink only inside guarded_unlink; the tape rows' 'orig' never read by code;
 - every touched path (read, listed, lstat'ed, written; interpreters) vs the 36 and the union at M: any relation gates;
   an ancestor gates if it is or is under a protected path;
 - login x CFS: connects 2 and 3 touch no /global/cfs path;
 - the tape members' protected originals: exactly {9, 10, 12, 14, 15, 22, 23} plus f0b's 2 members, which map to none;
 - the 4 HPSS paths exactly; tables destinations under $S and normalized; member names relative, no '..';
 - fence-paths.txt agrees with the derived sets;
 - atime-named files at M holding a token of a touched path: exactly NAMED below.
usage: python3 fence_ens.py <M> <package dir> [<prot.txt>]   (exit 0 CLEAR, 1 NOT CLEAR)"""
import ast
import hashlib
import json
import posixpath
import re
import subprocess
import sys

REPO = "/Users/josephbailey/local-research/MINERvA-OmniFold"
MAIN, PKG = sys.argv[1], sys.argv[2].rstrip("/")
PROT = sys.argv[3] if len(sys.argv) > 3 else "/Users/josephbailey/cov2d-ops/scratchpad-20261206/fence-pg-r19/prot.txt"
# atime-named files at M that may hold a token, and only of the 'exist' paths, which connect 3 lstat's (lstat never
# moves an atime): the fdbias-v2 amendA a0n fetch/submit records (the A7 rho files) and receipts-ref-g1 (pvl nuwro.json)
NAMED = {
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/cov-run-2/fetch/OUT-fetch/out/atime.json",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/cov-run-2/submit/OUT-submit/atime.txt",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job-run-1/fetch/OUT-fetch/out/atime.json",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/fdbias-v2-20261130/amendA/a0n/job-run-1/submit/OUT-submit/atime.txt",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/atime_groups.txt",
    "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ref-g1/atime/stat-all-20261105T154245Z.txt",
}
SCOPE = {9, 10, 12, 14, 15, 22, 23}             # the director, 12-08: the tape members' protected originals
NONE_TAR = ("f0b", 2)                           # f0b.tar's 2 members map to none of the 36
prot = [l.strip() for l in open(PROT) if l.strip()]
assert len(prot) == 36, len(prot)
LA, SA, SB, SC = (PKG + "/" + n for n in ("connect_ensemble_stage.sh", "stage_bank_dtn.py", "stage_tape_login.py",
                                          "stage_receipt_login.py"))
T = json.load(open(PKG + "/tables/stage-tables.json"))
lt, ta, tb, tc = (open(p).read() for p in (LA, SA, SB, SC))
sha = lambda p: hashlib.sha256(open(p, "rb").read()).hexdigest()
print("files: launcher %s; A %s; B %s; C %s; tables %s" % (sha(LA), sha(SA), sha(SB), sha(SC),
                                                         sha(PKG + "/tables/stage-tables.json")))
S, CFS = T["S"], T["cfs"]
PY_L = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
ENV_L = PY_L.rsplit("/bin/", 1)[0]
HOME = "/global/homes/j/josephrb"
HSI = "/usr/bin/hsi"
under = lambda a, b: a == b or a.startswith(b.rstrip("/") + "/")
isnorm = lambda x: x.startswith("/") and posixpath.normpath(x) == x

# ---------------------------------------------------------------- the launcher
la_bad = []
code = [l for l in lt.splitlines() if not l.lstrip().startswith("#")]
want_assign = {"SSH": "/usr/bin/ssh", "HOST_A": "dtn01.nersc.gov", "HOST_L": "saul.nersc.gov", "PY_L": PY_L,
               "SA": "$HERE/stage_bank_dtn.py", "SB": "$HERE/stage_tape_login.py", "SC": "$HERE/stage_receipt_login.py",
               "SA_SHA": sha(SA), "SB_SHA": sha(SB), "SC_SHA": sha(SC)}
for k, v in want_assign.items():
    got = [l for l in code if l.startswith(k + "=")]
    if got != ["%s=%s" % (k, v)]:
        la_bad.append("%s is %r, not %s" % (k, got, v))
rc_want = {"RCMD_A": "'exec timeout -k 10 5400 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'",
           "RCMD_B": '"exec timeout -k 10 5400 nice -n 19 $PY_L -I -B -S -"',
           "RCMD_C": '"exec timeout -k 10 3600 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 $PY_L -I -B -S -"'}
for k, v in rc_want.items():
    got = [l for l in code if l.startswith(k + "=")]
    if got != ["%s=%s" % (k, v)]:
        la_bad.append("%s is %r, not exactly %s" % (k, got, v))
steps = re.findall(r'^step ([abc]) "\$(HOST_[AL])" "\$(RCMD_[ABC])" "\$(\w+)" (\d+) \|\| exit \$\?$', lt, re.M)
snapvars = {}
if [(s[0], s[1], s[2], s[4]) for s in steps] != [("a", "HOST_A", "RCMD_A", "5700"), ("b", "HOST_L", "RCMD_B", "5700"),
                                                 ("c", "HOST_L", "RCMD_C", "3900")]:
    la_bad.append("the step calls are not exactly a/dtn01/RCMD_A/5700, b/saul/RCMD_B/5700, c/saul/RCMD_C/3900: %r" % steps)
else:
    if [s_[3] for s_ in steps] != ["SNAP_A", "SNAP_B", "SNAP_C"]:
        la_bad.append("the steps are not handed $SNAP_A, $SNAP_B, $SNAP_C in order: %r" % [s_[3] for s_ in steps])
# the snapshots and the one ssh call, pinned as text (#1845 rev 2): one private mktemp -d, each script copied by an
# exclusive create (noclobber), the COPY hashed against its pin, and step() sends the copy it is handed
PIN_ONCE = [
    "set -o noclobber",
    "SNAPDIR=",
    "trap '[ -n \"$SNAPDIR\" ] && { rm -f -- \"$SNAPDIR/a.py\" \"$SNAPDIR/b.py\" \"$SNAPDIR/c.py\"; rmdir -- \"$SNAPDIR\"; }' EXIT",
    'SNAPDIR=$(/usr/bin/mktemp -d "$SNAPROOT/ens.XXXXXX") || { SNAPDIR=; echo "REFUSED: mktemp -d"; exit 3; }',
    "SNAP_A=$SNAPDIR/a.py; SNAP_B=$SNAPDIR/b.py; SNAP_C=$SNAPDIR/c.py",
    '  cat -- "$1" > "$2" || { echo "REFUSED: cannot copy $1"; return 3; }',
    '  s=$(shasum -a 256 "$2") || { echo "REFUSED: cannot hash the snapshot of $1"; return 3; }',
    '  [ "${s%% *}" = "$3" ] || { echo "REFUSED: $1 is ${s%% *}, not the pinned $3"; return 3; }',
    'snapcheck "$SA" "$SNAP_A" "$SA_SHA" || exit 3',
    'snapcheck "$SB" "$SNAP_B" "$SB_SHA" || exit 3',
    'snapcheck "$SC" "$SNAP_C" "$SC_SHA" || exit 3',
    "  local x=$1 host=$2 rcmd=$3 script=$4 wall=$5 rc lft",
    # #1852 (codex re-read B3, MAJOR 2): a FIXED snapshot root whose every component is root's or ours, no g/o write
    'bad=$(safe_dir "${SNAPROOT%/*}") || { echo "REFUSED: $bad is not a plain directory of root or ours without group/other write"; exit 3; }',
    '[ -e "$SNAPROOT" ] || [ -L "$SNAPROOT" ] || /bin/mkdir -m 0700 "$SNAPROOT" || { echo "REFUSED: cannot create $SNAPROOT"; exit 3; }',
    'bad=$(safe_dir "$SNAPROOT") || { echo "REFUSED: $bad is not a plain directory of root or ours without group/other write"; exit 3; }',
    '    { [ "${BASH_REMATCH[1]}" = 0 ] || [ "${BASH_REMATCH[1]}" = "$ME" ]; } || { echo "$cur"; return 1; }',
    '    [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "$cur"; return 1; }',
    '    [ -d "$cur" ] && [ ! -L "$cur" ] || { echo "$cur"; return 1; }',
]
if "TPARENT" in "\n".join(code) or "TMPDIR" in "\n".join(code):
    la_bad.append("the snapshot root still depends on TMPDIR")
try:
    if not lt.index(PIN_ONCE[-4]) < lt.index(PIN_ONCE[3]):
        la_bad.append("the snapshot root is checked after the mktemp")
except ValueError:
    la_bad.append("the snapshot root check or the mktemp is missing")
for pl in PIN_ONCE:
    if code.count(pl) != 1:
        la_bad.append("pinned line occurs %d times: %s" % (code.count(pl), pl))
SSH_BLOCK = """  $CAFF "$PERL" -e 'alarm shift; exec @ARGV or exit 127' "$wall" "$SSH" -F /dev/null -T -o ControlPath=none -o BatchMode=yes \\
    -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=40 -o LogLevel=ERROR \\
    -o ProxyJump=none -o ProxyCommand=none -o ForwardAgent=no -o StdinNull=no -o SessionType=default \\
    -o User="$NUSER" -o IdentityFile="$KEY" -o CertificateFile="$CERT" -o IdentitiesOnly=yes "$host" "$rcmd" \\
    < "$script" > "$OUT/$x.out" 2> "$OUT/$x.err"
"""
if lt.count(SSH_BLOCK) != 1:
    la_bad.append("the ssh call is not exactly the pinned block (-F /dev/null, no proxy, no agent, explicit user/key/cert, IdentitiesOnly, the step's snapshot on stdin)")
for k, v in (("KEY", "/Users/josephbailey/.ssh/nersc"), ("NUSER", "josephrb"), ("CERT", "/Users/josephbailey/.ssh/nersc-cert.pub"),
             ("CAFF", '"/usr/bin/caffeinate -is"'), ("PERL", "/usr/bin/perl"), ("STAT", "/usr/bin/stat"),
             ("SNAPROOT", "/private/var/folders/gn/_qj5k2lj0cgfdp5p263yqcm80000gn/T/ens-snap")):
    if [l for l in code if l.startswith(k + "=")] != ["%s=%s" % (k, v)]:
        la_bad.append("%s is not %s" % (k, v))
if [l for l in code if "cat -- " in l] != [PIN_ONCE[5]] or [l for l in code if "shasum" in l] != \
        ['l=$(shasum -a 256 "$SELF") || { echo "REFUSED: cannot hash the launcher"; exit 3; }', PIN_ONCE[6]]:
    la_bad.append("a copy or hash other than snapcheck's and the launcher's own")
try:
    if not max(lt.index(x) for x in PIN_ONCE[8:11]) < lt.index('step a "$HOST_A"'):
        la_bad.append("a snapshot is checked after the first step")
except ValueError:
    la_bad.append("the snapshot checks or step a are missing")
ssh_lines = [l for l in code if '"$SSH"' in l]
if len(ssh_lines) != 2 or not ssh_lines[0].startswith('[ -x "$SSH" ]') or ssh_lines[1] != SSH_BLOCK.splitlines()[0]:
    la_bad.append("the uses of $SSH are not exactly the -x check and the pinned call: %r" % ssh_lines)
if re.search(r"\b(scp|sftp|rsync|htar)\b|\bhsi\b", "\n".join(code)) or re.search(r"(?<![-.$\w/])ssh (?!-L)", "\n".join(code)):
    la_bad.append("another transfer, hsi or ssh call in the launcher")
print("launcher:", la_bad or "3 scripts pinned, exact remote commands and hosts, snapshots sent, ssh pinned, one ssh call site")

# ---------------------------------------------------------------- the scripts
sc_bad = []


def const(text, name):
    m = re.findall(r"^%s = (.+)$" % name, text, re.M)
    return ast.literal_eval(m[0]) if len(m) == 1 else ("<%d assignments>" % len(m))


ROOTS = ("/pscratch/sd/j/josephrb", "/global/pscratch/sd/j/josephrb")
for nm, text in (("A", ta), ("B", tb), ("C", tc)):
    if const(text, "S") != S or const(text, "ROOTS") != ROOTS:
        sc_bad.append("%s: S/ROOTS are not the tables' S and %r" % (nm, ROOTS))
    for k in ("TABLE_S",):
        if nm != "A" and const(text, k) != S:
            sc_bad.append("%s: TABLE_S is not S" % nm)
if const(ta, "CFS") != CFS:
    sc_bad.append("A: CFS is not the tables' cfs")
if const(ta, "PY_WANT") != (3, 9, 25) or const(ta, "MOUNTS") != "/proc/self/mountinfo":
    sc_bad.append("A: the lift's guards are not PY_WANT (3, 9, 25) and MOUNTS /proc/self/mountinfo")
if ta.count("    mount = lift_check()\n") != 1 or not ta.index("    mount = lift_check()\n") < ta.index("    c = os.lstat(CFS)\n") \
        or ta.count('    if v != PY_WANT:\n') != 1 or ta.count('    if any(r[1] != b"gpfs" for _, r in at):\n') != 1 \
        or ta.count('    covering = [r for r in rows[last_i + 1:] if under(r[0], last[0])]\n') != 1 or ta.count('    if covering:\n') != 1:
    sc_bad.append("A: lift_check() (python 3.9.25; gpfs mount; no later covering mount) does not run once before the first CFS lstat")
if const(tb, "HSI") != HSI:
    sc_bad.append("B: HSI is not %s" % HSI)
# embedded tables
try:
    bank_a = json.loads(re.search(r"^BANK = json\.loads\(r'''(.*)'''\)$", ta, re.M).group(1))
    if [list(b) for b in bank_a] != T["bank"]:
        sc_bad.append("A: BANK differs from the tables' bank")
except Exception as e:
    sc_bad.append("A: BANK unparsed (%s)" % e)
for nm, text, keys in (("B", tb, ("tars", "tape", "flux_text")), ("C", tc, ("bank", "tape", "flux_text", "exist"))):
    try:
        emb = json.loads(re.search(r"^TABLE = json\.loads\(r'''(.*)'''\)$", text, re.M).group(1))
        for k in keys:
            if emb.get(k) != T[k]:
                sc_bad.append("%s: TABLE[%s] differs from the tables" % (nm, k))
    except Exception as e:
        sc_bad.append("%s: TABLE unparsed (%s)" % (nm, e))
# listings, forbidden calls, subprocess, unlink
LIST_WANT = {"A": ['S + "/bank"', 'S + "/.partial"'], "B": [], "C": ['S + "/" + d']}
for nm, text in (("A", ta), ("B", tb), ("C", tc)):
    got = re.findall(r"os\.(?:listdir|scandir)\(([^)]*)\)", text)
    if got != LIST_WANT[nm]:
        sc_bad.append("%s: listings %r, not %r" % (nm, got, LIST_WANT[nm]))
    bad = re.findall(r"\bglob\b|fnmatch|os\.walk|os\.scandir|os\.rename|os\.replace|os\.rmdir|os\.remove|os\.removedirs|"
                     r"shutil|socket|urllib|os\.system|os\.popen|os\.exec|os\.spawn|\.extractall\(|\.extract\(|os\.symlink|"
                     r"os\.chown|os\.truncate|ftruncate", text)
    if bad:
        sc_bad.append("%s: forbidden calls %r" % (nm, sorted(set(bad))))
    sp = re.findall(r"subprocess\.(\w+)\(", text)
    if nm == "B":
        if sp != ["run"] or 'subprocess.run([HSI, "-q", "get %s : %s" % (part, spec["hpss"])], stdin=subprocess.DEVNULL,' not in text:
            sc_bad.append("B: subprocess is not exactly one run([HSI, '-q', 'get <part> : <hpss>']): %r" % sp)
    elif sp or "subprocess" in text:
        sc_bad.append("%s: uses subprocess" % nm)
    tree = ast.parse(text)
    for fn in [n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)]:
        for c in ast.walk(fn):
            if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute) and c.func.attr == "unlink" \
                    and fn.name != "guarded_unlink":
                sc_bad.append("%s: an unlink outside guarded_unlink (in %s)" % (nm, fn.name))
    top_unlink = [c for c in ast.walk(tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Attribute)
                  and c.func.attr == "unlink"]
    if len(top_unlink) != (0 if nm == "C" else 1):
        sc_bad.append("%s: %d unlink call sites, expected %d (guarded_unlink's own)" % (nm, len(top_unlink), 0 if nm == "C" else 1))
    codepart = re.sub(r"^(BANK = |TABLE = json\.loads).*$", "", text, flags=re.M)
    if re.search(r"""\[["']orig["']\]|get\(["']orig["']""", codepart):
        sc_bad.append("%s: code reads a tape row's 'orig'" % nm)
# connect 2 and 3 name no CFS path anywhere (login x CFS)
for nm, text in (("B", tb), ("C", tc)):
    if "/global/cfs" in text or "cfs" in re.findall(r"TABLE\[\"(\w+)\"\]", text):
        sc_bad.append("%s: names /global/cfs or the tables' cfs (login x CFS)" % nm)
print("scripts:", sc_bad or "constants and embedded tables equal the json; listings exact; no forbidden call; one hsi get; unlinks guarded")

# ---------------------------------------------------------------- the derived path sets
tb_bad = []
bank_src = [CFS + "/" + b[0] for b in T["bank"]]
bank_dst = [S + "/bank/" + b[0] for b in T["bank"]]
if bank_dst != T["bank_dest_paths"] or len(bank_src) != 701 or any("/" in b[0] or b[0] in ("", ".", "..") for b in T["bank"]):
    tb_bad.append("bank rows are not 701 plain names with dests S/bank/<name>")
tape_dst = [r["dest"] for r in T["tape"]]
fl_dst = T["flux_text"]["dest"]
staged = bank_dst + tape_dst + [fl_dst]
if len(staged) != 751 or len(set(staged)) != 751:
    tb_bad.append("staged destinations are not 751 distinct paths")
for p in staged + [S]:
    if not isnorm(p) or not under(p, S):
        tb_bad.append("destination %s is not a normalized path under S" % p)
if not re.fullmatch(r"/pscratch/sd/j/josephrb/ensemble-stage-[0-9]{8}", S):
    tb_bad.append("S %s is not /pscratch/sd/j/josephrb/ensemble-stage-<8 digits>" % S)
for r in T["tape"]:
    m = r["member"]
    if m.startswith("/") or ".." in m.split("/") or not m:
        tb_bad.append("member name %r" % m)
HPSS = sorted(T["tars"][k]["hpss"] for k in T["tars"])
HPSS_WANT = sorted(["/home/j/josephrb/cov2d-protected-hpss-20261206/cov2d-protected-20261206.tar",
                    "/home/j/josephrb/cov2d-protected-stream-20261206/cov2d-protected-stream-20261206.tar",
                    "/home/j/josephrb/mnv-at-risk-20261111/f0b.tar", "/home/j/josephrb/mnv-at-risk-20261111/shared_inputs.tar"])
if HPSS != HPSS_WANT or sorted(T["tars"]) != ["b", "bprime", "f0b", "shared"]:
    tb_bad.append("the HPSS tars are not exactly the 4: %r" % HPSS)
c3_list = set()                                  # exactly stage_receipt_login.py's `want` keys: every proper prefix
for p in staged:
    parts = p[len(S) + 1:].split("/")
    for i in range(1, len(parts)):
        c3_list.add(S + "/" + "/".join(parts[:i]))
c3_list = sorted(c3_list)
EXIST = T["exist"]
if len(EXIST) != 8 or any(not isnorm(p) or under(p, S) for p in EXIST):
    tb_bad.append("exist is not 8 normalized paths outside S")
print("tables:", tb_bad or "701 bank + 49 tape + 1 flux = 751 dests under S; members relative; 4 HPSS tars; 8 exist paths")
# the tape members' protected originals
cls, sc_miss = {}, []
for r in T["tape"]:
    hits = tuple(i + 1 for i, q in enumerate(prot) if under(r["orig"], q))
    cls.setdefault((r["tar"], hits), []).append(r["member"])
print("tape members by (tar, protected original):", {"%s %s" % k: len(v) for k, v in sorted(cls.items(), key=str)})
got_scope = {h for (_t, hs) in cls for h in hs}
if got_scope != SCOPE:
    sc_miss.append("protected originals %s, not exactly %s" % (sorted(got_scope), sorted(SCOPE)))
nonemap = [(t_, len(v)) for (t_, hs), v in cls.items() if not hs]
if nonemap != [NONE_TAR]:
    sc_miss.append("members mapping to none of the 36: %r, not exactly %r" % (nonemap, NONE_TAR))
if any(len(hs) > 1 for (_t, hs) in cls):
    sc_miss.append("a member under two protected paths")
print("tape scope:", sc_miss or "exactly {9,10,12,14,15,22,23} plus f0b's 2 unprotected members")

READ_INTERP = {1: ["/usr/bin/python3", "/usr/bin/timeout", "/usr/bin/env", "/usr/bin/nice", "/proc/self/mountinfo"],
               2: [PY_L, ENV_L, HSI, HOME + "/.netrc", HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/timeout",
                   "/usr/bin/nice"],
               3: [PY_L, ENV_L, HOME + "/.bashrc", HOME + "/.bash_profile", HOME + "/.profile", "/usr/bin/timeout",
                   "/usr/bin/env", "/usr/bin/nice"]}
TOUCH = {   # connect -> op -> paths (a WRITE/LIST of a directory means its whole tree)
    1: {"READ": bank_src + READ_INTERP[1], "LSTAT": [CFS, S] + bank_src, "LIST": [S + "/bank", S + "/.partial"],
        "WRITE": [S]},
    2: {"READ": READ_INTERP[2] + [S], "LSTAT": [S], "LIST": [], "WRITE": [S]},
    3: {"READ": READ_INTERP[3] + staged, "LSTAT": [S] + EXIST, "LIST": c3_list, "WRITE": []},
}
allp = sorted({p for c in TOUCH.values() for v in c.values() for p in v})
norm_bad = [p for p in allp if not isnorm(p)]
lc_bad = sorted({p for c in (2, 3) for v in TOUCH[c].values() for p in v if under(p, "/global/cfs")})
print("login x CFS (connects 2, 3 touching /global/cfs):", lc_bad or "none")


def rel(plist, cand):
    h = []
    for r in cand:
        for q in plist:
            if r == q:
                h.append(("EQUAL", r, q))
            elif under(r, q):
                h.append(("UNDER-PROTECTED", r, q))
            elif under(q, r):
                h.append(("PROTECTED-UNDER", r, q))
    return h


anc = sorted({"/" + "/".join(p.strip("/").split("/")[:i]) for p in allp for i in range(1, len(p.strip("/").split("/")))})
h_touch = rel(prot, allp)
h_anc = [h for h in rel(prot, anc) if h[0] != "PROTECTED-UNDER"]
print("touched paths: %d (connect 1 %d, 2 %d, 3 %d)" % (len(allp), *(len({p for v in TOUCH[c].values() for p in v}) for c in (1, 2, 3))))
print("vs 36, touched (any relation gates):", h_touch or "none")
print("vs 36, ancestors (%d; lookup only):" % len(anc), h_anc or "none")
print("ancestors above a protected path (expected, not gating):", sorted({h[1] for h in rel(prot, anc) if h[0] == "PROTECTED-UNDER"}))
files = subprocess.run(["git", "-C", REPO, "grep", "-l", "cov2d_protected_paths", MAIN, "--", "*.json"],
                       capture_output=True, text=True).stdout.split()
assert files, "no file at M holds cov2d_protected_paths"
union, unparsed = set(), []


def walk(o):
    if isinstance(o, dict):
        for k, v in o.items():
            if k == "cov2d_protected_paths" and isinstance(v, list):
                union.update(x for x in v if isinstance(x, str))
            walk(v)
    elif isinstance(o, list):
        for v in o:
            walk(v)


for fn in files:
    try:
        walk(json.loads(subprocess.run(["git", "-C", REPO, "show", fn], capture_output=True, check=True).stdout))
    except ValueError:
        print("unparsed json:", fn)
        unparsed.append(fn)
print("union at M %s: %d entries / %d files; not in 36: %s" % (MAIN[:8], len(union), len(files), sorted(union - set(prot))))
uh = rel(sorted(union), allp + HPSS) + [h for h in rel(sorted(union), anc) if h[0] != "PROTECTED-UNDER"]
print("vs union (touched, HPSS, ancestors):", uh or "none")

# ---------------------------------------------------------------- the package's fence-paths.txt
fp_bad = []
mine = {(c, op, p) for c, ops in TOUCH.items() for op, ps in ops.items() for p in ps}
theirs = set()
for l in open(PKG + "/fence-paths.txt"):
    if l.startswith("#") or not l.strip():
        continue
    f = l.split()
    if len(f) < 4 or f[0] not in "123" or f[1] not in ("dtn01", "saul"):
        fp_bad.append("unparsed line %r" % l[:80])
        continue
    theirs.add((int(f[0]), f[2], f[3]))
    if f[3].endswith(";") and len(f) > 4 and f[4].startswith("/"):
        theirs.add((int(f[0]), f[2], f[4]))      # their interpreter line: "<hsi>; <python> and its stdlib; ..."
for c, op, p in sorted(theirs):
    if op == "HPSS-GET":
        if p not in HPSS:
            fp_bad.append("their HPSS-GET %s is not one of the 4" % p)
        continue
    pp = p.rstrip(";")
    if not pp.startswith("/"):
        if not re.fullmatch(r"tar:(b|bprime|f0b|shared)", pp):
            fp_bad.append("their %d %s %r is not a path" % (c, op, p))
        continue
    covered = (c, op, pp) in mine or any(under(pp, q) for (c2, op2, q) in mine if c2 == c and op2 in ("WRITE", "LIST", "READ") and q == S)
    covered = covered or (op in ("READ", "LSTAT", "WRITE", "LIST") and under(pp, S) and any(under(pp, q) for (c2, _o, q) in mine if c2 == c))
    if not covered:
        fp_bad.append("their %d %s %s is not in the derived sets" % (c, op, p))
for c, op, p in sorted(mine):
    if p in READ_INTERP[c] and p != PY_L and p != "/usr/bin/python3" and p != HSI:
        continue                                   # interpreter plumbing: theirs lists only the interpreter itself
    if (c, op, p) not in theirs and not any(t[0] == c and under(t[2].rstrip(";"), p) for t in theirs):
        fp_bad.append("derived %d %s %s is absent from theirs" % (c, op, p))
semi = sorted({p for (_c, _o, p) in theirs if p.endswith(";")})
print("fence-paths.txt: %d entries; differences:" % len(theirs), fp_bad[:20] or "none",
      "(%d more)" % (len(fp_bad) - 20) if len(fp_bad) > 20 else "", "| trailing ';' (cosmetic):", semi or "none")

# ---------------------------------------------------------------- atime-named files at M
ls = subprocess.run(["git", "-C", REPO, "ls-tree", "-r", MAIN], capture_output=True, text=True, check=True).stdout
at = [(l.split()[2], l.split("\t", 1)[1]) for l in ls.splitlines() if "atime" in l.split("\t", 1)[1].lower()]
assert at, "no atime-named file at M"
toks = [S, CFS, posixpath.basename(CFS), posixpath.basename(S)] + EXIST
th = {}
for sh, path in at:
    t = subprocess.run(["git", "-C", REPO, "cat-file", "blob", sh], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    hit = [w for w in toks if w in t]
    if hit:
        th[path] = hit
print("atime-named files at M:", len(at))
for p_ in sorted(th):
    print("  token hit %s %s: %s" % ("NAMED" if p_ in NAMED else "UNNAMED", p_, th[p_]))
unnamed = sorted(p_ for p_ in th if p_ not in NAMED)
missing = sorted(p_ for p_ in NAMED if p_ not in th)
beyond = sorted("%s: %s" % (p_, [w for w in th[p_] if w not in EXIST]) for p_ in th if p_ in NAMED and any(w not in EXIST for w in th[p_]))
print("named hits holding a token other than an lstat-only exist path:", beyond or "none")
print("named hits absent at M (the NAMED list is stale):", missing or "none")
gates = {"unparsed protected-path json at M": unparsed, "launcher": la_bad, "scripts": sc_bad, "tables": tb_bad,
         "tape scope": sc_miss, "paths not normalized": norm_bad, "login x CFS": lc_bad, "vs 36 touched": h_touch,
         "vs 36 ancestors": h_anc, "vs union": uh, "fence-paths.txt disagrees": fp_bad,
         "atime-named token hits not named": unnamed, "named atime-named file absent": missing,
         "named hit beyond the exist paths": beyond}
failed = [k for k, v in gates.items() if v]
print("failed gates:", failed or "none")
print("FENCE", "CLEAR" if not failed else "NOT CLEAR")
sys.exit(0 if not failed else 1)
