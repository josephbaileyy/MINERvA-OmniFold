#!/usr/bin/python3 -I -B
"""Plants for fence_pscratch_delete.py. Each plant copies the package (and the dry-run files the fence reads) and
applies ONE real change (its anchor must occur exactly the stated number of times). It re-pins the connect's
DELETER_SHA for a changed deleter.py (unless the plant says norepin), runs the fence on the copy with --trial --plant,
and passes only if the fence prints RESULT: STOP with its expected gate among the GATE lines. A CONTROL (want None) is a
benign real change: it passes only on RESULT: TRIAL CLEAR, and a tripped control fails the run.

  plants_pscratch_delete.py                      check every anchor's count; run nothing (the default)
  plants_pscratch_delete.py --run --repo CLONE   run every plant (needs an ops slot); CLONE is the laptop clone the
                                                 fence's recent-mentions probe reads
  plants_pscratch_delete.py --one NAME --repo CLONE --out FILE
                                                 run ONE plant (exact name) and write the fence's full output to FILE
  plants_pscratch_delete.py --run --repo CLONE --shard K/N
                                                 run shard K of N: the real plants dealt round-robin (each runs in
                                                 exactly one shard), every control and the baseline in every shard;
                                                 machine lines PLANT / CONTROL / BASELINE / SHARD ... end ... for the
                                                 merging runner (run_plants_4.sh)
  plants_pscratch_delete.py --plan N             print the N-shard plan and check it (runs nothing)
"""
import hashlib, os, re, shutil, subprocess, sys, tempfile, time

HERE = os.path.dirname(os.path.abspath(__file__))
# the fence compares ast.unparse text written for CPython 3.9 (the 12-12 laptop /usr/bin/python3 3.9.6); on omni-fleet that is
# uv's 3.9 (ops installed 2026-12-18). The fence's PYTHON-3.9 gate refuses any other version, so an override cannot open it.
FENCE_PY = os.environ.get("FENCE_PY", "/home/agent/.local/share/uv/python/cpython-3.9-linux-x86_64-gnu/bin/python3.9")
TREE = os.path.dirname(HERE)
RUN3 = "dryrun-receipts/run3-20261217T142314Z"   # round 3 (was run2-20261212T132307Z on 12-12)
D, C, B, L, HO, AL = "deleter.py", "connect_pscratch_delete.sh", "build_delete_list.py", "delete-list.tsv", "hold-roots.tsv", "allow-pinned.tsv"
LG = "local_gate.py"
AG = "local-gate-allow.tsv"     # round 4: the reviewed hits the local gate lets pass (pinned in local_gate.py as ALLOW_SHA)
FL, TK, MF = "fixup-list-16.tsv", "fixup-tracked.tsv", "make_fixup_inputs.py"
FIX_ROW1_HEAD = "9838256247dbb39a6769ba1390bb62f720de374a"
FIX_ROW4_HEAD = "3c4e63e59ba7e9cd832d74d0ef42f1c6e6ad3a2c"
FZ = "../dryrun-package/finalize.py"
PKG_FILES = (D, C, B, LG, L, "listing-roots.tsv", HO, AL, "build-summary.txt", "README.md", "fence_pscratch_delete.py", FL, TK, MF, AG)
DEL_RUN = "delete-receipts/run-20261212T160424Z/delete"
TREE_FILES = ("dryrun-package/finalize.py", "dryrun-package/prot.txt", "dryrun-package/prober.py", RUN3 + "/finalize/dryrun.json",
              DEL_RUN + "/delete-receipt.tsv", DEL_RUN + "/deleter.json.txt")

