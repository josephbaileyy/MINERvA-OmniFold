"""The MODEL SPREAD (B) 139 package: the class ``model spread`` (6 members) re-bound to definition 139, reference-free
(DIR-RULING-MS139-VALIDATION-1218). It writes the 139 input manifest, the frozen 139 roster and, once the 135 run's
fetch receipt is committed, the class tables and the job files. It authorizes nothing: the smoke and the submit
each need their own director GO, naming the launcher's sha256 and the merge commit M, inside a cov2d window.

**The rows.** One per row of ``../model-spread-b-20261211/tables/model-spread.json`` (the 135 table, in its order,
same waves), each differing from it only in:
* the wrapper head: ``--definition 135 --code-reference <ref> --class "model spread"`` becomes ``--reference-free
  --definition 139`` with the eight reference-free options (ens_capture.RUN_USAGE). The class then comes from the
  frozen 139 roster, never --class;
* the writer argv's three inputs, each path and pin counted once: ``--npz`` and ``--bkg`` are the 139 inputs
  ``inputs-139.json`` pins (A1 ``eav139-b1-run2``, U-A lane 4), and the binding-2k ``config-139.json`` names the same
  two, at the same digests; ``--ratio`` is the 2k prep's ratio of the row's vertex, at its digest in the 2k fetch
  receipt (``products.sha256``, equal to ``products-remote.sha256``);
* the attempt and member name (``ms139_<x>``), the reads (those three inputs and the validation's two files), the
  committed inputs the runner re-hashes in W (the input manifest and the roster), and no tape reference.
The product, stop-file and repeat names, the producer (ee299e10) and the writer argv's other tokens are the 135
row's.

**The validation** (C-SAMECODE, ens_capture.samecode_guard): the 135 run's ``ms_genie_mec`` for the four data rows and
``ms_closure_nuwro`` for the two closures (the writer's role is ``closure`` exactly when ``--closure`` is given). The
director's ruling made the 135 model-spread run that validation. Its done marker and its rerun-check
(``PW/rerun/<attempt>.json``, written by the 135 fetch's RERUN-CHECK section) are read from the committed 135 submit
fetch receipt that ``validation-135.txt`` names (one line: the receipt directory, repository-relative). The done
marker's digest comes from the receipt's MANIFEST. The rerun-check's digest comes from its FILE section, whose bytes
must hash to that digest and agree with the MANIFEST row. The rerun-check must be a PASS ensemble-rerun/1 of exactly
the validation's product against its 135 reference. With no ``validation-135.txt`` the tables and the job files are
not written, and ``--check`` refuses if any of them exists: nothing in this package can launch until that receipt
is committed and the package regenerated (the director's two-PR design, 2026-12-18).

**The job files** come from ``../model-spread-b-20261211/make_ms.py``, loaded afresh, with its globals pointed here.
That is final-members' generator, which runs pilot-c's node code unchanged. Their names are the 135 package's; the
work dirs, job prefixes and receipt root are new. The fetch has no RERUN-CHECK, because a 139 row has no reference.

    python3 -I -B make_ms139.py [--check]
"""
import argparse
import copy
import hashlib
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
ENS = HERE.parent
REPO = HERE.parents[6]
REL = HERE.relative_to(REPO).as_posix()
MS_DIR = ENS / "model-spread-b-20261211"
NAME = REL.split("/")[-1]

DEF = "139"
CLASS = "model spread"
WRITER = "pvl_unfold"
PREFIX = "ms139_"
MS135_TABLE, MS135_SMOKE = MS_DIR / "tables/model-spread.json", MS_DIR / "tables/smoke-ms.json"
#: the 135 run's work dir (make_ms.MODES submit): the validation's files live there
PW135 = "/pscratch/sd/j/josephrb/ensemble-ms-20261212"
VALIDATION = {"data": "ms_genie_mec", "closure": "ms_closure_nuwro"}
VALIDATION_SOURCE = HERE / "validation-135.txt"

