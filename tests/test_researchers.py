#!/usr/bin/env python3
"""Unit tests for Astrolabe researcher directory and ROR gap auditor."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline"))

from extract_researchers import (  # noqa: E402
    build_researchers_directory,
    compute_ror_gap_audit,
)


def make_inst() -> dict:
    return {
        "id": "https://openalex.org/I169009895",
        "ror": "https://ror.org/03xyve152",
        "display_name": "Universidad Nacional Autónoma de Honduras",
        "country_code": "HN",
        "works_count": 3,
    }


def make_works() -> list[dict]:
    return [
        {
            "id": "https://openalex.org/W1",
            "doi": "https://doi.org/10.1000/a",
            "title": "Paper Alpha",
            "publication_year": 2024,
            "type": "article",
            "cited_by_count": 12,
            "open_access": {"is_oa": True},
            "primary_topic": {"display_name": "Scientometrics"},
            "authorships": [
                {
                    "author": {
                        "id": "https://openalex.org/A1",
                        "display_name": "María José López",
                        "orcid": "https://orcid.org/0000-0001-0000-0001",
                    },
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                },
                # External author — must NOT appear in target researchers directory!
                {
                    "author": {
                        "id": "https://openalex.org/A99",
                        "display_name": "External Coauthor",
                        "orcid": "https://orcid.org/0000-0009-0000-0009",
                    },
                    "institutions": [
                        {"id": "https://openalex.org/I555", "ror": "https://ror.org/0555", "country_code": "US"}
                    ],
                },
            ],
        },
        {
            "id": "https://openalex.org/W2",
            "doi": "https://doi.org/10.1000/b",
            "title": "Paper Beta",
            "publication_year": 2026,
            "type": "article",
            "cited_by_count": 4,
            "open_access": {"is_oa": False},
            "primary_topic": {"display_name": "Local AI"},
            "authorships": [
                # Duplicate author ID A2 with accent-folded identical name to A1!
                {
                    "author": {
                        "id": "https://openalex.org/A2",
                        "display_name": "Maria Jose Lopez",
                        "orcid": None,
                    },
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                },
                # Same author listed twice on same work — must count once!
                {
                    "author": {
                        "id": "https://openalex.org/A2",
                        "display_name": "Maria Jose Lopez",
                        "orcid": None,
                    },
                    "institutions": [
                        {"id": "https://openalex.org/I169009895", "ror": "https://ror.org/03xyve152", "country_code": "HN"}
                    ],
                },
            ],
        },
        # Duplicate work W1 — must be ignored!
        {
            "id": "https://openalex.org/W1",
            "title": "Paper Alpha",
            "publication_year": 2024,
            "cited_by_count": 12,
            "authorships": [],
        },
    ]


class TestResearchersDirectory(unittest.TestCase):
    def test_aggregates_only_target_authors_and_flags_duplicates(self) -> None:
        result = build_researchers_directory(make_works(), make_inst())
        s = result["summary"]

        # Only A1 and A2 (not external A99)
        self.assertEqual(s["total_researchers"], 2)
        self.assertEqual(s["with_orcid"], 1)
        self.assertEqual(s["missing_orcid"], 1)
        self.assertEqual(s["orcid_pct"], 50.0)
        self.assertEqual(s["candidate_duplicate_clusters"], 1)
        self.assertEqual(s["profiles_in_duplicate_clusters"], 2)

        by_id = {r["openalex_id"]: r for r in result["researchers"]}
        self.assertNotIn("A99", by_id)

        a1 = by_id["A1"]
        self.assertTrue(a1["orcid_verified"])
        self.assertEqual(a1["works_count"], 1)
        self.assertEqual(a1["cited_by_count"], 12)
        self.assertEqual(a1["international_works"], 1)
        self.assertEqual(a1["oa_works"], 1)
        self.assertEqual(a1["first_year"], 2024)
        self.assertEqual(a1["last_year"], 2024)
        self.assertEqual(a1["top_topics"], ["Scientometrics"])

        a2 = by_id["A2"]
        self.assertFalse(a2["orcid_verified"])
        self.assertEqual(a2["works_count"], 1)  # deduplicated on W2!
        self.assertEqual(a2["international_works"], 0)
        self.assertEqual(a2["recent_works"][0]["title"], "Paper Beta")

        dup = result["candidate_duplicates"][0]
        self.assertEqual(dup["normalized_name"], "maria jose lopez")
        self.assertEqual(dup["profile_count"], 2)
        self.assertFalse(dup["has_orcid_conflict"])

    def test_empty_works_directory(self) -> None:
        result = build_researchers_directory([], make_inst())
        self.assertEqual(result["summary"]["total_researchers"], 0)
        self.assertEqual(result["summary"]["orcid_pct"], 0.0)
        self.assertEqual(result["candidate_duplicates"], [])


class TestRorGapAudit(unittest.TestCase):
    def test_detects_exact_set_difference_and_missing_ror(self) -> None:
        ror_works = [
            {"id": "https://openalex.org/W1", "title": "Matched", "publication_year": 2024, "type": "article", "cited_by_count": 3, "authorships": []}
        ]
        id_works = ror_works + [
            {
                "id": "https://openalex.org/W_GAP",
                "doi": "https://doi.org/10.1000/gap",
                "title": "Missing ROR Work",
                "publication_year": 2022,
                "type": "article",
                "cited_by_count": 15,
                "authorships": [
                    {
                        "institutions": [{"id": "https://openalex.org/I169009895", "ror": None}],
                        "raw_affiliation_strings": ["UNAH, Honduras"],
                    }
                ],
            }
        ]
        audit = compute_ror_gap_audit(id_works, ror_works, make_inst())
        s = audit["summary"]

        self.assertEqual(s["works_by_openalex_id"], 2)
        self.assertEqual(s["works_by_strict_ror"], 1)
        self.assertEqual(s["only_in_openalex_id"], 1)
        self.assertEqual(s["only_in_strict_ror"], 0)
        self.assertEqual(s["gap_total_citations"], 15)
        self.assertEqual(s["gap_with_doi"], 1)
        self.assertEqual(s["gap_missing_ror_on_target"], 1)
        self.assertEqual(audit["gap_works"][0]["openalex_id"], "W_GAP")
        self.assertEqual(audit["gap_works"][0]["sample_raw_affiliation"], "UNAH, Honduras")

    def test_no_gap_when_sets_match(self) -> None:
        works = [{"id": "https://openalex.org/W1", "title": "Only", "authorships": []}]
        audit = compute_ror_gap_audit(works, works, make_inst())
        self.assertEqual(audit["summary"]["only_in_openalex_id"], 0)
        self.assertEqual(audit["summary"]["only_in_strict_ror"], 0)
        self.assertEqual(audit["gap_works"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
