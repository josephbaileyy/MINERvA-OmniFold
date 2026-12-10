"""cov2d fence for the PERIOD STAGE package (GO DIR-GO-PERIODSTAGE-20261210).
usage: fence_period.py REPO SPEC_COMMIT PROT ; exit 0 = CLEAR, 3 = NOT CLEAR. Last line 'RESULT: CLEAR' or 'RESULT: NOT CLEAR (...)'.
1. the spec at SPEC_COMMIT hashes to the GO's 44ac9a21..; its table's 3 (name, sha256, bytes) rows = the script's TABLE;
   its D = the script's D; its tape tar + member = the script's HPSS_TAR + MEMBER.
2. the driver pins the script's and meta_ls.sh's sha256 as they are now; RCMDs are the stated ones; token family PERIODSTAGE.
3. the script's sources are exactly check_ALL.json's files.lat_npz / files.lat_bkg paths at SPEC_COMMIT with the table's shas;
   TAR_BYTES/TAR_MD5 = the committed archive records (hsi-ls-after.txt, hashcreate-cpl.log.txt).
4. every absolute path literal in the script, meta_ls.sh and the driver's remote commands vs the 36 (EQUAL/UNDER/ABOVE);
   the only paths written are under $S (period-stage-20261210) and D; D and $S lie above/under no protected path.
5. the carried code is byte-identical to fs4-stage-nullsF/stage_nullsF_login.py (46583f54).
"""
import hashlib, json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__))
SPEC = "docs/orchestration/state/measurement-paper/5d-community-20261024/ensemble-20261207/final-members-20261210/PERIOD-STAGE-SPEC.md"
SPEC_SHA = "44ac9a21b74fe01681287580e51918ef00cd0c9c10e6f49c39767957725f85a9"
CHECK = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/receipts-ct/5b/run/inputs/check_ALL.json"
HL = "docs/orchestration/state/measurement-paper/5d-community-20261024/fd/retention-20261110/hpss-20261111/cluster/logs/"
NULLSF_SHA = "46583f5417c98931f355409c484133723177277d4fc59242e01d940433295258"
P = "/pscratch/sd/j/josephrb"
ROOTS = {"/pscratch", "/global", "/home", P, "/global/homes/j/josephrb", "/global/homes", "/home/j/josephrb"}
gates = []
def gate(m): gates.append(m); print("GATE:", m)
def rel(prot, p):
    return [(k, q) for q in prot for k in (("EQUAL",) if p == q else ("UNDER",) if p.startswith(q + "/") else
            ("ABOVE",) if q.startswith(p + "/") and p not in ROOTS else ())]
def blk(s, a, b):
    i = s.index(a); return s[i:s.index(b, i)]

