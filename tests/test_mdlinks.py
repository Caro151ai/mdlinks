"""Tests for mdlinks."""

import sys
from pathlib import Path
import unittest
from unittest.mock import patch, MagicMock
import urllib.error

sys.path.insert(0, str(Path(__file__).parent.parent))
from mdlinks import find_links, _fetch, collect_files, Link


FIXTURES = Path(__file__).parent / "fixtures"


class TestFindLinks(unittest.TestCase):
    def setUp(self):
        FIXTURES.mkdir(parents=True, exist_ok=True)

    def _write(self, name: str, content: str) -> Path:
        p = FIXTURES / name
        p.write_text(content)
        return p

    def test_finds_http_links(self):
        f = self._write("basic.md", "See [docs](https://example.com) for more.")
        links = find_links(f)
        self.assertEqual(len(links), 1)
        self.assertEqual(links[0].url, "https://example.com")
        self.assertEqual(links[0].text, "docs")
        self.assertEqual(links[0].line, 1)

    def test_ignores_relative_links(self):
        f = self._write("relative.md", "[local](./README.md) and [anchor](#section)")
        self.assertEqual(find_links(f), [])

    def test_multiple_links_same_line(self):
        f = self._write("multi.md", "[a](https://a.com) and [b](https://b.com)")
        self.assertEqual(len(find_links(f)), 2)

    def test_line_numbers(self):
        f = self._write("lines.md", "line one\n[link](https://x.com)\nline three")
        self.assertEqual(find_links(f)[0].line, 2)


class TestFetch(unittest.TestCase):
    URL = "https://example.com"

    def test_ok_response(self):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        with patch("urllib.request.urlopen", return_value=mock_resp):
            ok, status = _fetch(self.URL)
        self.assertTrue(ok)
        self.assertEqual(status, 200)

    def test_404_is_broken(self):
        with patch("urllib.request.urlopen",
                   side_effect=urllib.error.HTTPError(None, 404, "Not Found", {}, None)):
            ok, status = _fetch(self.URL)
        self.assertFalse(ok)
        self.assertEqual(status, 404)

    def test_connection_error(self):
        with patch("urllib.request.urlopen", side_effect=OSError("connection refused")):
            ok, _ = _fetch(self.URL)
        self.assertFalse(ok)

    def test_405_retries_with_get(self):
        mock_resp = MagicMock()
        mock_resp.status = 200
        mock_resp.__enter__ = lambda s: s
        mock_resp.__exit__ = MagicMock(return_value=False)
        call_count = 0

        def side_effect(req, timeout=None):
            nonlocal call_count
            call_count += 1
            if call_count == 1:
                raise urllib.error.HTTPError(None, 405, "Method Not Allowed", {}, None)
            return mock_resp

        with patch("urllib.request.urlopen", side_effect=side_effect):
            ok, status = _fetch(self.URL)
        self.assertTrue(ok)
        self.assertEqual(call_count, 2)


class TestCollectFiles(unittest.TestCase):
    def setUp(self):
        FIXTURES.mkdir(parents=True, exist_ok=True)
        (FIXTURES / "a.md").write_text("# A")
        (FIXTURES / "b.md").write_text("# B")
        (FIXTURES / "c.txt").write_text("not md")

    def test_collects_md_from_dir(self):
        files = collect_files([str(FIXTURES)])
        names = {f.name for f in files}
        self.assertIn("a.md", names)
        self.assertIn("b.md", names)
        self.assertNotIn("c.txt", names)

    def test_single_file(self):
        files = collect_files([str(FIXTURES / "a.md")])
        self.assertEqual(len(files), 1)
        self.assertEqual(files[0].name, "a.md")

    def test_deduplicates(self):
        p = str(FIXTURES / "a.md")
        self.assertEqual(len(collect_files([p, p])), 1)


if __name__ == "__main__":
    unittest.main()
