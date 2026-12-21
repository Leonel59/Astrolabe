#!/usr/bin/env python3
"""Unit tests for Central America regional institution discovery catalog."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from discover_region import build_region_catalog, extract_ror_code  # noqa: E402


class TestDiscoverRegion(unittest.TestCase):
    def test_extract_ror_code(self) -> None:
        self.assertEqual(extract_ror_code("https://ror.org/03xyve152"), "03xyve152")
        self.assertEqual(extract_ror_code("03xyve152"), "03xyve152")
        self.assertEqual(extract_ror_code(None), "")

    def test_filters_deduplicates_and_marks_verified_local_assets(self) -> None:
        raw = [
            {
                "id": "https://openalex.org/I169009895",
                "ror": "https://ror.org/03xyve152",
                "display_name": "Universidad Nacional Autónoma de Honduras",
                "display_name_acronyms": ["UNAH"],
                "country_code": "HN",
                "geo": {"city": "Tegucigalpa", "latitude": 14.0818, "longitude": -87.20681},
                "works_count": 5459,
                "cited_by_count": 48041,
            },
            # Duplicate ROR with lower works_count -> must be ignored
            {
                "id": "https://openalex.org/I169009895",
                "ror": "http://ror.org/03xyve152/",
                "display_name": "UNAH Duplicate",
                "country_code": "HN",
                "works_count": 100,
                "cited_by_count": 10,
            },
            {
                "id": "https://openalex.org/I100",
                "ror": "https://ror.org/0abc12345",
                "display_name": "Universidad de Costa Rica",
                "display_name_acronyms": ["UCR"],
                "country_code": "CR",
                "geo": {"city": "San José", "latitude": 9.93, "longitude": -84.05},
                "works_count": 25000,
                "cited_by_count": 300000,
            },
            # Outside Central America -> excluded
            {
                "id": "https://openalex.org/I999",
                "ror": "https://ror.org/099999999",
                "display_name": "MIT",
                "country_code": "US",
                "works_count": 200000,
                "cited_by_count": 9000000,
            },
            # Missing ROR -> excluded
            {
                "id": "https://openalex.org/I888",
                "ror": None,
                "display_name": "No ROR College",
                "country_code": "GT",
                "works_count": 100,
            },
            # Below min_works -> excluded
            {
                "id": "https://openalex.org/I777",
                "ror": "https://ror.org/077777777",
                "display_name": "Tiny School",
                "country_code": "BZ",
                "works_count": 2,
            },
        ]

        cat = build_region_catalog(raw, min_works=5)
        s = cat["summary"]
        self.assertEqual(s["total_countries"], 7)
        self.assertEqual(s["total_institutions"], 2)
        self.assertEqual(s["with_local_snapshot"], 1)
        self.assertEqual(s["with_official_logo"], 1)

        # Sorted desc by works_count
        self.assertEqual(cat["institutions"][0]["ror_code"], "0abc12345")
        self.assertIsNone(cat["institutions"][0]["logo_asset"])
        self.assertEqual(cat["institutions"][1]["ror_code"], "03xyve152")
        self.assertTrue(cat["institutions"][1]["has_local_snapshot"])
        self.assertEqual(cat["institutions"][1]["logo_asset"], "../assets/unah-logo.png")

    def test_empty_catalog_safe(self) -> None:
        cat = build_region_catalog([])
        self.assertEqual(cat["summary"]["total_institutions"], 0)
        self.assertEqual(len(cat["countries"]), 7)


if __name__ == "__main__":
    unittest.main(verbosity=2)
