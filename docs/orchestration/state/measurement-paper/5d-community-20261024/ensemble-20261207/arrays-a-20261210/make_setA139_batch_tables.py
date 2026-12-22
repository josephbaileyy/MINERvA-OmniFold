"""The tables of set A's three added batches, setA139b2, setA139b3 and setA139b4 (b51-b2000; DIR-RULING
SETA139-BATCHES-1222), and the ONE argv template their members are derived from.

    python3 -I -B make_setA139_batch_tables.py --repo <repo> --commit <40-hex> --out <dir> --template
    python3 -I -B make_setA139_batch_tables.py --repo <repo> --commit <40-hex> --out <dir> --class setA139b2 \\
        --producer <40-hex> --validation-fetch <repo path>

A batch is setA139's class over a later range, so its table is made FROM setA139's: make_arrays_a_tables.build_setA139
runs whole (the committed setA fix validation, the inputs, the fence, the frozen guard), and every batch member is its
first member with exactly these replaced: the name, stem and pair; the roster (the batch's frozen file at --commit, which
must be the generated rows); and the argv file. No argv.json is committed for a batch. The member's cmd names
``{ARGV}/<name>.argv.json``, which run_arrays_a.place_argvs writes under the pass's own root from the committed template
(tables/setA-139-argv-template.json) and refuses unless its sha256 is the roster row's."""
import argparse
import copy
import hashlib
import json
import re
import sys
from pathlib import Path

HERE_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE_DIR))
import make_arrays_a_tables as mt  # noqa: E402
import make_setA139_rosters as mr  # noqa: E402
import run_arrays_a as ra  # noqa: E402

TEMPLATE_REL = f"{mt.HERE}/tables/setA-139-argv-template.json"


def template_text(repo, commit) -> str:
    """The committed template's bytes: compact json, so that its sha256 IS run_arrays_a.SA139_ARGV_TEMPLATE."""
    text = json.dumps(mr.template(repo, commit), separators=(",", ":"))
    if hashlib.sha256(text.encode()).hexdigest() != ra.SA139_ARGV_TEMPLATE:
        raise mt.Refused("the template's compact json is not at the digest the driver binds")
    return text


def swap(tokens: list, old: str, new: str) -> list:
    if tokens.count(old) != 1:
        raise mt.Refused(f"{old} occurs {tokens.count(old)} times in setA139's cmd, not once")
    return [new if t == old else t for t in tokens]


def build_batch(cls, repo, commit, producer, validation_fetch) -> dict:
    lo, hi, name = mr.BATCHES[cls]
    mr.check_batches(mr.BATCHES)
    base, _ = mt.build_setA139(repo, commit, producer, validation_fetch=validation_fetch)
    model, roster_rel = base["members"][0], f"{mt.HERE}/tables/rosters/{name}"
    text = template_text(repo, commit)
    if mt.mpt.show(repo, commit, TEMPLATE_REL, binary=True) != text.encode():
        raise mt.Refused(f"{TEMPLATE_REL} at {commit} is not the template")
    rows = mr.rows(json.loads(text), lo, hi)
    raw = mt.mpt.show(repo, commit, roster_rel, binary=True)
    if raw != mt.roster_text(rows).encode():
        raise mt.Refused(f"{roster_rel} at {commit} is not {cls}'s generated roster")
    roster_sha = hashlib.sha256(raw).hexdigest()
    old_argv = f"{mt.ATT_SA139}/{model['name']}/argv.json"
    cmd = swap(swap(model["cmd"], f"{{W}}/{mt.ROSTER_SA139}", f"{{W}}/{roster_rel}"), base["roster"]["sha256"], roster_sha)
    pins = {k: v for k, v in model["inputs_sha256"].items() if k not in (old_argv, mt.ROSTER_SA139)}
    if len(pins) != len(model["inputs_sha256"]) - 2:
        raise mt.Refused("setA139's first member does not pin its argv.json and roster")
    pins.update({roster_rel: roster_sha, TEMPLATE_REL: ra.SA139_ARGV_TEMPLATE})
    members = []
    for (_, _, _, stem, argv_sha), b in zip(rows, range(lo, hi + 1), strict=True):
        m = copy.deepcopy(model)
        del m["producer_argv"], m["task_line"]                  # derived from the template; no task line names b > 50
        m.update(name=stem, stem=stem, pair=f"{b}:{100 + b}", task_argv_sha256=argv_sha, inputs_sha256=dict(pins),
                 cmd=swap(cmd, f"{{W}}/{old_argv}", ra.argv_token(stem)))
        members.append(m)
    table = {**base, "class": cls, "roster": {"path": roster_rel, "sha256": roster_sha}, "members": members,
             "argv_template": {"path": TEMPLATE_REL, "sha256": ra.SA139_ARGV_TEMPLATE},
             "table": {**base["table"], "cmd": swap(base["table"]["cmd"], f"{{W}}/{old_argv}",
                                                    ra.argv_token(members[0]["name"]))}}
    return table


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", type=Path, required=True)
    ap.add_argument("--commit", required=True)
    ap.add_argument("--out", type=Path, required=True)
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--template", action="store_true")
    g.add_argument("--class", dest="cls", choices=tuple(mr.BATCHES))
    ap.add_argument("--producer", help="with --class: the class's code set")
    ap.add_argument("--validation-fetch", help="with --class: the COMMITTED fetch of the setA fix validation's PASS")
    a = ap.parse_args(argv)
    if a.template == bool(a.producer or a.validation_fetch) or (a.cls and not (a.producer and a.validation_fetch)):
        raise SystemExit("REFUSED: --producer and --validation-fetch are required for, and only for, --class")
    for c in filter(None, (a.commit, a.producer)):
        if not re.fullmatch(r"[0-9a-f]{40}", c):
            raise SystemExit(f"REFUSED: {c} is not a 40-hex commit")
    try:
        if a.template:
            name, text = Path(TEMPLATE_REL).name, template_text(a.repo, a.commit)
        else:
            name = f"arrays-a-{a.cls}.json"
            text = json.dumps(build_batch(a.cls, a.repo, a.commit, a.producer, a.validation_fetch), indent=1,
                              sort_keys=True) + "\n"
    except mt.Refused as exc:
        raise SystemExit(f"REFUSED: {exc}") from None
    with open(a.out / name, "x") as fh:
        fh.write(text)
    print(f"{hashlib.sha256(text.encode()).hexdigest()}  {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
