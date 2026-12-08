"""The staging package's read, write, list and HPSS set for cov2d's fence, one line per path, in cov2d's shape:
    <connect#> <host: dtn01|saul> <op: READ|LSTAT|LIST|WRITE|HPSS-GET> <exact path or HPSS path> <source of the path>
generated from tables/stage-tables.json and the three scripts' constants (no other input).
Run: python3 -I make_fence_paths.py > fence-paths.txt   (the test checks the file is current)"""
import json, os, re

HERE = os.path.dirname(os.path.abspath(__file__))
T = json.load(open(os.path.join(HERE, "tables", "stage-tables.json")))
S, CFS = T["S"], T["cfs"]
TB = "tables/stage-tables.json@" + T["commit"][:12]
PY_L = "/global/homes/j/josephrb/.conda/envs/root_6_28"
HOME = "/global/homes/j/josephrb"


def launcher_cmds():
    src = open(os.path.join(HERE, "connect_ensemble_stage.sh")).read()
    py = re.search(r"^PY_L=(\S+)$", src, re.M).group(1)
    out = {}
    for k in "ABC":
        v = re.search(r"^RCMD_%s=(['\"])(.*)\1$" % k, src, re.M).group(2)
        out[k] = v.replace("$PY_L", py)
    return out


def main():
    L = []
    add = lambda c, h, op, p, src: L.append("%s %s %s %s %s" % (c, h, op, p, src))
    cmd = launcher_cmds()
    print("# remote commands, exactly as connect_ensemble_stage.sh sends them (the script is on stdin):")
    print("#   1 dtn01.nersc.gov %s" % cmd["A"])
    print("#   2 saul.nersc.gov %s" % cmd["B"])
    print("#   3 saul.nersc.gov %s" % cmd["C"])
    print("# lookup-only ancestors (lstat/realpath by path, never listed): every proper ancestor of each path below")
    for c, h in (("1", "dtn01"), ("2", "saul"), ("3", "saul")):
        add(c, h, "LSTAT", S, "stage scripts S (realpath, namespace check)")
    add("1", "dtn01", "READ", "/proc/self/mountinfo", "stage_bank_dtn.py lift_check (the mount holding CFS must be gpfs and not covered by a later mount; before any CFS path)")
    add("1", "dtn01", "LSTAT", CFS, "stage_bank_dtn.py CFS (directory, own realpath)")
    for n, size, sha, kind in T["bank"]:
        add("1", "dtn01", "READ", CFS + "/" + n, TB + " bank (%s; set-3 copied line)" % kind)
    for d in (S, S + "/bank", S + "/.partial"):
        add("1", "dtn01", "WRITE", d + "/", "stage_bank_dtn.py own_dir (mkdir if absent)")
    add("1", "dtn01", "WRITE", S + "/.partial/<name>.<host>.<pid>", "stage_bank_dtn.py stage_one (O_EXCL; 701 names)")
    add("1", "dtn01", "READ", S + "/.partial/<name>.<host>.<pid>", "stage_bank_dtn.py rehash (own partials)")
    for n, size, sha, kind in T["bank"]:
        add("1", "dtn01", "WRITE", S + "/bank/" + n, TB + " bank (os.link of the verified partial)")
    add("1", "dtn01", "LIST", S + "/bank", "stage_bank_dtn.py end check (own directory)")
    add("1", "dtn01", "LIST", S + "/.partial", "stage_bank_dtn.py end check (own directory)")
    add("1", "dtn01", "READ", "/usr/bin/python3 and its stdlib; /usr/bin/timeout, /usr/bin/env, /usr/bin/nice; the login "
        "shell's dotfiles", "launcher RCMD_A")
    for k, spec in sorted(T["tars"].items()):
        add("2", "saul", "HPSS-GET", spec["hpss"], "%s tars.%s (size %d from %s)" % (TB, k, spec["size"], spec["source"]))
        add("2", "saul", "WRITE", S + "/.tape/" + os.path.basename(spec["hpss"]) + ".part.<host>.<pid>", "hsi get target")
        add("2", "saul", "WRITE", S + "/.tape/" + os.path.basename(spec["hpss"]), "os.link of the size-checked part")
        add("2", "saul", "READ", S + "/.tape/" + os.path.basename(spec["hpss"]), "tarfile: every member header listed")
    for r in T["tape"]:
        add("2", "saul", "READ", "tar:%s member %s" % (r["tar"], r["member"]), TB + " tape (%s)" % r["source"])
        add("2", "saul", "WRITE", r["dest"], TB + " tape dest (via $S/.partial, os.link)")
    add("2", "saul", "WRITE", T["flux_text"]["dest"], "embedded committed blob " + T["flux_text"]["source"])
    dirs = sorted({os.path.dirname(r["dest"]) for r in T["tape"]} | {os.path.dirname(T["flux_text"]["dest"]),
                                                                    S + "/.tape", S + "/.partial"})
    for d in dirs:
        add("2", "saul", "WRITE", d + "/", "stage_tape_login.py own_dir (mkdir if absent)")
    add("2", "saul", "READ", "/usr/bin/hsi; %s/bin/python3 and its stdlib; %s dotfiles and the hsi token (~/.netrc)"
        % (PY_L, HOME), "launcher RCMD_B (login environment)")
    rows = ["bank/" + b[0] for b in T["bank"]] + [r["dest"][len(S) + 1:] for r in T["tape"]] \
        + [T["flux_text"]["dest"][len(S) + 1:]]
    for r in rows:
        add("3", "saul", "READ", S + "/" + r, TB + " (receipt)")
    want = sorted({"/".join(r.split("/")[:i]) for r in rows for i in range(1, len(r.split("/")))})
    for d in want:
        add("3", "saul", "LIST", S + "/" + d, "stage_receipt_login.py exactness (own directory)")
    for p in T["exist"]:
        add("3", "saul", "LSTAT", p, TB + " exist (F0 package README section 3; f0-tasks.tsv; row3-argv.jsonl)")
    add("3", "saul", "READ", "%s/bin/python3 and its stdlib; /usr/bin/timeout, env, nice" % PY_L, "launcher RCMD_C")
    print("\n".join(L))


main()
