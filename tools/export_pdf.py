#!/usr/bin/env python3
"""
export_pdf.py — Publication-Grade Markdown-to-PDF Exporter with KaTeX Verification Gate

Features battle-tested on 50+ page math-heavy technical textbooks:
  - Single-pass math protector (leaves fenced & inline code untouched; supports blockquoted display math).
  - CommonMark CJK bold flanking bug fixer (**...** adjacent to Chinese punctuation).
  - GitHub Alert Callout cards (> [!IMPORTANT], [!TIP], [!WARNING], [!NOTE], [!CAUTION]).
  - Base64 image embedding with print pagination protection (.figure-wrap).
  - Automatic horizontal scaling for ultra-wide display equations so nothing clips off A4 margins.
  - Local offline KaTeX support (--katex-dir or tools/vendor/katex/) with automatic CDN fallback.
  - Cross-platform headless Chrome/Edge/Chromium detection + automatic DOM KaTeX zero-error gate.

Usage:
  python tools/export_pdf.py top-courses/study-docs/M01-架构与分词基础
  python tools/export_pdf.py path/to/chapter.md --out-dir dist/
"""

from __future__ import annotations

import argparse
import base64
import html
import os
import platform
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from bs4 import BeautifulSoup
from markdown_it import MarkdownIt
from pygments import highlight
from pygments.formatters import HtmlFormatter
from pygments.lexers import TextLexer, get_lexer_by_name

ALERT_STYLES = {
    "IMPORTANT": ("核心要点 / IMPORTANT", "callout-important"),
    "WARNING": ("关键警示 / WARNING", "callout-warning"),
    "TIP": ("工程技巧 / TIP", "callout-tip"),
    "NOTE": ("补充说明 / NOTE", "callout-note"),
    "CAUTION": ("高危注意 / CAUTION", "callout-caution"),
}

KATEX_CDN_CSS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.css"
KATEX_CDN_JS = "https://cdn.jsdelivr.net/npm/katex@0.16.11/dist/katex.min.js"


def detect_browser(override: str | None = None) -> str:
    if override:
        if Path(override).exists():
            return override
        found = shutil.which(override)
        if found:
            return found
        raise FileNotFoundError(f"Browser not found: {override}")

    system = platform.system().lower()
    candidates: list[str] = []
    if system == "windows":
        candidates = [
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
            r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        ]
    elif system == "darwin":
        candidates = [
            "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
            "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
            "/Applications/Chromium.app/Contents/MacOS/Chromium",
        ]
    else:
        candidates = ["google-chrome", "chromium", "chromium-browser", "microsoft-edge"]

    for c in candidates:
        if Path(c).exists():
            return c
        found = shutil.which(c)
        if found:
            return found
    raise FileNotFoundError(
        "No Chrome/Edge/Chromium executable found. Install Chrome/Edge or pass --browser /path/to/chrome."
    )


def resolve_katex_tags(katex_dir: Path | None) -> tuple[str, str]:
    """Use local KaTeX dist if available, otherwise fall back to jsDelivr CDN."""
    if katex_dir is None:
        default_vendor = Path(__file__).resolve().parent / "vendor" / "katex"
        if (default_vendor / "katex.min.css").exists() and (default_vendor / "katex.min.js").exists():
            katex_dir = default_vendor

    if katex_dir and (katex_dir / "katex.min.css").exists() and (katex_dir / "katex.min.js").exists():
        css_uri = (katex_dir / "katex.min.css").resolve().as_uri()
        js_uri = (katex_dir / "katex.min.js").resolve().as_uri()
        return (
            f'<link rel="stylesheet" href="{css_uri}" />',
            f'<script src="{js_uri}"></script>',
        )
    return (
        f'<link rel="stylesheet" href="{KATEX_CDN_CSS}" />',
        f'<script src="{KATEX_CDN_JS}"></script>',
    )


