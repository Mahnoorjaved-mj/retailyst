"""Build readable PDFs from the Markdown docs. The Markdown files stay the source.

Run from the repo root (venv active):
    python tools/build_docs_pdf.py            # writes docs/pdf/*.pdf
    python tools/build_docs_pdf.py --check    # build in a temp folder only (used by CI)

Pure Python (markdown + xhtml2pdf), so it works on Windows without extra installs.
Rule: at the end of every phase, run this script and commit the updated PDFs.
"""

import argparse
import html
import re
import sys
import tempfile
from datetime import date
from pathlib import Path

import markdown
from pypdf import PdfReader
from xhtml2pdf import pisa

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "pdf"
TEAM = [
    "Mahnoor Javed (SP23-BSCS-0017)",
    "Sonia (FA23-BSCS-0010)",
    "Sakina Misbah Shaikh (FA23-BSCS-0042)",
]
SUPERVISOR = "Supervisor: Sir Abdul Ghafoor"
APP_ORDER = ["README", "how-it-works", "criteria", "decisions", "api", "integrations", "results"]
MAX_CODE_LINE = 92

# Characters the built-in PDF fonts cannot show, replaced with plain text.
REPLACE = {
    "→": "->",
    "←": "<-",
    "↔": "<->",
    "≥": ">=",
    "≤": "<=",
    "≠": "!=",
    "−": "-",
    "☐": "[ ]",
    "☑": "[x]",
    "✓": "[x]",
    "✗": "[ ]",
    "✔": "[x]",
    "•": "-",
    "≈": "~",
    " ": " ",
    "‑": "-",
    "─": "-",
    "│": "|",
    "└": "+",
    "├": "+",
    "┌": "+",
    "┐": "+",
    "┘": "+",
    "┬": "+",
    "┴": "+",
    "┼": "+",
    "…": "...",
}


def md(path: str) -> Path:
    return ROOT / path


def app_files(folder: str) -> list[Path]:
    """README of the part, then its docs/ in the agreed order, then any other .md files."""
    base = ROOT / folder
    docs = base / "docs"
    files = [base / "README.md"] if (base / "README.md").exists() else []
    known = []
    for name in APP_ORDER:
        path = docs / f"{name}.md"
        if path.exists():
            known.append(path)
    rest = sorted(p for p in docs.glob("*.md") if p not in known)
    return files + known + rest


def collections() -> dict[str, tuple[str, list[Path]]]:
    project = [
        md("README.md"),
        *[
            md(f"docs/{n}.md")
            for n in [
                "overview",
                "architecture",
                "tech-stack",
                "setup",
                "conventions",
                "database",
                "algorithms",
                "roadmap",
            ]
        ],
        md("PROGRESS.md"),
        md("INTEGRATIONS.md"),
        md("CHANGELOG.md"),
        md("docs/decisions/README.md"),
        *sorted((ROOT / "docs" / "decisions").glob("0*.md")),
    ]
    integration = [md("INTEGRATIONS.md"), md("core/docs/pos-webhook.md")]
    for folder in ["core", "assortment_app", "stock_app", "pricing_app", "assistant_app"]:
        path = ROOT / folder / "docs" / "integrations.md"
        if path.exists():
            integration.append(path)
    reports = sorted((ROOT / "docs" / "reports").glob("*.md"))
    fyp1 = [
        md(f"docs/fyp1/{name}.md")
        for name in [
            "summary",
            "implementation",
            "results",
            "testing",
            "screenshots",
            "demo-script",
            "fyp2-plan",
        ]
    ]
    return {
        "Retailyst-FYP1-Report.pdf": ("FYP-1 report material", fyp1),
        "Retailyst-Project.pdf": ("Project documentation", project),
        "Retailyst-Core-Platform.pdf": ("Core platform", app_files("core")),
        "Retailyst-Assortment.pdf": ("Assortment app", app_files("assortment_app")),
        "Retailyst-Stock.pdf": ("Stock app", app_files("stock_app")),
        "Retailyst-Pricing.pdf": ("Pricing app", app_files("pricing_app")),
        "Retailyst-AI-Assistant.pdf": ("AI Assistant app", app_files("assistant_app")),
        "Retailyst-Integration-Guide.pdf": ("Integration guide", integration),
        "Retailyst-Phase-Reports.pdf": ("Phase reports", reports),
    }


