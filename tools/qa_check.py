#!/usr/bin/env python3
"""
qa_check.py — Automated Quality Gate for Study-Docs Markdown & Embedded Code

Performs 5 domain-agnostic checks on one or more Markdown study documents:
  1. Local Link & Image Integrity : Verifies every relative Markdown link and image exists on disk.
  2. Table Backtick-Math Lint     : Detects math-like subscripted tokens wrapped in backticks inside
                                    tables (e.g., `W_Q`, `d_k`, `S_q`) that break LaTeX rendering.
  3. Table Unescaped Pipe in Math : Flags raw `|` inside `$...$` inside Markdown tables (breaks columns).
  4. Tall Mermaid Diagram Warning : Warns when a vertical `flowchart TD` / `graph TD` exceeds max nodes.
  5. Embedded Code Execution      : Runs every ```python block containing `if __name__` (when --run-code
                                    is passed) to verify tensor shapes and numerical examples.

Usage:
  python tools/qa_check.py top-courses/study-docs/M01-架构与分词基础 --run-code
  python tools/qa_check.py top-courses/study-docs --output qa_report.json
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any

# Patterns that look like math symbols with subscripts mistakenly wrapped in backticks inside tables.
# Excludes common code tokens (snake_case words with 2+ lowercase letters on both sides like `batch_size`,
# `vocab_size`, `top_k`, `num_heads`, `d_model`? Wait: `d_model` IS often math, while `batch_size` is code.)
SUSPICIOUS_MATH_CODE_RE = re.compile(
    r"`("
    r"[A-Za-z]_[A-Za-z0-9]{1,3}"          # e.g. `W_Q`, `W_O`, `d_k`, `S_q`, `h_Q`, `c_j`
    r"|[A-Za-z]\^[A-Za-z0-9{}]+"         # e.g. `W^Q`, `R^d`
    r"|\([A-Z],\s*[A-Z][A-Za-z0-9_,\s]*\)"  # e.g. `(B, S, D)`
    r")`"
)

# Common legitimate code identifiers matching the short subscript shape
CODE_WHITELIST = {
    "x_t", "h_t", "b_i",  # actually better as math in tables, keep whitelist strictly for real APIs
    "np_int", "a_b", "i_o", "l_1", "l_2",
}

FENCED_BLOCK_RE = re.compile(r"^[ \t]*```([A-Za-z0-9_-]*)[ \t]*\r?\n(.*?)^[ \t]*```[ \t]*$", re.M | re.S)
LINK_RE = re.compile(r"(!?)\[([^\]]*)\]\(([^)]+)\)")


def strip_fenced_blocks(text: str) -> str:
    """Replace fenced code blocks with equal number of blank lines to preserve line numbers."""
    def _blank(m: re.Match) -> str:
        return "\n" * m.group(0).count("\n")

    return FENCED_BLOCK_RE.sub(_blank, text)


def check_links(md_path: Path, text_no_code: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for line_no, line in enumerate(text_no_code.splitlines(), 1):
        # Strip inline code so literal markdown examples inside backticks aren't checked
        clean = re.sub(r"`[^`\n]+`", "", line)
        for is_img, label, target in LINK_RE.findall(clean):
            raw_target = target.strip().split()[0].strip("<>")
            if not raw_target or raw_target.startswith(("#", "http://", "https://", "mailto:", "file://", "conversation://", "data:")):
                continue
            path_part = raw_target.split("#", 1)[0]
            if not path_part:
                continue
            decoded = urllib.parse.unquote(path_part)
            resolved = (md_path.parent / decoded).resolve()
            if not resolved.exists():
                kind = "missing_image" if is_img == "!" else "broken_link"
                issues.append(
                    {
                        "severity": "error",
                        "check": kind,
                        "line": line_no,
                        "detail": f"Target not found: {raw_target} (resolved: {resolved})",
                    }
                )
    return issues


def check_tables(text_no_code: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for line_no, line in enumerate(text_no_code.splitlines(), 1):
        stripped = line.strip()
        if not (stripped.startswith("|") and stripped.endswith("|")):
            continue
        # Skip markdown table alignment separator lines
        if re.match(r"^\|[\s:\-|]+\|$", stripped):
            continue

        # 1. Check for math-like symbols wrapped in backticks inside table cells
        for m in SUSPICIOUS_MATH_CODE_RE.finditer(stripped):
            token = m.group(1)
            if token.lower() in CODE_WHITELIST:
                continue
            issues.append(
                {
                    "severity": "warn",
                    "check": "table_backtick_math",
                    "line": line_no,
                    "detail": f"Backtick-wrapped math-like token `{token}` in table; consider `${token}$`.",
                }
            )

        # 2. Check for unescaped raw `|` inside inline math `$...$` on a table row
        for math_m in re.finditer(r"(?<!\\)\$(?!\$)([^$\n]+?)(?<!\\)\$", stripped):
            expr = math_m.group(1)
            if re.search(r"(?<!\\)\|", expr):
                issues.append(
                    {
                        "severity": "error",
                        "check": "table_raw_pipe_in_math",
                        "line": line_no,
                        "detail": f"Raw '|' inside inline math `${expr}$` in table row (use \\lvert/\\rvert or \\mid).",
                    }
                )
    return issues


def check_mermaid(raw_text: str, max_td_nodes: int = 10) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for m in FENCED_BLOCK_RE.finditer(raw_text):
        lang = (m.group(1) or "").strip().lower()
        body = m.group(2)
        if lang != "mermaid":
            continue
        first_line = next((ln.strip() for ln in body.splitlines() if ln.strip()), "")
        if re.match(r"^(flowchart|graph)\s+TD\b", first_line):
            edge_lines = [ln for ln in body.splitlines() if "-->" in ln or "---" in ln or "-.->" in ln]
            if len(edge_lines) > max_td_nodes:
                line_no = raw_text[: m.start()].count("\n") + 1
                issues.append(
                    {
                        "severity": "warn",
                        "check": "tall_mermaid_td",
                        "line": line_no,
                        "detail": (
                            f"Vertical Mermaid diagram has {len(edge_lines)} edges (> {max_td_nodes}); "
                            "consider rendering a crisp horizontal figure with tools/diagram_kit.py."
                        ),
                    }
                )
    return issues


def run_embedded_python(
    md_path: Path, raw_text: str, timeout: int = 60, python_exe: str = sys.executable
) -> tuple[int, list[dict[str, Any]]]:
    executed = 0
    issues: list[dict[str, Any]] = []
    for idx, m in enumerate(FENCED_BLOCK_RE.finditer(raw_text), 1):
        lang = (m.group(1) or "").strip().lower()
        code = m.group(2)
        if lang not in ("python", "py"):
            continue
        if "if __name__" not in code:
            continue
        executed += 1
        line_no = raw_text[: m.start()].count("\n") + 1
        try:
            res = subprocess.run(
                [python_exe, "-c", code],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            if res.returncode != 0:
                err_tail = (res.stderr or res.stdout).strip()[-600:]
                issues.append(
                    {
                        "severity": "error",
                        "check": "python_code_failed",
                        "line": line_no,
                        "detail": f"Code block #{idx} exited with rc={res.returncode}: {err_tail}",
                    }
                )
        except subprocess.TimeoutExpired:
            issues.append(
                {
                    "severity": "error",
                    "check": "python_code_timeout",
                    "line": line_no,
                    "detail": f"Code block #{idx} timed out after {timeout}s.",
                }
            )
    return executed, issues


def collect_markdown_files(targets: list[str]) -> list[Path]:
    files: list[Path] = []
    for t in targets:
        p = Path(t)
        if p.is_file() and p.suffix.lower() == ".md":
            files.append(p)
        elif p.is_dir():
            for md in sorted(p.rglob("*.md")):
                rel_parts = md.relative_to(p).parts
                if any(part.startswith(".") or part in ("node_modules", "code-repos") for part in rel_parts):
                    continue
                files.append(md)
        else:
            print(f"[WARN] Skipping unrecognized target: {t}", file=sys.stderr)
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Automated quality gate for study-docs Markdown files.")
    parser.add_argument("targets", nargs="+", help="Markdown file(s) or directory(ies) to inspect.")
    parser.add_argument("--run-code", action="store_true", help="Execute embedded Python blocks with __main__.")
    parser.add_argument("--python", default=sys.executable, help="Python executable for --run-code (e.g. conda/venv python).")
    parser.add_argument("--timeout", type=int, default=60, help="Per-block execution timeout (seconds).")
    parser.add_argument("--strict-warn", action="store_true", help="Treat warnings as exit-code errors.")
    parser.add_argument("--output", help="Optional path to write full JSON QA report.")
    args = parser.parse_args()

    md_files = collect_markdown_files(args.targets)
    if not md_files:
        print("[ERROR] No Markdown files found.", file=sys.stderr)
        sys.exit(1)

    report: dict[str, Any] = {
        "files_checked": len(md_files),
        "total_errors": 0,
        "total_warnings": 0,
        "code_blocks_executed": 0,
        "results": [],
    }

    for md_path in md_files:
        raw_text = md_path.read_text(encoding="utf-8")
        no_code = strip_fenced_blocks(raw_text)

        file_issues: list[dict[str, Any]] = []
        file_issues.extend(check_links(md_path, no_code))
        file_issues.extend(check_tables(no_code))
        file_issues.extend(check_mermaid(raw_text))

        executed = 0
        if args.run_code:
            executed, code_issues = run_embedded_python(md_path, raw_text, timeout=args.timeout, python_exe=args.python)
            file_issues.extend(code_issues)
            report["code_blocks_executed"] += executed

        errs = sum(1 for i in file_issues if i["severity"] == "error")
        warns = sum(1 for i in file_issues if i["severity"] == "warn")
        report["total_errors"] += errs
        report["total_warnings"] += warns
        report["results"].append(
            {
                "file": str(md_path),
                "errors": errs,
                "warnings": warns,
                "code_blocks_executed": executed,
                "issues": file_issues,
            }
        )

        status = "PASS" if errs == 0 else "FAIL"
        code_note = f", code_blocks={executed}" if args.run_code else ""
        print(f"[{status}] {md_path.name} (errors={errs}, warnings={warns}{code_note})")
        for item in file_issues:
            print(f"       L{item['line']} [{item['severity'].upper()}:{item['check']}] {item['detail']}")

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"JSON QA report written -> {out_p}")

    print(
        f"\nQA Summary: {report['files_checked']} files | "
        f"errors={report['total_errors']} | warnings={report['total_warnings']} | "
        f"code_blocks_run={report['code_blocks_executed']}"
    )

    failed = report["total_errors"] > 0 or (args.strict_warn and report["total_warnings"] > 0)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
