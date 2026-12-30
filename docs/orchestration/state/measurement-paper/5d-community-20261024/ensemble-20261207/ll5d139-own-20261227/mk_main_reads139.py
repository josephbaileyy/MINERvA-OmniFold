#!/usr/bin/env python3
"""Write main-reads139.txt, or check it: the files of the main run's folder that this package's jobs open, one path relative to that folder per line.

    python3 -B mk_main_reads139.py TABLE [--check]        TABLE: table139.json, made by table139.py as the login makes it

Besides them, the login and the node's driver only look whether first/launch-run.json and main/ are there. The test runs the driver over a folder that holds these files and no others.
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[6] / "nd-unfolding/ensemble/ll5d139"))
import class139 as c139  # noqa: E402
import class_own139 as co  # noqa: E402

TABLE_SHA = "0a4f41762a11d5e14485d5b866e47c87fc5d24e922c41f4d73fdcd70bc009f20"     # the main run's


def main() -> int:
    if len(sys.argv) not in (2, 3) or sys.argv[2:] not in ([], ["--check"]):
        raise SystemExit("usage: mk_main_reads139.py TABLE [--check]")
    body = "\n".join(co.reads(c139.load_table(Path(sys.argv[1]), TABLE_SHA), json.loads((HERE / "own139.json").read_text()))) + "\n"
    p = HERE / "main-reads139.txt"
    if sys.argv[2:]:
        same = p.is_file() and p.read_text() == body
        print("OK" if same else "DIFFERS")
        return int(not same)
    p.write_text(body)
    print(f"wrote {p.name}, {body.count(chr(10))} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