# ---------- Markdown to HTML ----------


def clean_text(text: str) -> str:
    for old, new in REPLACE.items():
        text = text.replace(old, new)
    return text


def wrap_code(text: str) -> str:
    """Break very long lines inside fenced code blocks so they stay on the page."""

    def wrap_block(match: re.Match) -> str:
        lines = []
        for line in match.group(0).splitlines():
            while len(line) > MAX_CODE_LINE:
                lines.append(line[:MAX_CODE_LINE])
                line = "    " + line[MAX_CODE_LINE:]
            lines.append(line)
        return "\n".join(lines)

    return re.sub(r"```.*?```", wrap_block, text, flags=re.S)


def links_to_text(body: str, source: Path) -> str:
    """Links to other docs cannot work inside a PDF: keep only their text. Web links stay."""

    def replace(match: re.Match) -> str:
        href, label = match.group(1), match.group(2)
        if href.startswith(("http://", "https://", "mailto:")):
            return match.group(0)
        return label

    return re.sub(r'<a href="([^"]*)"[^>]*>(.*?)</a>', replace, body, flags=re.S)


LONG_TOKEN = 16  # characters: longer words (paths, env vars, links) do not fit a table column


def mark_long_cells(body: str) -> str:
    """Give table cells with a long unbroken word the class "long", so only those cells may
    break inside words. Other cells keep normal word wrapping."""

    def replace(match: re.Match) -> str:
        text = html.unescape(re.sub(r"<[^>]+>", " ", match.group(2)))
        if any(len(word) > LONG_TOKEN for word in text.split()):
            return f'<td class="long">{match.group(2)}</td>'
        return match.group(0)

    return re.sub(r"<td(\s[^>]*)?>(.*?)</td>", replace, body, flags=re.S)


def embed_images(body: str, source: Path) -> str:
    """Local images are embedded. Remote images (for example status badges) become their alt
    text, so the build never needs the internet."""

    def replace(match: re.Match) -> str:
        tag = match.group(0)
        src = re.search(r'src="([^"]*)"', tag).group(1)
        if src.startswith(("http://", "https://")):
            alt = re.search(r'alt="([^"]*)"', tag)
            return alt.group(1) if alt else ""
        if src.startswith("data:"):
            return tag
        path = (source.parent / src).resolve()
        if not path.exists():
            return f"<i>[missing image: {html.escape(src)}]</i>"
        return tag.replace(src, path.as_uri())

    return re.sub(r"<img [^>]*>", replace, body)


def section_html(path: Path) -> str:
    text = clean_text(path.read_text(encoding="utf-8"))
    text = wrap_code(text)
    body = markdown.markdown(text, extensions=["tables", "fenced_code", "sane_lists"])
    body = links_to_text(body, path)
    body = body.replace("<table>", '<table repeat="1">')  # repeat the header row on new pages
    body = mark_long_cells(body)
    body = embed_images(body, path)
    relative = path.relative_to(ROOT).as_posix()
    first = re.search(r"<h1>(.*?)</h1>", body, flags=re.S)
    title = re.sub(r"<[^>]+>", "", first.group(1)) if first else relative
    if first:
        body = body.replace(first.group(0), "", 1)
    return (
        '<div class="section">'
        f"<h1>{title}</h1>"
        f'<p class="source">Source: {html.escape(relative)}</p>'
        f"{body}</div>"
    )