INPUTS139 = ENS / "inputs-139-20261211/inputs-139.json"
INPUTS139_SHA = "527d9cd223c5464cf30f7491bfce8520d98be5660af73967e66185e7bbc2db77"
CONFIG139 = REPO / "docs/orchestration/state/v2-20261130/eavail139/binding-2k/config-139.json"
STAGE = "/pscratch/sd/j/josephrb/"
NPZ_NAME = "eav139-b1-run2/out/of_inputs_5d_v2.npz"
BKG_NAME = "eav139-u1a/lane4/out/bkg/bkg_dump.npz"
RATIO_ROOT_NAME = "eav139-2k-pvl139-20261215/out/prep/ratios/L-5D-PV/"
RATIO_RECEIPT_REL = ("docs/orchestration/state/v2-20261130/eavail139/binding-2k/receipts/fetch-20261218T071243Z/"
                     "products.sha256")
RATIO_REMOTE_REL = RATIO_RECEIPT_REL.replace("products.sha256", "products-remote.sha256")

INPUT_MANIFEST = HERE / "ms139-inputs.json"
ROSTER139 = HERE / "rosters/model-spread-139.tsv"
TABLE, SMOKE = HERE / "tables/model-spread-139.json", HERE / "tables/smoke-ms139.json"
SMOKE_ROSTER = ("ms139_tune_v1", "ms139_closure_tune_v1")
MODES = {   # make_ms.MODES' layout (final-members'); the keys must stay submit and smoke
    "submit": ("enspilotn", "ensemble-ms139-20261218", None, "SUBMIT", "regular", "2.0", "01:00:00", ("smoke",)),
    "smoke": ("enspilotns", "ensemble-ms139-smoke-20261218", SMOKE_ROSTER, "SMOKE", "debug", "1.0", "00:30:00", ()),
}
OUTROOT = "/Users/josephbailey/lr-data/ensemble-ms139"
HEX64 = re.compile(r"[0-9a-f]{64}")


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def sha(b):
    return hashlib.sha256(b).hexdigest()


class Refused(Exception):
    pass


def git_blob(rel):
    """The bytes of ``rel`` at HEAD; the working-tree file must exist and equal them (no uncommitted input)."""
    r = subprocess.run(["git", "-C", str(REPO), "show", f"HEAD:{rel}"], capture_output=True)
    path = REPO / rel
    if r.returncode != 0 or not path.is_file() or path.is_symlink() or path.read_bytes() != r.stdout:
        raise Refused(f"{rel} is not a committed regular file equal to HEAD's blob")
    return r.stdout


def wrapper():
    """The wrapper's own modules (the roster digest is its argv_sha256; the manifest and roster forms its readers)."""
    sys.path.insert(0, str(REPO / "nd-unfolding/ensemble"))
    import ens_capture
    import ensemble_common
    return ens_capture, ensemble_common


# ----------------------------------------------------------------------------------------------- the 139 inputs

