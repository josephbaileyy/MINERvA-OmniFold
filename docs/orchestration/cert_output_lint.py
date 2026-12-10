#!/usr/bin/env python3
"""Refuse a staged file that holds `ssh-keygen -L` output (a certificate listing: both MARKERS, its signing-CA and key-id field labels).

Such a listing is metadata, not a credential, but it is kept out of the tree (the compute-director's ruling of
2026-12-10, after a receipt committed one). A connect's cert check is recorded as one line instead, for example
"cert check rc=0, valid until <time>", taken from the command's output.

    cert_output_lint.py            check the staged files (git diff --cached; added, copied, modified, renamed)
    cert_output_lint.py --self-test

The files already on main when this check landed are exempted by exact path (EXEMPT) until the director rules on
them; an exempted path that is staged with a change is still checked. A committer who did nothing wrong can always
pass: replace the listing with the one-line summary.
"""
from __future__ import annotations

import subprocess
import sys

SIGNING, KEY_ID = "Signing" + " CA:", "Key" + " ID:"  # split, so this file is not itself a listing
MARKERS = (SIGNING, KEY_ID)

EXEMPT = frozenset({
    "docs/orchestration/state/ptmc-20261127/receipts/pilot-diag/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/post-fetch-20261201/fetch/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/post-fetch-20261201/post/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/repilot-run/0-iris/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/repilot-run/1-retool/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/repilot-run/2-pilot/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/repilot-run/2-pilot/sacct-cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/repilot-run/3-post-pilot/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/replicas-hold-20261130/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/replicas-hold-20261130/estimate-20261130T1751Z/cert2.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/replicas-submit-20261130/cert.txt",
    "docs/orchestration/state/ptmc-20261127/receipts/score-20261201/rows-fetch/cert.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/fetch-ua-20261206/cert-fetch.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding-u1/receipts/submit-ua-20261206/cert-submit.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-20261202/cert-at-launch.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-20261202/cert-check.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/cert-fetch-run2.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch-run2-20261203/fetch-run2-20261203.cert.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/fetch2-20261202/cert-check.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/submit-20261202/cert-check.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/submit-run2-20261203/cert-check.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding1/receipts/submit2-20261202/cert-check.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/cvread-20261206/cert-cvread.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/fetch-20261206/cert-fetch.txt",
    "docs/orchestration/state/v2-20261130/eavail139/binding3/receipts/submit-20261206/cert-submit.txt",
    "docs/orchestration/state/v2-20261130/eavail139/defratio-20261208/receipts/submit-20261208/cert-submit.txt",
    "docs/orchestration/state/v2-20261130/eavail139/inventory/run-20261201/cert.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206/cert-hpss.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206b/cert-hpss-b.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206c/cert-hpss-c.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/hpss-20261206d/cert-hpss-d.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/hpss/receipts/probe-htar-20261206/cert-probe.txt",
    "docs/orchestration/state/v2-20261130/eavail139/scoping-order3/receipts/atime-20261206/cert-atime.txt",
})


def is_cert_listing(data: bytes) -> bool:
    """Whether the bytes hold both markers of an ssh-keygen -L listing."""
    text = data.decode("utf-8", "replace")
    return all(m in text for m in MARKERS)


def staged() -> list[str]:
    out = subprocess.run(["git", "diff", "--cached", "--name-only", "--diff-filter=ACMR", "-z"],
                         check=True, capture_output=True).stdout
    return [p for p in out.decode().split("\0") if p]


def staged_blob(path: str) -> bytes:
    return subprocess.run(["git", "show", f":{path}"], check=True, capture_output=True).stdout


def problems(paths, read, base_exempt=None) -> list[str]:
    """The staged paths that hold a cert listing. An exempt path is refused only if its staged bytes differ from
    its bytes at HEAD (base_exempt(path) returns those, or None)."""
    bad = []
    for p in paths:
        data = read(p)
        if not is_cert_listing(data):
            continue
        if p in EXEMPT and base_exempt is not None and base_exempt(p) == data:
            continue
        bad.append(p)
    return bad


def head_blob(path: str):
    r = subprocess.run(["git", "show", f"HEAD:{path}"], capture_output=True)
    return r.stdout if r.returncode == 0 else None


def check() -> int:
    bad = problems(staged(), staged_blob, head_blob)
    if bad:
        print(f"refusing: these staged files hold ssh-keygen -L output ({SIGNING!r} and {KEY_ID!r}).")
        print("Replace each with one line, e.g. \"cert check rc=0, valid until <time>\", from the command's output:")
        for p in bad:
            print(f"  {p}")
        return 1
    return 0


def self_test() -> int:
    listing = f"x.pub:\n  Type: ssh-rsa-cert-v01@openssh.com user certificate\n  {SIGNING} RSA SHA256:abc\n  {KEY_ID} \"u\"\n".encode()
    one_line = b"cert check rc=0, valid until 2026-12-10T13:00:29\n"
    ex = sorted(EXEMPT)[0]
    files = {"new/cert.txt": listing, "new/ok.txt": one_line, "half.txt": f"{SIGNING} only\n".encode(), ex: listing}
    head = {ex: listing}
    cases = [
        ("a new listing is refused", problems(["new/cert.txt"], files.get, head.get), ["new/cert.txt"]),
        ("the one-line summary passes", problems(["new/ok.txt"], files.get, head.get), []),
        ("one marker alone passes", problems(["half.txt"], files.get, head.get), []),
        ("an unchanged exempt path passes", problems([ex], files.get, head.get), []),
        ("a changed exempt path is refused", problems([ex], {ex: listing + b"more\n"}.get, head.get), [ex]),
        ("an exempt path with no HEAD blob is refused", problems([ex], files.get, {}.get), [ex]),
    ]
    failed = [name for name, got, want in cases if got != want]
    if len(EXEMPT) != 33:
        failed.append(f"EXEMPT has {len(EXEMPT)} paths, not the 33 on main when this landed")
    for f in failed:
        print(f"SELF-TEST FAIL: {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(self_test() if sys.argv[1:] == ["--self-test"] else check())
