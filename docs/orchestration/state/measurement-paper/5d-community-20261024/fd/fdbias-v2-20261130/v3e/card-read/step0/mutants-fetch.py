"""Mutation runner for fetch-g1802b.py (package (b) step 0). Local only.

    python3 -I mutants-fetch.py

For each mutant it copies fetch-g1802b.py to a temp dir, applies one replacement whose anchor must occur exactly once,
and runs harness-fetch.py against the copy. A mutant counts as killed only if the harness exits nonzero, its inventory
equals the baseline's, its CASES tally agrees with its CASE lines, and the mutant's NAMED case fails.

Not mutated (each is a double guard, so a mutant would be equivalent):
- the size half of the blob check: a different size changes the git blob sha1;
- check_path's allowlist on listed files: entry_ok already requires path == config/G18_02b/<name>;
- the type check on the CommonParam reply: a non-dict reply already fails entry_ok;
- the duplicate-path check: listed paths are config/G18_02b/<name> and the generic path is outside it.
"""
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "fetch-g1802b.py")
HARNESS = os.path.join(HERE, "harness-fetch.py")

MUTANTS = [
    ("tag-check-gone", 'if obj.get("type") != "commit" or obj.get("sha") != TAG_COMMIT:', "if False:", "tag-mismatch"),
    ("tag-type-unchecked", 'if obj.get("type") != "commit" or obj.get("sha") != TAG_COMMIT:', "if obj.get(\"sha\") != TAG_COMMIT:", "tag-not-commit"),
    ("ref-name-unchecked", ' or ref.get("ref") != "refs/tags/" + TAG:', ":", "tag-wrong-ref"),
    ("annotated-no-hop", 'if obj.get("type") == "tag":', "if False:", "annotated-tag"),
    ("forbidden-regex-dead", 'FORBIDDEN_RE = re.compile(r"g18_02a", re.IGNORECASE)', 'FORBIDDEN_RE = re.compile(r"g18_02a_never")', "g1802a-entry"),
    ("listing-forbidden-gone", 'if not isinstance(name, str) or FORBIDDEN_RE.search(name) or FORBIDDEN_RE.search(str(e.get("path", ""))):', "if not isinstance(name, str):", "g1802a-dir-entry"),
    ("allow-any-path", "allowed = path in GENERIC or", "allowed = True or", "name-numeric-start"),
    ("entry-path-unchecked", "if want_path is not None and path != want_path:", "if False:", "common-wrong-path"),
    ("blob-sha-unchecked", "if len(data) != size or blob_sha1(data) != sha:", "if len(data) != size:", "blob-tampered"),
    ("raw-by-tag-name", 'data = fetch(RAW + "/" + commit + "/" + path)', 'data = fetch(RAW + "/" + TAG + "/" + path)', "pass"),
    ("subdir-printed", "subdirs.append(name)", 'subdirs.append(name); print("FETCH FILE config/G18_02b/" + name + " 0 " + "0" * 64)', "pass"),
    ("not-file-accepted", 'if typ != "file":\n            raise Fail("NOT-FILE")', 'if typ not in ("file", "symlink"):\n            raise Fail("NOT-FILE")', "symlink-entry"),
    ("no-files-unchecked", 'if not files:\n        raise Fail("NO-FILES")', "pass", "no-files"),
    ("out-exists-unchecked", 'if os.path.lexists(out):\n        raise Fail("OUT-EXISTS")', "pass", "out-exists"),
    ("dir-mode-open", "os.mkdir(out, 0o700)\n    os.chmod(out, 0o700)", "os.mkdir(out, 0o755)\n    os.chmod(out, 0o755)", "pass"),
    ("file-mode-open", "os.chmod(dest, 0o600)", "os.chmod(dest, 0o644)", "pass"),
    ("internal-text-printed", 'print("FETCH FAIL INTERNAL", flush=True)', 'print("FETCH FAIL INTERNAL " + str(sys.exc_info()[1]), flush=True)', "internal-no-text"),
    ("network-text-printed", 'except Exception:\n        raise Fail("NETWORK")', 'except Exception as e:\n        raise Fail("NETWORK " + str(e))', "network-error"),
    ("digest-wrong", "digest = hashlib.sha256(data).hexdigest()", "digest = hashlib.sha1(data).hexdigest()", "pass"),
    ("commit-constant", 'TAG_COMMIT = "15f29561b435fd7390cc35b5031a54100b703662"', 'TAG_COMMIT = "0123456789abcdef0123456789abcdef01234567"', "production-constants"),
    ("stderr-open", '    sys.stderr = open(os.devnull, "w")\n', "", "stderr-silenced"),
    ("json-reason", 'raise Fail("API-JSON")', 'raise Fail("NETWORK")', "bad-json"),
    ("list-type-unchecked", "if not isinstance(items, list):", "if False:", "listing-not-list"),
    ("sha-form-unchecked", "not isinstance(sha, str) or not HEX40.match(sha) or", "not isinstance(sha, str) or", "bad-sha-field"),
    ("usage-unchecked", 'if len(argv) != 2:\n        raise Fail("USAGE")', "pass", "usage"),
    ("parent-unchecked", 'if not os.path.isdir(parent) or os.path.islink(parent):\n        raise Fail("OUT-PARENT")', "pass", "out-parent-missing"),
    ("name-regex-open", 'NAME_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_.+-]*$")', 'NAME_RE = re.compile(r"^[A-Za-z0-9.][A-Za-z0-9_.+-]*$")', "name-numeric-start"),
    ("traversal-open", 'if any(p in ("", ".", "..") for p in parts):', "if False:", "name-traversal"),
    ("api-host-changed", 'API = "https://api.github.com/repos/" + REPO', 'API = "https://api.github.example/repos/" + REPO', "production-constants"),
]


