"""Mutation run for the stage0fetch package (cloned from tapestage-20261212's): every mutant must be killed by
test_tapestage.py.

    python3 -I -B mutants_tapestage.py [--only NAME_SUBSTRING ...] [--jobs N (1)]

Each mutant is applied to a COPY of the package, inside a temporary tree that mirrors the repo paths the tests and
the generator read (the package and its committed records). After the edit, make_tapestage.py regenerates the pins
in the copy, so the pin tests cannot kill a mutant: only a behavioural test can. A BASELINE (no edit) must pass first.
Only a failing suite KILLS: a mutant the generator refuses, or one whose suite does not end in 900 s, is BAD
(KNOWN_ISSUES 125, the director 2026-12-16). So is a suite that fails without unittest's own FAIL/ERROR report and
FAILED (failures=/errors=) summary, a harness crash (KNOWN_ISSUES 174, the director 2026-12-20).
Each mutation's old text must occur exactly once. Prints one line per mutant; exit 0 only if the baseline passes and
every mutant is killed. --only may repeat: a mutant runs when its name contains ANY of the given substrings (before
2026-12-14 a second --only silently replaced the first). The BASELINE also refuses when the direct run of
test_tapestage.py runs fewer tests than unittest's loader finds in it (a TestCase after the __main__ block).
It also refuses when the copy tree skips a test on the power predicate, or skips differently from the live
tree apart from COPY_ONLY_SKIPS (DIR-RULING-POWER-SKIP-20261214: a copy tree with no git checkout skipped
every launcher test on Linux, so connect mutants survived).
"""
import argparse
import concurrent.futures
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
sys.path.insert(0, str(HERE))
import make_tapestage as mk  # noqa: E402

SNAP = None          # main() freezes the package here first: an edit during the run cannot reach a mutant

S, L, J, C, F, G, R, X = ("stage_tape.py", "login_tapestage.sh", "sbatch_tapestage.sh", "connect_tapestage.sh",
                          "fetch_tapestage.sh", "make_tapestage.py", "recv_stage0.py", "send_stage0.sh")
