# mdlinks

Markdown link checker — scans `.md` files and reports broken URLs.

## Install

```bash
chmod +x mdlinks.py
```

No dependencies beyond Python 3.10+.

## Usage

```bash
# Check current directory
python3 mdlinks.py

# Check specific file or directory
python3 mdlinks.py docs/ README.md

# Only show broken links
python3 mdlinks.py --quiet

# Disable color (for CI)
python3 mdlinks.py --no-color
```

## Exit codes

- `0` — all links OK
- `1` — one or more broken links found

## Example output

```
Checking 12 link(s) across 3 file(s)...

  ✓ [200] docs/guide.md:14  https://python.org
  ✗ [404] README.md:8       https://example.com/old-page
  ✓ [200] README.md:22      https://github.com

1 broken link(s) found.
```

## Links verified

- [Python](https://python.org)
- [GitHub](https://github.com)
- [This link is intentionally broken](https://httpbin.org/status/404)