def run(path):
    p = subprocess.run([sys.executable, "-I", "-B", HARNESS, path], capture_output=True, text=True, timeout=600)
    cases = dict(re.findall(r"^CASE ([a-z0-9-]+): (PASS|FAIL)", p.stdout, re.M))
    inv = re.search(r"^INVENTORY (.*)$", p.stdout, re.M)
    tally = re.search(r"^CASES (\d+) PASS (\d+) FAIL (\d+)$", p.stdout, re.M)
    return p.returncode, cases, (inv.group(1).split() if inv else None), tally


def main():
    rc, base, inv0, tally = run(SRC)
    if rc != 0 or not base or any(v != "PASS" for v in base.values()) or tally is None or int(tally.group(1)) != len(base):
        print("BASELINE FAIL")
        return 2
    print("BASELINE: %d cases, all PASS" % len(base))
    with open(SRC) as f:
        src = f.read()
    survivors = anchor_errors = 0
    for name, old, new, target in MUTANTS:
        if target not in base:
            print("MUTANT %s: ANCHOR-ERROR target %s not in inventory" % (name, target))
            anchor_errors += 1
            continue
        if src.count(old) != 1:
            print("MUTANT %s: ANCHOR-ERROR anchor occurs %d times" % (name, src.count(old)))
            anchor_errors += 1
            continue
        d = tempfile.mkdtemp(prefix="fetch-mut-")
        path = os.path.join(d, "fetch-g1802b.py")
        with open(path, "w") as f:
            f.write(src.replace(old, new))
        mrc, cases, inv, t = run(path)
        shutil.rmtree(d)
        nfail = sum(v == "FAIL" for v in cases.values())
        ok = (mrc != 0 and inv == inv0 and t is not None and int(t.group(1)) == len(cases) == len(inv0)
              and int(t.group(3)) == nfail and cases.get(target) == "FAIL")
        others = nfail - (1 if cases.get(target) == "FAIL" else 0)
        if ok:
            print("MUTANT %s: KILLED by %s (%d other failing cases)" % (name, target, others))
        else:
            survivors += 1
            print("MUTANT %s: NOT KILLED by %s (rc %s, target %s, %d failing)" % (name, target, mrc, cases.get(target), nfail))
    print("MUTANTS %d; not killed by their target: %d; anchor errors: %d" % (len(MUTANTS), survivors, anchor_errors))
    return 0 if survivors == 0 and anchor_errors == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
