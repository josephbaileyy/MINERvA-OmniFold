#!/usr/bin/env python3
"""Send the package of per-event weights to private Zenodo drafts, and compare every file with ours. It can't publish anything.

    python3 upload.py records.json STATE.json [--check] [--sandbox]

Whoever starts it has a Zenodo token with the one scope `deposit:write`, which doesn't allow publishing. The program asks for it, and what is typed isn't shown.
It is never written to a file, a log or a command line. Start it inside `screen` or `tmux`: the transfer takes hours.

records.json (from mk_records.py) names, for each record, its metadata and its files with path, size and sha256. STATE.json holds the drafts' numbers and what
has arrived; it is made by the first start. The program can be stopped and started again at any time: it goes on with the files that are missing.
 1. It makes the drafts that STATE.json doesn't have yet, and prints their page and reserved DOI.
 2. Where records.json has new metadata for a draft that exists, it changes these fields and no others: what was written on the web page stays.
 3. It sends the files, three at a time. While it reads a file it calculates the sha256, which has to be ours, and the md5, which has to be the one that
    Zenodo calculated from what arrived. A file of the list that doesn't exist yet is named and left for a later start.
 4. It asks Zenodo for the list of files in each draft and compares names, sizes and md5. Its last line is DONE, or says what is missing.
--check does only step 4. --sandbox uses Zenodo's test site, with a token of that site.
It never deletes a file or a draft, and touches no record that isn't in STATE.json."""
import getpass
import hashlib
import http.client
import json
import os
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

SITE, TEST_SITE = "https://zenodo.org", "https://sandbox.zenodo.org"
AT_ONCE, TRIES, WAIT, BLOCK, TIMEOUT = 3, 6, 30, 1 << 20, 900
AGENT = "weights-upload/1.0"


class Stop(Exception):
    pass


class Again(Exception):
    """Worth another try."""


def say(*words):
    print(time.strftime("%H:%M:%S", time.gmtime()), *words, flush=True)


class Zenodo:
    def __init__(self, site, token):
        self.site, self.token = urlsplit(site), token

    def once(self, method, url, body=None, size=None):
        u = urlsplit(url)
        if (u.scheme, u.netloc) != (self.site.scheme, self.site.netloc):          # the token goes to Zenodo and nowhere else
            raise Stop(f"an address outside {self.site.netloc}")
        kind = http.client.HTTPSConnection if u.scheme == "https" else http.client.HTTPConnection
        c = kind(u.netloc, timeout=TIMEOUT)
        head = {"Authorization": f"Bearer {self.token}", "User-Agent": AGENT, "Accept": "application/json"}
        if size is not None:
            head |= {"Content-Type": "application/octet-stream", "Content-Length": str(size)}
        elif body is not None:
            head["Content-Type"] = "application/json"
        try:
            try:
                c.request(method, u.path + (f"?{u.query}" if u.query else ""), body=body, headers=head)
            except (BrokenPipeError, ConnectionResetError):
                pass                                                              # Zenodo may refuse a file before it has all of it, and says why
            r = c.getresponse()
            said = r.read()
        except (OSError, http.client.HTTPException) as e:
            raise Again(f"the connection broke ({type(e).__name__})") from None
        finally:
            c.close()
        if r.status == 429 or r.status >= 500:
            raise Again(f"Zenodo answered {r.status}")
        if r.status not in (200, 201):
            why = said[:300].decode(errors="replace").replace(self.token, "(token)")
            raise Stop(f"Zenodo answered {r.status}: {why}")
        try:
            return json.loads(said)
        except ValueError:
            raise Again("Zenodo's answer can't be read") from None

    def ask(self, method, url, body=None):
        return tries(lambda: self.once(method, url, body))


def tries(do, what=""):
    for i in range(1, TRIES + 1):
        try:
            return do()
        except Again as e:
            if i == TRIES:
                raise Stop(f"{what} {e}, {TRIES} times".strip()) from None
            say(f"{what} {e}; try {i + 1} of {TRIES} in {WAIT * i} s".strip())
            time.sleep(WAIT * i)


class State:
    """What is known about the drafts, written after every change."""

    def __init__(self, path):
        self.path, self.lock = Path(path), threading.Lock()
        self.data = json.loads(self.path.read_text()) if self.path.exists() else {}

    def draft(self, record, entry):
        with self.lock:
            self.data[record] = entry | {"files": {}}
            self.write()

    def sent(self, record, metadata):
        with self.lock:
            self.data[record]["sent"] = metadata
            self.write()

    def file(self, record, name, value):
        with self.lock:
            self.data[record]["files"][name] = value
            self.write()

    def write(self):
        new = self.path.with_name(self.path.name + ".new")
        new.write_text(json.dumps(self.data, indent=1) + "\n")
        os.replace(new, self.path)


