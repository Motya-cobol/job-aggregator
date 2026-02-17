#!/usr/bin/env python3
from __future__ import annotations

import json
import unittest
from unittest.mock import patch

from app.infrastructure.connectors import njoyn_xweb
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow
from app.infrastructure.discovery.source_discovery import discover_source_from_url


class FakeResponse:
    def __init__(
        self,
        text: str,
        *,
        url: str,
        status_code: int = 200,
        headers: dict[str, str] | None = None,
    ) -> None:
        self.text = text
        self.url = url
        self.status_code = status_code
        self.headers = headers or {"content-type": "text/html; charset=utf-8"}
        self.content = text.encode("utf-8")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


def _source() -> SourceRow:
    return SourceRow(
        id=99,
        name="CIHI - Njoyn Careers",
        kind="NJOYN_XWEB",
        base_url="https://clients.njoyn.com/cl3/xweb/xweb.asp?CLID=53103&page=joblisting&lang=1",
        config_json='{"max_pages":1,"max_detail_fetch":20}',
        enabled=1,
        scan_interval_minutes=360,
        last_success_at=None,
        last_error=None,
        created_at="2026-02-17T00:00:00+00:00",
        updated_at="2026-02-17T00:00:00+00:00",
    )


class TestNjoynDiscovery(unittest.TestCase):
    def test_discovery_detects_and_normalizes_without_network(self) -> None:
        human_url = (
            "https://clients.njoyn.com/cl3/xweb/xweb.asp"
            "?CLID=53103&page=jobdetails&lang=1&utm_source=test&_ga=abc"
        )
        result = discover_source_from_url(human_url)

        self.assertTrue(result.ok)
        self.assertEqual(result.kind, "NJOYN_XWEB")
        self.assertIn("page=joblisting", result.base_url or "")
        self.assertIn("CLID=53103", result.base_url or "")
        self.assertIn("lang=1", result.base_url or "")
        self.assertNotIn("utm_source", result.base_url or "")
        self.assertNotIn("_ga=", result.base_url or "")

        cfg = json.loads(result.config_json or "{}")
        self.assertEqual(cfg.get("human_url"), human_url)


