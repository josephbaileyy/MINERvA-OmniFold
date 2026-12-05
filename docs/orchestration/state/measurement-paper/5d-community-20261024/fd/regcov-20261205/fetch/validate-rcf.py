"""REGCOV fetch, local validator (run by connect-rcf.sh as `python3 -I -B -S validate-rcf.py <OUT>`).

Judges OUT/stream.out (the remote's stdout) and OUT/stream.err strictly, and prints exactly one line:
    transcript=<VALID|INVALID> verdict=<PASS|FAIL|NONE> remote-python=<M.m|NONE>
VALID: the stream is exactly BEGIN, one record per index 0..31 in order (FILE with its declared bytes, or SKIP), END,
then EOF; or BEGIN, ABORT, EOF. PASS: VALID, 32 FILE records, each payload's sha256 equal to its header's and to its
pin, and stream.err empty. Only on PASS are the 32 files written, under OUT/files/<basename>. Anything else writes
nothing. Exit 0 after any judgement line (the connector reads the line); 1 only on a usage or I/O failure.
"""
import hashlib
import os
import re
import sys

PINS = [
    ("fb5cc6798b97b5902ad8f0fecbc49990271f7772f98d3063c1dc8596340e680c",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b-_j-.npz"),
    ("7db0348bfcbbd785cb2c04a30b38a057eea12da02eb7a01837474366f9576599",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b21_j121.npz"),
    ("a11edc6de2060ccd5f48c74ef758b230f65d67640e412b1d9fe1a343feb92b12",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b22_j122.npz"),
    ("f00f06f62b272d6c687b7ceadc91f40dc5f855319c10e77f2632f31237ffe738",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b23_j123.npz"),
    ("3880a8d2ee88755188179dbc9391fbb7d93dbbdc94ab304c46c0303794717ace",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b24_j124.npz"),
    ("a6f8af08038f21712eeea3fe7a48e1cda450ae30babfbe725d7e5b7e215485c7",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b25_j125.npz"),
    ("404c4e6c66117664211eeede77f1ba9ad949d16426aceafcd9fdbeae6eb6d84c",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b26_j126.npz"),
    ("70c829463b04cf75ad9cda305e1bb814e6df7f9fb345952c5731157cb263c3c1",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b27_j127.npz"),
    ("1f6d154b24440d58b3394c1f79792f76c5785852f553d6519373b9527a1fcdd2",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b28_j128.npz"),
    ("da70fbf26c97fef2d5cffbbe532ea64057100528712d4ad79e752a7e5e178024",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b29_j129.npz"),
    ("0d2a3af4dfc318e8f378126746abd7551a9a55246d113011ed762546f9c85b12",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b30_j130.npz"),
    ("44a08f5a14340f0cfb891383086307d38493305e7b26fa778e229df8d6f832f2",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b31_j131.npz"),
    ("76a81df926a70f9faf02b5b08544e6e93ac3acbb9089abbd9daa538b4c8ab4aa",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b32_j132.npz"),
    ("22a221b21f8e4abd95403bd3e67de4573fdde30ec8843745d2d111f5fff88d2b",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b33_j133.npz"),
    ("6731b9904210d5678d0a68a82bb9d1e130260b57255f02af25c3542e919608cc",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b34_j134.npz"),
    ("d355d64ab89612df6035cf713979246e0f229c72609d7c1fb6028967c91b1959",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b35_j135.npz"),
    ("926717b1c3d9f4c963b9bf29474ab76ca1702d48e034ea9aced042e455bb654b",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b36_j136.npz"),
    ("520ad9a035e83af9520f914c2091a335a39e2a58f5c594d443f4266a6b2a9bd0",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b37_j137.npz"),
    ("505606c9d835c72e9eb305ba7410715d8993809391934d474137dcd2aebac435",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b38_j138.npz"),
    ("0de1136168653f6a59ff925f8fb18e29e4c0125c63939e4b4245168d2411436d",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b39_j139.npz"),
    ("a9f1cb036a96cf9631f223cc09956c91344a054dafc7e415a7bbd1ed17f39107",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b40_j140.npz"),
    ("7e030f31294289ba8b1754d9c94c5cff764ee2e4c95c83b59737d9b61ae9bcd4",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b41_j141.npz"),
    ("20e6e943c04b87d380adff00abe730bb0f9355ee6514eed6f992bf79fe7d87b5",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b42_j142.npz"),
    ("747e66270856325a2bdcf09b5745cb079f774bb9b3a512ebf696a6cbcf153c61",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b43_j143.npz"),
    ("e788e4c38806335f96207b1b36ce7890b3b1821605eae78fc5a4c936cd0ab0dd",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b44_j144.npz"),
    ("fe8580fee044a5e2a72c63fc679330f29bf7d39c53590f5e0391188e18472f2c",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b45_j145.npz"),
    ("f9520fd8d021d01ae7aa7519313b75d00f822908c13e9adced644451179aae1b",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b46_j146.npz"),
    ("e2849560fe49b5aa1bb5a5962f7530e83f653f81cf2a4b6b597bc48fc8d83639",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b47_j147.npz"),
    ("9ff1bc4a8d37ae10afe28cf16bd649f4d2653afc628a9d9e01a901cca5155e44",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b48_j148.npz"),
    ("6a9d5ab50a479c6a03ad120585cb3f6b137b678fd41a76011adbc992d1c5170b",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b49_j149.npz"),
    ("6bd047f06b8bfb0cce2d5f8ecae130a07d8046ffe30dad05b290da1310cfa9f9",
     "/pscratch/sd/j/josephrb/s5p-20260926/runs/s2/num/data/data_b50_j150.npz"),
    ("bf7bd27873427d4b1ff9864403b895529931f113440acec3daa28479f958466c",
     "/pscratch/sd/j/josephrb/s5p-20260926/gen5d/mnvtune_v1_xsec5d.npz"),
]
N = len(PINS)
MAX_BYTES = 8 * 1024 * 1024
BEGIN = re.compile(rb"RCF BEGIN py=(\d+)\.(\d+) n=(\d+)\n")
FILE = re.compile(rb"RCF FILE (\d+) (\d+) ([0-9a-f]{64})\n")
SKIP = re.compile(rb"RCF SKIP (\d+) ([a-z0-9-]{1,40})\n")
ABORT = re.compile(rb"RCF ABORT ([a-zA-Z0-9_-]{1,40})\n")
END = b"RCF END\n"


def line_at(buf, pos):
    j = buf.find(b"\n", pos, pos + 200)
    if j < 0:
        return None, pos
    return buf[pos:j + 1], j + 1


def judge(stream, err):
    """(transcript, verdict, python, payloads) for the raw bytes; payloads only on PASS."""
    line, pos = line_at(stream, 0)
    m = BEGIN.fullmatch(line or b"")
    if not m or int(m.group(3)) != N:
        return "INVALID", "NONE", "NONE", None
    py = (int(m.group(1)), int(m.group(2)))
    pys = "%d.%d" % py
    if py < (3, 6):
        return "INVALID", "NONE", "NONE", None
    line, p2 = line_at(stream, pos)
    if line is not None and ABORT.fullmatch(line):
        return ("VALID", "FAIL", pys, None) if p2 == len(stream) else ("INVALID", "NONE", "NONE", None)
    payloads, ok = [], True
    for i in range(N):
        line, pos = line_at(stream, pos)
        if line is None:
            return "INVALID", "NONE", "NONE", None
        mf, ms = FILE.fullmatch(line), SKIP.fullmatch(line)
        if mf and int(mf.group(1)) == i:
            size = int(mf.group(2))
            if size > MAX_BYTES or pos + size + 1 > len(stream) or stream[pos + size:pos + size + 1] != b"\n":
                return "INVALID", "NONE", "NONE", None
            data = stream[pos:pos + size]
            pos += size + 1
            h = hashlib.sha256(data).hexdigest()
            if h != mf.group(3).decode() or h != PINS[i][0]:
                ok = False
            payloads.append(data)
        elif ms and int(ms.group(1)) == i:
            ok = False
            payloads.append(None)
        else:
            return "INVALID", "NONE", "NONE", None
    if stream[pos:] != END:
        return "INVALID", "NONE", "NONE", None
    if not ok or err != b"":
        return "VALID", "FAIL", pys, None
    return "VALID", "PASS", pys, payloads


def main(argv):
    if len(argv) != 2 or not os.path.isdir(argv[1]):
        print("transcript=INVALID verdict=NONE remote-python=NONE")
        return 1
    out = argv[1]
    try:
        with open(os.path.join(out, "stream.out"), "rb") as f:
            stream = f.read(N * (MAX_BYTES + 200) + 4096)
        with open(os.path.join(out, "stream.err"), "rb") as f:
            err = f.read(1 << 16)
    except OSError:
        print("transcript=INVALID verdict=NONE remote-python=NONE")
        return 1
    t, v, py, payloads = judge(stream, err)
    if v == "PASS":
        d = os.path.join(out, "files")
        os.mkdir(d, 0o700)
        for (want, path), data in zip(PINS, payloads):
            name = path.rsplit("/", 1)[1]
            fd = os.open(os.path.join(d, name), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "wb") as f:
                f.write(data)
            with open(os.path.join(d, name), "rb") as f:
                if hashlib.sha256(f.read()).hexdigest() != want:
                    print("transcript=INVALID verdict=NONE remote-python=NONE")
                    return 1
    print("transcript=%s verdict=%s remote-python=%s" % (t, v, py))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
