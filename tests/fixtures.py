"""Test documents for docchat, generated with the standard library only.

- make_pdf(): a minimal multi-page text PDF writer (Helvetica), readable by pdftotext
- HANDBOOK: a fictional company handbook. Invented facts, so answers can't come from model knowledge.
- build_big(): a ~200-page text document (llama.cpp's own docs) with 5 planted "needle" facts
- build_docx() / build_html(): the other input formats
"""
import glob, os, subprocess, tempfile, textwrap, zipfile


def _esc(s):
    return s.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


def make_pdf(path, pages, wrap=92):
    """Write a PDF with one text page per entry of `pages` (each a string; blank lines kept)."""
    objs = {1: b"<< /Type /Catalog /Pages 2 0 R >>",
            3: b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>"}
    kids, n = [], 4
    for text in pages:
        lines = []
        for para in text.split("\n"):
            lines += textwrap.wrap(para, wrap) or [""]
        stream = "BT /F1 11 Tf 14 TL 56 780 Td\n" + "".join(f"({_esc(l)}) Tj T*\n" for l in lines) + "ET"
        data = stream.encode("cp1252", errors="replace")
        objs[n] = b"<< /Length %d >>\nstream\n" % len(data) + data + b"\nendstream"
        objs[n + 1] = (b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 842] "
                       b"/Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % n)
        kids.append(n + 1)
        n += 2
    objs[2] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (" ".join(f"{k} 0 R" for k in kids).encode(), len(kids))
    out, offsets = bytearray(b"%PDF-1.4\n"), {}
    for i in sorted(objs):
        offsets[i] = len(out)
        out += b"%d 0 obj\n" % i + objs[i] + b"\nendobj\n"
    xref = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(objs) + 1)
    out += b"".join(b"%010d 00000 n \n" % offsets[i] for i in sorted(objs))
    out += b"trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref)
    with open(path, "wb") as f:
        f.write(out)


HANDBOOK = [
    # page 1
    "Northwind Orbital Logistics - Employee Handbook\n\nVersion 4.2, effective 1 March 2026\n\n"
    "Northwind Orbital Logistics was founded in 2011 in Tromso, Norway, and today employs 412 people across "
    "satellite ground operations, freight planning and software. This handbook explains the policies that apply "
    "to all permanent employees. Where a local agreement differs, the local agreement applies.",
    # page 2
    "1. Working hours\n\nNorthwind uses flexible working time. Core hours are 10:00 to 15:00, Monday to Thursday; "
    "every employee should be available during core hours. On Fridays the working day ends at 14:30, which we call "
    "Short Friday. Overtime must be agreed with your team lead in advance and is compensated as time off in lieu.",
    # page 3
    "2. Annual leave\n\nEvery employee receives 27 days of paid annual leave per calendar year. One additional day is "
    "granted for every 3 completed years of service, up to a maximum of 32 days per year. Up to 6 unused days can be "
    "carried over into the next year, but carried-over days must be taken before 31 March or they are lost.",
    # page 4
    "3. Remote work\n\nEmployees may work remotely up to 3 days per week. Teams that want to become remote-first must "
    "be approved by the Director of Operations, Ingrid Solheim. Each employee may claim a home-office equipment "
    "allowance of NOK 6,500 once every 3 years, against receipts.",
    # page 5
    "4. Travel and expenses\n\nFlights shorter than 6 hours are booked in economy class. Business class is allowed "
    "only for flights longer than 6 hours. The daily allowance (per diem) for business travel is NOK 820. Expense "
    "claims must be submitted within 45 days of the trip; later claims are not reimbursed.",
    # page 6
    "5. Security and access badges\n\nBadges are colour-coded: blue badges for staff, orange badges for contractors "
    "and green badges for visitors. Visitors must be escorted at all times. A lost badge must be reported to the "
    "security desk within 2 hours, on internal extension 4417, so it can be deactivated.",
    # page 7
    "6. Learning and development\n\nEvery employee has an annual training budget of NOK 18,000 for courses, books "
    "and certifications. Employees who give a talk at a conference receive 2 extra days off for preparation. "
    "Training requests are approved by your team lead.",
    # page 8
    "7. Health and sick leave\n\nYou may self-certify sick leave for up to 4 days in a row. From the fifth day, a "
    "doctor's note is required. Northwind covers 10 physiotherapy sessions per year for every employee.",
    # page 9
    "8. Code of conduct\n\nEmployees may accept gifts worth up to NOK 500 from business partners; anything more valuable "
    "must be declined or reported. Concerns about misconduct can be reported to ethics@northwind-orbital.example or "
    "to the confidential hotline 800 41 992.",
    # page 10
    "9. Leaving Northwind\n\nCompany equipment must be returned within 5 working days after your last day. Every "
    "leaver is offered an exit interview with their HR partner. The final payslip is paid in the next regular payroll "
    "run, on the 25th of the month.",
]

