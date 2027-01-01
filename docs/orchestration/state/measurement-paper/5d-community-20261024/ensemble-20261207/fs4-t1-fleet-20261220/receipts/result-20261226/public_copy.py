#!/usr/bin/env python3
"""The public copy of T1's readout report: the report without its one field in cross-section units.

    public_copy.py ORIGINAL NEW_FILE

It takes out g4.b.sigma_abs only, and puts a sentence in its place that says so. Everything else stays byte for byte. It stops, and writes nothing, if
the original isn't the bound file, if the field isn't there exactly once as a list of 153 numbers, if anything else differs after reading the copy back,
or if any other number in the copy has the size of a cross section (not zero and below 1e-20). Prints both checksums, no value.
MEASURES: nothing. CANNOT AUTHORIZE: the publication of any other file."""
import hashlib
import json
import re
import sys

ORIGINAL = "330ebbcaf80d1c9fe35f67ff939d59166875f71365006644e11d8e520c849fd3"
TEXT = ("LEFT OUT of this public copy: 153 numbers in cross-section units (absolute cross sections of an unpublished draft result). "
        "This file is not the original; see README.md in this folder.")
FIELD = re.compile(rb'("sigma_abs"\s*:\s*)(\[[^\[\]]*\])')
TINY = 1e-20


class Stop(Exception):
    pass


def need(ok, why):
    if not ok:
        raise Stop(why)


def numbers(x):
    if isinstance(x, dict):
        for v in x.values():
            yield from numbers(v)
    elif isinstance(x, list):
        for v in x:
            yield from numbers(v)
    elif isinstance(x, (int, float)) and not isinstance(x, bool):
        yield x


def copy(raw, sha=ORIGINAL):
    need(hashlib.sha256(raw).hexdigest() == sha, "not the bound report")
    old = json.loads(raw)
    b = old.get("g4", {}).get("b", {})
    v = b.get("sigma_abs")
    need(isinstance(v, list) and len(v) == 153 and all(type(x) is float for x in v), "g4.b.sigma_abs isn't a list of 153 numbers")
    found = FIELD.findall(raw)
    need(raw.count(b'"sigma_abs"') == 1 and len(found) == 1 and json.loads(found[0][1]) == v, "the field isn't in the file exactly once")
    out = FIELD.sub(lambda m: m[1] + json.dumps(TEXT).encode(), raw)
    new = json.loads(out)
    need(new["g4"]["b"]["sigma_abs"] == TEXT, "the sentence isn't in the field's place")
    b["sigma_abs"] = TEXT
    need(json.dumps(new) == json.dumps(old), "something else changed")
    need(not any(0 < abs(x) < TINY for x in numbers(new)), "another number has the size of a cross section")
    return out


def main(argv):
    if len(argv) != 2:
        print("public_copy.py ORIGINAL NEW_FILE")
        return 2
    try:
        with open(argv[0], "rb") as f:
            out = copy(f.read())
        with open(argv[1], "xb") as f:
            f.write(out)
    except (Stop, OSError, ValueError) as e:
        print(f"STOP: {e}")
        return 3
    print(f"original {ORIGINAL}\ncopy     {hashlib.sha256(out).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
