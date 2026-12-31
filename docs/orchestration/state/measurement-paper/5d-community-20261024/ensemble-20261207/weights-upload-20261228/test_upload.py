#!/usr/bin/env python3
"""Tests of upload.py against a stand-in for Zenodo on this machine: python3 -B test_upload.py. Nothing leaves the machine."""
import contextlib
import hashlib
import io
import json
import os
import shutil
import signal
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import warnings
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest import mock
from urllib.parse import unquote

import upload as U

TOKEN = "Secret0Token1"


class Stand(BaseHTTPRequestHandler):
    """The four requests that upload.py makes, as Zenodo's pages describe them. `faults`: name of a file -> list of what goes wrong, one per try."""
    def log_message(self, *a):
        pass

    def reply(self, code, body):
        b = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code); self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def go(self):
        s = self.server
        s.calls.append((self.command, self.path))
        if self.headers["Authorization"] != f"Bearer {s.token}":
            return self.reply(401, {"message": "bad " + str(self.headers["Authorization"])})
        n = int(self.headers.get("Content-Length") or 0)
        part = self.path.strip("/").split("/")
        if self.command == "POST" and self.path == "/api/deposit/depositions":
            meta = json.loads(self.rfile.read(n))["metadata"]
            if "DOI of" in json.dumps(meta):
                return self.reply(400, {"message": "not an identifier"})
            if s.no_answer:
                return self.reply(502, b"")
            i = 100 + len(s.drafts); s.drafts[i] = {"meta": meta, "files": {}}
            return self.reply(201, {"id": i, "links": {"bucket": f"{s.elsewhere or s.base}/api/files/b{i}"}, "metadata": {"prereserve_doi": {"doi": f"10.5072/zenodo.{i}"}}})
        if self.command == "PUT" and part[:2] == ["api", "files"]:
            name, files = unquote(part[3]), s.drafts[int(part[2][1:])]["files"]
            bad = s.faults.get(name) or [None]
            what = bad.pop(0)
            if what == "meet":                                                    # goes on when as many files as the barrier wants are under way
                with s.lock:
                    s.now += 1; s.most = max(s.most, s.now)
                with contextlib.suppress(threading.BrokenBarrierError):
                    s.barrier.wait(5)
                time.sleep(.1)                                                    # time for one too many to come
                with s.lock:
                    s.now -= 1
                what = None
            if what == "wait":
                s.reached.set(); s.go_on.wait(20); what = None
            if what == "cut":
                self.rfile.read(n // 2); self.connection.close(); return None
            if what == "full":
                self.close_connection = True
                return self.reply(400, {"message": "Bucket quota exceeded."})
            b = self.rfile.read(n)
            if what == "busy":
                return self.reply(503, b"")
            if what == "slow down":
                return self.reply(429, b"")
            files[name] = b[:-1] if what == "short" else b"x" + b[1:] if what == "changed" else b
            return self.reply(201, {"key": name, "size": len(files[name]), "checksum": "md5:" + hashlib.md5(files[name]).hexdigest()})
        if self.path.startswith("/api/deposit/depositions/") and part[-1].isdigit() and self.command in ("GET", "PUT"):
            d = s.drafts[int(part[-1])]
            if self.command == "PUT":
                d["meta"] = json.loads(self.rfile.read(n))["metadata"]
            return self.reply(200, {"id": int(part[-1]), "metadata": d["meta"]})
        if self.command == "GET" and part[-1] == "files":
            return self.reply(200, [{"filename": k, "filesize": len(v), "checksum": None if s.no_sum else hashlib.md5(v).hexdigest()} for k, v in s.drafts[int(part[-2])]["files"].items()])
        return self.reply(404, {"message": "no such page"})
    do_GET = do_POST = do_PUT = do_DELETE = go


class Upload(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        self.serve()
        self.records = {}
        for i in (1, 2):
            files = []
            for k in range(4):
                p = self.d / f"r{i}-{k}.h5"
                p.write_bytes(bytes([i, k]) * (300000 + 7 * k))
                files.append({"name": p.name, "path": str(p), "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
            self.records[f"record {i}"] = {"metadata": {"title": f"part {i}"}, "files": files}

    def serve(self, certificate=None):
        """The stand-in, over https if there is a certificate."""
        s = self.s = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
        if certificate:
            c = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            c.load_cert_chain(certificate)
            s.socket = c.wrap_socket(s.socket, server_side=True)
        s.base, s.token, s.calls, s.drafts, s.faults, s.no_answer, s.elsewhere = f"{'https://localhost' if certificate else 'http://127.0.0.1'}:{s.server_port}", TOKEN, [], {}, {}, False, None
        s.no_sum = False
        s.lock, s.now, s.most = threading.Lock(), 0, 0
        s.reached, s.go_on = threading.Event(), threading.Event()
        threading.Thread(target=s.serve_forever, args=(.02,), daemon=True).start()
        s.handle_error = lambda *a: None                                          # a connection that upload.py gave up
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown)

    def run_it(self, *flags, token=TOKEN):
        (self.d / "records.json").write_text(json.dumps(self.records))
        said = io.StringIO()
        with mock.patch.object(U, "SITE", self.s.base), mock.patch.object(U, "WAIT", 0), mock.patch.object(U, "BLOCK", 65536), \
                mock.patch("getpass.getpass", return_value=token), contextlib.redirect_stdout(said):
            rc = U.main([str(self.d / "records.json"), str(self.d / "state.json"), *flags])
        self.said = said.getvalue()
        self.assertNotIn(token, self.said)
        if (self.d / "state.json").exists():
            self.assertNotIn(TOKEN, (self.d / "state.json").read_text())
        self.assertEqual([p.name for p in self.d.glob("*.running")], [])
        self.assertTrue(all(m in ("GET", "POST", "PUT") and "actions" not in p for m, p in self.s.calls))        # nothing is deleted or published
        return rc

    def puts(self):
        return [p.rsplit("/", 1)[1] for m, p in self.s.calls if m == "PUT"]

    def whole(self):
        for d, r in zip(self.s.drafts.values(), self.records.values()):
            self.assertEqual(d["files"], {f["name"]: Path(f["path"]).read_bytes() for f in r["files"]})

    def test_all_the_way_and_again(self):
        self.assertEqual(self.run_it(), 0, self.said)
        self.whole()
        self.assertEqual([d["meta"] for d in self.s.drafts.values()], [{"title": f"part {i}", "prereserve_doi": True} for i in (1, 2)])
        self.assertIn("DOI 10.5072/zenodo.100", self.said)
        self.assertRegex(self.said.splitlines()[-1], "DONE: .*Nothing is published.*close this window$")
        self.s.calls.clear()
        self.assertEqual(self.run_it(), 0)
        self.assertEqual([m for m, _ in self.s.calls], ["GET"] * 4)                         # nothing is made or sent twice
        self.assertEqual(self.run_it("--check"), 0)

    def test_new_metadata(self):
        """Only the changed fields: the author's list that was written on the web page stays."""
        self.assertEqual(self.run_it(), 0)
        self.s.drafts[100]["meta"]["creators"] = ["from the web page"]; self.s.drafts[100]["meta"]["title"] = "a title from the web page"
        self.records["record 1"]["metadata"]["related_identifiers"] = [{"identifier": "10.1/a"}, {"identifier": "DOI of record 2", "relation": "r"}]
        self.assertEqual(self.run_it(), 0)
        self.assertEqual(self.s.drafts[100]["meta"], {"title": "a title from the web page", "creators": ["from the web page"], "prereserve_doi": True, 
                                                     "related_identifiers": [{"identifier": "10.1/a"}, {"identifier": "10.5072/zenodo.101", "relation": "r"}]})
        self.assertIn("record 1: changed on the draft: related_identifiers", self.said)
        self.s.calls.clear(); self.assertEqual(self.run_it(), 0)
        self.assertEqual([m for m, _ in self.s.calls], ["GET"] * 4)

    def test_links_in_the_first_start(self):
        for i in (1, 2):
            self.records[f"record {i}"]["metadata"]["related_identifiers"] = [{"identifier": "10.1/a"}, {"identifier": f"DOI of record {3 - i}"}]
        self.assertEqual(self.run_it(), 0, self.said)
        self.assertEqual([d["meta"]["related_identifiers"] for d in self.s.drafts.values()], [[{"identifier": "10.1/a"}, {"identifier": f"10.5072/zenodo.{i}"}] for i in (101, 100)])
        self.assertEqual([p for m, p in self.s.calls if m == "PUT" and "deposit" in p], ["/api/deposit/depositions/100"])         # record 2 knew record 1's DOI from the start
        self.assertNotIn("DOI of", (self.d / "state.json").read_text())
        self.s.calls.clear(); self.assertEqual(self.run_it(), 0)
        self.assertEqual([m for m, _ in self.s.calls], ["GET"] * 4)

    def test_still_running(self):
        """While one file waits at Zenodo: lines with what has arrived, and no second start, here or on another machine."""
        self.assertEqual(self.run_it(), 0)
        s = json.loads((self.d / "state.json").read_text()); del s["record 1"]["files"]["r1-3.h5"]
        (self.d / "state.json").write_text(json.dumps(s))
        self.s.faults = {"r1-3.h5": ["wait"]}
        said, rc, second, running = io.StringIO(), [], io.StringIO(), self.d / "state.json.running"
        args = [str(self.d / "records.json"), str(self.d / "state.json")]
        with mock.patch.object(U, "SITE", self.s.base), mock.patch.object(U, "MINUTE", .05), mock.patch("getpass.getpass", return_value=TOKEN), contextlib.redirect_stdout(said):
            t = threading.Thread(target=lambda: rc.append(U.main(args))); t.start()
            self.assertTrue(self.s.reached.wait(20))
            os.utime(running, (1, 1)); time.sleep(.3)
            self.assertGreater(running.stat().st_mtime, time.time() - 5)                        # kept fresh
            for host in (socket.gethostname(), "elsewhere"):
                running.write_text(f"{host} {os.getpid()}\n")
                with contextlib.redirect_stdout(second):
                    self.assertEqual(U.main(args), 2)
                self.assertIn(f"already running, on {host}", second.getvalue())
            self.assertTrue(running.exists())                                                   # the refused start leaves the other's sign alone
            self.s.go_on.set(); t.join(20)
        self.assertEqual(rc, [0]); self.assertFalse(running.exists())
        self.assertIn("still running, 0.0 of 0.0 GB", said.getvalue())

    def test_how_much_has_arrived(self):
        state = U.State(self.d / "s.json")
        with mock.patch.object(U, "MINUTE", .05), contextlib.redirect_stdout(io.StringIO()) as said:
            a = U.Alive(state)
            time.sleep(.2); self.assertEqual(said.getvalue(), "")
            a.count("r", "a", 30 * 10 ** 9); a.count("r", "b", 9 * 10 ** 9); a.count("r", "b", 2 * 10 ** 9); a.total = 50 * 10 ** 9        # b was started again
            time.sleep(.3); a.close()
        self.assertIn("still running, 32.0 of 50.0 GB", said.getvalue())

    def test_how_fast(self):
        """Bytes and minutes are set by hand: 1 GB, 3 GB a minute later, and in the third minute a file began again."""
        with contextlib.redirect_stdout(io.StringIO()) as said:
            a = U.Alive(U.State(self.d / "s.json")); a.close(); a.total = 10 ** 10
            minutes, clock = iter((10 ** 9, 3 * 10 ** 9, 0)), iter((1000, 1060, 1120, 1180))

            def wait(_):
                n = next(minutes, None)
                a.count("r", "a", n or 0)
                return n is None
            a.end = mock.Mock(wait=wait)
            with mock.patch.object(U, "time", mock.Mock(wraps=time, monotonic=lambda: next(clock))):
                a.run()
        self.assertEqual([x.split("still running, ")[1] for x in said.getvalue().splitlines()], ["1.0 of 10.0 GB", "3.0 of 10.0 GB, 33.3 MB/s", "0.0 of 10.0 GB"])

    def test_how_many_at_once(self):
        """As many files as asked for are under way together, and never more."""
        names = [f["name"] for r in self.records.values() for f in r["files"]]
        for flags, n in (((), 3), (("--at-once=1",), 1), (("--at-once=5",), 5), (("--at-once=8",), 8)):
            self.s.barrier, self.s.most, self.s.faults = threading.Barrier(n), 0, {x: ["meet"] for x in names[-(8 // n * n):]}
            (self.d / "state.json").unlink(missing_ok=True); self.s.drafts.clear()
            self.assertEqual(self.run_it(*flags), 0, self.said)
            self.assertEqual(self.s.most, n); self.assertFalse(self.s.barrier.broken); self.whole()
        self.s.calls.clear()
        for bad in (("--at-once=0",), ("--at-once=13",), ("--at-once=",), ("--at-once=x",), ("--at-once=-1",), ("--at-once=2", "--at-once=4"), ("--at-once",)):
            self.assertEqual(self.run_it(*bad), 2, bad); self.assertEqual(self.s.calls, [])

    def test_an_end_without_a_word(self):
        """The machine went down, or the process was killed: its sign stays, and the next start goes on."""
        p = subprocess.Popen(["true"]); p.wait()
        running = self.d / "state.json.running"
        running.write_text(f"{socket.gethostname()} {p.pid}\n")
        self.assertEqual(self.run_it(), 0, self.said)
        running.write_text("elsewhere 1\n"); os.utime(running, (time.time() - U.SILENT - 1,) * 2)
        self.assertEqual(self.run_it(), 0, self.said)

    def test_ctrl_c(self):
        """In a process of its own, while a file waits: it ends at once, leaves no sign of life, and the next start goes on."""
        self.s.faults = {"r1-0.h5": ["wait"]}
        (self.d / "records.json").write_text(json.dumps(self.records))
        code = ("import sys; sys.path.insert(0, sys.argv.pop(1)); import upload as U; U.SITE = sys.argv.pop(1); U.getpass.getpass = lambda *a: 'Secret0Token1'\n"
                "import signal; signal.signal(signal.SIGINT, signal.default_int_handler); sys.exit(U.main(sys.argv[1:]))")
        p = subprocess.Popen([sys.executable, "-B", "-c", code, str(Path(U.__file__).parent), self.s.base, str(self.d / "records.json"), str(self.d / "state.json")], stdout=subprocess.PIPE, text=True)
        self.assertTrue(self.s.reached.wait(20))
        p.send_signal(signal.SIGINT)
        said = p.communicate(timeout=10)[0]
        self.assertFalse((self.d / "state.json.running").exists())
        self.assertEqual(p.returncode, 130); self.assertIn("Type the same line again", said.splitlines()[-1])
        self.s.go_on.set()
        self.assertEqual(self.run_it(), 0, self.said)
        self.whole()

    def test_a_window_that_shows_the_token(self):
        def shows(*a):
            warnings.warn("echo", U.getpass.GetPassWarning)
            self.fail("it went on")
        said = io.StringIO()
        (self.d / "records.json").write_text(json.dumps(self.records))
        with mock.patch("getpass.getpass", shows), contextlib.redirect_stdout(said):
            self.assertEqual(U.main([str(self.d / "records.json"), str(self.d / "state.json")]), 2)
        self.assertIn("would show the token", said.getvalue()); self.assertEqual(self.s.calls, [])

    def test_what_goes_wrong_once_is_tried_again(self):
        self.s.faults = {"r1-0.h5": ["cut"], "r1-1.h5": ["busy", "slow down"], "r2-0.h5": ["short"], "r2-1.h5": ["changed", "cut"]}
        self.assertEqual(self.run_it(), 0, self.said)
        self.whole()
        self.assertEqual(sorted(self.puts()), sorted(["r1-0.h5"] * 2 + ["r1-1.h5"] * 3 + ["r1-2.h5", "r1-3.h5"] + ["r2-0.h5"] * 2 + ["r2-1.h5"] * 3 + ["r2-2.h5", "r2-3.h5"]))

    def test_it_stops_and_goes_on(self):
        self.s.faults = {"r2-2.h5": ["changed"] * U.TRIES}
        self.assertEqual(self.run_it(), 2)
        self.assertIn(f"r2-2.h5: what arrived isn't what was sent, {U.TRIES} times", self.said)
        n = len(self.s.drafts)
        self.assertEqual(self.run_it("--check"), 1)
        self.assertIn("wrong: r2-2.h5", self.said)
        self.assertEqual(self.run_it(), 0, self.said)
        self.assertEqual(len(self.s.drafts), n)
        self.whole()

    def test_nothing_more_is_sent_after_a_fault(self):
        self.s.faults = {"r2-1.h5": ["full"]}
        with mock.patch.object(U, "AT_ONCE", 1):
            self.assertEqual(self.run_it(), 2)
        self.assertEqual(self.puts(), ["r2-0.h5", "r2-1.h5"])

    def test_a_full_record(self):
        self.s.faults = {"r1-0.h5": ["full"]}
        self.assertEqual(self.run_it(), 2)
        self.assertIn("Zenodo answered 400", self.said); self.assertIn("quota exceeded", self.said)
        self.assertEqual(self.puts().count("r1-0.h5"), 1)
        self.assertEqual(self.run_it(), 0)
        self.records["record 1"]["files"][0]["bytes"] = 51 * 10 ** 9
        self.assertEqual(self.run_it(), 2)
        self.assertRegex(self.said, 'record 1: .*STORAGE: raise it above 50 GB')

    def test_over_https(self):
        """As with Zenodo itself. A file that is refused halfway: the reason is shown after one try. Python reports the broken end in another way than over http."""
        pem = self.d / "pem"
        subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", self.d / "k", "-out", self.d / "c", "-days", "2", "-subj", "/CN=localhost", "-addext", "subjectAltName=DNS:localhost"],
                       check=True, capture_output=True)
        pem.write_bytes((self.d / "k").read_bytes() + (self.d / "c").read_bytes())
        self.serve(pem)
        self.assertEqual(self.run_it(), 2)                                                     # a certificate that nobody vouches for
        self.assertIn("SSLCertVerificationError", self.said); self.assertEqual(self.s.calls, [])
        with mock.patch.dict(os.environ, SSL_CERT_FILE=str(self.d / "c")):
            f = self.records["record 1"]["files"][0]
            Path(f["path"]).write_bytes(b"q" * 60_000_000)                                     # more than the connection takes at once
            f.update(bytes=60_000_000, sha256=hashlib.sha256(b"q" * 60_000_000).hexdigest())
            self.s.faults = {"r1-0.h5": ["full"]}
            self.assertEqual(self.run_it(), 2)
            self.assertIn("quota exceeded", self.said); self.assertEqual(self.puts().count("r1-0.h5"), 1)
            self.s.faults = {"r2-0.h5": ["cut"]}
            self.assertEqual(self.run_it(), 0, self.said)
        self.whole()

    def test_what_zenodo_lost_is_sent_again(self):
        self.assertEqual(self.run_it(), 0)
        a, b = (d["files"] for d in self.s.drafts.values())
        del a["r1-1.h5"]; b["r2-2.h5"] = b"x" + b["r2-2.h5"][1:]; b["r2-3.h5"] = b["r2-3.h5"][:-1]
        self.s.calls.clear()
        self.assertEqual(self.run_it(), 0, self.said)
        self.assertEqual(sorted(self.puts()), ["r1-1.h5", "r2-2.h5", "r2-3.h5"])
        self.assertIn("sent again: record 2 r2-2.h5, record 2 r2-3.h5, record 1 r1-1.h5", self.said)
        self.whole()

    def test_no_checksum(self):
        self.assertEqual(self.run_it(), 0)
        self.s.no_sum = True
        self.assertEqual(self.run_it("--check"), 1); self.assertIn("record 1: 0 of 4 files right", self.said)

    def test_our_own_disk(self):
        full = OSError(28, "No space left on device")
        for where in (mock.patch.object(U.os, "replace", side_effect=full), mock.patch.object(U.State, "file", side_effect=full), mock.patch.object(U.Path, "write_text", side_effect=full)):
            (self.d / "records.json").write_text(json.dumps(self.records))
            said = io.StringIO()
            with where, mock.patch.object(U, "SITE", self.s.base), mock.patch("getpass.getpass", return_value=TOKEN), contextlib.redirect_stdout(said):
                self.assertEqual(U.main([str(self.d / "records.json"), str(self.d / "state.json")]), 2)
            self.assertRegex(said.getvalue().splitlines()[-1], "STOP: our own disk: .*No space left.*ype the same line again")
            (self.d / "state.json").unlink(missing_ok=True)
        self.assertEqual(len(self.s.drafts), 2)                                                # only the second case came as far as that
        with mock.patch.object(U.State, "draft", side_effect=full):
            self.assertEqual(self.run_it(), 2)
        self.assertRegex(self.said, "STOP: record 1: draft 102 was made but couldn't be noted .*Delete it on Zenodo's page")
        self.s.calls.clear()
        p = Path(self.records["record 2"]["files"][1]["path"]); p.chmod(0)
        self.assertEqual(self.run_it(), 2); self.assertRegex(self.said, "STOP: our own disk: .*Permission denied"); self.assertLessEqual(self.puts().count("r2-1.h5"), 1)
        p.chmod(0o600); self.assertEqual(self.run_it(), 0, self.said)

    def test_our_own_files(self):
        f = self.records["record 1"]["files"]
        p = Path(f[1]["path"]); p.write_bytes(b"y" + p.read_bytes()[1:])                      # another content, the same size
        self.assertEqual(self.run_it(), 2)
        self.assertIn("our own file isn't the one of the list", self.said)
        self.assertNotIn("r1-1.h5", json.loads((self.d / "state.json").read_text())["record 1"]["files"])
        self.assertEqual(self.run_it("--check"), 1)
        p.write_bytes(p.read_bytes() + b"y")
        self.assertEqual(self.run_it(), 2); self.assertIn("the list says", self.said)
        p.unlink()
        self.assertEqual(self.run_it(), 1)
        self.assertIn("for a later start: record 1 r1-1.h5", self.said); self.assertIn("NOT COMPLETE", self.said)

    def test_files_from_the_web_page(self):
        self.assertEqual(self.run_it(), 0)
        files = self.s.drafts[100]["files"]
        files["other.txt"] = b"z"
        self.assertEqual(self.run_it("--check"), 1); self.assertIn("not in our list: other.txt", self.said)
        del files["other.txt"], files["r1-3.h5"]
        self.assertEqual(self.run_it("--check"), 1); self.assertIn("missing: r1-3.h5", self.said)
        s = json.loads((self.d / "state.json").read_text()); del s["record 1"]["files"]["r1-3.h5"]
        (self.d / "state.json").write_text(json.dumps(s))
        files["r1-3.h5"] = Path(self.records["record 1"]["files"][3]["path"]).read_bytes()
        self.assertEqual(self.run_it("--check"), 0, self.said)
        files["r1-3.h5"] = files["r1-3.h5"][:-1] + b"!"
        self.assertEqual(self.run_it("--check"), 1); self.assertIn("wrong: r1-3.h5", self.said)
        Path(self.records["record 1"]["files"][3]["path"]).write_bytes(files["r1-3.h5"])            # our own file is now as wrong as the one up there
        self.assertEqual(self.run_it("--check"), 1); self.assertIn("wrong: r1-3.h5", self.said)

    def test_the_token(self):
        self.assertEqual(self.run_it(token="Another1"), 2)
        self.assertIn("Zenodo answered 401", self.said); self.assertEqual(self.s.drafts, {})
        self.assertEqual(self.run_it(token="two words"), 2); self.assertIn("isn't a token", self.said)
        self.s.elsewhere = "http://localhost:1"
        self.assertEqual(self.run_it(), 2); self.assertIn("an address outside", self.said)

    def test_a_draft_without_an_answer(self):
        self.s.no_answer = True
        self.assertEqual(self.run_it(), 2)
        self.assertIn("whether this draft was made", self.said)
        self.assertEqual(sum(m == "POST" for m, _ in self.s.calls), 1)

    def test_the_two_sites(self):
        self.assertEqual(self.run_it(), 0)
        with mock.patch.object(U, "TEST_SITE", "http://127.0.0.1:1"):
            self.assertEqual(self.run_it("--sandbox"), 2)
        self.assertIn("belongs to", self.said)


if __name__ == "__main__":
    unittest.main()