def protect_math(md_text: str) -> tuple[str, list[str], list[str]]:
    """Single-pass scanner leaving code blocks untouched while protecting $$...$$ and $...$."""
    display_store: list[str] = []
    inline_store: list[str] = []

    token_pattern = re.compile(
        r"(?P<fenced>^[ \t]*```[\s\S]*?^[ \t]*```[ \t]*$)"
        r"|(?P<inline_code>`[^`\n]+`)"
        r"|(?P<display>\$\$[\s\S]*?\$\$)"
        r"|(?P<inline>(?<!\\)\$(?!\$)([^\$\n]+?)(?<!\\)\$)",
        re.MULTILINE,
    )

    def repl(m: re.Match) -> str:
        if m.group("fenced") is not None or m.group("inline_code") is not None:
            return m.group(0)
        if m.group("display") is not None:
            raw = m.group("display")[2:-2]
            lines = [re.sub(r"^[ \t]*>[ \t]?", "", ln) for ln in raw.splitlines()]
            tex = "\n".join(lines).strip()
            idx = len(display_store)
            display_store.append(tex)
            return f"MATHDISPLAYTOKEN{idx}ENDTOKEN"
        if m.group("inline") is not None:
            tex = m.group(5).strip()
            idx = len(inline_store)
            inline_store.append(tex)
            return f"MATHINLINETOKEN{idx}ENDTOKEN"
        return m.group(0)

    protected = token_pattern.sub(repl, md_text)
    return protected, display_store, inline_store


def fix_cjk_bold_html(soup: BeautifulSoup) -> None:
    """Fix CommonMark flanking-delimiter edge cases where **...** touches CJK punctuation."""
    for block in soup.find_all(["p", "li", "td", "th"]):
        if "**" not in block.get_text():
            continue
        code_slots: list[str] = []
        raw_inner = block.decode_contents()

        def save_code(m: re.Match) -> str:
            code_slots.append(m.group(0))
            return f"CODESLOT{len(code_slots) - 1}END"

        masked = re.sub(r"<code\b[^>]*>[\s\S]*?</code>", save_code, raw_inner)
        if "**" not in masked:
            continue
        fixed = re.sub(r"\*\*((?:(?!\*\*).)+?)\*\*", r"<strong>\1</strong>", masked)
        if fixed != masked:
            for idx, orig_code in enumerate(code_slots):
                fixed = fixed.replace(f"CODESLOT{idx}END", orig_code)
            frag = BeautifulSoup(fixed, "html.parser")
            block.clear()
            for child in list(frag.contents):
                block.append(child.extract())


def transform_alerts(soup: BeautifulSoup) -> None:
    """Convert GitHub-style > [!IMPORTANT] blockquotes into styled callout cards."""
    for bq in list(soup.find_all("blockquote")):
        first_p = bq.find("p")
        if not first_p:
            continue
        first_text = first_p.get_text()
        m = re.match(r"^\s*\[!(IMPORTANT|WARNING|TIP|NOTE|CAUTION)\]\s*", first_text)
        if not m:
            continue
        kind = m.group(1)
        label, css_class = ALERT_STYLES[kind]

        for child in list(first_p.children):
            if isinstance(child, str):
                new_str = re.sub(r"^\s*\[!" + kind + r"\]\s*\n?", "", child, count=1)
                child.replace_with(new_str)
                break
        while first_p.contents and (
            (isinstance(first_p.contents[0], str) and first_p.contents[0].strip() == "")
            or getattr(first_p.contents[0], "name", None) == "br"
        ):
            first_p.contents[0].extract()
        if not first_p.get_text(strip=True) and not first_p.find():
            first_p.decompose()

        wrapper = soup.new_tag("div", **{"class": f"callout {css_class}"})
        title_div = soup.new_tag("div", **{"class": "callout-title"})
        title_div.string = label
        body_div = soup.new_tag("div", **{"class": "callout-body"})
        for child in list(bq.children):
            body_div.append(child.extract())
        wrapper.append(title_div)
        wrapper.append(body_div)
        bq.replace_with(wrapper)


