#!/usr/bin/env python3
"""
archive_courses.py — Top-University Open Course Archiver (Zero External Dependencies)

Reads a declarative JSON config (e.g. top-courses/sources.json) to:
  1. fetch    : Download raw course webpages into a local cache (polite rate limiting + retry).
  2. parse    : Convert raw HTML pages into structured Markdown syllabi preserving links & tables.
  3. download : Download lecture PDFs / .py scripts / assignment handouts + clone official code repos,
                recording every item's URL, byte size, and status in manifest.json.
  4. retry    : Re-attempt only failed or 0-byte downloads recorded in manifest.json.
  5. all      : Run fetch -> parse -> download sequentially.

Usage examples:
  python tools/archive_courses.py init-config --config top-courses/sources.json
  python tools/archive_courses.py all --config top-courses/sources.json --base-dir top-courses
  python tools/archive_courses.py retry --base-dir top-courses
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

USER_AGENT = "Mozilla/5.0 (compatible; GradStudyWorkbench/1.0; Educational Archiver)"


# ---------------------------------------------------------------------------
# Per-host polite rate limiter (thread-safe, uses time.monotonic)
# ---------------------------------------------------------------------------
class HostRateLimiter:
    def __init__(self, min_interval_sec: float = 0.5):
        self.min_interval = max(0.0, min_interval_sec)
        self._lock = threading.Lock()
        self._last_hit: dict[str, float] = {}

    def wait(self, url: str) -> None:
        if self.min_interval <= 0:
            return
        host = urllib.parse.urlparse(url).netloc.lower()
        with self._lock:
            now = time.monotonic()
            prev = self._last_hit.get(host, 0.0)
            wait_sec = self.min_interval - (now - prev)
            if wait_sec > 0:
                time.sleep(wait_sec)
            self._last_hit[host] = time.monotonic()


def http_fetch_bytes(
    url: str,
    limiter: HostRateLimiter,
    timeout: int = 45,
    max_retries: int = 3,
) -> tuple[bytes, str]:
    """Fetch URL bytes with polite rate limiting and exponential backoff on transient failures."""
    last_err: Exception | None = None
    for attempt in range(1, max_retries + 1):
        limiter.wait(url)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                data = resp.read()
                final_url = resp.geturl()
                return data, final_url
        except urllib.error.HTTPError as e:
            body_snippet = ""
            try:
                body_snippet = e.read(300).decode("utf-8", errors="replace").strip()
            except Exception:
                pass
            if e.code == 429 or 500 <= e.code < 600:
                backoff = min(20.0, (2 ** attempt) * 1.0)
                print(
                    f"  [RETRY {attempt}/{max_retries}] HTTP {e.code} for {url}; sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
                last_err = RuntimeError(f"HTTP {e.code} {e.reason}: {body_snippet}")
                continue
            raise RuntimeError(f"HTTP {e.code} {e.reason} ({url}): {body_snippet}") from e
        except Exception as e:
            last_err = e
            if attempt < max_retries:
                backoff = min(15.0, (2 ** attempt) * 1.0)
                print(
                    f"  [RETRY {attempt}/{max_retries}] {type(e).__name__}: {e} ({url}); sleeping {backoff:.1f}s",
                    file=sys.stderr,
                )
                time.sleep(backoff)
    raise RuntimeError(f"Failed after {max_retries} attempts ({url}): {last_err}")


# ---------------------------------------------------------------------------
# Structured HTML -> Markdown parser preserving schedule tables & links
# ---------------------------------------------------------------------------
class StructuredMDParser(HTMLParser):
    def __init__(self, base_url: str):
        super().__init__()
        self.base_url = base_url
        self.out: list[str] = []
        self._skip = False
        self._href: str | None = None
        self._link_text: list[str] = []
        self._in_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in ("script", "style", "svg", "noscript"):
            self._skip = True
            return
        if self._skip:
            return
        d = dict(attrs)
        if tag in ("h1", "h2", "h3", "h4"):
            lvl = int(tag[1])
            self.out.append(f"\n{'#' * lvl} ")
        elif tag == "tr":
            self.out.append("\n| ")
        elif tag == "li":
            self.out.append("\n- ")
        elif tag == "p":
            self.out.append("\n\n")
        elif tag in ("td", "th"):
            self._in_cell = True
        elif tag == "br":
            self.out.append(" / " if self._in_cell else "\n")
        elif tag == "a" and d.get("href"):
            href = (d["href"] or "").strip()
            if href and not href.startswith(("javascript:", "#")):
                self._href = urllib.parse.urljoin(self.base_url, href)
                self._link_text = []

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style", "svg", "noscript"):
            self._skip = False
            return
        if self._skip:
            return
        if tag == "a" and self._href:
            txt = " ".join("".join(self._link_text).split()) or "link"
            self.out.append(f" [{txt}]({self._href}) ")
            self._href = None
            self._link_text = []
        elif tag in ("td", "th"):
            self.out.append(" | ")
            self._in_cell = False

    def handle_data(self, data: str) -> None:
        if self._skip:
            return
        s = " ".join(data.split())
        if not s:
            return
        if self._href is not None:
            self._link_text.append(s)
        else:
            self.out.append(s + " ")

    def get_markdown(self) -> str:
        text = "".join(self.out)
        lines: list[str] = []
        for line in text.splitlines():
            cleaned = re.sub(r"\s+", " ", line).strip()
            if cleaned and cleaned != "|":
                lines.append(cleaned)
        return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Commands
# ---------------------------------------------------------------------------
EXAMPLE_CONFIG: dict[str, Any] = {
    "domain": "Your Domain Name (e.g. Distributed Systems / LLM / Robotics)",
    "courses": [
        {
            "id": "mit_example_101",
            "syllabus_file": "mit_example_101_syllabus.md",
            "url": "https://example.edu/course/",
            "notes": "Replace with a real open university course homepage URL",
        }
    ],
    "materials": [
        {
            "file": "mit-example/Lec01_Intro.pdf",
            "url": "https://example.edu/course/slides/lec01.pdf",
        }
    ],
    "code_repos": [
        {
            "repo": "mit-example-labs",
            "url": "https://github.com/example-org/example-labs.git",
        }
    ],
}


def load_config(config_path: Path) -> dict[str, Any]:
    if not config_path.exists():
        print(f"[ERROR] Config file not found: {config_path}", file=sys.stderr)
        sys.exit(1)
    return json.loads(config_path.read_text(encoding="utf-8"))


def cmd_init_config(args: argparse.Namespace) -> None:
    out_path = Path(args.config)
    if out_path.exists() and not args.force:
        print(f"[ERROR] {out_path} already exists (pass --force to overwrite).", file=sys.stderr)
        sys.exit(1)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(EXAMPLE_CONFIG, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"Created starter config -> {out_path}")


def cmd_fetch(args: argparse.Namespace) -> None:
    cfg = load_config(Path(args.config))
    base_dir = Path(args.base_dir)
    raw_dir = base_dir / ".cache" / "raw_pages"
    raw_dir.mkdir(parents=True, exist_ok=True)
    limiter = HostRateLimiter(args.delay)

    courses = cfg.get("courses", [])
    if not courses:
        print("No courses listed in config.")
        return

    ok_cnt = 0
    for item in courses:
        cid = item["id"]
        url = item["url"]
        ext = "json" if "api.github.com" in url else "html"
        dst = raw_dir / f"{cid}.{ext}"
        if dst.exists() and dst.stat().st_size > 0 and not args.force:
            print(f"  [SKIP] {cid} (cached at {dst.name})")
            ok_cnt += 1
            continue
        try:
            raw_bytes, final_url = http_fetch_bytes(url, limiter, timeout=args.timeout, max_retries=args.retries)
            dst.write_bytes(raw_bytes)
            print(f"  [OK]   {cid:30s} -> {len(raw_bytes):7d} bytes ({final_url})")
            ok_cnt += 1
        except Exception as e:
            print(f"  [ERR]  {cid:30s} -> {e}", file=sys.stderr)
    print(f"Fetch complete: {ok_cnt}/{len(courses)} pages cached in {raw_dir}")


def cmd_parse(args: argparse.Namespace) -> None:
    cfg = load_config(Path(args.config))
    base_dir = Path(args.base_dir)
    raw_dir = base_dir / ".cache" / "raw_pages"
    syllabi_dir = base_dir / "syllabi"
    syllabi_dir.mkdir(parents=True, exist_ok=True)

    parsed_cnt = 0
    for item in cfg.get("courses", []):
        cid = item["id"]
        url = item["url"]
        html_path = raw_dir / f"{cid}.html"
        if not html_path.exists():
            print(f"  [WARN] Missing cached HTML for {cid}; run 'fetch' first.")
            continue
        html_text = html_path.read_text(encoding="utf-8", errors="ignore")
        parser = StructuredMDParser(url)
        parser.feed(html_text)
        md_name = item.get("syllabus_file") or f"{cid}.md"
        out_path = syllabi_dir / md_name
        header = f"# Extracted Course Source: {cid}\n- Official URL: {url}\n\n"
        out_path.write_text(header + parser.get_markdown(), encoding="utf-8")
        print(f"  [OK]   {out_path.name} ({out_path.stat().st_size} bytes)")
        parsed_cnt += 1
    print(f"Parse complete: {parsed_cnt} syllabi saved to {syllabi_dir}")


def _download_one(
    rel_file: str,
    url: str,
    mat_dir: Path,
    limiter: HostRateLimiter,
    timeout: int,
    retries: int,
    force: bool,
) -> dict[str, Any]:
    dst = mat_dir / rel_file
    dst.parent.mkdir(parents=True, exist_ok=True)
    if dst.exists() and dst.stat().st_size > 0 and not force:
        return {"file": rel_file, "url": url, "status": "ok", "bytes": dst.stat().st_size}
    try:
        data, _ = http_fetch_bytes(url, limiter, timeout=timeout, max_retries=retries)
        dst.write_bytes(data)
        return {"file": rel_file, "url": url, "status": "ok", "bytes": len(data)}
    except Exception as e:
        return {"file": rel_file, "url": url, "status": f"error: {e}", "bytes": 0}


def _clone_repo(repo_name: str, url: str, repos_dir: Path) -> dict[str, Any]:
    dst = repos_dir / repo_name
    if (dst / ".git").exists():
        return {"repo": repo_name, "url": url, "status": "ok"}
    dst.parent.mkdir(parents=True, exist_ok=True)
    res = subprocess.run(
        ["git", "clone", "--depth", "1", url, str(dst)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if res.returncode == 0:
        return {"repo": repo_name, "url": url, "status": "ok"}
    err_msg = (res.stderr or res.stdout).strip().splitlines()[-1:] or ["git clone failed"]
    return {"repo": repo_name, "url": url, "status": f"error: {err_msg[0]}"}


def _write_manifest(
    base_dir: Path,
    material_results: list[dict[str, Any]],
    repo_results: list[dict[str, Any]],
) -> Path:
    syllabi_dir = base_dir / "syllabi"
    syllabi_cnt = len(list(syllabi_dir.glob("*.md"))) if syllabi_dir.exists() else 0
    ok_items = [m for m in material_results if m.get("status") == "ok"]
    total_bytes = sum(int(m.get("bytes", 0)) for m in ok_items)
    manifest = {
        "summary": {
            "syllabi_archived": syllabi_cnt,
            "materials_downloaded": len(ok_items),
            "materials_total_attempted": len(material_results),
            "materials_size_mb": round(total_bytes / (1024 * 1024), 2),
            "code_repos": repo_results,
        },
        "materials": material_results,
    }
    manifest_path = base_dir / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest_path


def cmd_download(args: argparse.Namespace) -> None:
    cfg = load_config(Path(args.config))
    base_dir = Path(args.base_dir)
    mat_dir = base_dir / "materials"
    repos_dir = base_dir / "code-repos"
    mat_dir.mkdir(parents=True, exist_ok=True)
    repos_dir.mkdir(parents=True, exist_ok=True)

    limiter = HostRateLimiter(args.delay)
    materials = cfg.get("materials", [])
    results_map: dict[str, dict[str, Any]] = {}

    if materials:
        print(f"Downloading {len(materials)} primary materials (workers={args.workers})...")
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = {
                pool.submit(
                    _download_one,
                    item["file"],
                    item["url"],
                    mat_dir,
                    limiter,
                    args.timeout,
                    args.retries,
                    args.force,
                ): item["file"]
                for item in materials
            }
            for fut in as_completed(futs):
                res = fut.result()
                results_map[res["file"]] = res
                tag = "OK " if res["status"] == "ok" else "ERR"
                size_kb = res["bytes"] / 1024
                print(f"  [{tag}] {res['file']} ({size_kb:.1f} KB) {'' if tag == 'OK ' else res['status']}")

    ordered_results = [results_map[item["file"]] for item in materials if item["file"] in results_map]

    repo_results: list[dict[str, Any]] = []
    for r in cfg.get("code_repos", []):
        print(f"Checking code repo: {r['repo']} ...")
        rr = _clone_repo(r["repo"], r["url"], repos_dir)
        repo_results.append(rr)
        print(f"  [{rr['status'].upper() if rr['status'] == 'ok' else 'ERR'}] {r['repo']}")

    mpath = _write_manifest(base_dir, ordered_results, repo_results)
    ok_cnt = sum(1 for m in ordered_results if m["status"] == "ok")
    print(f"Archive summary: {ok_cnt}/{len(ordered_results)} materials OK. Manifest -> {mpath}")


def cmd_retry(args: argparse.Namespace) -> None:
    base_dir = Path(args.base_dir)
    manifest_path = base_dir / "manifest.json"
    if not manifest_path.exists():
        print(f"[ERROR] manifest.json not found at {manifest_path}", file=sys.stderr)
        sys.exit(1)
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    materials: list[dict[str, Any]] = manifest.get("materials", [])
    mat_dir = base_dir / "materials"
    limiter = HostRateLimiter(args.delay)

    failed = [m for m in materials if m.get("status") != "ok" or int(m.get("bytes", 0)) == 0]
    if not failed:
        print("All items in manifest.json are already OK. Nothing to retry.")
        return

    print(f"Retrying {len(failed)} failed items from {manifest_path}...")
    updated = 0
    for m in failed:
        res = _download_one(
            m["file"], m["url"], mat_dir, limiter, timeout=args.timeout, retries=args.retries, force=True
        )
        m.update(res)
        if res["status"] == "ok":
            updated += 1
            print(f"  [RECOVERED] {res['file']} ({res['bytes'] / 1024:.1f} KB)")
        else:
            print(f"  [STILL ERR] {res['file']} -> {res['status']}", file=sys.stderr)

    repo_results = manifest.get("summary", {}).get("code_repos", [])
    _write_manifest(base_dir, materials, repo_results)
    print(f"Retry complete: recovered {updated}/{len(failed)} items. Updated {manifest_path}")


def cmd_all(args: argparse.Namespace) -> None:
    cmd_fetch(args)
    cmd_parse(args)
    cmd_download(args)


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Archive open top-university course syllabi, primary PDFs/scripts, and code repos."
    )
    sub = p.add_subparsers(dest="command", required=True)

    p_init = sub.add_parser("init-config", help="Generate a starter sources.json config file.")
    p_init.add_argument("--config", default="top-courses/sources.json", help="Output path for sources.json")
    p_init.add_argument("--force", action="store_true", help="Overwrite if file exists")
    p_init.set_defaults(func=cmd_init_config)

    def add_common(sp: argparse.ArgumentParser, need_config: bool = True) -> None:
        if need_config:
            sp.add_argument("--config", default="top-courses/sources.json", help="Path to sources.json")
        sp.add_argument("--base-dir", default="top-courses", help="Root directory for course archive")
        sp.add_argument("--delay", type=float, default=0.5, help="Min seconds between requests to same host")
        sp.add_argument("--timeout", type=int, default=45, help="Per-request HTTP timeout in seconds")
        sp.add_argument("--retries", type=int, default=3, help="Max retry attempts on transient errors")
        sp.add_argument("--force", action="store_true", help="Re-download existing files")

    p_fetch = sub.add_parser("fetch", help="Fetch raw course homepage HTML files.")
    add_common(p_fetch)
    p_fetch.set_defaults(func=cmd_fetch)

    p_parse = sub.add_parser("parse", help="Convert fetched HTML files to structured Markdown syllabi.")
    add_common(p_parse)
    p_parse.set_defaults(func=cmd_parse)

    p_dl = sub.add_parser("download", help="Download materials, clone repos, and write manifest.json.")
    add_common(p_dl)
    p_dl.add_argument("--workers", type=int, default=4, help="Concurrent download workers")
    p_dl.set_defaults(func=cmd_download)

    p_retry = sub.add_parser("retry", help="Retry failed/0-byte downloads recorded in manifest.json.")
    add_common(p_retry, need_config=False)
    p_retry.set_defaults(func=cmd_retry)

    p_all = sub.add_parser("all", help="Run fetch -> parse -> download end-to-end.")
    add_common(p_all)
    p_all.add_argument("--workers", type=int, default=4, help="Concurrent download workers")
    p_all.set_defaults(func=cmd_all)

    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