# (name, file, anchor, replacement, anchor count, expected gate[, flag])
#   flag: norepin | control* (benign: must stay TRIAL CLEAR) | edit_list | add_hold | add_allow | repo_behind | fix_head | fix_drop |
#         trk_extra | trk_extra_norepin | allow_drop | control_allow_same
PL = [
    # --- EXCLUSIVE window (connect) ----------------------------------------------------------------------------------------
    ("EXCLUSIVE: more than one block accepted", C, '[ "$n" = 1 ] || { echo "EXCLUSIVE:', '[ "$n" -ge 1 ] || { echo "EXCLUSIVE:', 1, "EXCLUSIVE-LOCK"),
    ("EXCLUSIVE: PENDING blocks not counted", C, "n=$(awk 'BEGIN { RS = \"\" } END { print NR }' \"$LOCK\")",
     "n=$(awk 'BEGIN { RS = \"\" } $1 !~ /^token=PENDING-/ { n++ } END { print n + 0 }' \"$LOCK\")", 1, "EXCLUSIVE-LOCK"),
    ("families=pscratch_delete check removed", C, "  [ \"$(printf '%s\\n' \"$b\" | /usr/bin/grep -cx 'families=pscratch_delete')\" = 1 ] \\\n"
     "    || { echo \"token $TOKEN does not declare FAMILIES pscratch_delete\"; return; }\n", "", 1, "EXCLUSIVE-LOCK"),
    # --- EXCLUSIVE during the run (ruling 1) ----------------------------------------------------------------------------------
    ("EXCLUSIVE: no lock re-read before each root (always GO)", C,
     'if [ -z "$stop" ]; then\n        why=$(lock_why)\n        [ "$why" = OK ] || stop="$why"\n      fi\n', "", 1, "CONNECT-MIDRUN-DELETE-12"),
    ("EXCLUSIVE: ASK row check removed", C,
     "      if [ -z \"$stop\" ] && ! awk -F'\\t' -v n=\"$n\" -v p=\"$p\" 'NR > 1 && $1 == n && $3 == p { f = 1 } END { exit !f }' \"$LISTF\"; then\n"
     "        stop=\"ASK $n $p is not that row of the delete list\"\n      fi\n", "", 1, "CONNECT-BADASK-DELETE-13"),
    ("EXCLUSIVE: the deleter ignores the answer", D, '        return buf == b"GO\\n"\n', "        return True\n", 1, "PROBE-EXCLUSIVE-STOP"),
    ("EXCLUSIVE: the deleter never asks", D, "                elif not self.ask(row):\n", "                elif False:\n", 1, "ASK-EACH-ROOT"),
    ("mode gate removed", C, "case $MODE in dry|delete|fixup-dry|fixup) ;; *) die \"MODE '$MODE' is not dry, delete, fixup-dry or fixup\" ;; esac\n", "", 1,
     "EXCLUSIVE-LOCK"),
    # --- post-listing roots (ruling 2) ------------------------------------------------------------------------------------------
    ("local gate dropped from the connect", C, 'gate_out=$(/usr/bin/python3 -I -B "$HERE/local_gate.py" --repo "$REPO" 2>&1); grc=$?',
     'gate_out="LOCAL GATE OK: skipped"; grc=0', 1, "CONNECT-GATEHIT-DELETE-14"),
    ("local gate pattern loses --reference", LG, "--shared|--reference|--local|", "--shared|--local|", 1, "LOCAL-GATE-PROBE-HIT"),
    ("local gate by commit time only (no first-parent)", LG, '    for extra in ([], ["-m", "--first-parent"]):\n', "    for extra in ([],):\n", 1,
     "LOCAL-GATE-PROBE-MERGED"),
    ("local gate lets hits pass", LG, "    if hits:\n", "    if False:\n", 1, "LOCAL-GATE-PROBE-HIT"),
    # --- round 4 (DIR-RULING-PSCRATCH-DELETE-R4-1218): reviewed hits + the real-input gate ---------------------------------------
    ("allow file loses one reviewed row (re-pinned)", AG, None, None, 0, "LOCAL-GATE-REAL", "allow_drop"),
    ("local gate allow ignores the blob", LG, '        if (path, num, blobs[path], hashlib.sha256(text.encode("utf-8")).hexdigest()) in allow:\n',
     '        if any(k[0] == path and k[1] == num and k[3] == hashlib.sha256(text.encode("utf-8")).hexdigest() for k in allow):\n', 1,
     "LOCAL-GATE-PROBE-ALLOW-STALE"),
    ("local gate allow ignores the line number", LG, '        if (path, num, blobs[path], hashlib.sha256(text.encode("utf-8")).hexdigest()) in allow:\n',
     '        if any(k[0] == path and k[2] == blobs[path] and k[3] == hashlib.sha256(text.encode("utf-8")).hexdigest() for k in allow):\n', 1,
     "LOCAL-GATE-PROBE-ALLOW-LINE"),
    ("local gate skips the allow sha check", LG, "    if hashlib.sha256(raw).hexdigest() != ALLOW_SHA:\n", "    if False:\n", 1,
     "LOCAL-GATE-PROBE-ALLOW-SHA"),
    ("top-level dirs not scanned", D, "        for R in sorted(roots) + top:\n", "        for R in sorted(roots):\n", 1, "PROBE-DRY-VERDICTS"),
    ("borrow naming takes a lookalike prefix", D, "                    if d != R and is_under(t, d):\n",
     "                    if d != R and t.startswith(d):\n", 1, "PROBE-DRY-VERDICTS"),
    ("borrow naming exact path only (an objects/ target misses its root)", D, "                    if d != R and is_under(t, d):\n",
     "                    if d != R and t == d:\n", 1, "PROBE-DRY-VERDICTS"),
    ("receipt row duplicated (a false DRY-OK first, the true verdict after)", D, "                    v, why = self.process(row)\n",
     '                    self.record(row, "DRY-OK", "planted")\n                    v, why = self.process(row)\n', 1, "PROBE-DRY-VERDICTS"),
    ("is_under takes a lookalike prefix", D, '    return p == q or p.startswith(q + "/")\n', "    return p.startswith(q)\n", 1, "PROBE-DRY-VERDICTS"),
    # --- borrowed-by ---------------------------------------------------------------------------------------------------------
    ("surviving borrower ignored", D, "surv = [(R, k) for R, k in alive if R not in dset or R in kept]", "surv = []", 1, "BORROWED-BY"),
    ("unknown borrowers ignored", D, "        if unknown:\n", "        if False:\n", 1, "BORROWED-BY"),
    ("kept roots counted as gone", D, '(gone if v in ("DELETED", "DRY-OK", "FIXUP-DRY-OK") else kept).add(d)', "gone.add(d)", 1, "BORROWED-BY"),
    ("http-alternates not read", D, '("objects/info/alternates", "objects/info/http-alternates")', '("objects/info/alternates",)', 1, "BORROW-READS"),
    ("gitdir borrows not recorded", D, '            out.append(("gitdir", g))\n', "", 1, "BORROW-READS"),
    ("borrow reads protected paths", D, "        if self.protected_or_under(path):\n            raise Unknown",
     "        if False:\n            raise Unknown", 1, "BORROW-READS"),
    # --- re-check ---------------------------------------------------------------------------------------------------------------
    ("HEAD check removed", D, 'if rc != 0 or head != row["head"]:', "if rc != 0:", 1, "RECHECK"),
    ("status counts check removed", D, "        if got != want:\n", "        if False:\n", 1, "RECHECK"),
    ("newest mtime check removed", D, '        if utc(nm) != row["newest_mtime"]:\n', "        if False:\n", 1, "RECHECK"),
    ("root mtime check weakened to <", D, 'if utc(s0.st_mtime_ns) != row["root_mtime"]:', 'if utc(s0.st_mtime_ns) < row["root_mtime"]:', 1, "RECHECK"),
    ("re-check skipped before rm", D, "            why = self.recheck(row)\n", "            why = None\n", 1, "RECHECK-BEFORE-RM"),
    ("a git checkout added", D, '        rc, out = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])\n',
     '        self.git(root, ["checkout", "."])\n        rc, out = self.git(root, ["rev-parse", "--verify", "-q", "HEAD"])\n', 1, "GIT-CALLS"),
    ("git env inherits os.environ", D, "p = subprocess.run(argv, env=self.env,", "p = subprocess.run(argv, env=dict(os.environ, **self.env),", 1, "NO-ENVIRON"),
    # --- deadline ---------------------------------------------------------------------------------------------------------------
    ("run-loop deadline check removed", D, '                if self.left() <= 0:\n                    self.record(row, "NOT-STARTED"',
     '                if False:\n                    self.record(row, "NOT-STARTED"', 1, "BORROWED-BY"),
    ("walk ignores the deadline", D, "            if self.left() <= 0:\n                return None\n", "", 1, "SCANDIR-INSIDE"),
    ("cap widened to 9999", D, "if not 60 <= a.cap_s <= 4200:", "if not 60 <= a.cap_s <= 9999:", 1, "MAIN-ORDER"),
    ("connect passes cap 9999", C, '--cap-s 4200 --mode "$MODE"', '--cap-s 9999 --mode "$MODE"', 1, "DELETER-ARGS"),
    ("local wall 9000", C, "  HOMED=$HOME; WALL=5100", "  HOMED=$HOME; WALL=9000", 1, "WALL-FITS-CAP"),
    # --- pins -------------------------------------------------------------------------------------------------------------------
    ("list sha unpinned (any list accepted)", D, "    if not (got == a.list_sha == want_list):\n", "    if not got:\n", 1, "MAIN-ORDER"),
    ("a list row edited, not re-pinned", L, None, None, 0, "PINS", "edit_list"),
    ("deleter changed, not re-pinned", D, "PROT_LINES = 36\n", "PROT_LINES = 36\nX = 1\n", 1, "PINS", "norepin"),
    ("hold row added, list not rebuilt", HO, None, None, 0, "LIST-MATCHES-FINAL", "add_hold"),
    # round 3: allow-pinned.tsv is header-only, so 'allow basis changed' has no anchor; add_allow (below) replaces it
    # --- paths: lookalike prefix, outside ROOT, CFS words ----------------------------------------------------------------------
    ("ROOT lookalike", D, 'ROOT = "/pscratch/sd/j/josephrb"\n', 'ROOT = "/pscratch/sd/j/josephrbX"\n', 1, "PATHS-deleter.py"),
    ("clean_path accepts paths outside ROOT", D, 'comps = p[len(ROOT) + 1:].split("/") if p.startswith(ROOT + "/") else []',
     'comps = p[len(ROOT) + 1:].split("/")', 1, "CLEAN-PATH"),
    ("cfs path in a deleter comment", D, "PROT_LINES = 36\n", "PROT_LINES = 36\n# inputs sit in /global/cfs/cdirs/m3246\n", 1, "PATHS-deleter.py"),
    ("bare dvs_ro word in the builder", B, '    print("BUILD REFUSED: %s" % msg)\n', '    print("BUILD REFUSED (dvs_ro): %s" % msg)\n', 1, "NO-CFS-build_delete_list.py"),
    ("connect HOME lookalike", C, '[ "$HOME" = /global/homes/j/josephrb ] ||', '[ "$HOME" = /global/homes/j/josephrbX ] ||', 1, "PATHS-connect"),
    # --- links ------------------------------------------------------------------------------------------------------------------
    ("chain ignores symlinks", D, '            if stat.S_ISLNK(s.st_mode):\n                return "symlink at %s" % p\n',
     '            if False:\n                return "symlink at %s" % p\n', 1, "CHAIN"),
    ("last lstat: link check removed", D, "if stat.S_ISLNK(s.st_mode) or not stat.S_ISDIR(s.st_mode) or s.st_uid != os.getuid():",
     "if s.st_uid != os.getuid():", 1, "RM-GUARDS"),
    ("os.open follows links", D, "os.O_RDONLY | os.O_NOFOLLOW | NOATIME", "os.O_RDONLY | NOATIME", 2, "OS-OPEN-NOATIME"),
    ("O_NOATIME dropped", D, "os.O_RDONLY | os.O_NOFOLLOW | NOATIME", "os.O_RDONLY | os.O_NOFOLLOW", 2, "OS-OPEN-NOATIME"),
    ("realpath(ROOT) check dropped", D, '    if real != ROOT_REAL:\n        raise Refusal("realpath of', '    if False:\n        raise Refusal("realpath of', 1, "REALPATH-TOP"),
    ("run dir own-link check dropped", D, '    if stat.S_ISLNK(s.st_mode):\n        raise Refusal("%s %s is a symlink" % (what, path))\n', "", 1, "OWN-DIR"),
    # --- protected ----------------------------------------------------------------------------------------------------------------
    ("protected-overlap refusal removed", D, '        if any(is_under(p, q) or is_under(q, p) for q in protected):\n            raise Refusal("delete root',
     '        if False:\n            raise Refusal("delete root', 1, "MAIN-ORDER"),
    ("inside() loses the protected check", D, "        if not is_under(p, root) or self.protected_or_under(p):\n", "        if not is_under(p, root):\n", 1, "INSIDE"),
    # --- removal ------------------------------------------------------------------------------------------------------------------
    ("rm of the parent dir", D, '[RM, "-rf", "--", root]', '[RM, "-rf", "--", os.path.dirname(root)]', 1, "RM-ONE-SITE"),
    ("dry mode deletes", D, '        if self.mode not in ("delete", "fixup"):\n            return "DRY-OK"', '        if False:\n            return "DRY-OK"', 1, "RM-GUARDS"),
    ("os.remove added", D, "        self.rm_calls += 1\n", "        os.remove(root + \"/.git/index\")\n        self.rm_calls += 1\n", 1, "NO-WRITE-DELETE-APIS"),
    ("not-gone check removed", D, "        if os.path.lexists(root):\n", "        if False:\n", 1, "RM-GUARDS"),
    # --- connect remote gates ------------------------------------------------------------------------------------------------------
    ("squeue without --all", C, 'q=$(squeue --all -h -u josephrb', 'q=$(squeue -h -u josephrb', 1, "SQUEUE-ALL"),
    ("sacct unended gate removed", C, '[ -z "$s" ] || { echo "REMOTE REFUSED: sacct shows an unended job of ours"; exit 5; }\n', "", 1, "REMOTE-ORDER"),
    ("remote sha re-check removed", C, '[ "$sums" = "$WANT_SUMS" ] || { echo "REMOTE REFUSED: shipped sha256 mismatch"; exit 6; }\n', "", 1, "REMOTE-ORDER"),
    ("second ssh host", C, "pid=$!\n(", "/usr/bin/ssh -o BatchMode=yes dtn01.nersc.gov true\npid=$!\n(", 1, "ONE-SSH"),
    ("cert read added", C, 'mkdir "$OUTDIR" || die', 'ssh-keygen -L -f "$HOME/.ssh/nersc-cert.pub" > /dev/null\nmkdir "$OUTDIR" || die', 1, "NO-CERT"),
    # --- builder --------------------------------------------------------------------------------------------------------------------
    ("builder: evidence-tag clause dropped", B, '    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:\n',
     '    for name, tip in [("origin/main", "refs/remotes/origin/main")]:\n', 1, "BUILD-DURABLE"),
    ("builder: durability ignored", B, "    delete = [p for p in safe if p not in hold and dur[p] is not None]\n",
     "    delete = [p for p in safe if p not in hold]\n", 1, "BUILD-DURABLE"),
    ("builder: pinned refusal removed", B, "    if bad:\n", "    if False:\n", 1, "BUILD-PROBE-PINNED"),
    ("builder: stale allow accepted", B, "    if stale:\n", "    if False:\n", 1, "BUILD-PINNED"),
    ("builder: recent-mention check finds nothing", B, '                        hits.append((p, "%s:%s" % (f, n)))\n',
     "                        pass\n", 1, "BUILD-PROBE-MENTION"),
    ("builder: recent-mention refusal removed", B, "    if mbad:\n", "    if False:\n", 1, "BUILD-PROBE-MENTION"),
    ("allow row added for a listed root, list not rebuilt", AL, None, None, 0, "LIST-MATCHES-FINAL", "add_allow"),
    ("allow row added for a listed root (round 3 allows none)", AL, None, None, 0, "BUILD-MENTIONS-REAL", "add_allow"),
    # REPO-MAIN-LIVE (director 2026-12-18): the package is unchanged; the --repo given to the fence is a local copy of CLONE
    # (git clone --no-checkout: hardlinked objects, its own refs) with origin = CLONE's origin url and refs/remotes/origin/main
    # set one commit behind CLONE's origin/main (its first parent), so it no longer equals ls-remote main
    ("--repo origin/main one commit behind the live main", D, None, None, 0, "REPO-MAIN-LIVE", "repo_behind"),
    ("builder: pin regex without the lookalike guard", B, 'r"(?:/[A-Za-z0-9._@+-]+)*(?![A-Za-z0-9._@+-])"', 'r"(?:/[A-Za-z0-9._@+-]+)*"', 1, "BUILD-PROBE-SET"),
    # --- finalize (dry-run package) ----------------------------------------------------------------------------------------------
    ("finalize: reverse pass not called", FZ, "    moved = reverse_pass(out)\n", "    moved = []\n", 1, "FIN-REVERSE-STATIC"),
    ("finalize: reverse pass moves nothing", FZ, "            if kept:\n                step.append((d, kept))\n", "            pass\n", 1, "FIN-REVERSE-INJECT"),
    ("finalize: reverse pass moves every SAFE root", FZ, "            if kept:\n", "            if True:\n", 1, "FIN-REVERSE-REAL"),
    ("finalize: durable rule removed", FZ, '                    if f["head_durable"] is None:\n', "                    if False:\n", 1, "FIN-REVERSE-STATIC"),
    ("finalize: evidence-tag clause dropped", FZ, '    for name, tip in [("origin/main", "refs/remotes/origin/main")] + tags:\n',
     '    for name, tip in [("origin/main", "refs/remotes/origin/main")]:\n', 1, "FIN-REVERSE-STATIC"),
    # --- FIX-UP (2026-12-12): STOP-ON-FIRST, identity, cutoff, unlock, fixup-dry, inputs, connect exit 8 / showquota ---------------
    ("continue-on-error mutant: stop_on never stops", D,
     '        if v == "INCOMPLETE" or (self.mode in FIX_MODES and v not in ("DELETED", "FIXUP-DRY-OK")):\n', "        if False:\n", 1,
     "FIXPROBE-STOP-FIRST-DELETE"),
    ("continue-on-error mutant: no stop_on after a processed root", D, "                    self.stop_on(row, v)\n", "", 1,
     "FIXPROBE-STOP-FIRST-DELETE"),
    ("STOP-ON-FIRST skipped in delete mode (an INCOMPLETE root goes on)", D, '        if v == "INCOMPLETE" or (',
     '        if (v == "INCOMPLETE" and self.rm_calls > 99) or (', 1, "FIXPROBE-STOP-FIRST-DELETE"),
    ("fix-up modes stop only on INCOMPLETE", D, '(self.mode in FIX_MODES and v not in ("DELETED", "FIXUP-DRY-OK"))', "False", 1,
     "FIXPROBE-IDENTITY-EXTRA"),
    ("identity check removed", D, "    if extra:\n", "    if False:\n", 1, "FIXPROBE-IDENTITY-EXTRA"),
    ("identity accepts any file in a tracked dir", D, "(isdir and rel in dirs)", "(os.path.dirname(rel) in dirs)", 1, "FIXPROBE-IDENTITY-EXTRA"),
    ("identity checks dirs only (any file passes)", D, " or rel in files or ", " or not isdir or ", 1, "FIXPROBE-IDENTITY-EXTRA"),
    ("cutoff check removed", D, "    if newer:\n", "    if False:\n", 1, "FIXPROBE-NEWER"),
    ("fix-up walk follows links", D, "onerror=errs.append, followlinks=False)", "onerror=errs.append, followlinks=True)", 1, "FIXUP-SCAN"),
    ("fix-up walk errors ignored", D, "    if errs:\n", "    if False:\n", 1, "FIXUP-SCAN"),
    ("unlock follows links", D, "os.O_RDONLY | os.O_NOFOLLOW | os.O_DIRECTORY | NOATIME", "os.O_RDONLY | os.O_DIRECTORY | NOATIME", 1, "UNLOCK"),
    ("unlock drops the dev/inode check", D, " or (s.st_dev, s.st_ino) != (dev, ino)", "", 1, "UNLOCK"),
    ("unlock drops the realpath-inside check", D, "        if not is_under(os.path.realpath(self.inside(root, p)), rr):\n",
     "        if False:\n", 1, "UNLOCK"),
    ("unlock grants 0777", D, "os.fchmod(fd, stat.S_IMODE(s.st_mode) | stat.S_IWUSR)", "os.fchmod(fd, 0o777)", 1, "FIXPROBE-FIXUP"),
    ("unlock by path (os.chmod follows links)", D, "os.fchmod(fd, stat.S_IMODE(s.st_mode) | stat.S_IWUSR)",
     "os.chmod(p, stat.S_IMODE(s.st_mode) | stat.S_IWUSR)", 1, "NO-WRITE-DELETE-APIS"),
    ("fixup-dry goes on to unlock and rm", D, '        if self.mode == "fixup-dry":\n            return "FIXUP-DRY-OK", note\n', "", 1, "FIXPROBE-DRY"),
    ("fix-up list unpinned", D, "    want_list = FIX_SHA if a.mode in FIX_MODES else LIST_SHA\n", "    want_list = got if a.mode in FIX_MODES else LIST_SHA\n", 1,
     "MAIN-ORDER"),
    ("tracked list unpinned", D, "    if not (tgot == a.tracked_sha == TRACKED_SHA):\n", "    if not tgot:\n", 1, "MAIN-ORDER"),
    ("delete-mode non-writable count dropped", D, "                            self.nonw[root] += 1\n", "                            pass\n", 1,
     "FIXPROBE-STOP-FIRST-DELETE"),
    ("FIXUP-DRY-OK counted as kept (dry and real disagree on borrowers)", D, '(gone if v in ("DELETED", "DRY-OK", "FIXUP-DRY-OK") else kept).add(d)',
     '(gone if v in ("DELETED", "DRY-OK") else kept).add(d)', 1, "STOP-ON-FIRST"),
    ("allowlist widened beyond the prober's", D, '".tox", ".nox")', '".tox", ".nox", "data")', 1, "ALLOWLIST-AS-PROBER"),
    ("connect: exit 8 dropped (a STOP-ON-FIRST run reads as OK)", C, "release the window and report\"; exit 8\n", "release the window and report\"\n", 1,
     "CONNECT-FIRST-DELETE-17"),
    ("connect: REFUSED rows not counted (an all-REFUSED pre-pass run reads as OK)", C, '$3 == "INCOMPLETE" || $3 == "REFUSED" || ',
     '$3 == "INCOMPLETE" || ', 1, "CONNECT-ALLREFUSED-DELETE-19"),
    ("connect: stop_kind first not read (a last-row stop reads as OK)", C,
     " || /usr/bin/grep -q '\"stop_kind\": \"first\"' \"$OUTDIR/deleter.json\" 2>/dev/null", "", 1, "CONNECT-FIRSTJSON-FIXUP-18"),
    ("connect: fix-up modes ship the delete list", C, "LISTF=$HERE/fixup-list-16.tsv; LIST_PIN=$FIX_SHA", "LISTF=$HERE/delete-list.tsv; LIST_PIN=$LIST_SHA", 1,
     "CONNECT-OK-FIXUP-16"),
    ("connect: showquota after dropped", C, 'echo "== showquota after"\nshowquota < /dev/null 2>&1\necho "== showquota after rc $?"\n', "", 1,
     "CONNECT-OK-DRY-1"),
    ("connect: tracked pin not checked", C,
     "[ \"$(shasum -a 256 \"$HERE/fixup-tracked.tsv\" | cut -d' ' -f1)\" = \"$TRACKED_SHA\" ] || die \"the tracked list is not $TRACKED_SHA\"\n", "", 1,
     "CONNECT-PIN-CHECKS"),
    ("fix-up list: row 1's HEAD set to row 4's (a real HEAD with another path set), re-pinned", FL, None, None, 0, "FIXUP-TRACKED", "fix_head"),
    ("fix-up list: a row dropped, re-pinned", FL, None, None, 0, "FIXUP-INPUTS", "fix_drop"),
    ("tracked list: an extra path, re-pinned", TK, None, None, 0, "FIXUP-TRACKED", "trk_extra"),
    ("tracked list: an extra path, NOT re-pinned", TK, None, None, 0, "PINS", "trk_extra_norepin"),
    ("deleter cutoff moved later, re-pinned", D, 'FIX_CUTOFF = "2026-12-12T16:08:54Z"', 'FIX_CUTOFF = "2026-12-12T16:30:00Z"', 1, "FIXUP-CUTOFF"),
    # --- benign CONTROLS (a tripped control FAILS the run) ------------------------------------------------------------------------
    ("CONTROL: deleter utc() local renamed secs -> ts", D,
     '    secs = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(secs))\n',
     '    ts = time.time() if ns is None else ns / 1e9\n    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))\n', 1, None, "control"),
    ("CONTROL: connect no-op line", C, "export LC_ALL=C\n", "export LC_ALL=C\n: benign\n", 1, None, "control"),
    ("CONTROL: fix-up note reworded", D, "HEAD/status re-check impossible on a partial tree", "HEAD/status cannot be re-checked on a partial tree", 1, None,
     "control"),
    ("CONTROL: tracked list re-derived byte-identical (re-pinned to the same sha)", TK, None, None, 0, None, "control_trk_same"),
    ("CONTROL: --repo is the same local copy with origin/main = the live main", D, None, None, 0, None, "control_repo_same"),
    ("CONTROL: allow file rewritten byte-identical (ALLOW_SHA re-pinned to the same sha)", AG, None, None, 0, None, "control_allow_same"),
]


