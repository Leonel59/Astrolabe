#!/usr/bin/env python3
"""Astrolabe — Central America Regional Institution Discovery CLI.

Zero external dependencies (Python 3.10+ stdlib only).
Discovers higher-education institutions across all 7 Central American countries
(GT, BZ, HN, SV, NI, CR, PA) from OpenAlex, normalizes ROR metadata, deduplicates
records, and exports a compact catalog for the Odyssey university selector.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from collections import Counter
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

CENTRAL_AMERICA_COUNTRIES: dict[str, str] = {
    "GT": "Guatemala",
    "BZ": "Belize",
    "HN": "Honduras",
    "SV": "El Salvador",
    "NI": "Nicaragua",
    "CR": "Costa Rica",
    "PA": "Panama",
}

REGION_SELECT = "id,ror,display_name,display_name_acronyms,country_code,geo,works_count,cited_by_count,homepage_url,type"

# Verified local assets & precomputed snapshots (never invent logos!)
VERIFIED_LOCAL_SNAPSHOTS: dict[str, str] = {
    "03xyve152": "./data/unah_observatory.json",
}
VERIFIED_LOCAL_LOGOS: dict[str, str] = {
    "03xyve152": "../assets/unah-logo.png",
}


def extract_ror_code(ror: str | None) -> str:
    if not ror:
        return ""
    return normalize_ror(ror).rstrip("/").split("/")[-1]


def build_region_catalog(
    raw_institutions: list[dict[str, Any]],
    min_works: int = 5,
    countries: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Normalize, filter, deduplicate, and summarize regional institution records."""
    country_map = countries or CENTRAL_AMERICA_COUNTRIES
    allowed = set(country_map.keys())
    by_ror: dict[str, dict[str, Any]] = {}

    for inst in raw_institutions:
        cc = str(inst.get("country_code") or "").upper()
        if cc not in allowed:
            continue
        raw_ror = (inst.get("ror") or "").strip()
        if not raw_ror:
            continue
        works_count = int(inst.get("works_count") or 0)
        if works_count < min_works:
            continue

        canonical_ror = normalize_ror(raw_ror)
        ror_code = extract_ror_code(canonical_ror)
        geo = inst.get("geo") or {}
        acronyms = inst.get("display_name_acronyms") or []
        short_acronym = acronyms[0] if acronyms else None

        entry = {
            "ror": canonical_ror,
            "ror_code": ror_code,
            "openalex_id": extract_openalex_short_id(inst.get("id")),
            "name": (inst.get("display_name") or "").strip(),
            "acronym": short_acronym,
            "country_code": cc,
            "country_name": country_map.get(cc, cc),
            "city": geo.get("city"),
            "lat": geo.get("latitude"),
            "lon": geo.get("longitude"),
            "works_count": works_count,
            "cited_by_count": int(inst.get("cited_by_count") or 0),
            "homepage_url": inst.get("homepage_url"),
            "has_local_snapshot": ror_code in VERIFIED_LOCAL_SNAPSHOTS,
            "local_snapshot": VERIFIED_LOCAL_SNAPSHOTS.get(ror_code),
            "logo_asset": VERIFIED_LOCAL_LOGOS.get(ror_code),
        }

        existing = by_ror.get(canonical_ror)
        if existing is None or entry["works_count"] > existing["works_count"]:
            by_ror[canonical_ror] = entry

    institutions = sorted(
        by_ror.values(),
        key=lambda x: (-x["works_count"], -x["cited_by_count"], x["name"]),
    )

    country_counts: Counter[str] = Counter()
    country_works: Counter[str] = Counter()
    country_cites: Counter[str] = Counter()
    for item in institutions:
        cc = item["country_code"]
        country_counts[cc] += 1
        country_works[cc] += item["works_count"]
        country_cites[cc] += item["cited_by_count"]

    countries_summary = [
        {
            "country_code": cc,
            "country_name": country_map[cc],
            "institutions_count": country_counts[cc],
            "total_works": country_works[cc],
            "total_citations": country_cites[cc],
        }
        for cc in sorted(country_map.keys(), key=lambda c: (-country_works[c], c))
    ]

    return {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "region": "Central America",
        "min_works_threshold": min_works,
        "summary": {
            "total_countries": len(country_map),
            "total_institutions": len(institutions),
            "total_works": sum(x["works_count"] for x in institutions),
            "total_citations": sum(x["cited_by_count"] for x in institutions),
            "with_local_snapshot": sum(1 for x in institutions if x["has_local_snapshot"]),
            "with_official_logo": sum(1 for x in institutions if x["logo_asset"]),
        },
        "countries": countries_summary,
        "institutions": institutions,
    }


def fetch_country_institutions(
    country_code: str,
    mailto: str | None = None,
    per_page: int = 100,
    sleep_seconds: float = 0.08,
) -> list[dict[str, Any]]:
    """Fetch education institutions for one country ordered by works_count desc."""
    filter_expr = f"country_code:{country_code},type:education"
    url = (
        f"{OPENALEX_BASE}/institutions"
        f"?filter={urllib.parse.quote(filter_expr, safe=':,')}"
        f"&sort=works_count:desc"
        f"&select={REGION_SELECT}"
        f"&per-page={per_page}"
        f"&page=1"
    )
    payload = http_get_json(url, mailto=mailto)
    if sleep_seconds > 0:
        time.sleep(sleep_seconds)
    return payload.get("results") or []


def main() -> int:
    parser = argparse.ArgumentParser(description="Discover Central American universities from OpenAlex.")
    parser.add_argument("--output", required=True, help="Output JSON path for regional catalog")
    parser.add_argument("--min-works", type=int, default=5, help="Minimum works_count threshold")
    parser.add_argument("--mailto", default=None, help="Optional email for OpenAlex polite pool")
    args = parser.parse_args()

    try:
        all_raw: list[dict[str, Any]] = []
        for cc, cname in CENTRAL_AMERICA_COUNTRIES.items():
            rows = fetch_country_institutions(cc, mailto=args.mailto)
            print(f"  [{cc}] {cname:12s} -> fetched {len(rows):3d} education institutions", flush=True)
            all_raw.extend(rows)

        catalog = build_region_catalog(all_raw, min_works=args.min_works)
        out = Path(args.output)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

        s = catalog["summary"]
        print("\n=== CENTRAL AMERICA CATALOG SUMMARY ===")
        print(f"Countries         : {s['total_countries']}")
        print(f"Institutions (ROR): {s['total_institutions']} (min_works={args.min_works})")
        print(f"Total works       : {s['total_works']:,}")
        print(f"Total citations   : {s['total_citations']:,}")
        print(f"Saved             : {out}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
