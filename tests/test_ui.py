#!/usr/bin/env python3
"""Tests for docchat-ui (the web interface).

  python3 tests/test_ui.py              all (API tests; model tests need `llm start`; browser tests need Brave/Chromium)
  python3 tests/test_ui.py Api          only the API tests that don't need the model
  SHOTS=dir python3 tests/test_ui.py    also save browser screenshots to dir

Browser tests drive a real headless Chromium-family browser over the DevTools protocol (a small websocket
client below, standard library only): files go in through the real <input type=file>, questions through
the real form, and every JavaScript error on the page fails the test.
"""
import base64, glob, importlib.machinery, importlib.util, json, os, shutil, socket, struct, subprocess, sys
import tempfile, threading, time, unittest, urllib.error, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import fixtures  # noqa: E402

DATA = tempfile.mkdtemp(prefix="docchat-ui-test-")
os.environ["DOCCHAT_UI_DATA"] = os.path.join(DATA, "data")
os.environ["DOCCHAT_CACHE"] = os.path.join(DATA, "cache")
loader = importlib.machinery.SourceFileLoader("docchat_ui", os.path.join(ROOT, "docchat-ui"))
spec = importlib.util.spec_from_loader("docchat_ui", loader)
ui = importlib.util.module_from_spec(spec)
loader.exec_module(ui)

BROWSER = next((shutil.which(b) for b in ("chromium", "google-chrome", "brave", "brave-browser", "microsoft-edge")
                if shutil.which(b)), None)


def llm_up():
    try:
        urllib.request.urlopen(ui.dc.URL + "/health", timeout=3)
        return True
    except OSError:
        return False


class Server:
    """docchat-ui in a background thread on a free port, with its own empty data folder."""

    def __init__(self):
        ui.DATA = tempfile.mkdtemp(dir=DATA, prefix="data-")
        self.srv = ui.make_server(0)
        self.base = f"http://127.0.0.1:{self.srv.server_address[1]}"
        self.token = ui.Handler.app.token
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()

    def stop(self):
        self.srv.shutdown()
        self.srv.server_close()

    def req(self, path, body=None, raw=None, headers=None, token=True):
        h = {"Content-Type": "application/json", **({"X-Docchat-Token": self.token} if token else {}), **(headers or {})}
        data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
        r = urllib.request.Request(self.base + path, data=data, headers=h, method="POST" if data is not None else "GET")
        try:
            with urllib.request.urlopen(r, timeout=600) as resp:
                ctype, out = resp.headers.get("Content-Type", ""), resp.read()
                return resp.status, json.loads(out) if "json" in ctype else out
        except urllib.error.HTTPError as e:
            with e:
                return e.code, json.loads(e.read() or b"{}")

    def events(self, job, partials=None, headers=None):
        """Read a job's server-sent events to the end: (progress messages, final event). Streamed answer text
        goes to `partials` (a list) if given."""
        r = urllib.request.Request(f"{self.base}/api/events?job={job}&token={self.token}", headers=headers or {})
        with urllib.request.urlopen(r, timeout=900) as r:
            msgs = []
            for line in r:
                if line.startswith(b"data: "):
                    ev = json.loads(line[6:])
                    if ev["type"] == "progress":
                        msgs.append(ev["msg"])
                    elif ev["type"] == "partial":
                        if partials is not None:
                            partials.append(ev["text"])
                    else:
                        return msgs, ev
        raise AssertionError("event stream ended without a result")

    def new_chat(self):
        return self.req("/api/chats", {})[1]["id"]

    def upload(self, chat, path, name=None):
        with open(path, "rb") as f:
            code, j = self.req(f"/api/upload?chat={chat}&name={urllib.request.quote(name or os.path.basename(path))}",
                               raw=f.read())
        return code, j


