"""Generate the stdin payload and connector using only the adjacent sources."""
import hashlib
from pathlib import Path
import sys

import production

HERE = Path(__file__).resolve().parent
SENT = ("job.sh", "setup_gibuu.sh", "inputs.py", "hc_flux.py", "hc_cards.py",
        "hc_combine.py", "production.py", "diagnostics.py", "pilot_gate.py", "wave_resources.py", "settings.json", "limits.json",
        "flux_phi_t.json", "frozen.job", "muon_bins.json")


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def render(d):
    s = (d/"submit_head.sh.in").read_bytes()
    manifest = b""
    for name in SENT:
        raw = (d/name).read_bytes()
        if b"@@END@@" in raw or b"\0" in raw:
            raise ValueError(name)
        manifest += f"{sha(raw)}  {name}\n".encode()
        s += f"put {name} {sha(raw)} {len(raw)} <<'@@END@@'\n".encode()
        s += raw + (b"" if raw.endswith(b"\n") else b"\n") + b"@@END@@\n"
    s += (d/"submit_tail.sh.in").read_bytes().replace(b"@PIN@", sha(manifest).encode())
    c = (d/"connect.sh.in").read_text().replace("@SL@", sha(s))
    c = c.replace("@SF@", sha((d/"fetch_remote.sh").read_bytes()))
    ready = "yes"
    try:
        production.resources(production.settings(d))
    except (ValueError, OSError, KeyError, TypeError):
        ready = "no"
    c = c.replace("@READY@", ready)
    return {"submit_remote.sh": s, "connect_gibuuchprod.sh": c.encode()}


if __name__ == "__main__":
    if sys.argv[1:] not in ([], ["--check"]):
        raise SystemExit("usage: build.py [--check]")
    for name, raw in render(HERE).items():
        path = HERE/name
        if sys.argv[1:]:
            if path.read_bytes() != raw:
                raise SystemExit(f"DIFFERS {name}")
        else:
            path.write_bytes(raw)
            if name == "connect_gibuuchprod.sh":
                path.chmod(0o700)
        print(sha(raw), name)