def drafts(z, site, records, state):
    for name, r in records.items():
        if name not in state.data:
            try:
                d = z.once("POST", f"{site}/api/deposit/depositions", json.dumps({"metadata": r["metadata"] | {"prereserve_doi": True}}))
            except Again as e:                                                    # one try only: the draft may exist, and a second try would make a second one
                raise Stop(f"{name}: {e}. Look on Zenodo's page whether this draft was made; if so, delete it there. Then start again") from None
            state.draft(name, {"site": site, "id": d["id"], "bucket": d["links"]["bucket"], "doi": d["metadata"]["prereserve_doi"]["doi"], "sent": r["metadata"]})
        s = state.data[name]
        if s["site"] != site:
            raise Stop(f"{state.path} belongs to {s['site']}")
        new = {k: v for k, v in r["metadata"].items() if s["sent"].get(k) != v}
        if new:
            page = f"{site}/api/deposit/depositions/{s['id']}"
            z.ask("PUT", page, json.dumps({"metadata": z.ask("GET", page)["metadata"] | new}))
            state.sent(name, r["metadata"])
            say(f"{name}: changed on the draft: {', '.join(sorted(new))}")
        total = sum(f["bytes"] for f in r["files"])
        say(f"{name}: {site}/deposit/{s['id']}  DOI {s['doi']}  {len(r['files'])} files, {total / 1e9:.1f} GB" + ("  STORAGE: raise it above 50 GB on the draft's page, \"Manage storage\"" if total > 50e9 else ""))


def send(z, state, record, f):
    """One file. Its md5 when it has arrived whole."""
    path = Path(f["path"])

    def once():
        sha, md5, n = hashlib.sha256(), hashlib.md5(), 0

        def blocks():
            nonlocal n
            with open(path, "rb") as g:
                while b := g.read(BLOCK):
                    sha.update(b); md5.update(b); n += len(b)
                    yield b
        t = time.time()
        a = z.once("PUT", f"{state.data[record]['bucket']}/{quote(f['name'], safe='')}", blocks(), f["bytes"])
        if n != f["bytes"] or sha.hexdigest() != f["sha256"]:
            raise Stop(f"{f['name']}: our own file isn't the one of the list; what went up is wrong too")
        if a.get("size") != n or str(a.get("checksum", "")).removeprefix("md5:") != md5.hexdigest():
            raise Again("what arrived isn't what was sent")
        return md5.hexdigest(), time.time() - t

    if path.stat().st_size != f["bytes"]:
        raise Stop(f"{f['name']}: {path.stat().st_size} bytes, the list says {f['bytes']}")
    md5, t = tries(once, f"{record} {f['name']}:")
    state.file(record, f["name"], {"md5": md5, "bytes": f["bytes"], "sha256": f["sha256"]})
    say(f"{record} {f['name']}: arrived whole, {f['bytes'] / 1e6 / max(t, .001):.0f} MB/s")


def md5_of(f, sent):
    """The md5 of our file: from the transfer, or calculated now, if the file came another way."""
    if sent and sent["sha256"] == f["sha256"]:
        return sent["md5"]
    if not Path(f["path"]).is_file():
        return None
    sha, md5 = hashlib.sha256(), hashlib.md5()
    with open(f["path"], "rb") as g:
        while b := g.read(BLOCK):
            sha.update(b); md5.update(b)
    return md5.hexdigest() if sha.hexdigest() == f["sha256"] else None


def look(z, site, records, state):
    """Zenodo's own list of each draft against ours. True if everything is there and nothing else."""
    good = True
    for name, r in records.items():
        s = state.data.get(name)
        if not s:
            say(f"{name}: no draft yet"); good = False
            continue
        there = {x["filename"]: (x["filesize"], x["checksum"].removeprefix("md5:")) for x in z.ask("GET", f"{site}/api/deposit/depositions/{s['id']}/files")}
        ours = {f["name"]: f for f in r["files"]}
        wrong = [n for n, x in there.items() if n in ours and x != (ours[n]["bytes"], md5_of(ours[n], s["files"].get(n)))]
        lists = {"missing": sorted(set(ours) - set(there)), "wrong": sorted(wrong), "not in our list": sorted(set(there) - set(ours))}
        for word, names in lists.items():
            if names:
                say(f"{name}: {word}: {', '.join(names)}"); good = False
        say(f"{name}: {len(set(ours) & set(there)) - len(wrong)} of {len(ours)} files right")
    return good


def main(argv):
    flags = {a for a in argv if a.startswith("--")}
    paths = [a for a in argv if not a.startswith("--")]
    if len(paths) != 2 or not flags <= {"--check", "--sandbox"}:
        print(__doc__)
        return 2
    site = TEST_SITE if "--sandbox" in flags else SITE
    records, state = json.loads(Path(paths[0]).read_text()), State(paths[1])
    try:
        token = getpass.getpass("Zenodo token (deposit:write), not shown: ").strip()
        if not token.isalnum():
            raise Stop("that isn't a token")
        z = Zenodo(site, token)
        if "--check" not in flags:
            drafts(z, site, records, state)
            todo = [(n, f) for n, r in reversed(records.items()) for f in r["files"] if state.data[n]["files"].get(f["name"], {}).get("sha256") != f["sha256"]]
            later = [f"{n} {f['name']}" for n, f in todo if not Path(f["path"]).is_file()]
            if later:
                say("not made yet, for a later start:", ", ".join(later))
            stopped = threading.Event()

            def one(nf):
                if stopped.is_set():
                    return None
                try:
                    return send(z, state, *nf)
                except BaseException:
                    stopped.set()
                    raise
            with ThreadPoolExecutor(AT_ONCE) as pool:
                try:
                    for x in [pool.submit(one, nf) for nf in todo if Path(nf[1]["path"]).is_file()]:
                        x.result()
                except KeyboardInterrupt:
                    say("stopped; start it again to go on")
                    os._exit(130)
        if look(z, site, records, state):
            say("DONE: every file is there and right. Nothing is published.")
            return 0
        say("NOT COMPLETE: see above; start it again when the reason is gone")
        return 1
    except Stop as e:
        say("STOP", e)
        return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
