"""FDBIAS V3E package (b), step 0b: print the GENIE model class names in the sealed step-0 copies, and nothing else.

The director's ruling CR-1 (2026-12-03) says: "The class-name extractor prints class names only, and its harness proves
no numeric value prints." Local only: it reads the sealed dir written by fetch-g1802b.py, writes nothing, and touches no
network.

    python3 -I extract-classes.py <sealed dir>

- The sealed dir must hold exactly SHA256SUMS, manifest.txt and the three files in PINS. Each file's sha256 must equal its
  pin: the shas printed by the one fetch run, committed at 31ef09d8 (step0/run/stdout.txt). Anything else is a FAIL, and
  no XML is parsed.
- Each file is parsed with xml.etree.ElementTree, which drops comments and processing instructions. Only <param>
  elements with type="alg" are considered. Their text is stripped and cut at the first "/", so any Config selector is
  dropped. The part before it is printed only if it is a strict class token:
  genie::<letter>[letters, digits or _]*, with no other characters.
  Nothing else is printed: no parameter name, no Config selector, no non-class value, and no count of skipped values.
- stdout carries only these lines:
    CLASS <file label> genie::<Name>     (sorted, de-duplicated per file; the label is one of PINS' keys)
    EXTRACT PASS classes=<n>             (n = the number of CLASS lines)
  or a single closing line, EXTRACT FAIL <fixed reason>, with no exception text. stderr is silenced from the start.
"""
import hashlib
import os
import re
import sys
import xml.etree.ElementTree as ET

PINS = {
    "config/CommonParam.xml": ("config__CommonParam.xml", "36089e5907c3a02a143146ea009089cec247fea1f984cb211385ed7535fe4eda"),
    "config/G18_02b/ModelConfiguration.xml": ("config__G18_02b__ModelConfiguration.xml",
                                              "b84eec936d4a6378925b57cb279eec2effad002906bea407bc7a1cb218368a00"),
    "config/G18_02b/TuneGeneratorList.xml": ("config__G18_02b__TuneGeneratorList.xml",
                                             "8b805efc5d0f98200b7ff7509ca2a8c75686da1a83bab3aba920ed59e0c64f0c"),
}
EXTRA = ("SHA256SUMS", "manifest.txt")
CLASS_RE = re.compile(r"^genie::[A-Za-z][A-Za-z0-9_]*$")
MAX_BYTES = 8 * 1024 * 1024


class Fail(Exception):
    """A refusal with a fixed reason."""


def read_pinned(d, fname, sha):
    p = os.path.join(d, fname)
    if os.path.islink(p) or not os.path.isfile(p):
        raise Fail("NOT-REGULAR")
    with open(p, "rb") as f:
        data = f.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise Fail("TOO-LARGE")
    if hashlib.sha256(data).hexdigest() != sha:
        raise Fail("PIN-MISMATCH")
    return data


def classes(data):
    try:
        root = ET.fromstring(data)
    except ET.ParseError:
        raise Fail("XML-PARSE")
    out = set()
    for el in root.iter("param"):
        if el.get("type") != "alg":
            continue
        head = (el.text or "").strip().split("/", 1)[0]
        if CLASS_RE.match(head):
            out.add(head)
    return sorted(out)


def main(argv):
    if len(argv) != 2:
        raise Fail("USAGE")
    d = argv[1]
    if os.path.islink(d) or not os.path.isdir(d):
        raise Fail("NOT-DIR")
    want = sorted([f for f, _ in PINS.values()] + list(EXTRA))
    if sorted(os.listdir(d)) != want:
        raise Fail("FILE-SET")
    datas = {label: read_pinned(d, fname, sha) for label, (fname, sha) in sorted(PINS.items())}
    lines = []
    for label in sorted(datas):
        for c in classes(datas[label]):
            lines.append("CLASS " + label + " " + c)
    for ln in lines:
        print(ln, flush=True)
    print("EXTRACT PASS classes=" + str(len(lines)), flush=True)
    return 0


def run(argv):
    try:
        return main(argv)
    except Fail as e:
        print("EXTRACT FAIL " + str(e), flush=True)
        return 3
    except Exception:
        print("EXTRACT FAIL INTERNAL", flush=True)
        return 4


if __name__ == "__main__":
    sys.stderr = open(os.devnull, "w")
    sys.exit(run(sys.argv))
