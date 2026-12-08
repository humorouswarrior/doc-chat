<p align="center"><img src="assets/banner.svg" alt="doc-chat: Ask your documents anything; every quote is checked" width="100%"></p>

# Chat with a PDF / Document: `docchat`

[![CI](https://github.com/humorouswarrior/doc-chat/actions/workflows/ci.yml/badge.svg)](https://github.com/humorouswarrior/doc-chat/actions/workflows/ci.yml) [![Docs](https://img.shields.io/badge/docs-humorouswarrior.github.io%2Fdoc--chat-e0a85a)](https://humorouswarrior.github.io/doc-chat/) [![License: MIT](https://img.shields.io/badge/license-MIT-blue)](LICENSE) [![Security](https://img.shields.io/badge/security-local--only%20·%20CSP%20·%20token-0b6e69)](SECURITY.md)

> **TL;DR**
>
> - **What:** questions over PDFs (scanned ones too), Word, HTML and text with a local LLM, from the terminal or a web interface.
> - **Why trust it:** every quoted citation is matched against the document before you see it, and one click highlights it on the real page; no made-up answers from the default model on an 80-question evaluation; first answer on a 65-page manual 44.6 s → 3.9 s.
> - **Private:** nothing leaves your machine ([SECURITY.md](SECURITY.md)).
> - **Try it:** `docchat report.pdf "What is the refund policy?"` or `docchat-ui`.

**Project 2.2** from [PROJECT-IDEAS](https://github.com/humorouswarrior/llamacpp-setup/blob/main/docs/PROJECT-IDEAS.md#level-2--intermediate-a-weekend). Ask questions about PDFs (including scanned ones), Word, HTML or text files, one file, several, or a whole folder, and get answers from your local LLM. Each answer comes with **page-numbered quotes, and every quote is checked against the document** before you see it. Use it in the terminal (`docchat`) or in the browser (`docchat-ui`). Nothing leaves your machine.

![docchat-ui demo: add a PDF, ask a question, get an answer verified against the text, click the citation to see the quote highlighted on the page](ui/demo.gif)

*A real run, recorded in a headless browser: the local `coder` model on an RX 7700 XT answers in 2.4 s. Only the document read-ahead is played faster.*

> 🧭 **New here?** Read the step-by-step **[HOW-TO-USE.md](HOW-TO-USE.md)**. This README covers how it works, how well it works, and the tests.

| | Result (final version, 2026-10-26, all three models) |
|---|---|
| **Standard set** (38 questions, 3 documents) | **29/29 answered correctly on every model**. Unanswerable → "not found": 9/9 `coder` · 9/9 `fast` · 8/9 `chat` |
| **Hard set** (42 questions: rephrased questions, false premises, a 477-page manual, tables, a scanned PDF, 3 documents at once, multi-turn chats) | **33/37** `coder` · 33/37 `chat` · 32/37 `fast` (the first version scored 25/37) |
| **Made-up answers** to questions the document doesn't answer | **`coder`: 0** (in every run of the shipped version) · `chat`: 3 · `fast`: 1 (see [evaluation](#final-results)) |
| **Quotes** | **every citation found in the document**: all 240 answers (80 questions × 3 models) |
| **Speed** | 10 pages ~3 s · 65-page manual: **~3–4 s for the first question** once it has been read ahead (in the web interface and interactive chats; 45 s without), ~2–3 s follow-ups · big documents ~15–25 s per question · scanned PDF ~1 s/page once (then cached) |
| **Web interface** | `docchat-ui`: saved chats, drag-and-drop, live progress, click a citation to see the quote highlighted on the real page |
| **Tests** | 35 engine tests ✅ · 26 web-interface tests ✅ (API + a real headless browser) · 80 evaluation questions × 3 models |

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

---

## Quick reference

```fish
docchat report.pdf                        # interactive chat; follow-ups are fast (cached)
docchat report.pdf "What is the refund policy?"
docchat a.pdf b.docx policies/ "…"        # several files and folders at once
docchat scan.pdf "…"                      # scanned pages are OCR'd automatically (then cached)
docchat manual.pdf --summary              # cited summary; big documents are summarised in parts
docchat report.pdf "…" --json             # for scripts
docchat report.pdf --pages 3-4            # print the extracted text (check a quote yourself)
docchat report.pdf "…" --model chat       # coder | fast | chat (default: the loaded model)
```

Formats: `.pdf` (`pdftotext` from poppler; `tesseract` for scans), `.docx`, `.html`, `.txt`, `.md`, `.rst`. Full walkthroughs: **[HOW-TO-USE.md](HOW-TO-USE.md)**.

---

## Web interface: `docchat-ui`

```fish
docchat-ui                  # opens http://127.0.0.1:8765 in your browser
docchat-ui report.pdf docs/ # … with these already open in a new chat
```

It's also in the app menu as **docchat**, and as **Open with → docchat** for PDFs and documents in the file manager.

![docchat-ui: an answer with a verified citation; the quote is highlighted on the real PDF page](ui/screenshot.png)

| Feature | How |
|---|---|
| **Chats are saved** | Each chat keeps its documents and conversation in `~/.local/share/docchat-ui/` (`DOCCHAT_UI_DATA`). Reopen it later and follow-up questions still have the context. Rename by clicking the title. Delete removes the chat and its uploaded copies (files opened by path are never touched). |
| **Add documents** | Drag files anywhere onto the window, use *Choose files…*, or type a **file or folder path** on this computer (opened in place, not copied). Uploads show progress; reading and OCR show live status; damaged or unsupported files are reported and not added. |
| **Answers** | The same engine as `docchat`. Each answer says *Verified against the text*, *Not found in the documents* or *N quotes not found in the text*, plus the model and the time; the quotes follow as numbered sources. Page references like *(p. 5)* in the text are links. |
| **Citations → page** | Click a citation: the page opens beside the chat with the quote **highlighted**. In the *Text* view that's the extracted text; in the *Page* view it's the real PDF page (rendered by `pdftoppm`), with the quoted words boxed from poppler's word positions. ‹ › or the arrow keys turn pages. |
| **Reads ahead** | When a chat opens or a document is added, its text is sent to the model at once, while you type. The composer shows *Reading 65 pages ahead of your question…*, then **Ready · answers in a few seconds**. Asking something in another chat cancels the read-ahead instantly. See [Speed](#speed-what-takes-time-and-what-was-done). |
| **Live progress, streamed answers** | Status streams from the server while it works (*OCR page 3/10*, *choosing search words*, *reading 16/542 pages*, *summarising part 4/12*) with a timer, then **the answer text appears as it is written**; the quote check runs when it's complete. Close the tab and come back: a running question re-attaches. |
| **One model at a time** | Requests from all tabs and chats go through one queue, so the model is never asked two things at once (*waiting for 1 earlier request…*). The model picker lists the router's models; switching loads the new one on the next question. |
| **Also** | Summarise button; Markdown export of a chat; clear the conversation (keep the documents); light/dark theme (follows the system, with a toggle); works on a phone-sized window; Alt+N for a new chat. |
| **Design** | A reading tool rather than a chat app: warm paper-and-ink colours with one accent (green = verified), answers set in a serif, sources listed like footnotes, one consistent set of line icons, chats grouped by day. System fonts only (Noto Serif / Noto Sans here), so it works offline. |

**Security.** It listens on `127.0.0.1` only. Every API call needs a random token embedded in the page, generated at each start, and requests must use a local `Host` name (against DNS rebinding). So other websites open in your browser can't read your files or chats through it. Upload names are reduced to a plain file name inside the chat's own folder (`../../x` can't escape). Running `docchat-ui` again reuses the running instance (any files are passed to it) instead of starting a second server on the same data.

---

## How it works

```mermaid
flowchart TD
    F["files and folders<br/>.pdf .docx .html .txt .md"] --> X["extract text page by page<br/>PDF: pdftotext, real page numbers<br/>pages without text: OCR (tesseract)<br/>others: ~3,000-character pages"]
    X --> CA[("cache<br/>~/.cache/docchat")]
    X --> S{"all together fits<br/>in 150k characters?"}
    S -- yes --> W["send everything"]
    S -- no --> KW["model suggests search words<br/>(synonyms, technical terms)"]
    KW --> K["BM25 ranking<br/>best pages + neighbours, ~40k characters"]
    W --> M["model answers in fixed JSON<br/>found · answer · citations(file, page, quote)"]
    K --> M
    M --> C{"every quote on the page it names?"}
    C -- "yes (or found on another page:<br/>page number corrected)" --> NF{"searched and<br/>not found?"}
    C -- "no" --> R["tell the model which quote failed<br/>retry, up to 3 attempts"]
    R --> M
    NF -- "yes, first time" --> K2["read the next-best pages"] --> M
    NF -- no --> OK["show answer ✓"]
```

### 1. Extraction

| Format | How | Pages |
|---|---|---|
| PDF | `pdftotext -layout -enc UTF-8`, split at form feeds | the real PDF pages, so `p. 8` is page 8 in your viewer |
| Scanned PDF pages | any page with < 20 characters of text is rendered at 300 dpi (`pdftoppm`) and read by `tesseract` (`DOCCHAT_OCR_LANG`, default `eng`) | real pages; mixed PDFs only OCR the empty pages |
| DOCX | unzip `word/document.xml`, one paragraph per `<w:p>` (standard library only) | ~3,000-character pseudo-pages |
| HTML | standard-library HTML parser; `<script>` and `<style>` are skipped | pseudo-pages |
| text / Markdown / reST | as is | pseudo-pages |

Text is cleaned with Unicode NFKC (ligatures such as `ﬁ` → `fi`), table-of-contents dot leaders are removed and whitespace is collapsed. Pseudo-pages break at paragraph boundaries. A paragraph longer than a page is cut at a sentence end, so even a file with no line breaks at all is paged properly.

**Cache:** extracted PDF text is stored in `~/.cache/docchat/` (`DOCCHAT_CACHE`), keyed on path, size, modification time and OCR language, so a changed file is re-read automatically. Measured: a 10-page scan takes 10.7 s the first time and 0.07 s after.

**Several files / folders:** folders are expanded recursively (supported formats only, hidden entries skipped, name order). All pages form one collection labelled `[file · page N]`, and citations carry the file name. Two files with the same name are shown by relative path.

### 2. What the model reads

- **Up to 150,000 characters** in total (~40–45k tokens, within the 64k context): **everything**, every question. The documents are always the first message and never change, so llama-server **reuses its prompt cache**. Follow-up questions process only a few dozen new tokens (measured: 19–47) instead of the whole document.
- **More than that** is searched for each question:
  1. **Search words from the model.** One short request (~1–2 s) asks for up to 12 words likely to appear in the answer passage: synonyms, the formal words a manual would use, alternative spellings. Keyword search only finds the document's own words, and people rarely know them ("RAM" vs "memory", "try again" vs "retry").
  2. **BM25 ranking** (the classic search-engine formula, no embedding model needed, so nothing else has to share the GPU) of all pages for the question (counted twice) plus those words, with simple stemming ("signed", "signing" → "sign"). The best pages are read **with their neighbours**, because answers often straddle a page break, up to ~40,000 characters in page order. In a chat the previous two questions join the search, so "and how long is the back-off?" still finds the right pages.
  3. **Second search:** if the answer is "not found", the next-best ~40k characters (excluding pages already read) get a second try before it says so.
- If the server reports the context is too small anyway, the budgets shrink by 40% and the question is retried automatically.

### 3. Answering and checking

The request uses llama-server's **JSON-schema mode**, so the reply is always `{found, answer, citations: [{page, quote}]}` (plus `file` when several documents are open). The system prompt sets five rules: use only the document; if it isn't there, `found: false` and never guess; 1–4 exact quotes of 5–40 words; write any calculation out step by step; be concise.

Then every quote is checked locally:

| Check result | Meaning | Shown as |
|---|---|---|
| **exact** | the quote is in the page text, after normalising case, curly quotes, dashes, line breaks and words hyphenated across lines; `...` may skip words, but the parts must appear in order | `✓` |
| **close** | ≥ 85% of the quote's words appear in order (`difflib`): PDF extraction or OCR noise such as a missing bracket | `≈` |
| **wrong page / file** | not where it says, but found on another page that was read: the page (and file) is corrected | `✓ p. 3 (model said p. 2)` |
| **missing** | nowhere in the document. The model is told exactly which quote failed and asked again (up to 3 attempts); if it still fails, the answer is shown with `✗` and a warning | `✗` |

An answer with `found: true` but **no citations** also fails the check and is retried.

### 4. Summaries of big documents (map-reduce)

`--summary` on more than 150k characters cuts the document into ~100k-character parts:

1. Each part gets 3–5 key points with citations, checked like any answer.
2. The points from all parts, with their verified quotes, are combined into 6–10 bullets for the whole document.
3. The combined summary is checked again. Each page it mentions gets the verified quote from the part notes, so every bullet has evidence, not just the few the model picked.

**Measured on the 477-page Ghostscript manual** (1.13M characters, `coder`): 12 parts, **11 min 44 s** in total. The 10-bullet summary covers the whole manual: what Ghostscript is, building, command line, SAFER security, memory management, language bindings, transparency, OCR, PDF/A and PDF/X, drivers, colour management. Before the quote-attaching step, the 8 citations all came from pages 5–56. After it there were **19 citations spanning pages 5–419**: 18 verified, and **1 flagged ✗**, a quote the model paraphrased while combining. The warning is shown, as with any answer.

---

## Speed: what takes time, and what was done

Measured with llama-server's own timings (`coder`, this machine):

| Question | Total | Where the time goes |
|---|---|---|
| First question, 65-page Speex manual | 44.6 s | **41.4 s reading the 32,000-token document** · 3.0 s writing the answer |
| Follow-up, same manual | 2.8 s | 0.8 s (document already in the cache) · 2.0 s writing |
| Searched question, 477-page Ghostscript manual | 16.7 s | 2.5 s choosing search words · **11.9 s reading ~10,000 tokens of pages** · 2.0 s writing |

Nearly all the time is the model *reading*. Writing is 2–3 s. So the speed-ups change **when** and **how often** the model reads, never **what** it reads. The prompts and pages are identical, so answers can't get worse. Verified with the standard evaluation after the change (below).

| Change | Result | Memory cost |
|---|---|---|
| **Read ahead** (`Chat.warm()`): when a document is opened, send exactly the prompt the first question will use, minus the question. The server has one slot (`-np 1`), so the question reuses all of it. Web interface: on opening a chat, adding documents, switching models, or the LLM server coming back. Interactive `docchat file.pdf`: in the background while you type | First question on the Speex manual **44.6 s → 3.9 s** (reads 22 new tokens instead of 32,000); GLM manual ~33 s → 3.0 s | none: it fills the same cache the question would |
| **Read-aheads never get in the way:** another chat's question cancels a queued or running read-ahead. llama-server stops reading when the connection closes (measured: the next request then starts within ~1 s, instead of waiting ~26 s for the abandoned read) | a question elsewhere is answered at full speed (tested: < 25 s while a 40-s read-ahead was in progress) | none |
| **Streamed answers** in the web interface: the answer text appears while it is written (`stream: true`; the quote check runs on the finished JSON) | text starts ~2–3 s sooner on every answer | none |
| **Search index built once** per document (BM25 word counts) instead of on every question | ~0.3 s per question on a 542-page collection | a few MB of word counts |

**Not done, on purpose:**
- **Bigger batch sizes for faster reading.** VRAM is at 11.2 of 12.2 GB, and `-ub 2048` was already measured slower on `coder`.
- **A larger prompt cache in RAM**, so several documents could stay cached at once. The 8 GB default caused an out-of-memory kill earlier; it stays at 1 GB.
- **A smaller search budget** for big documents. It would read less per question, but that changes what the model sees, which is a quality risk.
- **Reading ahead for searched documents** isn't possible: which pages get read depends on the question.

---

## Accuracy evaluation

[`tests/eval_docchat.py`](tests/eval_docchat.py) asks questions with known answers. Each question runs as a separate `docchat` process, exactly as a user would run it. Conversations run in one process, turn by turn.

**Standard set** (`--set standard`, 38 questions):

| Document | What it tests | Questions |
|---|---|---|
| **Handbook**: a 10-page PDF generated by [`tests/fixtures.py`](tests/fixtures.py), a fictional company handbook with invented facts | answers must come from the document, not the model's general knowledge; a two-fact question; a calculation | 19 answerable + 5 unanswerable |
| **Speex manual**: the real 65-page `/usr/share/doc/speex/manual.pdf` (118,591 characters) | a real technical PDF, read whole | 6 + 2 |
| **Big**: 571,633 characters (221 pages) of llama.cpp docs with **5 planted facts** at 8%, 31%, 52%, 71% and 93% | the search; a near-miss ("Falcon team" when only "Vesper team" exists) | 4 + 2 |

**Hard set** (`--set hard`, 42 questions), built to find weaknesses:

| Document | What it tests | Questions |
|---|---|---|
| Handbook | **false premises** ("why 40 days of leave?"), facts from two pages, 3-step arithmetic (27 + 2 + 6), "can a team lead approve it?" | 6 + 1 |
| Big | the planted facts **asked in other words** than the document uses ("RAM", "try again", "certificate", "pager duty") | 5 + 1 |
| **Ghostscript manual**: real, **477 pages, 1.13M characters** | direct and rephrased questions on a real document too big to read whole | 7 + 2 |
| Speex | answers inside **Table 5.1** (in-band message codes) and a rephrased ratio | 3 |
| WavPack (33 pages), GLM (55 pages) | two more real manuals | 3 |
| **Scanned handbook** (images only, no text layer; made with `pdftoppm` + ImageMagick) | OCR | 3 |
| **Three documents at once** (handbook + WavPack + GLM, 174k characters: searched) | finding the right file, citing it | 3 + 1 |
| **Conversations** on the handbook, big and Ghostscript | follow-ups like "what is her job title?" and "and how long is the back-off?" | 7 turns |

**Scoring.** *Correct* means `found: true` and every key fact is in the answer (any accepted spelling: "6", "six"), or `found: false` for an unanswerable question. *Quotes OK* means no citation was missing from the document. *Right page* means a verified citation is on a page that really contains the answer. *Made up* means an unanswerable question was flagged `found: true`.

### Final results

| Model | Standard: answerable | Standard: unanswerable | Hard: answerable | Hard: unanswerable | Made-up answers | All quotes real | Right page (std · hard) |
|---|---|---|---|---|---|---|---|
| `coder` (Qwen3.6-35B-A3B) | **29/29** | **9/9** | **33/37** | **5/5** | **0** | 38/38 · 42/42 | 29/29 · 35/37 |
| `chat` (Gemma 4 12B) | **29/29** | 8/9 | **33/37** | 3/5 | 3 | 38/38 · 42/42 | 29/29 · 36/37 |
| `fast` (gpt-oss-20b) | **29/29** | **9/9** | 32/37 | 4/5 | 1 | 38/38 · 42/42 | 28/29 · 35/37 |

Hard set by area (all questions, including unanswerable):

| Area | First version (`coder`) | `coder` | `chat` | `fast` |
|---|---|---|---|---|
| Handbook: false premises, arithmetic | 4/7 | 5/7 | 4/7 | 2/7 |
| Big: rephrased questions | 4/6 | 5/6 | 3/6 | **6/6** |
| Ghostscript, 477 pages | 8/9 | **9/9** | **9/9** | 8/9 |
| Speex table · WavPack · GLM | 6/6 | **6/6** | **6/6** | **6/6** |
| Scanned PDF | 0/3 (not supported) | **3/3** | **3/3** | **3/3** |
| Three documents at once | 0/4 (not supported) | **4/4** | **4/4** | **4/4** |
| Conversations | 7/7 | 6/7 | **7/7** | **7/7** |
| **Total** | **29/42** | **38/42** | 36/42 | 36/42 |

**What's still missed, and why:**

- **False premises** ("Why does the handbook give 40 days of leave?"). Every model's text corrects it: "The document does not state 40 days… every employee receives 27 days (p. 3)". But the flag says `found: false`, so it's shown as **"Not found in the document."** with the correction underneath. Three ways to change that were measured and rejected (see below), because each one also made models flag "the document doesn't say" answers as found.
- **"Which certificate are published builds signed with?"** The big document has genuine decoys: llama.cpp's docs describe signing Windows builds with a `.cer` certificate, so those pages outrank the planted "key labelled ORCA-2026-B". `chat` even answered with the decoy's certificate (a real quote, the wrong fact). `fast` got it right.
- **`chat`'s 3 made-up answers are flag errors with honest text:** "The document does not specify the Linux distribution for Bluefin…" flagged `found: true`, and "…Bluefin (not Kestrel) has 96 GB" for a question about the Kestrel machine. `fast`'s one is a real misreading: asked about gifts employees may *give*, it answered with the limit for gifts they may *accept*. **`coder` had 0 made-up answers in every run of the shipped version** (only the rejected "`found` last" experiment below produced any), which is why it's now the default when no model is loaded.
- **`fast`** is weaker at arithmetic (answered 32 instead of 35) and at correcting premises ("Since contractors wear green badges…" → it just answered "green").

| Time per question | Average (all models) |
|---|---|
| Whole-document reading: handbook / Speex / WavPack / GLM | 3–5 s · 16–17 s · 14–16 s · 32–34 s (mostly the first question; follow-ups ~2–3 s) |
| Searched: big / Ghostscript / 3 documents | 18–23 s · 19–21 s · 21 s (search words ~1–2 s + reading ~40k characters; unanswerable ~30 s: two searches) |
| Scanned PDF (after the one-time OCR) | 2–3 s |

### How we got here: every change, measured

| Change | Why | Result | Kept? |
|---|---|---|---|
| **v1 baseline** (`coder`) | — | standard 27/29 · 9/9 · 0 made up; big document ~60 s per question | — |
| Fixed an eval question | it asked about a *contractor*'s talk days; the handbook grants them to *employees* | the test was wrong, not the tool | ✅ |
| Rule 4: write calculations out | "9 completed years" → 29 days instead of 30 | 3/3 correct | ✅ |
| Search budget 150k → 40k characters | the search filled the whole context: ~60 s per question | **~60 s → ~16 s**, all needles still found | ✅ |
| Cut overlong paragraphs at sentence ends | a file with no blank lines became one page; the search found nothing | 437 pages, search works | ✅ |
| Stemming | "signing" didn't match "signed" | paraphrased needle pages selected 9/12 → 11/12 | ✅ |
| **v1 final** | — | standard 29/29 · 9/9 · 0 on `coder` and `chat` | — |
| **Hard set added**, v1 baseline | find weaknesses | **25/37** answerable; scans and multi-document unsupported | — |
| **OCR** for pages without text | scanned PDFs were rejected | scanned 0/3 → **3/3** on every model | ✅ |
| **Several files and folders** | one file at a time | 0/4 → **4/4** on every model, right file cited | ✅ |
| **Model-suggested search words + second search** (measured together) | rephrased questions missed the page ("try again" vs "retry") | big rephrased 3/5 → 4/5, Ghostscript 6/7 → 7/7, **`coder` hard 25 → 33–34/37** (two runs); cost +2–7 s per searched question | ✅ |
| **Cache of extracted text** | OCR and 1M-character PDFs re-extracted every time | scan 10.7 s → 0.07 s | ✅ |
| Prompt rule for false premises ("set found to true, correct the assumption") | false premises shown as "not found" | `coder` unchanged within run-to-run variance; no measurable gain | ❌ removed (simpler) |
| `found` moved **after** the answer in the JSON | let the model decide after writing | false premises fixed (`coder` 6/6) **but** made-up flags: `coder` 0 → 2, `chat` 2, `fast` 1 | ❌ |
| Three outcomes (`answered` / `corrected` / `not_in_document`) | a separate category for false premises | `coder`: unanswerable "GPU memory?" became "corrected"; arithmetic regressed (29 instead of 30) | ❌ |
| Default model when none is loaded: `chat` → `coder` | `coder` is the only model with 0 made-up answers in every run of the shipped version | — | ✅ |
| Big-document summary: map-reduce over ~100k parts | `--summary` only saw pages matching the word "summary" | 477 pages in 12 parts, ~10 min | ✅ |
| Summary: attach the verified part quote for every page mentioned | the combined summary cited only p. 5–56 of 477 | see [§4](#4-summaries-of-big-documents-map-reduce) | ✅ |
| **Speed:** read ahead, cancellable; streamed answers; search index built once | first question 44.6 s → 3.9 s on a 65-page manual; standard set re-run afterwards: see [Speed](#speed-what-takes-time-and-what-was-done) | ✅ |
| Eval scoring fixes | models write "ORCA‑2026‑B" with non-breaking hyphens and "eight" for 8; a second page also states "720 dpi" | `fast` +3 that were really right | ✅ (the eval was wrong) |

---

## Robustness testing

Found by deliberately feeding bad input. Bold rows were bugs, now fixed; the rest already worked. All covered by tests:

| Input | Before | After |
|---|---|---|
| Missing file | already handled | `file not found` |
| **Scanned PDF** | **rejected: "needs OCR first"** | OCR'd automatically; without tesseract: `no text found … (it needs OCR: install tesseract)` |
| Empty file / blank PDF | already handled | `no text found … (the file is empty)` / `(OCR found no text either)` |
| Damaged PDF (random bytes) | **the raw pdftotext message `Syntax Error: )`** | `cannot read … as a PDF (damaged or not a PDF: Syntax Error: Couldn't read xref table)` |
| `.docx` that isn't a zip | already handled | `cannot read … as .docx (File is not a zip file)` |
| Text file with no line breaks (1.3M characters) | **one page; the search selected nothing** | 437 pages cut at sentence ends |
| `--pages 999` on a 1-page file | **printed nothing** | `no such page: the document has 1 page` |
| `--pages abc` | already handled | `--pages expects numbers like 3, 3-5 or 1,4-6` |
| `--pages 3` with several files | new | `name the file first, e.g. 'handbook.pdf 3'` |
| Folder with no supported files | new | `no supported files in … (.docx, .htm, …)` |
| Last argument `notes.md` that doesn't exist | new | `file not found` (not treated as a question) |
| Same file name in two folders | new | shown by relative path, cited correctly |
| Changed file after caching | new | cache key includes size and modification time: re-read (tested) |
| Empty question | already handled | `the question is empty` (before any model call) |
| Server not running | already handled | `no local LLM server at http://127.0.0.1:8080. Start it with: llm start` |
| Model reply cut off / not JSON | already handled | treated as a failed attempt and retried with "answer more briefly" |

Every error is one line on stderr with exit code 1, never a Python traceback.

---

## Files

```text
projects/doc-chat/
├── README.md              this file: how it works, accuracy, tests
├── HOW-TO-USE.md          step-by-step guide
├── docchat                the tool (Python 3 standard library + poppler, tesseract for scans) → ~/.local/bin/docchat
├── docchat-ui             the web interface's server (standard library; imports docchat) → ~/.local/bin/docchat-ui
├── ui/
│   ├── index.html         the whole web page: HTML, CSS and JavaScript, no external libraries (works offline)
│   ├── docchat.desktop    app-menu launcher; install: sed "s|@HOME@|$HOME|g" ui/docchat.desktop > ~/.local/share/applications/docchat.desktop
│   ├── icon.svg           its icon
│   └── screenshot.png     the picture above
└── tests/
    ├── test_docchat.py    35 tests: 28 offline + 7 end-to-end with the model
    ├── test_ui.py         26 web-interface tests: 13 API, 6 with the model, 7 in a real headless browser (+ a DevTools client)
    ├── eval_docchat.py    accuracy evaluation: standard set (38 questions) and --set hard (42)
    ├── fixtures.py        writes the test documents: a minimal PDF writer, the handbook, its scanned
    │                      version, the big document with planted facts, DOCX and HTML files
    └── results/
        ├── eval-results-{coder,chat,fast}.json        standard set, per question (answer, citations, time)
        └── eval-results-{coder,chat,fast}-hard.json   hard set
```

| Path | What it is |
|---|---|
| `docchat` | The tool, ~730 lines: extraction per format, OCR, cache, folders, cleaning, pseudo-pages, model-suggested search words + BM25 with stemming + second search, JSON-schema requests, quote verification with page/file correction, retries, context-overflow fallback, map-reduce summaries, chat REPL (`/pages`, `/files`), `--summary` / `--pages` / `--json`. Honours `LLM_HOST` / `LLM_PORT`, `DOCCHAT_CACHE`, `DOCCHAT_OCR_LANG`; `DOCCHAT_EXPAND=0` / `DOCCHAT_SECOND=0` turn off the search upgrades (for comparisons). |
| `docchat-ui` | ~680 lines: HTTP server (`ThreadingHTTPServer`), JSON API, uploads streamed to disk, one worker thread for all model work with server-sent progress events, chats as JSON files, quote highlighting (text spans and on-page boxes from `pdftotext -bbox`), page images (`pdftoppm`, cached), token + Host checks, reuse of a running instance. |
| `ui/index.html` | ~860 lines, no frameworks: sidebar of chats, document chips, conversation with citations, page viewer, add dialog, Markdown-lite rendering with clickable page references; everything built with DOM methods (no HTML from answers is ever injected). |
| `tests/fixtures.py` | Generates every test document, including real PDFs (`make_pdf`, ~30 lines, standard library) and a scanned PDF (`build_scan`, needs `pdftoppm` + ImageMagick). The handbook's facts are invented, so a right answer proves the model read the document. |
| `tests/test_docchat.py` | `unittest` suite (temporary directories, generated documents, a private cache directory) |
| `tests/eval_docchat.py` | The accuracy evaluation; `--model`, `--set standard\|hard`, `--doc handbook,gs,…` |

---

## Tests

```fish
python3 projects/doc-chat/tests/test_docchat.py           # all 35 (needs llm start), ~75 s
python3 projects/doc-chat/tests/test_docchat.py Offline   # 28 that don't need the server, ~13 s (OCR)
python3 projects/doc-chat/tests/eval_docchat.py --model coder              # standard set, ~4 min
python3 projects/doc-chat/tests/eval_docchat.py --model coder --set hard   # hard set, ~11 min
```

| Group | Tests | Checks |
|---|---|---|
| Extraction (offline) | `test_pdf_keeps_real_page_numbers`, `test_docx_text_and_entities`, `test_html_skips_script_and_style`, `test_text_is_split_into_pseudo_pages_at_paragraphs`, `test_text_without_line_breaks_is_still_paged`, `test_clean_text` | Each format; real PDF page numbers; `&` / `<` decoded; script/style dropped; never cut mid-paragraph; sentence-end cuts; ligatures and dot leaders |
| OCR + cache (offline) | `test_scanned_pdf_is_ocrd_and_cached`, `test_cache_is_invalidated_when_the_file_changes` | An image-only PDF (no text layer) is read correctly; the second load is > 5× faster; a changed file is re-read |
| Several documents (offline) | `test_library_of_several_files_and_a_folder`, `test_same_file_name_in_two_folders_is_disambiguated`, `test_check_with_several_files`, `test_question_is_split_from_file_arguments`, `test_document_message_marks_file_and_page` | Folder expansion (hidden/unsupported skipped); page labels; `name N` page lookup; wrong-file citation corrected; feedback names the file; question vs file arguments |
| Bad input (offline) | `test_errors_are_one_clean_line` (5 files), `test_empty_question_is_rejected`, `test_parse_pages`, `test_pages_flag_prints_text` | One-line errors, exit code 1, no tracebacks; page ranges clipped, out-of-range and non-numeric rejected |
| Search (offline) | `test_bm25_ranks_the_relevant_page_first`, `test_stemming_matches_word_forms`, `test_small_document_is_read_whole`, `test_big_document_search_finds_needles_within_budget`, `test_select_pages_can_exclude_pages_already_read` | Right page first; word forms match; small docs read whole; every needle within the 40k budget, in page order; the second search reads only new pages |
| Citation check (offline) | `test_quote_exact_and_normalised`, `test_quote_with_extraction_noise_is_close`, `test_invented_quote_is_rejected`, `test_check_corrects_wrong_page_number`, `test_check_fails_missing_quote_and_missing_citations`, `test_document_message_labels_pages` | Normalisation; fuzzy match; invented and out-of-order quotes rejected; page correction; no-citation answers fail |
| End-to-end (server) | `test_grounded_answer_with_verified_citation`, `test_unanswerable_is_not_found`, `test_follow_up_uses_history`, `test_false_premise_is_corrected`, `test_several_documents_cite_the_right_file`, `test_big_document_summary_is_built_from_parts`, `test_human_output` | Real model: right fact on the right page; "not found" for the CEO; a follow-up from context; "40 days" corrected to 27; the answer cites the second file; a summary built from ≥ 2 parts with verified quotes from several pages; terminal output |

**Last run (2026-10-26): 35/35 passed in 73 s**, with `-W error::ResourceWarning`.

### Web interface tests

```fish
python3 projects/doc-chat/tests/test_ui.py                 # all 26 (~70 s; model tests need llm start, browser tests need Brave/Chromium)
python3 projects/doc-chat/tests/test_ui.py Api             # 13 API tests, no model, no browser
SHOTS=/tmp/shots python3 projects/doc-chat/tests/test_ui.py   # also save screenshots
```

| Group | Checks |
|---|---|
| API (13) | page served with its token; **API refuses requests without the token or with a foreign `Host`**; upload → progress events → document added and the chat named after it; same name twice → `handbook (2).pdf`; unsupported / empty / damaged uploads refused and nothing left behind; `../../escape.txt` stays inside the chat folder; opening a local folder (recursively, in place, no duplicates); page text with highlight spans (incl. `...` quotes and line breaks), page boxes within the page, PNG rendering, 404s; rename / remove / clear / delete (files removed from disk); asking without documents → error event; chats reload from disk |
| With the model (6) | question → verified answer citing p. 4; "What is her job title?" answered from the conversation; summary; two questions at once → the second waits for the first, both right; **the answer streams** (each update extends the last; the final one equals the checked answer); **read-ahead** makes the chat *ready* and a second one is skipped; **a question in another chat cancels a running 65-page read-ahead** and is answered in < 25 s |
| **Real browser (7)** | headless Brave via the DevTools protocol: empty state; **upload through the real file input**; chip → page viewer, next page; **ask through the real form** → progress line → verified answer with NOK 820 → click the citation → quote highlighted on page 5 → *Page* view: image loaded with the quote boxed → follow-up answered; reload keeps the chat; rename; new chat (an empty one is reused, not duplicated); a bad path shows an error in the dialog; dark theme colours; **phone width: no sideways scroll**, menu button; **no JavaScript errors** at any step |

**Last run (2026-10-26): 26/26 passed in 70 s**, with `-W error::ResourceWarning`. The browser test also waits for *Ready* after the upload (the read-ahead). The tests found and fixed: empty "New chat" entries piling up (now reused); the highlight only existed in the text view (now also boxed on the page image); the header squeezed the title when the viewer was open.

---

## Limits and ideas

- **False premises are labelled "Not found"** even though the text corrects them (see [what's still missed](#final-results)).
- **Keyword search, even with model-suggested words, can be fooled by decoys:** pages that use the question's words for something else. Embeddings (project 3.1, private RAG) would rank by meaning, at the cost of a second model in memory.
- **The check proves a quote exists, not that the answer interprets it correctly.** `chat` once answered with a real quote about the wrong certificate. Read the quotes for anything important.
- **Charts and images** are not read (OCR reads text only). The `chat` model can see images, so sending rendered pages to it is a possible extension.
- **Big summaries take time:** ~1 minute per 100k characters (the 477-page Ghostscript manual: ~12 min).
- **Web interface:** single user, on this machine (no accounts; anyone with access to your login can open it). OCR'd scanned pages get highlights in the *Text* view only (tesseract's word positions aren't kept yet). A question that is already running can't be cancelled; it finishes in the background.
- **Ideas:** per-folder indexes for very large collections; keeping tesseract's word boxes so scanned pages get on-page highlights too; streaming the answer text as it's written.
