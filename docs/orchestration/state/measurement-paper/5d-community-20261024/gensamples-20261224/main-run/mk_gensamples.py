#!/usr/bin/env python3
"""Write the main run's submit_remote.sh and connect_gensamples.sh, or check them: the measuring job's (../measure) with the changes listed here, nothing else.

    python3 -B mk_gensamples.py --repo <a clone with the commits> [--check]
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
MEASURE = "docs/orchestration/state/measurement-paper/5d-community-20261024/gensamples-20261224/measure/"
OLD = {"submit_remote.sh": "49678f1b", "connect_gensize.sh": "27524448f3b95b9c2b37452e988d632e1f20e20a3e0d7f8c4b6d07cdd55c40fd"}  # the bytes that ran on 29 December
AT = "ab74ae94181bcf4f53cc53b86ee46e3f7a8013fd"  # the commit they ran from
PIN = "404e637096d63844aa21c306e6c6d85a058cf4ac"  # the commit with the programs; it reaches main with this package's own merge
FILES = """setup_salloc_env.sh
3d-unfolding/genie/nuwro_to_flat_5d.C
3d-unfolding/genie/setup_genie.sh
3d-unfolding/genie/setup_nuwro.sh
3d-unfolding/genie/larger_samples/inputs.sha256
3d-unfolding/genie/larger_samples/plan.tsv
3d-unfolding/genie/larger_samples/plan_pieces.py
3d-unfolding/genie/larger_samples/sbatch_gensamples.sh
3d-unfolding/genie/larger_samples/test_fill_sums.py
3d-unfolding/genie/larger_samples/test_gensamples.py
2d-unfolding/unfold_2d_omnifold_unbinned.py
3d-unfolding/genie/gen5d_flux_reweight.py
3d-unfolding/genie/gen5d_flux_supplement.py
3d-unfolding/genie/gen_to_xsec5d.py
3d-unfolding/genie/gen_to_xsec_eavailW.py
3d-unfolding/genie/genie_to_xsec3d.py
3d-unfolding/genie/gibuu_to_xsec3d.py
3d-unfolding/genie/gibuu_to_xsec_eavailW.py
3d-unfolding/genie/gst_reader.py
3d-unfolding/genie/larger_samples/compare_today.py
3d-unfolding/genie/larger_samples/fill_sums.py
3d-unfolding/genie/larger_samples/slice_flux.py
3d-unfolding/unfold_3d_omnifold_unbinned.py
3d-unfolding/xsec_3d.py
measurement-paper/phase1/mp3b/mp3b_build.py
measurement-paper/phase1/mp3c/mp3c_build.py
measurement-paper/phase1/mp3c/mp3c_card.py
measurement-paper/phase1/mp3c/mp3c_probe.py
measurement-paper/phase1/mp5/mp5_genie.py
nd-unfolding/fd_gencmp_kin.py
nd-unfolding/fd_gencmp_rebuild.py
nd-unfolding/s5p_stage1_inspect.py
docs/orchestration/state/measurement-paper/5d-community-20261024/fd/gencmp/receipts/d_card.sh
docs/orchestration/state/v2-5d-20261222/flux-tail-20261223/flux_phi_t.json"""
POOLS = "$P/measurement-paper/phase1/mp5/run/pool"
SPLINES = "/global/cfs/cdirs/m3246/josephrb/genie-splines-copy-20261229T084428Z/gxspl_CH.xml.gz"  # the permanent copy: NERSC may delete the table on scratch


def sha(b):
    return hashlib.sha256(b).hexdigest()


def edit(text, *pairs):
    for old, new in pairs:
        if text.count(old) != 1:
            raise SystemExit(f"{old!r} occurs {text.count(old)} times, not once")
        text = text.replace(old, new)
    return text


def before(repo, name):
    b = subprocess.run(["git", "-C", repo, "cat-file", "blob", f"{AT}:{MEASURE}{name}"], capture_output=True, check=True).stdout
    if not sha(b).startswith(OLD[name]):
        raise SystemExit(f"{name} is not the one that ran")
    return b.decode()


def submit(repo):
    t = before(repo, "submit_remote.sh")
    t = edit(t, (re.search(r'\nFILES="[^"]*"\n', t)[0], f'\nFILES="{FILES}"\n'), (re.search(r"\nC=[0-9a-f]{40} .*\n", t)[0], f"\nC={PIN}         # the programs, their tests and the list of processes\n"),
             ("# The measuring job for larger GENIE and NuWro samples: the login step, sent on stdin as `bash -s submit`. Derived from prior-norm-20261223/launch.",
              "# The larger GENIE and NuWro samples: the login step, sent on stdin as `bash -s submit`. Written by mk_gensamples.py from ../measure/submit_remote.sh."),
             ("clone at the merge commit, checked; the input's size", "clone at a fixed commit, checked; the inputs' sizes"), ("# CPU node, 0:30)", "# CPU node, 3:00)"),
             ("J=gensize; ACC=m5425; TL=00:30:00; NODE_H=0.5", "J=gensamples; ACC=m5425; TL=03:00:00; NODE_H=3.0"),
             ("as in the plan; it needs far less, because the events stay in the node's memory", "far more than it needs, because the events stay in the node's memory"),
             ("MAX_KIB=19756849561; MAX_INODES=9200000            # the director's limits on scratch, this run included", "MAX_KIB=19864223744; MAX_INODES=9200000            # the director's limits on scratch for the larger samples (18.5 TiB), this run included"),
             ('INPUTS="$P/MINERvA-OmniFold/3d-unfolding/genie/gxspl_CH.xml.gz"', f'POOLS={POOLS}\nSPLINES={SPLINES}\nINPUTS="$SPLINES $POOLS/pool_b0.npy $POOLS/pool_b1.npy $POOLS/pool_b2.npy $POOLS/pool_b3.npy $POOLS/pool_b4.npy $POOLS/pool_b5.npy"'),
             ("--licenses=scratch ", "--licenses=scratch,cfs "),
             ("larger_samples/test_gensize.py:6;", "larger_samples/test_gensamples.py:13 larger_samples/test_fill_sums.py:10;"),
             ("larger_samples/sbatch_gensize.sh\" \"$W\"", "larger_samples/sbatch_gensamples.sh\" \"$W\""))
    return edit(t, ('FENCE="cov2d gensize"', 'FENCE="cov2d gensamples"'), ("ONE held job (gensize,", "ONE held job (gensamples,"), ("PW=$P/gensize-$(date", "PW=$P/gensamples-$(date"),
                ('compgen -G "$P/gensize-*/run/log"', 'compgen -G "$P/gensamples-*/run/log"')).replace("gensize-test.", "gensamples-test.").encode()


def connect(repo, sub):
    t = before(repo, "connect_gensize.sh")
    t = edit(t, ("Time and memory of larger GENIE and NuWro samples", "The larger GENIE and NuWro samples"), ("/ens-build-data/gensize\n", "/ens-build-data/gensamples\n"),
             ("# by mk_gensize.py from", "# by mk_gensamples.py from"), ("fetch prints its logs. The", "fetch prints its logs and files. The"))
    t = re.sub(r"gensize(?!\.py)", "gensamples", t)
    for var, body in (("SL_SHA", sub), ("SF_SHA", (HERE / "fetch_remote.sh").read_bytes())):
        t = edit(t, (re.search(rf"\n{var}=[0-9a-f]{{64}}\n", t)[0], f"\n{var}={sha(body)}\n"))
    return t.encode()


def main(argv):
    if len(argv) not in (2, 3) or argv[0] != "--repo" or argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_gensamples.py --repo <clone> [--check]")
    sub = submit(argv[1])
    bad = 0
    for name, body in (("submit_remote.sh", sub), ("connect_gensamples.sh", connect(argv[1], sub))):
        p = HERE / name
        if argv[2:]:
            same = p.is_file() and p.read_bytes() == body
            bad += not same
            print("OK" if same else "DIFFERS", name, sha(body))
        else:
            p.write_bytes(body)
            p.chmod(0o755)
            print("wrote", name, sha(body))
    return int(bad > 0)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
