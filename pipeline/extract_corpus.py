#!/usr/bin/env python3
"""Astrolabe / Rosetta Resolve — Reproducible OpenAlex Corpus Extractor.

Zero external dependencies (Python 3.10+ stdlib only).
Fetches an institution's complete works corpus from OpenAlex by ROR ID,
enriches collaborating institutions with real geographic coordinates,
audits affiliation-string noise and identifier coverage (DOI, ORCID, OA),
and exports clean aggregates for the Astrolabe Observatory web map.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import unicodedata
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OPENALEX_BASE = "https://api.openalex.org"
USER_AGENT = "Astrolabe/0.1 (https://github.com/Leonel59/Astrolabe)"
WORKS_SELECT = ",".join([
    "id",
    "doi",
    "title",
    "publication_year",
    "type",
    "cited_by_count",
    "open_access",
    "language",
    "primary_topic",
    "authorships",
])
INST_SELECT = "id,ror,display_name,country_code,geo,works_count,cited_by_count,type"


def normalize_ror(ror: str) -> str:
    """Normalize a raw ROR code or URL into canonical https://ror.org/<code>."""
    value = ror.strip()
    if not value:
        raise ValueError("ROR identifier cannot be empty")
    if value.startswith("http://ror.org/"):
        return "https://ror.org/" + value.removeprefix("http://ror.org/").strip("/")
    if value.startswith("https://ror.org/"):
        return "https://ror.org/" + value.removeprefix("https://ror.org/").strip("/")
    return f"https://ror.org/{value.strip('/')}"


def normalize_affiliation_key(text: str) -> str:
    """Fold case, accents, and punctuation to cluster near-duplicate affiliation strings."""
    if not text:
        return ""
    decomposed = unicodedata.normalize("NFKD", text)
    ascii_only = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    cleaned = re.sub(r"[^a-z0-9]+", " ", ascii_only.lower()).strip()
    return re.sub(r"\s+", " ", cleaned)


def extract_openalex_short_id(entity_id: str | None) -> str:
    if not entity_id:
        return ""
    return entity_id.rstrip("/").split("/")[-1]


def http_get_json(
    url: str,
    mailto: str | None = None,
    retries: int = 3,
    backoff_seconds: float = 1.5,
) -> dict[str, Any]:
    """Fetch JSON from OpenAlex with polite User-Agent and exponential backoff."""
    if mailto:
        sep = "&" if "?" in url else "?"
        url = f"{url}{sep}mailto={urllib.parse.quote(mailto)}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    last_err: Exception | None = None
    for attempt in range(retries):
        try:
            with urllib.request.urlopen(req, timeout=45) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as exc:
            last_err = exc
            if isinstance(exc, urllib.error.HTTPError) and exc.code in (400, 401, 403, 404):
                raise
            if attempt < retries - 1:
                time.sleep(backoff_seconds * (2 ** attempt))
    raise RuntimeError(f"Failed after {retries} attempts: {url} ({last_err})")


def fetch_institution_profile(ror_id: str, mailto: str | None = None) -> dict[str, Any]:
    canonical = normalize_ror(ror_id)
    encoded = urllib.parse.quote(canonical, safe="")
    url = f"{OPENALEX_BASE}/institutions/{encoded}?select={INST_SELECT}"
    return http_get_json(url, mailto=mailto)