def inputs():
    """{role: (path, manifest entry)} for npz and bkg, and {vertex: (path, entry)} for the 2k ratios."""
    raw = git_blob(INPUTS139.relative_to(REPO).as_posix())
    if sha(raw) != INPUTS139_SHA:
        raise Refused(f"inputs-139.json is not {INPUTS139_SHA}")
    by = {e["name"]: e for e in json.loads(raw)["inputs"]}
    cfg = json.loads(git_blob(CONFIG139.relative_to(REPO).as_posix()))["rungs"]["L-5D-PV"]
    files = {}
    for role, name in (("npz", NPZ_NAME), ("bkg", BKG_NAME)):
        e = by.get(name)
        if e is None or cfg[role] != {"path": STAGE + name, "sha256": e["sha256"]}:
            raise Refused(f"{name}: inputs-139.json and config-139.json's {role} do not name it at one digest")
        files[role] = (STAGE + name, {"name": name, "receipt": e["receipt"], "sha256": e["sha256"]})
    local, remote = git_blob(RATIO_RECEIPT_REL).decode(), git_blob(RATIO_REMOTE_REL).decode()
    if local != remote:
        raise Refused("the 2k fetch's products.sha256 and products-remote.sha256 differ")
    ratios = {}
    for line in local.splitlines():
        m = re.fullmatch(r"([0-9a-f]{64})  out/prep/ratios/L-5D-PV/([a-z0-9_]+)\.json", line)
        if not m:
            raise Refused(f"the 2k ratio receipt line {line!r} is malformed")
        v = m.group(2)
        if v in ratios:
            raise Refused(f"the 2k ratio receipt lists {v} twice")
        name = RATIO_ROOT_NAME + v + ".json"
        ratios[v] = (STAGE + name, {"name": name, "receipt": RATIO_RECEIPT_REL, "sha256": m.group(1)})
    return files, ratios


def vertices(rows135):
    """The vertex of each 135 row, read from its --ratio (prep/ratios/L-5D-PV/<vertex>.json)."""
    out = []
    for a in rows135:
        w = a["cmd"][a["cmd"].index("--") + 1:]
        m = re.fullmatch(r"/pscratch/sd/j/josephrb/pv-ladder-20261024/prep/ratios/L-5D-PV/([a-z0-9_]+)\.json",
                         w[w.index("--ratio") + 1])
        if not m:
            raise Refused(f"{a['attempt']}: its --ratio is not a pv-ladder prep ratio")
        out.append(m.group(1))
    return out


def input_manifest(files, ratios, used):
    entries = [files["npz"][1], files["bkg"][1], *(ratios[v][1] for v in sorted(set(used)))]
    return (json.dumps({"schema": "ensemble-inputs/1", "definition": DEF, "inputs": entries}, indent=1,
                       sort_keys=True) + "\n").encode()


# ------------------------------------------------------------------------------------------------- the rows

HEAD135 = ["{W}/nd-unfolding/ensemble/ens_pvl_unfold.py", "run", "--definition", "135", "--producer-repo", "{PROD}",
           "--code-reference", None, "--class", CLASS, "--"]


def writer_argv(a, files, ratio):
    """The 135 row's writer argv with its three inputs re-bound; every replaced token found exactly once."""
    cmd = a["cmd"]
    head, w = cmd[:cmd.index("--") + 1], list(cmd[cmd.index("--") + 1:])
    want = [t if t is not None else head[7] for t in HEAD135]
    if head != want or head[7] != f"{{REF}}/pscratch/sd/j/josephrb/pv-ladder-20261024/products/{a['product']}":
        raise Refused(f"{a['attempt']}: its head is not the 135 reproduction head of its own reference")
    for opt, (path, entry) in (("--npz", files["npz"]), ("--bkg", files["bkg"]), ("--ratio", ratio)):
        pin = "--expect-" + opt.lstrip("-") + "-sha256"
        if w.count(opt) != 1 or w.count(pin) != 1:
            raise Refused(f"{a['attempt']}: {opt} or {pin} is not given exactly once")
        if any(t.startswith((opt + "=", pin + "=")) for t in w):
            raise Refused(f"{a['attempt']}: {opt} or {pin} is given in the --opt=value form")
        old_path, old_pin = w[w.index(opt) + 1], w[w.index(pin) + 1]
        if (old_path not in a["reads"] or a["reads"][old_path] != old_pin or sum(t == old_path for t in w) != 1
                or sum(old_pin in t for t in w) != 1):
            raise Refused(f"{a['attempt']}: {opt} {old_path} is not one 135 read at its pin")
        w[w.index(opt) + 1], w[w.index(pin) + 1] = path, entry["sha256"]
    return w