def embed_images(soup: BeautifulSoup, md_dir: Path) -> int:
    """Embed local images as base64 data URIs and wrap standalone images in figure blocks."""
    img_count = 0
    for img in list(soup.find_all("img")):
        src = img.get("src", "")
        if not src or src.startswith(("http://", "https://", "data:")):
            continue
        img_path = (md_dir / src).resolve()
        if not img_path.exists():
            print(f"  [WARN] Missing image: {img_path}", file=sys.stderr)
            continue
        ext = img_path.suffix.lower().lstrip(".")
        mime = "image/png" if ext == "png" else ("image/svg+xml" if ext == "svg" else f"image/{ext}")
        b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
        img["src"] = f"data:{mime};base64,{b64}"
        img_count += 1

        parent = img.parent
        if parent and parent.name == "p" and len([c for c in parent.contents if str(c).strip()]) == 1:
            fig_div = soup.new_tag("div", **{"class": "figure-wrap"})
            fig_div.append(img.extract())
            parent.replace_with(fig_div)
    return img_count


def restore_math_html(html_body: str, display_store: list[str], inline_store: list[str]) -> str:
    def repl_display(m: re.Match) -> str:
        idx = int(m.group(1))
        tex_attr = html.escape(display_store[idx], quote=True)
        return f'<div class="math-display" data-tex="{tex_attr}"></div>'

    def repl_inline(m: re.Match) -> str:
        idx = int(m.group(1))
        tex_attr = html.escape(inline_store[idx], quote=True)
        return f'<span class="math-inline" data-tex="{tex_attr}"></span>'

    html_body = re.sub(r"<p>\s*MATHDISPLAYTOKEN(\d+)ENDTOKEN\s*</p>", repl_display, html_body)
    html_body = re.sub(r"MATHDISPLAYTOKEN(\d+)ENDTOKEN", repl_display, html_body)
    html_body = re.sub(r"MATHINLINETOKEN(\d+)ENDTOKEN", repl_inline, html_body)
    return html_body


def highlight_code(code: str, lang: str, attrs: str) -> str:
    try:
        lexer = get_lexer_by_name(lang.strip()) if lang and lang.strip() else TextLexer()
    except Exception:
        lexer = TextLexer()
    formatter = HtmlFormatter(cssclass="codehilite", nowrap=False)
    return highlight(code, lexer, formatter)


