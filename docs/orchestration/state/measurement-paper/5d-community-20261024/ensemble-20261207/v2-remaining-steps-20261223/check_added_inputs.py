"""Do C_resp's program and the run-period program accept the real files' form?   check_added_inputs.py REPO

The inputs files come from the real maker, and each program's own ``run`` goes through its real readers. Left out are the files that don't exist yet:
the converted assembly, C_resp and the 5A readout (an empty file stands in their place and isn't read). Each run is stopped after its last reader,
before anything is projected onto a cell. No value is printed."""
import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path
from unittest import mock

HERE, REPO = Path(__file__).resolve().parent, Path(sys.argv[1]).resolve()
sys.path[:0] = [str(REPO / "nd-unfolding")]
import v2_run_periods as vp  # noqa: E402

vc, bc = vp.vc, vp.vc.bc


class Done(Exception):
    """The last reader has returned."""


def products(argv):
    for v in bc.PRODUCTS:
        bc.load_product(bc.product_path(None, v), v)
    raise Done(f"{len(bc.PRODUCTS)} of 11 products, the members' table and the certified manifest accepted")


def after(f, says):
    def g(*a):
        r = f(*a)
        says.append(r)
        return r
    return g


def last(f, members, truths):
    def g(raw):
        f(raw)
        n = sum(len(x) for x in members[0][0].values())
        raise Done(f"{n} of 33 members with their verdict, reports, tables and roster, {len(truths[0][0])} of 3 truths and the exposure shares accepted")
    return g


def step(what, f):
    try:
        f()
        print(f"{what}: ran past its last reader")
    except Done as e:
        print(f"{what}: {e}", flush=True)
    except (SystemExit, Exception) as e:                        # a refusal's text could hold a value: only its kind and first words
        print(f"{what}: REFUSED, {type(e).__name__}, {' '.join(str(e).split()[:12])!r}", flush=True)


def main():
    with tempfile.TemporaryDirectory(dir=HERE) as t:
        t = Path(t)
        (t / "stand-in").write_bytes(b"")
        s, z = hashlib.sha256(b"").hexdigest(), "0" * 64

        def made(kind, *more):
            out = t / f"{kind}-inputs.json"
            got = subprocess.run([sys.executable, "-I", "-B", str(HERE / "mk_added_inputs.py"), kind, "--repo", str(REPO), "--out", str(out), "--assembly", str(t / "stand-in"), s,
                                  "--source-assembly-sha256", z, *more], capture_output=True, text=True)
            if got.returncode:
                raise SystemExit(f"the maker: {got.stderr.strip()[-150:]}")
            return out, got.stdout.strip()

        with mock.patch.object(vc, "check_assembly", lambda d, base: None):
            with mock.patch.object(bc, "main", products):
                step("C_resp", lambda: vc.run(*made("cresp"), t / "cresp"))
            m, u = [], []
            with mock.patch.object(vp.ct, "common", lambda *a: None), mock.patch.object(vp, "load_members", after(vp.load_members, m)), \
                    mock.patch.object(vp, "load_truths", after(vp.load_truths, u)), mock.patch.object(vp, "exposure_shares", last(vp.exposure_shares, m, u)):
                step("run-period block", lambda: vp.run(*made("periods", "--cresp", str(t / "stand-in"), s), t / "periods.json"))


if __name__ == "__main__":
    main()