FILE_HEADER = re.compile(rb"== FILE (.+) sha256=([0-9a-f]{64}) bytes=([0-9]+)")
MANIFEST_HEADER = "== MANIFEST (every file under PW except the deploy)"


def parse_receipt(raw):
    """A fetch's s.out as fetch_ms.sh writes it, read in order (read r2, B1/B4): each ``== FILE`` header's section is
    exactly its declared byte count, then echo's newline, and is consumed whole, so nothing inside a printed file
    (a log, a record) is read as a line of the fetch. Returns (the fetch's own lines, {path: [(sha256, size,
    bytes)]})."""
    top, files, i = [], {}, 0
    while i < len(raw):
        j = raw.find(b"\n", i)
        if j < 0:
            raise Refused("the 135 fetch does not end in a newline")
        line = raw[i:j]
        m = FILE_HEADER.fullmatch(line)
        if m:
            size = int(m.group(3))
            body = raw[j + 1:j + 1 + size]
            if len(body) != size or raw[j + 1 + size:j + 2 + size] != b"\n":
                raise Refused(f"the FILE section of {m.group(1).decode()} is not its declared {size} bytes and a newline")
            files.setdefault(m.group(1).decode(), []).append((m.group(2).decode(), size, body))
            i = j + 2 + size
            continue
        if line.startswith(b"== FILE "):
            raise Refused(f"the 135 fetch has a malformed FILE header: {line[:120]!r}")
        top.append(line.decode())
        i = j + 1
    return top, files


def file_section(files, path, manifest, rel):
    """The bytes of ``path``'s ONE FILE section, whose header digest and size are the MANIFEST row's, and which hash
    to that digest."""
    if rel not in manifest:
        raise Refused(f"the 135 fetch lists no {rel}")
    digest, size = manifest[rel]
    secs = files.get(path, [])
    if [(d, n) for d, n, _ in secs] != [(digest, size)]:
        raise Refused(f"the 135 fetch has not one FILE section of {rel} at its MANIFEST digest and size")
    if sha(secs[0][2]) != digest:
        raise Refused(f"the 135 fetch's FILE section of {rel} does not hash to its digest")
    return secs[0][2]


def comparator_passed(doc, a, remade):
    """One row's ensemble-rerun/1, read field by field (read r2, B3): the verdict must agree with every comparator
    field ``ens_pvl_unfold.rerun_check`` / ``ensemble_common.check_rerun`` write, not just say PASS."""
    rows = doc.get("rows") if isinstance(doc.get("rows"), list) else []
    if not (doc.get("schema") == "ensemble-rerun/1" and doc.get("pass") is True and doc.get("n_checked") == 1
            and doc.get("member_set") == {"missing": [], "extra": []} and len(rows) == 1 and isinstance(rows[0], dict)):
        return False
    r = rows[0]
    arrays, paths, a3 = r.get("arrays"), r.get("path_content"), r.get("a3")
    rules = list(a3.values()) if isinstance(a3, dict) else []
    return (r.get("product") == a["product"] and r.get("pass") is True
            and r.get("saved_sha256") == a["reference_tape"]["sha256"] and r.get("remade_sha256") == remade
            and r.get("members_equal") is True and r.get("meta_equal_minus_per_run") is True
            and r.get("per_run_presence_differs") == []
            and isinstance(arrays, dict) and arrays and all(v is True for v in arrays.values())
            and isinstance(paths, dict) and all(isinstance(v, dict) and v.get("pass") is True for v in paths.values())
            and isinstance(a3, dict) and "pins_pair" not in a3
            and all(isinstance(v, dict) and v.get("pass") is True for v in rules))


