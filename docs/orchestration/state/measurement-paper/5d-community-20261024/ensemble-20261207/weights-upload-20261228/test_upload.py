#!/usr/bin/env python3
"""Tests of upload.py against a stand-in for Zenodo on this machine: python3 -B test_upload.py. Nothing leaves the machine."""
import contextlib
import hashlib
import io
import json
import shutil
import tempfile
import threading
import unittest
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
            if s.no_answer:
                return self.reply(502, b"")
            i = 100 + len(s.drafts); s.drafts[i] = {"meta": meta, "files": {}}
            return self.reply(201, {"id": i, "links": {"bucket": f"{s.elsewhere or s.base}/api/files/b{i}"}, "metadata": {"prereserve_doi": {"doi": f"10.5072/zenodo.{i}"}}})
        if self.command == "PUT" and part[:2] == ["api", "files"]:
            name, files = unquote(part[3]), s.drafts[int(part[2][1:])]["files"]
            bad = s.faults.get(name) or [None]
            what = bad.pop(0)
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
            return self.reply(200, [{"filename": k, "filesize": len(v), "checksum": hashlib.md5(v).hexdigest()} for k, v in s.drafts[int(part[-2])]["files"].items()])
        return self.reply(404, {"message": "no such page"})
    do_GET = do_POST = do_PUT = do_DELETE = go


class Upload(unittest.TestCase):
    def setUp(self):
        self.d = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.d)
        s = self.s = ThreadingHTTPServer(("127.0.0.1", 0), Stand)
        s.base, s.token, s.calls, s.drafts, s.faults, s.no_answer, s.elsewhere = f"http://127.0.0.1:{s.server_port}", TOKEN, [], {}, {}, False, None
        threading.Thread(target=s.serve_forever, daemon=True).start()
        self.addCleanup(s.server_close); self.addCleanup(s.shutdown)
        self.records = {}
        for i in (1, 2):
            files = []
            for k in range(4):
                p = self.d / f"r{i}-{k}.h5"
                p.write_bytes(bytes([i, k]) * (300000 + 7 * k))
                files.append({"name": p.name, "path": str(p), "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()})
            self.records[f"record {i}"] = {"metadata": {"title": f"part {i}"}, "files": files}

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
        self.assertTrue(self.said.endswith("Nothing is published.\n"))
        self.s.calls.clear()
        self.assertEqual(self.run_it(), 0)
        self.assertEqual([m for m, _ in self.s.calls], ["GET", "GET"])                      # nothing is made or sent twice
        self.assertEqual(self.run_it("--check"), 0)

    def test_new_metadata(self):
        """Only the changed fields: the author's list that was written on the web page stays."""
        self.assertEqual(self.run_it(), 0)
        self.s.drafts[100]["meta"]["creators"] = ["from the web page"]; self.s.drafts[100]["meta"]["title"] = "a title from the web page"
        self.records["record 1"]["metadata"]["related_identifiers"] = ["10.5072/zenodo.101"]
        self.assertEqual(self.run_it(), 0)
        self.assertEqual(self.s.drafts[100]["meta"], {"title": "a title from the web page", "creators": ["from the web page"], "prereserve_doi": True, "related_identifiers": ["10.5072/zenodo.101"]})
        self.assertIn("record 1: changed on the draft: related_identifiers", self.said)
        self.s.calls.clear(); self.assertEqual(self.run_it(), 0)
        self.assertEqual([m for m, _ in self.s.calls], ["GET", "GET"])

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
        self.assertEqual(self.run_it(), 1)
        self.assertRegex(self.said, 'record 1: .*STORAGE: raise it above 50 GB')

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
