#!/usr/bin/env python3
"""NEUT (NuHepMC / HepMC3 ASCII, as neutvect-converter writes it) -> the flat 5D observables of nuwro_to_flat_5d.C.

    neut_to_flat_5d.py IN.hepmc3 OUT.npz

The specification is nuwro_to_flat_5d.C: every branch below is computed exactly as that file computes it, from the
NEUT event record instead of NuWro's. One row per event (no selection); nTotal = the number of events read.

  cc      1 if NEUT.Mode is a charged-current mode (0 < |Mode| < 30), else 0 (NuWro: e->flag.cc)
  pt, pz  the LAST final-state mu+- in record order: sqrt(px^2+py^2)/1000, pz/1000 (GeV); -9999 if none
  eavail  over final-state particles, E in GeV: +E for 22 and 111, +(E - 0.13957) for +-211, +(E - 0.93827) for 2212
  Enu     the incoming beam particle's E / 1000; -9999 if absent
  W       theta = acos(clamp(pz/|p_mu|)); Q2w = 4 Enu Emu sin^2(theta/2); w2 = MN^2 + 2 (Enu - Emu) MN - Q2w;
          sqrt(w2) if w2 > 0 else 0 (MN = 0.939565); -9999 unless Enu > 0, Emu > 0 and |p_mu| > 0
  Q2,q0,q3  q0 = Enu - Emu; Q2 = |k - p_mu|^2 - q0^2 with k the beam 3-vector; q3 = sqrt(Q2 + q0^2); same -9999 rule
  weight  the run's flux-averaged total cross section in cm^2 per nucleon (NuHepMC pb x 1e-36), constant
  dyn     the signed NEUT.Mode (NEUT's channel code, NOT NuWro's dyn numbering)
  hitnuc  the struck nucleon's PDG (status 21); a free-proton target (status 20, PDG 1000010010) gives 2212; else 0.
          In coherent modes the status-21 particle is the whole nucleus, so hitnuc is its PDG (e.g. 1000060120).
  blocked 1 if the event has status-31 (PauliBlocked) particles and no final-state (status 1) particle other than the
          nuclear-remnant placeholder (PDG 2009900000), else 0 (an extra branch, not in NuWro's tree). NEUT keeps such
          events in the file and in its run total; with no final muon (pt = -9999) they never enter a bin, while nTotal
          counts them. A coherent event marks its outgoing nucleus status 31 but keeps a final muon: not blocked.

Statuses (NuHepMC, as declared in the file's own NuHepMC.ParticleStatusInfo): 1 UndecayedPhysical (final state),
4 IncomingBeam, 20 TargetParticle, 21 StruckNucleon. The reader REFUSES (exit 2) a file whose header does not declare those
four statuses with those names, has no event, or carries no positive run flux-averaged total cross section.

Outputs are NEUT-derived: nothing they hold is published until NEUT's terms are known (the director, 2026-12-19).
"""
import math
import sys

import numpy as np

MPI, MP, MN = 0.13957, 0.93827, 0.939565      # GeV, as nuwro_to_flat_5d.C:44
NEED_STATUS = {1: "UndecayedPhysical", 4: "IncomingBeam", 20: "TargetParticle", 21: "StruckNucleon"}
FREE_PROTON = 1000010010
REMNANT = 2009900000
BRANCHES = ("cc", "pt", "pz", "eavail", "W", "weight", "Enu", "Q2", "q0", "q3", "dyn", "hitnuc", "blocked")
INT_BRANCHES = {"cc", "dyn", "hitnuc", "blocked"}


class Refused(Exception):
    pass


def events(lines):
    """Yield (attrs, particles, run) per event. attrs: event-level (id 0) attributes; particles: list of
    (pdg, px, py, pz, e, status) in record order. run: run-level attributes, filled before the first event."""
    run, attrs, parts, in_event = {}, None, None, False
    for raw in lines:
        line = raw.rstrip("\n")
        if not line:
            continue
        tag = line[0]
        if tag == "E" and line.startswith("E "):
            if in_event:
                yield attrs, parts, run
            attrs, parts, in_event = {}, [], True
        elif tag == "A" and line.startswith("A "):
            f = line.split(" ", 3)
            if not in_event:                                   # run-level: "A <name> <value>"
                name, _, value = line[2:].partition(" ")
                run[name] = value
            elif len(f) >= 4 and f[1] == "0":                  # event-level: "A 0 <name> <value>"
                attrs[f[2]] = f[3]
        elif tag == "P" and line.startswith("P ") and in_event:
            f = line.split()
            # P id parent pdg px py pz e m status
            parts.append((int(f[3]), float(f[4]), float(f[5]), float(f[6]), float(f[7]), int(f[9])))
        elif line.startswith("HepMC::Asciiv3-END_EVENT_LISTING"):
            break
    if in_event:
        yield attrs, parts, run