def validation(rows135):
    """{role: (done path, sha256, rerun path, sha256)} from the committed 135 submit fetch receipt, or None if
    validation-135.txt does not exist. Every pin is read from bytes the receipt prints (``parse_receipt``):
    - the fetch ended rc 0; its ``main job`` line is in its header (before any ``== `` section); it holds ONE
      ``== RERUN-CHECK <UTC>`` section whose stamp lies between its start= and end=, and whose own lines are exactly
      ``rerun <att> rc=0`` for every 135 row, in table order (read r2, B2);
    - C-BIND-CLASS (DIR-RULING-MS135-CBIND-SCOPE-1218): EVERY row's rerun-check of that stamp is a PASS, field by
      field (``comparator_passed``), of the main-pass product the MANIFEST lists, against the row's 135 reference;
    - each validation's done marker is the ONE main-pass marker of the main job, printed: ensemble-capture/1, PASS,
      its product the MANIFEST's, and its run record printed too, at the marker's and the MANIFEST's digest, a PASS
      of that same Slurm job (read r2, B4)."""
    rel = VALIDATION_SOURCE.relative_to(REPO).as_posix()
    if not VALIDATION_SOURCE.exists():
        return None
    lines = git_blob(rel).decode().splitlines()
    if len(lines) != 1 or not re.fullmatch(r"docs/orchestration/state/[A-Za-z0-9_./-]+", lines[0]) or ".." in lines[0]:
        raise Refused(f"{rel} is not one repository-relative receipt directory")
    top, files = parse_receipt(git_blob(lines[0] + "/s.out"))
    ref = {a["attempt"]: a for a in rows135}
    head = re.fullmatch(r"host=\S+ start=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z)", top[0] if top else "")
    tail = re.fullmatch(r"end=([0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}Z) rc=([0-9]+)", top[-1] if top else "")
    if not head or not tail or tail.group(2) != "0":
        raise Refused(f"the 135 fetch does not start with host= start= or did not end rc=0: {top[-1:]!r}")
    first = next((k for k, ln in enumerate(top) if ln.startswith("== ")), len(top))
    jobs = [m.group(1) for m in (re.fullmatch(r"main job ([0-9]+)", ln) for ln in top[:first]) if m]
    rc_at = [k for k, ln in enumerate(top) if ln.startswith("== RERUN-CHECK")]
    man_at = [k for k, ln in enumerate(top) if ln == MANIFEST_HEADER]
    if len(jobs) != 1 or len(rc_at) != 1 or len(man_at) != 1 or not rc_at[0] < man_at[0]:
        raise Refused(f"the 135 fetch names {len(jobs)} main jobs, {len(rc_at)} RERUN-CHECK and {len(man_at)} MANIFEST "
                      "sections, not one each in that order")
    st = re.fullmatch(r"== RERUN-CHECK ([0-9]{8}T[0-9]{6}Z)", top[rc_at[0]])
    stamp = st.group(1) if st else ""
    iso = f"{stamp[0:4]}-{stamp[4:6]}-{stamp[6:8]}T{stamp[9:11]}:{stamp[11:13]}:{stamp[13:15]}Z" if st else ""
    if not st or not head.group(1) <= iso <= tail.group(1):
        raise Refused(f"the 135 fetch's RERUN-CHECK stamp {stamp!r} is not of this fetch "
                      f"({head.group(1)} .. {tail.group(1)})")
    want = [f"rerun {a['attempt']} rc=0" for a in rows135]
    if top[rc_at[0] + 1:man_at[0]] != want:
        raise Refused("the 135 fetch's RERUN-CHECK lines are not exactly `rerun <att> rc=0` for every 135 row")
    manifest = {}
    for ln in top[man_at[0] + 1:-1]:
        m = re.fullmatch(r"([0-9a-f]{64})\t([0-9]+)\t(\S+)", ln)
        if not m or m.group(3) in manifest:
            raise Refused(f"the 135 fetch's MANIFEST line {ln!r} is malformed or repeated")
        manifest[m.group(3)] = (m.group(1), int(m.group(2)))
    reruns = {}
    for a in rows135:
        att = a["attempt"]
        rr, prod = f"rerun/{stamp}/{att}.json", f"main/{att}/{a['product']}"
        if rr not in manifest or prod not in manifest:
            raise Refused(f"the 135 fetch lists no {rr} or no {prod}")
        doc = json.loads(file_section(files, f"{PW135}/{rr}", manifest, rr))
        if not isinstance(doc, dict) or not comparator_passed(doc, a, manifest[prod][0]):
            raise Refused(f"{rr} is not a PASS ensemble-rerun/1 of the listed {prod} against its 135 reference")
        reruns[att] = (f"{PW135}/{rr}", manifest[rr][0])
    out = {}
    for role, att in VALIDATION.items():
        a = ref[att]
        if att not in reruns:
            raise Refused(f"the 135 fetch lists no rerun/{stamp}/{att}.json or no main/{att}/{a['product']}")
        stem = a["product"][:-4]
        pre = f"main/{att}/"
        pat = rf"{re.escape(pre)}RUN-{WRITER}-{re.escape(stem)}-{jobs[0]}-[0-9]+\.done"
        done = [p for p in manifest if re.fullmatch(pat, p)]
        if len(done) != 1 or len([p for p in manifest if p.startswith(pre) and p.endswith(".done")]) != 1:
            raise Refused(f"the 135 fetch lists not exactly one main-pass done marker of {att}, of main job {jobs[0]}")
        marker = json.loads(file_section(files, f"{PW135}/{done[0]}", manifest, done[0]))
        record = f"ensemble-union/{done[0].rsplit('/', 1)[1][:-len('.done')]}.json"
        products = marker.get("products") if isinstance(marker, dict) and isinstance(marker.get("products"), dict) else {}
        if (marker.get("schema") != "ensemble-capture/1" or marker.get("verdict") != "PASS"
                or marker.get("run_record") != record
                or products.get(a["product"]) != manifest[f"main/{att}/{a['product']}"][0]
                or products.get(record) != manifest.get(f"{pre}{record}", (None,))[0] or not HEX64.fullmatch(products.get(record) or "")):
            raise Refused(f"{done[0]} is not a PASS done marker of the listed product and run record")
        run = json.loads(file_section(files, f"{PW135}/{pre}{record}", manifest, f"{pre}{record}"))
        if not isinstance(run, dict) or run.get("slurm_job") != jobs[0] or run.get("verdict") != "PASS":
            raise Refused(f"{pre}{record} is not a PASS run record of main job {jobs[0]}")
        out[role] = (f"{PW135}/{done[0]}", manifest[done[0]][0], *reruns[att])
    return out


