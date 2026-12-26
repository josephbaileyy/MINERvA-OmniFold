"""KI-108 (b): apply the form's reading rule to the read connect's s.out. Fixed before any output exists (eav139, 2026-12-24).

    python3 -I -B check_ki108.py s.out s0_cluster_hashes.txt base.out mod.out

SAME       the installed .so files are S0's: the same names, each at its recorded sha256
BINARIES   both S0 event-loop programs are at the md5 the MP-1 job logs (base.out, mod.out) recorded
RESOLVES   each program, with an empty environment, loads libMAT.so and libMAT-MINERvA.so from the installed folder
Exit 0: all three (KNOWN_ISSUES 108 can be closed). 1: at least one is NO. 2: a file is not complete, so nothing is said.
"""
import re
import sys

O = "/pscratch/sd/j/josephrb/MINERvA-OmniFold/MINERvA101/opt/lib"
B = "/pscratch/sd/j/josephrb/measurement-paper/phase1/mp1/s0/build/bld_%s/runEventLoopOmniFold"
KINDS = ("base", "mod")
LIBS = ("libMAT.so", "libMAT-MINERvA.so")


def judge(out, s0, base, mod):
    row = re.compile(rf"^([0-9a-f]{{64}})  {re.escape(O)}/(\S+\.so)$", re.M)
    want, got = ({n: h for h, n in row.findall(t)} for t in (s0, out))
    md5 = {}
    for v, log in zip(KINDS, (base, mod)):
        m = re.search(rf"bin={re.escape(B % v)} md5=([0-9a-f]{{32}})\b", log)
        if m:
            md5[v] = m.group(1)
    parts = re.split(r"^== BINARY (mod|base) .*$", out, flags=re.M)
    prog = dict(zip(parts[1::2], parts[2::2]))
    if (len(want) != 7 or len(md5) != 2 or set(prog) != set(KINDS) or "sha256sum rc=0" not in parts[0]
            or not re.search(r"^end=\S+$", out, re.M)
            or any(f"  {B % v}" not in t or "readelf rc=0" not in t or "ldd rc=" not in t for v, t in prog.items())):
        return 2, ["INCOMPLETE: a part of the output is missing or a command failed"]
    diff = sorted(n for n in set(want) | set(got) if want.get(n) != got.get(n))
    say = [("SAME", not diff, f"differ: {diff}" if diff else "7 files at S0's sha256")]
    bad = [v for v in KINDS if f"{md5[v]}  {B % v}" not in prog[v].splitlines()]
    say.append(("BINARIES", not bad, f"another md5: {bad}" if bad else "both at the recorded md5"))
    miss = [f"{v}:{n}" for v in KINDS for n in LIBS
            if not re.search(rf"^\s*{re.escape(n)} => {re.escape(O)}/{re.escape(n)} \(", prog[v], re.M)]
    say.append(("RESOLVES", not miss, f"not from the installed folder: {miss}" if miss else "both libraries, both programs"))
    return int(not all(ok for _, ok, _ in say)), [f"{k} {'YES' if ok else 'NO'}: {why}" for k, ok, why in say]


if __name__ == "__main__":
    rc, lines = judge(*(open(p).read() for p in sys.argv[1:5]))
    print("\n".join(lines))
    sys.exit(rc)