def fetch_all_works_by_ror(
    ror_id: str,
    mailto: str | None = None,
    per_page: int = 200,
    max_pages: int | None = None,
    sleep_seconds: float = 0.08,
    progress: bool = True,
) -> list[dict[str, Any]]:
    """Paginate through OpenAlex works linked to the given ROR ID using standard page indexing."""
    canonical = normalize_ror(ror_id)
    encoded_ror = urllib.parse.quote(canonical, safe="")
    works: list[dict[str, Any]] = []
    page = 1
    max_standard_pages = max(1, 10000 // per_page)

    while page <= max_standard_pages:
        if max_pages is not None and page > max_pages:
            break
        url = (
            f"{OPENALEX_BASE}/works"
            f"?filter=authorships.institutions.ror:{encoded_ror}"
            f"&select={WORKS_SELECT}"
            f"&per-page={per_page}"
            f"&page={page}"
        )
        payload = http_get_json(url, mailto=mailto)
        batch = payload.get("results") or []
        works.extend(batch)
        meta = payload.get("meta") or {}
        total = meta.get("count")
        if progress:
            print(f"  [page {page:02d}] fetched {len(batch):3d} works (total so far: {len(works)}/{total if total is not None else '?'})", flush=True)
        if not batch or len(batch) < per_page:
            break
        if isinstance(total, int) and page * per_page >= total:
            break
        page += 1
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    return works


def fetch_institutions_metadata(
    openalex_ids: list[str],
    mailto: str | None = None,
    chunk_size: int = 50,
    sleep_seconds: float = 0.05,
) -> dict[str, dict[str, Any]]:
    """Batch-fetch institution coordinates and metadata from OpenAlex."""
    short_ids = sorted({extract_openalex_short_id(i) for i in openalex_ids if extract_openalex_short_id(i)})
    metadata: dict[str, dict[str, Any]] = {}
    for idx in range(0, len(short_ids), chunk_size):
        chunk = short_ids[idx : idx + chunk_size]
        filter_expr = "openalex:" + "|".join(chunk)
        url = (
            f"{OPENALEX_BASE}/institutions"
            f"?filter={urllib.parse.quote(filter_expr, safe=':|')}"
            f"&select={INST_SELECT}"
            f"&per-page={chunk_size}"
        )
        payload = http_get_json(url, mailto=mailto)
        for inst in payload.get("results") or []:
            sid = extract_openalex_short_id(inst.get("id"))
            if sid:
                metadata[sid] = inst
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)
    return metadata


def compute_discrepancy(profile_works_count: int | None, strict_ror_count: int) -> int:
    """Difference between institution profile aggregate count and strict ROR linkage."""
    if profile_works_count is None:
        return 0
    return int(profile_works_count) - int(strict_ror_count)


