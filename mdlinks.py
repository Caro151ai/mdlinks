#!/usr/bin/env python3
"""mdlinks — Markdown link checker CLI."""

import argparse
import concurrent.futures
import re
import sys
import urllib.request
import urllib.error
from dataclasses import dataclass
from pathlib import Path
from typing import Union

LINK_RE = re.compile(r'\[([^\]]*)\]\(([^)]+)\)')

_RED   = "\033[31m"
_GREEN = "\033[32m"
_BOLD  = "\033[1m"
_RESET = "\033[0m"

TIMEOUT = 10
MAX_WORKERS = 20
_color = True


def _c(code: str, text: str) -> str:
    return f"{code}{text}{_RESET}" if _color else str(text)


@dataclass
class Link:
    file: Path
    line: int
    text: str
    url: str


@dataclass
class Result:
    link: Link
    ok: bool
    status: Union[int, str]


def find_links(path: Path) -> list[Link]:
    links = []
    try:
        with path.open(encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, 1):
                for text, url in LINK_RE.findall(line):
                    if url.startswith(("http://", "https://")):
                        links.append(Link(path, lineno, text, url))
    except OSError:
        pass
    return links


def _fetch(url: str) -> tuple[bool, Union[int, str]]:
    req = urllib.request.Request(url, method="HEAD",
                                 headers={"User-Agent": "mdlinks/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            return True, resp.status
    except urllib.error.HTTPError as e:
        # Some servers reject HEAD with 405/403 — retry with GET
        if e.code in (405, 403):
            try:
                get_req = urllib.request.Request(
                    url,
                    headers={"User-Agent": "mdlinks/1.0", "Range": "bytes=0-0"},
                )
                with urllib.request.urlopen(get_req, timeout=TIMEOUT) as resp:
                    resp.read(1)
                    return True, resp.status
            except urllib.error.HTTPError as e2:
                return e2.code < 400, e2.code
            except Exception as e2:
                return False, str(e2)[:60]
        return e.code < 400, e.code
    except Exception as e:
        return False, str(e)[:60]


def collect_files(paths: list[str]) -> list[Path]:
    files: list[Path] = []
    seen: set[Path] = set()
    for p in paths:
        path = Path(p)
        candidates = path.rglob("*.md") if path.is_dir() else ([path] if path.suffix == ".md" else [])
        for c in candidates:
            if c not in seen:
                seen.add(c)
                files.append(c)
    return sorted(files)


def main() -> int:
    global _color

    parser = argparse.ArgumentParser(
        description="Check links in Markdown files.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("paths", nargs="*", default=["."],
                        help="Files or directories to scan (default: .)")
    parser.add_argument("--no-color", action="store_true")
    parser.add_argument("--quiet", "-q", action="store_true",
                        help="Only show broken links")
    args = parser.parse_args()

    if args.no_color or not sys.stdout.isatty():
        _color = False

    files = collect_files(args.paths)
    if not files:
        print("No Markdown files found.", file=sys.stderr)
        return 0

    all_links: list[Link] = []
    for f in files:
        all_links.extend(find_links(f))

    if not all_links:
        print("No external links found.")
        return 0

    print(_c(_BOLD, f"Checking {len(all_links)} link(s) across {len(files)} file(s)...") + "\n")

    # Deduplicate URLs so each unique URL is fetched only once
    url_to_links: dict[str, list[Link]] = {}
    for lk in all_links:
        url_to_links.setdefault(lk.url, []).append(lk)

    url_status: dict[str, tuple[bool, Union[int, str]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futures = {ex.submit(_fetch, url): url for url in url_to_links}
        for fut in concurrent.futures.as_completed(futures):
            url = futures[fut]
            url_status[url] = fut.result()

    results = [Result(lk, *url_status[lk.url]) for lk in all_links]
    results.sort(key=lambda r: (str(r.link.file), r.link.line))

    broken = [r for r in results if not r.ok]

    for r in results:
        if args.quiet and r.ok:
            continue
        icon   = _c(_GREEN, "✓") if r.ok else _c(_RED, "✗")
        status = _c(_GREEN if r.ok else _RED, str(r.status))
        print(f"  {icon} [{status}] {r.link.file}:{r.link.line}  {r.link.url}")

    print()
    if broken:
        print(_c(_RED, _c(_BOLD, f"{len(broken)} broken link(s) found.")))
    else:
        print(_c(_GREEN, _c(_BOLD, "All links OK.")))

    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
