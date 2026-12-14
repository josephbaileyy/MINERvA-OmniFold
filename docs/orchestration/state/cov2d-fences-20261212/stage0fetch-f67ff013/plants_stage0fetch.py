"""Plant trials for fence_stage0fetch.py at cdbf7567 (re-anchored from plants_tapestage.py 66215559, plus the stage0fetch plants).
Each plant changes ONE input as the fence reads it (a `git show` result mutated in memory, or one line of the fence's own
source where the input is not read through git show: the git greps, the live-job texts, the pair file); the repo is
never written. Each must trip ITS gate, with rc 1 and exactly one RESULT line reading STOP. The baseline must be CLEAR
(TRIAL CLEAR with --trial); one fail-closed case (a 35-line prot) must STOP.
Usage: plants_stage0fetch.py C [--trial]          (--trial passes --trial to the fence)
       PLANTS_ANCHORS_ONLY=1 plants_stage0fetch.py C   (static: every anchor once in its file at C; no fence run)
NEEDS AN OPS SLOT (each plant re-runs the fence: four whole-tree git greps, 25 stager + 23 receiver + 10 sender + 3
end-to-end + 10 connect-gate probes, and the live jobs' ~80 bound files; a blocking-fifo plant waits 60 s)."""
import contextlib
import io
import json
import os
import subprocess
import sys

F = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fence_stage0fetch.py")
SRC = open(F).read()
ANCHOR = "\n\ndef sha(b):"
assert SRC.count(ANCHOR) == 1
SRC = SRC.replace(ANCHOR, "\ngit = WRAP_GIT(git)" + ANCHOR)
assert SRC.count("\ngit = WRAP_GIT(git)") == 1
if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--trial"]):
    sys.exit("usage: plants_stage0fetch.py C [--trial]")
C = sys.argv[1]
TRIAL = sys.argv[2:] == ["--trial"]
REPO = os.path.expanduser("~/local-research/MINERvA-OmniFold")
B = "docs/orchestration/state/measurement-paper/5d-community-20261024"
ENS = B + "/ensemble-20261207"
PKG = ENS + "/stage0fetch-20261212"
CON, LOG, SBA, STG, TAB, FET = (PKG + "/connect_tapestage.sh", PKG + "/login_tapestage.sh", PKG + "/sbatch_tapestage.sh",
                                PKG + "/stage_tape.py", PKG + "/tables/stage.json", PKG + "/fetch_tapestage.sh")
SND, RCV, MK = PKG + "/send_stage0.sh", PKG + "/recv_stage0.py", PKG + "/make_tapestage.py"
D5 = "docs/orchestration/state/measurement-paper/5d-design-20261023"
INV, PLOG, POSTRUN, REPORT = (D5 + "/stage0/INVENTORY.sha256", D5 + "/stage0/receipts-P/preserve.log",
                              D5 + "/stage0/receipts-P/post-run.txt", D5 + "/STAGE0-PRESERVE-REPORT.md")
MANIFEST = B + "/release-finegrid-20261207/RELEASE-MANIFEST.tsv"
PSCR = "docs/orchestration/state/2d-closeout/stageF/methods/methods-short-20261109/pscr-20261112/session/fetch.out.txt"
A3REC = "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.json"
PINS_FILE = "docs/orchestration/login-pins.txt"
PRECEDENT = ENS + "/copy-20261209/ensemble_hpss.sh"
P = "/pscratch/sd/j/josephrb"
A3_DIR = P + "/s5e-20260925/runs/cand/assess/data/"
OFIN = P + "/MINERvA-OmniFold/nd-unfolding/of_inputs_5d.npz"
BKG = P + "/s5c-20260924/runs/p2/bkg_dump.npz"
BKG_SHA = "2addac8f26055c5ed69862e7afe29e12ac51dbe23a8d6eeed79d71bec9d82955"
HTARLOG = B + "/fd/retention-20261110/hpss-20261111/cluster/logs/htar-shared_inputs.log.txt"
HSUMS = B + "/fd/retention-20261110/hpss-20261111/manifests/SHA256SUMS.shared_inputs"
SUBMITTED = 'echo "SUBMITTED mode=$MODE job=$id"'
OLINE = ('scontrol show job -o "$id" || echo "scontrol show job -o $id failed (rc $?): register needs a line naming $id '
         'and $J"')
SBL = 'id=$(sbatch --parsable --hold -A m3246 -q xfer --licenses=SCRATCH --no-requeue -t "$TL" -J "$J" --chdir "$WK" \\'
PYCALL = '"$PY" -I -B -u "$WK/stage_tape.py" --table "$W/$TS" --groups "$GROUPS_ARG" --dest-top "$TOP" --hsi "$HSI"'
PARTL = "fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)"
RFINAL = 'fd = os.open(base + ".partial", os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600,'
TARL = 'tar -cf - --format=pax RECEIPT.json SHA256SUMS "${files[@]}"'
ROWRE = "(s0|a3)/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*(/[A-Za-z0-9_+-][A-Za-z0-9_.+-]*)*"
TLINE = '    "$TCMD" < "$SNAPDIR/send.sh" 2> "$OUT/t.err" \\'
TCMDL = 'TCMD="exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout -k 10 1500 /usr/bin/nice -n 19 /bin/bash --noprofile --norc -s send"'
RECHK = '$(( WALL + 300 + 1800 + 300 ))'
UNSET = 'unset TAR_OPTIONS 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }'
UGREP2 = '[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a \\\\u escape (grep rc $rc)" >&2; exit 2; }'
SUMSL = "list=$(printf '%s\\n' \"$sums\" | cut -c67-) || { echo \"STOP cut\" >&2; exit 2; }"
WLOOP = "            os.close(cur)\n            cur = nxt\n"
WDIR = "nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)"
WFILE = "fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)"
WELOOP = "if exc.errno in (errno.ELOOP, errno.ENOTDIR):"
GATE_DEF = "def gate(m):\n    gates.append(m)\n"


# D01: the s0 member loop's blocks, verbatim at b7ddf092 (a plant moves whole blocks: real code moves, not comments)
S0_LOOKUP = '                m = want.get(info.name)\n'
S0_LINK = '                if info.islnk() or info.issym():\n                    if m is not None:\n                        raise Refused(f"{group}: listed member {info.name!r} is a link (type {info.type!r})")\n                    links_skipped += 1                        # an unlisted link: read past, never written\n                    continue\n'
S0_SPECIAL = '                if not (info.isfile() or info.isdir()):\n                    raise Refused(f"{group}: member {info.name!r} is a special file (type {info.type!r})")\n'
S0_UNL = '                if m is None:\n                    continue                                  # read past by tarfile; never written\n'
S0_TWICE = '                if info.name in seen:\n                    raise Refused(f"{group}: {info.name} appears twice")\n'
S0_SIZE = '                if not info.isfile() or (m["bytes"] is not None and info.size != m["bytes"]):\n                    raise Refused(f"{group}: {info.name} is not a regular file of {m[\'bytes\']} bytes "\n                                  f"(size {info.size})")\n'
S0_WRITE = '                part = os.path.join(top, m["dest"] + ".partial")\n                fd = os.open(part, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)\n                partials.append(part)\n                ident = os.fstat(fd)[1:3]                     # (ino, dev): promotion is bound to this inode\n                h, n = hashlib.sha256(), 0\n                data_in = tf.extractfile(info)\n                with os.fdopen(fd, "wb") as out:\n                    for block in iter(lambda: data_in.read(BLOCK), b""):\n                        h.update(block)\n                        n += len(block)\n                        out.write(block)\n                seen[info.name] = {"partial": part, "sha256": h.hexdigest(), "bytes": n, "tar_size": info.size,\n                                   "ident": ident}\n'
S0_ALL = S0_LOOKUP + S0_LINK + S0_SPECIAL + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE
POPEN = """    proc = subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                            stderr=err)
"""
OSRC_RET = """    err.close()
    return "hsi", src["hpss"], proc.stdout, proc
"""
OSRC_CALL = "    kind, path, fh, proc = open_source(src, logdir, group, hsi)\n"
SG_CALL = '                stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials)\n'
RECHK_BLK = """if [ "$MODE" = fetch ]; then
  # re-checked just before step s (read 2: a laptop suspended since the preflight): step s must not connect when
  # step t could no longer pass its own gate afterwards
  lft=$(certleft)
  if ! { [[ $lft =~ ^[0-9]{1,9}$ ]] && [ "$lft" -ge $(( WALL + 300 + 1800 + 300 )) ]; }; then
    echo 4 > "$OUT/s-rc.txt"; echo "cert $lft s < $(( WALL + 300 + 1800 + 300 ))" > "$OUT/s-stop.txt"; echo "STOP before step s: cert ${lft}s, too little for step t"; exit 4
  fi
fi
"""
STEP_S = 'step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?\n'
HSI_STATIC = ["stage_tape.py does not make exactly ONE", "the stager's hsi call", "HSI ONCE", "stage_tape.py imports"]
LIVE_L = "    live_ids = [(f[0], f[1]) for f in fj if f[0] not in term]\n"
FORCE_LIVE = (LIVE_L, LIVE_L.rstrip("\n") + ' or [("63052658", "eav139_b3p")]   # plant: a live job to test against\n')


def mute(prefixes, mut):
    """A behaviour plant: the fence's static gates starting with these prefixes are silenced, so only a probe can trip."""
    return ("SRC+", GATE_DEF, "def gate(m):\n    if m.startswith(%r):\n        return\n    gates.append(m)\n" % (tuple(prefixes),), mut)
RCLINE = '[ "${st[0]}" = 0 ] && [ "${st[1]}" = 0 ] || { echo "end $(date -u +%FT%TZ)" >> "$OUT/utc.txt"; exit 5; }'
ANCHORS_USED = []


def at(path, fn):
    def f(p, b):
        if p != path:
            return b
        nb = fn(b.decode()).encode()
        assert nb != b, "PROBE-REWRITE plant: the mutation of %s changed nothing" % path
        return nb
    return f


