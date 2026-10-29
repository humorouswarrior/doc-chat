#!/usr/bin/env python3
"""Tests for docchat (chat with a PDF / document).

  python3 tests/test_docchat.py           all tests (needs `llm start` for the WithServer group)
  python3 tests/test_docchat.py Offline   only the tests that don't need the server
"""
import importlib.machinery, importlib.util, json, os, shutil, subprocess, sys, tempfile, time, unittest, urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE_DIR = tempfile.mkdtemp(prefix="docchat-cache-")  # never touch the real ~/.cache/docchat
os.environ["DOCCHAT_CACHE"] = CACHE_DIR
SCRIPT = os.path.join(HERE, "..", "docchat")
sys.path.insert(0, HERE)
import fixtures  # noqa: E402

loader = importlib.machinery.SourceFileLoader("docchat", SCRIPT)
spec = importlib.util.spec_from_loader("docchat", loader)
dc = importlib.util.module_from_spec(spec)
loader.exec_module(dc)


def server_up():
    try:
        urllib.request.urlopen(dc.URL + "/health", timeout=3)
        return True
    except OSError:
        return False


def run(*args):
    return subprocess.run([sys.executable, SCRIPT, *args], capture_output=True, text=True, timeout=900)


class Offline(unittest.TestCase):
    """Loading, searching and citation checking, no server needed."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="docchat-test-")

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def path(self, name):
        return os.path.join(self.tmp, name)

    # loading each format
    def test_pdf_keeps_real_page_numbers(self):
        pages = dc.load_document(fixtures.build_handbook(self.tmp))
        self.assertEqual(len(pages), 10)
        self.assertIn("27 days of paid annual leave", dc.norm(pages[2]))
        self.assertIn("ingrid solheim", dc.norm(pages[3]))

    def test_docx_text_and_entities(self):
        p = fixtures.build_docx(self.path("a.docx"), ["Profit & loss < 5%", "Second paragraph."])
        text = "\n".join(dc.load_document(p))
        self.assertIn("Profit & loss < 5%", text)
        self.assertIn("Second paragraph.", text)

    def test_html_skips_script_and_style(self):
        p = fixtures.build_html(self.path("a.html"), ["Visible text here."])
        text = "\n".join(dc.load_document(p))
        self.assertIn("Visible text here.", text)
        self.assertNotIn("SCRIPT TEXT", text)
        self.assertNotIn("color:red", text)

    def test_text_is_split_into_pseudo_pages_at_paragraphs(self):
        paras = [f"Paragraph {i}. " + "word " * 100 for i in range(40)]
        with open(self.path("a.md"), "w") as f:
            f.write("\n\n".join(paras))
        pages = dc.load_document(self.path("a.md"))
        self.assertGreater(len(pages), 5)
        self.assertTrue(all(len(p) <= dc.PSEUDO_PAGE + 600 for p in pages))
        self.assertTrue(all(p.startswith("Paragraph") for p in pages))  # never cut mid-paragraph

    def test_text_without_line_breaks_is_still_paged(self):
        with open(self.path("one.txt"), "w") as f:
            f.write(" ".join(f"Sentence {i} is about topic {i % 50}." for i in range(20000)))
        pages = dc.load_document(self.path("one.txt"))
        self.assertGreater(len(pages), 100)
        self.assertTrue(all(len(p) <= dc.PSEUDO_PAGE for p in pages))
        self.assertTrue(pages[0].rstrip().endswith("."))  # cut at a sentence end
        idx, partial = dc.select_pages(pages, "topic 7")
        self.assertTrue(partial and idx)

    def test_clean_text(self):
        t = dc.clean_text("Contents\nIntro . . . . . . . . 3\n\n\n\nﬁle   name")
        self.assertNotIn(". . .", t)
        self.assertNotIn("\n\n\n", t)
        self.assertIn("file name", t)  # ligature ﬁ → fi, spaces collapsed

    # bad input
    def test_errors_are_one_clean_line(self):
        fixtures.make_pdf(self.path("blank.pdf"), ["", ""])
        with open(self.path("corrupt.pdf"), "wb") as f:
            f.write(os.urandom(3000))
        with open(self.path("bad.docx"), "w") as f:
            f.write("not a zip")
        open(self.path("empty.txt"), "w").close()
        cases = {"/nonexistent/x.pdf": "file not found", self.path("blank.pdf"): "no text found",
                 self.path("corrupt.pdf"): "damaged or not a PDF", self.path("bad.docx"): "cannot read",
                 self.path("empty.txt"): "no text found"}
        for p, msg in cases.items():
            r = run(p, "question?")
            self.assertEqual(r.returncode, 1, p)
            self.assertIn(msg, r.stderr, p)
            self.assertNotIn("Traceback", r.stderr, p)

    def test_empty_question_is_rejected(self):
        r = run(fixtures.build_handbook(self.tmp), "   ")
        self.assertIn("question is empty", r.stderr)

    def test_parse_pages(self):
        self.assertEqual(dc.parse_pages("3", 10), [3])
        self.assertEqual(dc.parse_pages("2-4,9", 10), [2, 3, 4, 9])
        self.assertEqual(dc.parse_pages("8-20", 10), [8, 9, 10])  # clipped to the document
        self.assertRaises(ValueError, dc.parse_pages, "abc", 10)
        self.assertRaises(IndexError, dc.parse_pages, "99", 10)

    def test_pages_flag_prints_text(self):
        p = fixtures.build_handbook(self.tmp)
        r = run(p, "--pages", "6")
        self.assertIn("page 6", r.stdout)
        self.assertIn("4417", r.stdout)
        self.assertIn("the document has 10 pages", run(p, "--pages", "40").stderr)

    # choosing what to read
    def test_bm25_ranks_the_relevant_page_first(self):
        pages = dc.load_document(fixtures.build_handbook(self.tmp))
        self.assertEqual(dc.rank_pages(pages, "lost badge security extension")[0], 5)
        self.assertEqual(dc.rank_pages(pages, "physiotherapy sessions")[0], 7)

    def test_stemming_matches_word_forms(self):
        self.assertEqual({dc.stem(w) for w in ("signed", "signing", "signs", "sign")}, {"sign"})
        self.assertEqual(dc.stem("running"), "run")
        self.assertEqual(dc.stem("calls"), "call")
        self.assertEqual(dc.stem("process"), "process")

    def test_small_document_is_read_whole(self):
        pages = dc.load_document(fixtures.build_handbook(self.tmp))
        idx, partial = dc.select_pages(pages, "anything")
        self.assertEqual(idx, list(range(10)))
        self.assertFalse(partial)

    def test_big_document_search_finds_needles_within_budget(self):
        pages = dc.load_document(fixtures.build_big(self.tmp))
        self.assertGreater(sum(map(len, pages)), dc.DOC_BUDGET)
        for q, word in [("Halvorsen cluster maintenance window", "halvorsen"),
                        ("Bluefin benchmark machine memory", "bluefin"),
                        ("Kestrel uploader retry limit", "kestrel"),
                        ("release builds signing key", "orca-2026-b")]:
            idx, partial = dc.select_pages(pages, q)
            self.assertTrue(partial)
            self.assertLessEqual(sum(len(pages[i]) for i in idx), dc.SEARCH_BUDGET)
            self.assertTrue(any(word in dc.norm(pages[i]) for i in idx), q)
            self.assertEqual(idx, sorted(idx))  # kept in page order

    # citation checking
    def test_quote_exact_and_normalised(self):
        text = "Every employee receives 27 days of paid annual leave per calendar year."
        self.assertEqual(dc.quote_in("receives 27 days of paid annual leave", text), "exact")
        self.assertEqual(dc.quote_in("“Receives  27 DAYS of paid annual leave.”", text), "exact")
        self.assertEqual(dc.quote_in("27 days ... per calendar year", text), "exact")

    def test_quote_with_extraction_noise_is_close(self):
        text = "The daily allowance (per diem) for business travel is NOK 820 for each day."
        self.assertEqual(dc.quote_in("The daily allowance per diem for business trips is NOK 820 for each day",
                                     text), "close")

    def test_invented_quote_is_rejected(self):
        text = "Every employee receives 27 days of paid annual leave per calendar year."
        self.assertIsNone(dc.quote_in("Employees get 30 days of holiday", text))
        self.assertIsNone(dc.quote_in("per calendar year ... 27 days", text))  # ellipsis parts out of order
        self.assertIsNone(dc.quote_in("...", text))

    def test_check_corrects_wrong_page_number(self):
        pages = dc.load_document(fixtures.build_handbook(self.tmp))
        ans = {"found": True, "answer": "x", "citations": [{"page": 2, "quote": "27 days of paid annual leave"}]}
        rep = dc.check(ans, pages, range(10))
        self.assertTrue(rep["ok"])
        self.assertEqual(rep["results"][0]["page"], 3)
        self.assertEqual(rep["results"][0]["moved_from"], 2)

    def test_check_fails_missing_quote_and_missing_citations(self):
        pages = dc.load_document(fixtures.build_handbook(self.tmp))
        rep = dc.check({"found": True, "answer": "x", "citations": [{"page": 3, "quote": "50 days of leave"}]},
                       pages, range(10))
        self.assertFalse(rep["ok"])
        self.assertIn("does not appear", rep["feedback"])
        rep = dc.check({"found": True, "answer": "x", "citations": []}, pages, range(10))
        self.assertFalse(rep["ok"])
        self.assertIn("without citations", rep["feedback"])
        self.assertTrue(dc.check({"found": False, "answer": "not in it", "citations": []}, pages, range(10))["ok"])

    # several documents
    def test_library_of_several_files_and_a_folder(self):
        os.mkdir(self.path("docs"))
        fixtures.build_handbook(self.path("docs"))
        fixtures.build_docx(self.path("docs/notes.docx"), ["Alpha beta gamma."])
        open(self.path("docs/.hidden.txt"), "w").write("secret")
        open(self.path("docs/image.png"), "w").write("not text")
        with open(self.path("extra.md"), "w") as f:
            f.write("Extra file.")
        lib = dc.Library([self.path("docs"), self.path("extra.md")])
        self.assertEqual([f for f, _ in lib.files], ["handbook.pdf", "notes.docx", "extra.md"])
        self.assertTrue(lib.multi)
        self.assertEqual(lib.where[10], ("notes.docx", 1))
        self.assertEqual(lib.label(2), "handbook.pdf p. 3")
        self.assertEqual(lib.find("notes 1"), [10])
        self.assertRaises(IndexError, lib.find, "3")          # which file?
        self.assertRaises(IndexError, lib.find, "nothere 1")

    def test_same_file_name_in_two_folders_is_disambiguated(self):
        for d in ("a", "b"):
            os.mkdir(self.path(d))
            with open(self.path(f"{d}/readme.txt"), "w") as f:
                f.write(f"Folder {d}.")
        lib = dc.Library([self.path("a"), self.path("b")])
        self.assertEqual(len({f for f, _ in lib.files}), 2)

    def test_check_with_several_files(self):
        fixtures.build_handbook(self.tmp)
        with open(self.path("other.txt"), "w") as f:
            f.write("The moon is made of basalt and anorthosite rock.")
        lib = dc.Library([self.path("handbook.pdf"), self.path("other.txt")])
        good = {"found": True, "citations": [{"file": "other.txt", "page": 1, "quote": "made of basalt and anorthosite"}]}
        self.assertTrue(dc.check(good, lib.pages, range(11), lib.where)["ok"])
        wrong_file = {"found": True, "citations": [{"file": "handbook.pdf", "page": 1, "quote": "made of basalt and anorthosite"}]}
        rep = dc.check(wrong_file, lib.pages, range(11), lib.where)
        self.assertTrue(rep["ok"])
        self.assertEqual((rep["results"][0]["file"], rep["results"][0]["page"]), ("other.txt", 1))
        self.assertEqual(rep["results"][0]["moved_from"], "handbook.pdf p. 1")
        no_ext = {"found": True, "citations": [{"file": "handbook", "page": 3, "quote": "27 days of paid annual leave"}]}
        self.assertEqual(dc.check(no_ext, lib.pages, range(11), lib.where)["results"][0]["moved_from"], None)
        invented = {"found": True, "citations": [{"file": "other.txt", "page": 1, "quote": "the moon is made of cheese"}]}
        self.assertIn("other.txt page 1", dc.check(invented, lib.pages, range(11), lib.where)["feedback"])

    def test_question_is_split_from_file_arguments(self):
        hb = fixtures.build_handbook(self.tmp)
        self.assertEqual(dc.split_args([hb, "What is it?"]), ([hb], "What is it?"))
        self.assertEqual(dc.split_args([hb, hb]), ([hb, hb], None))
        self.assertEqual(dc.split_args([hb, "missing.pdf"]), ([hb, "missing.pdf"], None))  # → file not found
        self.assertEqual(dc.split_args([hb]), ([hb], None))
        self.assertIn("file not found: missing.pdf", run(hb, "missing.pdf").stderr)

    def test_document_message_marks_file_and_page(self):
        msg = dc.document_message("2 documents", ["one", "two"], [0, 1], False, [("a.pdf", 1), ("b.txt", 1)])
        self.assertIn("[a.pdf · page 1]\none", msg)
        self.assertIn("[b.txt · page 1]\ntwo", msg)

    # second search
    def test_select_pages_can_exclude_pages_already_read(self):
        pages = dc.load_document(fixtures.build_big(self.tmp))
        first, _ = dc.select_pages(pages, "Kestrel uploader retry limit")
        second, _ = dc.select_pages(pages, "Kestrel uploader retry limit", exclude=set(first))
        self.assertTrue(second)
        self.assertFalse(set(first) & set(second))

    # scanned PDFs and the cache
    @unittest.skipUnless(shutil.which("tesseract") and shutil.which("magick"), "needs tesseract + ImageMagick")
    def test_scanned_pdf_is_ocrd_and_cached(self):
        scan = fixtures.build_scan(self.tmp)
        self.assertLess(len(subprocess.run(["pdftotext", scan, "-"], capture_output=True).stdout.strip()), 20)
        t0 = time.time()
        pages = dc.load_document(scan)
        first = time.time() - t0
        self.assertEqual(len(pages), 10)
        self.assertIn("4417", pages[5])
        self.assertIn("per diem", dc.norm(pages[4]))
        t0 = time.time()
        self.assertEqual(dc.load_document(scan), pages)  # second load: from the cache
        self.assertLess(time.time() - t0, first / 5)

    def test_cache_is_invalidated_when_the_file_changes(self):
        p = self.path("doc.pdf")
        fixtures.make_pdf(p, ["Version one of the text."])
        self.assertIn("Version one", dc.load_document(p)[0])
        time.sleep(0.01)
        fixtures.make_pdf(p, ["Version two of the text, a bit longer."])
        self.assertIn("Version two", dc.load_document(p)[0])

    def test_document_message_labels_pages(self):
        msg = dc.document_message("h.pdf", ["one", "two", "three"], [0, 2], True)
        self.assertIn("[page 1]\none", msg)
        self.assertIn("[page 3]\nthree", msg)
        self.assertNotIn("[page 2]", msg)
        self.assertIn("most relevant", msg)


@unittest.skipUnless(server_up(), "llama-server not running (llm start)")
class WithServer(unittest.TestCase):
    """End-to-end against the loaded model."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp(prefix="docchat-test-")
        cls.pdf = fixtures.build_handbook(cls.tmp)

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp)

    def ask(self, q):
        r = run(self.pdf, q, "--json")
        self.assertEqual(r.stderr.count("Traceback"), 0, r.stderr)
        return json.loads(r.stdout)

    def test_grounded_answer_with_verified_citation(self):
        res = self.ask("What is the per diem for business travel?")
        self.assertTrue(res["found"])
        self.assertIn("820", res["answer"])
        self.assertTrue(res["verified"])
        self.assertIn(5, [c["page"] for c in res["checks"]])

    def test_unanswerable_is_not_found(self):
        res = self.ask("What is the name of the CEO?")
        self.assertFalse(res["found"])

    def test_follow_up_uses_history(self):
        chat = dc.Chat(self.pdf, dc.pick_model(None))
        first = chat.ask("How many days of paid annual leave does an employee get?")
        self.assertIn("27", first["answer"])
        second = chat.ask("And what is the maximum with seniority?")
        self.assertIn("32", second["answer"])
        self.assertTrue(second["verified"])

    def test_false_premise_is_corrected(self):
        # the answer must give the real figure; found may be either (see README: false premises)
        res = self.ask("Why does the handbook give employees 40 days of annual leave?")
        self.assertIn("27", res["answer"])
        self.assertTrue(all(c["status"] != "missing" for c in res["checks"]))

    def test_several_documents_cite_the_right_file(self):
        other = os.path.join(self.tmp, "lunar.txt")
        with open(other, "w") as f:
            f.write("Field notes. The Selene-4 rover collected 312 grams of regolith near the crater rim.")
        r = run(self.pdf, other, "How many grams of regolith did the Selene-4 rover collect?", "--json")
        res = json.loads(r.stdout)
        self.assertIn("312", res["answer"])
        self.assertTrue(res["verified"])
        self.assertEqual({c["file"] for c in res["checks"]}, {"lunar.txt"})

    def test_big_document_summary_is_built_from_parts(self):
        saved = dc.DOC_BUDGET, dc.SUMMARY_CHUNK
        dc.DOC_BUDGET, dc.SUMMARY_CHUNK = 1000, 1200  # make the 10-page handbook "big": ~3 parts
        try:
            chat = dc.Chat(self.pdf, dc.pick_model(None))
            res = chat.summarize()
        finally:
            dc.DOC_BUDGET, dc.SUMMARY_CHUNK = saved
        self.assertGreaterEqual(res["parts"], 2)
        self.assertTrue(res["found"])
        self.assertTrue(res["checks"])
        self.assertTrue(all(c["status"] != "missing" for c in res["checks"]), res["checks"])
        self.assertGreater(len({c["page"] for c in res["checks"]}), 2)  # covers more than one part

    def test_human_output(self):
        r = run(self.pdf, "Which extension do I call for a lost badge?")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("4417", r.stdout)
        self.assertIn("p. 6", r.stdout)


if __name__ == "__main__":
    try:
        unittest.main(verbosity=2)
    finally:
        shutil.rmtree(CACHE_DIR, ignore_errors=True)
