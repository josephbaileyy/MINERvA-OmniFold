"""At home, compare below-20-GeV carbon in the M205 muon bins with a common flux."""
import argparse
import bisect
import json
import math
from pathlib import Path
import re
import sys

import diagnostics as diag
import hc_combine
import hc_flux
from hc_flux import require
import production


def density(path, pin):
    require(diag.digest(path) == pin, "old sampling flux digest")
    d = json.loads(path.read_text())
    edges, content = d["edges"], d["content"]
    require(len(edges) == len(content)+1 and len(content) > 0
            and all(math.isfinite(x) for x in edges)
            and all(math.isfinite(x) and x >= 0 for x in content)
            and all(a < b for a,b in zip(edges,edges[1:])), "old sampling flux format")
    return [(a,b,w/(b-a)) for a,b,w in zip(edges,edges[1:],content)]


def area(bins, lo, hi):
    return math.fsum(v*max(0,min(b,hi)-max(a,lo)) for a,b,v in bins)


def lookup(bins, e):
    first, last = bins[0][0], bins[-1][1]
    if not first <= e < last:
        return 0
    i = bisect.bisect_right(bins, (e, math.inf, math.inf))-1
    return bins[i][2]


def common_flux(old, new):
    # Both measures are restricted to [0,20) for this comparison. Confirm
    # support before evaluating any events, including gaps with no old events.
    edges = sorted({0,20,*(x for b in old+new for x in b[:2] if 0 < x < 20)})
    for a,b in zip(edges,edges[1:]):
        e = (a+b)/2
        require(not lookup(new,e) or lookup(old,e) > 0, f"old sampling flux lacks support at {e} GeV")
    a, b = area(old,0,20), area(new,0,20)
    require(a > 0 and b > 0, "empty below-20 sampling flux")
    def correction(e):
        sample_density = lookup(old,e)
        require(sample_density > 0,f"old event outside sampling support at {e} GeV")
        return (lookup(new,e)/b)/(sample_density/a)
    return correction, area(new,0,100)/b


def read_manifest(path, root, pin):
    require(diag.digest(path) == pin, "old carbon manifest digest")
    files = {}
    for line in path.read_text().splitlines():
        fmt = re.fullmatch(r"([0-9a-f]{64})  ([A-Za-z0-9._/-]+)",line)
        require(fmt is not None, "old carbon manifest line")
        sha, rel = fmt.groups()
        p = Path(rel)
        require(not p.is_absolute() and ".." not in p.parts
                and p.name=="FinalEvents.dat" and p not in files, "old carbon event path")
        full = root/p
        require(full.resolve().is_relative_to(root.resolve()) and not full.is_symlink(), "old carbon file escapes root")
        files[p] = sha
    require(files and len(set(files.values())) == len(files), "empty or duplicate old sample")
    return [(root/p,sha) for p,sha in files.items()]


def per_sample(files, bins, modifier, limits):
    seen, records = set(), []
    for path, pin in files:
        require(pin not in seen and diag.digest(path) == pin, f"duplicate or changed file: {path}")
        seen.add(pin)
        groups = hc_combine.events(path)
        require(len({r for r,_ in groups}) == 1, f"run count: {path}")
        ws = {i: [] for i in bins[2]}
        for key, rows in groups.items():
            m, _, e = diag.event(rows,False,limits,key)
            if 0 <= e < 20:
                i = diag.muon_bin(m,bins)
                if i is not None:
                    ws[i].append(modifier(m[4],e))
        records.append({i:diag.moment(weights) for i,weights in ws.items()})
    require(records, "empty comparison sample")
    return {i:diag.mean_moment([r[i] for r in records],len(records)) for i in sorted(bins[2])}


def compare(old_files,new_files,old_flux,new_flux,k,tables,bins,limits):
    old_scale, new_scale = common_flux(old_flux,new_flux)
    old = per_sample(old_files,bins,lambda w,e: w*old_scale(e),limits)
    new = per_sample(new_files,bins,lambda w,e: diag.signed_weight(w,e,k,tables)*new_scale,limits)
    return {i:dict(old=a,new=b,difference=b["sum_w"]-a["sum_w"],
                   difference_stat=math.sqrt(a["sum_w2"]+b["sum_w2"]),
                   new_over_old=b["sum_w"]/a["sum_w"] if a["sum_w"] > 0 else None)
            for i,a in old.items() for b in (new[i],)}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("old-root","old-manifest","old-flux","production-root","grids","out"):
        p.add_argument(f"--{name}",type=Path,required=True)
    for name in ("old-manifest-sha256","old-flux-sha256","production-json-sha256"):
        p.add_argument(f"--{name}",required=True)
    a = p.parse_args()
    base = a.production_root
    data = production.settings()
    k = production.step(data)
    report_path = base/"production.json"
    require(diag.digest(report_path) == a.production_json_sha256, "production report digest")
    report = json.loads(report_path.read_text())
    require(report["schema"] == "gibuu-ch-production/1" and not report["stop_use"]
            and report["settings_sha256"] == diag.digest(diag.HERE/"settings.json")
            and report["selected_step_GeV"] == k/10, "production report has no usable sample for these settings")
    production.directory_ids(base/"gen",data)
    new_files = [(base/"gen"/str(n)/"FinalEvents.dat",report["runs"][str(n)]["event_sha256"])
                 for n in production.run_ids(data) if production.target(data,n)[0] == "C"]
    old_files = read_manifest(a.old_manifest,a.old_root,a.old_manifest_sha256)
    old = density(a.old_flux,a.old_flux_sha256)
    source = [(a/10,b/10,v/((b-a)/10)) for a,b,v in hc_flux.source()]
    tables = hc_flux.checked(a.grids)
    cells = compare(old_files,new_files,old,source,k,tables,diag.muon_bins(),data["production"]["limits"])
    with a.out.open("x") as stream:
        print(json.dumps(dict(schema="gibuu-ch-carbon-below20/1",cells=cells,
                              old_runs=len(old_files),new_runs=len(new_files),
                              old_manifest_sha256=a.old_manifest_sha256,old_flux_sha256=a.old_flux_sha256,
                              production_json_sha256=a.production_json_sha256),
                         indent=2,allow_nan=False),file=stream)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"STOP {exc}")
