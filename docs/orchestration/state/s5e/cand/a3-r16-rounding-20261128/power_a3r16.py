"""A3R16 power test: the whole chain on the synthetic fixture (remote reader -> tar -> verifier -> analysis), once clean
and then under three perturbations that a real defect could produce. Each perturbed run must refuse at the named
control and write nothing; the clean run must pass. Uses test_a3r16.Fixture; nothing connects anywhere.

run: python3 -I -B power_a3r16.py   (prints one line per case and "POWER OK 4" iff all four behave)
"""
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import test_a3r16 as T  # noqa: E402


def chain(fx, name, flip_boot=False):
    out = os.path.join(fx.root, name)
    os.mkdir(out)
    rc, err = T.run_remote(fx.src, os.path.join(out, "fetch.tar"))
    T.freeze_atimes(fx.src)
    if rc != 0:
        return f"remote rc {rc}: {err.strip().splitlines()[-1]}"
    if flip_boot:   # a bit flipped in transit: one member's bytes, rebuilt into the tar with the manifest unchanged
        T.Verify.rewrite(None, out, lambda m: m.update({"boot/boot_b77.npz": m["boot/boot_b77.npz"][:100]
                                                        + bytes([m["boot/boot_b77.npz"][100] ^ 1])
                                                        + m["boot/boot_b77.npz"][101:]}))
    pins = os.path.join(out, "pins.json")
    with open(pins, "w") as f:
        json.dump(fx.a3_json, f)
    r = subprocess.run([sys.executable, "-I", "-B", T.VERIFY, out, pins], stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    last = r.stdout.decode().strip().splitlines()[-1]
    if r.returncode != 0:
        return f"verify rc {r.returncode}: {last}"
    rec = os.path.join(fx.root, name + ".json")
    rc, text = fx.analyze(out, rec)
    exists = os.path.exists(rec)
    return f"analyze rc {rc}: {text.strip().splitlines()[-1][:160]}; record written: {exists}"


def main():
    fx = T.Fixture()
    results = []
    clean = chain(fx, "p-clean")
    results.append(("clean", clean, clean.startswith("analyze rc 0: A3R16 OK") and clean.endswith("record written: True")))
    csvp = os.path.join(fx.repo, "docs/orchestration/state/s5e/cand/a3-rounding-shifts-20261109/cluster/a3_rounding_shifts.csv")
    lines = fx.csv_text.splitlines(keepends=True)
    i, n, v = lines[146].rstrip("\n").split(",")
    lines[146] = "%s,%s,%r\n" % (i, n, float(v) * (1 + 1e-9))
    open(csvp, "w").write("".join(lines))
    fx.write_pins()
    r = chain(fx, "p-a3")
    results.append((f"committed A3 value {n} x (1 + 1e-9)", r, "C-A3" in r and r.endswith("record written: False")))
    open(csvp, "w").write(fx.csv_text)
    prodp = os.path.join(fx.repo, "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/with-vf/data-product/fd_data_product_vf.json")
    bad = json.loads(json.dumps(fx.product))
    bad["f"][14] *= 1 + 1e-9
    json.dump(bad, open(prodp, "w"))
    fx.write_pins()
    r = chain(fx, "p-central")
    results.append(("data-product f[R14] x (1 + 1e-9)", r, "C-CENTRAL" in r and r.endswith("record written: False")))
    json.dump(fx.product, open(prodp, "w"))
    fx.write_pins()
    r = chain(fx, "p-flip", flip_boot=True)
    results.append(("one bit of boot_b77.npz flipped after the remote manifest", r,
                    r.startswith("verify rc 9") and "remote manifest" in r))
    ok = 0
    for case, res, good in results:
        ok += good
        print(f"{'ok  ' if good else 'FAIL'} {case}: {res}")
    print(f"POWER {'OK' if ok == len(results) else 'FAIL'} {ok}")
    T.shutil.rmtree(fx.root, ignore_errors=True)
    return 0 if ok == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
