# Security notes for `docchat` and `docchat-ui`

Documents people ask questions about are often the ones they'd least like to leak: contracts, medical letters,
internal manuals. docchat is built so they never leave the machine, and so a malicious web page or file can't reach
them through the web interface.

## Nothing leaves the machine

- By default, answers come from a **local** model (llama.cpp's `llama-server` on `127.0.0.1`). No document text,
  question or answer is sent to any external service.
- The **cloud** backend is opt-in: it is offered only when an API key is configured (`LLM_CLOUD_KEY_FILE`), and the UI
  shows which backend each question used. Choosing it sends the question and the relevant document text to that
  provider.
- Scanned pages are OCR'd locally with Tesseract; extracted text is cached under `~/.cache/docchat`.

## The web interface is for this machine only

`docchat-ui` is a small local web server, and local web servers are a classic target: any website you visit can try
to send requests to `http://127.0.0.1`. Three layers stop that:

| Layer | Stops |
|---|---|
| **Listens on 127.0.0.1 only** | other machines on the network |
| **Host header check** (`127.0.0.1`, `localhost`, `[::1]` only) | DNS rebinding, where a malicious site points its own domain at your machine |
| **Per-run secret token**, compared in constant time | any page that isn't the one this server just served: a new random token is generated at every start and embedded only in that page |

## The public demo

`DOCCHAT_UI_DEMO=1` is for hosting it on the internet, behind a TLS proxy:

- **Private per visitor.** The page sets an anonymous, random `HttpOnly; Secure; SameSite=Strict` cookie. Every chat
  records the cookie that created it, and another visitor's chat, page image or job stream answers `404`, as if it
  didn't exist.
- **Short-lived.** Chats and their uploads are deleted an hour after their last use.
- **Small uploads.** Each file is limited to 5 MB and 40 pages. Opening a path on the server is refused, so visitors can
  read only the files they upload and the bundled samples.
- **Limited.** Questions are limited per visitor address (5 a minute and 40 a day), and the demo has a daily total of
  300, to protect the free model quota. A summary counts as 3 questions. The address is the last `X-Forwarded-For`
  entry, the one the TLS proxy adds; earlier entries could be forged and are ignored. Clearing the cookie doesn't reset
  the limit.
- **Allowed hosts.** The Host check accepts only the names in `DOCCHAT_UI_HOSTS` in addition to the local names, and
  the server refuses to listen beyond `127.0.0.1` unless demo mode is on.
- The cloud API key is read from a file on the server (`LLM_CLOUD_KEY_FILE`). It is never sent to the browser.

## Browser hardening

- Every response (the page, the API, page images and event streams) sends `X-Content-Type-Options: nosniff`,
  `X-Frame-Options: DENY`, `Referrer-Policy: no-referrer`, `Cross-Origin-Opener-Policy` and
  `Cross-Origin-Resource-Policy: same-origin` (so another site can't even load a rendered page image), and a
  `Permissions-Policy` that turns off camera, microphone and location.
- The page has a **Content-Security-Policy**: it loads everything from this server only (no CDNs, no external
  fonts or scripts), can't be framed, and allows no plugins or base-URL tricks.
- Answers and document text are inserted into the page as text, never as HTML.

## Uploads

- Uploads are capped at 500 MB and limited to the formats docchat reads.
- Uploaded file names are sanitised: a name like `../../.ssh/id_rsa` can't write outside the chat's own folder.
- One worker processes model requests in order, so a flood of requests queues instead of exhausting the machine.

## Answers you can check

Every quoted citation is matched against the document before it is shown, and one click highlights it on the real
page, so a model inventing a quote is caught rather than trusted.

## Checks

`tests/test_ui.py` covers the token and Host checks, the security headers on every response, refused bad uploads
and the path-escape case, alongside the engine's own suite (`tests/test_docchat.py`).

## Reporting a vulnerability

Please email **khandelwalv971@gmail.com** rather than opening a public issue.