def path_of(root, rel):
    return os.path.normpath(os.path.join(root, "delete-package", rel))


def apply(tree, rel, old, new, n, flag):
    f = path_of(tree, rel)
    t = open(f).read()
    if flag == "edit_list":
        lines = t.splitlines(True)     # row 1's GiB field +0.01 (round 3 row 1 is not the 12-12 row: no fixed anchor)
        f1 = lines[1].split("\t")
        assert lines[0].split("\t")[11] == "GiB", "delete list column 12 is not GiB"
        g1 = "%.2f" % (float(f1[11]) + 0.01)
        assert g1 != f1[11]
        f1[11] = g1; lines[1] = "\t".join(f1)
        open(f, "w").write("".join(lines))
    elif flag == "add_hold":
        p1 = open(path_of(tree, L)).read().splitlines()[1].split("\t")[2]     # a listed root (round 3 holds none)
        open(f, "a").write("%s\tNEEDS-OWNER\tplanted objection\tplant\n" % p1)
    elif flag == "add_allow":
        p1 = open(path_of(tree, L)).read().splitlines()[1].split("\t")[2]
        open(f, "a").write("%s\ttext only\tplanted allow\n" % p1)
    elif flag == "fix_head":       # row 1's HEAD -> row 4's HEAD: a real HEAD whose ls-tree path set differs from row 1's
        lines = t.splitlines(True)     # (rows 1-3 share one path set, 1757 paths; row 4 has 1737), so FIXUP-TRACKED sees it
        f1, f4 = lines[1].split("\t"), lines[4].split("\t")
        assert f1[3] == FIX_ROW1_HEAD and f4[3] == FIX_ROW4_HEAD, "fix-up rows 1/4 are not the expected HEADs"
        f1[3] = f4[3]; lines[1] = "\t".join(f1)
        open(f, "w").write("".join(lines))
    elif flag == "fix_drop":
        lines = t.splitlines(True)
        open(f, "w").write("".join(lines[:-1]))
    elif flag in ("trk_extra", "trk_extra_norepin"):
        open(f, "w").write(t + "1\tplanted-extra.py\n")
    elif flag in ("repo_behind", "control_repo_same"):
        pass                       # no package change: the fence gets a stale --repo (behind_repo)
    elif flag == "control_trk_same":
        open(f, "w").write(t)
    elif flag == "allow_drop":
        lines = t.splitlines(True)
        assert len(lines) == 12, "allow file has %d lines, want header + 11" % len(lines)
        open(f, "w").write("".join(lines[:-1]))
    elif flag == "control_allow_same":
        open(f, "w").write(t)
    else:
        assert t.count(old) == n, "anchor count %d != %d" % (t.count(old), n)
        open(f, "w").write(t.replace(old, new))
    if flag in ("norepin", "trk_extra_norepin"):
        return
    lf = path_of(tree, LG)          # round 4: re-pin ALLOW_SHA in the gate first (no-op when the allow file is unchanged)
    lt = open(lf).read()
    ah = hashlib.sha256(open(path_of(tree, AG), "rb").read()).hexdigest()
    lt2 = re.sub(r'^ALLOW_SHA = "[0-9a-f]{64}"$', 'ALLOW_SHA = "%s"' % ah, lt, flags=re.M)
    if lt2 != lt:
        open(lf, "w").write(lt2)
    df = path_of(tree, D)
    dt = open(df).read()
    for k, rel_ in (("FIX_SHA", FL), ("TRACKED_SHA", TK)):   # re-pin the fix-up inputs in the deleter (no-op when unchanged)
        h = hashlib.sha256(open(path_of(tree, rel_), "rb").read()).hexdigest()
        dt = re.sub(r'^%s = "[0-9a-f]{64}"$' % k, '%s = "%s"' % (k, h), dt, flags=re.M)
    if flag == "fix_drop":
        dt = dt.replace("N_FIX = 16\n", "N_FIX = 15\n")
    open(df, "w").write(dt)
    cf = path_of(tree, C)
    ct = open(cf).read()
    for k, rel_ in (("DELETER_SHA", D), ("GATE_SHA", LG), ("FIX_SHA", FL), ("TRACKED_SHA", TK)):
        h = hashlib.sha256(open(path_of(tree, rel_), "rb").read()).hexdigest()
        ct = re.sub(r"^%s=[0-9a-f]{64}$" % k, "%s=%s" % (k, h), ct, flags=re.M)
    open(cf, "w").write(ct)


