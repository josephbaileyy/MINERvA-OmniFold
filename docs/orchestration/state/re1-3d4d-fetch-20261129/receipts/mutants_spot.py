"""Spot check of hand-made guard mutants (not a full mutation run).

Each mutant is applied to a copy of this package in OUT_DIR/mN. When the mutant is in a helper the wrapper pins, the
wrapper's pin is updated to the mutated helper, so the mutant reaches its guard. Then the test class that holds the
mutant's named test runs, with RE1F_REPO naming this repository, because the copy lives outside it.

A mutant counts as KILLED only if both hold:
  - its named test reports FAIL;
  - the run reports no ERROR anywhere: a setup crash is not a kill.
Anything else is SURVIVED or BROKEN, and the harness then exits 1.

usage: python3 -I -B receipts/mutants_spot.py OUT_DIR   (run from the package directory; OUT_DIR must not exist)
"""
import hashlib
import os
import re
import shutil
import subprocess
import sys

S = sys.argv[1]
os.mkdir(S)
here = os.getcwd()
REPO = os.path.abspath(os.path.join(here, *[".."] * 4))
PINNED = {"re1f_remote.py": "REMOTE_SHA", "re1f_verify.py": "VERIFY_SHA", "re1f_fence.py": "FENCE_SHA"}
MUTS = [
    ("re1f_remote.py", "        if st2.st_atime_ns != st.st_atime_ns:\n", "        if False:\n",
     "Remote.test_atime_moved_during_the_read_refuses"),
    ("re1f_remote.py", "    if st.st_uid != uid:\n", "    if False:\n", "Remote.test_foreign_owner_refuses"),
    ("re1f_remote.py", "    flags = os.O_RDONLY | noatime | os.O_NOFOLLOW\n", "    flags = os.O_RDONLY | noatime\n",
     "Remote.test_every_open_uses_rdonly_noatime_nofollow"),
    ("re1f_remote.py", "    return (a.st_ino, a.st_dev, a.st_size, a.st_mtime_ns) == (b.st_ino, b.st_dev, b.st_size, b.st_mtime_ns)\n",
     "    return (a.st_dev, a.st_size, a.st_mtime_ns) == (b.st_dev, b.st_size, b.st_mtime_ns)\n",
     "Remote.test_inode_only_changed_during_the_fetch_refuses"),
    ("re1f_remote.py", "    return (a.st_ino, a.st_dev, a.st_size, a.st_mtime_ns) == (b.st_ino, b.st_dev, b.st_size, b.st_mtime_ns)\n",
     "    return (a.st_ino, a.st_dev, a.st_size) == (b.st_ino, b.st_dev, b.st_size)\n",
     "Remote.test_mtime_only_changed_during_the_fetch_refuses"),
    ("re1f_verify.py", "        if s != pins[n]:\n", "        if False:\n", "Verify.test_file_differing_from_its_pin_refuses"),
    ("re1f_verify.py", "        if not (is_hex64(a) and a == b):\n", "        if not is_hex64(a):\n",
     "Verify.test_sums_and_conversion_record_disagree_refuses"),
    ("re1f_verify.py", "        if r[\"atime_before\"] != r[\"atime_after\"]:\n", "        if False:\n",
     "Verify.test_atime_moved_refuses"),
    ("re1f_verify.py", "    tmp = os.path.join(out, f\"data.partial-{os.getpid()}\")\n", "    tmp = final\n",
     "Verify.test_a_write_that_fails_part_way_leaves_no_data_dir"),
    ("re1f_fetch.sh", '[ "$left" -gt 1800 ]', '[ "$left" -gt 600 ]', "Wrapper.test_cert_under_thirty_minutes_refuses"),
    ("re1f_fetch.sh", '&& [ "$hit" = 0 ] || refuse 5', '|| refuse 5', "Wrapper.test_fence_refuses_a_live_family_row_in_sacct"),
    ("re1f_fetch.sh", '[ "$qrc" -eq 0 ] || refuse 5', 'true || refuse 5', "Wrapper.test_fence_refuses_when_sacct_or_squeue_fails"),
    ("re1f_fetch.sh", 'mkdir "$OUT" || refuse 3', 'mkdir -p "$OUT" || refuse 3',
     "Wrapper.test_existing_out_dir_refuses_before_any_connect"),
    ("re1f_fetch.sh", 'git --no-replace-objects -C "$D" cat-file blob', 'git -C "$D" cat-file blob',
     "Wrapper.test_a_replace_ref_does_not_change_the_pins_written"),
    ("re1f_fetch.sh", '&& [ "$h" = "${PIN_BLOBS[$i]}" ] \\\n', '&& true \\\n',
     "Wrapper.test_a_pin_written_differently_from_its_blob_refuses"),
    ("re1f_fetch.sh", 'ck=$(TZ=UTC ssh-keygen -L -f "$CERT") || refuse 4 "ssh-keygen -L failed on $CERT"',
     'ck=$(TZ=UTC ssh-keygen -L -f "$CERT")', "Wrapper.test_ssh_keygen_failing_after_a_valid_line_refuses"),
    ("re1f_fetch.sh", '     -o IdentitiesOnly=yes -o "IdentityFile=$KEY"', '     -o "IdentityFile=$KEY"',
     "Wrapper.test_good_fetch_lands_verified_with_its_records"),
    ("re1f_fetch.sh", 'if hashlib.sha256(b).hexdigest() != sys.argv[2]:', 'if False:',
     "Static.test_the_sender_writes_only_the_hashed_bytes"),
    ("re1f_fetch.sh", '[ -z "$CLAIMED" ] || printf', 'true || printf', "Wrapper.test_connect_failure_refuses"),
    ("re1f_fetch.sh", 'nice -n 19 ionice -c 3 /usr/bin/python3 -I -B -', 'nice -n 19 /usr/bin/python3 -B -',
     "Wrapper.test_good_fetch_lands_verified_with_its_records"),
    ("re1f_fetch.sh", '[ "$sst" -eq 0 ] || refuse 3', 'true || refuse 3',
     "Wrapper.test_a_sender_refusal_stops_before_ssh"),
    ("re1f_fetch.sh", 'h=$(python3 -I -c "$BLOBID" "$f")', 'h=$(git --no-replace-objects -C "$D" hash-object --no-filters -- "$f")',
     "Wrapper.test_a_pin_written_differently_from_its_blob_refuses"),
    ("re1f_remote.py", "    return (a.st_ino, a.st_dev, a.st_size, a.st_mtime_ns) == (b.st_ino, b.st_dev, b.st_size, b.st_mtime_ns)\n",
     "    return (a.st_ino, a.st_size, a.st_mtime_ns) == (b.st_ino, b.st_size, b.st_mtime_ns)\n",
     "Remote.test_device_only_changed_during_the_fetch_refuses"),
]
bad = 0
for i, (f, a, b, test) in enumerate(MUTS):
    d = os.path.join(S, "m%d" % i)
    shutil.copytree(here, d, ignore=shutil.ignore_patterns("receipts", "__pycache__"))
    p = os.path.join(d, f)
    t = open(p).read()
    if t.count(a) != 1:
        print("m%d %s: the mutated text occurs %d times -> BROKEN" % (i, f, t.count(a)))
        bad += 1
        continue
    open(p, "w").write(t.replace(a, b))
    if f in PINNED:
        w = os.path.join(d, "re1f_fetch.sh")
        wt = open(w).read()
        old = [l for l in wt.splitlines() if l.startswith(PINNED[f] + "=")][0]
        open(w, "w").write(wt.replace(old, "%s=%s" % (PINNED[f], hashlib.sha256(open(p, "rb").read()).hexdigest())))
    cls = test.split(".")[0]
    r = subprocess.run([sys.executable, "-I", "-B", "-W", "ignore::ResourceWarning", "test_re1f.py", cls], cwd=d,
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=dict(os.environ, RE1F_REPO=REPO))
    out = r.stdout.decode()
    name = test.split(".")[1]
    named = re.search(r"^%s \(__main__\.%s\) \.\.\. (\w+)$" % (re.escape(name), re.escape(test)), out, re.M) \
        or re.search(r"^%s \(__main__\.%s\)\n.*?\.\.\. (\w+)$" % (re.escape(name), re.escape(test)), out, re.M | re.S)
    status = named.group(1) if named else "NOT-RUN"
    errors = "ERROR" in out.split("----------------------------------------------------------------------")[0] \
        or re.search(r"errors=\d+", out) is not None
    killed = status == "FAIL" and not errors
    bad += not killed
    tail = out.strip().splitlines()[-1]
    print("m%d %s %r -> %s (named %s: %s; %s)" % (i, f, a.strip()[:60], "KILLED" if killed else "SURVIVED/BROKEN",
                                                 test, status, tail))
print("killed %d of %d" % (len(MUTS) - bad, len(MUTS)))
sys.exit(0 if bad == 0 else 1)
