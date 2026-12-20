import subprocess, sys, os
C='connect_nersc_delete_real.sh'; src=open(C).read()
M=[
 ("no-squeue-gate", '[ "$qrc" = 0 ] && [ "$qn" = 0 ] || { echo "REMOTE REFUSED: live job or squeue failure, nothing deleted"; exit 5; }', 'true', "PLANTED LIVE JOB"),
 ("squeue-rc-ignored", '[ "$qrc" = 0 ] && [ "$qn" = 0 ]', '[ "$qn" = 0 ]', "squeue failing"),
 ("dry-added", '"$T/keep.txt" "$WANT_KEEP" > "$T/stdout"', '"$T/keep.txt" "$WANT_KEEP" --dry > "$T/stdout"', "no --dry"),
 ("no-stale-stamp", '[[ "$RSTAMP" > "$NOT_BEFORE" ]] || die', 'true || die', "name stamp before"),
 ("no-stale-mtime", '[ "$(stat -c %Y -- "$RECEIPT")" -gt "$nb_epoch" ] || die', 'true || die', "old mtime"),
 ("no-clear-check", "[ \"$(/usr/bin/grep -cx 'RESULT: CLEAR' \"$RECEIPT\")\" = 1 ] || die", 'true || die', "RESULT: CLEAR refuses"),
 ("no-list-sha", '[ "$(sha256sum < "$LISTF" | cut -d\' \' -f1)" = "$LIST_SHA" ] || die', 'true || die', "LIST-SHA MISMATCH"),
 ("no-pkgdir-check", '= "$RECEIPT" ] || die "the union receipt is not in the package dir"', '= "$RECEIPT" ] || true', "outside the package dir"),
 ("no-lock-gate", 'why=$(lock_why); [ "$why" = OK ] || die "$why"', 'true', "no window lock"),
 ("no-after-check", '[ "$(awk -F\'\\t\' \'NR > 1 && ($4 == "deleted" || $4 == "absent") && $3 == "0"\' "$OUTDIR/real-inodes.tsv" 2>/dev/null | wc -l)" = "$nlist" ] || ok=0', 'true', "still present after"),
 ("no-absent-check", "[ \"$(/usr/bin/grep -cx '== absent-after OK' \"$OUT\")\" = 1 ] || ok=0", 'true', "absent-after FAILED"),
 ("checkonly-ssh", 'if [ $CHECK = 1 ]; then', 'if false; then', "--check-only passes"),
 ("no-impossible", "/usr/bin/grep -qP '\\twould-delete$'", "false", "IMPOSSIBLE"),
 ("echo-squeue", 'qn=$(printf "%s" "$q" | grep -c .)', 'qn=$(printf "%s" "$q" | grep -c .); echo "$q"', "job text not in the OUT"),
]
bad=0
for name, a, b, want in M:
    if src.count(a)!=1: print("NOT-APPLIED", name, src.count(a)); bad=1; continue
    m='mut_'+name+'.sh'; open(m,'w').write(src.replace(a,b,1))
    r=subprocess.run(['bash','test_connect_nersc_delete_real.sh',os.path.abspath(m)],capture_output=True,text=True)
    fails=[l for l in r.stdout.splitlines() if l.startswith('FAIL')]
    killed=any(want in l for l in fails)
    print(("KILLED " if killed else "SURVIVED ")+name, "| fails:", len(fails), "| on own barrier:", killed)
    if not killed: bad=1
    os.remove(m)
sys.exit(bad)