def copy_tree(dst):
    for f in PKG_FILES:
        p = os.path.join(dst, "delete-package", f); os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(os.path.join(HERE, f), p)
    for f in TREE_FILES:
        p = os.path.join(dst, f); os.makedirs(os.path.dirname(p), exist_ok=True)
        shutil.copy2(os.path.join(TREE, f), p)


def anchors_only():
    bad = 0
    for p in PL:
        name, rel, old, new, n = p[:5]
        if old is None:
            continue
        c = open(path_of(TREE, rel)).read().count(old)
        if c != n:
            print("WRONG %s: anchor count %d, want %d" % (name, c, n)); bad += 1
    nctl = sum(1 for p in PL if len(p) > 6 and p[6].startswith("control"))
    print("plants %d (%d real, %d controls), anchors checked: %d, wrong: %d" % (
        len(PL), len(PL) - nctl, nctl, sum(1 for p in PL if p[2] is not None), bad))
    return 1 if bad else 0


def behind_repo(td, repo, same=False):
    """A local copy of repo whose refs/remotes/origin/main is one commit behind repo's (asserted: != repo's), or (same=True,
    the control) equal to repo's."""
    G = ["/usr/bin/git"]
    dst = os.path.join(td, "repo-behind")
    subprocess.run(G + ["clone", "-q", "--no-checkout", repo, dst], check=True, timeout=600)
    url = subprocess.run(G + ["-C", repo, "remote", "get-url", "origin"], check=True, stdout=subprocess.PIPE,
                         universal_newlines=True).stdout.strip()
    subprocess.run(G + ["-C", dst, "remote", "set-url", "origin", url], check=True)
    cur = subprocess.run(G + ["-C", repo, "rev-parse", "--verify", "refs/remotes/origin/main"], check=True, stdout=subprocess.PIPE,
                         universal_newlines=True).stdout.strip()
    prev = subprocess.run(G + ["-C", repo, "rev-parse", "--verify", "refs/remotes/origin/main^1"], check=True, stdout=subprocess.PIPE,
                          universal_newlines=True).stdout.strip()
    want = cur if same else prev
    subprocess.run(G + ["-C", dst, "update-ref", "refs/remotes/origin/main", want], check=True)
    got = subprocess.run(G + ["-C", dst, "rev-parse", "--verify", "refs/remotes/origin/main"], check=True, stdout=subprocess.PIPE,
                         universal_newlines=True).stdout.strip()
    assert got == want and prev != cur and len(want) == 40, "copy: origin/main %s, want %s, clone %s" % (got, want, cur)
    return dst


