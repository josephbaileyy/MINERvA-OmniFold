"""Independent read-only checks of LR's 139 model-spread PR 1 inputs (fs4-readout, director pull-forward 12-18).
Run from the repo root of a detached checkout at LR's head. Prints one line per check: PASS/FAIL/REFUSED + detail."""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path

REPO = Path.cwd()
E = REPO / "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207"
D = E / "model-spread-139-20261218"
CV = E / "class-verifier-20261209"
ROSTER = D / "rosters/model-spread-139.tsv"
INPUTS = D / "ms139-inputs.json"
T135 = E / "model-spread-b-20261211/tables/model-spread.json"
ROSTER_SHA = "eb57f824e6513c7af886072c1f892d8f51deb1ac65b7e67c1357ebf21ef478de"
INPUTS_SHA = "1d83247709485026ea64c2b2e2e30507749d3483dfd69cc3db577a2f57fc7ee9"
PREFIX = sys.argv[1] if len(sys.argv) > 1 else "/pscratch/sd/j/josephrb/"

sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
sys.path.insert(0, str(CV))
import ensemble_common as ec          # noqa: E402
import ens_capture                    # noqa: E402
import class_verify_roster139 as r139  # noqa: E402

res = []
def out(name, verdict, detail=""):
    res.append((name, verdict)); print(f"{verdict:8s} {name}: {detail}")

# 0. pins
rr = ROSTER.read_bytes(); ir = INPUTS.read_bytes()
out("pin roster sha256", "PASS" if hashlib.sha256(rr).hexdigest() == ROSTER_SHA else "FAIL", hashlib.sha256(rr).hexdigest()[:16])
out("pin inputs sha256", "PASS" if hashlib.sha256(ir).hexdigest() == INPUTS_SHA else "FAIL", hashlib.sha256(ir).hexdigest()[:16])

# 1. the real CLI, as LR expects: a refusal. Dummy manifest/root/report in scratch (never written: refusal is first).
scr = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("/tmp")
(scr / "code.json").write_text(json.dumps({"x": "2" * 64}))
p = subprocess.run([sys.executable, "-I", "-B", str(CV / "class_verify_roster139.py"), "--class", "model spread",
                    "--manifest", str(scr / "nomanifest.tsv"), "--expect-manifest-sha256", "0" * 64,
                    "--root", str(scr / "noroot"), "--roster-139", str(ROSTER), "--expect-roster-sha256", ROSTER_SHA,
                    "--definition", "139", "--expect-input-manifest-sha256", INPUTS_SHA,
                    "--report", str(scr / "cv-report.json"), "--kind", "B", "--input-manifest", str(INPUTS),
                    "--expect-validation-sha256", "1" * 64, "--expect-code-sha256", str(scr / "code.json")],
                   capture_output=True, text=True, cwd=str(REPO))
msg = (p.stdout + p.stderr).strip().splitlines()
want_refusal = "the manifest" in (p.stdout + p.stderr)
out("CLI --kind B, no manifest yet: refuses only at the manifest read", "PASS" if p.returncode == 2 and want_refusal else "FAIL",
    f"rc={p.returncode} | " + " | ".join(msg[-2:])[:400])

# 2. second refusal reason, reached directly: roster_139 (C-PINS read + rows + saved-reference rule)
a = argparse.Namespace(roster_139=str(ROSTER), expect_roster_sha256=ROSTER_SHA, definition="139", klass="model spread")
release = r139.v.pinned(r139.v.ROSTER, r139.v.ROSTER_SHA, "the release roster")
try:
    raw = r139.read_tracked(ROSTER, ROSTER_SHA)
    out("C-PINS roster at its tracked blob (read_tracked)", "PASS", "one stage-0 index entry, blob = bytes")
except r139.Refused as exc:
    out("C-PINS roster at its tracked blob (read_tracked)", "FAIL", str(exc)); raw = rr
try:
    members = r139.roster_rows_139(raw, "139", "model spread")
    out("roster form + one row per (def,writer,stem) (roster_row x rows)", "PASS", f"{len(members)} members: {sorted(members)}")