def repn(path, a, b, k):
    ANCHORS_USED.append((path, a, k))

    def f(t):
        assert t.count(a) == k, "anchor count %d != %d in %s: %s" % (t.count(a), k, path, a[:70])
        return t.replace(a, b)
    return at(path, f)


def rep(path, a, b):
    return repn(path, a, b, 1)


def before(path, a, ins):
    return rep(path, a, ins + "\n" + a)


def jfile(path, fn):
    def f(t):
        d = json.loads(t)
        fn(d)
        return json.dumps(d, indent=1, sort_keys=True) + "\n"
    return at(path, f)


def grp(name, fn):
    return jfile(TAB, lambda d: fn(d["groups"][name]))


def setm(name, i, k, v):
    return grp(name, lambda g: g["members"][i].__setitem__(k, v))


def bump(name, i):
    return grp(name, lambda g: g["members"][i].__setitem__("bytes", g["members"][i]["bytes"] + 1))


def setsrc(name, k, v):
    return grp(name, lambda g: g["source"].__setitem__(k, v))


A3ROOTL = 'A3_ROOT = "/pscratch/sd/j/josephrb/"'
A3REC_L = '"unstaged": unstaged, "a3_dir_real": os.path.realpath(A3_DIR)}'
NEED_ROOT = """        ("A3_ROOT is exactly /pscratch/sd/j/josephrb/", 'A3_ROOT = "/pscratch/sd/j/josephrb/"', 1),"""
NEED_REC = """        ("a3_dir_real recorded", '"unstaged": unstaged, "a3_dir_real": os.path.realpath(A3_DIR)}', 1),"""