CSS_TEMPLATE = """
@page {
  size: A4;
  margin: 16mm 14mm 17mm 14mm;
  @bottom-center {
    content: counter(page) " / " counter(pages);
    font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif;
    font-size: 8.5pt;
    color: #64748B;
  }
}
* { box-sizing: border-box; }
html, body {
  margin: 0; padding: 0; background: #FFFFFF; color: #1E293B;
  font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "Segoe UI", sans-serif;
  font-size: 9.8pt; line-height: 1.68;
  -webkit-print-color-adjust: exact; print-color-adjust: exact;
}
.container { width: 100%; max-width: 100%; }
h1 {
  font-size: 18pt; line-height: 1.3; color: #0F172A;
  margin: 0 0 12px 0; padding-bottom: 8px; border-bottom: 2.5px solid #2563EB;
}
h2 {
  font-size: 13.5pt; line-height: 1.35; color: #0F172A;
  margin: 22px 0 9px 0; padding-bottom: 4px; border-bottom: 1.2px solid #CBD5E1;
  break-after: avoid; page-break-after: avoid;
}
h3 {
  font-size: 11.2pt; line-height: 1.4; color: #1E3A8A;
  margin: 15px 0 6px 0; break-after: avoid; page-break-after: avoid;
}
h4 {
  font-size: 10.2pt; line-height: 1.4; color: #334155;
  margin: 11px 0 4px 0; break-after: avoid; page-break-after: avoid;
}
p { margin: 6px 0 8px 0; text-align: justify; }
ul, ol { margin: 5px 0 9px 0; padding-left: 20px; }
li { margin: 3px 0; }
hr { border: none; border-top: 1px solid #E2E8F0; margin: 16px 0; }
a { color: #2563EB; text-decoration: none; word-break: break-all; }
blockquote {
  margin: 10px 0; padding: 8px 13px; background: #F8FAFC;
  border-left: 3.5px solid #64748B; border-radius: 0 6px 6px 0; color: #334155;
}
blockquote p:first-child { margin-top: 0; }
blockquote p:last-child { margin-bottom: 0; }
.callout {
  margin: 11px 0; border-radius: 6px; border: 1px solid #CBD5E1;
  border-left-width: 4px; overflow: hidden; break-inside: avoid; page-break-inside: avoid;
}
.callout-title { font-weight: 700; font-size: 9.2pt; padding: 6px 12px; border-bottom: 1px solid rgba(0,0,0,0.06); }
.callout-body { padding: 8px 12px; font-size: 9.3pt; }
.callout-body p:first-child { margin-top: 0; }
.callout-body p:last-child { margin-bottom: 0; }
.callout-important { background: #F5F3FF; border-color: #C4B5FD; border-left-color: #7C3AED; }
.callout-important .callout-title { color: #5B21B6; background: #EDE9FE; }
.callout-tip { background: #ECFDF5; border-color: #A7F3D0; border-left-color: #059669; }
.callout-tip .callout-title { color: #065F46; background: #D1FAE5; }
.callout-note { background: #EFF6FF; border-color: #BFDBFE; border-left-color: #2563EB; }
.callout-note .callout-title { color: #1E40AF; background: #DBEAFE; }
.callout-warning { background: #FFFBEB; border-color: #FDE68A; border-left-color: #D97706; }
.callout-warning .callout-title { color: #92400E; background: #FEF3C7; }
.callout-caution { background: #FEF2F2; border-color: #FECACA; border-left-color: #DC2626; }
.callout-caution .callout-title { color: #991B1B; background: #FEE2E2; }
code {
  font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
  font-size: 8.6pt; background: #F1F5F9; color: #0F172A;
  padding: 1px 4px; border-radius: 3px;
}
.codehilite {
  margin: 10px 0; border: 1px solid #E2E8F0; border-radius: 6px;
  background: #F8FAFC; overflow: hidden;
}
.codehilite pre {
  margin: 0; padding: 9px 11px; font-size: 8.0pt; line-height: 1.48;
  font-family: "Cascadia Code", "JetBrains Mono", "Consolas", monospace;
  white-space: pre-wrap; word-break: break-word; overflow-wrap: anywhere;
}
.codehilite code { background: transparent; padding: 0; font-size: inherit; }
.table-wrap { width: 100%; margin: 10px 0 12px 0; }
table {
  width: 100%; border-collapse: collapse; font-size: 8.6pt; line-height: 1.48;
  table-layout: auto;
}
thead { display: table-header-group; }
tr { break-inside: avoid; page-break-inside: avoid; }
th {
  background: #EFF6FF; color: #0F172A; font-weight: 700; text-align: left;
  padding: 6px 8px; border: 1px solid #CBD5E1; vertical-align: middle;
}
td {
  padding: 5.5px 8px; border: 1px solid #CBD5E1; vertical-align: top; word-break: break-word;
}
tbody tr:nth-child(even) { background: #F8FAFC; }
.figure-wrap {
  margin: 12px 0 14px 0; text-align: center; break-inside: avoid; page-break-inside: avoid;
}
.figure-wrap img {
  max-width: 100%; max-height: 225mm; width: auto; height: auto;
  display: block; margin: 0 auto; border: 1px solid #E2E8F0;
  border-radius: 6px; box-shadow: 0 1px 4px rgba(15, 23, 42, 0.06);
}
.math-display {
  margin: 10px 0 12px 0; padding: 4px 0; text-align: center;
  break-inside: avoid; page-break-inside: avoid; width: 100%; overflow: visible;
}
.math-display .katex-display { margin: 0 !important; }
.katex { font-size: 1.02em; }
td .katex, th .katex { font-size: 0.96em; }
"""


