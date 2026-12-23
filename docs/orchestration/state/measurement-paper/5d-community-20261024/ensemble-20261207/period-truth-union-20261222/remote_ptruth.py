"""Fill truth histograms from pinned version-2 inputs, read-only (period-truth-union-20261222). Runs on a NERSC login node.

Sent on stdin inside fetch_ptruth.sh. For each input file it checks the sha256, then fills the truth weights of the
truth-passing rows on two grids: the analysis fine grid, and the same grid with MINERvA's published pT edges added.
It writes one tar to stdout and a log to stderr. It writes, submits, changes and deletes nothing on NERSC, and every
file is opened O_NOATIME, so access times stay as they were.

The four run-period members come first, then truths.json, so they survive a later stop. Then one input of each other
class (the completeness check), then result.json. No cross section is formed here: build_ptruth.py does that at home.
Exit 0: everything; 4: the period members are complete and something after them is not; 3: a period member failed.
"""
import hashlib
import io
import json
import os
import stat
import sys
import tarfile
import time

import numpy as np

ROOT = "/pscratch/sd/j/josephrb/"
OUR_PT = (0.0, 0.07, 0.15, 0.25, 0.33, 0.4, 0.47, 0.55, 0.7, 0.85, 1.0, 1.25, 1.5, 2.5, 4.5)
UNION_PT = tuple(sorted({*OUR_PT, 0.075, 0.325, 0.475}))
CHUNK = 1 << 22


def say(*a):
    print(*a, file=sys.stderr, flush=True)


class Pinned:
    """A regular file, no link, opened O_NOATIME, whose bytes were hashed against the pin on this descriptor."""

    def __init__(self, path, digest):
        self.fh = os.fdopen(os.open(ROOT + path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NOATIME), "rb")
        st = os.fstat(self.fh.fileno())
        if not stat.S_ISREG(st.st_mode):
            raise RuntimeError(f"{path}: not a regular file")
        h = hashlib.sha256()
        for b in iter(lambda: self.fh.read(1 << 24), b""):
            h.update(b)
        if h.hexdigest() != digest:
            raise RuntimeError(f"{path}: sha256 {h.hexdigest()}, not {digest}")
        self.path, self.sha, self.key = path, digest, (st.st_size, st.st_mtime_ns)
        self.fh.seek(0)

    def close(self):
        st = os.fstat(self.fh.fileno())
        self.fh.close()
        if (st.st_size, st.st_mtime_ns) != self.key:
            raise RuntimeError(f"{self.path}: changed while it was read")
        say(f"OK {self.sha} {self.key[0]} {self.path}")
        return {"path": ROOT + self.path, "sha256": self.sha, "bytes": self.key[0]}


def flat_index(cols, edges):
    """np.histogramdd's bin of every row as a flat C-order index, -1 outside (s5e_trace.flat_index), in blocks of rows."""
    shape = tuple(len(e) - 1 for e in edges)
    n = len(cols[0])
    out = np.empty(n, np.int32)
    for a in range(0, n, CHUNK):
        ok, parts = True, []
        for c, e in zip(cols, edges):
            x = np.asarray(c[a:a + CHUNK], float)
            i = np.searchsorted(e, x, side="right") - 1
            i[x == e[-1]] = len(e) - 2
            ok = ok & (i >= 0) & (i < len(e) - 1)
            parts.append(np.clip(i, 0, len(e) - 2))
        f = np.ravel_multi_index(parts, shape)
        f[~ok] = -1
        out[a:a + CHUNK] = f
    return out


def fill(index, w, shape):
    ok = index >= 0
    return np.bincount(index[ok], weights=None if w is None else w[ok], minlength=int(np.prod(shape))).reshape(shape)


def load(z):
    """Edges, the truth-passing mask and the two grid indices of its rows."""
    edges = [np.asarray(z[f"edges_{i}"], float) for i in range(int(z["nedges"]))]
    if len(edges) != 5 or tuple(edges[0]) != OUR_PT:
        raise RuntimeError("the file's fine grid is not the analysis grid")
    m = np.asarray(z["pass_truth"], bool)
    g = z["MCgen"]
    if g.ndim != 2 or g.shape != (m.size, 5):
        raise RuntimeError(f"MCgen has shape {g.shape}")
    cols = [g[m, i] for i in range(5)]
    del g
    union = [np.asarray(UNION_PT, float)] + edges[1:]
    return edges, union, m, flat_index(cols, edges), flat_index(cols, union)


def histograms(edges, union, fi, ui, w):
    fs, us = tuple(len(e) - 1 for e in edges), tuple(len(e) - 1 for e in union)
    if not np.array_equal(fi >= 0, ui >= 0):
        raise RuntimeError("a row is inside one grid and outside the other")
    if not np.all(np.isfinite(w)):
        raise RuntimeError("a weight is not finite")
    return {"fine_sumw": fill(fi, w, fs), "fine_sumw2": fill(fi, w * w, fs), "fine_n": fill(fi, None, fs),
            "union_sumw": fill(ui, w, us), "union_sumw2": fill(ui, w * w, us), "union_n": fill(ui, None, us)}


