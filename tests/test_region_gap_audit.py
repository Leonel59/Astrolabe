"""Unit tests for pipeline/audit_region_gaps.py."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "pipeline"))
import audit_region_gaps as arg  # noqa: E402


class TestRegionGapAudit(unittest.TestCase):
    def test_compute_gap_record_detects_profile_inflation(self) -> None:
        inst = {
            "id": "https://openalex.org/I51361536",
            "ror": "https://ror.org/03sbpft28",
            "display_name": "University of El Salvador",
            "country_code": "SV",
            "works_count": 21259,
            "cited_by_count": 21261,
        }
        rec = arg.compute_gap_record(
            institution_profile=inst,
            works_strict_ror=10382,
            works_openalex_id=10382,
            type_counts={"dissertation": 6798, "article": 3169},
            doi_true_count=1982,
            oa_true_count=7640,
        )
        self.assertEqual(rec["ror_code"], "03sbpft28")
        self.assertEqual(rec["openalex_id"], "I51361536")
        self.assertEqual(rec["profile_minus_strict_ror"], 10877)
        self.assertAlmostEqual(rec["profile_gap_pct"], 51.16, places=2)
        self.assertEqual(rec["id_vs_ror_gap"], 0)
        self.assertAlmostEqual(rec["dissertations_pct"], 65.48, places=2)
        self.assertAlmostEqual(rec["articles_pct"], 30.52, places=2)
        self.assertAlmostEqual(rec["doi_pct"], 19.09, places=2)

    def test_zero_works_safe(self) -> None:
        inst = {
            "id": "https://openalex.org/I1",
            "ror": "https://ror.org/000000000",
            "display_name": "Empty Test",
            "country_code": "HN",
            "works_count": 0,
            "cited_by_count": 0,
        }
        rec = arg.compute_gap_record(
            institution_profile=inst,
            works_strict_ror=0,
            works_openalex_id=0,
            type_counts={},
            doi_true_count=0,
            oa_true_count=0,
        )
        self.assertEqual(rec["profile_gap_pct"], 0.0)
        self.assertEqual(rec["doi_pct"], 0.0)
        self.assertEqual(rec["articles_pct"], 0.0)

    def test_select_top_covers_all_countries_first(self) -> None:
        sample = {
            "institutions": [
                {"ror_code": "a1", "country_code": "CR", "works_count": 1000},
                {"ror_code": "a2", "country_code": "CR", "works_count": 900},
                {"ror_code": "b1", "country_code": "HN", "works_count": 50},
                {"ror_code": "c1", "country_code": "BZ", "works_count": 10},
            ]
        }
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "cat.json"
            p.write_text(json.dumps(sample), encoding="utf-8")
            picked = arg.select_top_from_catalog(p, top_n=3)
            self.assertEqual(picked, ["a1", "b1", "c1"])


if __name__ == "__main__":
    unittest.main()