class Api(unittest.TestCase):
    """The HTTP API, without the model."""

    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        cls.tmp = tempfile.mkdtemp(dir=DATA)
        cls.pdf = fixtures.build_handbook(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def test_page_and_token(self):
        code, html = self.s.req("/", token=False)
        self.assertEqual(code, 200)
        self.assertIn(self.s.token.encode(), html)
        self.assertNotIn(b"__DOCCHAT_TOKEN__", html)

    def test_security_headers_on_every_response(self):
        for path, token in (("/", False), ("/api/chats", True), ("/api/chats", False)):
            req = urllib.request.Request(self.s.base + path, headers={"X-Docchat-Token": self.s.token} if token else {})
            try:
                r = urllib.request.urlopen(req, timeout=10)
            except urllib.error.HTTPError as e:  # the refused (403) response carries them too
                r = e
            with r:
                h = r.headers
                self.assertEqual((h["X-Content-Type-Options"], h["X-Frame-Options"]), ("nosniff", "DENY"), path)
                self.assertEqual(h["Referrer-Policy"], "no-referrer")
                if path == "/":
                    csp = h["Content-Security-Policy"]
                    self.assertIn("frame-ancestors 'none'", csp)
                    self.assertIn("object-src 'none'", csp)

    def test_api_needs_token_and_local_host(self):
        self.assertEqual(self.s.req("/api/chats", token=False)[0], 403)
        self.assertEqual(self.s.req("/api/chats", headers={"X-Docchat-Token": "0" * 32})[0], 403)
        self.assertEqual(self.s.req("/api/chats", headers={"Host": "attacker.example"})[0], 403)  # DNS rebinding
        self.assertEqual(self.s.req("/", headers={"Host": "attacker.example"}, token=False)[0], 403)
        self.assertEqual(self.s.req(f"/api/chats?token={self.s.token}", token=False)[0], 200)

    def test_upload_reads_document_with_progress(self):
        chat = self.s.new_chat()
        code, j = self.s.upload(chat, self.pdf, "Staff Handbook.pdf")
        self.assertEqual(code, 200)
        msgs, ev = self.s.events(j["job"])
        self.assertEqual(ev["type"], "done", ev)
        self.assertEqual(ev["result"]["added"], ["Staff Handbook.pdf"])
        self.assertTrue(any("reading Staff Handbook.pdf" in m for m in msgs))
        st = self.s.req(f"/api/chat?id={chat}")[1]
        self.assertEqual(st["files"][0]["pages"], 10)
        self.assertEqual(st["title"], "Staff Handbook.pdf")  # a new chat is named after its first document
        self.assertFalse(st["big"])

    def test_same_name_twice_gets_a_suffix(self):
        chat = self.s.new_chat()
        for _ in range(2):
            self.s.events(self.s.upload(chat, self.pdf)[1]["job"])
        names = [f["name"] for f in self.s.req(f"/api/chat?id={chat}")[1]["files"]]
        self.assertEqual(names, ["handbook.pdf", "handbook (2).pdf"])

    def test_bad_uploads_are_refused_cleanly(self):
        chat = self.s.new_chat()
        self.assertEqual(self.s.req(f"/api/upload?chat={chat}&name=run.sh", raw=b"echo hi")[0], 415)
        self.assertEqual(self.s.req(f"/api/upload?chat={chat}&name=a.pdf", raw=b"")[0], 400)
        code, j = self.s.req(f"/api/upload?chat={chat}&name=broken.pdf", raw=os.urandom(4000))
        _, ev = self.s.events(j["job"])
        self.assertEqual(ev["result"]["added"], [])
        self.assertIn("damaged or not a PDF", ev["result"]["failed"][0]["error"])
        self.assertEqual(os.listdir(os.path.join(ui.DATA, "chats", chat, "files")), [])  # bad file removed
        self.assertEqual(self.s.req("/api/upload?chat=nope&name=a.txt", raw=b"x")[0], 404)

    def test_upload_name_cannot_escape_the_chat_folder(self):
        chat = self.s.new_chat()
        code, j = self.s.req(f"/api/upload?chat={chat}&name=..%2F..%2F..%2Fescape.txt", raw=b"Some text here.")
        self.s.events(j["job"])
        self.assertEqual(os.listdir(os.path.join(ui.DATA, "chats", chat, "files")), ["escape.txt"])
        self.assertFalse(os.path.exists(os.path.join(ui.DATA, "escape.txt")))

    def test_open_a_local_folder(self):
        folder = os.path.join(self.tmp, "folder")
        os.makedirs(os.path.join(folder, "sub"), exist_ok=True)
        with open(os.path.join(folder, "a.md"), "w") as f:
            f.write("Alpha notes.")
        with open(os.path.join(folder, "sub", "b.txt"), "w") as f:
            f.write("Beta notes.")
        with open(os.path.join(folder, "skip.png"), "w") as f:
            f.write("x")
        chat = self.s.new_chat()
        code, j = self.s.req("/api/open", {"chat": chat, "path": folder})
        self.assertEqual(code, 200)
        _, ev = self.s.events(j["job"])
        self.assertEqual(sorted(ev["result"]["added"]), ["folder/a.md", "folder/sub/b.txt"])
        # opened in place, not copied; opening again adds nothing
        st = self.s.req(f"/api/chat?id={chat}")[1]
        self.assertTrue(all(f["path"].startswith(folder) and not f["uploaded"] for f in st["files"]))
        _, ev = self.s.events(self.s.req("/api/open", {"chat": chat, "path": folder})[1]["job"])
        self.assertEqual(ev["result"]["added"], [])
        self.assertEqual(self.s.req("/api/open", {"chat": chat, "path": "/no/such/file.pdf"})[0], 404)
        self.assertEqual(self.s.req("/api/open", {"chat": chat, "path": "/etc/hostname"})[0], 415)

    def test_page_text_with_highlights_and_image(self):
        chat = self.s.new_chat()
        self.s.events(self.s.upload(chat, self.pdf)[1]["job"])
        q = urllib.request.quote
        code, d = self.s.req(f"/api/page?chat={chat}&file=handbook.pdf&page=3"
                             f"&quote={q('27 days of paid annual leave')}&quote={q('Up to 6 unused days ... before 31 March')}")
        self.assertEqual(code, 200)
        hl = [" ".join(d["text"][a:b].split()) for a, b in d["spans"]]
        self.assertIn("27 days of paid annual leave", hl)
        self.assertTrue(any("Up to 6 unused days" in h for h in hl) and any("before 31 March" in h for h in hl))
        self.assertTrue(d["image"])
        # boxes on the page image, in % of the page: inside the page, roughly where page 3's leave text is
        self.assertGreaterEqual(len(d["boxes"]), 2)
        for x, y, w, h in d["boxes"]:
            self.assertTrue(0 <= x < 100 and 0 <= y < 100 and 0 < w <= 100 and 0 < h < 10, d["boxes"])
        code, png = self.s.req(f"/api/page.png?chat={chat}&file=handbook.pdf&page=3")
        self.assertEqual((code, png[:8]), (200, b"\x89PNG\r\n\x1a\n"))
        self.assertEqual(self.s.req(f"/api/page?chat={chat}&file=handbook.pdf&page=11")[0], 404)
        self.assertEqual(self.s.req(f"/api/page?chat={chat}&file=other.pdf&page=1")[0], 404)
        self.assertEqual(self.s.req(f"/api/page?chat={chat}&file=handbook.pdf&page=x")[0], 400)

    def test_highlight_spans(self):
        text = "Every employee receives 27 days of paid\nannual leave per calendar year. One additional day…"
        spans = ui.highlight_spans(text, "receives 27 days of paid annual leave")
        self.assertEqual([text[a:b] for a, b in spans], ["receives 27 days of paid\nannual leave"])
        close = ui.highlight_spans(text, "every employee gets 27 days of paid annual leave per year")
        self.assertTrue(close and all(b > a for a, b in close))
        self.assertEqual(ui.highlight_spans(text, "nothing like this at all"), [])

    def test_rename_remove_clear_delete(self):
        chat = self.s.new_chat()
        self.s.events(self.s.upload(chat, self.pdf)[1]["job"])
        self.assertEqual(self.s.req("/api/rename", {"chat": chat, "title": "  HR questions "})[1]["title"], "HR questions")
        self.assertEqual(self.s.req("/api/rename", {"chat": chat, "title": " "})[0], 400)
        st = self.s.req("/api/remove", {"chat": chat, "file": "handbook.pdf"})[1]
        self.assertEqual(st["files"], [])
        self.assertEqual(os.listdir(os.path.join(ui.DATA, "chats", chat, "files")), [])
        self.assertEqual(self.s.req("/api/ask", {"chat": chat, "question": "  "})[0], 400)
        self.assertEqual(self.s.req("/api/clear", {"chat": chat})[1]["turns"], [])
        self.assertEqual(self.s.req("/api/delete", {"chat": chat})[0], 200)
        self.assertFalse(os.path.exists(os.path.join(ui.DATA, "chats", chat)))
        self.assertEqual(self.s.req(f"/api/chat?id={chat}")[0], 404)

    def test_ask_without_documents_is_an_error_event(self):
        chat = self.s.new_chat()
        _, ev = self.s.events(self.s.req("/api/ask", {"chat": chat, "question": "Anything?"})[1]["job"])
        self.assertEqual(ev["type"], "error")
        self.assertIn("add a document first", ev["error"])

    def test_chats_survive_a_restart(self):
        chat = self.s.new_chat()
        self.s.req("/api/rename", {"chat": chat, "title": "Keep me"})
        fresh = ui.Store()  # what a restarted server loads from disk
        self.assertEqual(fresh.get(chat).meta["title"], "Keep me")

    def test_status(self):
        code, st = self.s.req("/api/status")
        self.assertEqual(code, 200)
        self.assertIn("server", st)
        self.assertIn(st["default"], ("coder", "chat", "fast") + tuple(m["id"] for m in st["models"]))


class Demo(unittest.TestCase):
    """Public-demo mode (DOCCHAT_UI_DEMO=1): private per-visitor chats, small uploads, no server folders, samples,
    expiry and rate limits."""

    A, B = {"Cookie": "dcv=" + "a" * 32}, {"Cookie": "dcv=" + "b" * 32}

    @classmethod
    def setUpClass(cls):
        cls.saved = {k: getattr(ui, k) for k in ("DEMO", "DEMO_SAMPLES", "DEMO_MAX_UPLOAD", "DEMO_MAX_PAGES", "LIMITER")}
        cls.tmp = tempfile.mkdtemp(dir=DATA)
        cls.pdf = fixtures.build_handbook(cls.tmp)
        samples = os.path.join(cls.tmp, "samples")
        os.makedirs(samples)
        shutil.copy(cls.pdf, samples)
        ui.DEMO, ui.DEMO_SAMPLES, ui.DEMO_MAX_UPLOAD = True, samples, 64 * 1024
        ui.LIMITER = ui.Limiter(3, 4, 100)
        cls.s = Server()

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()
        for k, v in cls.saved.items():
            setattr(ui, k, v)

    def chat(self, who):
        code, j = self.s.req("/api/chats", {}, headers=who)
        self.assertEqual(code, 200, j)
        return j["id"]

    def test_page_sets_visitor_cookie_and_api_needs_it(self):
        r = urllib.request.urlopen(self.s.base + "/", timeout=10)
        cookie = r.headers["Set-Cookie"]
        self.assertRegex(cookie, r"^dcv=[0-9a-f]{32};")
        for attr in ("HttpOnly", "Secure", "SameSite=Strict"):
            self.assertIn(attr, cookie)
        self.assertEqual(self.s.req("/api/chats")[0], 403)
        self.assertEqual(self.s.req("/api/chats", headers={"Cookie": "dcv=not-hex"})[0], 403)

    def test_visitors_never_see_each_others_chats(self):
        a = self.chat(self.A)
        self.assertEqual(self.s.upload(a, self.pdf)[0], 403)  # no cookie at all
        with open(self.pdf, "rb") as f:
            data = f.read()
        url = f"/api/upload?chat={a}&name=handbook.pdf"
        code, j = self.s.req(url, raw=data, headers=self.A)
        self.assertEqual(code, 200, j)
        _, ev = self.s.events(j["job"], headers=self.A)
        self.assertEqual(ev["type"], "done", ev)
        self.assertIn(a, [c["id"] for c in self.s.req("/api/chats", headers=self.A)[1]])
        self.assertNotIn(a, [c["id"] for c in self.s.req("/api/chats", headers=self.B)[1]])
        self.assertNotIn(a, [c["id"] for c in self.s.req("/api/status", headers=self.B)[1]["chats"]])
        self.assertEqual(self.s.req(f"/api/chat?id={a}", headers=self.B)[0], 404)
        self.assertEqual(self.s.req(f"/api/page?chat={a}&file=handbook.pdf&page=1", headers=self.B)[0], 404)
        self.assertEqual(self.s.req(url, raw=data, headers=self.B)[0], 404)
        for path in ("delete", "rename", "ask", "summary", "clear"):
            self.assertEqual(self.s.req("/api/" + path, {"chat": a, "question": "x", "title": "x"}, headers=self.B)[0], 404, path)
        self.assertEqual(self.s.req(f"/api/chat?id={a}", headers=self.A)[0], 200)

    def test_small_uploads_only_and_no_server_folders(self):
        a = self.chat(self.A)
        code, j = self.s.req(f"/api/upload?chat={a}&name=big.txt", raw=b"x" * (65 * 1024), headers=self.A)
        self.assertEqual(code, 413)
        self.assertIn("demo", j["error"])
        code, j = self.s.req("/api/open", {"chat": a, "path": ROOT}, headers=self.A)
        self.assertEqual(code, 403)

    def test_page_cap(self):
        ui.DEMO_MAX_PAGES = 1
        try:
            a = self.chat(self.A)
            with open(self.pdf, "rb") as f:
                _, j = self.s.req(f"/api/upload?chat={a}&name=handbook.pdf", raw=f.read(), headers=self.A)
            _, ev = self.s.events(j["job"], headers=self.A)
            self.assertIn("pages", json.dumps(ev))
            self.assertEqual(self.s.req(f"/api/chat?id={a}", headers=self.A)[1]["files"], [])
        finally:
            ui.DEMO_MAX_PAGES = 40

    def test_samples(self):
        a = self.chat(self.A)
        code, j = self.s.req("/api/samples", {"chat": a}, headers=self.A)
        self.assertEqual(code, 200, j)
        _, ev = self.s.events(j["job"], headers=self.A)
        self.assertEqual(ev["type"], "done", ev)
        files = self.s.req(f"/api/chat?id={a}", headers=self.A)[1]["files"]
        self.assertEqual([f["name"] for f in files], ["handbook.pdf"])
        self.assertTrue(os.path.exists(self.pdf))  # samples are read in place, never deleted with a chat

    def test_status_reports_demo_and_backends(self):
        st = self.s.req("/api/status", headers=self.A)[1]
        self.assertTrue(st["demo"])
        self.assertEqual(st["max_upload_mb"], 0)  # 64 KB in this test
        self.assertEqual(set(st["backends"]), {"local", "cloud", "default", "cloud_model"})

    def test_rate_limit(self):
        c = {"Cookie": "dcv=" + "c" * 32, "X-Forwarded-For": "203.0.113.7"}
        a = self.chat(c)
        codes = [self.s.req("/api/ask", {"chat": a, "question": "hi", "backend": "cloud"}, headers=c)[0] for _ in range(4)]
        self.assertEqual(codes, [200, 200, 200, 429])  # 3 a minute
        # a fresh cookie from the same address doesn't reset the limit; a forged earlier hop doesn't either
        d = {"Cookie": "dcv=" + "d" * 32, "X-Forwarded-For": "198.51.100.1, 203.0.113.7"}
        self.assertEqual(self.s.req("/api/ask", {"chat": self.chat(d), "question": "hi"}, headers=d)[0], 429)
        e = {**self.B, "X-Forwarded-For": "203.0.113.8"}
        self.assertEqual(self.s.req("/api/ask", {"chat": self.chat(e), "question": "hi"}, headers=e)[0], 200)

    def test_jobs_of_other_visitors_are_hidden(self):
        a = self.chat(self.A)
        with open(self.pdf, "rb") as f:
            _, j = self.s.req(f"/api/upload?chat={a}&name=handbook.pdf", raw=f.read(), headers=self.A)
        r = urllib.request.Request(f"{self.s.base}/api/events?job={j['job']}&token={self.s.token}", headers=self.B)
        with self.assertRaises(urllib.error.HTTPError) as e:
            urllib.request.urlopen(r, timeout=30)
        self.assertEqual(e.exception.code, 404)

    def test_expiry(self):
        a = self.chat(self.A)
        st = ui.Handler.app.store
        d = st.get(a, self.A["Cookie"][4:]).dir
        st.get(a, self.A["Cookie"][4:]).meta["updated"] -= 7200
        st.expire(3600)
        self.assertEqual(self.s.req(f"/api/chat?id={a}", headers=self.A)[0], 404)
        self.assertFalse(os.path.exists(d))


@unittest.skipUnless(llm_up(), "llama-server not running (llm start)")
class WithModel(unittest.TestCase):
    """Questions, follow-ups and summaries through the API, against the real model."""

    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        cls.tmp = tempfile.mkdtemp(dir=DATA)
        cls.chat = cls.s.new_chat()
        cls.s.events(cls.s.upload(cls.chat, fixtures.build_handbook(cls.tmp))[1]["job"])

    @classmethod
    def tearDownClass(cls):
        cls.s.stop()

    def ask(self, q):
        msgs, ev = self.s.events(self.s.req("/api/ask", {"chat": self.chat, "question": q})[1]["job"])
        self.assertEqual(ev["type"], "done", ev)
        return msgs, ev["result"]["turn"]

    def test_question_follow_up_and_history(self):
        msgs, t = self.ask("Who has to approve a team becoming remote-first?")
        self.assertTrue(any(m.startswith("reading") for m in msgs))
        self.assertIn("Solheim", t["result"]["answer"])
        self.assertTrue(t["result"]["verified"])
        self.assertEqual(t["result"]["checks"][0]["page"], 4)
        _, t2 = self.ask("What is her job title?")
        self.assertIn("director of operations", t2["result"]["answer"].lower())
        turns = self.s.req(f"/api/chat?id={self.chat}")[1]["turns"]
        self.assertGreaterEqual(len(turns), 2)
        self.assertEqual(turns[-1]["question"], "What is her job title?")

    def test_answer_streams_while_written(self):
        parts = []
        msgs, ev = self.s.events(self.s.req("/api/ask", {"chat": self.chat, "question": "What is the per diem?"})[1]["job"], parts)
        final = ev["result"]["turn"]["result"]["answer"]
        self.assertTrue(parts, "no partial answer events")
        self.assertEqual(parts[-1], final)
        self.assertTrue(all(final.startswith(p) for p in parts))  # each update extends the last

    def test_warm_up_makes_the_chat_ready(self):
        chat = self.s.new_chat()
        self.s.events(self.s.upload(chat, fixtures.build_handbook(tempfile.mkdtemp(dir=DATA)))[1]["job"])
        model = self.s.req("/api/status")[1]["loaded"] or "coder"
        self.assertFalse(self.s.req(f"/api/chat?id={chat}&model={model}")[1]["ready"])
        _, ev = self.s.events(self.s.req("/api/warm", {"chat": chat, "model": model})[1]["job"])
        self.assertTrue(ev["result"].get("ready"), ev)
        self.assertTrue(self.s.req(f"/api/chat?id={chat}&model={model}")[1]["ready"])
        _, ev = self.s.events(self.s.req("/api/warm", {"chat": chat, "model": model})[1]["job"])  # already cached
        self.assertTrue(ev["result"].get("skipped") and ev["result"].get("ready"))
        self.assertFalse(self.s.req(f"/api/chat?id={self.chat}&model={model}")[1]["ready"])  # the other chat isn't

    def test_question_elsewhere_cancels_a_warm_up(self):
        """A 65-page warm-up (~40 s) must not delay a question in another chat."""
        big = self.s.new_chat()
        self.s.events(self.s.req("/api/open", {"chat": big, "path": "/usr/share/doc/speex/manual.pdf"})[1]["job"])
        model = self.s.req("/api/status")[1]["loaded"] or "coder"
        self.s.events(self.s.req("/api/ask", {"chat": self.chat, "question": "What is the dress code?"})[1]["job"])  # evict
        warm = self.s.req("/api/warm", {"chat": big, "model": model})[1]["job"]
        time.sleep(3)  # the warm-up is now reading
        t0 = time.time()
        _, ev = self.s.events(self.s.req("/api/ask", {"chat": self.chat, "question": "What is the per diem?"})[1]["job"])
        took = time.time() - t0
        self.assertIn("820", ev["result"]["turn"]["result"]["answer"])
        _, wev = self.s.events(warm)
        self.assertTrue(wev["result"].get("cancelled"), wev)
        self.assertLess(took, 25)  # without cancelling it would wait ~35 s for the warm-up first

    def test_summary(self):
        _, ev = self.s.events(self.s.req("/api/summary", {"chat": self.chat})[1]["job"])
        t = ev["result"]["turn"]
        self.assertEqual(t["kind"], "summary")
        self.assertTrue(t["result"]["found"] and t["result"]["checks"])

    def test_requests_queue_instead_of_overlapping(self):
        j1 = self.s.req("/api/ask", {"chat": self.chat, "question": "What is the per diem?"})[1]["job"]
        j2 = self.s.req("/api/ask", {"chat": self.chat, "question": "What is the training budget?"})[1]["job"]
        msgs2, ev2 = self.s.events(j2)
        _, ev1 = self.s.events(j1)
        self.assertTrue(any("waiting for 1 earlier request" in m for m in msgs2))
        self.assertIn("820", ev1["result"]["turn"]["result"]["answer"])
        self.assertIn("18", ev2["result"]["turn"]["result"]["answer"])


# ── a tiny DevTools-protocol client ──────────────────────────────────────────
class CDP:
    def __init__(self, ws_url):
        host, rest = ws_url[len("ws://"):].split("/", 1)
        h, p = host.split(":")
        self.sock = socket.create_connection((h, int(p)), timeout=120)
        key = base64.b64encode(os.urandom(16)).decode()
        self.sock.sendall((f"GET /{rest} HTTP/1.1\r\nHost: {host}\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                           f"Sec-WebSocket-Key: {key}\r\nSec-WebSocket-Version: 13\r\n\r\n").encode())
        resp = b""
        while b"\r\n\r\n" not in resp:
            resp += self.sock.recv(4096)
        assert b" 101 " in resp.split(b"\r\n")[0], resp
        self.buf, self.next_id, self.events = resp.split(b"\r\n\r\n", 1)[1], 0, []

    def _recv_exact(self, n):
        while len(self.buf) < n:
            chunk = self.sock.recv(1 << 16)
            if not chunk:
                raise ConnectionError("devtools closed")
            self.buf += chunk
        out, self.buf = self.buf[:n], self.buf[n:]
        return out

    def _recv(self):
        data = b""
        while True:
            b1, b2 = self._recv_exact(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._recv_exact(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._recv_exact(8))[0]
            data += self._recv_exact(n)
            if b1 & 0x80:
                return json.loads(data)

    def send(self, method, **params):
        self.next_id += 1
        payload = json.dumps({"id": self.next_id, "method": method, "params": params}).encode()
        n = len(payload)
        head = bytes([0x81]) + (bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n)
                                if n < 65536 else bytes([0x80 | 127]) + struct.pack(">Q", n))
        mask = os.urandom(4)
        self.sock.sendall(head + mask + bytes(c ^ mask[i % 4] for i, c in enumerate(payload)))
        while True:
            msg = self._recv()
            if msg.get("id") == self.next_id:
                if "error" in msg:
                    raise RuntimeError(f"{method}: {msg['error']}")
                return msg.get("result", {})
            self.events.append(msg)

    def js(self, expr):
        if ";" in expr and not expr.lstrip().startswith("("):  # statements: own scope, so `const` can repeat
            expr = "(() => { " + expr + " })()"
        r = self.send("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True)
        if "exceptionDetails" in r:
            raise RuntimeError(r["exceptionDetails"].get("exception", {}).get("description", r["exceptionDetails"]))
        return r["result"].get("value")

    def wait(self, expr, timeout=60, what=""):
        end = time.time() + timeout
        while time.time() < end:
            v = self.js(expr)
            if v:
                return v
            time.sleep(0.25)
        raise AssertionError(f"timed out waiting for {what or expr}")

    def errors(self):
        return [e["params"] for e in self.events if e.get("method") == "Runtime.exceptionThrown"] + \
               [e["params"] for e in self.events if e.get("method") == "Runtime.consoleAPICalled"
                and e["params"].get("type") == "error"]

    def shot(self, name):
        d = os.environ.get("SHOTS")
        if d:
            os.makedirs(d, exist_ok=True)
            with open(os.path.join(d, name + ".png"), "wb") as f:
                f.write(base64.b64decode(self.send("Page.captureScreenshot", format="png")["data"]))


@unittest.skipUnless(BROWSER, "no Chromium-family browser found")
class Browser(unittest.TestCase):
    """The real page in a real (headless) browser."""

    @classmethod
    def setUpClass(cls):
        cls.s = Server()
        cls.tmp = tempfile.mkdtemp(dir=DATA)
        cls.pdf = fixtures.build_handbook(cls.tmp)
        profile = os.path.join(cls.tmp, "profile")
        cls.proc = subprocess.Popen([BROWSER, "--headless=new", "--disable-gpu", "--no-first-run",
                                     "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={profile}",
                                     "--remote-debugging-port=0", "--window-size=1400,900", "about:blank"],
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        port_file = os.path.join(profile, "DevToolsActivePort")
        def read_port():
            try:
                with open(port_file) as f:
                    return f.read().split()[0]
            except (OSError, IndexError):
                return None
        for _ in range(100):
            if read_port():
                break
            time.sleep(0.1)
        port = read_port()
        for _ in range(50):
            try:
                targets = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=2))
                break
            except OSError:
                time.sleep(0.1)
        page = next(t for t in targets if t["type"] == "page")
        cls.b = CDP(page["webSocketDebuggerUrl"])
        for domain in ("Page", "Runtime", "DOM"):
            cls.b.send(f"{domain}.enable")

    @classmethod
    def tearDownClass(cls):
        cls.b.sock.close()
        cls.proc.terminate()
        cls.proc.wait(timeout=10)
        cls.s.stop()

    def load(self, hash_=""):
        self.b.send("Page.navigate", url=self.s.base + "/" + hash_)
        self.b.wait("document.readyState === 'complete' && !!document.querySelector('#chat-list')", what="page load")
        self.b.wait("!!window.location.hash.match(/chat=/)", what="a chat to open")

    def add_file_via_input(self, path):
        root = self.b.send("DOM.getDocument")["root"]["nodeId"]
        node = self.b.send("DOM.querySelector", nodeId=root, selector="#file-input")["nodeId"]
        self.b.send("DOM.setFileInputFiles", files=[path], nodeId=node)

    def test_1_empty_state_then_upload(self):
        self.load()
        self.assertIn("Bring a document to start", self.b.js("document.body.innerText"))
        self.b.shot("1-empty")
        self.add_file_via_input(self.pdf)
        self.b.wait("document.querySelectorAll('#docs .chip').length === 1", 60, "the document chip")
        self.assertIn("10 pages", self.b.js("document.querySelector('#docs').innerText"))
        self.assertEqual(self.b.js("document.querySelector('#title').textContent"), "handbook.pdf")
        self.b.wait("!document.querySelector('#add-dialog').open", 10, "the add dialog to close")
        self.assertIn("Ask about handbook.pdf", self.b.js("document.body.innerText"))
        if llm_up():  # the document is read ahead: the composer says so, then "Ready"
            self.b.wait("document.querySelector('#readiness.ready') !== null", 120, "the chat to be ready")
            self.assertIn("Ready", self.b.js("document.querySelector('#readiness').innerText"))
        self.assertEqual(self.b.errors(), [])

    def test_2_open_page_from_chip(self):
        self.b.js("document.querySelector('#docs .chip .name').click()")
        self.b.wait("!document.querySelector('#viewer').classList.contains('hidden') && "
                    "document.querySelector('#v-body .v-text') !== null", 30, "the viewer")
        self.assertIn("Employee Handbook", self.b.js("document.querySelector('#v-body').innerText"))
        self.b.js("document.querySelector('#v-next').click()")
        self.b.wait("document.querySelector('#v-pos').textContent.startsWith('page 2 of 10')", 30, "page 2")
        self.b.js("document.querySelector('#v-close').click()")
        self.assertTrue(self.b.js("document.querySelector('#viewer').classList.contains('hidden')"))

    @unittest.skipUnless(llm_up(), "llama-server not running (llm start)")
    def test_3_ask_and_follow_citation(self):
        self.b.js("const q = document.querySelector('#q'); q.value = 'What is the per diem for business travel?';"
                  "document.querySelector('#ask-form').requestSubmit()")
        self.b.wait("document.querySelector('.turn .working .status-text') !== null", 10, "the progress line")
        self.b.wait("document.querySelector('.turn .verdict.ok') !== null", 300, "a verified answer")
        self.b.shot("2-answer")
        self.assertIn("820", self.b.js("document.querySelector('.turn .answer').innerText"))
        self.assertIn("p. 5", self.b.js("document.querySelector('.turn .sources').innerText"))
        self.b.js("document.querySelector('.turn .cite').click()")
        self.b.wait("document.querySelector('#v-body mark') !== null", 30, "the highlighted quote")
        marked = self.b.js("[...document.querySelectorAll('#v-body mark')].map(m => m.textContent).join(' ')")
        self.assertIn("820", marked)
        self.assertIn("page 5 of 10", self.b.js("document.querySelector('#v-pos').textContent"))
        self.b.shot("3-citation")
        self.b.js("document.querySelector('#v-mode [data-mode=image]').click()")
        self.b.wait("(() => { const i = document.querySelector('#v-body img'); return i && i.complete && i.naturalWidth > 100 })()",
                    30, "the page image")
        self.assertGreaterEqual(self.b.js("document.querySelectorAll('#v-body .hl-box').length"), 1)  # quote boxed on the image
        self.b.shot("4-page-image")
        self.b.js("document.querySelector('#v-mode [data-mode=text]').click()")
        # follow-up uses the conversation
        self.b.js("const q = document.querySelector('#q'); q.value = 'And within how many days must expense claims be submitted?';"
                  "document.querySelector('#ask-form').requestSubmit()")
        self.b.wait("document.querySelectorAll('.turn .meta-line').length === 2 && "
                    "!document.querySelector('.turn .working')", 300, "the second answer")
        self.assertIn("45", self.b.js("[...document.querySelectorAll('.turn .answer')][1].innerText"))
        self.assertEqual(self.b.errors(), [])

    def test_4_reload_keeps_the_chat(self):
        n = self.b.js("document.querySelectorAll('.turn').length")
        self.load()
        self.b.wait("document.querySelectorAll('#docs .chip').length === 1", 30, "documents after reload")
        self.assertEqual(self.b.js("document.querySelectorAll('.turn').length"), n)
        self.assertTrue(self.b.js("document.querySelector('.chat-item.active') !== null"))

    def test_5_rename_and_new_chat(self):
        self.b.js("document.querySelector('#title').click()")
        self.b.wait("document.querySelector('#title-input') !== null", 5, "the title editor")
        self.b.js("const i = document.querySelector('#title-input'); i.value = 'Travel rules';"
                  "i.dispatchEvent(new KeyboardEvent('keydown', {key: 'Enter'}))")
        self.b.wait("document.querySelector('#title').textContent === 'Travel rules'", 10, "the new title")
        self.b.wait("[...document.querySelectorAll('.chat-item b')].some(b => b.textContent === 'Travel rules')", 10)
        before = self.b.js("document.querySelectorAll('.chat-item').length")
        self.b.js("document.querySelector('#new-chat').click()")
        self.b.wait(f"document.querySelectorAll('.chat-item').length === {before + 1}", 10, "a new chat")
        self.assertIn("Bring a document to start", self.b.js("document.body.innerText"))
        self.b.js("document.querySelector('#new-chat').click()")  # an empty chat is reused, not duplicated
        time.sleep(0.5)
        self.assertEqual(self.b.js("document.querySelectorAll('.chat-item').length"), before + 1)
        self.b.js("[...document.querySelectorAll('.chat-item')].find(c => c.innerText.includes('Travel rules')).click()")
        self.b.wait("document.querySelector('#title').textContent === 'Travel rules'", 10, "switching back")

    def test_6_errors_are_shown_not_thrown(self):
        self.b.js("document.querySelector('#add-btn').click()")
        self.b.wait("document.querySelector('#add-dialog').open", 5, "the add dialog")
        self.b.js("document.querySelector('#d-path').value = '/no/such/folder';"
                  "document.querySelector('#d-path-form').requestSubmit()")
        self.b.wait("document.querySelector('#d-list .s.bad') !== null", 10, "the error line")
        self.assertIn("not found", self.b.js("document.querySelector('#d-list').innerText"))
        self.b.js("document.querySelector('#d-close').click()")
        self.assertEqual(self.b.errors(), [])

    def test_7_dark_theme_and_phone_layout(self):
        self.b.send("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": "dark"}])
        bg = self.b.js("getComputedStyle(document.body).backgroundColor")
        self.assertEqual(bg, "rgb(20, 19, 17)")
        self.b.shot("5-dark")
        self.b.send("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=2, mobile=True)
        time.sleep(0.4)
        self.assertTrue(self.b.js("document.documentElement.scrollWidth <= window.innerWidth + 1"))  # no sideways scroll
        self.assertTrue(self.b.js("getComputedStyle(document.querySelector('#menu-btn')).display !== 'none'"))
        self.b.shot("6-phone")
        self.b.js("document.querySelector('#menu-btn').click()")
        time.sleep(0.4)
        self.b.shot("7-phone-menu")
        self.b.send("Emulation.clearDeviceMetricsOverride")
        self.b.send("Emulation.setEmulatedMedia", features=[])
        self.assertEqual(self.b.errors(), [])


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(DATA, ignore_errors=True)