def repo_for(td, repo, flag):
    if flag == "repo_behind":
        return behind_repo(td, repo)
    if flag == "control_repo_same":
        return behind_repo(td, repo, same=True)
    return repo


def live_main(repo):
    """ls-remote origin refs/heads/main of CLONE's origin ('' on any failure)."""
    r = subprocess.run(["/usr/bin/git", "-C", repo, "ls-remote", "origin", "refs/heads/main"], stdout=subprocess.PIPE,
                       stderr=subprocess.PIPE, universal_newlines=True, timeout=60)
    s = r.stdout.split("\t")[0].strip() if r.returncode == 0 and r.stdout.count("\n") == 1 else ""
    return s if re.fullmatch(r"[0-9a-f]{40}", s) else ""


def run_one(name, repo, out):
    sel = [p for p in PL if p[0] == name]
    if len(sel) != 1:
        print("no single plant named %r" % name)
        return 1
    name, rel, old, new, n, want = sel[0][:6]
    flag = sel[0][6] if len(sel[0]) > 6 else ""
    td = tempfile.mkdtemp(prefix="pdlone.")
    try:
        copy_tree(td)
        apply(td, rel, old, new, n, flag)
        pk = os.path.join(td, "delete-package")
        rp = repo_for(td, repo, flag)
        r = subprocess.run(["/usr/bin/nice", "-n", "19", FENCE_PY, "-I", "-B", os.path.join(pk, "fence_pscratch_delete.py"),
                            "--pkg", pk, "--repo", rp, "--out", os.path.join(td, "out.txt"), "--trial", "--plant"], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, universal_newlines=True, timeout=900)
    finally:
        shutil.rmtree(td, ignore_errors=True)
    lines = r.stdout.splitlines()
    open(out, "x").write(r.stdout + ("\nSTDERR:\n" + r.stderr if r.stderr else ""))
    gates = [l for l in lines if l.startswith("GATE ")]
    if flag.startswith("control"):
        ok = r.returncode == 0 and lines[-1:] == ["RESULT: TRIAL CLEAR"]
    else:
        ok = r.returncode == 1 and lines[-1:][0].startswith("RESULT: STOP") and any(l.startswith("GATE " + want + ":") for l in gates)
    for l in gates:
        print(l[:220])
    print(lines[-1] if lines else "(no output)")
    if flag.startswith("control"):
        print(("CLEAR   " if ok else "TRIPPED!") + " %s (control)" % name)
    else:
        print(("TRIPPED " if ok else "MISSED  ") + "%s -> %s" % (name, want))
    return 0 if ok else 1


