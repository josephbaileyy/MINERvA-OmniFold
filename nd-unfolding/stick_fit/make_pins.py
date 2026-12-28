#!/usr/bin/env python3
"""Write ibu1-config.json, ref_g1-config.json and code-pins.json: the two studies' own configs with today's digests of
the programs that changed since they ran, and the digest of every program the fit uses. ``--check`` compares only.

The studies' configs and FD-PRR's own pins hold the shared programs as they were in November. Four have changed since:
s5c_unfold.py, s5n_pseudo.py and s5c_pseudo.py (KNOWN_ISSUES 113: the efficiency correction of a noisy copy uses the
un-resampled truth weights; 117: names of temporary files), and estimator_stability_probe.py (how STOP is written).
Fits without noise don't use the changed code; the control against FD-PRR's readout shows it (``stick.read``). A change
in any other program that one of the studies pinned stops here."""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent.parent
sys.path.insert(0, str(REPO / "nd-unfolding" / "prior_retention"))
import prr_ibu  # noqa: E402
import prr_probe  # noqa: E402

CHANGED = ("nd-unfolding/s5c_unfold.py", "nd-unfolding/s5n_pseudo.py", "nd-unfolding/s5c_pseudo.py",
           "nd-unfolding/estimator_stability_probe.py")
OWN = "nd-unfolding/stick_fit/"
NEVER_PINNED = ("nd-unfolding/prior_retention/prr_ibu.py", "nd-unfolding/prior_retention/prr_probe.py",
                "nd-unfolding/writer_temp.py")  # no study pinned these


def digest(rel: str, made: dict) -> str:
    data = made[rel].encode() if rel in made else (REPO / rel).read_bytes()
    return hashlib.sha256(data).hexdigest()


def update(pins: dict, made: dict) -> dict:
    """The pins with a new digest for a changed program or a config made here; any other difference stops."""
    out = {}
    for rel, old in pins.items():
        key = OWN + "ibu1-config.json" if rel == "nd-unfolding/ibu1/config.json" else rel
        new = digest(key, made)
        if new != old and rel not in CHANGED and key == rel:
            raise SystemExit(f"{rel} changed, and it isn't one of the four known changes")
        out[key] = new
    return out


def make() -> dict[str, str]:
    made: dict[str, str] = {}
    ibu = json.loads((REPO / "nd-unfolding/ibu1/config.json").read_text())
    ibu["code_sha256"] = update(ibu["code_sha256"], made)
    made[OWN + "ibu1-config.json"] = json.dumps(ibu, indent=1) + "\n"
    g1 = json.loads((REPO / "nd-unfolding/ref_g1/config.json").read_text())
    g1["code_sha256"] = update(g1["code_sha256"], made)
    g1["ibu1_config"] = OWN + "ibu1-config.json"
    made[OWN + "ref_g1-config.json"] = json.dumps(g1, indent=1) + "\n"
    pins = {**update({**prr_probe.CODE_PINS, **prr_ibu.CODE_PINS}, made), **ibu["code_sha256"], **g1["code_sha256"]}
    for rel in (*NEVER_PINNED, OWN + "ref_g1-config.json"):
        pins[rel] = digest(rel, made)
    made[OWN + "code-pins.json"] = json.dumps(dict(sorted(pins.items())), indent=1) + "\n"
    return made


if __name__ == "__main__":
    made = make()
    if sys.argv[1:] == ["--check"]:
        bad = [r for r, s in made.items() if (REPO / r).read_text() != s]
        print("differs: " + ", ".join(bad) if bad else "agrees")
        sys.exit(1 if bad else 0)
    if sys.argv[1:]:
        sys.exit("usage: make_pins.py [--check]")
    for r, s in made.items():
        (REPO / r).write_text(s)
