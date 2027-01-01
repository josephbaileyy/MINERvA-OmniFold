"""Deliberate faults in the handling of the protected flux file (launch/job.sh, py/private_params.py): test_job.py Flux Passes has to fail for each."""
import os, shutil, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
D = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
J, Y = "launch/job.sh", "py/private_params.py"
M = [(J, " MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data ", " MPARAMFILES=$OWN/data "), (J, " MPARAMFILESROOT=$OWN MPARAMFILES=$OWN/data ", " MPARAMFILESROOT=$OWN "),
     (J, '[ "$MPARAMFILESROOT" = "$OWN" ] && [ "$MPARAMFILES" = "$OWN/data" ]', '[ "$MPARAMFILES" = "$OWN/data" ]'),
     (J, '[ "$MPARAMFILESROOT" = "$OWN" ] && [ "$MPARAMFILES" = "$OWN/data" ]', '[ "$MPARAMFILESROOT" = "$OWN" ]'),
     (J, 'flux check || stop "the protected flux file" ', "true "), (J, '[ ! -e "$PW/flux-times.json" ] || flux check; ', ""),
     (J, ' && [ "${MPARAMFILES:-$PARAMS/data}" -ef "$PARAMS/data" ]', ""), (J, 'flux make || stop "no private parameter folder"', "flux make"),
     (Y, "os.O_RDONLY | os.O_NOATIME", "os.O_RDONLY"), (Y, "    if hashlib.sha256(raw).hexdigest() != want:", "    if False:"),
     (Y, "    if now != json.loads(record.read_text()):", "    if False:"), (Y, "    if hashlib.sha256((to / FLUX).read_bytes()).hexdigest() != want:", "    if False:"),
     (Y, "    with open(to / FLUX, \"xb\") as fh:\n        fh.write(raw)", "    (to / FLUX).symlink_to(original / FLUX)")]


def one(m):
    d = tempfile.mkdtemp()
    try:
        for x in ("py", "test", "launch", "src"):
            shutil.copytree(f"{D}/{x}", f"{d}/{x}")
        text = open(f"{D}/{m[0]}").read()
        assert text.count(m[1]) == 1, (text.count(m[1]), m[1])
        open(f"{d}/{m[0]}", "w").write(text.replace(m[1], m[2]))
        return subprocess.run(["nice", "-n", "19", sys.executable, "-B", "-W", "ignore", f"{d}/test/test_job.py", "Flux", "Passes", "-f"], capture_output=True).returncode != 0
    finally:
        shutil.rmtree(d)


with ThreadPoolExecutor(6) as e:
    R = list(e.map(one, M))
print(sum(R), "of", len(R), "faults caught")
for m, r in zip(M, R):
    if not r:
        print("NOT CAUGHT:", m)
sys.exit(not all(R))