CSS = """
@page {
  size: a4 portrait;
  margin: 2cm 1.8cm 2.2cm 1.8cm;
  @frame footer { -pdf-frame-content: footer; bottom: 0.8cm; margin-left: 1.8cm;
                  margin-right: 1.8cm; height: 0.8cm; }
}
body { font-family: Helvetica; font-size: 10.5pt; line-height: 1.35; color: #1f2933; }
h1 { font-size: 19pt; color: #0f766e; margin: 0 0 4pt 0; }
h2 { font-size: 14pt; color: #134e4a; margin-top: 14pt; border-bottom: 1px solid #99c9c4;
     padding-bottom: 2pt; }
h3 { font-size: 12pt; color: #134e4a; margin-top: 10pt; }
h4 { font-size: 11pt; }
p, li { margin: 3pt 0; }
.source { color: #6b7280; font-size: 8.5pt; margin-bottom: 8pt; }
table { width: 100%; margin: 6pt 0; }
th { background-color: #e6f2f1; font-weight: bold; text-align: left; }
th, td { border: 0.6pt solid #9aa5b1; padding: 3pt 4pt; vertical-align: top; font-size: 9pt; }
td.long { -pdf-word-wrap: CJK; }  /* a cell with a long name or link may break inside words */
code { font-family: Courier; font-size: 9pt; background-color: #f1f5f9; }
pre { font-family: Courier; font-size: 8.5pt; background-color: #f1f5f9; padding: 6pt;
      border: 0.5pt solid #d6dde4; }
blockquote { color: #374151; border-left: 3pt solid #99c9c4; padding-left: 8pt; }
.cover { text-align: center; }
.cover .name { font-size: 34pt; font-weight: bold; color: #0f766e; margin-top: 150pt; }
.cover .title { font-size: 20pt; color: #134e4a; margin-top: 10pt; }
.cover .meta { font-size: 11pt; color: #374151; margin-top: 4pt; }
.toc-title { font-size: 19pt; color: #0f766e; }
pdftoc { color: #1f2933; }
pdftoc.pdftoclevel0 { font-weight: bold; margin-top: 4pt; }
#footer { text-align: center; color: #6b7280; font-size: 8.5pt; }
"""


def document_html(title: str, files: list[Path]) -> str:
    team = "<br/>".join(TEAM)
    cover = (
        '<div class="cover">'
        '<p class="name">Retailyst</p>'
        f'<p class="title">{html.escape(title)}</p>'
        '<p class="meta">Final Year Project – Muhammad Ali Jinnah University, Karachi</p>'
        f'<p class="meta" style="margin-top: 30pt;">{team}</p>'
        f'<p class="meta">{SUPERVISOR}</p>'
        f'<p class="meta" style="margin-top: 30pt;">Built on {date.today():%d %B %Y}</p>'
        "</div>"
    )
    sections = "".join("<pdf:nextpage />" + section_html(path) for path in files)
    if not files:
        sections = "<pdf:nextpage /><p>No documents yet.</p>"
    toc = '<pdf:nextpage /><p class="toc-title">Contents</p><pdf:toc />'
    footer = f'<div id="footer">Retailyst – {html.escape(title)} – page <pdf:pagenumber /></div>'
    return (
        f"<html><head><meta charset='utf-8'/><style>{CSS}</style></head>"
        f"<body>{footer}{cover}{toc}{sections}</body></html>"
    )


def build(target: Path) -> list[tuple[str, int, int]]:
    target.mkdir(parents=True, exist_ok=True)
    built = []
    for file_name, (title, files) in collections().items():
        files = [f for f in files if f.exists()]
        out = target / file_name
        with open(out, "wb") as handle:
            result = pisa.CreatePDF(document_html(title, files), dest=handle, encoding="utf-8")
        if result.err:
            raise RuntimeError(f"Could not build {file_name}: {result.err} errors")
        pages = len(PdfReader(out).pages)
        built.append((file_name, len(files), pages))
    return built


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the docs as PDFs.")
    parser.add_argument("--check", action="store_true", help="build in a temp folder only")
    args = parser.parse_args()
    if args.check:
        with tempfile.TemporaryDirectory() as tmp:
            built = build(Path(tmp))
    else:
        built = build(OUT)
    for name, sources, pages in built:
        print(f"{name:34} {sources:3} files  {pages:4} pages")
    print(
        "Checked only (nothing written)." if args.check else f"Written to {OUT.relative_to(ROOT)}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
