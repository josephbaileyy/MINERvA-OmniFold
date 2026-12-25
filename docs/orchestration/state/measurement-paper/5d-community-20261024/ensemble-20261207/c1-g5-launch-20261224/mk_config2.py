#!/usr/bin/env python3
"""Write c1-config-v2.json: the committed c1-config-v1.json plus the sums of the two edge sets that the edges step built.

usage: python3 -B mk_config2.py <the fetched out/edges/edges.sha256>
It takes nothing else, so no setting can change between the two configs. It refuses to replace an existing file.
"""
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
CONFIG1 = HERE.parent / "fix-study-20261209/step4/c1-g5/c1-config-v1.json"
FILES = ["data/INDEX.json", "data/c1-data-edges.json", "probe800000/INDEX.json", "probe800000/c1-probe-edges.json"]


def main(argv: list) -> int:
    if len(argv) != 1:
        raise SystemExit(__doc__)
    rows = [re.fullmatch(r"([0-9a-f]{64})  (\S+)", x) for x in Path(argv[0]).read_text().splitlines()]
    if [m and m[2] for m in rows] != FILES:
        raise SystemExit(f"STOP {argv[0]} does not hold the four sums of the edges step")
    config = json.loads(CONFIG1.read_text())
    if config.get("schema") != "c1-config/1":
        raise SystemExit(f"STOP {CONFIG1} is no c1-config/1")
    config["schema"] = "c1-config/2"
    config["edges_index_sha256"] = {"data": rows[0][1], "probe800000": rows[2][1]}
    with open(HERE / "c1-config-v2.json", "x") as fh:
        fh.write(json.dumps(config, indent=1) + "\n")
    print("wrote c1-config-v2.json")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
