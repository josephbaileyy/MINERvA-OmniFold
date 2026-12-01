"""Build N2c's five launch files from N2b's reviewed bytes and two committed records, every pin filled by command.

  python3 -I -B make_n2c.py        (run from this directory)

N2c is the last attempt under the director's cap (rulings of 2026-12-01). Against N2b it changes only:
  - the names: fdbias_n2c, $NS/run-n2c, n2c-job.sh, connect-n2c-*.sh, the N2c headers;
  - SHIM_PINS gains libpcre.so.0 <- out-n2b-fetch-20261201/listing.out, the sha256 N2b's pre-flight printed for the
    shim's libpcre.so.0 (README-whitelisted; it failed in N2b only for lacking a pin);
  - the job makes $RUN/compat/ holding exactly ONE symlink, liblzma.so.0 -> the SL6 container's
    usr/lib64/liblzma.so.0.0.0, whose sha256 must equal LZMA_PIN <- out-n2cdiag-20261201/listing.out; the dir is
    appended LAST to LD_LIBRARY_PATH; the pre-flight accepts from it exactly liblzma.so.0 at LZMA_PIN, and any other
    name resolving there is OUT-OF-POLICY (so compat cannot supply a system name: ld.so searches every
    LD_LIBRARY_PATH entry before /lib64 and /usr/lib64, and the pre-flight models that order);
  - the fetch also lists run-n2c/compat.
Each replacement must match exactly the stated number of times. Prints the pins and the five output shas.
"""
import hashlib, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()
C = "/cvmfs/minerva.opensciencegrid.org/minerva/containers/sl6_fnal_python3"


def rep(text, pairs, what):
    for old, new, n in pairs:
        assert text.count(old) == n, (what, old[:80], text.count(old), n)
        text = text.replace(old, new)
    return text


b_lst = (HERE / "out-n2b-fetch-20261201/listing.out").read_text()
pcre = re.findall(r"^  SHIM libpcre\.so\.0 readlink \S+ sha256 ([0-9a-f]{64}) pin none$", b_lst, re.M)
assert len(pcre) == 1, pcre
d_lst = (HERE / "out-n2cdiag-20261201/listing.out").read_text()
lz = re.findall(rf"^--- \S+ \S+ \S+ \S+ \d+ .+ {re.escape(C)}/usr/lib64/liblzma\.so\.0\.0\.0\n    readlink -f {re.escape(C)}/usr/lib64/liblzma\.so\.0\.0\.0\n    sha256 ([0-9a-f]{{64}})$", d_lst, re.M)
assert len(lz) == 1, lz
dbc = re.findall(r"^DBC_PIN=([0-9a-f]{64})$", (HERE / "submit-remote-n2b.sh").read_text(), re.M)
assert len(dbc) == 1, dbc
pcre, lz, dbc = pcre[0], lz[0], dbc[0]

