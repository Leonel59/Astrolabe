#!/usr/bin/env python3
"""Unit tests for strict logo filename filtering in fetch_region_logos.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from fetch_region_logos import (  # noqa: E402
    extract_commons_filename,
    extract_qid,
    is_likely_logo_filename,
)


class TestLogoFilter(unittest.TestCase):
    def test_extract_commons_filename(self) -> None:
        url = "https://commons.wikimedia.org/w/index.php?title=Special:Redirect/file/Logo%20de%20la%20Universidad%20de%20Costa%20Rica.svg"
        self.assertEqual(extract_commons_filename(url), "Logo de la Universidad de Costa Rica.svg")
        self.assertIsNone(extract_commons_filename(None))

    def test_rejects_building_photos_and_accepts_real_logos(self) -> None:
        self.assertFalse(is_likely_logo_filename("Edificio La Colina.jpg", from_wikidata_logo_prop=False))
        self.assertFalse(is_likely_logo_filename("Campus_central.png", from_wikidata_logo_prop=True))
        self.assertTrue(is_likely_logo_filename("Logo de la Universidad de Costa Rica.svg"))
        self.assertTrue(is_likely_logo_filename("Escudo de la Universidad de El Salvador.svg"))
        self.assertTrue(is_likely_logo_filename("Usac logo.png"))
        # Pure acronym filename accepted ONLY when explicitly declared via Wikidata P154/P94
        self.assertFalse(is_likely_logo_filename("UNAN.png", from_wikidata_logo_prop=False))
        self.assertTrue(is_likely_logo_filename("UNAN.png", from_wikidata_logo_prop=True))

    def test_extract_qid(self) -> None:
        self.assertEqual(extract_qid("https://www.wikidata.org/wiki/Q1305486"), "Q1305486")
        self.assertIsNone(extract_qid(None))


if __name__ == "__main__":
    unittest.main(verbosity=2)
