#!/usr/bin/env python3
"""Send the package of per-event weights to private Zenodo drafts, and compare every file with ours. It can't publish anything.

    python3 upload.py records.json STATE.json [--check] [--sandbox] [--at-once=N]

Whoever starts it has a Zenodo token with the one scope `deposit:write`, which doesn't allow publishing. The program asks for it, and what is typed isn't shown.
It is never written to a file, a log or a command line. start.sh starts this program in a session that goes on when the window is closed.

records.json (from mk_records.py) names, for each record, its metadata and its files with path, size and sha256. STATE.json holds the drafts' numbers and what
has arrived; it is made by the first start. The program can be stopped and started again at any time: it goes on with the files that are missing.
Every minute it says how much has arrived, and how fast it went in that minute. STATE.json.running shows that it is at work, so that nobody starts it a second time, on this machine or another.
 1. It makes the drafts that STATE.json doesn't have yet, and prints their page and reserved DOI.
 2. It puts the drafts' DOIs where records.json says "DOI of record 2" and so on. Where a draft that exists needs other metadata, it changes these fields and no
    others: what was written on the web page stays.
 3. It asks Zenodo which files are there, and sends those that are missing or wrong, three at a time or N (1 to 12). While it reads a file it calculates the sha256, which has to be ours, and the md5, which has to be the one that
    Zenodo calculated from what arrived. A file of the list that doesn't exist yet is named and left for a later start.
 4. It asks Zenodo for the list of files in each draft and compares names, sizes and md5. Its last line is DONE, or says what is missing.
--check does only step 4. --sandbox uses Zenodo's test site, with a token of that site.
Zenodo takes a file only as a whole. So a file that was under way when the program stopped, or whose connection broke, is sent again from its beginning.
It never deletes a file or a draft, and touches no record that isn't in STATE.json."""
import contextlib
import getpass
import hashlib
import http.client
import json
import os
import socket
import ssl
import sys
import threading
import time
import warnings
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote, urlsplit

SITE, TEST_SITE = "https://zenodo.org", "https://sandbox.zenodo.org"
AT_ONCE, MOST, TRIES, WAIT, BLOCK, TIMEOUT = 3, 12, 6, 30, 1 << 20, 900
MINUTE, SILENT = 60, 300                                                          # seconds between two signs of life; after how many without one it counts as ended
ON = "Type the same line again: it goes on where it stopped"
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
            c.connect()
            try:
                c.request(method, u.path + (f"?{u.query}" if u.query else ""), body=body, headers=head)
            except (BrokenPipeError, ConnectionResetError, ssl.SSLError):         # the last one over https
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


class Alive:
    """A line and a fresh STATE.json.running every minute."""

    def __init__(self, state):
        self.path, self.end, self.lock = state.path.with_name(state.path.name + ".running"), threading.Event(), threading.Lock()
        self.part, self.total = {}, 0
        self.thread = threading.Thread(target=self.run, daemon=True)
        me = f"{socket.gethostname()} {os.getpid()}"
        try:
            host, pid = self.path.read_text().split()
            if time.time() - self.path.stat().st_mtime < SILENT and not (host == socket.gethostname() and not Path(f"/proc/{pid}").exists()):
                raise Stop(f"it is already running, on {host}. If it isn't, wait {SILENT // 60} minutes")
        except (FileNotFoundError, ValueError):
            pass
        self.path.write_text(me + "\n")
        self.thread.start()

    def count(self, record, name, n):
        with self.lock:
            self.part[record, name] = n

    def run(self):
        before, t = None, time.monotonic()
        while not self.end.wait(MINUTE):
            with contextlib.suppress(OSError):
                self.path.touch()
            if self.total:
                with self.lock:
                    n = sum(self.part.values())
                now = time.monotonic()
                speed = "" if before is None or n < before else f", {(n - before) / 1e6 / (now - t):.1f} MB/s"    # fewer than before: a file began again
                before, t = n, now
                say(f"still running, {n / 1e9:.1f} of {self.total / 1e9:.1f} GB{speed}")

    def close(self):
        self.end.set()
        self.thread.join()
        with contextlib.suppress(OSError):
            self.path.unlink(missing_ok=True)


def linked(metadata, state):
    """The metadata with the drafts' DOIs in place; a link to a draft that doesn't exist yet is left out."""
    if "related_identifiers" not in metadata:
        return metadata
    doi = {f"DOI of {n}": s["doi"] for n, s in state.data.items()}
    links = [x | {"identifier": doi.get(x["identifier"], x["identifier"])} for x in metadata["related_identifiers"]]
    return metadata | {"related_identifiers": [x for x in links if not x["identifier"].startswith("DOI of ")]}