job = rep((HERE / "n2b-job.sh").read_text(), [
    ("#SBATCH -J fdbias_n2b\n", "#SBATCH -J fdbias_n2c\n", 1),
    ("# FDBIAS V3-early, NuWro 17.01 N2b (N2 again, with $NS/products/.upsfiles/dbconfig in place; the director's N2b\n"
     "# rulings of 2026-12-01; N2's text follows unchanged): a RUNNABILITY test only, the first\n",
     "# FDBIAS V3-early, NuWro 17.01 N2c (the LAST attempt under the director's cap; N2b plus a pinned libpcre.so.0 and a\n"
     "# job-private $RUN/compat holding only liblzma.so.0; N2's text follows otherwise unchanged): a RUNNABILITY test only, the first\n", 1),
    ("RUN=$NS/run-n2b\n", "RUN=$NS/run-n2c\n", 1),
    ("UPS=/cvmfs/larsoft.opensciencegrid.org/products\n",
     f"UPS=/cvmfs/larsoft.opensciencegrid.org/products\nCLZMA={C}/usr/lib64/liblzma.so.0.0.0\n", 1),
    ("  SHIM=$FDBIAS_N2_TEST_ROOT/home/.genie_compatlibs; UPS=$FDBIAS_N2_TEST_ROOT/cvmfs\n",
     "  SHIM=$FDBIAS_N2_TEST_ROOT/home/.genie_compatlibs; UPS=$FDBIAS_N2_TEST_ROOT/cvmfs\n"
     "  CLZMA=$FDBIAS_N2_TEST_ROOT/container/usr/lib64/liblzma.so.0.0.0\n", 1),
    ('SHIM_PINS="libcrypto.so.10=', f'SHIM_PINS="libpcre.so.0={pcre} libcrypto.so.10=', 1),
    ("WHITE='", f"LZMA_PIN={lz}\nCOMPAT=$RUN/compat\nWHITE='", 1),
    ('[ "$s" = 0 ] && [ -n "${NUWRO_FQ_DIR:-}" ] && [ -f "$NUWRO_FQ_DIR/bin/nuwro" ] || done_with OTHER-FAIL 6 "UPS setup of nuwro v17_01 failed"\n',
     '[ "$s" = 0 ] && [ -n "${NUWRO_FQ_DIR:-}" ] && [ -f "$NUWRO_FQ_DIR/bin/nuwro" ] || done_with OTHER-FAIL 6 "UPS setup of nuwro v17_01 failed"\n'
     '# 2c. N2c: the job-private compat dir (the director\'s ruling): exactly one symlink, liblzma.so.0, to the SL6 container\'s\n'
     '#     liblzma (NEEDed by UPS\'s 2.6-2.12 libCore.so; in no system dir; N2c-diag), its target pinned, the dir appended\n'
     '#     LAST. mkdir (not -p) refuses a dir that already exists. Nothing is written outside $RUN.\n'
     'got=$(sha256sum "$CLZMA" 2>/dev/null | cut -d\' \' -f1)\n'
     'echo "container liblzma sha256 ${got:-none} (pin $LZMA_PIN)" | tee -a "$RUN/gates.txt"\n'
     '[ -n "$got" ] && [ "$got" = "$LZMA_PIN" ] || done_with OTHER-FAIL 6 "the container liblzma is not its pin"\n'
     'mkdir "$COMPAT" && ln -s "$CLZMA" "$COMPAT/liblzma.so.0" || done_with OTHER-FAIL 6 "could not make $COMPAT"\n'
     '[ "$(ls -A "$COMPAT")" = liblzma.so.0 ] || done_with OTHER-FAIL 6 "$COMPAT does not hold exactly liblzma.so.0"\n'
     'export LD_LIBRARY_PATH="$LD_LIBRARY_PATH:$COMPAT"\n'
     'echo "LD_LIBRARY_PATH (with compat, last)=$LD_LIBRARY_PATH" | tee -a "$RUN/env.txt"\n', 1),
    ('      k=$(timeout 60 file -L "$hit" 2>&1 | head -n 1)\n',
     '      if [ "$hd" = "$COMPAT" ]; then   # N2c: compat may supply exactly liblzma.so.0, at its pin\n'
     '        [ "$lib" = liblzma.so.0 ] || { echo "OUT-OF-POLICY $lib <- $par -> $hit (compat holds only liblzma.so.0)"; bad="$bad $lib(OUT-OF-POLICY)"; continue; }\n'
     '        sh=$(sha256sum "$hit" 2>/dev/null | cut -d\' \' -f1)\n'
     '        echo "  COMPAT $lib readlink $(readlink "$hit" 2>&1 | head -n 1) sha256 ${sh:-none} pin $LZMA_PIN"\n'
     '        [ "$sh" = "$LZMA_PIN" ] || { echo "COMPAT-PIN $lib <- $par -> $hit"; bad="$bad $lib(COMPAT-PIN)"; continue; }\n'
     '      fi\n'
     '      k=$(timeout 60 file -L "$hit" 2>&1 | head -n 1)\n', 1),
], "n2b-job.sh")
assert job.endswith("\n") and not job.endswith("\n\n") and "\0" not in job and "N2_JOB_EOF" not in job
(HERE / "n2c-job.sh").write_text(job)
jp = sha(job.encode())