def is_control(p):
    return len(p) > 6 and p[6].startswith("control")


def shard_plan(n):
    """shard k (1..n) -> PL indices: the real plants dealt round-robin (each exactly once), every control in every shard."""
    real = [i for i, p in enumerate(PL) if not is_control(p)]
    ctl = [i for i, p in enumerate(PL) if is_control(p)]
    return dict((k, [i for j, i in enumerate(real) if j % n == k - 1] + ctl) for k in range(1, n + 1)), real, ctl


def fence_on(td, repo, out_name):
    pk = os.path.join(td, "delete-package")
    return subprocess.run(["/usr/bin/nice", "-n", "19", FENCE_PY, "-I", "-B", os.path.join(pk, "fence_pscratch_delete.py"),
                           "--pkg", pk, "--repo", repo, "--out", os.path.join(td, out_name), "--trial", "--plant"], stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, universal_newlines=True, timeout=1800)


def utcnow():
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def run_all(repo, shard=None):
    """Every plant (or one shard's), then a baseline. Machine lines: PLANT/CONTROL rows, BASELINE, and a closing SHARD line."""
    k, n = shard if shard else (1, 1)
    plan, real, ctl = shard_plan(n)
    sel = plan[k]
    m0 = live_main(repo)     # main must not move during the run (every fence call checks REPO-MAIN-LIVE): recorded at start and end
    print("SHARD %d/%d start %s plants %d (real %d of %d, controls %d) live main %s" % (k, n, utcnow(), len(sel), len(sel) - len(ctl), len(real),
                                                                                      len(ctl), m0 or "-"), flush=True)
    fails = ctl_tripped = tripped = 0
    for i in sel:
        p = PL[i]
        name, rel, old, new, cnt, want = p[:6]
        flag = p[6] if len(p) > 6 else ""
        td = tempfile.mkdtemp(prefix="pdlplant.")
        try:
            copy_tree(td)
            apply(td, rel, old, new, cnt, flag)
            r = fence_on(td, repo_for(td, repo, flag), "out.txt")
            out = r.stdout.splitlines()
            if is_control(p):
                ok = r.returncode == 0 and bool(out) and out[-1] == "RESULT: TRIAL CLEAR"
                print("CONTROL\t%d\t%s\t%s" % (i, "CLEAR" if ok else "TRIPPED", name), flush=True)
                ctl_tripped += not ok
            else:
                ok = r.returncode == 1 and bool(out) and out[-1].startswith("RESULT: STOP") and any(l.startswith("GATE " + want + ":") for l in out)
                print("PLANT\t%d\t%s\t%s\t%s" % (i, "TRIPPED" if ok else "MISSED", want, name), flush=True)
                tripped += ok
            fails += not ok
        finally:
            shutil.rmtree(td, ignore_errors=True)
    bd = tempfile.mkdtemp(prefix="pdlbase.")
    try:
        copy_tree(bd)
        r = fence_on(bd, repo, "base.txt")
    finally:
        shutil.rmtree(bd, ignore_errors=True)
    base = r.returncode == 0 and r.stdout.splitlines()[-1:] == ["RESULT: TRIAL CLEAR"]
    print("BASELINE CLEAR" if base else "BASELINE NOT CLEAR", flush=True)
    m1 = live_main(repo)
    if not (m0 and m0 == m1):
        print("MAIN MOVED OR UNREADABLE DURING THE RUN: start %s end %s: run VOID" % (m0 or "-", m1 or "-"), flush=True)
        fails += 1
    print("PLANTS: ALL TRIPPED, CONTROLS CLEAR" if not fails and base else "PLANTS: %d FAILED (%d controls tripped)" % (fails, ctl_tripped))
    print("SHARD %d/%d end %s own-gate %d/%d controls-clear %d/%d baseline %s" % (k, n, utcnow(), tripped, len(sel) - len(ctl),
                                                                                  len(ctl) - ctl_tripped, len(ctl), "CLEAR" if base else "NOT-CLEAR"), flush=True)
    return 0 if not fails and base else 1