def rows139(rows135, files, ratios, verts, val, im_sha, roster_sha):
    attempts = []
    for a, v in zip(rows135, verts):
        if v not in ratios:
            raise Refused(f"{a['attempt']}: the 2k prep made no {v}.json")
        w = writer_argv(a, files, ratios[v])
        role = "closure" if "--closure" in w else "data"
        done, done_sha, rr, rr_sha = val[role]
        head = ["{W}/nd-unfolding/ensemble/ens_pvl_unfold.py", "run", "--reference-free", "--definition", DEF,
                "--producer-repo", "{PROD}",
                "--input-manifest", "{W}/" + INPUT_MANIFEST.relative_to(REPO).as_posix(),
                "--expect-input-manifest-sha256", im_sha,
                "--validation", done, "--expect-validation-sha256", done_sha,
                "--validation-rerun", rr, "--expect-validation-rerun-sha256", rr_sha,
                "--roster", "{W}/" + ROSTER139.relative_to(REPO).as_posix(), "--expect-roster-sha256", roster_sha,
                "--"]
        b = copy.deepcopy(a)
        name = PREFIX + a["attempt"].removeprefix("ms_")
        del b["reference_tape"]
        b.update(
            attempt=name, member=name, cmd=head + w,
            reads={files["npz"][0]: files["npz"][1]["sha256"], files["bkg"][0]: files["bkg"][1]["sha256"],
                   ratios[v][0]: ratios[v][1]["sha256"], done: done_sha, rr: rr_sha},
            inputs_sha256={INPUT_MANIFEST.relative_to(REPO).as_posix(): im_sha,
                           ROSTER139.relative_to(REPO).as_posix(): roster_sha},
            note=(f"Class model spread at definition 139, reference-free (DIR-RULING-MS139-VALIDATION-1218). GENERATED "
                  f"by {REL}/make_ms139.py from the 135 row {a['attempt']}: the wrapper head, the npz, bkg and "
                  f"{v}.json ratio (139 pins), the reads and the name differ; the validation is the 135 run's "
                  f"{VALIDATION[role]}."))
        attempts.append(b)
    return attempts


