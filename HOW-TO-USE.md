# How to Use `docchat`

A step-by-step guide to asking questions about PDFs and documents with your local LLM, in the terminal (`docchat`) or the browser (`docchat-ui`, [§13](#13-in-the-browser-docchat-ui)). For how it works and the accuracy results, see [README.md](README.md).

---

## Contents

1. [Before you start](#1-before-you-start)
2. [Ask one question](#2-ask-one-question)
3. [Reading the answer](#3-reading-the-answer)
4. [Chat: follow-up questions](#4-chat-follow-up-questions)
5. [Several documents or a folder](#5-several-documents-or-a-folder)
6. [Scanned PDFs](#6-scanned-pdfs)
7. [Summaries](#7-summaries)
8. [Big documents](#8-big-documents)
9. [Getting better answers](#9-getting-better-answers)
10. [Use it in scripts](#10-use-it-in-scripts)
11. [Troubleshooting](#11-troubleshooting)
12. [Cheat sheet](#12-cheat-sheet)
13. [In the browser: docchat-ui](#13-in-the-browser-docchat-ui)

---

## 1. Before you start

| Check | Command | Expected |
|---|---|---|
| The local server is running | `llm status` | `server: running` (if not: `llm start`) |
| The tool is installed | `docchat -h` | a usage message |
| PDF support | `pdftotext -v` | a version line (package `poppler`) |
| OCR for scanned PDFs (optional) | `tesseract --list-langs` | includes `eng` |
| A document to practise on | `ls /usr/share/doc/speex/manual.pdf` | the 65-page Speex manual |
| The web interface (optional) | `docchat-ui -h` | a usage message |

> 🖱️ **Prefer clicking?** `docchat-ui` (or **docchat** in the app menu) opens the same thing in your browser. See [§13](#13-in-the-browser-docchat-ui). Everything below works the same there.

**Formats:** `.pdf` (including scanned ones), `.docx`, `.html` / `.htm`, `.txt`, `.md`, `.rst` (and any other plain-text file given by name).

> 💡 **Time (measured):**
> - **10-page document:** ~2–4 s per answer.
> - **65-page manual (~120k characters):** the model has to read all of it once, ~45 s. In the web interface and in an interactive chat (`docchat file.pdf`) that happens **while you type**, so the **first answer takes ~3–4 s** if you ask after it's done (the web interface shows *Ready*). A one-off `docchat file.pdf "question"` waits the ~45 s. Each **follow-up takes ~2–3 s** (cached).
> - **Document too big to read whole:** **~15–20 s per question** (searched each time). It can take ~30 s when the first search finds nothing and a second one runs.
>
> Timings are similar for all three models.

---

## 2. Ask one question

```fish
docchat /usr/share/doc/speex/manual.pdf "What is the algorithmic delay in narrowband mode?"
```

What happens:

1. The text is extracted page by page. A PDF keeps its real page numbers. Other formats are cut into ~3,000-character "pages" at paragraph breaks.
2. The model reads the document (the whole thing if it fits, see [§8](#8-big-documents)) and answers in a fixed format: the answer plus 1–4 **exact quotes with page numbers**.
3. Every quote is searched for in the document. If a quote can't be found, the model is told which one and asked again (up to 3 attempts).

Put the question in quotes so the shell passes it as one argument (fish also needs quotes around `?`).

---

## 3. Reading the answer

```text
$ docchat /usr/share/doc/speex/manual.pdf "What is the algorithmic delay in narrowband and in wideband mode?"
manual.pdf: 65 pages, 118,591 characters (whole document)
reading 65/65 pages with coder…

The algorithmic delay in narrowband mode (8 kHz) is 30 ms, while in wideband mode (16 kHz) it is 34 ms.
These values do not account for CPU encoding/decoding time.

  ✓ p. 8  “In narrowband operation (8 kHz), the delay is 30 ms, while for wideband (16 kHz), the delay is
           34 ms. These values don’t account for the CPU time it takes to…”

  all quotes found in the document
```

| Mark | Meaning |
|---|---|
| `✓ p. 7` | the quote is on page 7, word for word (ignoring case, curly quotes and line breaks) |
| `≈ p. 7` | at least 85% of the quote's words appear in order on that page: usually PDF extraction noise, still trustworthy |
| `✗ p. 7` | the quote is **not in the document**: treat that part of the answer with care |
| `(model said p. 6)` | the quote is real but the model gave the wrong page; the page number has been corrected |
| **Not found in the document.** | the model found no answer in the text. It is told never to fall back on general knowledge. Read the sentence after it: for a question with a wrong assumption ("why do we get 40 days of leave?") it usually gives the correct fact ("…it is 27 days, p. 3") |

The exit code is `0` when every quote was verified or the answer was "not found", and `1` when a quote failed.

> 🔎 **Check it yourself:** `docchat file.pdf --pages 7` prints the extracted text of page 7, so you can read the passage around a quote.

---

## 4. Chat: follow-up questions

Leave out the question to start a chat:

```text
$ docchat handbook.pdf
handbook.pdf: 10 pages, 2,893 characters (whole document)
Ask about handbook.pdf. Commands: /pages N  (show a page)   /files   /quit

? Who has to approve a team becoming remote-first?
The Director of Operations, Ingrid Solheim (p. 4). …
? What is her job title?
Director of Operations (p. 4). …
? /pages 4
── page 4 ──
3. Remote work …
? /quit
```

- **Follow-ups understand context.** The last 6 questions and answers are sent along, so "what is her job title?" works. In a big document the previous two questions also join the search, so "and how long is the back-off?" still finds the right pages.
- **Follow-ups are fast.** The document is always sent first and unchanged, so llama-server reuses its cache and only processes the new question (a few dozen tokens instead of the whole document).
- `/pages 2-4` shows extracted text; `/files` lists the open documents; `/quit` or Ctrl+D exits.

---

## 5. Several documents or a folder

Give several files, folders, or both. The question comes last:

```fish
docchat handbook.pdf contract.docx "What is the notice period?"
docchat ~/Documents/policies/ "How many days of leave do I get?"
docchat ~/Documents/policies/                 # chat with everything in the folder
```

- **Folders** are read recursively. Supported files are included in name order; hidden files and other formats (images, archives…) are skipped.
- **Citations name the file:** `✓ handbook.pdf p. 3 “…”`. A quote attributed to the wrong file or page is corrected, as with a single document.
- **Size:** everything together is treated as one collection. Up to ~150k characters it is all read; beyond that the best pages are searched across all files ([§8](#8-big-documents)).
- **Showing pages:** name the file first: `docchat a.pdf b.pdf --pages "b.pdf 3"`, or `/pages b.pdf 3` in a chat. The start of the name is enough (`/pages b 3`).
- Two files with the same name in different folders are shown with their relative path.

---

## 6. Scanned PDFs

Nothing to do: pages without a text layer are **OCR'd automatically** with tesseract.

```text
$ docchat scan.pdf "What is the per diem for business travel?"
OCR scan.pdf: page 4/10…
…
The per diem for business travel is NOK 820 (p. 5).
  ✓ p. 5  “The daily allowance (per diem) for business travel is NOK 820.”
```

- **Speed:** ~1 s per page the first time (300 dpi). The text is then **cached** in `~/.cache/docchat/`, so later runs on the same file start instantly. The cache is per file and is refreshed automatically when the file changes. Delete the folder to clear it.
- **Mixed PDFs** (some pages scanned, some text) only OCR the pages without text.
- **Language:** English by default. For others, install the tesseract language pack and set it, e.g. `set -x DOCCHAT_OCR_LANG deu` (fish) or `DOCCHAT_OCR_LANG=deu+eng`.
- **Quality:** clean scans work well (the test scan was read perfectly). Check important numbers with `--pages N` on photos, handwriting or very small print.

---

## 7. Summaries

```fish
docchat report.pdf --summary
docchat big-manual.pdf --summary      # big documents: summarised in parts
```

- **Up to ~150k characters:** one pass gives 5–8 bullet points with checked citations.
- **Bigger documents** are summarised **in parts**: each ~100k-character part gets 3–5 key points with verified quotes, then those notes are combined into 6–10 bullets for the whole document. The output says `summarised in N parts, then combined`. **Time:** ~1 minute per 100k characters. The 477-page Ghostscript manual (1.13M characters) took 11 min 44 s and gave 10 bullets covering the whole manual, with 19 citations from pages 5–419. 18 were verified and 1 was flagged ✗.

---

## 8. Big documents

| Document size | What is read | Time per question |
|---|---|---|
| up to ~150,000 characters (≈ 100–150 PDF pages) | **the whole document**, every time | first question slow, follow-ups fast (cache) |
| larger | the **~40,000 characters most relevant to the question** | ~15–20 s, a new search for each question |

How the search works:

1. **The model suggests search words** first: the question's terms plus synonyms and the more formal words a manual would use. So "RAM" also searches for "memory", and "try again" also searches for "retry".
2. Pages are ranked by those words (BM25 keyword ranking with simple stemming: "signed" finds "signing"). The best pages are read together with their neighbouring pages.
3. **If the answer isn't in those pages,** the next-best pages are read (`searching further…`), before it says "not found".

The header line tells you which mode is used:

```text
manual.pdf: 65 pages, 118,591 characters (whole document)
Ghostscript.pdf: 477 pages, 1,132,606 characters (large: searched per question)
```

Tips for big documents:

- **Name the thing.** "retry limit of the Kestrel uploader" beats "how many times does it try?".
- **"Not found" can still mean "not in the pages that were read".** That's about 80k characters after the second search. Rephrase with other keywords if you're sure it's there.

---

## 9. Getting better answers

| Do | Why |
|---|---|
| Ask one thing at a time | each answer is checked against its quotes; mixed questions get vaguer citations |
| Ask calculations explicitly ("with 9 years of service, how many days?") | the model is told to write the calculation out step by step, which avoids arithmetic slips |
| Use `--model coder` or `--model chat` for tricky questions | both were more accurate than `fast` in the evaluation; see [README](README.md#accuracy-evaluation) |
| Check `≈` / `✗` quotes with `--pages N` | the citation check proves a quote exists, not that the answer interprets it correctly |

What it **can't** do:

- **Charts and images:** numbers that only exist in a chart image are invisible (OCR reads text only). Table text is extracted in layout order, so simple tables work.
- **Meaning-based search:** in a big document, very vague questions may miss. See [§8](#8-big-documents).
- **Old `.doc` files, spreadsheets, slides:** save them as `.docx` / `.pdf` first.

---

## 10. Use it in scripts

```fish
docchat contract.pdf "What is the notice period?" --json
```

```json
{
  "found": true,
  "answer": "The notice period is three months (p. 4).",
  "citations": [{"page": 4, "quote": "either party may terminate with three months' notice"}],
  "verified": true,
  "checks": [{"file": "contract.pdf", "page": 4, "quote": "…", "status": "exact", "moved_from": null}],
  "attempts": 1,
  "pages_read": [1, 2, 3, 4, 5, 6],
  "partial": false,
  "multi": false,
  "searches": 1,
  "search_words": ""
}
```

| Field | Meaning |
|---|---|
| `found` | `false` = the document doesn't answer it |
| `verified` | every quote was found in the document |
| `checks[].status` | `exact`, `close` or `missing`; `checks[].file` names the document |
| `pages_read` / `partial` | which pages the model saw (`"file p. N"` labels when several files are open); `partial: true` = searched |
| `searches` / `search_words` | `2` = a second search ran; the words the model suggested for the search (big documents only) |

Example: ask the same question of every PDF in a folder, one answer per file (fish):

```fish
for f in ~/Documents/contracts/*.pdf
    echo "$f: "(docchat $f "What is the notice period?" --json | jq -r '.answer')
end
```

---

## 11. Troubleshooting

| Message | Fix |
|---|---|
| `no local LLM server at http://127.0.0.1:8080` | `llm start`, then `llm status` |
| `no text found in … (it needs OCR: install tesseract)` | a scanned PDF and tesseract is missing: install `tesseract` and `tesseract-data-eng` |
| `no text found in … (OCR found no text either)` | blank pages, or images without text |
| `cannot read … as a PDF (damaged or not a PDF …)` | open it in a viewer; re-save or re-download it |
| `cannot read … as .docx` | not a real Word document (old `.doc` is not supported: save as `.docx`) |
| `no supported files in <folder>` | the folder has no `.pdf` / `.docx` / `.html` / `.txt` / `.md` / `.rst` files |
| `file not found: x.pdf` when you meant a question | a last argument that looks like a file name (`notes.md`) is treated as a file; write the question as a sentence |
| `document too big for the context; reading fewer pages…` | normal: it retries automatically with less text |
| A changed scanned PDF still shows old text | can't happen through the cache (it checks size and modification time); if in doubt, `rm -r ~/.cache/docchat` |
| Something else | `llm doctor` checks the whole setup |

---

## 12. Cheat sheet

```fish
docchat file.pdf                         # chat (follow-ups are cached and fast)
docchat file.pdf "question"              # one question
docchat a.pdf b.docx folder/ "question"  # several documents
docchat file.pdf --summary               # cited summary (big documents: in parts)
docchat file.pdf "question" --json       # for scripts
docchat file.pdf --pages 3-5             # show extracted text (check a quote)
docchat a.pdf b.pdf --pages "b.pdf 3"    # … with several documents
docchat file.pdf "question" --model chat # pick the model (coder | fast | chat)
docchat-ui                               # the same in the browser (http://127.0.0.1:8765)
docchat-ui file.pdf folder/              # … with these open in a new chat
```

---

## 13. In the browser: docchat-ui

**Start it:** run `docchat-ui` in a terminal, or pick **docchat** in the app menu, or right-click a PDF in the file manager → **Open with → docchat**. Your browser opens `http://127.0.0.1:8765`. Running it again (or opening another file) reuses the running instance instead of starting a second one. Stop it with Ctrl+C in its terminal, or `pkill -f docchat-ui` if it was started from the menu.

**Step 1: add documents.** Any of these:
- drag files onto the window (anywhere);
- click **Choose files…**;
- click **Add documents** (or the paperclip in the question box) → type a path such as `~/Documents/manuals` (a folder adds every supported file inside; files are used in place, not copied).

Each file shows *uploading 40%*, then *reading…* / *OCR page 3/10…*, then **✓ added**. A damaged or unsupported file shows the reason in red and isn't added. The chips above the conversation list the documents: click one to read it, × to remove it from the chat.

**Step 2: ask.** Under the box you'll see *Reading 65 pages ahead of your question…*: the documents are being read in advance. When it says **Ready · answers in a few seconds**, questions are quick. You don't have to wait for it: a question asked earlier just finishes the reading first. Large collections say *each question searches the best pages* instead, since there's nothing to read ahead.

Type in the box and press **Enter** (Shift+Enter for a new line), or click a suggestion. While it works you see the live status (*choosing search words…*, *reading 16/542 pages with coder…*) and a timer, then the answer appears as it's written. You can type the next question meanwhile; it runs after the current one.

**Step 3: check the answer.**

| You see | Meaning |
|---|---|
| **Verified against the text** (green seal) | every quote was found in the document |
| **Not found in the documents** (amber) | the documents don't answer it; read the text, it often says what *is* there |
| **1 quote not found in the text** (red) | treat that part with care: that source is marked *not in the text* |
| `searched 16 pages` | a large collection: only the most relevant pages were read (hover for the search words) |
| `coder · 2.2 s` | the model and the time taken |
| **Sources** 1, 2, … | the quotes, numbered like footnotes, each marked *exact* or *near-exact*; click one to see it on the page |

**Step 4: see it on the page.** Click any citation (or a *(p. 5)* link in the answer). The page opens on the right with the quote **highlighted**:
- **Text:** the extracted text, the quote marked in yellow and scrolled into view.
- **Page** (PDFs): the real page image with the quoted words boxed. Scanned pages show their highlight in Text only.
- The arrows (or ← →) turn pages; Esc or × closes the viewer.

**Everything else:**

| To… | Do |
|---|---|
| Start a new chat (new set of documents) | **New chat** or Alt+N (an unused empty chat is reused) |
| Go back to an earlier chat | click it in the left sidebar: documents and conversation are as you left them, follow-ups still work |
| Rename a chat | click its title at the top |
| Summarise everything | **Summarise** (big documents are done in parts, see [§7](#7-summaries)) |
| Save the conversation | **Export** downloads it as Markdown, with all citations |
| Start the conversation over, keep the documents | **Clear** |
| Delete a chat | the bin icon that appears when you hover over it in the sidebar (uploaded copies are deleted; files opened by path are not) |
| Change the model | the **Model** list in the sidebar. `in memory` marks the loaded one; picking another loads it and reads the documents ahead again |
| Dark / light | the half-circle button at the bottom of the sidebar (by default it follows your system) |
| Use it on a phone-sized window | the menu button (top left) opens the chat list; the viewer opens full-screen |

**If something's wrong:**

| You see | Fix |
|---|---|
| Red banner: *The local LLM server isn't running* | `llm start`. The page notices within ~10 s, no reload needed |
| *missing or wrong token (reload the page)* | docchat-ui was restarted: reload the tab |
| *The docchat-ui server stopped* | start `docchat-ui` again and reload |
| A file in the add dialog shows ⚠ | the reason is next to it (e.g. damaged PDF, unsupported format, empty) |
| Want your data elsewhere | `set -x DOCCHAT_UI_DATA ~/somewhere` (fish) before starting; delete `~/.local/share/docchat-ui` to remove all chats |
| Port 8765 is taken by something else | `docchat-ui --port 9000` (it also tries the next ports automatically) |