NEEDLES = [  # (fraction through the document, sentence)
    (0.08, "Planted fact one: the maintenance window for the Halvorsen cluster is every second Tuesday from "
           "02:00 to 04:00 UTC."),
    (0.31, "Planted fact two: the internal benchmark machine is nicknamed Bluefin and has 96 GB of DDR5 memory."),
    (0.52, "Planted fact three: the default retry limit for the Kestrel uploader is 7 attempts with a 90 second "
           "back-off."),
    (0.71, "Planted fact four: release builds are signed with the key labelled ORCA-2026-B, which expires on "
           "30 November 2027."),
    (0.93, "Planted fact five: the on-call rotation for the Vesper team changes every Wednesday at 09:30."),
]


def build_handbook(directory):
    path = os.path.join(directory, "handbook.pdf")
    make_pdf(path, HANDBOOK)
    return path


def build_scan(directory):
    """The handbook as a scanned PDF: page images only, no text layer (needs pdftoppm + ImageMagick)."""
    src, out = build_handbook(directory), os.path.join(directory, "scan.pdf")
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["pdftoppm", "-r", "150", "-gray", src, os.path.join(tmp, "pg")], check=True)
        imgs = sorted(glob.glob(os.path.join(tmp, "pg-*")))
        subprocess.run(["magick", *imgs, "-compress", "jpeg", out], check=True)
    return out


FILLER_TOPICS = ["server", "model", "context", "tokens", "cache", "batch", "thread", "memory", "layer", "quantization",
                 "sampling", "prompt", "template", "build", "backend", "device", "kernel", "tensor", "buffer", "request",
                 "endpoint", "parameter", "option", "flag", "throughput", "latency", "graph", "weights", "format", "file"]
FILLER_VERBS = ["controls", "limits", "sets", "reduces", "increases", "affects", "selects", "stores", "loads", "splits"]


def filler_text(size):
    """Deterministic technical-sounding prose (no network, no external files), for when ~/llama.cpp/docs isn't
    there, e.g. in CI. Same shape as the real docs: many short paragraphs over a shared vocabulary, so keyword
    search has to work to find the planted sentences."""
    import random
    rnd, paras, total = random.Random(20261208), [], 0
    while total < size:
        words = rnd.sample(FILLER_TOPICS, 6)
        para = (f"## The {words[0]} {words[1]}\n\nThe {words[0]} {rnd.choice(FILLER_VERBS)} the {words[2]} of each "
                f"{words[3]}; a larger {words[4]} {rnd.choice(FILLER_VERBS)} the {words[5]}. Section {len(paras) + 1} "
                f"explains when to change the {words[1]} and how the {words[2]} {rnd.choice(FILLER_VERBS)} the {words[3]}.")
        paras.append(para)
        total += len(para) + 2
    return "\n\n".join(paras)


def build_big(directory, llama_docs=os.path.expanduser("~/llama.cpp/docs")):
    files = sorted(glob.glob(os.path.join(llama_docs, "**", "*.md"), recursive=True))
    text = "\n\n".join(open(f, errors="replace").read() for f in files)
    if len(text) < 200_000:  # no llama.cpp checkout here (CI): generate a document of the same size instead
        text = filler_text(300_000)
    text = (text * 2)[:600_000]  # ~200 pseudo-pages, well over docchat's 150k-character budget
    paras = text.split("\n\n")
    for frac, sentence in sorted(NEEDLES, reverse=True):
        paras.insert(int(len(paras) * frac), sentence)
    path = os.path.join(directory, "big.md")
    with open(path, "w") as f:
        f.write("\n\n".join(paras))
    return path


def build_docx(path, paragraphs):
    body = "".join(f"<w:p><w:r><w:t xml:space=\"preserve\">{p.replace('&', '&amp;').replace('<', '&lt;')}</w:t></w:r></w:p>"
                   for p in paragraphs)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("[Content_Types].xml", '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/'
                   'package/2006/content-types"><Default Extension="xml" ContentType="application/xml"/></Types>')
        z.writestr("word/document.xml", '<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/'
                   f'wordprocessingml/2006/main"><w:body>{body}</w:body></w:document>')
    return path


def build_html(path, paragraphs):
    with open(path, "w") as f:
        f.write("<html><head><style>p{color:red}</style><script>var hidden='SCRIPT TEXT';</script></head><body>"
                + "".join(f"<p>{p}</p>" for p in paragraphs) + "</body></html>")
    return path