PLANTS = [
    # --- 1. pins
    ("connect byte changed", rep(CON, "WALL=1800", "WALL=1801"), "connect_tapestage.sh is"),
    ("stager byte changed", rep(STG, "BLOCK = 1 << 20", "BLOCK = 1 << 21"), "stage_tape.py is"),
    ("receiver byte changed", rep(RCV, "SMALL = 1 << 20", "SMALL = 1 << 21"), "recv_stage0.py is"),
    ("sender byte changed", rep(SND, "tar rc=$rc", "tar rc=$rc."), "send_stage0.sh is"),
    ("generator byte changed", rep(MK, "QUOTA_FACTOR = 1.5", "QUOTA_FACTOR = 1.50"), "make_tapestage.py is"),
    ("connect SL_SHA wrong", rep(CON, "SL_SHA=c1feb945", "SL_SHA=d1feb945"), "connect SL_SHA"),
    ("connect SF_SHA wrong", rep(CON, "SF_SHA=59c5ba51", "SF_SHA=69c5ba51"), "connect SF_SHA"),
    ("connect SS_SHA wrong", rep(CON, "SS_SHA=dc7711cb", "SS_SHA=ec7711cb"), "connect SS_SHA"),
    ("connect SR_SHA wrong", rep(CON, "SR_SHA=ca97ed18", "SR_SHA=ecc7e0c8"), "connect SR_SHA"),
    ("connect TABLE_SPEC digest", rep(CON, "stage.json:70764a1c", "stage.json:80764a1c"), "connect TABLE_SPEC"),
    ("connect host changed", rep(CON, "HOST_L=saul.nersc.gov", "HOST_L=perlmutter.nersc.gov"), "connect HOST_L"),
    ("connect lock changed", rep(CON, "LOCK=/Users/josephbailey/.cov2d/window.lock", "LOCK=/tmp/window.lock"), "connect LOCK"),
    ("connect DEST_S0 changed", rep(CON, "DEST_S0=/Users/josephbailey/ibu-chi-data/ki113-rebuild/stage0",
                                    "DEST_S0=/Users/josephbailey/ibu-chi-data/stage0"), "connect DEST_S0"),
    ("connect PY changed", rep(CON, "PY=/Users/josephbailey/miniconda3/bin/python3", "PY=/opt/homebrew/bin/python3"), "connect PY"),
    ("connect submit RCMD timeout", rep(CON, 'RCMD="exec timeout -k 10 1500 nice -n 19 bash -s $M $MODE"',
                                        'RCMD="exec timeout -k 10 9500 nice -n 19 bash -s $M $MODE"'), "connect RCMDs"),
    ("connect second step", rep(CON, 'step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?',
                                'step s "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?\nstep u "$HOST_L" "$RCMD" "$SNAP" "$WALL" || exit $?'),
     "exactly ONE step"),
    ("connect extra mode", before(CON, '  *) echo "REFUSED: usage: <sha> <token> submit <M> | fetch [--check-only]"; exit 2 ;;',
                                  "  smoke) FLAG=; SCRIPT=$SL; PIN=$SL_SHA; WALL=60 ;;"), "connect modes"),
    ("step t remote command changed", rep(CON, TCMDL, TCMDL.replace("-s send", "-s fetch")), "step t remote command is TCMD"),
    ("step t command without env -i", rep(CON, TCMDL, TCMDL.replace("/usr/bin/env -i PATH=/usr/bin:/bin ", "")), "step t remote command is TCMD, env -i"),
    ("step t command without env -i (behaviour)", mute(["connect"], rep(CON, TCMDL, TCMDL.replace("/usr/bin/env -i PATH=/usr/bin:/bin ", ""))),
     "probes: the connect's TCMD line was not found once"),
    ("step t ssh runs a literal command", rep(CON, TLINE, TLINE.replace('"$TCMD"', '"exec bash -s send"')), "step t remote command and sender snapshot"),
    ("remote-commands records another command", rep(CON, '"$HOST_L" "$TCMD" >> "$OUT/remote-commands.txt"', '"$HOST_L" "bash -s send" >> "$OUT/remote-commands.txt"'),
     "step t command recorded as run"),
    ("fetch cert re-check lowered", repn(CON, RECHK, "$(( WALL + 300 ))", 2), "fetch: cert re-check before step s"),
    ("fetch cert re-check does not exit", rep(CON, '"STOP before step s: cert ${lft}s, too little for step t"; exit 4', '"STOP before step s: cert ${lft}s, too little for step t"'),
     "fetch: cert re-check before step s"),
    ("fetch cert re-check connects", rep(CON, "step t could no longer pass its own gate afterwards\n  lft=$(certleft)\n",
                                                 'step t could no longer pass its own gate afterwards\n  lft=$(certleft)\n  "$SSH" -o BatchMode=yes "$HOST_L" true\n'),
     "the fetch cert re-check is not between the gates and step s, or connects"),
    ("step t receiver not the snapshot", rep(CON, '| "$PY" -I -B "$SNAPDIR/recv.py"', '| "$PY" -I -B "$SR"'), "step t remote command"),
    ("step t rcs not checked", rep(CON, RCLINE, ":"), "step t both rcs 0"),
    ("dest parent mode check removed", rep(CON, '[ $(( 8#${BASH_REMATCH[2]} & 8#077 )) -eq 0 ] || { echo "REFUSED: ${d%/*} has group/other access (not owner-only)"; exit 3; }', ":"),
     "dest parent 0700"),
    ("dest empty check removed", rep(CON, '[ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }', ":"),
     "connect: dest empty"),
    ("dest listing status unchecked", rep(CON, 'lst=$(/bin/ls -A "$d") || { echo "REFUSED: cannot list $d"; exit 3; }', 'lst=$(/bin/ls -A "$d")'),
     "dest listing status checked"),
    ("dest physical-path check removed", rep(CON, '[ "$(cd "$c" && pwd -P)" = "$c" ] || { echo "REFUSED: $c is not its own physical path (a link on it)"; exit 3; }', ":"),
     "dest + parent physical paths"),
    ("cert need without step t", rep(CON, '[ "$MODE" = fetch ] && NEED=$(( WALL + 1800 + 900 ))', ":"), "cert need covers step t"),
    ("login bound row: table dropped", rep(LOG, "70764a1cf085004dab9fbf352bfcfa939e50075ba413ae91158ffdb0bd9efd5f  docs/",
                                          "70764a1cf085004dab9fbf352bfcfa939e50075ba413ae91158ffdb0bd9efd5f  dropped/"),
     "login bound rows"),
    ("login bound row: stager sha", rep(LOG, "60fcba95a38b163c2930d4efd0127451e3b21430c9ade28501a0e81df2fccc00  docs/",
                                       "70fcba95a38b163c2930d4efd0127451e3b21430c9ade28501a0e81df2fccc00  docs/"),
     "login bound row "),
    ("login TABLE spec digest", rep(LOG, "stage.json:70764a1c", "stage.json:80764a1c"), "login TABLE spec"),
    ("login TOP changed", rep(LOG, "\nTOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212\n",
                              "\nTOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261213\n"), "login TOP"),
    ("login job name changed", rep(LOG, "J=enss0_fetch; TL=01:00:00", "J=enss0_fetchx; TL=01:00:00"), "login J/TL"),
    ("login time limit raised", rep(LOG, "J=enss0_fetch; TL=01:00:00", "J=enss0_fetch; TL=04:00:00"), "login J/TL"),
    ("job script TOP changed", rep(SBA, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212 ]',
                                   '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch-20261213 ]'), "the job script's, the fetch's or the sender's TOP"),
    ("fetch TOP changed", rep(FET, "TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212",
                              "TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261213"), "the job script's, the fetch's or the sender's TOP"),
    ("sender TOP is the s5e tree", rep(SND, "TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212",
                                       "TOP=/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data"), "the job script's, the fetch's or the sender's TOP"),
    ("job script groups s0 only", rep(SBA, "  submit) GROUPS_ARG=s0,a3 ;;", "  submit) GROUPS_ARG=s0 ;;"), "groups are not s0,a3"),
    ("table dest_top changed", jfile(TAB, lambda d: d.__setitem__("dest_top", P + "/ensemble-stage0fetch-x")), "table dest_top"),
    ("s0 member sha changed", setm("s0", 0, "sha256", "1" * 64), "is not INVENTORY line 148"),
    ("s0 bkg_dump row dropped (52 rows)", grp("s0", lambda g: g["members"].pop()), "s0: 52 members / 53 selected rows"),
    ("s0 member pin changed", setm("s0", 0, "pin", INV + ":147"), "is not INVENTORY line 148"),
    ("s0 member bytes changed", bump("s0", 0), "is not INVENTORY line 148"),
    ("s0 member bytes nulled", setm("s0", 0, "bytes", None), "is not INVENTORY line 148"),
    ("of_inputs bytes changed", bump("s0", -2), "is not INVENTORY line 424"),
    # --- the BKG ITEM (e44c32bb): bkg_dump.npz, INVENTORY line 425, an EXACT member of the 36
    ("bkg_dump row sha changed", setm("s0", -1, "sha256", "1" * 64), "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("bkg_dump row size changed", bump("s0", -1), "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("bkg_dump row bytes nulled", setm("s0", -1, "bytes", None), "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("bkg_dump row pin changed", setm("s0", -1, "pin", INV + ":424"), "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("bkg_dump dest renamed", setm("s0", -1, "dest", "s0/bkg.npz"), "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("INVENTORY bkg_dump sha changed", rep(INV, BKG_SHA + "  " + BKG, "3" + BKG_SHA[1:] + "  " + BKG), "central / of_inputs / bkg_dump rows"),
    ("htar verify bkg size changed", rep(HTARLOG, "bkg_dump.npz, 16017201 bytes", "bkg_dump.npz, 16017202 bytes"),
     "s0 member %s is not INVENTORY line 425" % BKG[1:]),
    ("htar verify bkg line twice", rep(HTARLOG, "HTAR: v pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz, 16017201 bytes, 31285 media blocks\n",
                                      "HTAR: v pscratch/sd/j/josephrb/s5c-20260924/runs/p2/bkg_dump.npz, 16017201 bytes, 31285 media blocks\n" * 2),
     "BKG ITEM: bkg_dump.npz's htar verify line"),
    ("SHA256SUMS.shared_inputs bkg sha changed", rep(HSUMS, BKG_SHA + "  " + BKG, "3" + BKG_SHA[1:] + "  " + BKG),
     "BKG ITEM: bkg_dump.npz's htar verify line"),
    ("htar of_inputs disagrees with pscr", rep(HTARLOG, "of_inputs_5d.npz, 1548438020 bytes", "of_inputs_5d.npz, 1548438021 bytes"),
     "BKG ITEM: bkg_dump.npz's htar verify line"),
    ("stager names bkg_dump's absolute path", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nX = "%s"' % BKG), "BKG ITEM: stage_tape.py"),
    ("job script names bkg_dump's absolute path", before(SBA, "HSI=$(command -v hsi)", "# " + BKG), "BKG ITEM: sbatch_tapestage.sh"),
    ("login names bkg_dump's absolute path", before(LOG, SUBMITTED, "test -r " + BKG), "BKG ITEM: login_tapestage.sh"),
    ("step t sends bkg_dump's original", rep(SND, TARL, TARL + " " + BKG), "BKG ITEM: send_stage0.sh"),
    ("receiver names bkg_dump's original", rep(RCV, "SMALL = 1 << 20", 'SMALL = 1 << 20\nX = "%s"' % BKG), "BKG ITEM: recv_stage0.py"),
    ("fetch names the s5c tree", before(FET, "TOP=/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212", "# ls " + P + "/s5c-20260924"),
     "BKG ITEM: fetch_tapestage.sh"),
    ("connect names bkg_dump", rep(CON, "WALL=1800", "WALL=1800 # bkg_dump"), "BKG ITEM: connect_tapestage.sh"),
    ("table names bkg_dump's absolute path", setm("s0", -1, "member", BKG), "BKG ITEM: stage.json"),
    ("bkg_dump as an a3 member", setm("a3", 0, "member", BKG), "BKG ITEM: stage.json"),
    ("stager os.stat on bkg_dump's original", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nos.stat("%s")' % BKG), "BKG ITEM: stage_tape.py"),
    ("stager open() on bkg_dump's original", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nopen("%s", "rb").close()' % BKG), "BKG ITEM: stage_tape.py"),
    ("stager os.stat on an s0 member's original", before(STG, "\n                part = os.path.join(top, m[\"dest\"] + \".partial\")", '\n                os.stat("/" + m["member"])'),
     "the stager touches a member path outside the a3 copier"),
    ("stager opens an s0 member's original", before(STG, "\n                part = os.path.join(top, m[\"dest\"] + \".partial\")", '\n                open("/" + m["member"], "rb").close()'),
     "the stager touches a member path outside the a3 copier"),
    ("stager globs an s0 member's directory", before(STG, "\n                part = os.path.join(top, m[\"dest\"] + \".partial\")",
                                                     '\n                glob.glob(os.path.dirname("/" + m["member"]) + "/*")'),
     "the stager touches a member path outside the a3 copier"),
    ("stager globs s5c-20260924/runs", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nimport glob\nG = glob.glob("%s/s5c-20260924/runs/*")' % P),
     "BKG ITEM: stage_tape.py"),
    ("stager globs the s5c tree by a pattern", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nimport glob\nG = glob.glob("%s/s5c-2026*/runs/p2/*")' % P),
     "BKG ITEM: stage_tape.py"),
    ("generator uses BKG beyond the selection", rep(MK, "def known_bytes():\n", 'def known_bytes():\n    assert BKG\n'),
     "BKG ITEM: make_tapestage uses BKG"),
    ("bkg_dump no longer protected (35)", ("SRC", "    if s0hits != sorted([OFIN, BKG]) or OFIN not in prot or BKG not in prot:",
                                           "    if s0hits != sorted([OFIN, BKG]) or OFIN not in prot or BKG not in prot[:9]:"),
     "not exactly the protected of_inputs_5d.npz and bkg_dump.npz"),
    ("live job reads bkg_dump while the BKG ITEM is broken", ("SRC*", [FORCE_LIVE], rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\n# s5c')),
     "BKG ITEM broken AND live job 63052658"),
    ("INVENTORY row sha changed", rep(INV, "f352de6f71bfa4d93855c9ce7e0c0c88a9104c70b75103f39b8a30e630766c9c",
                                      "a352de6f71bfa4d93855c9ce7e0c0c88a9104c70b75103f39b8a30e630766c9c"), "INVENTORY.sha256 is not"),
    ("INVENTORY central sha changed", rep(INV, "fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c",
                                          "ab5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c"), "central / of_inputs / bkg_dump rows"),
    ("MANIFEST size for b10 changed", rep(MANIFEST, "f352de6f71bfa4d93855c9ce7e0c0c88a9104c70b75103f39b8a30e630766c9c\t94072",
                                          "f352de6f71bfa4d93855c9ce7e0c0c88a9104c70b75103f39b8a30e630766c9c\t94073"), "is not INVENTORY line 148"),
    ("pscr of_inputs size changed", rep(PSCR, "of_inputs_5d.npz bytes=1548438020", "of_inputs_5d.npz bytes=1548438021"),
     "is not INVENTORY line 424"),
    ("s0 source md5 changed", setsrc("s0", "md5", "0" * 32), "s0 source is not"),
    ("preserve.log tar sha changed", rep(PLOG, "tar 5bd51c14", "tar 6bd51c14"), "s0 source is not"),
    ("report bytes changed", rep(REPORT, "3,303,587,840 bytes, 425 members", "3,303,587,841 bytes, 425 members"), "s0 source is not"),
    ("post-run size changed", rep(POSTRUN, "3303587840 Oct 23", "3303587841 Oct 23"), "s0 source is not"),
    ("s0 source gains a pscratch copy", setsrc("s0", "pscratch_copy", P + "/5d-stage0-20261023/stage0-inputs.tar"), "s0 source is not"),
    ("a3 member sha changed", setm("a3", 0, "sha256", "1" * 64), "a3 member"),
    ("a3 member dropped", grp("a3", lambda g: g["members"].pop()), "a3: source or count"),
    ("a3 member path outside its dir", setm("a3", 0, "member", P + "/s5e-20260925/runs/cand/assess/nominal/x.npz"),
     "a3: the member set"),
    ("a3 record size changed", rep(A3REC, '"bytes": 970024', '"bytes": 970025'), "a3 member"),
    ("NEED_KIB lowered", rep(LOG, "NEED_KIB_SUBMIT=4857249", "NEED_KIB_SUBMIT=485724"), "NEED_KIB_SUBMIT"),
    ("connect not ACTIVE in login-pins", rep(PINS_FILE, "ACTIVE " + CON, "FROZEN " + CON + " x"), "ACTIVE in login-pins"),
    ("group (c) appears", ("SRC", "    elif gc.stdout.strip():\n", "    elif (gc.stdout + PKG + '/rpd').strip():\n"),
     "group (c) is in this head"),
    # --- 2. protected set, destination, the HARD ITEM, read bans, step t's sender
    ("a3 path under a protected dir", setm("a3", 0, "member", P + "/cov2d-run-20261104/data_R_jitteredge1.npz"), "protected overlap"),
    ("login names a protected dir", before(LOG, SUBMITTED, "ls /pscratch/sd/j/josephrb/ll5d-calib-20261108 >/dev/null"),
     "protected overlap"),
    ("stager names a protected file", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nX = "/pscratch/sd/j/josephrb/fd-1b-20261030/pins.json"'),
     "protected overlap"),
    ("job script names CFS", before(SBA, "HSI=$(command -v hsi)", "# reads /global/cfs/cdirs/m3246/josephrb"), "/global/cfs"),
    ("dest with a .tape component", setm("s0", 0, "dest", "s0/.tape/data_b10_j110.npz"), "a .tape component"),
    ("top named outside the package", ("SRC", '    outside = [l.split(":", 1)[1] for l in gr.stdout.splitlines()',
                                       '    outside = [l.split(":", 1)[1] for l in (gr.stdout + C + ":docs/other/README.md\\n").splitlines()'),
     "the top is named outside the package"),
    ("login writes outside the top", before(LOG, SUBMITTED, 'echo "$id" > /pscratch/sd/j/josephrb/stage0fetch-last.txt'),
     "writes outside the top"),
    ("login appends outside the top", before(LOG, SUBMITTED, 'tee -a "$HOME/stage0fetch.log" </dev/null'), "writes outside the top"),
    ("login TOP-exists refusal gone", rep(LOG, '[ -e "$TOP" ] || [ -L "$TOP" ] && { echo "STOP $TOP exists"; exit 2; }', ":"),
     "refuse an existing top"),
    ("login umask gone", rep(LOG, "\numask 077\n", "\numask 022\n"), "refuse an existing top"),
    ("stager names of_inputs' pscratch original", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nX = "%s"' % OFIN), "HARD ITEM"),
    ("stage_files called for s0", rep(STG, '                stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials)\n',
                                      '                stream, staged = stage_group(g, table["groups"][g], top, logdir, a.hsi, partials)\n'
                                      '                stage_files(g, table["groups"][g], top, partials, errors)\n'), "HARD ITEM"),
    ("of_inputs as an a3 member", setm("a3", 0, "member", OFIN), "HARD ITEM"),
    ("generator opens of_inputs", rep(MK, "def known_bytes():\n", 'def known_bytes():\n    open(OFIN, "rb").close()\n'),
     "HARD ITEM: make_tapestage"),
    ("stager pscratch_copy refusal gone", rep(STG, 'if src.get("pscratch_copy") is not None:', "if False:"),
     "HARD ITEM: the s0 pscratch_copy"),
    ("job script names of_inputs", before(SBA, "HSI=$(command -v hsi)", "# of_inputs_5d"), "HARD ITEM"),
    ("step t sends a pscratch original", rep(SND, TARL, TARL + " " + A3_DIR.rstrip("/")), "send_stage0.sh's stream"),
    ("step t sends of_inputs' original", rep(SND, TARL, TARL + " " + OFIN), "send_stage0.sh"),
    ("step t sends an absolute path", rep(SND, TARL, TARL + " /etc/hosts"), "send_stage0.sh"),
    ("step t tars the a3 tree (.REFUSED sent)", rep(SND, TARL, TARL + " a3"), "send_stage0.sh's stream"),
    ("step t follows links", rep(SND, "tar -cf - --format=pax", "tar -h -cf - --format=pax"), "send_stage0.sh"),
    ("step t names '..'", rep(SND, TARL + "\n", TARL + " ../ensemble-tapestage-20261212\n"), "send_stage0.sh"),
    ("step t reads outside TOP", before(SND, TARL, "cat %sdata_R_jitteredge1.npz >&2" % A3_DIR), "may read outside TOP"),
    ("step t keeps TAR_OPTIONS", rep(SND, UNSET + "\n", ""), "TAR_OPTIONS cleared"),
    ("a failed TAR_OPTIONS unset passes", rep(SND, UNSET, "unset TAR_OPTIONS 2>/dev/null"), "TAR_OPTIONS cleared, a failed unset STOPs"),
    ("a failed TAR_OPTIONS unset passes (behaviour)", mute(["send_stage0.sh"], rep(SND, UNSET, "unset TAR_OPTIONS 2>/dev/null")),
     "send probe TAR_OPTIONS readonly"),
    ("\\u escape check gone", rep(SND, UGREP2, ":"), "no \\u escape in the receipt"),
    ("\\u escape check gone (behaviour)", mute(["send_stage0.sh"], rep(SND, UGREP2, ":")), "send probe receipt holds a \\u escape"),
    ("\\u escape check accepts a hit", rep(SND, '[ "$rc" -eq 1 ] || { echo "STOP the receipt holds', '[ "$rc" -le 1 ] || { echo "STOP the receipt holds'),
     "no \\u escape in the receipt"),
    ("the list read from the file again", rep(SND, SUMSL, 'list=$(cut -c67- SHA256SUMS) || { echo "STOP cut" >&2; exit 2; }'),
     "reads SHA256SUMS other than once"),
    ("rows validated from the file again", rep(SND, "printf '%s\\n' \"$sums\" | grep -q -v -x -E '[0-9a-f]{64}  " + ROWRE + "'; rc=$?",
                                              "grep -q -v -x -E '[0-9a-f]{64}  " + ROWRE + "' SHA256SUMS; rc=$?"),
     "reads SHA256SUMS other than once"),
    ("SHA256SUMS empty passes", rep(SND, '[ -n "$sums" ] || { echo "STOP SHA256SUMS is empty" >&2; exit 2; }', ":"), "SHA256SUMS non-empty"),
    ("step t allows dot-led rows", rep(SND, ROWRE, "(s0|a3)/[A-Za-z0-9_.+-]*(/[A-Za-z0-9_.+-]*)*"), "send probe dot-led row"),
    ("step t allows a listed link", rep(SND, '[ -f "$f" ] && [ ! -L "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }',
                                        '[ -f "$f" ] || { echo "STOP $f is not a regular file, or is a link" >&2; exit 2; }'),
     "send probe listed file is a symlink"),
    ("step t allows a linked dir", rep(SND, '[ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] || { echo "STOP a link on the path of $f" >&2; exit 2; }', ":"),
     "send probe linked dir on the path"),
    ("step t verdict-count gate gone", rep(SND, '[ "$rc" -eq 0 ] && [ "$nv" = 1 ] || { echo "STOP the receipt has $nv \\"verdict\\" lines, not 1 (grep rc $rc)" >&2; exit 2; }', ":"),
     "one verdict line"),
    ("step t link check gone", rep(SND, '[ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ] ||', '[ -e "$TOP/$f" ] ||'), "send_stage0.sh lacks"),
    ("step t receipt gate gone", rep(SND, """grep -q -x -E ' "verdict": "(PASS|PARTIAL)",?' "$TOP/RECEIPT.json" ||""", "true ||"),
     "send_stage0.sh lacks"),
    ("read-ban token in an a3 dest", setm("a3", 0, "dest", "a3/ibucov-data/data_R_jitteredge1.npz"), "read-ban token"),
    ("read-ban token in a record", setsrc("a3", "records", ["docs/x/ibu-coverage-f-20261128/r.json"]), "read-ban token"),
    # --- 3. HPSS verbs
    # D01 A: hsi invocations, not lines or sites
    ("(a) a second hsi Popen site", rep(STG, OSRC_RET, """    subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL).wait()
""" + OSRC_RET), "does not make exactly ONE subprocess call"),
    ("(a) a second hsi Popen site (behaviour)", mute(HSI_STATIC, rep(STG, OSRC_RET, """    subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL).wait()
""" + OSRC_RET)), "hsi invoked 2 times"),
    ("(b) the one Popen in a for loop", rep(STG, POPEN, """    for _ in range(2):
        proc = subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=err)
"""), "HSI ONCE"),
    ("(b) the one Popen in a for loop (behaviour)", mute(["HSI ONCE"], rep(STG, POPEN, """    for _ in range(2):
        proc = subprocess.Popen([hsi, "-q", f"get - : {src['hpss']}"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=err)
""")), "hsi invoked 2 times"),
    ("(b) open_source called in the member loop", rep(STG, S0_LOOKUP, S0_LOOKUP + "                open_source(src, logdir, group + info.name.replace('/', '_'), hsi)\n"),
     "HSI ONCE"),
    ("(b) open_source called in the member loop (behaviour)", mute(["HSI ONCE"], rep(STG, S0_LOOKUP, S0_LOOKUP + "                open_source(src, logdir, group + info.name.replace('/', '_'), hsi)\n")),
     "hsi invoked"),
    ("(b) open_source in a retry loop", rep(STG, OSRC_CALL, "    while True:\n        kind, path, fh, proc = open_source(src, logdir, group, hsi)\n        break\n"),
     "HSI ONCE"),
    ("(b) stage_group called twice", rep(STG, SG_CALL, SG_CALL + SG_CALL), "HSI ONCE"),
    ("(b) stage_group called twice (behaviour)", mute(["HSI ONCE"], rep(STG, SG_CALL, SG_CALL + SG_CALL)), "stager probe pass"),
    ("(b) open_source aliased and called", rep(STG, OSRC_CALL, "    _o = open_source\n    kind, path, fh, proc = _o(src, logdir, group, hsi)\n"), "HSI ONCE"),
    ("(c) os.system runs hsi", rep(STG, OSRC_RET, '    os.system("hsi -q get - : " + src["hpss"] + " > /dev/null")\n' + OSRC_RET),
     "does not make exactly ONE subprocess call"),
    ("(c) os.popen runs hsi", rep(STG, OSRC_RET, '    os.popen("hsi -q get - : " + src["hpss"]).read()\n' + OSRC_RET),
     "does not make exactly ONE subprocess call"),
    ("(d) a second Popen, shell=True, naming hsi", rep(STG, OSRC_RET, """    subprocess.Popen(f"{hsi} -q 'get - : {src['hpss']}' > /dev/null", shell=True).wait()
""" + OSRC_RET), "does not make exactly ONE subprocess call"),
    ("(d) a second Popen, shell=True, naming hsi (behaviour)", mute(HSI_STATIC, rep(STG, OSRC_RET, """    subprocess.Popen(f"{hsi} -q 'get - : {src['hpss']}' > /dev/null", shell=True).wait()
""" + OSRC_RET)), "hsi invoked 2 times"),
    # D01 B: every member check before the first write of its bytes (whole-block moves)
    ("(e) type checks after the write", rep(STG, S0_ALL, S0_LOOKUP + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE + S0_LINK + S0_SPECIAL), "S0 ORDER"),
    ("(e) type checks after the write (behaviour)", mute(["S0 ORDER"], rep(STG, S0_ALL, S0_LOOKUP + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE + S0_LINK + S0_SPECIAL)),
     "stager probe unlisted hard link skipped"),
    ("(e) special-file check after the write", rep(STG, S0_ALL, S0_LOOKUP + S0_LINK + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE + S0_SPECIAL), "S0 ORDER"),
    ("(e) special-file check after the write (behaviour)", mute(["S0 ORDER"], rep(STG, S0_ALL, S0_LOOKUP + S0_LINK + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE + S0_SPECIAL)),
     "stager probe char device member"),
    ("(e) link check after the write", rep(STG, S0_ALL, S0_LOOKUP + S0_SPECIAL + S0_UNL + S0_TWICE + S0_SIZE + S0_WRITE + S0_LINK), "S0 ORDER"),
    ("(e) size check after the write", rep(STG, S0_ALL, S0_LOOKUP + S0_LINK + S0_SPECIAL + S0_UNL + S0_TWICE + S0_WRITE + S0_SIZE), "S0 ORDER"),
    ("(f) name lookup + unlisted skip after the write", rep(STG, S0_ALL, S0_LINK + S0_SPECIAL + S0_TWICE + S0_SIZE + S0_WRITE + S0_LOOKUP + S0_UNL), "S0 ORDER"),
    ("(f) name lookup + unlisted skip after the write (behaviour)", mute(["S0 ORDER"], rep(STG, S0_ALL, S0_LINK + S0_SPECIAL + S0_TWICE + S0_SIZE + S0_WRITE + S0_LOOKUP + S0_UNL)),
     "stager probe pass"),
    ("(f) write path from the tar member's name", rep(STG, '                part = os.path.join(top, m["dest"] + ".partial")\n',
                                                     '                part = os.path.join(top, "s0", os.path.basename(info.name) + ".partial")\n'),
     "S0 ORDER: an s0 write path is built other than from the table's dest"),
    ("(g) unlisted-member skip dropped", rep(STG, S0_UNL, ""), "S0 ORDER"),
    ("(g) unlisted-member skip dropped (behaviour)", mute(["S0 ORDER"], rep(STG, S0_UNL, "")), "stager probe pass"),
    ("(g) unlisted-member skip after the write", rep(STG, S0_ALL, S0_LOOKUP + S0_LINK + S0_SPECIAL + S0_TWICE + S0_SIZE + S0_WRITE + S0_UNL), "S0 ORDER"),
    ("(g) unlisted skip turned into a pass-through", rep(STG, S0_UNL, S0_UNL.replace("continue", "pass")), "S0 ORDER"),
    # D01: needles and orders are met by code only (a commented-out line no longer satisfies them)
    ("connect dest-empty line commented out", rep(CON, '    [ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }',
                                                  '    # [ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }'), "connect: dest empty"),
    ("sender \\u check commented out", rep(SND, UGREP2, "# " + UGREP2), "no \\u escape in the receipt"),
    ("stager unlisted skip commented out", rep(STG, S0_UNL, S0_UNL.replace("                if m is None:\n                    continue", "                # if m is None:\n                #     continue")),
     "S0 ORDER"),
    ("receiver digest gate commented out", rep(RCV, "                    ok = (h.hexdigest(), n) == (want, nbytes)\n",
                                               "                    ok = True  # ok = (h.hexdigest(), n) == (want, nbytes)\n"), "digest+size gate"),
    ("connect re-check moved after step s (whole block)", rep(CON, RECHK_BLK + STEP_S, STEP_S + RECHK_BLK),
     "the fetch cert re-check is not between the gates and step s"),
    ("check_dest opens before the parent check (AST)", rep(RCV, """    pst = os.lstat(os.path.dirname(d))
""", """    os.close(os.open(d, DIRFLAGS))
    pst = os.lstat(os.path.dirname(d))
"""), "check_dest does not check the physical path and the parent before it opens the dest (AST order)"),
    ("login runs htar", before(LOG, SUBMITTED, "htar -tvf /home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs.tar"), "runs htar"),
    ("fetch runs hsi", rep(FET, "\nRC=0\n", "\nRC=0\nhsi -q ls /home/j/josephrb\n"), "names hsi outside"),
    ("connect runs hsi", rep(CON, "\nexit 0\n", "\nhsi -q ls\nexit 0\n"), "names hsi outside"),
    ("sender runs hsi", rep(SND, "\nrc=$?\n", "\nhsi -q ls\nrc=$?\n"), "names hsi outside"),
    ("receiver runs a subprocess", rep(RCV, "import tarfile\n", "import tarfile\nimport subprocess\n"), "recv_stage0.py runs a subprocess"),
    ("stager hsi put", rep(STG, "f\"get - : {src['hpss']}\"", "f\"put - : {src['hpss']}\""), "the stager's hsi call is not"),
    ("stager hsi stdin inherited", rep(STG, "stdin=subprocess.DEVNULL", "stdin=None"), "the stager's hsi call is not"),
    ("stager second subprocess", rep(STG, "    err.close()\n", "    err.close()\n    subprocess.run(['true'])\n"),
     "exactly ONE subprocess"),
    ("stager names htar", rep(STG, "BLOCK = 1 << 20", 'BLOCK = 1 << 20\nTOOL = "htar"'), "naming htar"),
    ("stager TAR_PATH loosened", rep(STG, 'TAR_PATH = re.compile(r"(/[A-Za-z0-9_.+-]+)+\\.tar")', 'TAR_PATH = re.compile(r"(/[^/]+)+\\.tar")'),
     "TAR_PATH"),
    ("table tar path changed", setsrc("s0", "hpss", "/home/j/josephrb/mnv-5d-stage0-inputs-20261023/stage0-inputs2.tar"), "s0 tar path"),
    ("precedent form gone", rep(PRECEDENT, 'hsi -q "get - : $TARP"', 'hsi -q "get - : $TARP.x"'), "precedent form"),
    # --- 4. stager fail-closed points (structure and behaviour)
    ("partials without O_EXCL", repn(STG, PARTL, PARTL.replace("os.O_EXCL | ", ""), 2), "partials O_EXCL"),
    ("a listed link allowed", rep(STG, 'raise Refused(f"{group}: listed member {info.name!r} is a link (type {info.type!r})")', "pass"),
     "a listed link refuses"),
    ("unlisted links refused, not skipped", rep(STG, "                    links_skipped += 1                        # an unlisted link: read past, never written\n                    continue\n", ""),
     "probe unlisted hard link skipped"),
    ("special members pass", rep(STG, "if not (info.isfile() or info.isdir()):", "if False:"), "special member refuses"),
    ("hsi rc ignored (behaviour)", rep(STG, "    if rc != 0:\n", "    if rc != 0 and False:\n"), "probe hsi rc 1"),
    ("md5 not checked (behaviour)", rep(STG, '(reader.n, stream["md5"], stream["sha256"]) != (src["bytes"], src["md5"], src["sha256"])',
                                        '(reader.n, stream["sha256"]) != (src["bytes"], src["sha256"])'), "probe stream md5 wrong"),
    ("stream sha not checked (behaviour)", rep(STG, '(reader.n, stream["md5"], stream["sha256"]) != (src["bytes"], src["md5"], src["sha256"])',
                                               '(reader.n, stream["md5"]) != (src["bytes"], src["md5"])'), "probe stream sha256 wrong"),
    ("missing members not computed", rep(STG, "missing = sorted(set(want) - set(seen))", "missing = []"),
     "missing listed member refuses"),
    ("twice members pass", rep(STG, "                if info.name in seen:\n", "                if False:\n"),
     "listed member twice refuses"),
    ("s0 re-read sha ignored", rep(STG, 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\', 'if s["sha256"] != m["sha256"] \\'),
     "s0 sha written+re-read"),
    ("s0 sha pin ignored (behaviour)", rep(STG, 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\\n                or (m["bytes"] is not None and s["bytes"] != m["bytes"]):',
                                           'if (m["bytes"] is not None and s["bytes"] != m["bytes"]):  # if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\'),
     "probe s0 member sha pin wrong"),
    ("a3 sha not checked", rep(STG, 'if h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"] or n != m["bytes"]:', 'if n != m["bytes"]:'),
     "a3 sha written+re-read+size"),
    ("a3 OSError stops the run", rep(STG, "except (Refused, OSError) as exc:", "except Refused as exc:"), "a3: any OSError unstages"),
    # A3_ROOT (4b93f0ea): A3_DIR must resolve under /pscratch/sd/j/josephrb/; the receipt records a3_dir_real
    ("partials re-read following links", rep(STG, 'return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW), "rb")',
                                             'return os.fdopen(os.open(path, os.O_RDONLY), "rb")'), "partials re-read O_RDONLY|O_NOFOLLOW"),
    ("A3_ROOT widened to /pscratch/", rep(STG, A3ROOTL, 'A3_ROOT = "/pscratch/"'), "A3_ROOT is exactly"),
    ("A3_ROOT without its trailing /", rep(STG, A3ROOTL, 'A3_ROOT = "/pscratch/sd/j/josephrb"'), "A3_ROOT is exactly"),
    ("A3_ROOT without its trailing / (behaviour)", ("SRC+", NEED_ROOT, NEED_ROOT.replace(", 1),", ", 0),"),
                                                    rep(STG, A3ROOTL, 'A3_ROOT = "/pscratch/sd/j/josephrb"')), "stager probe pass"),
    ("walk prefix check without the /", rep(STG, "if not path.startswith(A3_ROOT):", 'if not path.startswith(A3_ROOT.rstrip("/")):'),
     "walk: under A3_ROOT"),
    # --- the a3 walk (b7ddf092): (a) dir fds only as dir_fd, never listed; (b) components = the member path's; (c) closed
    ("listdir on a walk fd", rep(STG, WLOOP, "            os.listdir(nxt)\n" + WLOOP), "WALK (a)"),
    ("scandir on a walk fd", rep(STG, WLOOP, "            list(os.scandir(cur))\n" + WLOOP), "WALK (a)"),
    ("fstat on a walk fd", rep(STG, WLOOP, "            os.fstat(nxt)\n" + WLOOP), "WALK (a)"),
    ("read on the root fd", rep(STG, 'cur = os.open(A3_ROOT, os.O_RDONLY | os.O_DIRECTORY)\n',
                                'cur = os.open(A3_ROOT, os.O_RDONLY | os.O_DIRECTORY)\n    os.read(cur, 1)\n'), "WALK (a)"),
    ("the stager lists A3_ROOT", rep(STG, "BLOCK = 1 << 20", "BLOCK = 1 << 20\nROOTLIST = sorted(os.listdir(A3_ROOT))"), "WALK (a)"),
    ("a walk component from outside the a3 path", rep(STG, "        for part in parts[:-1]:\n",
                                                      '        for part in ["s5p-20260926", "bank_detector"] + parts[:-1]:\n'), "WALK (b)"),
    ("the walk's components from a constant", rep(STG, 'parts = path[len(A3_ROOT):].split("/")', 'parts = A3_DIR[len(A3_ROOT):].split("/") + [path.rsplit("/", 1)[1]]'),
     "WALK (b)"),
    ("the walk starts above A3_ROOT", rep(STG, "cur = os.open(A3_ROOT, os.O_RDONLY | os.O_DIRECTORY)", 'cur = os.open(os.path.dirname(A3_ROOT[:-1]), os.O_RDONLY | os.O_DIRECTORY)'),
     "WALK (b)"),
    ("O_NOFOLLOW dropped on a walk dir", rep(STG, WDIR, WDIR.replace(" | os.O_NOFOLLOW", "")), "walk: each dir O_RDONLY|O_DIRECTORY|O_NOFOLLOW"),
    ("O_NOFOLLOW dropped on a walk dir (behaviour)", mute(["stage_tape.py", "WALK", "the a3 file opener", "the bare root", "protected overlap"],
                                                          rep(STG, WDIR, WDIR.replace(" | os.O_NOFOLLOW", ""))),
     "stager probe a3 intermediate dir is a symlink"),
    ("O_DIRECTORY dropped on a walk dir", rep(STG, WDIR, WDIR.replace(" | os.O_DIRECTORY", "")), "walk: each dir O_RDONLY|O_DIRECTORY|O_NOFOLLOW"),
    ("O_NONBLOCK dropped on the a3 file", rep(STG, WFILE, WFILE.replace("os.O_NONBLOCK | ", "")), "walk: the file O_NONBLOCK|O_RDONLY|O_NOFOLLOW"),
    ("O_NONBLOCK dropped on the a3 file (behaviour)", mute(["stage_tape.py", "WALK", "the a3 file opener", "the bare root", "protected overlap"],
                                                           rep(STG, WFILE, WFILE.replace("os.O_NONBLOCK | ", ""))),
     "stager probe a3 file is a fifo"),
    ("O_NOFOLLOW dropped on the a3 file (behaviour)", mute(["stage_tape.py", "WALK", "the a3 file opener", "the bare root", "protected overlap"],
                                                           rep(STG, WFILE, WFILE.replace(" | os.O_NOFOLLOW", ""))),
     "stager probe a3 file is a symlink"),
    ("ELOOP not unstaged as BAD", rep(STG, WELOOP, "if False:"), "walk: a link (ELOOP/ENOTDIR) unstages as BAD"),
    ("ELOOP not unstaged as BAD (behaviour)", mute(["stage_tape.py"], rep(STG, WELOOP, "if False:")), "stager probe a3 file is a symlink"),
    ("ENOTDIR not unstaged as BAD", rep(STG, WELOOP, "if exc.errno in (errno.ELOOP,):"), "walk: a link (ELOOP/ENOTDIR) unstages as BAD"),
    ("a walk dir fd not closed in the loop", rep(STG, WLOOP, "            cur = nxt\n"), "WALK (c)"),
    ("the walk's finally close gone", rep(STG, '    finally:\n        os.close(cur)\n    return os.fdopen(fd, "rb")',
                                          '    finally:\n        pass\n    return os.fdopen(fd, "rb")'), "WALK (c)"),
    ("a3 opened by path again", rep(STG, 'src = open_a3(m["member"])', 'src = open_nofollow(m["member"])'), "a3 opened by the walk"),
    ("a3 opened by path again (behaviour)", mute(["stage_tape.py", "HARD ITEM"], rep(STG, 'src = open_a3(m["member"])', 'src = open_nofollow(m["member"])')),
     "stager probe a3 intermediate dir is a symlink"),
    ("a3_dir_real not recorded", rep(STG, A3REC_L, '"unstaged": unstaged}'), "a3_dir_real recorded"),
    ("a3_dir_real not recorded (behaviour)", ("SRC+", NEED_REC, NEED_REC.replace(", 1),", ", 0),"), rep(STG, A3REC_L, '"unstaged": unstaged}')),
     "stager probe pass"),
    ("a3_dir_real unresolved (behaviour)", ("SRC+", NEED_REC, NEED_REC.replace(", 1),", ", 0),"),
                                            rep(STG, A3REC_L, '"unstaged": unstaged, "a3_dir_real": A3_DIR}')),
     "stager probe pass"),
    ("A3_ROOT used beyond its check", before(STG, "BLOCK = 1 << 20", "TOPCHK = A3_ROOT"), "the bare root /pscratch/sd/j/josephrb"),
    ("the bare root named in the sender", rep(SND, "tar rc=$rc", "tar rc=$rc /pscratch/sd/j/josephrb/"), "the bare root /pscratch/sd/j/josephrb"),
    ("a3 dir rule gone", rep(STG, 'if not (isinstance(m["member"], str) and m["member"].startswith(A3_DIR)):', 'if not isinstance(m["member"], str):'),
     "a3 under its dir"),
    ("a3 size check gone", rep(STG, 'if not stat.S_ISREG(st_.st_mode) or st_.st_size != m["bytes"]:', "if not stat.S_ISREG(st_.st_mode):"),
     "a3 regular of its size"),
    ("logs-stage not exclusive", rep(STG, "os.mkdir(logdir, 0o755)", "os.makedirs(logdir, 0o755, exist_ok=True)"), "logs-stage exclusive"),
    ("stager umask gone", rep(STG, "os.umask(0o077)", "os.umask(0o022)"), "stage_tape.py: umask 077"),
    ("stager table digest not compared", rep(STG, "hashlib.sha256(raw).hexdigest() != digest", "False"), "stage_tape.py: table digest compared"),
    ("groups need not be both", rep(STG, "if sorted(groups) != sorted(GROUPS):", "if not set(groups) <= set(GROUPS):"),
     "groups exactly a3,s0"),
    ("unstaged a3 still PASS", rep(STG, 'receipt.update(verdict="PARTIAL" if unstaged else "PASS"', 'receipt.update(verdict="PASS"'),
     "PARTIAL only on a3 unstaged"),
    # (D01: the comment-only "promotion-order marker gone" plant is replaced by a real move)
    ("promotion moved into the staging loop", rep(STG, """            staged_all += staged
        for g in receipt["groups"]:                           # every group verified before anything is promoted
            promote(top, receipt["groups"][g]["members"], partials, created)
""", """            staged_all += staged
            promote(top, receipt["groups"][g]["members"], partials, created)
"""), "STAGER ORDER"),
    # --- 4. receiver (step t)
    ("receiver writes without O_EXCL", rep(RCV, RFINAL, RFINAL.replace("os.O_EXCL", "os.O_TRUNC")), "written O_EXCL|O_NOFOLLOW"),
    ("receiver follows a symlink", rep(RCV, RFINAL, RFINAL.replace(" | os.O_NOFOLLOW", "")), "written O_EXCL|O_NOFOLLOW"),
    ("receiver digest check removed", rep(RCV, "ok = (h.hexdigest(), n) == (want, nbytes)", "ok = True"), "digest+size gate"),
    ("receiver allows '..'", rep(RCV, 'c not in (".", "..")', 'c != "."'), "safe relative names"),
    ("receiver writes the .partial by path", rep(RCV, RFINAL, RFINAL.replace('base + ".partial"', 'final + ".partial"')),
     "written O_EXCL|O_NOFOLLOW as .partial at the dir fd"),
    ("receiver writes the .partial by path (behaviour: TOCTOU)", mute(["recv_stage0.py"], rep(RCV, RFINAL, RFINAL.replace('base + ".partial"', 'final + ".partial"'))),
     "recv probe TOCTOU dest"),
    ("receiver re-opens the dest by path", rep(RCV, "dfd = make_dirs(fds[g], os.path.dirname(rel))", "dfd = make_dirs(os.open(dests[g], DIRFLAGS), os.path.dirname(rel))"),
     "one dir fd per subdirectory, from the dest fd"),
    ("receiver re-opens the dest by path (behaviour: TOCTOU)", mute(["recv_stage0.py"], rep(RCV, "dfd = make_dirs(fds[g], os.path.dirname(rel))",
                                                                                         "dfd = make_dirs(os.open(dests[g], DIRFLAGS), os.path.dirname(rel))")),
     "recv probe TOCTOU parent"),
    ("receiver dest opened following links", rep(RCV, "DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW", "DIRFLAGS = os.O_RDONLY | os.O_DIRECTORY"), "DIRFLAGS"),
    ("receiver subdir made by path", rep(RCV, "os.mkdir(part, 0o700, dir_fd=cur)", "os.mkdir(os.path.join(str(cur), part), 0o700)"),
     "subdirs made at the parent's fd"),
    ("receiver links by path", rep(RCV, 'os.link(base + ".partial", base, src_dir_fd=dfd, dst_dir_fd=dfd, follow_symlinks=False)',
                                   'os.link(final + ".partial", final, follow_symlinks=False)'), "linked to its final name only at its pin, at the dir fd"),
    ("receiver chmods by path", rep(RCV, "os.fchmod(fh.fileno(), 0o444)", 'os.chmod(final + ".partial", 0o444)'), "0444 by fchmod"),
    ("receiver links without checking ok", rep(RCV, "                if ok:\n                    os.link(base", "                if True:\n                    os.link(base"),
     "linked only when ok"),
    ("receiver opens the dest before its checks", rep(RCV, "    if not os.path.isabs(d) or os.path.realpath(d) != d:\n",
                                                      "    fd = os.open(d, DIRFLAGS)\n    if not os.path.isabs(d) or os.path.realpath(d) != d:\n"),
     "check_dest does not check the physical path and the parent before it opens"),
    ("receiver accepts symlinks", rep(RCV, "            if not info.isfile():\n", "            if not (info.isfile() or info.issym()):\n"),
     "a link or special entry refuses"),
    ("receiver accepts unlisted names", rep(RCV, "if name not in pins:", "if False:"), "only table dests"),
    ("receiver dest emptiness gone", rep(RCV, "    if os.listdir(fd):\n", "    if False:\n"), "recv_stage0.py: dest empty"),
    ("receiver ignores the unstaged list", rep(RCV, 'if miss["a3"] != unstaged or r.get("verdict") != ("PARTIAL" if unstaged else "PASS"):', "if False:"),
     "a3 missing == the stager's unstaged"),
    ("receiver exits 0 on STOP", rep(RCV, 'return 0 if rec["verdict"] in ("PASS", "PARTIAL") else 2', "return 0"),
     "exit 0 only on PASS/PARTIAL"),
    ("receiver table digest not compared", rep(RCV, "hashlib.sha256(raw).hexdigest() != digest", "False"), "recv_stage0.py: table digest compared"),
    ("receiver physical-path check removed", rep(RCV, "if not os.path.isabs(d) or os.path.realpath(d) != d:", "if not os.path.isabs(d):"),
     "dest is its own physical path"),
    ("receiver parent check removed", rep(RCV, "if not stat.S_ISDIR(pst.st_mode) or pst.st_uid != os.getuid() or pst.st_mode & 0o077:", "if False:"),
     "dest parent ours, no group/other access"),
    ("receiver writes the final name directly", rep(RCV, RFINAL, RFINAL.replace('base + ".partial"', "base")), "written O_EXCL|O_NOFOLLOW as .partial"),
    ("receiver SHA256SUMS optional", rep(RCV, 'if "RECEIPT.json" not in remote or "SHA256SUMS" not in remote:', 'if "RECEIPT.json" not in remote:'),
     "SHA256SUMS required"),
    ("receiver SHA256SUMS not compared", rep(RCV, '        check_sums(remote["SHA256SUMS"], got)\n', "        pass\n"), "SHA256SUMS checked"),
    ("receiver cut-stream record lost", rep(RCV, '        rec["incomplete"] = state["incomplete"]\n', "        pass\n"), "a cut stream keeps its record"),
    ("receiver gains an fs call", rep(RCV, "    os.umask(0o077)\n", "    os.umask(0o077)\n    os.rename(a.out, a.out) if False else None\n"),
     "filesystem calls are not exactly"),
    # --- 5. registration line
    ("-o line removed (registration)", rep(LOG, OLINE + "\n", ""), "the release / scontrol -o / end lines"),
    ("-o fallback lacks the name", rep(LOG, "a line naming $id and $J\"", "a line naming $id\""), "the release / scontrol -o / end lines"),
    ("exit before the -o line", before(LOG, OLINE, '[ -n "$sj" ] || exit 0'), "not reached unconditionally"),
    ("stop before the -o line", before(LOG, OLINE, 'sleep 1 || stop "sleep"'), "not reached unconditionally"),
    # --- 6. L08 / L07
    ("stager gains an atime guard", rep(STG, "BLOCK = 1 << 20", "BLOCK = 1 << 20\nATIME_RC = 0"), "L08 BLOCKER candidate"),
    ("job script gains an atime check", before(SBA, "HSI=$(command -v hsi)", 'atime_check "$TOP" || stop atime'), "L08 BLOCKER candidate"),
    ("a3 opener flags changed", rep(STG, WFILE, WFILE.replace(", dir_fd=cur)", " | os.O_SYNC, dir_fd=cur)")),
     "the a3 file opener is not exactly"),
    ("a live job reads an a3 file", ("SRC*", [FORCE_LIVE, ("            texts[f] = t\n",
                                     "            t = t + '\\nX = \"%sboot/boot_b1.npz\"\\n'\n            texts[f] = t\n" % A3_DIR)], None),
     "L07/L08: live job"),
    ("a live job guards the new top", ("SRC*", [FORCE_LIVE, ("            texts[f] = t\n",
                                       "            t = t + '\\nG = \"%s/ensemble-stage0fetch-20261212/s0\"\\n'\n            texts[f] = t\n" % P)], None),
     "L07/L08: live job"),
    # (the LL5D exemption plant is retired: 63050573 is TERMINAL in the ledger, so its exemption code is not reached)
    ("a live job without a code map", ("SRC", "    live_ids = [(f[0], f[1]) for f in fj if f[0] not in term]\n",
                                       "    live_ids = [(f[0], f[1]) for f in fj if f[0] not in term] + [('63099999', 'newfam')]\n"),
     "has no code map"),
    ("atime file in a live package names the a3 dir", ("SRC", "    for l in a3at.stdout.splitlines():\n",
                                                        "    for l in (a3at.stdout + C + ':' + ENS + '/ll5d-pilot-part-20261210/x-atime.json\\n').splitlines():\n"),
     "an atime-named file in a live package"),
    # --- 7. the job
    ("second sbatch", before(LOG, SUBMITTED, 'id2=$(sbatch --parsable -J "$J" "$JOB")'), "sbatch command lines, not 1"),
    ("sbatch array", rep(LOG, SBL, SBL.replace("--hold ", "--hold --array=0-3 ")), "array/dependency"),
    ("sbatch not held", rep(LOG, SBL, SBL.replace("--hold ", "")), "the sbatch lacks --hold"),
    ("sbatch QOS regular", rep(LOG, SBL, SBL.replace("-q xfer", "-q regular")), "the sbatch lacks -q xfer"),
    ("sbatch no-requeue gone", rep(LOG, SBL, SBL.replace("--no-requeue ", "")), "the sbatch lacks --no-requeue"),
    ("sbatch licenses gone", rep(LOG, SBL, SBL.replace("--licenses=SCRATCH ", "")), "the sbatch lacks --licenses=SCRATCH"),
    ("job script runs srun", before(SBA, "HSI=$(command -v hsi)", "srun hostname"), "Slurm write verb"),
    ("fetch cancels", rep(FET, "\nRC=0\n", "\nRC=0\nscancel -u josephrb\n"), "Slurm write verb"),
    ("sender cancels", rep(SND, "\nrc=$?\n", "\nrc=$?\nscancel -u josephrb\n"), "Slurm write verb"),
    ("login cancels all", before(LOG, SUBMITTED, "scancel -u josephrb"), "scancel outside its own job"),
    ("login holds another job", before(LOG, SUBMITTED, 'scontrol hold "$other"'), "scontrol outside show/release"),
    ("squeue gate prefix loosened", rep(LOG, 'index(n, "enss0_") == 1', 'index(n, "enss0X_") == 1'), "squeue family gate"),
    ("record read-back QOS changed", rep(LOG, '"QOS=xfer" ', '"QOS=regular" '), "record read-back lacks"),
    ("job script second stager call", rep(SBA, PYCALL + "\n", PYCALL + "\n" + PYCALL + "\n"), "exactly one stager call"),
    ("family under a pair exclusion", ("SRC", "    for l in open(PAIRS).read().splitlines():",
                                       "    for l in (open(PAIRS).read() + 'enss0_.*\\tx\\tR9\\n').splitlines():"),
     "falls under pair exclusion"),
    # --- 8. atime-named files
    ("atime file holds the top", ("SRC", "    for l in at.stdout.splitlines():\n",
                                  "    for l in (at.stdout + C + ':fd/x/atime-groups.txt\\n').splitlines():\n"),
     "atime-named files hold this package's tokens"),
]
# D01 (3): /global, CFS and lookalike paths, a real use planted in EVERY run file (a stat / ls / table record)
GPY = "/global/homes/j/josephrb/.conda/envs/root_6_28/bin/python3"
PTOP = "/pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212"
G_AT = {CON: ("set -o noclobber\n", "sh"), LOG: ("umask 077\n", "sh"), SBA: ("PY=%s\n" % GPY, "sh"),
        FET: ("TOP=%s\n" % PTOP, "sh"), SND: ("TOP=%s\n" % PTOP, "sh"), STG: ("import os\n", "py"), RCV: ("import os\n", "py"),
        TAB: ('    "records": [\n     "docs/orchestration/state/measurement-paper/5d-design-20261023/stage0/receipts-P/preserve.log"', "json")}
G_PATHS = [("/global/u2/x", "global"), ("/global/scratch/x", "global"), ("/global/cfs/cdirs/m3246/x", "cfs"),
           ("/dvs_ro/cfs/x", "cfs"), ("/global/homes/j/josephrbX/x", "lookalike"), ("/pscratch/sd/j/josephrbX/x", "lookalike"),
           ("/home/j/josephrbX/x", "lookalike"), ("/pscratch/sd/k/other/x", "pscratch")]


def g_use(kind, xs):
    if kind == "sh":
        return "ls -d %s >/dev/null 2>&1 || :\n" % " ".join(xs)
    if kind == "py":
        return "".join("os.stat(%r); " % x for x in xs)[:-2] + "\n"
    return "\n     %r," % " ".join(xs)


def g_plant(path, xs):
    anchor, kind = G_AT[path]
    if kind == "json":
        return rep(path, anchor, anchor.replace("[", "[" + g_use(kind, xs).replace("'", '"'), 1))
    return rep(path, anchor, anchor + g_use(kind, xs))


for _p in sorted(G_AT):
    _f = _p.rsplit("/", 1)[1]
    for _x, _k in G_PATHS:
        PLANTS.append(("%s names %s" % (_f, _x), g_plant(_p, [_x]), "GLOBAL/CFS [%s] %s:" % (_k, _f)))
    _first = GPY if _p == SBA else PTOP + "/SHA256SUMS"
    PLANTS.append(("%s: two paths on one line (%s, then /global/u2/x)" % (_f, _first.rsplit("/", 1)[1]),
                   g_plant(_p, [_first, "/global/u2/x"]), "GLOBAL/CFS [global] %s:" % _f))
PLANTS += [
    ("sbatch: the reviewed python path with a suffix", rep(SBA, "PY=%s\n" % GPY, "PY=%sX\n" % GPY), "GLOBAL/CFS [global] sbatch_tapestage.sh:"),
    ("sbatch: $SCRATCH named", rep(SBA, "PY=%s\n" % GPY, "PY=%s\nls -d $SCRATCH/x >/dev/null 2>&1 || :\n" % GPY),
     "GLOBAL/CFS [scratch] sbatch_tapestage.sh:"),
    ("sender: a second path on the TOP line", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s /usr/bin/true\n" % PTOP),
     "send_stage0.sh:12 may read outside TOP"),
    ("sender: an absolute path starting with a digit", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s\ncat </2x/y >/dev/null || :\n" % PTOP),
     "may read outside TOP"),
]
# D01 (4): PROBE-REWRITE: every anchor a probe rewrites, moved / duplicated / split in its target file
A3DIRL = '\nA3_DIR = "/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/"'
DEST_FOR = '  for d in "$DEST_S0" "$DEST_A3"; do\n'
RELL = 'scontrol release "$id" || stop "release $id"\n'
PLANTS += [
    ("PR: A3_ROOT line duplicated", rep(STG, A3ROOTL, A3ROOTL + "\n" + A3ROOTL), "PROBE-REWRITE stager A3_DIR/A3_ROOT"),
    ("PR: A3_ROOT line split", rep(STG, A3ROOTL, 'A3_ROOT = "/pscratch/sd/j/" "josephrb/"'), "PROBE-REWRITE stager A3_DIR/A3_ROOT"),
    ("PR: A3_ROOT re-set through globals()", rep(STG, A3ROOTL, A3ROOTL + '\nglobals()["A3_ROOT"] = "/pscratch/sd/j/josephrb/"'),
     "PROBE-REWRITE stager A3_DIR/A3_ROOT"),
    ("PR: A3_DIR line duplicated", rep(STG, A3DIRL, A3DIRL + A3DIRL), "PROBE-REWRITE stager A3_DIR/A3_ROOT"),
    ("PR: A3_DIR line moved into an expression", rep(STG, A3DIRL, '\nA3_DIR = str("/pscratch/sd/j/josephrb/s5e-20260925/runs/cand/assess/data/")'),
     "PROBE-REWRITE stager A3_DIR/A3_ROOT"),
    ("PR: TCMD line duplicated", rep(CON, TCMDL + "\n", TCMDL + "\n" + TCMDL + "\n"), "PROBE-REWRITE TCMD"),
    ("PR: TCMD split (+= on a second line)", rep(CON, TCMDL + "\n", TCMDL + '\nTCMD+=" "\n'), "PROBE-REWRITE TCMD"),
    ("PR: TCMD re-set by printf -v", rep(CON, TCMDL + "\n", TCMDL + '\nprintf -v TCMD "%s" "$TCMD"\n'), "PROBE-REWRITE TCMD"),
    ("PR: TCMD names its PATH twice (COPYFILE anchor)", rep(CON, TCMDL + "\n", TCMDL.replace("PATH=/usr/bin:/bin ", "PATH=/usr/bin:/bin PATH=/usr/bin:/bin ") + "\n"),
     "PROBE-REWRITE TCMD COPYFILE_DISABLE"),
    ("PR: sender TOP line duplicated", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s\nTOP=%s\n" % (PTOP, PTOP)), "PROBE-REWRITE send probes sender TOP"),
    ("PR: sender TOP re-set by +=", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s\nTOP+=/\n" % PTOP), "PROBE-REWRITE send probes sender TOP"),
    ("PR: sender TOP made readonly", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s\nreadonly TOP\n" % PTOP), "PROBE-REWRITE send probes sender TOP"),
    ("PR: sender TOP line moved into export", rep(SND, "\nTOP=%s\n" % PTOP, "\nexport TOP=%s\n" % PTOP), "PROBE-REWRITE send probes sender TOP"),
    ("PR: e2e sender TOP duplicated", rep(SND, "TOP=%s\n" % PTOP, "TOP=%s\nTOP=%s\n" % (PTOP, PTOP)), "PROBE-REWRITE e2e pass sender TOP"),
    ("PR: connect dest-gate loop duplicated", rep(CON, DEST_FOR, DEST_FOR + "    :\n  done\n" + DEST_FOR), "PROBE-REWRITE dest gate"),
    ("PR: receiver main binds check_dest at def time", rep(RCV, "def main(argv=None):", "def main(argv=None, check_dest=check_dest):"),
     "PROBE-REWRITE recv TOCTOU dest"),
    ("PR: login release line duplicated", rep(LOG, RELL, RELL + RELL), "the release / scontrol -o / end lines are not as stated (2 x"),
]
WANT = {n: w for n, _, w in PLANTS}
assert len(WANT) == len(PLANTS), "plant names repeat"


def run(mut):
    def WRAP_GIT(g):
        def w(*a):
            b = g(*a)
            if mut is not None and a[0] == "show" and ":" in a[1] and a[1].split(":", 1)[0] == C:
                return mut(a[1].split(":", 1)[1], b)
            return b
        return w
    ns = {"__name__": "__fence__", "__file__": F, "WRAP_GIT": WRAP_GIT}
    old = sys.argv
    sys.argv = ["fence_stage0fetch.py", C] + (["--trial"] if TRIAL else [])
    buf = io.StringIO()
    rc = None
    try:
        with contextlib.redirect_stdout(buf):
            exec(compile(SRC, F, "exec"), ns)
    except SystemExit as e:
        rc = e.code
    except Exception as e:
        rc = "EXC %s: %s" % (type(e).__name__, e)
    finally:
        sys.argv = old
    return rc, buf.getvalue()


if os.environ.get("PLANTS_ANCHORS_ONLY") == "1":   # static: every anchor at its count in its file at C (no fence run)
    bad = 0
    for name, mut, want in PLANTS:
        for a_ in ([e[0] for e in mut[1]] if isinstance(mut, tuple) and mut[0] == "SRC*" else [mut[1]] if isinstance(mut, tuple) else []):
            if SRC.count(a_) != 1:
                bad += 1
                print("SRC ANCHOR %d x: %s" % (SRC.count(a_), a_[:80]))
    for path, a, k in ANCHORS_USED:
        t = subprocess.run(["git", "-C", REPO, "show", "%s:%s" % (C, path)], capture_output=True, check=True).stdout.decode()
        if t.count(a) != k:
            bad += 1
            print("ANCHOR %d x (want %d) in %s: %s" % (t.count(a), k, path, a[:80]))
    print("plants %d, anchors checked: %d, wrong count: %d" % (len(PLANTS), len(ANCHORS_USED), bad))
    sys.exit(1 if bad else 0)

rc, out = run(None)
res = [l for l in out.splitlines() if l.startswith("RESULT:")]
base_ok = rc == 0 and res == ["RESULT: TRIAL CLEAR" if TRIAL else "RESULT: CLEAR"]
print("baseline rc=%s %s" % (rc, res))
miss = 0 if base_ok else 1
SRC1 = SRC
assert SRC.count('prot = [l.strip() for l in praw.decode().splitlines() if l.strip()]') == 1
SRC = SRC.replace('prot = [l.strip() for l in praw.decode().splitlines() if l.strip()]',
                  'prot = [l.strip() for l in praw.decode().splitlines() if l.strip()][:35]')
assert SRC != SRC1
rc, out = run(None)
res = [l for l in out.splitlines() if l.startswith("RESULT:")]
ok = rc == 1 and "the 36 file does not hold 36 distinct paths" in out and len(res) == 1 and "STOP" in res[0]
print("%-4s %-44s rc=%s" % ("OK" if ok else "MISS", "fail-closed: prot with 35 lines", rc), flush=True)
miss += not ok
SRC = SRC1
_ONLY = [n for n in os.environ.get("PLANTS_ONLY", "").split("\n") if n]   # a targeted rerun: exact plant names, one per line
assert all(n in WANT for n in _ONLY), "PLANTS_ONLY names an unknown plant"
if _ONLY:
    PLANTS = [p_ for p_ in PLANTS if p_[0] in _ONLY]
    print("TARGETED RERUN of %d plant(s): %r" % (len(PLANTS), _ONLY))
for name, mut, want in PLANTS:
    if isinstance(mut, tuple):   # a fence-source plant (the input is not read through git show at C)
        edits = mut[1] if mut[0] == "SRC*" else [(mut[1], mut[2])]
        SRC, bad_ = SRC1, []
        for a_, b_ in edits:     # PROBE-REWRITE: each anchor exactly once BEFORE replacing; else this plant is a MISS
            if SRC.count(a_) != 1 or a_ == b_:
                bad_.append("%d x %r" % (SRC.count(a_), a_[:60]))
            SRC = SRC.replace(a_, b_)
        if bad_ or mut[0] not in ("SRC", "SRC+", "SRC*"):
            SRC = SRC1
            miss += 1
            print("MISS %-44s PROBE-REWRITE: fence-source anchor %s" % (name, bad_), flush=True)
            continue
        rc, out = run(mut[2] if mut[0] == "SRC*" else mut[3] if mut[0] == "SRC+" else None)
        SRC = SRC1
    else:
        rc, out = run(mut)
    g = [l[6:] for l in out.splitlines() if l.startswith("GATE: ")]
    res = [l for l in out.splitlines() if l.startswith("RESULT:")]
    ok = rc == 1 and any(want in x for x in g) and len(res) == 1 and "STOP" in res[0]
    miss += not ok
    print("%-4s %-44s rc=%s gates=%d | want %r" % ("OK" if ok else "MISS", name, rc, len(g), want), flush=True)
    if not ok:
        print("     " + " | ".join(g)[:600] + " || " + (out.strip().splitlines() or ["<no output>"])[-1][:200])
print("plants: %d (+1 fail-closed) | misses+baseline failures: %d" % (len(PLANTS), miss))
print("RESULT:", "ALL PLANTS TRIPPED" if miss == 0 else "MISSES")
sys.exit(0 if miss == 0 else 1)