def main(argv):
    if len(argv) != 4: print("RESULT: NOT CLEAR (usage)"); return 3
    repo, c, protf = argv[1:]
    def show(f):
        r = subprocess.run(["git", "-C", repo, "show", "%s:%s" % (c, f)], capture_output=True)
        if r.returncode: print("RESULT: NOT CLEAR (git show %s)" % f); sys.exit(3)
        return r.stdout
    prot = [l.strip().rstrip("/") for l in open(protf) if l.strip()]
    if len(prot) != 36: print("RESULT: NOT CLEAR (prot has %d lines)" % len(prot)); return 3
    print("spec commit", c, "| prot", hashlib.sha256(open(protf, "rb").read()).hexdigest()[:16], "(36)")
    src = open(os.path.join(HERE, "stage_periods_login.py")).read()
    meta = open(os.path.join(HERE, "meta_ls.sh")).read()
    drv = open(os.path.join(HERE, "period_stage_connect.sh")).read()
    # 1
    spec = show(SPEC)
    if hashlib.sha256(spec).hexdigest() != SPEC_SHA: gate("spec sha256 %s != GO's %s" % (hashlib.sha256(spec).hexdigest()[:16], SPEC_SHA[:16]))
    spec = spec.decode()
    rows = re.findall(r"^\| \d \| `([^`]+)` \| `([0-9a-f]{64})` \| ([0-9,]+) \|", spec, re.M)
    srows = [[n, int(b.replace(",", "")), h] for n, h, b in rows]
    ns = {}; exec(blk(src, "FILES = [", "MEMBER = "), {}, ns)
    if sorted(srows) != sorted(ns["FILES"]): gate("spec table %s != script FILES %s" % (srows, ns["FILES"]))
    print("1. spec table rows:", len(srows), "== script FILES" if sorted(srows) == sorted(ns["FILES"]) else "MISMATCH")
    sd = re.findall(r"`D = (/[^`]+)`", spec)
    cons = {}; exec(blk(src, "S = ", "HOOK = None"), {}, cons)
    if sd != [cons["D"]]: gate("spec D %s != script D %s" % (sd, cons["D"]))
    if "tape: `%s`, member `%s`" % (cons["HPSS_TAR"], re.search(r'MEMBER = "([^"]+)"', src).group(1)) not in spec:
        gate("spec tape tar/member != script HPSS_TAR/MEMBER")
    print("1. D", cons["D"], "| tape", cons["HPSS_TAR"])
    # 2
    for k, f in (("SCRIPT_SHA", "stage_periods_login.py"), ("META_SHA", "meta_ls.sh")):
        pin = re.findall(r"^%s=([0-9a-f]{64})$" % k, drv, re.M)
        got = hashlib.sha256(open(os.path.join(HERE, f), "rb").read()).hexdigest()
        if pin != [got]: gate("driver %s %s != %s now %s" % (k, pin, f, got[:16]))
    want_r = ["RCMD='exec timeout -k 10 900 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /usr/bin/python3 -I -B -S -'",
              "RCMD2='exec timeout -k 10 180 env -i PATH=/usr/bin:/bin LC_ALL=C nice -n 19 /bin/bash -s'"]
    if re.findall(r"^RCMD2?=.*$", drv, re.M) != want_r: gate("driver RCMD/RCMD2 changed")
    if "^ACK-COV2D-PERIODSTAGE-[0-9]{8}T[0-9]{6}Z$" not in drv: gate("driver token family")
    print("2. driver pins = current script/meta shas; RCMDs as stated")
    # 3
    ck = json.loads(show(CHECK))
    want_src = {os.path.basename(ck["files"]["lat_npz"][0]): ck["files"]["lat_npz"], os.path.basename(ck["files"]["lat_bkg"][0]): ck["files"]["lat_bkg"]}
    for n, b, h in ns["FILES"][:2]:
        path = cons["SRC"] + "/" + n
        if want_src.get(n) != [path, h]: gate("source %s %s != check_ALL.json %s" % (path, h[:16], want_src.get(n)))
    hl = show(HL + "hsi-ls-after.txt").decode(); hc = show(HL + "hashcreate-cpl.log.txt").decode()
    tb = re.search(r"TAR_BYTES, TAR_MD5 = (\d+), \"([0-9a-f]{32})\"", src)
    if not re.search(r"\s%s\s.*\scpl\.tar$" % tb.group(1), hl, re.M): gate("TAR_BYTES not the hsi-ls record")
    if not hc.startswith(tb.group(2) + " (md5) " + cons["HPSS_TAR"]): gate("TAR_MD5 not the hashcreate record")
    print("3. sources = check_ALL.json files.lat_npz/lat_bkg; tar %s B md5 %s = archive records" % (tb.group(1), tb.group(2)[:8]))
    # 4
    PATHRE = re.compile(r"(?:/pscratch|/global|/home)[^\s'\"`;|&<>(){}\[\],\\]*")
    lits = set()
    for t in (src, meta, "\n".join(re.findall(r"^RCMD2?=.*$", drv, re.M))):
        lits |= {x.rstrip("/.:") for x in PATHRE.findall(t)}
    for p in sorted(lits):
        r = rel(prot, p)
        if r: gate("literal %s %s" % (p, r))
    print("4. %d path literals, none vs the 36:" % len(lits), sorted(lits))
    if not (cons["S"] == P + "/period-stage-20261210" and cons["D"] == P + "/ensemble-stage-20261208/inputs-periods"):
        gate("S/D not the stated pair")
    writes = re.findall(r"os\.(mkdir|link|open|fchmod|unlink)\(([^)]*)\)", src)
    print("4. write calls:", sorted({w[0] + "(" + w[1].split(",")[0] + ")" for w in writes}))
    # 5
    nf = open(os.path.join(HERE, "../fs4-stage-nullsF/stage_nullsF_login.py")).read()
    if hashlib.sha256(nf.encode()).hexdigest() != NULLSF_SHA: gate("nullsF reference is not 46583f54")
    for a, b in (("class Stop", "def ns_check"), ("def own_dir", "# --- TABLE")):
        if blk(nf, a, b) != blk(src, a, b): gate("carried block %s differs" % a)
    if nf[nf.index("def run():"):].replace("FS4-STAGE-NULLSF", "PERIOD-STAGE") != src[src.index("def run():"):]: gate("run() differs")
    print("5. carried code byte-identical to 46583f54 (verdict word only)")
    print("RESULT: %s" % ("CLEAR" if not gates else "NOT CLEAR (%d finding(s))" % len(gates)))
    return 0 if not gates else 3

if __name__ == "__main__":
    try: rc = main(sys.argv)
    except SystemExit: raise
    except Exception as e: print("RESULT: NOT CLEAR (exception %s: %s)" % (type(e).__name__, e)); rc = 3
    sys.exit(rc)
