"""tier3-design's seeds135 read (seeds135-read-checklist.md S1-S9): parse a COMMITTED fetch s.out, verify every FILE
section's bytes, and check the 80 member records and the 5 C-REPEAT records. Stdlib only; reads nothing on NERSC.

    python3 -I -B read_seeds135.py <s.out> <RELEASE-MANIFEST.tsv> <fix-files-ki113.json> <rel>=<path> ...

where each <rel>=<path> gives main's bytes of one wrapper file named in run.json's wrapper_code_sha256
(ensemble_common.py, ensemble_data.py, fixval/*.py; extracted with git show origin/main:nd-unfolding/ensemble/<rel>)."""
import hashlib, json, re, sys
from pathlib import Path

sout, manifest, fixfiles = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
wrapper = dict(a.split("=", 1) for a in sys.argv[4:])  # rel name -> local path of main's bytes
raw = sout.read_bytes()
# each FILE section is its header line, then exactly <bytes> bytes of the file (a file may itself hold "== " lines,
# as logs/login.log does), so sections are cut by the header's byte count, not by the next "== " line
hdr = re.compile(rb"^== FILE (\S+) sha256=([0-9a-f]{64}) bytes=(\d+)\n", re.M)
files, bad, pos = {}, [], 0
while (m := hdr.search(raw, pos)) is not None:
    n = int(m[3])
    body = raw[m.end():m.end() + n]
    files[m[1].decode()] = (m[2].decode(), n, body)
    if hashlib.sha256(body).hexdigest() != m[2].decode() or len(body) != n:
        bad.append(m[1].decode())
    pos = m.end() + n
print(f"FILES {len(files)} sections, {len(bad)} not reproducing their header digest/bytes: {bad[:5]}")

roster = sorted(r.split("\t")[4][:-4] for r in manifest.read_text().splitlines()[1:]
                if "C_seed" in r.split("\t")[0] and r.split("\t")[3] == "fine-grid unfold")
print(f"ROSTER C_seed x fine-grid unfold: {len(roster)} rows")
runs = {k.split("/")[2]: json.loads(v[2]) for k, v in files.items() if re.fullmatch(r"main/task-\d/[^/]+/run\.json", k)}
dones = {k.split("/")[2]: json.loads(v[2]) for k, v in files.items() if re.fullmatch(r"main/task-\d/[^/]+/ensemble_data\.done", k)}
bind = sum(d["products"].get("run.json") == files[k][0] and d["sha256sums_sha256"] == files[k.replace("run.json", "SHA256SUMS")][0]
           for m, d in dones.items() for k in files if k.endswith(f"/{m}/run.json"))
s1 = len(runs) == len(dones) == 80 and sorted(runs) == roster and bind == 80 and all(d.get("verdict") == "PASS" for d in dones.values())
print(f"S1 {'PASS' if s1 else 'FAIL'}: run.json {len(runs)}, done markers {len(dones)}, done PASS "
      f"{sum(d.get('verdict') == 'PASS' for d in dones.values())}, member set == roster {sorted(runs) == roster}, "
      f"markers binding run.json + SHA256SUMS digests {bind}")
fx_sha = hashlib.sha256(fixfiles.read_bytes()).hexdigest()
fx = json.loads(fixfiles.read_text())
arr = {}
for k, v in files.items():
    if re.fullmatch(r"main/task-\d/arrays-run\.json", k):
        arr.update(json.loads(v[2])["attempts"])
c = {s: 0 for s in "S2 S3 S4 S5 S6 S7 S8".split()}
fails = {s: [] for s in c}
main_wr = {k: hashlib.sha256(Path(p).read_bytes()).hexdigest() for k, p in wrapper.items()}
for m, r in sorted(runs.items()):
    a = arr.get(m, {}).get("argv", [])
    i = a.index("--fix-validation") if "--fix-validation" in a else -1
    ok2 = (i > 0 and a[i - 1].endswith("/fixval/ens_data_fix.py") and a[a.index("--writer") + 1] == "s5p_numerics"
           and r.get("writer") == "s5p_numerics" and r["controls"]["C-BIND"].get("kind") == "fix-validation")
    ok3 = (a[a.index("--expect-fix-files-sha256") + 1] == fx_sha and r["controls"]["C-BIND"]["fix"]["sha256"] == fx_sha
           and r["controls"]["C-BIND"]["fix"]["pr"] == 2116 and len(r["controls"]["C-BIND"]["fix"]["files"]) == 4
           and fx.get("schema") == "ensemble-fix-files/1")
    prod = [k for k in r["code"] if "/producer-a4fde1d9cae498d39161dd0478de95258db36c69/" not in k]
    ok4 = not prod and a[a.index("--producer-repo") + 1].endswith("producer-a4fde1d9cae498d39161dd0478de95258db36c69")
    cb = r["controls"]["C-BIND"]
    idn, pw = cb["row"]["identity"], cb["row"]["power"]
    ok5 = (cb["pass"] and cb["row"]["pass"] and idn["passes"] and idn["dtype"] == "float64" and idn["rtol"] == 1e-12
           and idn["fail_a"] == 0 and idn["fail_b"] == 0 and idn["fail_c0"] == 0 and pw["pass"]
           and pw["frac_fail_unfixed"] >= 0.5 and pw["min_frac"] == 0.5 and cb["completeness_check"]["pass"]
           and r["verdict"] == "PASS" and all(v.get("pass") for v in r["controls"].values()))
    wc = r["wrapper_code_sha256"]
    ok6 = (cb["captured_equals_remade"] and cb["captured_shape_equals_remade"] and cb["code_guard"]["mode"] == "fix-validation"
           and cb["code_guard"]["pass"] and cb["row"]["code_delta"]["pass"]
           and sum(k.startswith("fixval/") for k in wc) == 5)
    ok7 = set(wc) == set(main_wr) and all(wc[k] == main_wr[k] for k in wc)
    ok8 = r["definition"] == "135" and r["mode"] == "reproduction"
    for s, ok in zip(c, (ok2, ok3, ok4, ok5, ok6, ok7, ok8)):
        c[s] += bool(ok)
        if not ok:
            fails[s].append(m)
for s in c:
    print(f"{s} {c[s]}/{len(runs)} {'PASS' if c[s] == len(runs) == 80 else 'FAIL'} {fails[s][:4]}")
if fails["S7"]:
    r = runs[fails["S7"][0]]
    for k in sorted(set(r["wrapper_code_sha256"]) | set(main_wr)):
        print("   S7", k, r["wrapper_code_sha256"].get(k, "-")[:12], main_wr.get(k, "-")[:12])
txt = raw.decode(errors="replace")
print("S8 any '\"definition\": \"139\"':", txt.count('"definition": "139"'), "; definition 135 count:", txt.count('"definition": "135"'))
pc = set(re.findall(r'"producer_commit": "([0-9a-f]+)"', txt))
print("S4 producer_commit values in s.out:", pc)
reps = [json.loads(v[2]) for k, v in sorted(files.items()) if re.fullmatch(r"repeat/task-\d/arrays-run\.json", k)]
s9 = []
for rp in reps:
    for m, at in rp["c_repeat"]["attempts"].items():
        s9.append((m, at["pass"] and all(len(set(x)) == 1 for x in at["bitwise"].values()) and len(set(at["nodes"])) == 2
                   and all(p["pass"] for p in at["products"].values())))
print(f"S9 C-REPEAT {'PASS' if len(s9) == 5 and all(ok for _, ok in s9) else 'FAIL'}: {s9}")
print("MEMBERS", " ".join(sorted(runs)))
