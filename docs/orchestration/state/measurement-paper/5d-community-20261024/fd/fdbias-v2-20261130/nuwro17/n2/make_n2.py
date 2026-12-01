"""Build N2's job script and submit remote from their templates, filling every pin from its record (never typed).

  python3 -I -B make_n2.py <git ref holding the #1574 inventory>    (run from this directory, inside the repository)

TB_PIN   <- ../../probe-c/out-nuwro-20261130/v17_01/tarball.sha256 (probe-c run 1's recorded tarball sha)
FLUX_PIN <- docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl at <ref>, the entry
            whose path ends /3d-unfolding/genie/flux_mefhc_numu_nuwro.root (it must be hashed and ok)
SHIM_PINS <- 3d-unfolding/genie/pg_pins.json at <ref>, compat_libs.libs.<name>.sha256 (the build's record of the shim)
JOB_PIN  <- sha256 of the filled n2-job.sh, embedded in submit-remote.sh with the job script itself
Writes n2-job.sh and submit-remote.sh here; prints the three pins and the two output shas.
"""
import hashlib, json, re, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ref = sys.argv[1]
tb = (HERE / "../../probe-c/out-nuwro-20261130/v17_01/tarball.sha256").read_text().split()[0]
inv = subprocess.run(["git", "show", f"{ref}:docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/inventory.jsonl"],
                     capture_output=True, text=True, check=True, cwd=HERE).stdout
hits = [json.loads(l) for l in inv.splitlines() if l.strip() and json.loads(l).get("path", "").endswith(
    "/3d-unfolding/genie/flux_mefhc_numu_nuwro.root")]
assert len(hits) == 1 and hits[0].get("ok") is True and hits[0].get("hashed") is True, hits
flux = hits[0]["sha256"]
pins = json.loads(subprocess.run(["git", "show", f"{ref}:3d-unfolding/genie/pg_pins.json"], capture_output=True,
                                 text=True, check=True, cwd=HERE).stdout)["compat_libs"]["libs"]
assert {"libssl.so.10", "libcrypto.so.10"} <= set(pins), sorted(pins)
shim = " ".join(f"{k}={pins[k]['sha256']}" for k in sorted(pins))
for v in (tb, flux, *(pins[k]["sha256"] for k in pins)):
    assert re.fullmatch(r"[0-9a-f]{64}", v), v
job = (HERE / "n2-job.template.sh").read_text()
assert job.count("__TB_PIN__") == 1 and job.count("__FLUX_PIN__") == 1 and job.count("__SHIM_PINS__") == 1
job = job.replace("__TB_PIN__", tb).replace("__FLUX_PIN__", flux).replace("__SHIM_PINS__", shim)
assert job.endswith("\n") and not job.endswith("\n\n") and "\0" not in job
assert "N2_JOB_EOF" not in job
(HERE / "n2-job.sh").write_text(job)
jp = hashlib.sha256(job.encode()).hexdigest()
sub = (HERE / "submit-remote.template.sh").read_text()
assert sub.count("__JOB__\n") == 1 and sub.count("__JOB_PIN__") == 1
sub = sub.replace("__JOB_PIN__", jp).replace("__JOB__\n", job)
(HERE / "submit-remote.sh").write_text(sub)
print(f"TB_PIN {tb}\nFLUX_PIN {flux} (inventory at {ref})\nSHIM_PINS {shim} (pg_pins.json at {ref})\nJOB_PIN {jp}")
for f in ("n2-job.sh", "submit-remote.sh"):
    print(f"{hashlib.sha256((HERE / f).read_bytes()).hexdigest()}  {f}")
