"""Active GENIE model parameters per tune, from probe-c run 2's committed listing (descriptive; no decision).

Each `== 2 cat …/config/<TUNE>/<file>.xml` block of out-cvmfs2-20261130/listing.out is parsed with XML comments
removed (<!-- … -->), and every <param … name="N"> value is kept. Printed per release and tune: the parameters whose
names select a physics model (nuclear model, the carbon override, hadron transport, and each channel's cross-section
or generator model). The v2_12_10c UserPhysicsOptions.xml block is parsed the same way.

  python3 -I -B classify_cards.py <listing.out>
"""
import re
import sys

SELECT = re.compile(r"NuclearModel|HadronTransp|Intranuke|XSecModel|EventGenerator|MEC|QEL|RES|DIS|COH|RPA|FermiMover"
                    r"|PauliBlocker|Hadroniz|FSI|FormationZone|TuneName|CMC|ModelConfig", re.I)
PARAM = re.compile(r'<param\b[^>]*\bname="([^"]+)"[^>]*>(.*?)</param>', re.S)
EG = re.compile(r'<param\b[^>]*\bname="([^"]+)"[^>]*>\s*(genie::[A-Za-z0-9_]+/[A-Za-z0-9_.-]+)\s*</param>', re.S)


def blocks(text):
    for b in re.split(r"^== ", text, flags=re.M)[1:]:
        head, _, body = b.partition("\n")
        body = body.rsplit("\nrc=", 1)[0]
        yield head.strip(), body


def active(body):
    body = re.sub(r"<!--.*?-->", "", body, flags=re.S)
    return [(n, re.sub(r"\s+", " ", v).strip()) for n, v in PARAM.findall(body)]


def main(path):
    text = open(path, encoding="utf-8", errors="replace").read()
    for head, body in blocks(text):
        m = re.match(r"(\d) cat (\S+)", head)
        if not m:
            continue
        p = m.group(2)
        rel = next((v for v in ("v2_12_10c", "v3_04_00", "v3_06_02h") if f"/{v}/" in p), "?")
        name = p.split("/config/", 1)[1]
        kept = [(n, v) for n, v in active(body) if SELECT.search(n) or v.startswith("genie::")]
        print(f"--- {rel} {name} ({len(kept)} model parameters)")
        for n, v in kept[:60]:
            print(f"    {n} = {v[:120]}")


if __name__ == "__main__":
    main(sys.argv[1])
