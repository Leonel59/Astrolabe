#!/usr/bin/env python3
"""Astrolabe / Rosetta Resolve — Researcher Directory & ROR Gap Auditor.

Zero external dependencies (Python 3.10+ stdlib only).
1. Builds researcher-level profiles for authors affiliated with a target ROR ID
   (works, citations, ORCID status, active years, top topics, recent DOIs).
2. Flags candidate duplicate author profiles using normalized-name folding.
3. Audits the exact set difference between OpenAlex institution-ID works
   and strict ROR-filtered works (explaining the 'missing works' gap).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.parse
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

# Allow running both as script and imported by unit tests
sys.path.insert(0, str(Path(__file__).resolve().parent))
from extract_corpus import (  # noqa: E402
    OPENALEX_BASE,
    extract_openalex_short_id,
    fetch_institution_profile,
    http_get_json,
    normalize_affiliation_key,
    normalize_ror,
)

RESEARCHER_WORKS_SELECT = ",".join([
    "id",
    "doi",
    "title",
    "publication_year",
    "type",
    "cited_by_count",
    "open_access",
    "primary_topic",
    "authorships",
])

GAP_WORKS_SELECT = ",".join([
    "id",
    "doi",
    "title",
    "publication_year",
    "type",
    "cited_by_count",
    "authorships",
])


def fetch_works_by_filter(
    filter_expr: str,
    select: str = RESEARCHER_WORKS_SELECT,
    mailto: str | None = None,
    per_page: int = 200,
    max_pages: int | None = None,
    sleep_seconds: float = 0.06,
    label: str = "works",
) -> tuple[list[dict[str, Any]], int]:
    """Paginate through OpenAlex works matching filter_expr using page=1..N."""
    works: list[dict[str, Any]] = []
    page = 1
    total = 0
    max_standard_pages = max(1, 10000 // per_page)

    while page <= max_standard_pages:
        if max_pages is not None and page > max_pages:
            break
        url = (
            f"{OPENALEX_BASE}/works"
            f"?filter={urllib.parse.quote(filter_expr, safe=':,|')}"
            f"&select={select}"
            f"&per-page={per_page}"
            f"&page={page}"
        )
        payload = http_get_json(url, mailto=mailto)
        meta = payload.get("meta") or {}
        if isinstance(meta.get("count"), int):
            total = meta["count"]
        batch = payload.get("results") or []
        works.extend(batch)
        print(f"  [{label} page {page:02d}] +{len(batch):3d} (total: {len(works)}/{total})", flush=True)
        if not batch or len(batch) < per_page:
            break
        if total and page * per_page >= total:
            break
        page += 1
        if sleep_seconds > 0:
            time.sleep(sleep_seconds)

    return works, total


def is_target_affiliation(inst: dict[str, Any], target_short_id: str, target_ror: str) -> bool:
    inst_sid = extract_openalex_short_id(inst.get("id"))
    raw_ror = inst.get("ror") or ""
    inst_ror = normalize_ror(raw_ror) if raw_ror else ""
    return (bool(inst_sid) and inst_sid == target_short_id) or (bool(inst_ror) and inst_ror == target_ror)


def build_researchers_directory(
    works: list[dict[str, Any]],
    institution: dict[str, Any],
    max_recent_works: int = 3,
) -> dict[str, Any]:
    """Aggregate researcher-level profiles strictly for authors affiliated with target institution."""
    target_ror = normalize_ror(institution.get("ror") or "")
    target_short_id = extract_openalex_short_id(institution.get("id"))
    target_country = str(institution.get("country_code") or "").upper()

    seen_works: set[str] = set()
    authors: dict[str, dict[str, Any]] = {}

    for w in works:
        wid = extract_openalex_short_id(w.get("id"))
        if wid:
            if wid in seen_works:
                continue
            seen_works.add(wid)

        year = w.get("publication_year")
        cites = int(w.get("cited_by_count") or 0)
        is_oa = bool((w.get("open_access") or {}).get("is_oa"))
        topic = (w.get("primary_topic") or {}).get("display_name")
        doi = (w.get("doi") or "").strip() or None
        title = (w.get("title") or "").strip() or None
        authorships = w.get("authorships") or []

        # Check if work has international co-authorship
        has_intl = False
        for auth in authorships:
            for inst in auth.get("institutions") or []:
                cc = str(inst.get("country_code") or "").upper()
                if cc and target_country and cc != target_country:
                    has_intl = True
                    break
            if has_intl:
                break

        # Track unique target authors on THIS work (prevent double-counting)
        work_target_aids: set[str] = set()
        for auth in authorships:
            insts = auth.get("institutions") or []
            if not any(is_target_affiliation(inst, target_short_id, target_ror) for inst in insts):
                continue
            author_obj = auth.get("author") or {}
            aid = extract_openalex_short_id(author_obj.get("id"))
            if not aid or aid in work_target_aids:
                continue
            work_target_aids.add(aid)

            name = (author_obj.get("display_name") or "").strip() or aid
            orcid = (author_obj.get("orcid") or "").strip() or None

            rec = authors.get(aid)
            if rec is None:
                rec = {
                    "openalex_id": aid,
                    "display_name": name,
                    "orcid": orcid,
                    "works_count": 0,
                    "cited_by_count": 0,
                    "oa_works": 0,
                    "international_works": 0,
                    "first_year": None,
                    "last_year": None,
                    "topics": Counter(),
                    "recent_works": [],
                }
                authors[aid] = rec
            elif orcid and not rec["orcid"]:
                rec["orcid"] = orcid

            rec["works_count"] += 1
            rec["cited_by_count"] += cites
            if is_oa:
                rec["oa_works"] += 1
            if has_intl:
                rec["international_works"] += 1
            if isinstance(year, int):
                if rec["first_year"] is None or year < rec["first_year"]:
                    rec["first_year"] = year
                if rec["last_year"] is None or year > rec["last_year"]:
                    rec["last_year"] = year
            if topic:
                rec["topics"][topic] += 1
            if title:
                rec["recent_works"].append({
                    "openalex_id": wid,
                    "title": title,
                    "year": year,
                    "doi": doi,
                    "cited_by_count": cites,
                })

    # Finalize serializable list sorted by works_count desc, cited_by_count desc, name asc
    researcher_list: list[dict[str, Any]] = []
    name_groups: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for rec in authors.values():
        sorted_recent = sorted(
            rec["recent_works"],
            key=lambda rw: (rw["year"] if isinstance(rw["year"], int) else -1, rw["cited_by_count"]),
            reverse=True,
        )[:max_recent_works]

        entry = {
            "openalex_id": rec["openalex_id"],
            "display_name": rec["display_name"],
            "orcid": rec["orcid"],
            "orcid_verified": rec["orcid"] is not None,
            "works_count": rec["works_count"],
            "cited_by_count": rec["cited_by_count"],
            "oa_works": rec["oa_works"],
            "international_works": rec["international_works"],
            "first_year": rec["first_year"],
            "last_year": rec["last_year"],
            "top_topics": [t for t, _ in rec["topics"].most_common(3)],
            "recent_works": sorted_recent,
        }
        researcher_list.append(entry)

        norm_name = normalize_affiliation_key(entry["display_name"])
        if norm_name:
            name_groups[norm_name].append({
                "openalex_id": entry["openalex_id"],
                "display_name": entry["display_name"],
                "orcid": entry["orcid"],
                "works_count": entry["works_count"],
                "cited_by_count": entry["cited_by_count"],
            })

    researcher_list.sort(key=lambda r: (-r["works_count"], -r["cited_by_count"], r["display_name"]))

    # Candidate duplicate authors (identical normalized names, >1 OpenAlex ID)
    duplicate_clusters = [
        {
            "normalized_name": norm_name,
            "profile_count": len(profiles),
            "combined_works": sum(p["works_count"] for p in profiles),
            "has_orcid_conflict": sum(1 for p in profiles if p["orcid"]) > 1,
            "profiles": sorted(profiles, key=lambda p: (-p["works_count"], p["openalex_id"])),
        }
        for norm_name, profiles in name_groups.items()
        if len(profiles) > 1
    ]
    duplicate_clusters.sort(key=lambda c: (-c["profile_count"], -c["combined_works"], c["normalized_name"]))

    verified_count = sum(1 for r in researcher_list if r["orcid_verified"])
    total_count = len(researcher_list)

    return {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "institution": {
            "name": institution.get("display_name"),
            "openalex_id": institution.get("id"),
            "ror": target_ror,
        },
        "summary": {
            "total_researchers": total_count,
            "with_orcid": verified_count,
            "missing_orcid": total_count - verified_count,
            "orcid_pct": round((verified_count / total_count) * 100.0, 2) if total_count else 0.0,
            "candidate_duplicate_clusters": len(duplicate_clusters),
            "profiles_in_duplicate_clusters": sum(c["profile_count"] for c in duplicate_clusters),
        },
        "candidate_duplicates": duplicate_clusters[:100],
        "researchers": researcher_list,
    }


def compute_ror_gap_audit(
    id_works: list[dict[str, Any]],
    ror_works: list[dict[str, Any]],
    institution: dict[str, Any],
) -> dict[str, Any]:
    """Compare works retrieved by OpenAlex institution ID vs strict ROR filter."""
    target_short_id = extract_openalex_short_id(institution.get("id"))
    target_ror = normalize_ror(institution.get("ror") or "")

    id_map = {extract_openalex_short_id(w.get("id")): w for w in id_works if extract_openalex_short_id(w.get("id"))}
    ror_map = {extract_openalex_short_id(w.get("id")): w for w in ror_works if extract_openalex_short_id(w.get("id"))}

    only_in_id_ids = sorted(set(id_map) - set(ror_map))
    only_in_ror_ids = sorted(set(ror_map) - set(id_map))

    by_year: Counter[str] = Counter()
    by_type: Counter[str] = Counter()
    missing_ror_on_target = 0
    has_doi = 0
    total_gap_citations = 0
    gap_samples: list[dict[str, Any]] = []

    for wid in only_in_id_ids:
        w = id_map[wid]
        yr = w.get("publication_year")
        by_year[str(yr) if yr is not None else "unknown"] += 1
        by_type[str(w.get("type") or "unknown")] += 1
        cites = int(w.get("cited_by_count") or 0)
        total_gap_citations += cites
        doi = (w.get("doi") or "").strip() or None
        if doi:
            has_doi += 1

        # Inspect why target institution was matched by ID but not by ROR
        target_matched_without_ror = False
        sample_raw_aff = None
        for auth in w.get("authorships") or []:
            for inst in auth.get("institutions") or []:
                sid = extract_openalex_short_id(inst.get("id"))
                ror = (inst.get("ror") or "").strip()
                if sid == target_short_id and not ror:
                    target_matched_without_ror = True
                    raws = auth.get("raw_affiliation_strings") or []
                    if raws:
                        sample_raw_aff = " ".join(str(raws[0]).split())
        if target_matched_without_ror:
            missing_ror_on_target += 1

        gap_samples.append({
            "openalex_id": wid,
            "doi": doi,
            "title": w.get("title"),
            "publication_year": yr,
            "type": w.get("type"),
            "cited_by_count": cites,
            "target_missing_ror_field": target_matched_without_ror,
            "sample_raw_affiliation": sample_raw_aff,
        })

    gap_samples.sort(key=lambda g: (-g["cited_by_count"], -(g["publication_year"] or 0), g["openalex_id"]))

    return {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "institution": {
            "name": institution.get("display_name"),
            "openalex_id": institution.get("id"),
            "ror": target_ror,
            "profile_works_count": institution.get("works_count"),
        },
        "summary": {
            "works_by_openalex_id": len(id_map),
            "works_by_strict_ror": len(ror_map),
            "only_in_openalex_id": len(only_in_id_ids),
            "only_in_strict_ror": len(only_in_ror_ids),
            "gap_total_citations": total_gap_citations,
            "gap_with_doi": has_doi,
            "gap_missing_ror_on_target": missing_ror_on_target,
        },
        "by_year": dict(sorted(by_year.items())),
        "by_type": [{"type": k, "count": v} for k, v in by_type.most_common()],
        "gap_works": gap_samples,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Build Astrolabe researchers directory & ROR gap audit.")
    parser.add_argument("--ror", required=True, help="Official institution ROR ID")
    parser.add_argument("--output-researchers", required=True, help="Output JSON path for researchers directory")
    parser.add_argument("--output-gap", required=True, help="Output JSON path for ROR gap audit")
    parser.add_argument("--mailto", default=None, help="Optional email for OpenAlex polite pool")
    parser.add_argument("--max-pages", type=int, default=None, help="Optional page cap for quick tests")
    args = parser.parse_args()

    try:
        canonical_ror = normalize_ror(args.ror)
        print(f"1/3 Fetching institution profile for {canonical_ror}...", flush=True)
        inst = fetch_institution_profile(canonical_ror, mailto=args.mailto)
        inst_sid = extract_openalex_short_id(inst.get("id"))
        print(f"    -> {inst.get('display_name')} ({inst_sid}, profile works={inst.get('works_count')})", flush=True)

        print("2/3 Fetching works by strict ROR filter...", flush=True)
        ror_works, ror_total = fetch_works_by_filter(
            f"authorships.institutions.ror:{canonical_ror}",
            select=RESEARCHER_WORKS_SELECT,
            mailto=args.mailto,
            max_pages=args.max_pages,
            label="ROR",
        )
        print(f"    -> Collected {len(ror_works)}/{ror_total} strict-ROR works.", flush=True)

        print("3/3 Fetching works by OpenAlex Institution ID (for exact gap diff)...", flush=True)
        id_works, id_total = fetch_works_by_filter(
            f"authorships.institutions.id:{inst_sid}",
            select=GAP_WORKS_SELECT,
            mailto=args.mailto,
            max_pages=args.max_pages,
            label="ID",
        )
        print(f"    -> Collected {len(id_works)}/{id_total} institution-ID works.", flush=True)

        researchers = build_researchers_directory(ror_works, inst)
        gap_audit = compute_ror_gap_audit(id_works, ror_works, inst)

        out_r = Path(args.output_researchers)
        out_r.parent.mkdir(parents=True, exist_ok=True)
        out_r.write_text(json.dumps(researchers, indent=2, ensure_ascii=False), encoding="utf-8")

        out_g = Path(args.output_gap)
        out_g.parent.mkdir(parents=True, exist_ok=True)
        out_g.write_text(json.dumps(gap_audit, indent=2, ensure_ascii=False), encoding="utf-8")

        rs = researchers["summary"]
        gs = gap_audit["summary"]
        print("\n=== RESEARCHERS SUMMARY ===")
        print(f"Total target researchers      : {rs['total_researchers']}")
        print(f"With ORCID                    : {rs['with_orcid']} ({rs['orcid_pct']}%)")
        print(f"Missing ORCID                 : {rs['missing_orcid']}")
        print(f"Candidate duplicate clusters  : {rs['candidate_duplicate_clusters']} ({rs['profiles_in_duplicate_clusters']} profiles)")
        print("\n=== ROR GAP AUDIT SUMMARY ===")
        print(f"Works by OpenAlex ID          : {gs['works_by_openalex_id']}")
        print(f"Works by strict ROR           : {gs['works_by_strict_ror']}")
        print(f"Only in OpenAlex ID (gap)     : {gs['only_in_openalex_id']}")
        print(f"Only in strict ROR            : {gs['only_in_strict_ror']}")
        print(f"Gap citations                 : {gs['gap_total_citations']}")
        print(f"Gap works with DOI            : {gs['gap_with_doi']}")
        print(f"Gap missing ROR on target     : {gs['gap_missing_ror_on_target']}")
        return 0
    except Exception as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
