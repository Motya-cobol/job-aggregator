#!/usr/bin/env python3
from __future__ import annotations

import unittest
from unittest.mock import patch

from app.infrastructure.connectors import rss
from app.infrastructure.db.sqlite.repositories.sources_repo import SourceRow


class FakeResponse:
    def __init__(self, text: str, url: str) -> None:
        self.text = text
        self.url = url
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None


class FakeRaw:
    def __init__(self, entries):
        self.entries = entries


def _source() -> SourceRow:
    return SourceRow(
        id=7,
        name="Deloitte Careers",
        kind="RSS",
        base_url="https://careers.deloitte.ca/services/rss/category/?catid=9604300",
        config_json=(
            '{"human_url":"https://careers.deloitte.ca/go/Experienced-professionals-opportunities/9604300/",'
            '"html_fallback":true,"rss_min_items":25,"max_pages":3,"max_detail_fetch":10}'
        ),
        enabled=1,
        scan_interval_minutes=360,
        last_success_at=None,
        last_error=None,
        created_at="",
        updated_at="",
    )


class TestRssHtmlFallback(unittest.TestCase):
    @patch("app.infrastructure.connectors.rss.requests.get")
    def test_augments_capped_rss_with_listing_html(self, mock_get) -> None:
        source = _source()
        raw = FakeRaw(
            entries=[
                {
                    "title": "RSS only job",
                    "link": "https://careers.deloitte.ca/job/Toronto/1111111/",
                    "summary": "rss summary",
                }
            ]
        )

        listing_page_1 = """
        <html><body>
          <a href="/go/Experienced-professionals-opportunities/9604300/25/?q=&sortColumn=referencedate&sortDirection=desc">2</a>
          <table id="searchresults">
            <tr class="data-row">
              <span class="jobTitle hidden-phone">
                <a class="jobTitle-link" href="/job/Toronto-Job-A/1319507000/">Job A</a>
              </span>
              <span class="jobLocation">Toronto, ON</span>
              <span class="jobDate">Feb 15, 2026</span>
            </tr>
          </table>
        </body></html>
        """
        listing_page_2 = """
        <html><body>
          <table id="searchresults">
            <tr class="data-row">
              <span class="jobTitle hidden-phone">
                <a class="jobTitle-link" href="/job/Montreal-Job-B/1328515400/">Job B</a>
              </span>
              <span class="jobLocation">Montreal, QC</span>
              <span class="jobDate">Feb 14, 2026</span>
            </tr>
          </table>
        </body></html>
        """
        detail_a = "<html><main>Job A detail description text with enough content to keep.</main></html>"
        detail_b = "<html><main>Job B detail description text with enough content to keep.</main></html>"

        def fake_get(url, *args, **kwargs):  # noqa: ANN001
            u = str(url)
            if u.endswith("/9604300/"):
                return FakeResponse(listing_page_1, u)
            if "/9604300/25/" in u:
                return FakeResponse(listing_page_2, u)
            if u.endswith("/1319507000/"):
                return FakeResponse(detail_a, u)
            if u.endswith("/1328515400/"):
                return FakeResponse(detail_b, u)
            raise AssertionError(f"unexpected URL: {u}")

        mock_get.side_effect = fake_get

        jobs = rss.parse(raw, source)
        titles = {j.title for j in jobs}
        self.assertIn("RSS only job", titles)
        self.assertIn("Job A", titles)
        self.assertIn("Job B", titles)
        self.assertGreaterEqual(len(jobs), 3)

    @patch("app.infrastructure.connectors.rss.requests.get")
    def test_does_not_fallback_when_rss_is_large(self, mock_get) -> None:
        source = _source()
        entries = []
        for i in range(30):
            entries.append(
                {
                    "title": f"RSS Job {i}",
                    "link": f"https://example.com/job/{1000+i}",
                    "summary": "rss summary",
                }
            )
        raw = FakeRaw(entries=entries)

        jobs = rss.parse(raw, source)
        self.assertEqual(len(jobs), 30)
        self.assertEqual(mock_get.call_count, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