def aggregate_corpus(
    works: list[dict[str, Any]],
    institution: dict[str, Any],
    partner_metadata: dict[str, dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Compute reproducible scientometric summaries, audit stats, and collaboration edges."""
    target_ror = normalize_ror(institution.get("ror") or "")
    target_short_id = extract_openalex_short_id(institution.get("id"))
    partner_meta = partner_metadata or {}

    total_works = len(works)
    total_citations = 0
    with_doi = 0
    with_orcid = 0
    is_oa_count = 0

    by_year: dict[int, dict[str, int]] = defaultdict(
        lambda: {"works": 0, "citations": 0, "doi": 0, "orcid": 0, "oa": 0}
    )
    doc_types: Counter[str] = Counter()
    languages: Counter[str] = Counter()
    topics: Counter[str] = Counter()
    oa_status_counts: Counter[str] = Counter()

    # Affiliation audit for the target institution
    raw_affiliation_counts: Counter[str] = Counter()
    normalized_cluster_map: dict[str, set[str]] = defaultdict(set)
    target_authorships = 0
    target_authorships_with_orcid = 0
    target_unique_authors: set[str] = set()
    target_unique_authors_with_orcid: set[str] = set()

    # Collaboration tracking (deduplicated per work!)
    partner_works: Counter[str] = Counter()
    partner_citations: Counter[str] = Counter()
    partner_names: dict[str, str] = {}
    partner_countries: dict[str, str] = {}
    partner_rors: dict[str, str] = {}
    country_works: Counter[str] = Counter()
    country_citations: Counter[str] = Counter()
    international_works = 0
    unique_works_ids: set[str] = set()

    for w in works:
        wid = extract_openalex_short_id(w.get("id"))
        if wid:
            if wid in unique_works_ids:
                continue
            unique_works_ids.add(wid)

        cites = int(w.get("cited_by_count") or 0)
        total_citations += cites

        has_doi = bool((w.get("doi") or "").strip())
        if has_doi:
            with_doi += 1

        oa_info = w.get("open_access") or {}
        is_oa = bool(oa_info.get("is_oa"))
        if is_oa:
            is_oa_count += 1
        oa_status_counts[str(oa_info.get("oa_status") or "unknown")] += 1

        year = w.get("publication_year")
        if isinstance(year, int):
            yr_bucket = by_year[year]
            yr_bucket["works"] += 1
            yr_bucket["citations"] += cites
            if has_doi:
                yr_bucket["doi"] += 1
            if is_oa:
                yr_bucket["oa"] += 1

        doc_types[str(w.get("type") or "unknown")] += 1
        languages[str(w.get("language") or "unknown")] += 1
        primary_topic = (w.get("primary_topic") or {}).get("display_name")
        if primary_topic:
            topics[primary_topic] += 1

        authorships = w.get("authorships") or []
        work_has_orcid = False
        work_partners: set[str] = set()
        work_countries: set[str] = set()
        target_country = str(institution.get("country_code") or "").upper()

        for auth in authorships:
            author_obj = auth.get("author") or {}
            author_orcid = (author_obj.get("orcid") or "").strip()
            author_id = extract_openalex_short_id(author_obj.get("id"))
            if author_orcid:
                work_has_orcid = True

            insts = auth.get("institutions") or []
            raw_affs = auth.get("raw_affiliation_strings") or []
            author_is_target = False

            for inst in insts:
                inst_sid = extract_openalex_short_id(inst.get("id"))
                inst_ror_raw = inst.get("ror") or ""
                inst_ror = normalize_ror(inst_ror_raw) if inst_ror_raw else ""
                is_self = (inst_sid and inst_sid == target_short_id) or (inst_ror and inst_ror == target_ror)
                if is_self:
                    author_is_target = True
                elif inst_sid:
                    work_partners.add(inst_sid)
                    if inst.get("display_name") and inst_sid not in partner_names:
                        partner_names[inst_sid] = inst["display_name"]
                    if inst.get("country_code") and inst_sid not in partner_countries:
                        partner_countries[inst_sid] = str(inst["country_code"]).upper()
                    if inst_ror and inst_sid not in partner_rors:
                        partner_rors[inst_sid] = inst_ror
                    cc = str(inst.get("country_code") or "").upper()
                    if cc and cc != target_country:
                        work_countries.add(cc)

            if author_is_target:
                target_authorships += 1
                if author_orcid:
                    target_authorships_with_orcid += 1
                if author_id:
                    target_unique_authors.add(author_id)
                    if author_orcid:
                        target_unique_authors_with_orcid.add(author_id)
                for raw in raw_affs:
                    raw_clean = " ".join(str(raw).split())
                    if raw_clean:
                        raw_affiliation_counts[raw_clean] += 1
                        norm_key = normalize_affiliation_key(raw_clean)
                        if norm_key:
                            normalized_cluster_map[norm_key].add(raw_clean)

        if work_has_orcid:
            with_orcid += 1
            if isinstance(year, int):
                by_year[year]["orcid"] += 1

        if work_countries:
            international_works += 1
            for cc in work_countries:
                country_works[cc] += 1
                country_citations[cc] += cites

        for pid in work_partners:
            partner_works[pid] += 1
            partner_citations[pid] += cites

    # Deduplicated actual total works processed
    dedup_total = len(unique_works_ids) if unique_works_ids else total_works

    def pct(part: int, whole: int) -> float:
        return round((part / whole) * 100.0, 2) if whole > 0 else 0.0

    # Build enriched partner list sorted deterministically
    partners: list[dict[str, Any]] = []
    for pid, w_count in partner_works.items():
        meta = partner_meta.get(pid) or {}
        geo = meta.get("geo") or {}
        lat = geo.get("latitude")
        lon = geo.get("longitude")
        partners.append({
            "openalex_id": pid,
            "ror": meta.get("ror") or partner_rors.get(pid),
            "name": meta.get("display_name") or partner_names.get(pid) or pid,
            "country_code": str(meta.get("country_code") or partner_countries.get(pid) or "").upper() or None,
            "city": geo.get("city"),
            "lat": lat,
            "lon": lon,
            "shared_works": w_count,
            "shared_citations": partner_citations[pid],
        })
    partners.sort(key=lambda p: (-p["shared_works"], -p["shared_citations"], p["name"]))

    countries = [
        {
            "country_code": cc,
            "shared_works": country_works[cc],
            "shared_citations": country_citations[cc],
        }
        for cc in country_works
    ]
    countries.sort(key=lambda c: (-c["shared_works"], -c["shared_citations"], c["country_code"]))

    timeline = [
        {
            "year": yr,
            "works": stats["works"],
            "citations": stats["citations"],
            "doi_pct": pct(stats["doi"], stats["works"]),
            "orcid_pct": pct(stats["orcid"], stats["works"]),
            "oa_pct": pct(stats["oa"], stats["works"]),
        }
        for yr, stats in sorted(by_year.items())
    ]

    # Top noisy affiliation clusters (multiple raw strings collapsing to same normalized key)
    noisy_clusters = [
        {
            "normalized_key": key,
            "variant_count": len(variants),
            "occurrences": sum(raw_affiliation_counts[v] for v in variants),
            "examples": sorted(variants)[:5],
        }
        for key, variants in normalized_cluster_map.items()
        if len(variants) > 1
    ]
    noisy_clusters.sort(key=lambda c: (-c["variant_count"], -c["occurrences"], c["normalized_key"]))

    profile_works_count = institution.get("works_count")
    target_geo = institution.get("geo") or {}

    return {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "institution": {
            "name": institution.get("display_name"),
            "openalex_id": institution.get("id"),
            "ror": target_ror,
            "country_code": institution.get("country_code"),
            "city": target_geo.get("city"),
            "lat": target_geo.get("latitude"),
            "lon": target_geo.get("longitude"),
            "profile_works_count": profile_works_count,
            "profile_cited_by_count": institution.get("cited_by_count"),
        },
        "summary": {
            "works_strict_ror": dedup_total,
            "discrepancy_profile_vs_ror": compute_discrepancy(profile_works_count, dedup_total),
            "total_citations": total_citations,
            "with_doi": with_doi,
            "doi_pct": pct(with_doi, dedup_total),
            "with_orcid": with_orcid,
            "orcid_pct": pct(with_orcid, dedup_total),
            "open_access": is_oa_count,
            "oa_pct": pct(is_oa_count, dedup_total),
            "international_works": international_works,
            "international_pct": pct(international_works, dedup_total),
            "partner_institutions_count": len(partners),
            "partner_institutions_with_coords": sum(1 for p in partners if p["lat"] is not None and p["lon"] is not None),
            "partner_countries_count": len(countries),
            "target_unique_authors": len(target_unique_authors),
            "target_unique_authors_with_orcid": len(target_unique_authors_with_orcid),
            "target_authors_orcid_pct": pct(len(target_unique_authors_with_orcid), len(target_unique_authors)),
            "target_authorships": target_authorships,
            "target_authorships_orcid_pct": pct(target_authorships_with_orcid, target_authorships),
        },
        "affiliation_audit": {
            "unique_raw_strings": len(raw_affiliation_counts),
            "unique_normalized_keys": len(normalized_cluster_map),
            "collapsing_clusters_count": len(noisy_clusters),
            "top_raw_strings": [
                {"raw": s, "count": c}
                for s, c in raw_affiliation_counts.most_common(25)
            ],
            "top_noisy_clusters": noisy_clusters[:15],
        },
        "breakdowns": {
            "document_types": [{"type": k, "count": v} for k, v in doc_types.most_common(15)],
            "languages": [{"language": k, "count": v} for k, v in languages.most_common(10)],
            "oa_status": [{"status": k, "count": v} for k, v in oa_status_counts.most_common(10)],
            "primary_topics": [{"topic": k, "count": v} for k, v in topics.most_common(20)],
        },
        "timeline": timeline,
        "countries": countries,
        "partners": partners,
    }


def write_works_jsonl(works: list[dict[str, Any]], output_path: Path) -> None:
    """Write a clean compact JSONL snapshot (works-level flat schema)."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with output_path.open("w", encoding="utf-8") as fh:
        for w in works:
            oa = w.get("open_access") or {}
            record = {
                "openalex_id": extract_openalex_short_id(w.get("id")),
                "doi": w.get("doi"),
                "title": w.get("title"),
                "publication_year": w.get("publication_year"),
                "type": w.get("type"),
                "cited_by_count": int(w.get("cited_by_count") or 0),
                "is_oa": bool(oa.get("is_oa")),
                "oa_status": oa.get("oa_status"),
                "language": w.get("language"),
                "primary_topic": (w.get("primary_topic") or {}).get("display_name"),
                "authorship_count": len(w.get("authorships") or []),
            }
            fh.write(json.dumps(record, ensure_ascii=False) + "\n")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract and aggregate full OpenAlex corpus by ROR ID.")
    parser.add_argument("--ror", required=True, help="Official institution ROR ID (e.g. https://ror.org/03xyve152)")
    parser.add_argument("--output-json", required=True, help="Output path for Observatory aggregate JSON")
    parser.add_argument("--output-jsonl", default=None, help="Optional output path for clean works JSONL")
    parser.add_argument("--top-partners-enrich", type=int, default=250, help="Max top collaborating institutions to enrich with geo coordinates")
    parser.add_argument("--max-pages", type=int, default=None, help="Optional page limit for testing (200 works/page)")
    parser.add_argument("--mailto", default=None, help="Optional email for OpenAlex polite pool")
    args = parser.parse_args()

    try:
        print(f"1/4 Fetching institution profile for {args.ror}...", flush=True)
        inst = fetch_institution_profile(args.ror, mailto=args.mailto)
        print(f"    -> {inst.get('display_name')} ({inst.get('works_count')} profile works)", flush=True)

        print("2/4 Paginating works strictly by ROR...", flush=True)
        works = fetch_all_works_by_ror(args.ror, mailto=args.mailto, max_pages=args.max_pages)
        print(f"    -> Collected {len(works)} works.", flush=True)

        print("3/4 Computing baseline collaboration graph...", flush=True)
        prelim = aggregate_corpus(works, inst, partner_metadata={})
        top_partner_ids = [p["openalex_id"] for p in prelim["partners"][: args.top_partners_enrich]]
        print(f"    -> Enriching top {len(top_partner_ids)} partner institutions with lat/lon...", flush=True)
        partner_meta = fetch_institutions_metadata(top_partner_ids, mailto=args.mailto)

        print("4/4 Writing final observatory aggregate & corpus snapshot...", flush=True)
        final = aggregate_corpus(works, inst, partner_metadata=partner_meta)
        out_json = Path(args.output_json)
        out_json.parent.mkdir(parents=True, exist_ok=True)
        out_json.write_text(json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"    -> Saved aggregate JSON: {out_json}", flush=True)

        if args.output_jsonl:
            out_jsonl = Path(args.output_jsonl)
            write_works_jsonl(works, out_jsonl)
            print(f"    -> Saved works JSONL: {out_jsonl}", flush=True)

        s = final["summary"]
        print("\n=== SUMMARY ===")
        print(f"Strict ROR works        : {s['works_strict_ror']} (profile: {inst.get('works_count')}, gap: {s['discrepancy_profile_vs_ror']})")
        print(f"Total citations         : {s['total_citations']}")
        print(f"DOI coverage            : {s['doi_pct']}%")
        print(f"ORCID (>=1 author/work) : {s['orcid_pct']}%")
        print(f"Target authors w/ ORCID : {s['target_unique_authors_with_orcid']}/{s['target_unique_authors']} ({s['target_authors_orcid_pct']}%)")
        print(f"Open Access             : {s['oa_pct']}%")
        print(f"International collab    : {s['international_pct']}% ({s['partner_countries_count']} countries, {s['partner_institutions_count']} institutions)")
        print(f"Geo-enriched partners   : {s['partner_institutions_with_coords']}")
        print(f"Raw affiliation strings : {final['affiliation_audit']['unique_raw_strings']} unique")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
