#!/usr/bin/env python3
"""The slim copy of a new event file with step P's rootio.py, unchanged, and what it doesn't check itself: that ROOT had no error while writing, and that the closed copy opens again with every
tree, every row, and a readable last row.   slim.py ROOTIO.py FILE COLUMNS.json data|mc OUT"""
import importlib.util
import json
import sys


def main(rootio, name, columns, kind, to):
    spec = importlib.util.spec_from_file_location("rootio", rootio)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    made, make = [], m.created
    m.created = lambda *a: made.append(make(*a)) or made[-1]
    got = m.slim(name, columns, kind, to)
    if len(made) != 1 or made[0].TestBit(m.ROOT.TFile.kWriteError):
        m.stop("the copy: a write failed")
    f = m.opened(to)
    if f.TestBit(m.ROOT.TFile.kRecovered):
        m.stop("the copy: it wasn't closed in the ordinary way")
    for n, rows in got["rows"].items():
        t = f.Get(n)
        if not t or t.GetEntries() != rows or (rows and t.GetEntry(rows - 1) <= 0):
            m.stop(f"the copy: {n} isn't whole")
    f.Close()
    print("WHOLE " + json.dumps(got), flush=True)


if __name__ == "__main__":
    main(*sys.argv[1:])
