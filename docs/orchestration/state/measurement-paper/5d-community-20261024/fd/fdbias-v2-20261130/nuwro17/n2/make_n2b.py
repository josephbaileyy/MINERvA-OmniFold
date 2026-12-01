"""Build N2b's five launch files from N2's reviewed bytes and the N2-diag record, every pin filled by command.

  python3 -I -B make_n2b.py        (run from this directory)

n2b-job.sh            <- n2-job.sh (N2's filled, pinned job; its TB/FLUX/SHIM pins carry over) with exactly three
                         changes: the job name fdbias_n2b, RUN=$NS/run-n2b, and the header's first line
submit-remote-n2b.sh  <- submit-remote-n2b.template.sh with JOB_PIN (sha256 of n2b-job.sh), the job embedded, and
                         DBC_PIN <- out-n2diag-20261201/listing.out, the sha256 printed for CVMFS's .upsfiles/dbconfig
fetch-remote-n2b.sh   <- fetch-remote.sh with the job name, run dir and job-script name changed
connect-n2b-submit.sh <- connect-n2-submit.sh with the names changed and BOUND = sha256 of submit-remote-n2b.sh
connect-n2b-fetch.sh  <- connect-n2-fetch.sh with the names changed and BOUND = sha256 of fetch-remote-n2b.sh
Each replacement must match exactly the stated number of times. Prints the pins and the five output shas.
"""
import hashlib, re
from pathlib import Path

HERE = Path(__file__).resolve().parent
sha = lambda b: hashlib.sha256(b).hexdigest()


def rep(text, pairs, what):
    for old, new, n in pairs:
        assert text.count(old) == n, (what, old, text.count(old), n)
        text = text.replace(old, new)
    return text


L = "/cvmfs/larsoft.opensciencegrid.org/products"
lst = (HERE / "out-n2diag-20261201/listing.out").read_text()
m = re.findall(rf"^--- {re.escape(L)}/\.upsfiles/dbconfig sha256 ([0-9a-f]{{64}})$", lst, re.M)
assert len(m) == 1, m
dbc = m[0]

job = rep((HERE / "n2-job.sh").read_text(), [
    ("#SBATCH -J fdbias_n2\n", "#SBATCH -J fdbias_n2b\n", 1),
    ("# FDBIAS V3-early, NuWro 17.01 N2 (the director's GO and rulings of 2026-12-01): a RUNNABILITY test only, the first\n",
     "# FDBIAS V3-early, NuWro 17.01 N2b (N2 again, with $NS/products/.upsfiles/dbconfig in place; the director's N2b\n"
     "# rulings of 2026-12-01; N2's text follows unchanged): a RUNNABILITY test only, the first\n", 1),
    ("RUN=$NS/run\n", "RUN=$NS/run-n2b\n", 1),
], "n2-job.sh")
assert job.endswith("\n") and not job.endswith("\n\n") and "\0" not in job and "N2_JOB_EOF" not in job
(HERE / "n2b-job.sh").write_text(job)
jp = sha(job.encode())

sub = (HERE / "submit-remote-n2b.template.sh").read_text()
sub = rep(sub, [("__JOB_PIN__", jp, 1), ("__DBC_PIN__", dbc, 1), ("__JOB__\n", job, 1)], "submit template")
(HERE / "submit-remote-n2b.sh").write_text(sub)

fet = rep((HERE / "fetch-remote.sh").read_text(), [
    ("# FDBIAS N2, connect 2 of 2 (FETCH): fed to `bash -s` on one Perlmutter login node by connect-n2-fetch.sh.",
     "# FDBIAS N2b, connect 2 of 2 (FETCH): fed to `bash -s` on one Perlmutter login node by connect-n2b-fetch.sh.", 1),
    ("single fdbias_n2 job", "single fdbias_n2b job", 1),
    ("RUN=$NS/run\n", "RUN=$NS/run-n2b\n", 1),
    ("--name fdbias_n2 ", "--name fdbias_n2b ", 1),
    ("'|fdbias_n2|'", "'|fdbias_n2b|'", 1),
    ("(fdbias_n2 since", "(fdbias_n2b since", 1),
    ("exactly one fdbias_n2 job", "exactly one fdbias_n2b job", 1),
    ('$2 == "fdbias_n2"', '$2 == "fdbias_n2b"', 1),
    ("echo \"== run/ files\"", "echo \"== run-n2b/ files\"", 1),
    (" nuwro.log.tail n2-job.sh; do", " nuwro.log.tail n2b-job.sh; do", 1),
    ("echo \"== run/home symlinks\"", "echo \"== run-n2b/home symlinks\"", 1),
], "fetch-remote.sh")
(HERE / "fetch-remote-n2b.sh").write_text(fet)

outs = {"n2b-job.sh": job, "submit-remote-n2b.sh": sub, "fetch-remote-n2b.sh": fet}
for k, remote in (("submit", "submit-remote-n2b.sh"), ("fetch", "fetch-remote-n2b.sh")):
    src = (HERE / f"connect-n2-{k}.sh").read_text()
    old_remote = f"{k}-remote.sh"
    b = re.findall(r"^BOUND=([0-9a-f]{64})$", src, re.M)
    assert len(b) == 1, b
    c = rep(src, [
        (f"BOUND={b[0]}\n", f"BOUND={sha(outs[remote].encode())}\n", 1),
        (old_remote, remote, src.count(old_remote)),
        (f"connect-n2-{k}.sh", f"connect-n2b-{k}.sh", src.count(f"connect-n2-{k}.sh")),
        ("FDBIAS V3-early NuWro 17.01 N2,", "FDBIAS V3-early NuWro 17.01 N2b,", 1),
        (f"N2-{k.upper()}-EXIT", f"N2B-{k.upper()}-EXIT", 1),
    ] + ([("(it writes $NS/run/ and submits one job;",
           "(it may write $NS/products/.upsfiles/dbconfig, writes $NS/run-n2b/ and submits one job;", 1)]
         if k == "submit" else []), f"connect-n2-{k}.sh")
    assert src.count(old_remote) >= 2
    (HERE / f"connect-n2b-{k}.sh").write_text(c)
    outs[f"connect-n2b-{k}.sh"] = c

print(f"JOB_PIN {jp}\nDBC_PIN {dbc} (out-n2diag-20261201/listing.out)")
for f in outs:
    print(f"{sha((HERE / f).read_bytes())}  {f}")