def drafts(z, site, records, state):
    for name, r in records.items():
        if name not in state.data:
            first = linked(r["metadata"], state)
            state.write()                                                         # a full disk is noticed before the draft is made
            try:
                d = z.once("POST", f"{site}/api/deposit/depositions", json.dumps({"metadata": first | {"prereserve_doi": True}}))
            except Again as e:                                                    # one try only: the draft may exist, and a second try would make a second one
                raise Stop(f"{name}: {e}. Look on Zenodo's page whether this draft was made; if so, delete it there. Then start again") from None
            entry = {"site": site, "id": d["id"], "bucket": d["links"]["bucket"], "doi": d["metadata"]["prereserve_doi"]["doi"], "sent": first}
            try:
                state.draft(name, entry)
            except OSError as e:
                raise Stop(f"{name}: draft {entry['id']} was made but couldn't be noted ({e}). Delete it on Zenodo's page before you start again") from None
        elif state.data[name]["site"] != site:
            raise Stop(f"{state.path} belongs to {state.data[name]['site']}")
    for name, r in records.items():
        s, meta = state.data[name], linked(r["metadata"], state)
        new = {k: v for k, v in meta.items() if s["sent"].get(k) != v}
        if new:
            page = f"{site}/api/deposit/depositions/{s['id']}"
            z.ask("PUT", page, json.dumps({"metadata": z.ask("GET", page)["metadata"] | new}))
            state.sent(name, meta)
            say(f"{name}: changed on the draft: {', '.join(sorted(new))}")
        total = sum(f["bytes"] for f in r["files"])
        say(f"{name}: {site}/deposit/{s['id']}  DOI {s['doi']}  {len(r['files'])} files, {total / 1e9:.1f} GB" + ("  STORAGE: raise it above 50 GB on the draft's page, \"Manage storage\"" if total > 50e9 else ""))


def own(do):
    """An error on our own disk isn't a broken connection."""
    try:
        return do()
    except OSError as e:
        raise Stop(f"our own disk: {e}") from None


def listed(z, site, s):
    """{name: (size, md5)} of the files that Zenodo has in a draft."""
    return {x["filename"]: (x.get("filesize"), str(x.get("checksum") or "").removeprefix("md5:")) for x in z.ask("GET", f"{site}/api/deposit/depositions/{s['id']}/files")}


def send(z, state, alive, record, f):
    """One file. Its md5 when it has arrived whole."""
    path = Path(f["path"])

    def once():
        sha, md5, n = hashlib.sha256(), hashlib.md5(), 0

        def blocks():
            nonlocal n
            with own(lambda: open(path, "rb")) as g:
                while b := own(lambda: g.read(BLOCK)):
                    sha.update(b); md5.update(b); n += len(b)
                    alive.count(record, f["name"], n)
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
        there = listed(z, site, s)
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
    number = [a.removeprefix("--at-once=") for a in flags if a.startswith("--at-once=")]
    flags = {a for a in flags if not a.startswith("--at-once=")}
    at_once = int(number[0]) if number and number[0].isascii() and number[0].isdigit() else AT_ONCE if not number else 0
    if len(paths) != 2 or not flags <= {"--check", "--sandbox"} or len(number) > 1 or not 1 <= at_once <= MOST:
        print(__doc__)
        return 2
    site = TEST_SITE if "--sandbox" in flags else SITE
    alive = None
    try:
        records, state = json.loads(Path(paths[0]).read_text()), State(paths[1])
        with warnings.catch_warnings():
            warnings.simplefilter("error", getpass.GetPassWarning)
            try:
                token = getpass.getpass(f"Token of {urlsplit(site).netloc} (it isn't shown), then Enter: ").strip()
            except getpass.GetPassWarning:
                raise Stop("this window would show the token") from None
        if not token.isalnum():
            raise Stop("that isn't a token")
        z = Zenodo(site, token)
        if "--check" not in flags:
            alive = Alive(state)
            drafts(z, site, records, state)
            every = [(n, f) for n, r in reversed(records.items()) for f in r["files"]]
            there = {n: listed(z, site, state.data[n]) for n in records}
            sent = {(n, f["name"]): state.data[n]["files"].get(f["name"], {}) for n, f in every}
            told = [(n, f) for n, f in every if sent[n, f["name"]].get("sha256") == f["sha256"]]
            lost = [(n, f) for n, f in told if there[n].get(f["name"]) != (f["bytes"], sent[n, f["name"]]["md5"])]
            todo = [(n, f) for n, f in every if (n, f) not in told or (n, f) in lost]
            if lost:
                say("Zenodo no longer has these, or has them wrong; they are sent again:", ", ".join(f"{n} {f['name']}" for n, f in lost))
            later = [f"{n} {f['name']}" for n, f in todo if not Path(f["path"]).is_file()]
            if later:
                say("not made yet, for a later start:", ", ".join(later))
            for n, f in every:
                alive.count(n, f["name"], 0 if (n, f) in todo else f["bytes"])
            alive.total = sum(f["bytes"] for _, f in every)
            stopped = threading.Event()

            def one(nf):
                if stopped.is_set():
                    return None
                try:
                    return send(z, state, alive, *nf)
                except BaseException:
                    stopped.set()
                    raise
            with ThreadPoolExecutor(at_once) as pool:
                try:
                    for x in [pool.submit(one, nf) for nf in todo if Path(nf[1]["path"]).is_file()]:
                        x.result()
                except KeyboardInterrupt:
                    alive.close()
                    say(f"STOPPED by hand. {ON}")
                    os._exit(130)                                                 # the transfers under way end here and not hours later
        if look(z, site, records, state):
            say("DONE: every file is there and right. Nothing is published. You can close this window")
            return 0
        say(f"NOT COMPLETE: the lines above say what is missing. {ON}")
        return 1
    except KeyboardInterrupt:
        say(f"STOPPED by hand. {ON}")
        return 130
    except Stop as e:
        say(f"STOP: {e}. When that is settled: {ON[0].lower()}{ON[1:]}")
        return 2
    except OSError as e:
        say(f"STOP: our own disk: {e}. When that is settled: {ON[0].lower()}{ON[1:]}")
        return 2
    finally:
        if alive:
            alive.close()


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
