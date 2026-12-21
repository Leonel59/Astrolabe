#!/usr/bin/env python3
"""Unit tests for Astrolabe / Rosetta Resolve pipeline logic."""

from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from extract_corpus import (  # noqa: E402
    aggregate_corpus,
    compute_discrepancy,
    extract_openalex_short_id,
    normalize_affiliation_key,
    normalize_ror,
    write_works_jsonl,
)


def make_institution() -> dict:
    return {
        "id": "https://openalex.org/I169009895",
        "ror": "https://ror.org/03xyve152",
        "display_name": "Universidad Nacional Autónoma de Honduras",
        "country_code": "HN",
        "geo": {"city": "Tegucigalpa", "latitude": 14.0818, "longitude": -87.20681},
        "works_count": 5,
        "cited_by_count": 42,
    }


def make_sample_works() -> list[dict]:
    return [
        {
            "id": "https://openalex.org/W1",
            "doi": "https://doi.org/10.1000/test1",
            "title": "Open Science in Honduras",
            "publication_year": 2024,
            "type": "article",
            "cited_by_count": 10,
            "open_access": {"is_oa": True, "oa_status": "gold"},
            "language": "es",
            "primary_topic": {"display_name": "Scientometrics"},
            "authorships": [
                {
                    "author": {"id": "https://openalex.org/A1", "orcid": "https://orcid.org/0000-0001-0000-0001"},
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                    "raw_affiliation_strings": ["Universidad Nacional Autónoma de Honduras, Tegucigalpa"],
                },
                {
                    "author": {"id": "https://openalex.org/A2", "orcid": None},
                    "institutions": [
                        {"id": "https://openalex.org/I999", "ror": "https://ror.org/0999", "display_name": "MIT", "country_code": "US"},
                        # Duplicate mention of same partner on the same work — must count once!
                        {"id": "https://openalex.org/I999", "ror": "https://ror.org/0999", "display_name": "MIT", "country_code": "US"},
                    ],
                    "raw_affiliation_strings": ["MIT, Cambridge, MA"],
                },
            ],
        },
        {
            "id": "https://openalex.org/W2",
            "doi": None,
            "title": "Local AI Entity Resolution",
            "publication_year": 2025,
            "type": "article",
            "cited_by_count": 5,
            "open_access": {"is_oa": False, "oa_status": "closed"},
            "language": "en",
            "primary_topic": {"display_name": "Natural Language Processing"},
            "authorships": [
                {
                    "author": {"id": "https://openalex.org/A1", "orcid": "https://orcid.org/0000-0001-0000-0001"},
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                    "raw_affiliation_strings": ["Universidad Nacional Autonoma de Honduras, Tegucigalpa."],
                },
                {
                    "author": {"id": "https://openalex.org/A3", "orcid": None},
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                    "raw_affiliation_strings": ["UNAH, Honduras"],
                },
            ],
        },
        # Duplicate work ID W1 — must be deduplicated cleanly!
        {
            "id": "https://openalex.org/W1",
            "doi": "https://doi.org/10.1000/test1",
            "title": "Open Science in Honduras",
            "publication_year": 2024,
            "type": "article",
            "cited_by_count": 10,
            "open_access": {"is_oa": True, "oa_status": "gold"},
            "language": "es",
            "primary_topic": {"display_name": "Scientometrics"},
            "authorships": [],
        },
    ]


class TestNormalizationHelpers(unittest.TestCase):
    def test_normalize_ror_variants(self) -> None:
        self.assertEqual(normalize_ror("03xyve152"), "https://ror.org/03xyve152")
        self.assertEqual(normalize_ror("http://ror.org/03xyve152/"), "https://ror.org/03xyve152")
        self.assertEqual(normalize_ror("  https://ror.org/03xyve152  "), "https://ror.org/03xyve152")

    def test_normalize_ror_empty_raises(self) -> None:
        with self.assertRaises(ValueError):
            normalize_ror("   ")

    def test_extract_openalex_short_id(self) -> None:
        self.assertEqual(extract_openalex_short_id("https://openalex.org/I169009895"), "I169009895")
        self.assertEqual(extract_openalex_short_id("W12345/"), "W12345")
        self.assertEqual(extract_openalex_short_id(None), "")

    def test_normalize_affiliation_key_folds_accents_and_punctuation(self) -> None:
        a = normalize_affiliation_key("Universidad Nacional Autónoma de Honduras, Tegucigalpa")
        b = normalize_affiliation_key("  universidad nacional autonoma de honduras - tegucigalpa. ")
        self.assertEqual(a, b)
        self.assertEqual(a, "universidad nacional autonoma de honduras tegucigalpa")

    def test_compute_discrepancy(self) -> None:
        self.assertEqual(compute_discrepancy(5459, 5316), 143)
        self.assertEqual(compute_discrepancy(None, 5316), 0)