class TestNjoynConnector(unittest.TestCase):
    def test_parse_list_anchor_links(self) -> None:
        source = _source()
        listing_html = """
        <html><body>
          <table>
            <tr><td><a href="/cl3/xweb/xweb.asp?page=jobdetails&Jobid=123&CLID=53103">Data Engineer</a></td></tr>
          </table>
        </body></html>
        """
        stubs = njoyn_xweb.parse_list(listing_html, source)
        self.assertEqual(len(stubs), 1)
        self.assertIn("page=jobdetails", stubs[0].detail_url.lower())
        self.assertEqual(stubs[0].external_id_hint, "123")

    def test_parse_list_script_fallback_links(self) -> None:
        source = _source()
        listing_html = """
        <html><body>
          <script>
            var detailUrl = "xweb.asp?page=jobdetails&Jobid=777&CLID=53103&lang=1";
          </script>
        </body></html>
        """
        stubs = njoyn_xweb.parse_list(listing_html, source)
        self.assertEqual(len(stubs), 1)
        self.assertIn("jobid=777", stubs[0].detail_url.lower())

    @patch("app.infrastructure.connectors.njoyn_xweb.requests.get")
    def test_fetch_parse_normalize_end_to_end(self, mock_get) -> None:
        source = _source()
        listing_url = source.base_url
        detail_1 = (
            "https://clients.njoyn.com/cl3/xweb/xweb.asp?page=jobdetails"
            "&Jobid=111&CLID=53103&lang=1"
        )
        detail_2 = (
            "https://clients.njoyn.com/cl3/xweb/xweb.asp?page=jobdetails"
            "&Jobid=222&CLID=53103&lang=1"
        )

        listing_html = f"""
        <html><body>
          <script>
            var d1 = "{detail_1}";
            var d2 = "{detail_2}";
          </script>
        </body></html>
        """
        detail_html_1 = """
        <html><body>
          <table>
            <tr><th>Job number</th><td>111</td></tr>
            <tr><th>Job title</th><td>Analyst</td></tr>
            <tr><th>Location</th><td>Toronto, ON</td></tr>
            <tr><th>Date posted</th><td>February 12, 2026</td></tr>
          </table>
          <div id="JobDescription"><p>Analyze health systems data.</p></div>
        </body></html>
        """
        detail_html_2 = """
        <html><body>
          <table>
            <tr><th>Job number</th><td>222</td></tr>
            <tr><th>Job title</th><td>Developer</td></tr>
            <tr><th>Location</th><td>Remote</td></tr>
            <tr><th>Date posted</th><td>TBD</td></tr>
          </table>
          <div class="description"><p>Build services.</p></div>
        </body></html>
        """

        def fake_get(url, *args, **kwargs):  # noqa: ANN001
            if str(url) == listing_url:
                return FakeResponse(listing_html, url=listing_url)
            if "Jobid=111" in str(url):
                return FakeResponse(detail_html_1, url=str(url))
            if "Jobid=222" in str(url):
                return FakeResponse(detail_html_2, url=str(url))
            raise AssertionError(f"Unexpected URL fetched: {url}")

        mock_get.side_effect = fake_get

        raw = njoyn_xweb.fetch(source)
        jobs = njoyn_xweb.parse(raw, source)

        self.assertEqual(len(jobs), 2)
        by_id = {job.external_id: job for job in jobs}
        self.assertIn("111", by_id)
        self.assertIn("222", by_id)

        self.assertEqual(by_id["111"].title, "Analyst")
        self.assertEqual(by_id["111"].posting_date, "2026-02-12")
        self.assertEqual(by_id["111"].organization, source.name)
        self.assertEqual(by_id["111"].canonical_hash_key, "njoyn|53103|111")

        self.assertEqual(by_id["222"].posting_date, "TBD")
        self.assertIn("Build services", by_id["222"].description_text)

    @patch("app.infrastructure.connectors.njoyn_xweb.requests.get")
    def test_fetch_list_raises_on_captcha_page(self, mock_get) -> None:
        source = _source()
        captcha_html = """
        <html>
          <head><title>Radware Captcha Page</title></head>
          <body>
            <p>Please solve this CAPTCHA to request unblock to the website</p>
            <script src="https://hcaptcha.com/1/api.js"></script>
          </body>
        </html>
        """
        mock_get.return_value = FakeResponse(captcha_html, url=source.base_url)

        with self.assertRaises(ValueError) as exc:
            _ = njoyn_xweb.fetch_list(source)

        self.assertIn("CAPTCHA", str(exc.exception))

    @patch("app.infrastructure.connectors.njoyn_xweb.requests.get")
    def test_fetch_list_raises_on_perfdrive_redirect(self, mock_get) -> None:
        source = _source()
        html = "<html><head><title>Validation</title></head><body>blocked</body></html>"
        redirected_url = "https://validate.perfdrive.com/?ssa=test"
        mock_get.return_value = FakeResponse(html, url=redirected_url)

        with self.assertRaises(ValueError) as exc:
            _ = njoyn_xweb.fetch_list(source)

        error = str(exc.exception)
        self.assertIn("Blocked by Radware Bot Manager", error)
        self.assertIn("validate.perfdrive.com", error)

    @patch("app.infrastructure.connectors.njoyn_xweb.requests.get")
    def test_fetch_list_raises_on_unexpected_non_njoyn_redirect(self, mock_get) -> None:
        source = _source()
        html = "<html><meta name='Generator' content='Drupal 10'></html>"
        redirected_url = "https://www.cihi.ca/en/about-cihi/careers"
        mock_get.return_value = FakeResponse(html, url=redirected_url)

        with self.assertRaises(ValueError) as exc:
            _ = njoyn_xweb.fetch_list(source)

        self.assertIn("unexpected destination content", str(exc.exception))

    @patch("app.infrastructure.connectors.njoyn_xweb.requests.get")
    def test_fetch_detail_raises_on_perfdrive_redirect(self, mock_get) -> None:
        source = _source()
        stub = njoyn_xweb.RemotePostingStub(
            detail_url="https://clients.njoyn.com/cl3/xweb/xweb.asp?page=jobdetails&Jobid=111&CLID=53103",
            title_hint="",
            external_id_hint="111",
        )
        mock_get.return_value = FakeResponse(
            "<html>validation</html>",
            url="https://validate.perfdrive.com/?ssa=test",
        )

        with self.assertRaises(ValueError) as exc:
            _ = njoyn_xweb.fetch_detail(source, stub)

        self.assertIn("Blocked by Radware Bot Manager", str(exc.exception))


if __name__ == "__main__":
    unittest.main(verbosity=2)