def roster139(rows135, files, ratios, verts):
    """The frozen 139 roster: one ensemble-roster/1 row per member, its task_argv_sha256 the wrapper's own."""
    cap, ec = wrapper()
    lines = [f"# {ec.SCHEMA_ROSTER}", "\t".join(ec.ROSTER_COLUMNS)]
    for a, v in zip(rows135, verts):
        w = writer_argv(a, files, ratios[v])
        lines.append("\t".join((DEF, CLASS, WRITER, a["product"][:-4], cap.argv_sha256(w))))
    return ("\n".join(lines) + "\n").encode()


# ------------------------------------------------------------------------------------------------- the build

def build():
    rows135 = json.loads(MS135_TABLE.read_bytes())["attempts"]
    verts = vertices(rows135)
    files, ratios = inputs()
    im = input_manifest(files, ratios, verts)
    ro = roster139(rows135, files, ratios, verts)
    pending = {INPUT_MANIFEST: im, ROSTER139: ro}
    val = validation(rows135)
    if val is None:
        return pending, None
    doc = json.loads(MS135_TABLE.read_bytes())
    doc["attempts"] = rows139(rows135, files, ratios, verts, val, sha(im), sha(ro))
    doc["classes"] = {a["attempt"]: CLASS for a in doc["attempts"]}
    doc["from"] = {"path": MS135_TABLE.relative_to(REPO).as_posix(), "sha256": sha(MS135_TABLE.read_bytes())}
    doc["note"] = (f"GENERATED by {REL}/make_ms139.py: the class model spread at definition 139, 6 members, one per "
                   "row of the 135 table, reference-free against the 135 run's validation.")
    smoke = copy.deepcopy(doc)
    smoke["attempts"] = [a for a in smoke["attempts"] if a["attempt"] in SMOKE_ROSTER]
    smoke["classes"] = {a["attempt"]: CLASS for a in smoke["attempts"]}
    for a in smoke["attempts"]:
        a["wave"] = 2
    smoke["note"] = (f"GENERATED by {REL}/make_ms139.py from tables/model-spread-139.json: {', '.join(SMOKE_ROSTER)} "
                     "only, in one wave (as the 135 smoke); nothing else differs.")
    if [a["attempt"] for a in smoke["attempts"]] != list(SMOKE_ROSTER):
        raise Refused("the smoke roster is not the table's tune_v1 rows")
    ms = load("make_ms_for_139", MS_DIR / "make_ms.py")
    table_b, smoke_b = ms.fm.dump(doc), ms.fm.dump(smoke)
    names = tuple(a["attempt"] for a in doc["attempts"])
    modes = {k: (v[0], v[1], names if v[2] is None else v[2], *v[3:]) for k, v in MODES.items()}
    used = {m[1] for m in ms.MODES.values()}
    if {m[1] for m in modes.values()} & used or {m[0] for m in modes.values()} & {m[0] for m in ms.MODES.values()}:
        raise Refused("a 139 work dir or job prefix is the 135 package's")
    fetch_orig = ms.post_fetch

    def post_fetch(src, _tables):      # the 135 header, no RERUN-CHECK (a 139 row has no reference)
        return ms.subst(src, [(
            "# The FINAL-MEMBERS job's fetch (saul), sent on stdin by connect_f.sh as `bash -s fetch <kind>`. GENERATED by\n",
            "# The MODEL SPREAD (B) 139 job's fetch (saul), sent on stdin by connect_ms.sh as `bash -s fetch <kind>`. "
            "GENERATED by\n"
            f"# {NAME}/make_ms139.py through model-spread-b-20261211/make_ms.py and final-members-20261210/"
            "make_final_c.py's fetch_src\n# (no RERUN-CHECK: a 139 row has no reference). Below, final-members':\n"
            "# GENERATED by\n", 1)], "fetch_ms.sh")

    def renamed(f, what):
        def g(*args):
            return ms.subst(f(*args), [(f"{NAME}/make_ms.py through", f"{NAME}/make_ms139.py through "
                                        "model-spread-b-20261211/make_ms.py and", 1)], what)
        return g

    ms.__dict__.update(
        HERE=HERE, REL=REL, MODES=modes, MS_TABLE=TABLE, MS_SMOKE=SMOKE,
        COPIES={HERE / "check_presubmit_f.py": ms.FM_DIR / "check_presubmit_f.py",
                HERE / "check_smoke_receipt_f.py": ms.FM_DIR / "check_smoke_receipt_f.py"},
        FM_PWS=ms.FM_PWS | used, class_table=lambda: (table_b, smoke_b), post_fetch=post_fetch)
    ms.post_login, ms.post_launcher = renamed(ms.post_login, "login_ms.sh"), renamed(ms.post_launcher, "connect_ms.sh")
    ms.post_roots = renamed(ms.post_roots, "check_input_roots_f.py")
    ms_pending, fm_build = ms.build()
    ms.fm.OUTROOT = OUTROOT
    pending.update(ms_pending)
    del fetch_orig
    return pending, fm_build