def check_run(run):
    ids = {int(x) for x in run.get("NuHepMC.ParticleStatusIDs", "").split()}
    for s, name in NEED_STATUS.items():
        if s not in ids or run.get(f"NuHepMC.ParticleStatusInfo[{s}].Name", "").strip() != name:
            raise Refused(f"status {s} is not declared as {name}")
    try:
        fatx = float(run.get("NuHepMC.FluxAveragedTotalCrossSection", "nan"))
    except ValueError:
        fatx = float("nan")
    if not (fatx > 0 and math.isfinite(fatx)):
        raise Refused("no positive NuHepMC.FluxAveragedTotalCrossSection")
    return fatx


def observables(attrs, parts, weight_cm2):
    mode = int(attrs["NEUT.Mode"])
    row = {"cc": 1 if 0 < abs(mode) < 30 else 0, "dyn": mode, "weight": weight_cm2}
    beam = next((p for p in parts if p[5] == 4), None)
    enu = beam[4] / 1000.0 if beam else -9999.0
    pt = pz = W = -9999.0
    emu = pmu = -9999.0
    mx = my = mz = 0.0
    eavail = 0.0
    for pdg, px, py, pzr, e, st in parts:
        if st != 1:
            continue
        E = e / 1000.0
        if pdg in (13, -13):
            pz = pzr / 1000.0
            pt = math.sqrt(px * px + py * py) / 1000.0
            emu = E
            pmu = math.sqrt(px * px + py * py + pzr * pzr) / 1000.0
            mx, my, mz = px / 1000.0, py / 1000.0, pzr / 1000.0
        elif pdg == 22 or pdg == 111:
            eavail += E
        elif pdg in (211, -211):
            eavail += E - MPI
        elif pdg == 2212:
            eavail += E - MP
    q2 = q0 = q3 = -9999.0
    if enu > 0 and emu > 0 and pmu > 0:
        c = max(-1.0, min(1.0, pz / pmu))
        th = math.acos(c)
        q2w = 4.0 * enu * emu * math.sin(th / 2.0) ** 2
        w2 = MN * MN + 2.0 * (enu - emu) * MN - q2w
        W = math.sqrt(w2) if w2 > 0 else 0.0
        kx, ky, kz = beam[1] / 1000.0, beam[2] / 1000.0, beam[3] / 1000.0
        dx, dy, dz = kx - mx, ky - my, kz - mz
        q0 = enu - emu
        q2 = (dx * dx + dy * dy + dz * dz) - q0 * q0
        q3 = math.sqrt(q2 + q0 * q0)
    struck = next((p for p in parts if p[5] == 21), None)
    target = next((p for p in parts if p[5] == 20), None)
    if struck is not None:
        hit = struck[0]
    elif target is not None and target[0] == FREE_PROTON:
        hit = 2212
    else:
        hit = 0
    blocked = 1 if (any(p[5] == 31 for p in parts)
                    and not any(p[5] == 1 and p[0] != REMNANT for p in parts)) else 0
    row.update(pt=pt, pz=pz, eavail=eavail, W=W, Enu=enu, Q2=q2, q0=q0, q3=q3, hitnuc=hit, blocked=blocked)
    return row


def convert(path):
    cols = {k: [] for k in BRANCHES}
    fatx = None
    with open(path) as fh:
        for attrs, parts, run in events(fh):
            if fatx is None:
                fatx = check_run(run)
            r = observables(attrs, parts, fatx * 1e-36)
            for k in BRANCHES:
                cols[k].append(r[k])
    if fatx is None:
        raise Refused("no event in the file")
    out = {k: np.asarray(v, dtype=np.int32 if k in INT_BRANCHES else np.float64) for k, v in cols.items()}
    out["nTotal"] = np.asarray(len(cols["cc"]), dtype=np.float64)
    out["fatx_pb_per_nucleon"] = np.asarray(fatx, dtype=np.float64)
    return out


def main(argv):
    if len(argv) != 3:
        print(__doc__.splitlines()[2].strip(), file=sys.stderr)
        return 2
    try:
        out = convert(argv[1])
    except (Refused, KeyError, ValueError, IndexError, OSError) as e:
        print(f"neut_to_flat_5d: REFUSED: {type(e).__name__}: {e}", file=sys.stderr)
        return 2
    with open(argv[2], "xb") as fh:
        np.savez(fh, **out)
    print(f"neut_to_flat_5d: wrote {argv[2]} with {int(out['nTotal'])} events")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
