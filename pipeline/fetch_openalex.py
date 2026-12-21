#!/usr/bin/env python3
"""Minimal zero-dependency OpenAlex + ROR discovery tool for Astrolabe.

Usage:
    python3 pipeline/fetch_openalex.py --query "Universidad Nacional Autonoma de Honduras"
    python3 pipeline/fetch_openalex.py --ror https://ror.org/000000000 --sample 25 --output corpus/raw/works_sample.json
"""

from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

OPENALEX_BASE = "https://api.openalex.org"
USER_AGENT = "Astrolabe/0.1 (https://github.com/Leonel59/Astrolabe)"


def get_json(url: str, mailto: str | None = None) -> dict[str, Any]:
    if mailto:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}mailto={urllib.parse.quote(mailto)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read().decode("utf-8"))


def normalize_ror(ror: str) -> str:
    ror = ror.strip()
    if ror.startswith("http://") or ror.startswith("https://"):
        return ror
    return f"https://ror.org/{ror}"


def search_institutions(query: str, limit: int = 5, mailto: str | None = None) -> list[dict[str, Any]]:
    encoded = urllib.parse.quote(query)
    url = f"{OPENALEX_BASE}/institutions?search={encoded}&per-page={limit}"
    data = get_json(url, mailto=mailto)
    return data.get("results", [])


def fetch_works_sample(ror_id: str, sample: int = 25, mailto: str | None = None) -> dict[str, Any]:
    encoded = urllib.parse.quote(normalize_ror(ror_id), safe="")
    url = (
        f"{OPENALEX_BASE}/works"
        f"?filter=authorships.institutions.ror:{encoded}"
        f"&sort=publication_year:desc&per-page={sample}"
    )
    return get_json(url, mailto=mailto)


def print_institutions(results: list[dict[str, Any]]) -> None:
    if not results:
        print("No institutions found.")
        return
    for inst in results:
        geo = inst.get("geo") or {}
        print("-" * 72)
        print(f"Name       : {inst.get('display_name')}")
        print(f"OpenAlex ID: {inst.get('id')}")
        print(f"ROR        : {inst.get('ror')}")
        print(f"Country    : {inst.get('country_code')} | City: {geo.get('city')} ({geo.get('latitude')}, {geo.get('longitude')})")
        print(f"Works      : {inst.get('works_count')} | Cited by: {inst.get('cited_by_count')}")


def print_sample_summary(payload: dict[str, Any]) -> None:
    meta = payload.get("meta") or {}
    results = payload.get("results") or []
    with_doi = sum(1 for w in results if w.get("doi"))
    with_oa = sum(1 for w in results if (w.get("open_access") or {}).get("is_oa"))
    with_orcid = sum(
        1
        for w in results
        if any((a.get("author") or {}).get("orcid") for a in (w.get("authorships") or []))
    )
    print(f"Total works matched in OpenAlex : {meta.get('count', 'unknown')}")
    print(f"Sample inspected                : {len(results)}")
    if results:
        print(f"  With DOI                      : {with_doi}/{len(results)}")
        print(f"  With >=1 author ORCID         : {with_orcid}/{len(results)}")
        print(f"  Open Access                   : {with_oa}/{len(results)}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Astrolabe OpenAlex + ROR discovery CLI")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--query", help="Search institutions by name in OpenAlex")
    group.add_argument("--ror", help="Fetch a works sample for a given ROR ID")
    parser.add_argument("--limit", type=int, default=5, help="Max institutions to list for --query")
    parser.add_argument("--sample", type=int, default=25, help="Sample size for --ror")
    parser.add_argument("--mailto", default=None, help="Optional email for OpenAlex polite pool")
    parser.add_argument("--output", default=None, help="Optional JSON path to save raw response")
    args = parser.parse_args()

    try:
        if args.query:
            results = search_institutions(args.query, limit=args.limit, mailto=args.mailto)
            print_institutions(results)
            if args.output:
                out = Path(args.output)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"\nSaved to {out}")
        else:
            payload = fetch_works_sample(args.ror, sample=args.sample, mailto=args.mailto)
            print_sample_summary(payload)
            if args.output:
                out = Path(args.output)
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
                print(f"Saved sample to {out}")
        return 0
    except Exception as exc:  # pragma: no cover - CLI boundary
        print(f"Error querying OpenAlex: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