tpl = rep((HERE / "submit-remote-n2b.template.sh").read_text(), [
    ("# FDBIAS N2b, connect 1 of 2 (SUBMIT): fed to `bash -s` on one Perlmutter login node by connect-n2b-submit.sh. N2 again\n",
     "# FDBIAS N2c (the LAST attempt; N2b's submit with N2c's names; the dbconfig is already in place from N2b and is\n"
     "# accepted only as exactly the pinned file), connect 1 of 2 (SUBMIT): fed to `bash -s` by connect-n2c-submit.sh. N2 again\n", 1),
    ("run-n2b", "run-n2c", 4),
    ("fdbias_n2b", "fdbias_n2c", 2),
    ("n2b-job.sh", "n2c-job.sh", 4),
    ("(N2b is single-use)", "(N2c is single-use)", 1),
    ("N2b ends here", "N2c ends here", 1),
    ("N2b ends there", "N2c ends there", 1),
], "submit template")
sub = rep(tpl, [("__JOB_PIN__", jp, 1), ("__DBC_PIN__", dbc, 1), ("__JOB__\n", job, 1)], "submit fill")
(HERE / "submit-remote-n2c.sh").write_text(sub)

fet = rep((HERE / "fetch-remote-n2b.sh").read_text(), [
    ("# FDBIAS N2b, connect 2 of 2 (FETCH): fed to `bash -s` on one Perlmutter login node by connect-n2b-fetch.sh.",
     "# FDBIAS N2c, connect 2 of 2 (FETCH): fed to `bash -s` on one Perlmutter login node by connect-n2c-fetch.sh.", 1),
    ("fdbias_n2b", "fdbias_n2c", 6),
    ("RUN=$NS/run-n2b\n", "RUN=$NS/run-n2c\n", 1),
    ('echo "== run-n2b/ files"', 'echo "== run-n2c/ files"', 1),
    (" nuwro.log.tail n2b-job.sh; do", " nuwro.log.tail n2c-job.sh; do", 1),
    ('echo "== run-n2b/home symlinks"; ls -la "$RUN/home" "$RUN/home/bin" 2>&1 | head -n 20',
     'echo "== run-n2c/home and compat symlinks"; ls -la "$RUN/home" "$RUN/home/bin" "$RUN/compat" 2>&1 | head -n 30', 1),
], "fetch-remote-n2b.sh")
(HERE / "fetch-remote-n2c.sh").write_text(fet)

outs = {"n2c-job.sh": job, "submit-remote-n2c.sh": sub, "fetch-remote-n2c.sh": fet}
for k in ("submit", "fetch"):
    src = (HERE / f"connect-n2b-{k}.sh").read_text()
    b = re.findall(r"^BOUND=([0-9a-f]{64})$", src, re.M)
    assert len(b) == 1, b
    pairs = [(f"BOUND={b[0]}\n", f"BOUND={sha(outs[f'{k}-remote-n2c.sh'].encode())}\n", 1),
             (f"{k}-remote-n2b.sh", f"{k}-remote-n2c.sh", src.count(f"{k}-remote-n2b.sh")),
             (f"connect-n2b-{k}.sh", f"connect-n2c-{k}.sh", src.count(f"connect-n2b-{k}.sh")),
             ("FDBIAS V3-early NuWro 17.01 N2b,", "FDBIAS V3-early NuWro 17.01 N2c,", 1),
             (f"N2B-{k.upper()}-EXIT", f"N2C-{k.upper()}-EXIT", 1)]
    if k == "submit":
        pairs.append(("writes $NS/run-n2b/ and submits", "writes $NS/run-n2c/ and submits", 1))
    assert src.count(f"{k}-remote-n2b.sh") >= 2
    c = rep(src, pairs, f"connect-n2b-{k}.sh")
    (HERE / f"connect-n2c-{k}.sh").write_text(c)
    outs[f"connect-n2c-{k}.sh"] = c

print(f"JOB_PIN {jp}\nDBC_PIN {dbc} (submit-remote-n2b.sh)\nPCRE_PIN {pcre} (out-n2b-fetch-20261201/listing.out)\n"
      f"LZMA_PIN {lz} (out-n2cdiag-20261201/listing.out)")
for f in outs:
    print(f"{sha((HERE / f).read_bytes())}  {f}")