except r139.Refused as exc:
    out("roster form (roster_row)", "FAIL", str(exc)); members = {}
saved = sorted({f"{s}.npz" for s in r139.roster_stems(raw)} & r139.release_names(release))
out("release-roster overlap (stems shared with the 135 release; (B) keeps 135 stems by ruling)", "INFO",
    f"{len(saved)}/{len(members)} stems are 135 release products: {saved}")
try:
    r139.roster_139(a, release, "B")
    out("roster_139() end to end", "PASS", "")
except r139.Refused as exc:
    out("roster_139() end to end", "REFUSED", str(exc)[:300])
print("   kind of 'model spread' in the declaration:", r139.v.KIND.get("model spread"))

# 3. input manifest: ensemble_common.input_manifest(raw, "139") + check_receipts
try:
    entries = ec.input_manifest(ir, "139")
    out("input_manifest(raw,'139')", "PASS", f"{len(entries)} entries")
except Exception as exc:
    out("input_manifest(raw,'139')", "FAIL", f"{type(exc).__name__}: {exc}"); entries = []
try:
    rc = ec.check_receipts(entries, REPO)
    out("check_receipts (receipt tracked + contains sha)", "PASS", str(rc)[:300])
except Exception as exc:
    out("check_receipts", "FAIL", f"{type(exc).__name__}: {exc}")
# independent re-do of check_receipts' rule: each receipt tracked and its text contains the sha
for e in json.loads(ir)["inputs"]:
    tr = subprocess.run(["git", "ls-files", "--error-unmatch", e["receipt"]], cwd=REPO, capture_output=True).returncode == 0
    has = e["sha256"] in (REPO / e["receipt"]).read_text(errors="replace") if tr else False
    out(f"receipt (indep) {e['name'].split('/')[-1]}", "PASS" if tr and has else "FAIL", f"tracked={tr} sha-in-text={has}")

# 4. task_argv_sha256: 135 table writer argv with --npz/--bkg/--ratio (+ pins) swapped for the manifest's 139 entries
t = json.loads(T135.read_bytes())
byname = {e["name"]: e for e in json.loads(ir)["inputs"]}
npz = [e for n, e in byname.items() if n.endswith("of_inputs_5d_v2.npz")]
bkg = [e for n, e in byname.items() if n.endswith("bkg_dump.npz")]
assert len(npz) == 1 and len(bkg) == 1
rows = {line.split("\t")[3]: line.split("\t")[4] for line in rr.decode().split("\n")[2:] if line.count("\t") == 4}
for att in t["attempts"]:
    cmd = att["cmd"]; w = cmd[cmd.index("--") + 1:]
    stem = att["product"][:-4]
    def swap(flag, pinflag, entry):
        i = w.index(flag); j = w.index(pinflag)
        w[i + 1] = PREFIX + entry["name"]; w[j + 1] = entry["sha256"]
    ratio_name = Path(w[w.index("--ratio") + 1]).name
    rat = [e for n, e in byname.items() if n.endswith(f"/ratios/L-5D-PV/{ratio_name}")]
    if len(rat) != 1:
        out(f"argv {stem}", "FAIL", f"no unique 139 ratio for {ratio_name}"); continue
    swap("--npz", "--expect-npz-sha256", npz[0]); swap("--bkg", "--expect-bkg-sha256", bkg[0])
    swap("--ratio", "--expect-ratio-sha256", rat[0])
    got = ens_capture.argv_sha256(w)
    want = rows.get(stem)
    out(f"task_argv_sha256 {stem}", "PASS" if got == want else "FAIL", f"got {got[:16]} roster {str(want)[:16]}")
extra = set(rows) - {a["product"][:-4] for a in t["attempts"]}
out("roster stems == 135 table products", "PASS" if not extra and len(rows) == len(t["attempts"]) else "FAIL",
    f"roster {len(rows)}, table {len(t['attempts'])}, extra {sorted(extra)}")
print("SUMMARY", {v: sum(1 for _, x in res if x == v) for v in sorted({x for _, x in res})})