def build_html(md_path: Path, katex_dir: Path | None) -> tuple[str, int, int, int]:
    md_text = md_path.read_text(encoding="utf-8")
    protected, display_store, inline_store = protect_math(md_text)

    md_conv = MarkdownIt(
        "commonmark",
        {"html": True, "typographer": False, "breaks": False, "highlight": highlight_code},
    ).enable(["table", "strikethrough"])
    raw_html = md_conv.render(protected)

    soup = BeautifulSoup(raw_html, "html.parser")
    for pre in list(soup.find_all("pre")):
        div = pre.find("div", class_="codehilite")
        if div:
            pre.replace_with(div.extract())
    fix_cjk_bold_html(soup)
    transform_alerts(soup)
    img_count = embed_images(soup, md_path.parent)

    for tbl in list(soup.find_all("table")):
        wrap = soup.new_tag("div", **{"class": "table-wrap"})
        tbl.replace_with(wrap)
        wrap.append(tbl)

    body_html = restore_math_html(str(soup), display_store, inline_store)
    pygments_css = HtmlFormatter(style="default").get_style_defs(".codehilite")
    katex_css_tag, katex_js_tag = resolve_katex_tags(katex_dir)

    full_html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>{html.escape(md_path.stem)}</title>
{katex_css_tag}
{katex_js_tag}
<style>
{CSS_TEMPLATE}
{pygments_css}
</style>
</head>
<body>
<div class="container" id="doc-root">
{body_html}
</div>
<script>
(function() {{
  let errorCount = 0;
  const errors = [];
  if (typeof katex === "undefined") {{
    document.documentElement.setAttribute("data-katex-done", "false");
    document.documentElement.setAttribute("data-katex-errors", "999");
    return;
  }}

  document.querySelectorAll(".math-display").forEach(function(el) {{
    const tex = el.getAttribute("data-tex") || "";
    try {{
      katex.render(tex, el, {{ displayMode: true, throwOnError: true, strict: false }});
    }} catch (e) {{
      errorCount++;
      errors.push("DISPLAY: " + tex + " => " + e.message);
      katex.render(tex, el, {{ displayMode: true, throwOnError: false, strict: false }});
    }}
  }});

  document.querySelectorAll(".math-inline").forEach(function(el) {{
    const tex = el.getAttribute("data-tex") || "";
    try {{
      katex.render(tex, el, {{ displayMode: false, throwOnError: true, strict: false }});
    }} catch (e) {{
      errorCount++;
      errors.push("INLINE: " + tex + " => " + e.message);
      katex.render(tex, el, {{ displayMode: false, throwOnError: false, strict: false }});
    }}
  }});

  // Auto-fit ultra-wide display equations to A4 width so nothing clips
  const rootWidth = document.getElementById("doc-root").clientWidth || 680;
  document.querySelectorAll(".math-display").forEach(function(el) {{
    const inner = el.querySelector(".katex-display > .katex") || el.querySelector(".katex");
    if (!inner) return;
    const w = inner.scrollWidth;
    if (w > rootWidth - 4) {{
      const scale = Math.max(0.55, (rootWidth - 6) / w);
      inner.style.display = "inline-block";
      inner.style.transformOrigin = "center center";
      inner.style.transform = "scale(" + scale.toFixed(3) + ")";
    }}
  }});

  document.documentElement.setAttribute("data-katex-done", "true");
  document.documentElement.setAttribute("data-katex-errors", String(errorCount));
  if (errors.length > 0) {{
    const errBox = document.createElement("script");
    errBox.id = "katex-error-log";
    errBox.type = "application/json";
    errBox.textContent = JSON.stringify(errors);
    document.body.appendChild(errBox);
  }}
}})();
</script>
</body>
</html>
"""
    return full_html, len(display_store), len(inline_store), img_count


def export_one(
    md_path: Path,
    browser: str,
    out_dir: Path | None,
    katex_dir: Path | None,
    verify_dom: bool,
    tmp_dir: Path,
) -> bool:
    pdf_path = (out_dir / (md_path.stem + ".pdf")) if out_dir else md_path.with_suffix(".pdf")
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    html_path = tmp_dir / (md_path.stem + ".html")

    full_html, n_disp, n_inl, n_img = build_html(md_path, katex_dir)
    html_path.write_text(full_html, encoding="utf-8")
    file_uri = html_path.resolve().as_uri()

    print(f"[{md_path.name}] display_math={n_disp}, inline_math={n_inl}, images={n_img}")

    if verify_dom:
        dom_cmd = [
            browser,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--virtual-time-budget=12000",
            "--dump-dom",
            file_uri,
        ]
        res = subprocess.run(dom_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        dom = res.stdout
        done = 'data-katex-done="true"' in dom
        m_err = re.search(r'data-katex-errors="(\d+)"', dom)
        err_cnt = int(m_err.group(1)) if m_err else -1
        leftover_tok = len(re.findall(r"MATH(?:DISPLAY|INLINE)TOKEN\d+ENDTOKEN", dom))
        katex_nodes = dom.count('class="katex"')
        print(
            f"  DOM verify: katex_done={done}, katex_nodes={katex_nodes}, "
            f"katex_errors={err_cnt}, leftover_tokens={leftover_tok}"
        )
        if not done or err_cnt != 0 or leftover_tok != 0:
            m_log = re.search(r'<script id="katex-error-log"[^>]*>([\s\S]*?)</script>', dom)
            if m_log:
                print("  KATEX ERRORS:", m_log.group(1)[:1500], file=sys.stderr)
            print("  [FAIL] DOM KaTeX gate failed.", file=sys.stderr)
            return False

    pdf_cmd = [
        browser,
        "--headless=new",
        "--disable-gpu",
        "--no-sandbox",
        "--run-all-compositor-stages-before-draw",
        "--virtual-time-budget=12000",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path}",
        file_uri,
    ]
    res2 = subprocess.run(pdf_cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if res2.returncode != 0 or not pdf_path.exists():
        print(f"  [ERROR] PDF export failed (rc={res2.returncode}): {res2.stderr[:500]}", file=sys.stderr)
        return False

    size_mb = pdf_path.stat().st_size / (1024 * 1024)
    print(f"  Exported -> {pdf_path} ({size_mb:.2f} MB)")
    return True


def collect_targets(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for raw in paths:
        p = Path(raw)
        if p.is_file() and p.suffix.lower() == ".md":
            found.append(p)
        elif p.is_dir():
            for md in sorted(p.glob("*.md")):
                if md.name.startswith("00-") or md.name.lower() == "readme.md":
                    continue
                found.append(md)
        else:
            print(f"[WARN] Skipping invalid path: {raw}", file=sys.stderr)
    return found


def main() -> None:
    parser = argparse.ArgumentParser(description="Export technical study Markdown docs to crisp A4 PDFs.")
    parser.add_argument("targets", nargs="+", help="Markdown file(s) or module directory containing chapter .md files.")
    parser.add_argument("--out-dir", help="Optional output directory (defaults to alongside each .md file).")
    parser.add_argument("--katex-dir", help="Optional local directory containing katex.min.css & katex.min.js.")
    parser.add_argument("--browser", help="Optional explicit path to Chrome / Edge / Chromium executable.")
    parser.add_argument("--no-verify", action="store_true", help="Skip DOM KaTeX verification pass.")
    args = parser.parse_args()

    browser = detect_browser(args.browser)
    targets = collect_targets(args.targets)
    if not targets:
        print("[ERROR] No Markdown files found to export.", file=sys.stderr)
        sys.exit(1)

    out_dir = Path(args.out_dir) if args.out_dir else None
    katex_dir = Path(args.katex_dir) if args.katex_dir else None

    all_ok = True
    with tempfile.TemporaryDirectory(prefix="study_pdf_") as td:
        tmp_dir = Path(td)
        for md_path in targets:
            if not export_one(md_path, browser, out_dir, katex_dir, not args.no_verify, tmp_dir):
                all_ok = False

    sys.exit(0 if all_ok else 1)


if __name__ == "__main__":
    main()