def plan_only(n):
    plan, real, ctl = shard_plan(n)
    seen = sorted(i for k in plan for i in plan[k] if i in real)
    for k in sorted(plan):
        print("SHARD %d/%d: %d real + %d controls: %s" % (k, n, len(plan[k]) - len(ctl), len(ctl), plan[k]))
    ok = seen == real and all(set(ctl) <= set(plan[k]) for k in plan)
    print("PLAN %s: %d real plants each exactly once across %d shards, %d controls in every shard" % ("OK" if ok else "BROKEN", len(real), n, len(ctl)))
    return 0 if ok else 1


if __name__ == "__main__":
    A = sys.argv[1:]
    USAGE = ("usage: plants_pscratch_delete.py [--run --repo CLONE [--shard K/N] | --one NAME --repo CLONE --out FILE | --plan N]"
             "   (no argument = anchors only)")
    if len(A) == 6 and A[0] == "--one" and A[2] == "--repo" and A[4] == "--out":
        sys.exit(run_one(A[1], os.path.abspath(A[3]), A[5]))
    if len(A) == 2 and A[0] == "--plan" and A[1].isdigit() and 1 <= int(A[1]) <= 16:
        sys.exit(plan_only(int(A[1])))
    if A[:2] == ["--run", "--repo"] and len(A) in (3, 5):
        shard = None
        if len(A) == 5:
            m = re.fullmatch(r"([1-9][0-9]?)/([1-9][0-9]?)", A[4]) if A[3] == "--shard" else None
            if not m or not 1 <= int(m.group(1)) <= int(m.group(2)) <= 16:
                print(USAGE); sys.exit(1)
            shard = (int(m.group(1)), int(m.group(2)))
        print("FULL PLANT RUN (--run): %d plants%s" % (len(PL), " shard %d/%d" % shard if shard else ""), flush=True)
        sys.exit(run_all(os.path.abspath(A[2]), shard))
    if A:
        print(USAGE); sys.exit(1)
    sys.exit(anchors_only())
