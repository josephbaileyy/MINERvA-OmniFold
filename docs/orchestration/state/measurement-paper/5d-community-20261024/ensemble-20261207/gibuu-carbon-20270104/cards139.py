#!/usr/bin/env python3
"""The jobcards of gibuu-carbon-20270104: GiBUU with rescattering off, on carbon and on hydrogen.

    cards139.py write <frozen jobcard> <task> <input folder> <out>      write one task's card
    cards139.py check <frozen jobcard> <task> <input folder> <card>     exit 0 only if it differs from the frozen card as declared, and nowhere else

Tasks 2001-2008 are carbon, 2101-2104 hydrogen. 2201-2204 are the hydrogen tasks again, same seeds, with the note's own output settings.
Task 2000 is the small first run: a carbon task with a tenth of the ensembles. Its events are used for nothing.
The seeds, task * 7919 + 12345, are new: the note's carbon used tasks 1-80, the hydrogen sample 1000-1080.
Rescattering off is numTimeSteps = 0 (arXiv 2201.04664). Under CHANGE-1 and CHANGE-2:
  - inclusiveAnalysis = .true. and minimumEnergy = 0.0 write bound and slow free-energy nucleons;
  - QEp = .false. and kineticEnergyDetectionThreshold_nucleon = -1.0 prevent IsBelowThreshold from dropping slow in-medium nucleons on carbon
    without making pcut NaN;
  - printParticleVectors = .true. writes PertParticles_Init before forceDecays so L_init is free of hadron potential artifacts.
Hydrogen has mp3c_card.py's four changes too.
"""
import re
import sys

CARBON, HYDROGEN, OLD = tuple(range(2001, 2009)), (2101, 2102, 2103, 2104), {t + 100: t for t in range(2101, 2105)}
PROBE = 2000
MAX_PATH = 27                                     # the length of the old short link: GiBUU cuts off long file names
OFF = {
    ("input", "numtimesteps"): ("150", "0"),
    ("neutrinoanalysis", "inclusiveanalysis"): (".false.", ".true."),
    ("insertion", "minimumenergy"): ("0.005", "0.0"),
    ("nl_specificevent", "qep"): (".true.", ".false."),
    ("neutrinoanalysis", "kineticenergydetectionthreshold_nucleon"): ("0.", "-1.0"),
    ("input", "printparticlevectors"): (".false.", ".true."),
}
ON_H = {("target", "target_z"): ("6", "1"), ("target", "target_a"): ("12", "1"),
        ("neutrino_induced", "include2p2hqe"): ("T", "F"), ("input", "numensembles"): ("4000", "48000")}


def seed(task):
    task = OLD.get(task, task)
    if task not in (PROBE, *CARBON, *HYDROGEN):
        raise SystemExit(f"STOP task {task} is not declared")
    return task * 7919 + 12345


def declared(task):
    off = {k: v for k, v in OFF.items() if task not in OLD or k == ("input", "numtimesteps")}
    return {**off, **(ON_H if task in HYDROGEN or task in OLD else {}), **({("input", "numensembles"): ("4000", "400")} if task == PROBE else {})}


def make(frozen, task, folder):
    if not re.fullmatch(r"/[\w./-]+", folder) or len(folder) > MAX_PATH:
        raise SystemExit(f"STOP the input folder {folder!r} is no plain path of at most {MAX_PATH} characters")
    s, txt = seed(task), frozen
    for (_, name), (old, new) in declared(task).items():
        txt, n = re.subn(rf"(?im)^(\s*{name}\s*=\s*){re.escape(old)}(?![\w.])", rf"\g<1>{new}", txt)
        if n != 1:
            raise SystemExit(f"STOP {name}={old} found {n} times, not once")
    txt, n = re.subn(r"path_to_input='[^']*'", f"path_to_input='{folder}'", txt)
    if n != 1:
        raise SystemExit("STOP path_to_input not found once")
    return f"&initRandom\n      SEED={s}\n/\n{txt}"


def assignments(txt):
    """{(namelist, name): value}; a name given twice in one namelist stops."""
    out, nl = {}, None
    for raw in txt.splitlines():
        line = raw.split("!")[0].strip()
        if line[:1] in ("&", "$") and line:
            nl = line[1:].strip().lower()
        elif line == "/":
            nl = None
        elif "=" in line and nl is not None:
            k, v = line.split("=", 1)
            key = (nl, k.strip().lower())
            if key in out:
                raise SystemExit(f"STOP {key} is set twice")
            out[key] = v.strip()
    return out


def problems(frozen, task, folder, card):
    ref, got = assignments(frozen), assignments(card)
    want = {**declared(task), ("initrandom", "seed"): (None, str(seed(task)))}
    ref_path = ref.get(("input", "path_to_input"))
    if ref_path != f"'{folder}'":
        want[("input", "path_to_input")] = (ref_path, f"'{folder}'")
    diff = {k: (ref.get(k), got.get(k)) for k in {*ref, *got} if ref.get(k) != got.get(k)}
    return [f"{k}: {diff.get(k)}, declared {want.get(k)}" for k in sorted({*diff, *want}) if diff.get(k) != want.get(k)]


def main(argv):
    if len(argv) != 5 or argv[0] not in ("write", "check"):
        print(__doc__)
        return 2
    with open(argv[1]) as fh:
        frozen = fh.read()
    task, folder = int(argv[2]), argv[3]
    if argv[0] == "write":
        card = make(frozen, task, folder)
        with open(argv[4], "x") as fh:
            fh.write(card)
    else:
        with open(argv[4]) as fh:
            card = fh.read()
    bad = problems(frozen, task, folder, card)
    print(f"CARD {task} seed {seed(task)} {'PASS' if not bad else 'STOP ' + '; '.join(bad)}")
    return 3 if bad else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