def one_npz(path, digest):
    """An unfolding input that carries its own truth weights and truth denominator."""
    p = Pinned(path, digest)
    z = np.load(p.fh, allow_pickle=True)   # the bytes are the pinned ones; the unfolding reads them the same way
    edges, union, m, fi, ui = load(z)
    out = histograms(edges, union, fi, ui, np.asarray(z["w_truth"], float)[m])
    out.update(denom_nd=np.asarray(z["denom_nd"], float), flux=np.asarray(z["flux"], float),
               data_pot=np.float64(z["data_pot"]), n_nucleons=np.float64(z["n_nucleons"]))
    out.update({f"edges_{i}": e for i, e in enumerate(edges)}, union_pt=union[0])
    return out, {"files": [p.close()], "rows": int(m.size), "truth_rows": int(m.sum())}


def npy(path, digest):
    p = Pinned(path, digest)
    a = np.load(p.fh, allow_pickle=False)
    return a, p.close()


def universe(rows):
    """A universe: the central input's rows at the universe's truth weight. Its denominator is its own histogram (a
    detector universe) or its denominator-event weights over the bank's event coordinates (s5p_universe.py)."""
    p = Pinned(*rows["npz"])
    z = np.load(p.fh, allow_pickle=True)
    edges, union, m, fi, ui = load(z)
    files = [p.close()]
    wt, rec = npy(*rows["wt"])
    files.append(rec)
    if wt.shape != m.shape:
        raise RuntimeError(f"the universe weight has shape {wt.shape}")
    w = np.nan_to_num(wt.astype(np.float64)[m], nan=0.0, posinf=0.0, neginf=0.0)
    out = histograms(edges, union, fi, ui, w)
    if "denom_nd" in rows:
        dn, rec = npy(*rows["denom_nd"])
        dn = np.nan_to_num(dn.astype(np.float64), nan=0.0, posinf=0.0, neginf=0.0)
        files.append(rec)
    else:
        tdw, rec = npy(*rows["tdw"])
        files.append(rec)
        p = Pinned(*rows["cv"])
        z = np.load(p.fh, allow_pickle=True)
        cols = [z[k] for k in ("td_pt", "td_pz", "td_ea", "td_q3", "td_w")]
        if any(c.shape != tdw.shape for c in cols):
            raise RuntimeError("the denominator weights and coordinates differ in length")
        files.append(p.close())
        dn = fill(flat_index(cols, edges), np.nan_to_num(tdw.astype(np.float64), nan=0.0, posinf=0.0, neginf=0.0),
                  tuple(len(e) - 1 for e in edges))
    out["denom_nd"] = dn
    out.update({f"edges_{i}": e for i, e in enumerate(edges)}, union_pt=union[0])
    return out, {"files": files, "rows": int(m.size), "truth_rows": int(m.sum())}


def add(stream, name, raw):
    """One whole tar member, padded and flushed, so a later stop cannot cut it (tarfile's stream mode holds a block back)."""
    t = tarfile.TarInfo(name)
    t.size, t.mode = len(raw), 0o600
    stream.write(t.tobuf(tarfile.USTAR_FORMAT) + raw + b"\0" * (-len(raw) % 512))
    stream.flush()


def main(pins, stream):
    """pins: [(name, role, sha256, path)] in the order of work; a name's rows are consecutive."""
    items = {}
    for name, role, digest, path in pins:
        items.setdefault(name, {})[role] = (path, digest)
    done, failed, rc, first = {}, {}, 0, True
    for name, rows in items.items():
        period = name.startswith("period_")
        if first and not period:
            add(stream, "truths.json", json.dumps({"members": done, "failed": failed}, indent=1, sort_keys=True).encode())
            first = False
        t0 = time.time()
        try:
            arrays, meta = one_npz(*rows["npz"]) if set(rows) == {"npz"} else universe(rows)
            buf = io.BytesIO()
            np.savez_compressed(buf, **arrays)
            raw = buf.getvalue()
            done[name] = {**meta, "sha256": hashlib.sha256(raw).hexdigest(), "seconds": round(time.time() - t0, 1)}
        except Exception as e:                                       # one bad input must not cost the others
            failed[name] = f"{type(e).__name__}: {e}"
            say(f"FETCH-ERROR {name}: {failed[name]}")
            rc = 3 if period else max(rc, 4) if rc != 3 else 3
            continue
        add(stream, name + ".npz", raw)
        say(f"DONE {name} {done[name]['seconds']} s")
    add(stream, "result.json", json.dumps({"members": done, "failed": failed, "numpy": np.__version__, "rc": rc}, indent=1,
                                          sort_keys=True).encode())
    stream.write(b"\0" * 1024)
    stream.flush()
    say(f"end {time.strftime('%Y-%m-%dT%H:%M:%SZ', time.gmtime())} members={len(done)} failed={len(failed)} rc={rc}")
    return rc