MUTANTS = [
    ('S01 special members are allowed', S, 'if not (info.isfile() or info.isdir()):', 'if False:'),
    ('S05 the hsi rc is not checked', S, '    if rc != 0:\n', '    if False:\n'),
    ('S06 the end of the stream is not hashed', S, 'trailer_zero = reader.drain() and trailer_zero', 'trailer_zero = trailer_zero'),
    ('S07 a missing member passes', S, '    if missing:\n', '    if False:\n'),
    ('S08 a member twice passes', S, 'if info.name in seen:', 'if False:'),
    ('S12 staged files stay writable', S, '        os.chmod(final, 0o444)', '        os.chmod(final, 0o644)'),
    ('S13 group dirs stay writable', S, '            os.chmod(os.path.join(top, g), 0o555)', '            os.chmod(os.path.join(top, g), 0o755)'),
    ('S16 the run lock is not exclusive', S, '        os.mkdir(logdir, 0o755)', '        os.makedirs(logdir, 0o755, exist_ok=True)'),
    ("S18 the dest top is not the table's", S, 'if top != table["dest_top"]:', 'if False:'),
    ('S19 the table is not pinned', S, 'hashlib.sha256(raw).hexdigest() != digest', 'False'),
    ('S20 any path component passes', S, 'all(COMPONENT.fullmatch(c) and c not in (".", "..") for c in parts)', 'True'),
    ('S23 a dest outside its group passes', S, 'if dest.split("/")[0] != g or ', 'if '),
    ('S24 the re-read is not bound to the written inode', S, 'if os.fstat(f.fileno())[1:3] != s["ident"]:', 'if False:'),
    ('S25 promotion is not bound to the verified inode', S, 'if linked != tuple(rec["ident"]):', 'if False:'),
    ('S26 promoted names survive a STOP', S, '                    os.unlink(final)\n', '                    pass\n'),
    ('S33 the receipt is not published last', S, '        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)\n', '        write_ro(os.path.join(top, "RECEIPT.json"), \'{"verdict": "PASS"}\', created)\n        note = write_ro(os.path.join(top, "SHA256SUMS"), sums, created)\n'),
    ('S34 a published name is not recorded for the rollback', S, '        created.append((path, ident))\n', '        pass\n'),
    ('S27 a linked directory passes', S, 'if not stat.S_ISDIR(st_.st_mode):', 'if False:'),
    ('S28 .tape components pass', S, 'if ".tape" in str(path).split("/"):', 'if False:'),
    ('S29 any hpss path text passes', S, 'TAR_PATH = re.compile(r"(/[A-Za-z0-9_.+-]+)+\\.tar")', 'TAR_PATH = re.compile(r"/.+\\.tar")'),
    ('S31 a refused name may be replaced', S, '        os.link(path, new, follow_symlinks=False)\n    except', '        os.replace(path, new)\n        return\n    except'),
    ('L13 inherited Slurm variables survive', L, 'cleared="$cleared $v"; unset "$v"', 'cleared="$cleared $v"'),
    ('L14 any one quota row is read', L, 'row=$(echo "$q" | awk \'$1 == "/pscratch"\')', 'row=$(echo "$q" | head -n 1)'),
    ('L15 the hold is not read back', L, ' "Reason=JobHeldUser"; do', '; do'),
    ('L16 an array job passes', L, 'grep -qE "(^|[[:space:]])Array(JobId|TaskId)=" && stop', 'false && stop'),
    ('L17 a routed job is not cancelled', L, 'scancel -M "${BASH_REMATCH[2]}" "${BASH_REMATCH[1]}";', 'true;'),
    ('L18 the stager copy is not checked', L, '[[ $want =~ ^[0-9a-f]{64}$ ]] && [ "${got%% *}" = "$want" ] && echo "$want"', 'echo "$want"'),
    ('L19 stderr is not set', L, ' -e "$WK/logs/%x_%j.err"', ''),
    ("L20 the record's JobId is not read", L, 'for kv in "JobId=$id" "JobName=$J"', 'for kv in "JobName=$J"'),
    ('J08 any bound rows pass', J, '[ "$(cat "$WK/bound.sha256")" = "$want" ] || stop', 'true || stop'),
    ('J09 the stager copy is not checked', J, '[ "${s%% *}" = "$SSHA" ] || stop', 'true || stop'),
    ('L01 the quota need is not checked', L, '[ "$head" -ge "$NEED_KIB" ]', '[ "$head" -ge 0 ]'),
    ('L02 the file headroom is not checked', L, '[ "$fhead" -ge 1000 ]', 'true'),
    ('L03 an existing TOP is not refused first', L, '[ -e "$TOP" ] || [ -L "$TOP" ] && { echo "STOP $TOP exists"; exit 2; }', 'true'),
    ('L04 a queued enss0 job is not refused', L, 'index(n, "enss0_") == 1', 'index(n, "enss0_") == 99'),
    ("L05 the record's JobState is not read", L, ' "JobState=PENDING" "Reason', ' "Reason'),
    ("L06 the record's QOS is not read", L, ' "QOS=xfer" ', ' '),
    ('L07 the job is not xfer', L, '-A m3246 -q xfer ', '-A m3246 -q regular '),
    ('L85 the xfer job names no constraint', L, '-q xfer -C cron ', '-q xfer '),
    ('L08 the job is not held', L, 'sbatch --parsable --hold ', 'sbatch --parsable '),
    ('L09 a STOP cancels nothing', L, 'scancel "${JOBS[@]}"', 'true'),
    ('L10 the bound blobs are not checked', L, '(cd "$W" && sha256sum -c "$WK/bound.sha256") || stop "bound blobs differ"', 'true'),
    ('L11 a dirty wrapper passes', L, '[ -z "$st" ] && [ "$h" = "$M" ] || stop "the wrapper is not clean at M"', '[ "$h" = "$M" ] || stop "the wrapper is not clean at M"'),
    ('J01 a dirty wrapper passes', J, '[ "$h" = "$M" ] && [ -z "$st" ] || stop', '[ "$h" = "$M" ] || stop'),
    ('J02 the bound blobs are not checked', J, '(cd "$W" && sha256sum --strict -c --quiet "$WK/bound.sha256") || stop "bound blobs differ"', 'true'),
    ('J03 any TOP passes', J, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch-20261212 ] || stop', 'true || stop'),
    ('J05 links are not refused', J, '  [ ! -L "$f" ] || stop "$f is a link"', '  true'),
    ('J06 PYTHONPATH reaches the stager', J, '\nunset PYTHONPATH\n', '\n'),
    ('J07 the stager rc is dropped', J, 'exit $rc', 'exit 0'),
    ("J10 the script's own bytes are not checked", J, '[ "${s%% *}" = "$JSHA" ] || stop', 'true || stop'),
    ('J11 the job row is read from the bound file', J, '"$JSHA" "$HC/sbatch_tapestage.sh"', '"$(awk -v f="$HC/sbatch_tapestage.sh" \'$2 == f {print $1}\' "$WK/bound.sha256")" "$HC/sbatch_tapestage.sh"'),
    ('L21 SCANCEL_* survives', L, ' $(compgen -e SCANCEL_) $(compgen', ' $(compgen'),
    ('L22 the login umask is inherited', L, '\numask 077\n', '\n'),
    ('L23 squeue lists only pending and running', L, 'squeue --all --me -h -t all -o', 'squeue --all --me -h -o'),
    ('L24 an ended-or-not test is skipped', L, ' && s !~ /^(COMPLETED|', ' && 0 && s !~ /^(COMPLETED|'),
    ('L25 the used field may be anything', L, 'NF>=7 && $2 ~ /^[0-9]+[*]?$/ && ', 'NF>=7 && '),
    ('L26 the raw id is not kept', L, 'printf \'%s\\n\' "$id" > "$WK/job.jobid"', 'true'),
    ('L27 a failed scancel -M reads as success', L, '[ "$crc" = 0 ] || stop', 'true || stop'),
    ('L28 two records pass', L, 'wc -l | tr -d \' \')" = 1 ] || stop "scontrol show job', 'wc -l | tr -d \' \')" -ge 1 ] || stop "scontrol show job'),
    ('L29 the job digest is not passed', L, '"$TBL" "$SSHA" "$JSHA"); src=$?', '"$TBL" "$SSHA"); src=$?'),
    ('S35 the stager umask is inherited', S, '    os.umask(0o077)\n', ''),
    ('S36 a failed .tmp cleanup after publication raises', S, '        return f"kept {tmp}: {exc}"', '        raise'),
    ('S37 a final name whose lstat fails is not recorded', S, '            created.append((final, None))', '            pass'),
    ('S38 an unidentified final name is not removed', S, 'if ident is None or os.lstat(final)[1:3] == ident:', 'if os.lstat(final)[1:3] == ident:'),
    ('S39 a failing PASS print changes the exit', S, '    except (OSError, ValueError):\n        pass\n    return 0', '    except ValueError:\n        pass\n    return 0'),
    ("S40 tarfile's buffered trailer is not checked", S, 'trailer_zero = reader.zero_from(end)', 'trailer_zero = True'),
    ('S42 an empty trailer reads as a zero marker', S, 'trailer_zero = trailer_zero and trailer_bytes >= 1024', 'trailer_zero = trailer_zero'),
    ("S43 the STOP receipt's cleanup note is dropped", S, '([f"note: {stop_note}"] if stop_note else [])', '[]'),
    ('S45 the STOP reason is not printed', S, '+ [f"STOP: {exc}"]', '+ []'),
    ('S44 a failing STOP note print escapes', S, '            except (OSError, ValueError):\n                pass\n        return 2', '            except ValueError:\n                pass\n        return 2'),
    ('L36 no raw line names the job for the register', L, 'scontrol show job -o "$id" ||', 'true ||'),
    ('L34 a stray word after the stdio path passes', L, 'if (i == N || t[i + 1] ~ /^[A-Za-z][A-Za-z0-9_]*=/) ok++', 'if (1) ok++'),
    ('J12 the stager runs buffered', J, '"$PY" -I -B -u ', '"$PY" -I -B '),
    ("L30 the state is read from the name's field", L, '{s = $2; n = $0; sub(/^[ \\t]*[^ \\t]+[ \\t]+[^ \\t]+[ \\t]+/, "", n)}', '{s = $NF; n = $3}'),
    ('L31 a failed job.jobid write passes', L, '[ "$jrc" = 0 ] || stop', 'true || stop'),
    ('L32 StdOut/StdErr may be anywhere', L, 'exit !(ok == 1 && bad == 0) }', 'exit 0 }'),
    ('L33 a repeated key passes', L, '  one "${kv%%=*}" && printf', '  printf'),
    ('C01 the pins gate is off', C, '[ "${b%% *}" = "$want" ] || { echo "REFUSED: pins:', 'true || { echo "REFUSED: pins:'),
    ('C02 the tape scan is off', C, '[ "$rc" -eq 1 ] || { echo "REFUSED: blinding: $rel names', 'true || { echo "REFUSED: blinding: $rel names'),
    ('C03 the GO sha is not checked', C, '[ "${l%% *}" = "$GOSHA" ] ||', 'true ||'),
    ('C04 the window is not checked', C, '[ -f "$LOCK" ] && /usr/bin/grep -qx "token=$TOKEN" "$LOCK" ||', 'true ||'),
    ('C05 the cert margin is not checked', C, '[ "$left" -ge "$NEED" ] ||', 'true ||'),
    ('F01 the deploy is listed', F, '-path "$WK/deploy" -prune -o ! -type d', '! -type d'),
    ('F02 the receipt is not printed', F, '"$TOP"/RECEIPT.json "$TOP"/SHA256SUMS "$TOP"/logs-stage/*.err; do\n  [ -f "$f" ] && [ ! -L "$f" ] && show', '"$TOP"/SHA256SUMS "$TOP"/logs-stage/*.err; do\n  [ -f "$f" ] && [ ! -L "$f" ] && show'),
    ('G03 the quota factor is 1', G, 'QUOTA_FACTOR = 1.5', 'QUOTA_FACTOR = 1.0'),
    ('S02 the stream md5 is not checked', S, '(reader.n, stream["md5"] if src["md5"] is not None else None, stream["sha256"]) \\\n            != (src["bytes"], src["md5"], src["sha256"])', '(reader.n, stream["sha256"]) != (src["bytes"], src["sha256"])'),
    ('S03 the stream size is not checked', S, '(reader.n, stream["md5"] if src["md5"] is not None else None, stream["sha256"]) \\\n            != (src["bytes"], src["md5"], src["sha256"])', '(stream["md5"] if src["md5"] is not None else None, stream["sha256"]) != (src["md5"], src["sha256"])'),
    ('S04 the stream sha256 is not checked', S, '(reader.n, stream["md5"] if src["md5"] is not None else None, stream["sha256"]) \\\n            != (src["bytes"], src["md5"], src["sha256"])', '(reader.n, stream["md5"] if src["md5"] is not None else None) != (src["bytes"], src["md5"])'),
    ('S09 the member size is not checked', S, 'if not info.isfile() or (m["bytes"] is not None and info.size != m["bytes"]):', 'if not info.isfile():'),
    ('S10 the member pin is not checked', S, 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\\n                or (m["bytes"] is not None and s["bytes"] != m["bytes"]):', 'if False:'),
    ('S11 only the write-time hash is checked', S, 'if s["sha256"] != m["sha256"] or h.hexdigest() != m["sha256"] \\', 'if s["sha256"] != m["sha256"] \\'),
    ('S17 any groups subset passes', S, 'if sorted(groups) != sorted(run):', 'if not set(groups) <= set(run):'),
    ('S21 refused partials keep their name', S, '        for part in list(partials):\n            set_aside(', '        for part in list(partials):\n            pass  # set_aside('),
    ('S22 groups are promoted one by one', S, '                receipt["groups"][g] = {"source": stream, "members": staged}\n', '                receipt["groups"][g] = {"source": stream, "members": staged}\n                promote(top, staged, partials, created)\n'),
    ('S30 the stage0 sha256 may be absent', S, 'and md5_ok and HEX64.fullmatch(str(src.get("sha256")))):', 'and md5_ok):'),
    ('S41 a SHA256SUMS leftover is not listed', S, 'receipt["leftovers"] = ([note] if note else []) + errors', 'receipt["leftovers"] = [] + errors'),
    ('S46 a listed link member passes', S, '                    if m is not None:\n                        raise Refused(f"{group}: listed member', '                    if False:\n                        raise Refused(f"{group}: listed member'),
    ('S47 an unlisted link refuses', S, '                    links_skipped += 1', '                    raise Refused(f"{group}: link {info.name!r}")'),
    ('S48 skipped links are not counted', S, '                    links_skipped += 1', '                    pass'),
    ('S49 a pscratch copy may be named', S, 'if src.get("pscratch_copy") is not None:', 'if False:'),
    ('S50 an absent bytes key reads as null', S, '"bytes" not in m or ', ''),
    ('S51 an a3 path outside A3_DIR passes', S, 'm["member"].startswith(gdir)', 'True'),
    ('S52 the a3 size is not checked', S, ' or st_.st_size != m["bytes"]', ''),
    ('S53 an a3 file link is followed', S, 'fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)', 'fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY, dir_fd=cur)'),
    ('S54 the a3 pin is not checked', S, 'if pinned and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"]\n                           or n != (m["bytes"] if sized else limit)):', 'if False:'),
    ('S55 the a3 copy is not re-read', S, 'if pinned and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"]\n                           or n != (m["bytes"] if sized else limit)):', 'if pinned and (h.hexdigest() != m["sha256"]\n                           or n != (m["bytes"] if sized else limit)):'),
    ('S56 an a3 failure stops the run', S, '            unstaged.append({"member": m["member"]', '            raise\n            unstaged.append({"member": m["member"]'),
    ('S57 a refused a3 copy keeps its name', S, '                partials.remove(part)\n                set_aside(', '                partials.remove(part)\n                pass  # set_aside('),
    ('S58 unstaged files still read PASS', S, 'verdict="PARTIAL" if unstaged else "PASS"', 'verdict="PASS"'),
    ('S59 the a3 re-read is not bound to the inode', S, 'if os.fstat(f.fileno())[1:3] != ident:\n                    raise Refused(f"BAD', 'if False:\n                    raise Refused(f"BAD'),
    ('S60 a failed a3 set-aside is not listed', S, ' + errors   # errors: a3', '   # errors: a3'),
    ('S62 an a3 OS error stops the run', S, 'except (Refused, OSError) as exc:', 'except Refused as exc:'),
    ('S63 an a3 fifo blocks the open', S, 'fd = os.open(parts[-1], os.O_NONBLOCK | os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)', 'fd = os.open(parts[-1], os.O_RDONLY | os.O_NOFOLLOW, dir_fd=cur)'),
    ('S64 a linked directory below A3_ROOT is followed', S, 'nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=cur)', 'nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY, dir_fd=cur)'),
    ('S65 the no-link walk is bypassed (opened by path)', S, '    parts = path[len(A3_ROOT):].split("/")\n', '    return os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), "rb")\n'),
    ('S66 a link on the a3 path reads as unreadable', S, 'if exc.errno in (errno.ELOOP, errno.ENOTDIR):', 'if False:'),
    ('S67 where A3_DIR resolves is not recorded', S, ', "a3_dir_real": os.path.realpath(A3_DIR)}', '}'),
    ('S68 the a3 root is widened', S, 'A3_ROOT = "/pscratch/sd/j/josephrb/"', 'A3_ROOT = "/pscratch/"'),
    ('S70 the a3 root loses its trailing slash', S, 'A3_ROOT = "/pscratch/sd/j/josephrb/"', 'A3_ROOT = "/pscratch/sd/j/josephrb"'),
    ('S61 a refused a3 partial stays tracked', S, '            if part in partials:\n                partials.remove(part)\n', '            if part in partials:\n'),
    ('R01 the table is not pinned', R, 'hashlib.sha256(raw).hexdigest() != digest', 'False'),
    ('R02 a non-empty destination passes', R, 'if os.listdir(fd):', 'if False:'),
    ('R03 a writable destination passes', R, ' or st_.st_mode & 0o022', ''),
    ('R04 links are received', R, 'if not info.isfile():\n                raise Refused(f"{info.name!r} is a link', 'if False:\n                raise Refused(f"{info.name!r} is a link'),
    ('R05 unknown names are received', R, '            if name not in pins:\n', '            if False:\n'),
    ('R06 the hash is not checked', R, 'ok = h.hexdigest() == want and (nbytes is None or n == nbytes)', 'ok = True'),
    ('R07 received files stay writable', R, 'os.fchmod(fh.fileno(), 0o444)', 'os.fchmod(fh.fileno(), 0o644)'),
    ('R08 a missing s0 file passes', R, 'if strict_missing or bad:', 'if bad:'),
    ('R09 a file off its pin passes', R, 'if strict_missing or bad:', 'if strict_missing:'),
    ("R10 missing a3 files are not the stager's", R, '            if miss[g] != unstaged[g]:\n', '            if g != "a3" and miss[g] != unstaged[g]:\n'),
    ("R11 the stager's verdict is not compared", R, 'if r.get("verdict") != ("PARTIAL" if flat else "PASS"):', 'if False:'),
    ('R12 a dest twice passes the check', R, 'if name in got or any(b["dest"] == name for b in bad):', 'if False:'),
    ('R13 one directory for both groups', R, 'if len(groups) == 2 and os.path.samestat(os.fstat(fds[groups[0]]), os.fstat(fds[groups[1]])):', 'if False:'),
    ('R14 the receipt size is unbounded', R, ' or info.size > SMALL', ''),
    ('R15 a refused file keeps its name', R, '                        os.link(base + ".partial", base + ".REFUSED", src_dir_fd=dfd, dst_dir_fd=dfd,\n                                follow_symlinks=False)\n                        os.unlink(base + ".partial", dir_fd=dfd)\n', '                        pass\n'),
    ('R16 a stream without a receipt passes', R, '        if "RECEIPT.json" not in remote or "SHA256SUMS" not in remote:\n            raise Refused("no RECEIPT.json or no SHA256SUMS in the stream")\n', ''),
    ('R17 a destination path may hold a link', R, 'if not os.path.isabs(d) or os.path.realpath(d) != d:', 'if not os.path.isabs(d):'),
    ('R18 the destination parent may admit others', R, ' or stat.S_IMODE(pst.st_mode) != 0o700:', ' or False:'),
    ('R19 an incomplete file is not recorded', R, '                state["incomplete"] = final + ".partial"\n', ''),
    ('R20 a STOP drops the record of received files', R, 'receive(sys.stdin.buffer, pins, dests, fds, a.out, got, bad, remote, state, groups)', 'receive(sys.stdin.buffer, pins, dests, fds, a.out, dict(got), bad, remote, state, groups)'),
    ('R21 SHA256SUMS need not arrive', R, ' or "SHA256SUMS" not in remote', ''),
    ('R22 SHA256SUMS is not compared', R, '        check_sums(remote["SHA256SUMS"], got)\n', ''),
    ('R23 a repeated SHA256SUMS row passes', R, 'if not m or (m[2], m[1]) in rows:', 'if not m:'),
    ('R24 a work-file dest name passes', R, ' \\\n                    or d.endswith((".partial", ".REFUSED", ".verified"))', ''),
    ('R25 files are written under their final name', R, 'fd = os.open(base + ".partial", os.O_WRONLY', 'fd = os.open(base, os.O_WRONLY'),
    ('R26 each write reopens its destination by path', R, 'dfd = make_dirs(fds[g], os.path.dirname(rel))', 'dfd = make_dirs(os.open(dests[g], os.O_RDONLY | os.O_DIRECTORY), os.path.dirname(rel))'),
    ('X01 the receipt verdict is not checked', X, '[ "$verdict" = PASS ] || [ "$verdict" = PARTIAL ] ||', 'true ||'),
    # X02 RETIRED (read 8, 2026-12-16): the top-level verdict is now found by an awk depth scan whose value extraction
    # refuses any line the anchored match would reject, so a substring match is an equivalent mutant there.
    ('X03 a linked tree is sent', X, '[ -e "$TOP/$f" ] && [ ! -L "$TOP/$f" ]', '[ -e "$TOP/$f" ]'),
    ('X04 TAR_OPTIONS is kept', X, 'unset TAR_OPTIONS 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }\n', ''),
    ('X05 the verdict count is not checked', X, '[ "$rc" -eq 0 ] && [ "$nv" = 1 ] ||', 'true ||'),
    ('X06 the whole trees are sent', X, 'tar -cf - --format=pax --no-recursion RECEIPT.json SHA256SUMS "${files[@]}"', 'tar -cf - --format=pax RECEIPT.json SHA256SUMS s0 a3'),
    ('X07 the SHA256SUMS rows are not checked', X, '[ "$rc" -eq 1 ] || { echo "STOP SHA256SUMS has a malformed row', 'true || { echo "STOP SHA256SUMS has a malformed row'),
    ('X08 a linked subdirectory is sent', X, '[ "$(cd "${f%/*}" && pwd -P)" = "$PTOP/${f%/*}" ] ||', 'true ||'),
    ('X09 a linked file is sent', X, '[ -f "$f" ] && [ ! -L "$f" ] ||', '[ -f "$f" ] ||'),
    ('X10 an empty SHA256SUMS passes under any verdict', X, '  [ "$verdict" = PARTIAL ] ||', '  true ||'),
    ('X11 a failed unset of TAR_OPTIONS passes', X, ' 2>/dev/null || { echo "STOP TAR_OPTIONS cannot be unset (readonly)" >&2; exit 2; }', ' 2>/dev/null'),
    ('X12 a \\u escape in the receipt passes', X, '[ "$rc" -eq 1 ] || { echo "STOP the receipt holds a', 'true || { echo "STOP the receipt holds a'),
    ('X13 SHA256SUMS is read twice', X, 'list=$(printf \'%s\\n\' "$sums" | cut -c67-)', 'list=$(cut -c67- SHA256SUMS)'),
    ('C07 a non-empty destination passes', C, '[ -z "$lst" ] || { echo "REFUSED: $d is not empty"; exit 3; }', ':'),
    ('C08 the destination parent may admit others', C, '[ $(( 8#${BASH_REMATCH[2]} & 8#077 )) -eq 0 ] || { echo "REFUSED: ${d%/*} has group/other access', 'true || { echo "REFUSED: ${d%/*} has group/other access'),
    ('C16 a destination path may hold a link', C, '[ "$(cd "$c" && pwd -P)" = "$c" ] ||', 'true ||'),
    ('C17 an unlistable destination passes', C, 'lst=$(/bin/ls -A "$d") || { echo "REFUSED: cannot list $d"; exit 3; }', 'lst=$(/bin/ls -A "$d" 2>/dev/null)'),
    ('C18 the fetch cert gate ignores step t', C, '[ "$KIND" = fetch ] && NEED=$(( WALL + 1800 + 900 ))', ':'),
    ('C19 step t runs in the remote environment', C, 'TCMD="exec /usr/bin/env -i PATH=/usr/bin:/bin /usr/bin/timeout', 'TCMD="exec /usr/bin/timeout'),
    ('C20 no cert re-check before step s', C, '[ "$lft" -ge $(( WALL + 300 + 1800 + 300 )) ]; }; then', 'true; }; then'),
    ('C09 the fetch table is not checked', C, '[ "${t%% *}" = "${TSPEC##*:}" ] ||', 'true ||'),
    ('C10 the receiver snapshot is not pinned', C, 'snapcheck "$SR" "$SNAPDIR/recv.py" "$SR_SHA" || exit 3', 'cat "$SR" > "$SNAPDIR/recv.py"'),
    ('C11 the sender snapshot is not pinned', C, 'snapcheck "$SS" "$SNAPDIR/send.sh" "$SS_SHA" || exit 3', 'cat "$SS" > "$SNAPDIR/send.sh"'),
    ('C12 the receiver rc is ignored', C, '[ "${st[0]}" = 0 ] && [ "${st[1]}" = 0 ] ||', '[ "${st[0]}" = 0 ] ||'),
    ('C13 the send ssh rc is ignored', C, '[ "${st[0]}" = 0 ] && [ "${st[1]}" = 0 ] ||', '[ "${st[1]}" = 0 ] ||'),
    ('C14 a linked destination passes', C, '[ -d "$c" ] && [ ! -L "$c" ] ||', '[ -d "$c" ] ||'),
    ('C15 a group-writable destination passes', C, ' && [ $(( 8#${BASH_REMATCH[2]} & 8#022 )) -eq 0 ] || { echo "REFUSED: $c is not ours', ' || { echo "REFUSED: $c is not ours'),
    ('G07 j need not be 100+b', G, ' and int(m[2]) == 100 + int(m[1])', ''),
    ('G08 the recorded bytes are dropped', G, '"bytes": b.pop() if b else None', '"bytes": None'),
    ('G09 the a3 count is not checked', G, '    if len(members) != 103:', '    if False:'),
    ('G10 the s0 count is not checked', G, '    if len(members) != 53:', '    if False:'),
    ('G20 bkg_dump.npz is not selected', G, 'if path in (OFIN, BKG, DATA + "data_b-_j-.npz"):', 'if path in (OFIN, DATA + "data_b-_j-.npz"):'),
    ('G21 the htar sizes are not joined by path', G, '        if "/" + rel in hsha:\n            out.setdefault(hsha["/" + rel], set()).add(int(n))\n', '        pass\n'),
    ('G11 the need omits the a3 bytes', G, '(table["groups"]["s0"]["source"]["bytes"] + a3)', '(table["groups"]["s0"]["source"]["bytes"])'),
    ('G12 the tar md5 line is not required', G, 'md5 = one(re.findall(rf"^([0-9a-f]{{32}}) \\(md5\\) {re.escape(HPSS)}$", log, re.M), "the stage0 md5")', 'md5 = "0" * 32'),
    # RUN 2 (groups rpd and rb)
    ('T01 run 2: the exact-name check is skipped', S, 'if g in NAMES and not re.fullmatch(re.escape(gdir) + NAMES[g], m["member"]):', 'if False:'),
    ('T02 run 2: the playlist list is widened', S, 'PLAYLISTS = "(1A|1B|1C|1D|1E|1F|1G|1L|1M|1N|1O|1P)"', 'PLAYLISTS = "(1[A-Z])"'),
    ('T03 run 2: any res_boot number passes', S, 'r"res_boot_([1-9][0-9]?|100)\\.npz"', 'r"res_boot_[0-9]+\\.npz"'),
    ('T04 run 2: an unfold may name another playlist', S, '/rpd_(?P=x)_b(-|[0-9]{{4}})_j-', '/rpd_{PLAYLISTS}_b(-|[0-9]{{4}})_j-'),
    ('T05 run 2: unpinned a3 members pass', S, 'UNPINNED_GROUPS = ("rb", "rpd")', 'UNPINNED_GROUPS = ("rb", "rpd", "a3")'),
    ('T06 run 2: a null sha256 with a size passes', S, 'not (g in UNPINNED_GROUPS and m.get("sha256") is None\n                                                                  and m.get("bytes") is None)', 'not (g in UNPINNED_GROUPS and m.get("sha256") is None)'),
    ('T07 run 2: the unpinned file cap is ignored', S, 'or st_.st_size > MAX_UNPINNED_FILE:', ':'),
    ('T08 run 2: the unpinned budget is ignored', S, 'if st_.st_size > budget["left"]:', 'if False:'),
    ('T09 run 2: the budget is not spent', S, '            budget["left"] -= n\n', '            pass\n'),
    ('T10 run 2: each group gets its own budget', S, 'stage_files(g, table["groups"][g], top, partials, errors, budget)', 'stage_files(g, table["groups"][g], top, partials, errors)'),
    ('T11 run 2: growth past fstat is copied', S, '                        if n + len(block) > limit:', '                        if False:'),
    ('T11b read 3: the overflow block is written before the check', S, '                        if n + len(block) > limit:            # read 3: checked BEFORE the write; never past limit\n                            raise Refused(f"BAD: grew past its size {limit} while copied")\n                        h.update(block)\n                        n += len(block)\n                        out.write(block)\n', '                        h.update(block)\n                        n += len(block)\n                        out.write(block)\n                        if n > limit:\n                            raise Refused(f"BAD: grew past its size {limit} while copied")\n'),
    ('T12 run 2: the unpinned re-read is not compared', S, 'if not pinned and (r.hexdigest() != h.hexdigest() or n != limit):', 'if False:'),
    ('T13 run 2: an unpinned special file passes', S, 'if not stat.S_ISREG(st_.st_mode) or st_.st_size > MAX_UNPINNED_FILE:', 'if st_.st_size > MAX_UNPINNED_FILE:'),
    ('T14 run 2: unstaged rpd/rb files leave the verdict PASS', S, 'unstaged = [u for g in receipt["groups"] for u in receipt["groups"][g].get("unstaged", [])]', 'unstaged = receipt["groups"].get("a3", {}).get("unstaged", [])'),
    ('T15 run 2: the unpinned bytes are not recorded', S, 'receipt["unpinned_bytes"] = UNPINNED_BUDGET - budget["left"]', 'receipt["unpinned_bytes"] = 0'),
    ('T16 run 2: the table digest is recorded, not the hashed one', S, 'staged.append({"member": m["member"], "dest": m["dest"], "sha256": h.hexdigest(), "bytes": n,', 'staged.append({"member": m["member"], "dest": m["dest"], "sha256": m["sha256"], "bytes": n,'),
    ('T17 run 2: every file is marked pinned', S, '"pinned": pinned, "ident"', '"pinned": True, "ident"'),
    ('T18 run 2: the groups need not be the run\'s', S, '        if sorted(groups) != sorted(run):\n', '        if False:\n'),
    ('G30 run 2: the TSV digest is not checked', G, '    if sha(raw) != RPD_TSV_SHA:\n', '    if False:\n'),
    ('G31 run 2: a lat pin need not be the HPSS row', G, 'if pin != sums.get(path) or path not in sizes:', 'if path not in sizes:'),
    ('G32 run 2: the rpd row counts are not checked', G, '!= (396, 12, 372, 12):', '!= (len(members), kinds.count("input"), kinds.count("unfold"), kinds.count("truth")):'),
    ('G33 run 2: res_boot_1 need not be the declaration\'s', G, 'if not m or not sha1.startswith(m[2]):', 'if not m:'),
    ('G34 run 2: every res_boot is pinned', G, '        pinned = i == 1\n', '        pinned = True\n'),
    ('G35 run 2: the need omits the unpinned budget', G, '(pinned + table["unpinned_budget"])', '(pinned)'),
    ('G38 one block: the bound block drops run 2\'s table', G, '"tables/stage.json", "tables/stage2.json", "tables/stage3.json",', '"tables/stage.json", "tables/stage3.json",'),
    ('G37 run 2: the lat sizes are not the htar log\'s', G, 'sha_, nbytes, rec = pin, sizes[path],', 'sha_, nbytes, rec = pin, 1,'),
    ('R30 run 2: an unpinned size is not checked', R, 'ok = h.hexdigest() == want and (nbytes is None or n == nbytes)', 'ok = h.hexdigest() == want and (nbytes is None or n == nbytes or not pinned)'),
    ('R31 run 2: an unpinned file may precede the record', R, '        if "SHA256SUMS" not in remote or "RECEIPT.json" not in remote:\n            raise Refused("an unpinned file arrived before RECEIPT.json and SHA256SUMS")\n', ''),
    ('R32 run 2: an unpinned file outside the record passes', R, '                if name not in rec_:\n', '                if False:\n'),
    ('R33 run 2: the receipt size\'s type is not checked', R, 'if not (isinstance(nbytes, int) and not isinstance(nbytes, bool) and nbytes >= 0):', 'if False:'),
    ('R34 run 2: unpinned files are not marked', R, '                        got[name]["pinned"] = False\n', '                        pass\n'),
    ('R35 run 2: missing rpd/rb files need not be the stager\'s', R, '            if miss[g] != unstaged[g]:\n', '            if g == "a3" and miss[g] != unstaged[g]:\n'),
    ('R36 run 2: the destinations need not be the run\'s', R, '        if sorted(g for g, d in given.items() if d is not None) != sorted(need):\n', '        if False:\n'),
    ('R37 run 2: rpd/rb files are all required', R, 'STRICT = ("s0", "g5h", "e5b")', 'STRICT = ("s0", "g5h", "e5b", "rpd", "rb")'),
    ('X20 run 2: send2 sends run 1\'s groups', X, 'send2) TOP=$TOP2; G1=rpd; G2=rb ;;', 'send2) TOP=$TOP2; G1=s0; G2=a3 ;;'),
    ('X21 run 2: send2 sends run 1\'s TOP', X, 'send2) TOP=$TOP2; G1=rpd', 'send2) G1=rpd'),
    ('F20 run 2: fetch2 reads run 1\'s TOP', F, '  fetch2) TOP=$TOP2 ;;', '  fetch2) ;;'),
    ('L40 run 2: submit2 uses run 1\'s table', L, 'TOP=$TOP2; TBL=$TABLE2;', 'TOP=$TOP2; TBL=$TABLE;'),
    ('L41 run 2: submit2 uses run 1\'s need', L, 'NEED_KIB=$NEED_KIB_SUBMIT2;', 'NEED_KIB=$NEED_KIB_SUBMIT;'),
    ('L42 run 2: submit2 writes under run 1\'s TOP', L, 'submit2) NEED_KIB=$NEED_KIB_SUBMIT2; TOP=$TOP2;', 'submit2) NEED_KIB=$NEED_KIB_SUBMIT2;'),
    # outside the PINS markers: the harness regenerates the pins after each edit, which rewrites what is between them
    ('L83 one block: the login pins a path twice (a second block)', L, '# --- end PINS\n', '# --- end PINS\nwrite_bound2() {\ncat > "$1" <<\'SUMS\'\n' + '0' * 64 + '  ' + mk.PKG + '/stage_tape.py\nSUMS\n}\n'),
    ('J20 run 2: submit2 stages run 1\'s groups', J, 'GROUPS_ARG=rb,rpd;', 'GROUPS_ARG=s0,a3;'),
    ('J21 run 2: submit2 takes run 1\'s table', J, 'GROUPS_ARG=rb,rpd; TN=stage2', 'GROUPS_ARG=rb,rpd; TN=stage'),
    ('J22 run 2: submit2 takes any TOP', J, '|| stop "TOP is not this package\'s run-2 TOP"', '|| true'),
    ('L84 one block: the job\'s bound.sha256 keeps both tables', L, "index($2, \"/tables/\") == 0 || $2 == t'", "index($2, \"/tables/\") == 0 || 1'"),
    ('C38 one block: connect looks for a second block', C, 'BLOCK=write_bound   #', 'BLOCK=write_bound2   #'),
    ('C31 run 2: fetch2 runs send, not send2', C, 'SEND=send2 ;;', 'SEND=send ;;'),
    ('C32 run 2: fetch2 checks run 1\'s destinations', C, 'DESTS=("$DEST_RPD" "$DEST_RB")', 'DESTS=("$DEST_S0" "$DEST_A3")'),
    ('C33 run 2: fetch2 pins run 1\'s table', C, 'TSPEC=$TABLE_SPEC2;', 'TSPEC=$TABLE_SPEC;'),
    ('C34 run 2: the run-2 destinations are swapped', C, 'RARGS=(--dest-rpd "$DEST_RPD" --dest-rb "$DEST_RB")', 'RARGS=(--dest-rpd "$DEST_RB" --dest-rb "$DEST_RPD")'),
    ('C35 run 2: fetch2 sends the run-1 fetch', C, 'RCMD="exec timeout -k 10 900 nice -n 19 bash -s $MODE" ;;', 'RCMD="exec timeout -k 10 900 nice -n 19 bash -s fetch" ;;'),
    # C36 (the bound rows are read from every block) retired 2026-12-14 (fs4): since the one-block login (0f6fff39) the
    # snapshot has exactly one SUMS heredoc, so dropping `f &&` changes nothing; the laptop gate at 3d2a7ff4 had it
    # SURVIVE. A second block is what C38 and test_the_login_has_one_sums_block_and_no_path_pinned_twice refuse.
    # read 3 (codex-school2, 2026-12-12): one mutant per fix
    ('T21 read 3: a refused unpinned copy leaves the budget untouched', S, 'budget["left"] -= n                           # .REFUSED)', 'pass                           # .REFUSED)'),
    ('T22 read 3: refused unpinned bytes are not recorded', S, 'budget["refused"] += n', 'pass'),
    ('T23 read 3: refused bytes count as staged unpinned bytes', S, ' - budget["left"] - budget["refused"]', ' - budget["left"]'),
    ('T24 read 3: the root may resolve anywhere', S, 'if real not in A3_ROOT_REAL:', 'if False:'),
    ('T25 read 3: the root walk follows a link', S, 'os.open(part, os.O_DIRECTORY | os.O_NOFOLLOW | os.O_RDONLY, dir_fd=cur)', 'os.open(part, os.O_DIRECTORY | os.O_RDONLY, dir_fd=cur)'),
    ('T26 read 3: the root is opened by its path', S, '    cur = open_root()\n', '    cur = os.open(A3_ROOT, os.O_RDONLY | os.O_DIRECTORY)\n'),
    ('T27 read 3: a hard-linked source is opened', S, 'if stat.S_ISREG(pre.st_mode) and pre.st_nlink != 1:', 'if False:'),
    ('T28 read 3: the open is not bound to the lstat', S, 'if (post.st_ino, post.st_dev) != (pre.st_ino, pre.st_dev) or (stat.S_ISREG(post.st_mode) and post.st_nlink != 1):', 'if False:'),
    ('T29 read 3: the walked root is not recorded', S, '            receipt["a3_root_real"] = os.path.realpath(A3_ROOT)', '            pass'),
    ('R38 read 3: the receipt digest of a dest is not compared to its sums row', R, 'if digests[d] != sums[d]:', 'if False:'),
    ('X22 read 3: a SHA256SUMS of blank lines passes as empty', X, '[ ! -s SHA256SUMS ] ||', 'true ||'),
    ('X23 read 3: an empty SHA256SUMS always refuses', X, 'if [ -z "$sums" ]; then\n', 'if [ -z "$sums" ]; then echo "STOP SHA256SUMS is empty" >&2; exit 2\n'),
    # X24 RETIRED (read 8, 2026-12-16): as X02.
    ('L44 read 3: no squeue re-check before the release', L, 'live=$(unended "$sq" "$id")', 'live='),
    ('L45 read 3: the re-check counts this job too', L, 'live=$(unended "$sq" "$id")', 'live=$(unended "$sq" -)'),
    ('L46 read 3: a failed re-check squeue goes on', L, '|| stop "squeue (the re-check before release) failed"', '|| true'),
    ('L47 read 3: the re-check reads only pending and running', L, 'sq=$(sqall) || stop "squeue (the re-check', 'sq=$(squeue --all --me -h -o \'%i %T %j\') || stop "squeue (the re-check'),
    ('L48 read 3: the login git status lists untracked files', L, 'status --porcelain --untracked-files=no) || stop "git status"; h=', 'status --porcelain) || stop "git status"; h='),
    ('J23 read 3: the job git status lists untracked files', J, 'st=$(bgit -C "$W" status --porcelain --untracked-files=no)', 'st=$(bgit -C "$W" status --porcelain)'),
    # read 4 (codex-school2, 2026-12-12, the verify read of the BLOCKER fixes)
    ('L49 read 4: no submit lock', L, 'if ! mkdir -m 0700 "$LOCK" 2>/dev/null; then', 'if false; then'),
    ('L50 read 4: the lock is never dropped at a STOP', L, 'trap droplock EXIT', 'trap - EXIT'),
    ('L51 read 4: a refusal drops another submit\'s lock', L, 'if ! mkdir -m 0700 "$LOCK" 2>/dev/null; then', 'trap \'rm -f -- "$LOCK/owner"; rmdir -- "$LOCK"\' EXIT; if ! mkdir -m 0700 "$LOCK" 2>/dev/null; then'),
    ('L52 read 4: squeue skips hidden partitions', L, 'squeue --all --me', 'squeue --me'),
    ('L53 read 4: padded or tab-separated rows are misread', L, 'sub(/^[ \\t]*[^ \\t]+[ \\t]+[^ \\t]+[ \\t]+/, "", n)', 'sub(/^[^ ]+ +[^ ]+ +/, "", n)'),
    ('R39 read 4: a pinned-only run-2 stream skips the receipt digest check', R, '            stager_record(remote, {})                         # read 4', '            pass                         # read 4'),
    # read 5 (the director's narrow read of the B1 lock: its lifetime, its owner and stale-lock removal, links)
    ('L54 read 5: the lock names no owner', L, '( set -C; printf', '( set -C; true || printf'),
    ('L55 read 5: the job id is not recorded in the lock', L, "printf 'jobid=%s\\n' \"$id\" >> \"$LOCK/owner\"", 'true'),
    ('L57 read 5: the lock\'s parent is not resolved before the mkdir', L, '\nlockparent\nif ! mkdir', '\nif ! mkdir'),
    ('L59 read 5: unlock ignores a live enss0 job', L, '[ -z "$live" ] || { echo "STOP an enss0_*', 'true || { echo "STOP an enss0_*'),
    ('L60 read 5: a refused submit reads the owner through a linked lock', L, '[ -d "$LOCK" ] && [ ! -L "$LOCK" ] && [ -s "$LOCK/owner" ] && [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && echo', '[ -f "$LOCK/owner" ] && echo'),
    ('L61 read 5: unlock follows a linked lock', L, '[ -d "$LOCK" ] && [ ! -L "$LOCK" ] || { echo "STOP no lock directory', '[ -d "$LOCK" ] || { echo "STOP no lock directory'),
    ('L62 read 5: any resolved parent is accepted', L, 'case " $LOCK_PARENTS " in *" $p "*) ;;', 'case " $LOCK_PARENTS " in *) ;;'),
    ('C37 read 5: the unlock epoch is not checked by the launcher', C, '[[ "$EP" =~ ^[0-9]{9,11}$ ]] || { echo "REFUSED: the owner epoch', 'true || { echo "REFUSED: the owner epoch'),
    ('L63 read 5: unlock skips the sacct cross-check (cov2d 4d)', L, '  if [ "$nj" != 0 ]; then', '  if false; then'),
    ('L64 read 5: unlock takes any sacct state', L, '[[ $sa =~ ^(COMPLETED|FAILED|CANCELLED|TIMEOUT|OUT_OF_MEMORY|NODE_FAIL|PREEMPTED|BOOT_FAIL|DEADLINE)( by [0-9]+)?$ ]]', '[[ -n $sa || -z $sa ]]'),
    ('L65 read 5: unlock removes through a linked lock (no same-line guard)', L, '  { [ -d "$LOCK" ] && [ ! -L "$LOCK" ] && [ ! -L "$LOCK/owner" ] && rm -f', '  { rm -f'),
    # read 5, the director's SIMPLIFY ruling: the job never touches the lock; only unlock removes it after the handoff
    ('L56 read 5: a PASS drops the lock instead of keeping it for the job', L, 'trap - EXIT                                                            # and this', 'true                                                            # and this'),
    ('L58 read 5: unlock ignores the owner\'s epoch', L, '&& grep -qx "epoch=$EP" "$LOCK/owner"', ''),
    ('J24 read 5: the job removes the lock at its end', J, 'stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }', 'stop() { echo "STOP $*"; echo "end=$(date -u +%FT%TZ)"; exit 2; }\nLOCK=/pscratch/sd/j/josephrb/ensemble-stage0fetch-submit.lock\ntrap \'rm -f -- "$LOCK/owner"; rmdir -- "$LOCK"\' EXIT'),
    ('L66 read 5: signals run traps across the handoff', L, "trap '' TERM HUP INT ", 'true '),
    ('L67 read 5: the EXIT trap is dropped only after the job id is written', L, 'trap - EXIT                                                            # and this login never removes the lock again\n{ [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && printf \'jobid=%s\\n\' "$id" >> "$LOCK/owner"; } \\\n  || stop "could not record job $id in $LOCK/owner (the held job is cancelled; the lock stays)"', '{ [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && printf \'jobid=%s\\n\' "$id" >> "$LOCK/owner"; } \\\n  || stop "could not record job $id in $LOCK/owner (the held job is cancelled; the lock stays)"\ntrap - EXIT'),
    ('L68 read 5: a signal before the handoff neither cancels nor reports', L, 'trap \'stop "signal before the handoff"\' TERM HUP INT                  # a signal', 'true                  # a signal'),
    ('L69 read 5: unlock (a) ignores a squeue row of the owner\'s job', L, '      && { echo "STOP squeue still shows job $jid: the lock stays"; exit 2; }', '      && true'),
    ('L70 read 5: unlock (b) has no age gate', L, '[ $(( now - EP )) -gt "$AGE_MIN" ] ||', 'true ||'),
    ('L71 read 5: unlock of an ownerless lock ignores its mtime', L, '      [ "$(date -u -r "$LOCK" +%s)" = "$EP" ]', '      true'),
    ('L72 read 5: unlock does not re-read the lock before removing it', L, '  same || { echo "STOP the lock changed while it was checked', '  true || { echo "STOP the lock changed while it was checked'),
    ('L73 read 5: the parent compare strips a trailing newline', L, '&& pwd -P && printf x) || { echo "STOP cannot resolve ${LOCK%/*}"; exit 2; }\n  p=${p%x}; [ "${p: -1}" = $\'\\n\' ] || { echo "STOP cannot resolve ${LOCK%/*}"; exit 2; }; p=${p%?}', '&& pwd -P) || { echo "STOP cannot resolve ${LOCK%/*}"; exit 2; }'),
    ('L74 read 5: unlock takes two epoch lines', L, '[ "$(grep -c \'^epoch=\' "$LOCK/owner")" = 1 ] && ', ''),
    # read 6 (the director's ruling: A1-A5 and D01, one Slurm-env clearing in every entry point)
    ('L75 read 6: the login never clears the Slurm client environment', L, 'clear_slurm_env\nJOBS=()', 'JOBS=()'),
    ('J27 read 6: the job never clears the Slurm client environment', J, 'clear_slurm_env\necho "host=$(hostname) job=$SJOB', 'echo "host=$(hostname) job=$SJOB'),
    ('F30 read 6: fetch never clears the Slurm client environment', F, 'clear_slurm_env\nTOP=', 'TOP='),
    ('X30 read 6: send never clears the Slurm client environment', X, 'clear_slurm_env\nTOP=', 'TOP='),
    ('F31 read 6: fetch\'s clearing drifts from the shared text', F, ' $(compgen -e SCONTROL_); do', '; do'),
    ('S80 read 6: the stager never clears the Slurm client environment', S, 'def main(argv=None):\n    clear_slurm_env()\n', 'def main(argv=None):\n'),
    ('S81 read 6: the stager keeps SLURM_*', S, '("SBATCH_", "SLURM_", "SQUEUE_"', '("SBATCH_", "SQUEUE_"'),
    ('L76 read 6: a signal while sbatch runs stops before the job is registered', L, "trap 'SIG=1' TERM HUP INT", 'true'),
    ('L77 read 6: a signal while sbatch ran is forgotten', L, '[ -z "$SIG" ] || stop "signal while sbatch ran"', 'true'),
    ('L78 read 6: a failed scancel still drops the lock', L, '[ "$c" = 0 ] || { trap - EXIT; echo', '[ "$c" = 0 ] || { echo'),
    ('L79 read 6: an empty owner file is not ownerless', L, ' || { [ -f "$LOCK/owner" ] && [ ! -L "$LOCK/owner" ] && [ ! -s "$LOCK/owner" ]; }', ''),
    ('L80 read 6: the age gate is back to 1800 s', L, 'AGE_MIN=7200 ', 'AGE_MIN=1800 '),
    ('L81 read 6: INT is not ignored at the handoff', L, "trap '' TERM HUP INT ", "trap '' TERM HUP "),
    ('L82 read 6: INT is not trapped before the handoff', L, 'TERM HUP INT                  # a signal', 'TERM HUP                  # a signal'),
    # RUN 3 (the director, 2026-12-13): g5 (pscratch, pinned by sha256 with no recorded size) and g5h (the A9 tar)
    ('U01 run 3: a sizeless g5 file is not capped', S, 'if not stat.S_ISREG(st_.st_mode) or st_.st_size > MAX_UNPINNED_FILE:', 'if not stat.S_ISREG(st_.st_mode) or (st_.st_size > MAX_UNPINNED_FILE and not pinned):'),
    ("U02 run 3: a sizeless pin's sha256 is not checked", S, 'if pinned and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"]\n', 'if pinned and sized and (h.hexdigest() != m["sha256"] or r.hexdigest() != m["sha256"]\n'),
    ('U03 run 3: a sizeless g5 file is not charged to the budget', S, '        if not sized:\n            budget["left"] -= n\n        staged.append(', '        if not pinned:\n            budget["left"] -= n\n        staged.append('),
    ('U04 run 3: a sizeless pin passes in any group', S, 'elif g in SIZELESS_GROUPS and m.get("bytes") is None and HEX64', 'elif m.get("bytes") is None and HEX64'),
    ("U05 run 3: run 1's s0 may omit its md5", S, '(g in MD5_UNRECORDED and src.get("md5") is None)', 'src.get("md5") is None'),
    ('U06 run 3: a g5h member is not capped', S, 'if info.size > MAX_UNPINNED_FILE or info.size > budget["left"]:', 'if info.size > budget["left"]:'),
    ('U07 run 3: a g5h member is not charged to the budget', S, '                    budget["left"] -= info.size\n', '                    pass\n'),
    ("U08 run 3: g5h's exact names are not checked", S, 'if g in NAMES and not re.fullmatch(NAMES[g], m["member"]):', 'if False:'),
    ('U09 run 3: any gen5d npz name passes', S, 'GEN5D = r"(gen5d/(genie_cv|genie_mec|gibuu_cv|nuwro_cv)_xsec5d\\.npz|', 'GEN5D = r"(gen5d/[a-z0-9_]+\\.npz|'),
    ("U10 run 3: the receipt's budget fields are run 2's alone", S, 'if {"rpd", "g5", "g5h", "e5b"} & set(receipt["groups"]):', 'if "rpd" in receipt["groups"]:'),
    ('U11 run 3: g5h stages a g5 dest', S, '"stage0fetch-run3/1": ("g5",), "stage0fetch-run3h/1": ("g5h",),', '"stage0fetch-run3/1": ("g5",), "stage0fetch-run3h/1": ("g5", "g5h"),'),
    ('U12 run 3: the receiver passes a sizeless file of any sha256', R, 'ok = h.hexdigest() == want and (nbytes is None or n == nbytes)', 'ok = nbytes is None or (h.hexdigest(), n) == (want, nbytes)'),
    ('U13 run 3: g5h files may be missing', R, 'STRICT = ("s0", "g5h", "e5b")', 'STRICT = ("s0", "e5b")'),
    ('U14 run 3: the receiver takes a sizeless pin in any group', R, 'or (g in SIZELESS_GROUPS and m["bytes"] is None)', 'or m["bytes"] is None'),
    ("U15 run 3: the receipt/sums agreement is run 2's alone", R, 'if any(g in UNPINNED_GROUPS + SIZELESS_GROUPS for g in groups):', 'if any(g in UNPINNED_GROUPS for g in groups):'),
    ('U16 run 3: send3 accepts g5h rows', X, 'send3) TOP=$TOP3; G1=g5; G2=g5 ;;', 'send3) TOP=$TOP3; G1=g5; G2=g5h ;;'),
    ("U17 run 3: send3h sends run 3's TOP", X, 'send3h) TOP=$TOP3H;', 'send3h) TOP=$TOP3;'),
    ("U18 run 3: fetch3h reads run 3's TOP", F, 'fetch3h) TOP=$TOP3H ;;', 'fetch3h) TOP=$TOP3 ;;'),
    ('U19 run 3: submit3 stages g5h', J, 'submit3) GROUPS_ARG=g5; TN=stage3', 'submit3) GROUPS_ARG=g5h; TN=stage3'),
    ("U20 run 3: submit3h's TOP is not checked", J, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch3h-20261213 ] || stop', 'true || stop'),
    ("U21 run 3: submit3 uses run 2's quota need", L, 'submit3) NEED_KIB=$NEED_KIB_SUBMIT3;', 'submit3) NEED_KIB=$NEED_KIB_SUBMIT2;'),
    ("U22 run 3: submit3h uses run 3's TOP", L, 'submit3h) NEED_KIB=$NEED_KIB_SUBMIT3H; TOP=$TOP3H;', 'submit3h) NEED_KIB=$NEED_KIB_SUBMIT3H; TOP=$TOP3;'),
    ("U23 run 3: fetch3 checks the fallback's destination", C, 'TSPEC=$TABLE_SPEC3; DESTS=("$DEST_G5");', 'TSPEC=$TABLE_SPEC3; DESTS=("$DEST_G5H");'),
    ('U24 run 3: fetch3 runs send3h', C, 'RARGS=(--dest-g5 "$DEST_G5"); SEND=send3 ;;', 'RARGS=(--dest-g5 "$DEST_G5"); SEND=send3h ;;'),
    ('U25 run 3: the A9 member cross-check is dropped', G, '        if got != digest:\n', '        if False:\n'),
    ("U26 run 3: the A9 tar's stream/back rows are not compared", G, 'if [l for _, l in sec[s] if l.strip()] != [tar_sha]:', 'if False:'),
    # D01 (the director, 2026-12-13): a STOP before sbatch printed anything sets the TOP this login made aside
    ('D01 no STOP sets TOP aside', L, '  setaside                                              # D01', '  true                                              # D01'),
    ("D02 the aside is not bound to TOP's inode", L, ' && [ "$(ls -di -- "$TOP" | awk \'NR == 1 {print $1}\')" = "$TOPINO" ] \\', ' \\'),
    ('D03 sbatch output does not keep TOP', L, '[ -z "$id" ] || TOPINO=', 'true'),
    ('D04 a STOP before TOP was made still sets one aside', L, '  [ -n "$TOPINO" ] || return 0\n', ''),
    ('D05 the aside deletes instead of renaming', L, 'mv -n -- "$TOP" "$aside"', 'rm -rf -- "$TOP" && mkdir "$aside"'),
    ('D06 sbatch having run is not recorded (a silent failure skips the squeue look)', L,
     "trap 'SIG=1' TERM HUP INT                             # read 6: a signal while sbatch runs waits until its job is registered\nSBRAN=1\n",
     "trap 'SIG=1' TERM HUP INT                             # read 6: a signal while sbatch runs waits until its job is registered\n"),
    ('D07 a held job seen after a silent sbatch failure still drops the lock', L,
     '[ -z "$live" ] || { trap - EXIT; echo "TOP NOT set aside, lock kept:', '[ -z "$live" ] || { echo "TOP NOT set aside, lock kept:'),
    ('D08 a held job seen after a silent sbatch failure does not keep TOP', L,
     '    [ -z "$live" ] || {', '    [ -z "$live" ] || true || {'),
    ('D09 a failed squeue after a silent sbatch failure is read as an empty queue', L,
     '    sq=$(sqall) || { trap - EXIT; echo "TOP NOT set aside, lock kept: sbatch ran and printed nothing, and squeue failed"; return 0; }',
     '    sq=$(sqall) || true'),
    # read 7 (2026-12-15): the BLOCKER, MAJOR 1/3/4 and MINOR 1-3 fixes
    ('V01 send3: a row off the table is sent', X, 'printf \'%s\\n\' "$sums" | grep -q -v -x -F -e "$pins"; rc=$?', 'rc=1'),
    ('V02 send3: a row twice is sent', X, '[ -z "$(printf \'%s\\n\' "$sums" | sort | uniq -d)" ] ||', 'true ||'),
    ('V03 send3h: a PARTIAL receipt is sent', X, '[ "$verdict" = PASS ] || { echo "STOP send3h needs', 'true || { echo "STOP send3h needs'),
    ('V04 send3h: a subset of the pins is sent', X,
     '[ "$(printf \'%s\\n\' "$sums" | sort)" = "$(printf \'%s\\n\' "$pins" | sort)" ] ||', 'true ||'),
    ('V05 send3: the staged bytes are not re-hashed', X,
     'printf \'%s\\n\' "$sums" | sha256sum -c --strict --quiet - >&2 ||', 'true ||'),
    ('V06 send3: the pins are the other run\'s', G, "PINS3='{pin_rows(table3)}'", "PINS3='{pin_rows(table3h)}'"),
    ('V07 fetch: work/ may be a link', F, 'for c in "$WK" "$WK/logs" "$TOP/logs-stage"; do', 'for c in "$WK/logs" "$TOP/logs-stage"; do'),
    ('V08 fetch: work/logs/ may be a link', F, 'for c in "$WK" "$WK/logs" "$TOP/logs-stage"; do', 'for c in "$WK" "$TOP/logs-stage"; do'),
    ('V09 fetch: logs-stage/ may be a link', F, 'for c in "$WK" "$WK/logs" "$TOP/logs-stage"; do', 'for c in "$WK" "$WK/logs"; do'),
    ('V10 fetch: job.jobid may be a link', F, '[ -f "$WK/job.jobid" ] && [ ! -L "$WK/job.jobid" ] ||', 'true ||'),
    ('V11 connect: the dest parent need not be exactly 0700', C, '[[ "$pst" =~ ^([0-9]+)\\ 0?700$ ]]', '[[ "$pst" =~ ^([0-9]+)\\ [0-7]+$ ]]'),
    ('V12 recv: the dest parent need only be owner-only (read 7 MINOR 1)', R, ' or stat.S_IMODE(pst.st_mode) != 0o700:',
     ' or pst.st_mode & 0o077:'),
    ('V13 recv: the dest path walk follows links', R, 'nxt = os.open(part, DIRFLAGS, dir_fd=pfd)',
     'nxt = os.open(part, os.O_RDONLY | os.O_DIRECTORY, dir_fd=pfd)'),
    ('V14 recv: run 3 does not check the receipt is this run\'s', R, '            check_provenance(r, a.table, groups, pins)', '            pass'),
    ('V15 recv: the receipt\'s table digest is not compared', R,
     'if not isinstance(got, str) or got.rpartition(":")[2] != spec.rpartition(":")[2]:', 'if False:'),
    ('V16 recv: the receipt\'s dest_top is not compared', R, 'if r.get("dest_top") != table["dest_top"]:', 'if False:'),
    ('V17 recv: the receipt\'s groups are not compared', R,
     'if not isinstance(r.get("groups"), dict) or set(r["groups"]) != set(groups):', 'if not isinstance(r.get("groups"), dict):'),
    # V18 RETIRED (read 8 change-only run, 2026-12-16: SURVIVED): check_members (read 8) refuses every receipt this
    # check refused, later in the same receive: a member dest off the table cannot equal a received file, and the
    # unstaged lists are compared to the missing set (g5) or must be empty (g5h). Equivalent in outcome.
    ('V19 recv: the stream is not read to its end', R, '        drain_to_eof(tf, tap)', '        pass'),
    ('V20 recv: the bytes tarfile read past the last member are dropped', R, '    rest = tap.tail[len(tap.tail) - seen:] if seen else b""', '    rest = b""'),
    ('V21 recv: the unbuffered tail is not checked', R, '        if block.strip(b"\\0"):\n            raise', '        if False:\n            raise'),
    ('V22 recv: run 3 files go to their final names at once', R, 'held = g in SIZELESS_GROUPS ', 'held = False '),
    ('V23 recv: run 3 held files are never published', R, '        state["published"] = publish(state.get("held", []), fds)', '        state["published"] = []'),
    ('V24 recv: a table dest may end .verified', R, 'or d.endswith((".partial", ".REFUSED", ".verified")):',
     'or d.endswith((".partial", ".REFUSED")):'),
    # read 8 (2026-12-16): the BLOCKER (a)/(b)/(c), MAJOR 1/3/4 and MINOR fixes
    ('V25 send3: tar recurses into a directory', X, 'tar -cf - --format=pax --no-recursion ', 'tar -cf - --format=pax '),
    ('V26 send: the receipt and sums need not be regular files', X, '  [ -f "$TOP/$f" ] ||', '  true ||'),
    ('V27 send: a blank row the shell strips is sent', X, 'printf \'%s\\n\' "$sums" | cmp -s - SHA256SUMS ||', 'true ||'),
    ('V28 send: a nested verdict counts', X, 'if (!s && d == 1 && match(', 'if (!s && match('),
    ('V29 recv: run 3 does not check the receipt accounts for the files', R,
     '            check_members(r, got, groups)                     # read 8', '            pass                     # read 8'),
    ('V30 recv: the receipt\'s members are not compared', R, '        if listed != here:', '        if False:'),
    ('V31 recv: a strict group may list unstaged files', R, '        if g in STRICT and grp.get("unstaged"):', '        if False:'),
    ('V32 recv: a stream may end without the end marker', R, '    if n < 1024:', '    if False:'),
    ('V33 recv: the bytes tarfile read past the last member are not checked', R, '    if rest.strip(b"\\0"):', '    if False:'),
    ('V34 recv: a failed publish keeps its final names', R, '        unlink_all(made, fds, "")\n        raise', '        raise'),
    ('V35 recv: an unwritten record keeps the final names', R,
     '        for f in unlink_all(made, fds, ""):                   # read 8', '        for f in []:                   # read 8'),
    ('V36 fetch: a newline or tab name passes', F, '[ -z "$bad" ] ||', 'true ||'),
    ('V37 fetch: a hard-linked job id or log passes', F, '[ "$nl" = 1 ] ||', 'true ||'),
    ('V38 connect: the special bits are not seen', C, 'pst=$(pf_stat_mp "${d%/*}")', 'pst=$(pf_stat_lp "${d%/*}")'),
    ('V39 send3h: the fallback\'s pins are run 3\'s', G, "PINS3H='{pin_rows(table3h)}'", "PINS3H='{pin_rows(table3)}'"),
    ('V40 recv: the dest is opened by its path, not under its checked parent', R,
     'fd = os.open(parts[-1], DIRFLAGS, dir_fd=pfd)', 'fd = os.open(d, DIRFLAGS)'),
    # RUN 4 (the director, 2026-12-21, KI-113 item 5): e5b (36 members of the 5B Stage 0 HPSS tar) and elat (the six
    # 5B lat dumps, strict sized pins); one destination, --dest-e; a PARTIAL is named and does not count
    ('W01 run 4: any 5B unfold boot or period passes (e5b names)', S, 'r"|unf/(PA/5b_PA_b(-|10(0[1-9]|10))|PB/5b_PB_b(-|20(0[1-9]|10))|PC/5b_PC_b(-|30(0[1-9]|10)))_j-\\.npz)"', 'r"|unf/P[A-C]/5b_P[A-C]_b(-|[0-9]{4})_j-\\.npz)"'),
    ('W02 run 4: any npz under dumps/ passes (elat names)', S, '"elat": r"dumps/lat_(PA|PB|PC)(_bkg)?\\.npz",', '"elat": r"dumps/[A-Za-z_]+\\.npz",'),
    ('W03 run 4: an e5b member is not capped or charged (not sizeless)', S, 'SIZELESS_GROUPS = ("g5", "g5h", "e5b")', 'SIZELESS_GROUPS = ("g5", "g5h")'),
    ('W04 run 4: e5b is not streamed from the tar', S, 'TAR_GROUPS = ("s0", "g5h", "e5b")', 'TAR_GROUPS = ("s0", "g5h")'),
    ("W05 run 4: the stager's run-4 groups lose elat", S, '"stage0fetch-run4/1": ("elat", "e5b")}', '"stage0fetch-run4/1": ("e5b",)}'),
    ("W06 run 4: the receipt's budget fields omit e5b", S, 'if {"rpd", "g5", "g5h", "e5b"} & set(receipt["groups"]):', 'if {"rpd", "g5", "g5h"} & set(receipt["groups"]):'),
    ('W07 run 4: elat may lie anywhere under josephrb/', S, 'FD5B_DIR = "/pscratch/sd/j/josephrb/fd-ct-5b-20261030/"', 'FD5B_DIR = "/pscratch/sd/j/josephrb/"'),
    ("W08 run 4: elat is read from run 3's directory", S, '           "elat": FD5B_DIR}', '           "elat": S5P_DIR}'),
    ('W10 run 4: e5b files may be missing (not strict)', R, 'STRICT = ("s0", "g5h", "e5b")', 'STRICT = ("s0", "g5h")'),
    ('W11 run 4: elat files are published before the stream passes', R, 'HELD_SIZED = ("elat",)', 'HELD_SIZED = ()'),
    ('W12 run 4: each group needs its own destination option', R, 'SHARED_DEST = {"e5b": "e", "elat": "e"}', 'SHARED_DEST = {}'),
    ('W13 run 4: two dests may land on one path', R, '        if key in landing:\n', '        if False:\n'),
    ('W14 run 4: a PARTIAL counts for item 5', R, 'rec["counts_for_item5"] = rec["verdict"] == "PASS"', 'rec["counts_for_item5"] = rec["verdict"] != "STOP"'),
    ('W15 run 4: a PARTIAL exits 0', R, '        return 3                                              # run 4', '        return 0                                              # run 4'),
    ('W16 run 4: the files that did not arrive are not named', R, 'for d in sorted(srcs) if d not in got]', 'for d in sorted(srcs) if False]'),
    ("W17 run 4: a received or bad file's source is not recorded", R, '            x.update(srcs[x["dest"]])', '            pass'),
    ('W18 run 4: the sources of the two groups are swapped', R, '"member": m["member"]} if g == "e5b"', '"member": m["member"]} if g == "elat"'),
    ("W19 run 4: the stager's reason is not recorded", R, '**({"stager_reason": reasons[d]} if d in reasons else {})', '**{}'),
    ("W20 run 4: the receiver refuses e5b's sizeless pins", R, 'SIZELESS_GROUPS = ("g5", "g5h", "e5b")', 'SIZELESS_GROUPS = ("g5", "g5h")'),
    ('W21 run 4: the shared destination is refused as one directory', R, '        if len(need) == len(groups):', '        if True:'),
    ('W22 run 4: no source or pin provenance is recorded', R, '        if any(g in RUN4_GROUPS for g in groups):\n', '        if False:\n'),
    ('W30 send4: a stream missing an e5b member is sent', X, '      || { echo "STOP send4: SHA256SUMS is not every e5b', '      || true || { echo "STOP send4: SHA256SUMS is not every e5b'),
    ('W31 send4: a PASS receipt may lack elat rows', X, '    if [ "$verdict" = PASS ]; then', '    if false; then'),
    ('W32 send4: elat is not a send4 group', X, 'send4) TOP=$TOP4; G1=e5b; G2=elat ;;', 'send4) TOP=$TOP4; G1=e5b; G2=e5b ;;'),
    ("W33 send4: bound to run 3's pins", X, 'send4) pins=$PINS4 ;;', 'send4) pins=$PINS3 ;;'),
    ('W34 send4: not bound to any pins', X, 'if [ "$1" = send3 ] || [ "$1" = send3h ] || [ "$1" = send4 ]; then', 'if [ "$1" = send3 ] || [ "$1" = send3h ]; then'),
    ("W35 send4: sends run 3's TOP", X, 'send4) TOP=$TOP4;', 'send4) TOP=$TOP3;'),
    ("W40 submit4: run 3's quota need", L, 'submit4) NEED_KIB=$NEED_KIB_SUBMIT4;', 'submit4) NEED_KIB=$NEED_KIB_SUBMIT3;'),
    ("W41 submit4: run 3's TOP", L, 'TOP=$TOP4; TBL=$TABLE4; TN=stage4', 'TOP=$TOP3; TBL=$TABLE4; TN=stage4'),
    ("W42 submit4: run 3's table", L, 'TBL=$TABLE4; TN=stage4', 'TBL=$TABLE3; TN=stage4'),
    ('W50 submit4: the job stages e5b alone', J, 'submit4) GROUPS_ARG=e5b,elat; TN=stage4', 'submit4) GROUPS_ARG=e5b; TN=stage4'),
    ('W51 submit4: the job does not check its TOP', J, '[ "$TOP" = /pscratch/sd/j/josephrb/ensemble-stage0fetch4-20261221 ] || stop', 'true || stop'),
    ("W52 submit4: the job takes run 3h's table", J, 'GROUPS_ARG=e5b,elat; TN=stage4', 'GROUPS_ARG=e5b,elat; TN=stage3h'),
    ("W55 fetch4: reads run 3's TOP", F, 'fetch4) TOP=$TOP4 ;;', 'fetch4) TOP=$TOP3 ;;'),
    ('W60 fetch4: runs send3', C, 'RARGS=(--dest-e "$DEST_E"); SEND=send4 ;;', 'RARGS=(--dest-e "$DEST_E"); SEND=send3 ;;'),
    ("W61 fetch4: checks run 3's destination", C, 'TSPEC=$TABLE_SPEC4; DESTS=("$DEST_E");', 'TSPEC=$TABLE_SPEC4; DESTS=("$DEST_G5");'),
    ("W62 fetch4: receives against run 3's table", C, 'TSPEC=$TABLE_SPEC4;', 'TSPEC=$TABLE_SPEC3;'),
    ('W70 run 4: the RPD stage0.json cross-check is dropped', G, '            if rpd[rel] != sha_:\n', '            if False:\n'),
    ('W71 run 4: the check_P truth cross-check is dropped', G, '            if truth[path][0] != sha_:\n', '            if False:\n'),
    ('W72 run 4: the 36 / 25-of-25 counts are not checked', G, '!= (36, 25, 25) or len(truth) != 3:', '!= (len(members), crossed, len(rpd)) or len(truth) != 3:'),
    ('W73 run 4: the tar.sha256 file and the put line are not compared', G, '    if side[0] != tar_sha or put != nbytes:\n', '    if False:\n'),
    ('W74 run 4: the lat_ALL inventory shas are not compared to INVENTORY', G, 'if name not in dumps or dumps[name][0] != got[0]:', 'if name not in dumps:'),
    ('W75 run 4: the non-lat_ALL bound is not checked', G, '    if not 0 < bound <= stager_budget():\n', '    if False:\n'),
    ("W76 run 4: check_P's lat sha256 is not compared to the inventory", G, '            if dumps.get(name, (None,))[0] != digest:\n', '            if False:\n'),
    ("W77 run 4: check_P's lat path is not checked", G, 'if path != f"{FD5B_DIR}dumps/{name}" or not re.fullmatch', 'if not re.fullmatch'),
    ('W78 run 4: elat sizes are not recorded', G, '"bytes": dumps[name][1],', '"bytes": None,'),
    ('W79 run 4: the inventory line is not checked to be the dumps dir', G, 'if rec.get("path") != FD5B_DIR + "dumps" or rec.get("kind") != "dir":', 'if False:'),
    ('W80 run 4: the e5b members keep the leading /', G, '"member": path.lstrip("/"), "dest": "e5b/" + rel', '"member": path, "dest": "e5b/" + rel'),
    ("W81 run 4: the 5B tar's md5 is not recorded", G, '"md5": md5, "sha256": tar_sha', '"md5": None, "sha256": tar_sha'),
    ("W82 send4: the shipped pins are run 3's", G, "PINS4='{pin_rows(table4)}'", "PINS4='{pin_rows(table3)}'"),
    ("W83 submit4: the quota need is run 3's", G, 'NEED_KIB_SUBMIT4={need_kib2(table4)}', 'NEED_KIB_SUBMIT4={need_kib2(table3)}'),
    ("W84 fetch4: the connect's table spec is run 3's", G, 'f\'TABLE_SPEC4="{PKG}/tables/stage4.json:{sha(tb4)}"\\n\'', 'f\'TABLE_SPEC4="{PKG}/tables/stage4.json:{sha(tb3)}"\\n\''),
]


def build_tree(root):
    """The package and every committed record the tests and the generator read, at their repo paths."""
    shutil.copytree(SNAP or HERE, root / REL, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    fp = Path("docs/orchestration/fleet-power")   # the generator renders from it (#2167): the whole dir (fs4, 2026-12-14)
    shutil.copytree(REPO / fp, root / fp, ignore=shutil.ignore_patterns("__pycache__"))
    recs = [mk.INV, mk.PLOG, mk.MANIFEST, mk.PSCR, mk.A3, mk.HTARLOG, mk.HSUMS, mk.RPD_TSV, mk.RPD_SUMS, mk.RPD_HTARLOG, mk.RB_SUMS, mk.RB_DECL,
            mk.G5_BUILD, mk.G5_SUMS, mk.A9_OUT, *mk.RECORDS4,
            "docs/orchestration/state/ensemble-inputs-inventory-20261207/INPUTS.tsv"]   # run 4: Generator4's elat cross-check
    for rel in recs:
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(REPO / rel, root / rel)


# DIR-RULING-POWER-SKIP-20261214 (fs4): a skipped test passes, so a baseline whose launcher tests skip is no
# baseline. On Linux, fleet_test_support.fleet_checkout() raises SkipTest when the copy tree has no git checkout of
# fleet-hosts.txt: every connect mutant then "survived" (#2163 run at cb1573f8, C31-C35). The baseline reads the copy
# tree's skips by test id AND reason. It is BAD unless (a) no skip is the power predicate's, and (b) the skips equal
# the live tree's, apart from the one copy-only skip named below.
POWER_SKIP = "power predicate refuses"
COPY_ONLY_SKIPS = {   # (test id, reason) -> the test that covers its rule in a copy tree, which must RUN and PASS there
    ("test_tapestage.Generator.test_check_login_pins_passes_at_head", "no git checkout"):
        "test_tapestage.Generator.test_the_login_has_one_sums_block_and_no_path_pinned_twice",   # the director, 12-14
}
SKIPS_CODE = """
import json, os, sys, unittest
sys.path.insert(0, sys.argv[1])
import test_tapestage as t
def flat(x):
    return [x] if isinstance(x, unittest.TestCase) else [c for y in x for c in flat(y)]
suite = unittest.defaultTestLoader.loadTestsFromModule(t)
ids = sorted(c.id() for c in flat(suite))
r = unittest.TextTestRunner(stream=open(os.devnull, "w"), verbosity=0).run(suite)
print(json.dumps({"skipped": sorted([c.id(), str(m)] for c, m in r.skipped), "ids": ids,
                  "bad": sorted(c.id() for c, _ in r.failures + r.errors), "ran": r.testsRun}))
sys.exit(0 if r.wasSuccessful() else 1)
"""
LIVE_SKIPS = None


def skips(pkg, env):
    """{"skipped": {(test id, reason)}, "passed": {test id}} for the suite in pkg, or None if the run failed."""
    c = subprocess.run([sys.executable, "-I", "-B", "-c", SKIPS_CODE, str(pkg)], capture_output=True, text=True,
                       env=env, cwd=pkg, timeout=900)
    if c.returncode != 0:
        return None
    d = json.loads(c.stdout.strip().splitlines()[-1])
    sk = {tuple(x) for x in d["skipped"]}
    return {"skipped": sk, "passed": set(d["ids"]) - {t for t, _ in sk} - set(d["bad"])}


def skip_gate(copy, live):
    """None when the copy tree's skips are acceptable; else the reason the baseline is BAD."""
    if copy is None or live is None:
        return f"the skip census failed (copy {copy is not None}, live {live is not None})"
    copy_passed, copy, live = copy["passed"], copy["skipped"], live["skipped"]
    for exempt, cover in COPY_ONLY_SKIPS.items():
        if exempt in copy and cover not in copy_passed:
            return f"{exempt[0]} is exempt only while {cover} runs and passes in the copy tree; it did not"
    power = sorted(t for t, m in copy | live if POWER_SKIP in m)
    if power:
        return f"{len(power)} test(s) skip on the power predicate: {power[:3]}"
    extra, missing = sorted(copy - live - set(COPY_ONLY_SKIPS)), sorted(live - copy)
    if extra or missing:
        return f"the copy tree's skips differ from the live tree's: extra {extra[:3]}, missing {missing[:3]}"
    return None


def run_case(name, fname, old, new, tmpbase):
    root = Path(tempfile.mkdtemp(prefix="tsm-", dir=tmpbase))
    try:
        build_tree(root)
        pkg = root / REL
        if fname:
            p = pkg / fname
            src = p.read_text()
            if src.count(old) != 1:
                return "BAD", f"the old text occurs {src.count(old)} times"
            p.write_text(src.replace(old, new))
        env = dict(os.environ, TMPDIR=str(tmpbase), FLEET_HOSTS_REPO=str(REPO))   # #2187: a no-git mirror reads the hosts blob here
        env.pop("PYTHONPATH", None)
        g = subprocess.run([sys.executable, "-I", "-B", str(pkg / G)], capture_output=True, text=True, env=env,
                           timeout=300)
        if g.returncode != 0:                      # KI-125 (director, 2026-12-16): a refusal is not a kill
            last = (g.stderr.strip() or g.stdout.strip() or "(no output)").splitlines()[-1][:160]
            return "BAD", ("the generator refused: " if fname else "baseline: the generator refused: ") + last
        try:
            t = subprocess.run([sys.executable, "-I", "-B", str(pkg / "test_tapestage.py")], capture_output=True,
                               text=True, env=env, timeout=900)
        except subprocess.TimeoutExpired:          # s0f2-mut-1 (2026-12-12): S63's blocking fifo hung the suite and
            return "BAD", "TIMEOUT: the suite did not end in 900 s" + ("" if fname else " (baseline)")   # KI-125: not a kill
        tail = [l for l in t.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
        if t.returncode == 0 and not fname:            # the baseline: the direct run must run every test the loader sees
            ran = re.findall(r"(?m)^Ran (\d+) tests? in ", t.stderr)
            code = ("import sys, unittest; sys.path.insert(0, sys.argv[1]); import test_tapestage as t; "
                    "print(unittest.defaultTestLoader.loadTestsFromModule(t).countTestCases())")
            c = subprocess.run([sys.executable, "-I", "-B", "-c", code, str(pkg)], capture_output=True, text=True,
                               env=env, cwd=pkg, timeout=300)
            seen = c.stdout.strip()
            if c.returncode != 0 or not seen.isdigit() or len(ran) != 1 or ran[0] != seen:
                return "BAD", f"the direct run ran {ran} tests, the loader finds {seen!r} (rc {c.returncode})"
            cs = skips(pkg, env)
            bad = skip_gate(cs, LIVE_SKIPS)
            if bad:
                return "BAD", bad
            said = re.findall(r"(?m)^OK(?: \(skipped=(\d+)\))?$", t.stderr)   # the direct run's own skip count
            n = int(said[0] or 0) if len(said) == 1 else None
            if n != len(cs["skipped"]):
                return "BAD", f"the direct run says skipped={n}, the census finds {len(cs['skipped'])}"
            print(f"copy tree skips: {sorted(cs['skipped'])} (direct run skipped={n})", flush=True)
        if t.returncode == 0:
            return "SURVIVED", ""
        if not tail or not re.search(r"(?m)^FAILED \((?:failures|errors)=", t.stderr):   # KI-174: a harness crash is no kill
            return "BAD", "the suite failed without unittest's FAIL/ERROR report: " + \
                (t.stderr.strip().splitlines() or ["(no output)"])[-1][:120]
        return "KILLED", tail[0][:160]
    finally:
        for r, ds, _ in os.walk(root):
            for x in ds:
                os.chmod(os.path.join(r, x), 0o755)
        shutil.rmtree(root)


def main(argv=None):
    ap = argparse.ArgumentParser(allow_abbrev=False)
    ap.add_argument("--only", action="append")
    ap.add_argument("--jobs", type=int, default=1)   # serial unless asked (fleet slots are serial; fs4 2026-12-14)
    a = ap.parse_args(argv)
    global SNAP
    tmpbase = Path(os.environ.get("TMPDIR", tempfile.gettempdir()))
    snapdir = Path(tempfile.mkdtemp(prefix="tsm-snap-", dir=tmpbase))
    SNAP = snapdir / "pkg"
    shutil.copytree(HERE, SNAP, ignore=shutil.ignore_patterns("__pycache__", "mutants-*.txt", "reads"))
    print("snapshot " + " ".join(f"{p.name}={hashlib.sha256(p.read_bytes()).hexdigest()[:12]}"
                                 for p in sorted(SNAP.glob("*")) if p.is_file()), flush=True)
    global LIVE_SKIPS
    env = dict(os.environ, TMPDIR=str(tmpbase), FLEET_HOSTS_REPO=str(REPO))
    env.pop("PYTHONPATH", None)
    LIVE_SKIPS = skips(HERE, env)
    print(f"live tree skips: {sorted(LIVE_SKIPS['skipped']) if LIVE_SKIPS is not None else 'the live suite FAILED'}",
          flush=True)
    verdict, why = run_case("BASELINE", None, None, None, tmpbase)
    print(f"BASELINE {'PASS' if verdict == 'SURVIVED' else 'FAIL ' + why}", flush=True)
    if verdict != "SURVIVED":
        return 1
    todo = [m for m in MUTANTS if not a.only or any(o in m[0] for o in a.only)]
    bad = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=a.jobs) as pool:
        futs = [pool.submit(run_case, *m, tmpbase) for m in todo]
        for m, fut in zip(todo, futs):                   # printed in the list's order
            verdict, why = fut.result()
            print(f"{verdict:8} {m[0]}  {why}", flush=True)
            bad += verdict != "KILLED"
    print(f"mutants: {len(todo)} run of {len(MUTANTS)} defined, {bad} not killed")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
