#!/usr/bin/env python3
"""Mutation driver for cov2d_protected_stream_hpss.template.sh: one exact-string replacement per mutant in a temporary
copy of the template (old string exactly once); the test builds from it (TEMPLATE=<copy>); KILLED iff the test fails.
The TestCommitted cases run against the committed script and list, so they never kill a template mutant by themselves.
Usage: python3 -I -B mutants_cov2d_protected_stream_hpss.py"""
import os, subprocess, sys, tempfile
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cov2d_protected_stream_hpss.template.sh")
TEST = os.path.join(HERE, "test_cov2d_protected_stream_hpss.py")
MUTANTS = [
    ("original opened without O_NOATIME", "fd = os.open(p, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(p, os.O_RDONLY | os.O_NOFOLLOW)"),
    ("original opened following links", "fd = os.open(p, os.O_RDONLY | NA | os.O_NOFOLLOW)", "fd = os.open(p, os.O_RDONLY | NA)"),
    ("atime not compared after the read", "if ident(st1) != ident(st0) or st1.st_atime_ns != st0.st_atime_ns:", "if ident(st1) != ident(st0):"),
    ("pass 1 size/mtime not checked", "st.st_size != size or st.st_mtime_ns != mtime or ", ""),
    ("pass 1 nlink not checked", " or st.st_nlink != 1:", ":"),
    ("pass 1 realpath not checked", "        if os.path.realpath(p) != p:\n", "        if False:\n"),
    ("pass 1 protected check dropped", "        if not any(under(p, q) for q in prot):\n", "        if False:\n"),
    ("pass 1 repeats allowed", "if p in seen or not p.startswith", "if not p.startswith"),
    ("pass 1 missing tolerated", '            bad.append("missing: " + p); continue', "            continue"),
    ("pass 1 refusal ignored", '|| bail "pass 1 refused (see hpss.log)"', "|| true"),
    ("list sha not checked", '[ "$got" = "$LIST_SHA" ] || bail', "true || bail"),
    ("protected list sha not checked", '[ "$s" = "$PROTECTED_SHA256" ] || bail', "true || bail"),
    ("existing lane accepted", 'for x in "$LANE" "$LANE.partial"; do [ ! -e "$x" ] && [ ! -L "$x" ] || bail "$x exists"; done\n', ""),
    ("quota not enforced", '[ $(( used + need )) -le "$quota" ] || bail', "true || bail"),
    ("existing name accepted", '0) bail "$H already holds an archive or pilot name";;', '0) echo ignored;;'),
    ("pilot failure ignored", '[ "$pr" -eq 0 ] || bail "the hsi put/get pilot failed (pilot.log)"', "true"),
    ("stream failure ignored", '[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ -s "$O/stream.sha256" ] || { echo "STOP: the stream or the put failed; the part name $TARP is left"; fin 1; }', "true"),
    ("hashverify ignored", '[ "$hc" -eq 0 ] && [ "$hv" -eq 0 ] || bad=1', "true"),
    ("read-back ignored", '[ "${ps[0]}" -eq 0 ] && [ "${ps[1]}" -eq 0 ] && [ "${ps[2]}" -eq 0 ] && [ "$trc" -eq 0 ] || bad=1', 'true'),
    ("read-back stream sha not compared", "ok = len(got) == len(man) and not bad and src.h.hexdigest() == want_stream", "ok = len(got) == len(man) and not bad"),
    ("final originals check ignored", '"$PY" -I -B -S "$O/stream.py" after "$O/list.json" "$O/protected.txt" "$O" > "$O/after.txt" 2>&1 || bad=1',
     '"$PY" -I -B -S "$O/stream.py" after "$O/list.json" "$O/protected.txt" "$O" > "$O/after.txt" 2>&1 || true'),
    ("after check skips atime", "if (s.st_atime_ns, s.st_size, s.st_mtime_ns, s.st_ino) != (int(m[3]), size, mtime, int(m[4])):",
     "if (s.st_size, s.st_mtime_ns, s.st_ino) != (size, mtime, int(m[4])):"),
    ("renamed despite a failed check", 'if [ "$bad" -eq 0 ]; then\n  if hsi -q "mv $TARP $TAR"', 'if true; then\n  if hsi -q "mv $TARP $TAR"'),
    ("standard-reader check ignored", '"$PY" -I -B -S "$O/stream.py" tvf "$O/list.json" "$O/protected.txt" "$O" > "$O/tvf-check.txt" 2>&1 || bad=1',
     '"$PY" -I -B -S "$O/stream.py" tvf "$O/list.json" "$O/protected.txt" "$O" > "$O/tvf-check.txt" 2>&1 || true'),
    ("standard-reader sizes not compared", 'want = [(m[2], int(m[1])) for m in man]', 'want = [(m[2], g[1]) for m, g in zip(man, got)]'),
    ("pilot not removed", '\nhsi -q "rm $PILOT" >> "$O/pilot.log" 2>&1; echo "pilot rm rc=$?" >> "$O/pilot.log"', ""),
]
EXPECTED = [
    ("read-back members not compared (redundant: the whole read-back stream is compared with the put stream's sha256)",
     "ok = len(got) == len(man) and not bad and src.h.hexdigest() == want_stream", "ok = len(got) == len(man) and src.h.hexdigest() == want_stream"),
    ("fstat not compared (a race between lstat and open)", "if ident(os.fstat(fd)) != ident(st0) or st0.st_size != size or st0.st_mtime_ns != mtime:",
     "if st0.st_size != size or st0.st_mtime_ns != mtime:"),
    ("short read tolerated (a file shrinking during the read; tarfile itself raises on EOF)", "            if h.n != size:\n", "            if False:\n"),
]
def run(src_text, td):
    m = os.path.join(td, "t.sh"); open(m, "w").write(src_text)
    return subprocess.run([sys.executable, "-I", "-B", TEST], env={**os.environ, "TEMPLATE": m}, capture_output=True, text=True).returncode
def main():
    src = open(SRC).read(); killed, bad = 0, []
    if subprocess.run([sys.executable, "-I", "-B", TEST], capture_output=True).returncode != 0:
        print("BASELINE FAILED"); return 2
    with tempfile.TemporaryDirectory() as td:
        for name, old, new in MUTANTS:
            if src.count(old) != 1:
                print("ERROR %s: occurs %d times" % (name, src.count(old))); bad.append(name); continue
            if run(src.replace(old, new), td) != 0:
                killed += 1; print("KILLED", name)
            else:
                print("SURVIVED", name); bad.append(name)
        for name, old, new in EXPECTED:
            if src.count(old) != 1:
                print("ERROR %s: occurs %d times" % (name, src.count(old))); bad.append(name); continue
            print("EXPECTED-%s %s" % ("KILLED" if run(src.replace(old, new), td) != 0 else "SURVIVOR", name))
    print("total %d killed %d; declared expected survivors %d" % (len(MUTANTS), killed, len(EXPECTED)))
    return 0 if not bad else 1
if __name__ == "__main__":
    sys.exit(main())