JOB_FILES = ("tables/model-spread-139.json", "tables/smoke-ms139.json", "tables/carrier-members.json",
             "login_ms.sh", "fetch_ms.sh", "connect_ms.sh", "check_input_roots_f.py", "check_presubmit_f.py",
             "check_smoke_receipt_f.py")


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args(argv)
    try:
        pending, fm_build = build()
    except Refused as exc:
        print(f"REFUSED: {exc}")
        return 2
    out = {}
    if fm_build is None:
        present = [n for n in JOB_FILES if (HERE / n).exists()]
        if present:
            print(f"model-spread-139: REFUSED: no {VALIDATION_SOURCE.name}, but {present} exist")
            return 2
    elif not a.check:
        for p, b in pending.items():
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(b)
    if fm_build is not None:
        # final-members' build reads the class table and the presubmit copy from disk (make_ms.main's order)
        if a.check and any(not p.exists() or p.read_bytes() != b for p, b in pending.items()):
            print("model-spread-139: DRIFT in " + ", ".join(p.relative_to(HERE).as_posix() for p, b in pending.items()
                                                           if not p.exists() or p.read_bytes() != b))
            return 1
        out = fm_build()
    allf = {**pending, **out}
    drift = [p for p, b in allf.items() if not p.exists() or p.read_bytes() != b]
    if a.check:
        print("model-spread-139: " + ("DRIFT in " + ", ".join(p.relative_to(HERE).as_posix() for p in drift)
                                      if drift else "OK" if fm_build else f"OK (no {VALIDATION_SOURCE.name}: "
                                      "the input manifest and roster only; nothing can launch)"))
        return 1 if drift else 0
    for p, b in allf.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        if p.suffix == ".sh":
            p.chmod(0o755)
    for p in allf:
        print(f"{sha(p.read_bytes())}  {p.relative_to(HERE).as_posix()}")
    if fm_build is None:
        print(f"no {VALIDATION_SOURCE.name}: the tables and job files are not written; nothing can launch")
    return 0


if __name__ == "__main__":
    sys.exit(main())
