"""Fill root-schemas.json from a B3 receipt (the director's confirm of B3 run 14, 2026-12-06).

Run from this directory:
    python3 -I fill_root_schemas.py ../install/pg-replay-g2111a.py.out <receipt sha256>
It reads only the receipt's PG-RESULT record: replay.gst_schema, replay.gst_merged_schema and replay.revision. It
refuses unless the receipt's sha256 is the one given, the verdict is GO, both schemas are in round 19's form, and the
CVMFS revision is the same at the replay's start and end. cvmfs_revision is informational: no check reads it
(test_covfix_pg.RootSchemasFilled).
"""
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "root-schemas.json")
COMMENT = ("The schemas every published gst must match (pg_lib.root_schema: keys less the TFile records, and the "
           "StreamerInfo's streamers [class, version, checksum] and lists [name, count], round 19): gst is gntpc's, "
           "for the task gsts; gst_merged is for the merged files hadd writes in out/gst. Filled by "
           "fill_root_schemas.py from B3 run 14's receipt (_source) after the director's confirm with cov2d's int32 "
           "and run-number condition, 2026-12-06. cvmfs_revision is the replay's CVMFS revision, informational: no "
           "check reads or compares it.")


def die(msg):
    sys.exit(f"fill_root_schemas: {msg}")


def main(receipt, want_sha):
    raw = open(receipt, "rb").read()
    if hashlib.sha256(raw).hexdigest() != want_sha:
        die(f"{receipt} is not {want_sha}")
    recs = [l[len("PG-RESULT "):] for l in raw.decode().splitlines() if l.startswith("PG-RESULT ")]
    if len(recs) != 1:
        die(f"{len(recs)} PG-RESULT records")
    r = json.loads(recs[0])
    if r.get("verdict") != "GO" or r.get("stops") != []:
        die("the receipt's verdict is not GO")
    p = r["replay"]
    schemas = {k: p.get(k) for k in ("gst_schema", "gst_merged_schema")}
    for k, s in schemas.items():
        if not (type(s) is dict and sorted(s) == ["keys", "lists", "streamers"]):
            die(f"replay.{k} is not round 19's {{keys, streamers, lists}}")
    rev = p.get("revision") or {}
    if not (type(rev.get("start")) is dict and rev.get("start") == rev.get("end")):
        die("the CVMFS revision moved during the replay")
    out = {"_comment": COMMENT,
           "_source": {"receipt": os.path.relpath(os.path.abspath(receipt), HERE), "sha256": want_sha,
                       "fields": ["replay.gst_schema", "replay.gst_merged_schema", "replay.revision.start"]},
           "cvmfs_revision": rev["start"],
           "gst": schemas["gst_schema"], "gst_merged": schemas["gst_merged_schema"]}
    with open(OUT, "w") as fh:
        fh.write(json.dumps(out, indent=1) + "\n")
    print(f"wrote {OUT}: gst {len(out['gst']['keys'])} keys {len(out['gst']['streamers'])} streamers; gst_merged "
          f"{len(out['gst_merged']['keys'])} keys {len(out['gst_merged']['streamers'])} streamers; cvmfs_revision "
          f"{out['cvmfs_revision']}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        die("usage: fill_root_schemas.py <receipt> <receipt sha256>")
    main(sys.argv[1], sys.argv[2])