class TestAggregateCorpus(unittest.TestCase):
    def test_deduplicates_works_and_excludes_self_collaborations(self) -> None:
        inst = make_institution()
        partner_meta = {
            "I999": {
                "id": "https://openalex.org/I999",
                "ror": "https://ror.org/0999",
                "display_name": "Massachusetts Institute of Technology",
                "country_code": "US",
                "geo": {"city": "Cambridge", "latitude": 42.3601, "longitude": -71.0942},
            }
        }
        result = aggregate_corpus(make_sample_works(), inst, partner_metadata=partner_meta)
        s = result["summary"]

        # W1 duplicate ignored -> 2 unique works
        self.assertEqual(s["works_strict_ror"], 2)
        self.assertEqual(s["discrepancy_profile_vs_ror"], 3)  # 5 - 2
        self.assertEqual(s["total_citations"], 15)
        self.assertEqual(s["with_doi"], 1)
        self.assertEqual(s["doi_pct"], 50.0)
        self.assertEqual(s["with_orcid"], 2)
        self.assertEqual(s["orcid_pct"], 100.0)
        self.assertEqual(s["open_access"], 1)
        self.assertEqual(s["oa_pct"], 50.0)
        self.assertEqual(s["international_works"], 1)
        self.assertEqual(s["international_pct"], 50.0)

        # Target unique authors: A1 (has ORCID) and A3 (no ORCID)
        self.assertEqual(s["target_unique_authors"], 2)
        self.assertEqual(s["target_unique_authors_with_orcid"], 1)
        self.assertEqual(s["target_authors_orcid_pct"], 50.0)

        # Only MIT should appear as partner (no self-loop, counted once per work!)
        self.assertEqual(len(result["partners"]), 1)
        mit = result["partners"][0]
        self.assertEqual(mit["openalex_id"], "I999")
        self.assertEqual(mit["shared_works"], 1)
        self.assertEqual(mit["shared_citations"], 10)
        self.assertEqual(mit["city"], "Cambridge")
        self.assertAlmostEqual(mit["lat"], 42.3601)

        # Affiliation audit collapses the accented vs unaccented UNAH Tegucigalpa variants
        audit = result["affiliation_audit"]
        self.assertEqual(audit["unique_raw_strings"], 3)
        self.assertEqual(audit["unique_normalized_keys"], 2)
        self.assertEqual(audit["collapsing_clusters_count"], 1)
        self.assertEqual(audit["top_noisy_clusters"][0]["variant_count"], 2)

        # Timeline sorted ascending by year
        self.assertEqual([t["year"] for t in result["timeline"]], [2024, 2025])

    def test_empty_corpus_is_safe(self) -> None:
        result = aggregate_corpus([], make_institution())
        self.assertEqual(result["summary"]["works_strict_ror"], 0)
        self.assertEqual(result["summary"]["doi_pct"], 0.0)
        self.assertEqual(result["partners"], [])
        self.assertEqual(result["timeline"], [])

    def test_write_works_jsonl_schema(self) -> None:
        works = make_sample_works()[:2]
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "works.jsonl"
            write_works_jsonl(works, out)
            lines = out.read_text(encoding="utf-8").strip().splitlines()
            self.assertEqual(len(lines), 2)
            row = json.loads(lines[0])
            self.assertEqual(row["openalex_id"], "W1")
            self.assertEqual(row["publication_year"], 2024)
            self.assertTrue(row["is_oa"])
            self.assertEqual(row["primary_topic"], "Scientometrics")
            self.assertEqual(row["authorship_count"], 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
