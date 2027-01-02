"""Read the pinned fine pair and old T6 reference without changing access times."""
import hashlib
import io
import json
import os
from pathlib import Path
import stat
import sys

import diagnostics as diag
import hc_combine
import hc_flux
from hc_flux import require
import production


def read_pinned_bytes(path, pin, size=None):
    # A missing O_NOATIME or insufficient ownership is an error. Opening
    # without it would violate the read-only reference conditions.
    require(path.is_absolute() and path.resolve(strict=True) == path, "nonplain reference path")
    if not hasattr(os,"O_NOATIME"):
        raise OSError("O_NOATIME unavailable")
    fd = os.open(path,os.O_RDONLY | os.O_NOATIME | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd,"rb") as stream:
        st = os.fstat(stream.fileno())
        require(stat.S_ISREG(st.st_mode), "reference is not a regular file")
        require(size is None or st.st_size == size, "reference has another size")
        raw = stream.read()
    require(hashlib.sha256(raw).hexdigest() == pin, "reference has another SHA-256")
    return raw


def read_pinned(path,pin,size=None):
    with io.StringIO(read_pinned_bytes(path,pin,size).decode()) as stream:
        return hc_combine.grouped_events(stream)


def check(data):
    production.step(data)
    lim = data["production"]["limits"]
    settings = data["pilot"]["fine_input"]
    runs, faults = {}, []
    for n,spec in settings["runs"].items():
        file = Path(settings["folder"])/"gen"/n/"FinalEvents.dat"
        hydrogen = spec["target"]=="H"
        out = runs[n] = dict(path=str(file),sha256=spec["sha256"],target=spec["target"])
        log_file = file.with_name("gibuu.log")
        try:
            with io.StringIO(read_pinned_bytes(log_file,spec["log_sha256"]).decode(errors="replace")) as stream:
                log = diag.search(stream)
            out["pilot_log"] = dict(path=str(log_file),sha256=spec["log_sha256"],summary=log)
            require(diag.normal_log(log),"T1: pilot log does not end normally or contains error text")
        except (ValueError,OSError,OverflowError) as exc:
            faults.append(dict(path=str(log_file),reason=str(exc)))
        try:
            events = read_pinned(file,spec["sha256"])
            checks = diag.validate_events(events,hydrogen,lim)
            out.update(checks)
            t4 = checks["T4"]
            pos,neg = t4["positive_sum_w"],t4["negative_sum_w"]
            fraction = -neg/pos if pos > 0 else None
            t4["negative_over_positive"] = fraction
            if not hydrogen and (fraction is None or fraction > lim["negative_C_fraction"]):
                t4["ok"] = False
            if not checks["T3"]["ok"] or not t4["ok"]:
                faults.append(dict(path=str(file),reason="T3 or T4",failed=[k for k,v in checks.items() if not v["ok"]]))
                continue
            extra = diag.evaluate(events,hydrogen,1,None,data,diag.muon_bins(),hc_flux.source(),checks)
            out.update({k:extra[k] for k in ("T2","T6","T7","windows")})
        except (ValueError,OSError,OverflowError) as exc:
            faults.append(dict(path=str(file),reason=str(exc)))
    return dict(ok=not faults,selected_step_GeV=0.1 if not faults else None,
                settings_sha256=diag.digest(diag.HERE/"settings.json"),judgment_sha256=data["pilot"]["judgment_sha256"],
                runs=runs,faults=faults)


def old_carbon(data):
    item = data["production"]["old_carbon"]
    path = Path(item["file"])
    out = dict(path=str(path),sha256=item["sha256"])
    try:
        events = read_pinned(path,item["sha256"],item["size_bytes"])
        limits = data["production"]["limits"]
        weighted = [(rows,diag.event(rows,False,limits,key)[0][4])
                    for key,rows in events.items()]
        out["T6"] = diag.t6_rows(weighted,False)
        out["inner_protons_MeV"] = diag.inner_protons(weighted)
    except (ValueError,OSError,OverflowError) as exc:
        out["error"] = str(exc)
    return out


if __name__ == "__main__":
    result = check(production.settings())
    with Path("pilot_gate.json").open("x") as stream:
        print(json.dumps(result,indent=2,allow_nan=False),file=stream)
    for fault in result["faults"]:
        print("PILOT GATE",fault["path"],fault["reason"])
    sys.exit(0 if result["ok"] else 5)
