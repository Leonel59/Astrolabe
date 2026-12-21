#!/usr/bin/env python3
"""Astrolabe — Central America OpenAlex Profile-vs-Works Gap Audit CLI.

Zero external dependencies (Python 3.10+ stdlib only).
Compares each institution's cached OpenAlex profile `works_count` against the
live `/works` index (both strict ROR and OpenAlex institution ID filters),
breaks down document types (`article` vs `dissertation`), DOI coverage, and
Open Access share. Exposes silent ranking distortions caused by stale profile
counters and institutional-repository thesis harvests.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_corpus import (  # noqa: E402
    OPENALEX_BASE,
    extract_openalex_short_id,
    http_get_json,
    normalize_ror,
)

# Default flagship public universities across all 7 Central American countries
DEFAULT_FLAGSHIP_RORS: list[str] = [
    "03xyve152",  # UNAH — Honduras
    "03sbpft28",  # UES — El Salvador
    "01s3q8v13",  # USAC — Guatemala (verified from catalog fallback below)
    "02yzgww51",  # UCR — Costa Rica
    "01t466c14",  # UNA — Costa Rica
    "0529rbt18",  # TEC — Costa Rica
    "005vzbh90",  # UNAN-Managua — Nicaragua (verified from catalog fallback below)
    "04zhrfn38",  # UP — Panama
    "0085ewn55",  # UTP — Panama
    "02x62qd57",  # UB — Belize
]


def _short_type(key: str | None) -> str:
    if not key:
        return "unknown"
    return str(key).rstrip("/").split("/")[-1]


def compute_gap_record(
    *,
    institution_profile: dict[str, Any],
    works_strict_ror: int,
    works_openalex_id: int,
    type_counts: dict[str, int],
    doi_true_count: int,
    oa_true_count: int,
    country_code: str | None = None,
) -> dict[str, Any]:
    """Compute normalized discrepancy and composition metrics for one institution."""
    profile_works = int(institution_profile.get("works_count") or 0)
    profile_cites = int(institution_profile.get("cited_by_count") or 0)
    strict_works = int(works_strict_ror)
    id_works = int(works_openalex_id)

    profile_gap = profile_works - strict_works
    profile_gap_pct = round((profile_gap / profile_works) * 100.0, 2) if profile_works > 0 else 0.0
    id_vs_ror_gap = id_works - strict_works

    articles = int(type_counts.get("article", 0))
    dissertations = int(type_counts.get("dissertation", 0))
    article_pct = round((articles / strict_works) * 100.0, 2) if strict_works > 0 else 0.0
    dissertation_pct = round((dissertations / strict_works) * 100.0, 2) if strict_works > 0 else 0.0
    doi_pct = round((doi_true_count / strict_works) * 100.0, 2) if strict_works > 0 else 0.0
    oa_pct = round((oa_true_count / strict_works) * 100.0, 2) if strict_works > 0 else 0.0
    cites_per_profile_work = round(profile_cites / profile_works, 4) if profile_works > 0 else 0.0

    ror_url = normalize_ror(institution_profile["ror"]) if institution_profile.get("ror") else ""
    ror_code = ror_url.rstrip("/").split("/")[-1] if ror_url else ""

    return {
        "name": (institution_profile.get("display_name") or "").strip(),
        "country_code": (country_code or institution_profile.get("country_code") or "").upper(),
        "ror": ror_url,
        "ror_code": ror_code,
        "openalex_id": extract_openalex_short_id(institution_profile.get("id")),
        "profile_works_count": profile_works,
        "profile_cited_by_count": profile_cites,
        "cites_per_profile_work": cites_per_profile_work,
        "works_strict_ror": strict_works,
        "works_openalex_id": id_works,
        "id_vs_ror_gap": id_vs_ror_gap,
        "profile_minus_strict_ror": profile_gap,
        "profile_gap_pct": profile_gap_pct,
        "articles_count": articles,
        "articles_pct": article_pct,
        "dissertations_count": dissertations,
        "dissertations_pct": dissertation_pct,
        "with_doi_count": int(doi_true_count),
        "doi_pct": doi_pct,
        "oa_count": int(oa_true_count),
        "oa_pct": oa_pct,
        "top_types": dict(sorted(type_counts.items(), key=lambda kv: kv[1], reverse=True)[:8]),
    }


def _openalex_get(path_and_query: str, mailto: str | None = None) -> dict[str, Any]:
    sep = "&" if "?" in path_and_query else "?"
    url = f"{OPENALEX_BASE}{path_and_query}"
    if mailto:
        url = f"{url}{sep}mailto={urllib.parse.quote(mailto)}"
    return http_get_json(url, mailto=mailto)


def audit_institution_live(
    ror_code: str,
    *,
    mailto: str | None = None,
    delay_sec: float = 0.2,
) -> dict[str, Any]:
    """Fetch live OpenAlex profile & `/works` counts for one ROR code."""
    clean_ror = normalize_ror(ror_code).rstrip("/").split("/")[-1]
    inst = _openalex_get(f"/institutions/ror:{clean_ror}", mailto=mailto)
    oa_id = extract_openalex_short_id(inst.get("id"))
    time.sleep(delay_sec)

    w_ror = _openalex_get(f"/works?filter=authorships.institutions.ror:{clean_ror}&per-page=1", mailto=mailto)
    strict_ror_count = int(w_ror.get("meta", {}).get("count") or 0)
    time.sleep(delay_sec)

    w_id = _openalex_get(f"/works?filter=institutions.id:{oa_id}&per-page=1", mailto=mailto)
    id_count = int(w_id.get("meta", {}).get("count") or 0)
    time.sleep(delay_sec)

    g_type = _openalex_get(
        f"/works?filter=authorships.institutions.ror:{clean_ror}&group_by=type", mailto=mailto
    )
    type_counts = {
        _short_type(row.get("key")): int(row.get("count") or 0)
        for row in g_type.get("group_by", [])
    }
    time.sleep(delay_sec)

    w_doi = _openalex_get(
        f"/works?filter=authorships.institutions.ror:{clean_ror},has_doi:true&per-page=1",
        mailto=mailto,
    )
    doi_true_count = int(w_doi.get("meta", {}).get("count") or 0)
    time.sleep(delay_sec)

    w_oa = _openalex_get(
        f"/works?filter=authorships.institutions.ror:{clean_ror},is_oa:true&per-page=1",
        mailto=mailto,
    )
    oa_true_count = int(w_oa.get("meta", {}).get("count") or 0)
    time.sleep(delay_sec)

    return compute_gap_record(
        institution_profile=inst,
        works_strict_ror=strict_ror_count,
        works_openalex_id=id_count,
        type_counts=type_counts,
        doi_true_count=doi_true_count,
        oa_true_count=oa_true_count,
    )


def select_top_from_catalog(catalog_path: Path, top_n: int = 12) -> list[str]:
    """Select the top institution ROR codes by profile `works_count` ensuring country coverage."""
    data = json.loads(catalog_path.read_text(encoding="utf-8"))
    insts = data.get("institutions", [])
    insts_sorted = sorted(insts, key=lambda x: int(x.get("works_count") or 0), reverse=True)

    selected: list[str] = []
    seen_countries: set[str] = set()
    # First pick the largest institution in each Central American country
    for row in insts_sorted:
        cc = str(row.get("country_code") or "").upper()
        ror_code = str(row.get("ror_code") or "").strip()
        if cc and ror_code and cc not in seen_countries:
            selected.append(ror_code)
            seen_countries.add(cc)
    # Fill remaining slots by works_count
    for row in insts_sorted:
        if len(selected) >= top_n:
            break
        ror_code = str(row.get("ror_code") or "").strip()
        if ror_code and ror_code not in selected:
            selected.append(ror_code)
    return selected[:top_n]


def build_region_gap_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    records_sorted = sorted(records, key=lambda r: abs(r["profile_gap_pct"]), reverse=True)
    total_profile = sum(r["profile_works_count"] for r in records_sorted)
    total_strict = sum(r["works_strict_ror"] for r in records_sorted)
    total_articles = sum(r["articles_count"] for r in records_sorted)
    total_dissertations = sum(r["dissertations_count"] for r in records_sorted)
    return {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "source": "OpenAlex public API (profile vs /works strict ROR audit)",
        "summary": {
            "institutions_audited": len(records_sorted),
            "countries_covered": len({r["country_code"] for r in records_sorted if r["country_code"]}),
            "sum_profile_works": total_profile,
            "sum_strict_ror_works": total_strict,
            "sum_profile_gap": total_profile - total_strict,
            "aggregate_gap_pct": round(((total_profile - total_strict) / total_profile) * 100.0, 2)
            if total_profile > 0
            else 0.0,
            "sum_articles": total_articles,
            "sum_dissertations": total_dissertations,
        },
        "institutions": records_sorted,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit OpenAlex profile vs /works gaps in Central America.")
    parser.add_argument(
        "--catalog",
        type=Path,
        default=Path("observatory/data/central_america_institutions.json"),
        help="Path to central_america_institutions.json catalog.",
    )
    parser.add_argument("--top", type=int, default=12, help="Number of top institutions (covering all 7 countries).")
    parser.add_argument("--rors", nargs="*", help="Explicit ROR codes to audit instead of selecting from catalog.")
    parser.add_argument("--mailto", default=None, help="Optional contact email for OpenAlex polite pool.")
    parser.add_argument("--delay", type=float, default=0.15, help="Delay between API requests in seconds.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("observatory/data/central_america_gap_audit.json"),
        help="Output JSON path.",
    )
    args = parser.parse_args(argv)

    rors = args.rors if args.rors else select_top_from_catalog(args.catalog, top_n=args.top)
    records: list[dict[str, Any]] = []
    for idx, ror in enumerate(rors, 1):
        print(f"[{idx}/{len(rors)}] Auditing ROR {ror}...", flush=True)
        try:
            rec = audit_institution_live(ror, mailto=args.mailto, delay_sec=args.delay)
            records.append(rec)
            print(
                f"  -> {rec['country_code']} | {rec['name']}: "
                f"profile={rec['profile_works_count']} vs strict_ror={rec['works_strict_ror']} "
                f"(gap={rec['profile_gap_pct']:+.2f}%) | articles={rec['articles_count']} | "
                f"diss={rec['dissertations_count']} | DOI={rec['doi_pct']}%",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  !! FAILED {ror}: {exc}", file=sys.stderr, flush=True)

    report = build_region_gap_report(records)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved report to {args.output} ({len(records)} institutions).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
