"""Tests for Paper Explorer PDF selection and download helpers."""

import os
import tempfile
import unittest

import requests

from mainGUI import (
    download_pdf_to_folder,
    find_pdf_url_for_paper,
    paper_selection_key,
    safe_pdf_filename,
)


class FakeResponse:
    def __init__(self, status_code=200, payload=None, chunks=None, headers=None):
        self.status_code = status_code
        self._payload = payload
        self._chunks = chunks or []
        self.headers = headers or {"Content-Type": "application/pdf"}

    def json(self):
        return self._payload

    def iter_content(self, chunk_size=8192):
        return iter(self._chunks)

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()


class RoutingSession:
    def __init__(self, routes):
        self.routes = routes
        self.calls = []

    def get(self, url, params=None, timeout=None, headers=None, stream=False, allow_redirects=False):
        self.calls.append(url)
        for fragment, response in self.routes.items():
            if fragment in url:
                if isinstance(response, Exception):
                    raise response
                return response
        return FakeResponse(status_code=404)


class SelectionKeyTests(unittest.TestCase):
    def test_doi_key_is_stable(self):
        first = paper_selection_key({"doi": "https://doi.org/10.1000/ABC"})
        second = paper_selection_key({"doi": "10.1000/abc"})
        self.assertEqual(first, second)
        self.assertTrue(first.startswith("doi:"))

    def test_openalex_and_metadata_fallbacks(self):
        key = paper_selection_key({"id": "https://openalex.org/W123"})
        self.assertEqual(key, "oa:W123")
        key = paper_selection_key({"title": "A Study", "publication_year": 2024})
        self.assertEqual(key, "meta:a study|2024")


class FilenameTests(unittest.TestCase):
    def test_filename_is_safe(self):
        name = safe_pdf_filename({"title": "A/B: C? 2024!", "publication_year": 2024})
        self.assertTrue(name.endswith(".pdf"))
        self.assertNotIn("/", name)
        self.assertNotIn(":", name)
        self.assertIn("2024", name)

    def test_empty_title_uses_placeholder(self):
        self.assertEqual(safe_pdf_filename({"title": "", "publication_year": None}), "paper.pdf")


class PdfResolutionTests(unittest.TestCase):
    def test_resolves_via_doi_then_falls_back_to_openalex(self):
        payload = {"best_oa_location": {"pdf_url": "https://example.org/file.pdf"}}
        session = RoutingSession(
            {
                "unpaywall.org": FakeResponse(status_code=404),
                "api.openalex.org/works/https://doi.org": FakeResponse(payload=payload),
            }
        )
        paper = {"doi": "10.1000/test", "id": "https://openalex.org/W1"}
        self.assertEqual(find_pdf_url_for_paper(paper, session), "https://example.org/file.pdf")
        self.assertTrue(any("api.openalex.org" in url for url in session.calls))

    def test_resolves_via_openalex_id_without_doi(self):
        payload = {"locations": [{"pdf_url": "https://example.org/by-id.pdf"}]}
        session = RoutingSession({"api.openalex.org/works/W9": FakeResponse(payload=payload)})
        paper = {"id": "https://openalex.org/W9"}
        self.assertEqual(find_pdf_url_for_paper(paper, session), "https://example.org/by-id.pdf")


class DownloadTests(unittest.TestCase):
    def test_downloads_pdf_and_handles_name_collisions(self):
        with tempfile.TemporaryDirectory() as folder:
            session = RoutingSession(
                {
                    "example.org": FakeResponse(
                        chunks=[b"%PDF-1.4\n", b"body"],
                        headers={"Content-Type": "application/pdf"},
                    )
                }
            )
            first, error = download_pdf_to_folder(
                "https://example.org/file.pdf", folder, "dir/paper.pdf", session
            )
            self.assertIsNone(error)
            self.assertTrue(first.endswith("paper.pdf"))
            with open(first, "rb") as handle:
                self.assertTrue(handle.read().startswith(b"%PDF"))

            second, error = download_pdf_to_folder(
                "https://example.org/file.pdf", folder, "paper.pdf", session
            )
            self.assertIsNone(error)
            self.assertTrue(second.endswith("paper_2.pdf"))

    def test_rejects_non_pdf_and_network_errors(self):
        with tempfile.TemporaryDirectory() as folder:
            session = RoutingSession(
                {"example.org": FakeResponse(chunks=[b"<html>not a pdf</html>"])}
            )
            path, error = download_pdf_to_folder(
                "https://example.org/file.pdf", folder, "bad.pdf", session
            )
            self.assertIsNone(path)
            self.assertIn("not a PDF", error)
            self.assertEqual(os.listdir(folder), [])

            failing = RoutingSession({"example.org": requests.exceptions.Timeout()})
            path, error = download_pdf_to_folder(
                "https://example.org/file.pdf", folder, "timeout.pdf", failing
            )
            self.assertIsNone(path)
            self.assertIn("Network error", error)


if __name__ == "__main__":
    unittest.main()
