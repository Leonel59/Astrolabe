#!/usr/bin/env python3
"""Astrolabe — Independent Crossref Validation & Regional ORCID Mirage Audit.

Zero external dependencies (Python 3.10+ stdlib only).
1. Measures the "ORCID Mirage" (work-level ORCID visibility driven by any
   co-author vs. actual unique local target-ROR authors carrying an ORCID)
   on deterministic stratified samples (OpenAlex `sample` seed=42) across
   flagship Central American universities.
2. Independently cross-validates a reproducible random sample (seed=42) of
   UNAH DOI-bearing works from `corpus/processed/unah_works.jsonl` against
   the public Crossref REST API (`api.crossref.org/works/{doi}`).
"""

from __future__ import annotations

import argparse
import json
import random
import re
import statistics
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

OPENALEX_BASE = "https://api.openalex.org"
CROSSREF_BASE = "https://api.crossref.org/works"

REGIONAL_ORCID_TARGETS: list[tuple[str, str, str]] = [
    ("HN", "03xyve152", "UNAH (Honduras)"),
    ("SV", "03sbpft28", "University of El Salvador"),
    ("SV", "02bhgkk43", "UCA El Salvador"),
    ("NI", "04084tn63", "UNAN-Managua"),
    ("CR", "02yzgww51", "Universidad de Costa Rica"),
    ("GT", "01b4w2923", "USAC Guatemala"),
]


def _http_get(url: str, mailto: str | None = None, timeout: int = 25) -> dict[str, Any]:
    ua = f"Astrolabe-Validation/1.0 (mailto:{mailto})" if mailto else "Astrolabe-Validation/1.0"
    req = urllib.request.Request(url, headers={"User-Agent": ua, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _clean_doi(doi: str | None) -> str:
    if not doi:
        return ""
    d = doi.strip()
    for prefix in ("https://doi.org/", "http://doi.org/", "https://dx.doi.org/", "http://dx.doi.org/", "doi:"):
        if d.lower().startswith(prefix):
            d = d[len(prefix):]
    return d.strip().lower()


def _norm_title(title: str | None) -> str:
    if not title:
        return ""
    return re.sub(r"[^a-z0-9]+", " ", title.lower()).strip()


def _token_jaccard(a: str, b: str) -> float:
    sa, sb = set(a.split()), set(b.split())
    if not sa or not sb:
        return 0.0
    return len(sa & sb) / len(sa | sb)


def audit_orcid_mirage_for_ror(
    ror_code: str,
    label: str,
    country_code: str,
    *,
    sample_size: int = 200,
    seed: int = 42,
    mailto: str | None = None,
    delay_sec: float = 0.2,
) -> dict[str, Any]:
    """Compute work-level ORCID vs local unique-author ORCID on a seeded OpenAlex sample."""
    ror_full = f"https://ror.org/{ror_code}"
    params = {
        "filter": f"authorships.institutions.ror:{ror_code}",
        "sample": str(sample_size),
        "seed": str(seed),
        "per-page": str(min(sample_size, 200)),
        "select": "id,publication_year,type,doi,authorships",
    }
    if mailto:
        params["mailto"] = mailto
    url = f"{OPENALEX_BASE}/works?{urllib.parse.urlencode(params)}"
    data = _http_get(url, mailto=mailto)
    results = data.get("results", [])
    time.sleep(delay_sec)

    n = len(results)
    works_any_orcid = 0
    works_local_orcid = 0
    works_with_doi = 0
    works_dissertation = 0
    local_authors: dict[str, bool] = {}  # author_key -> has_orcid
    local_authorships = 0
    local_authorships_orcid = 0

    for w in results:
        if w.get("doi"):
            works_with_doi += 1
        if (w.get("type") or "").endswith("dissertation"):
            works_dissertation += 1
        any_orcid = False
        local_orcid_in_work = False
        for a in w.get("authorships") or []:
            author = a.get("author") or {}
            a_orcid = bool(author.get("orcid"))
            if a_orcid:
                any_orcid = True
            insts = a.get("institutions") or []
            is_local = any(((i.get("ror") or "").rstrip("/").lower() == ror_full.lower()) for i in insts)
            if is_local:
                local_authorships += 1
                if a_orcid:
                    local_authorships_orcid += 1
                    local_orcid_in_work = True
                akey = author.get("id") or (author.get("display_name") or "").strip().lower()
                if akey:
                    local_authors[akey] = local_authors.get(akey, False) or a_orcid
        if any_orcid:
            works_any_orcid += 1
        if local_orcid_in_work:
            works_local_orcid += 1

    unique_local = len(local_authors)
    unique_local_orcid = sum(1 for v in local_authors.values() if v)
    work_any_pct = round((works_any_orcid / n) * 100.0, 2) if n else 0.0
    work_local_pct = round((works_local_orcid / n) * 100.0, 2) if n else 0.0
    local_author_pct = round((unique_local_orcid / unique_local) * 100.0, 2) if unique_local else 0.0
    local_authorship_pct = round((local_authorships_orcid / local_authorships) * 100.0, 2) if local_authorships else 0.0

    return {
        "country_code": country_code,
        "ror_code": ror_code,
        "label": label,
        "sample_works": n,
        "sample_seed": seed,
        "works_with_doi_pct": round((works_with_doi / n) * 100.0, 2) if n else 0.0,
        "works_dissertation_pct": round((works_dissertation / n) * 100.0, 2) if n else 0.0,
        "works_any_orcid_pct": work_any_pct,
        "works_local_orcid_pct": work_local_pct,
        "unique_local_authors": unique_local,
        "unique_local_authors_with_orcid": unique_local_orcid,
        "local_author_orcid_pct": local_author_pct,
        "local_authorship_orcid_pct": local_authorship_pct,
        "orcid_mirage_gap_pp": round(work_any_pct - local_author_pct, 2),
    }


def _crossref_year(msg: dict[str, Any]) -> int | None:
    for field in ("published-print", "published-online", "issued", "created"):
        parts = (msg.get(field) or {}).get("date-parts")
        if parts and parts[0] and isinstance(parts[0][0], int):
            return parts[0][0]
    return None


def _crossref_has_orcid(msg: dict[str, Any]) -> bool:
    for a in msg.get("author") or []:
        if a.get("ORCID"):
            return True
    return False


def _type_family(oa_type: str | None, cr_type: str | None) -> bool:
    oa = (oa_type or "").lower()
    cr = (cr_type or "").lower()
    if oa in ("article", "review") and cr in ("journal-article",):
        return True
    if oa == "conference-paper" and cr in ("proceedings-article",):
        return True
    if oa == "book-chapter" and cr in ("book-chapter",):
        return True
    if oa == "book" and cr in ("book", "monograph", "edited-book"):
        return True
    if oa == "preprint" and cr in ("posted-content",):
        return True
    if oa == "dissertation" and cr in ("dissertation",):
        return True
    if oa == "dataset" and cr in ("dataset",):
        return True
    return oa == cr


def validate_crossref_sample(
    jsonl_path: Path,
    *,
    sample_size: int = 40,
    seed: int = 42,
    mailto: str | None = None,
    delay_sec: float = 0.2,
) -> dict[str, Any]:
    """Cross-validate a seeded random sample of UNAH DOIs against Crossref REST API."""
    rows: list[dict[str, Any]] = []
    with jsonl_path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            w = json.loads(line)
            doi = _clean_doi(w.get("doi"))
            if doi and not doi.startswith("10.5281/zenodo."):
                rows.append(w)

    rng = random.Random(seed)
    picked = rng.sample(rows, min(sample_size, len(rows)))

    resolved = 0
    not_found = 0
    year_exact = 0
    year_within_1 = 0
    type_match = 0
    title_high_sim = 0
    cite_diffs: list[int] = []
    oa_higher_cites = 0
    cr_higher_cites = 0
    equal_cites = 0
    oa_cites_list: list[int] = []
    cr_cites_list: list[int] = []
    orcid_cr_true = 0
    details: list[dict[str, Any]] = []

    for w in picked:
        doi = _clean_doi(w.get("doi"))
        oa_year = w.get("publication_year")
        oa_type = w.get("type")
        oa_title = w.get("title") or ""
        oa_cites = int(w.get("cited_by_count") or 0)
        url = f"{CROSSREF_BASE}/{urllib.parse.quote(doi, safe='')}"
        try:
            resp = _http_get(url, mailto=mailto, timeout=20)
            msg = resp.get("message") or {}
            resolved += 1
            cr_year = _crossref_year(msg)
            cr_type = msg.get("type")
            cr_title = ((msg.get("title") or [""])[0]) or ""
            cr_cites = int(msg.get("is-referenced-by-count") or 0)
            cr_orcid = _crossref_has_orcid(msg)
            if cr_orcid:
                orcid_cr_true += 1

            sim = _token_jaccard(_norm_title(oa_title), _norm_title(cr_title))
            if sim >= 0.75:
                title_high_sim += 1
            if oa_year is not None and cr_year is not None:
                if oa_year == cr_year:
                    year_exact += 1
                if abs(oa_year - cr_year) <= 1:
                    year_within_1 += 1
            if _type_family(oa_type, cr_type):
                type_match += 1

            diff = oa_cites - cr_cites
            cite_diffs.append(diff)
            oa_cites_list.append(oa_cites)
            cr_cites_list.append(cr_cites)
            if diff > 0:
                oa_higher_cites += 1
            elif diff < 0:
                cr_higher_cites += 1
            else:
                equal_cites += 1

            details.append({
                "doi": doi,
                "status": "resolved",
                "oa_year": oa_year,
                "cr_year": cr_year,
                "oa_type": oa_type,
                "cr_type": cr_type,
                "title_jaccard": round(sim, 3),
                "oa_cites": oa_cites,
                "cr_cites": cr_cites,
                "cite_diff_oa_minus_cr": diff,
                "cr_has_orcid": cr_orcid,
            })
        except urllib.error.HTTPError as e:
            not_found += 1
            details.append({"doi": doi, "status": f"http_{e.code}"})
        except Exception as e:  # noqa: BLE001
            not_found += 1
            details.append({"doi": doi, "status": f"err:{type(e).__name__}"})
        time.sleep(delay_sec)

    return {
        "sample_pool_non_zenodo_dois": len(rows),
        "sample_size": len(picked),
        "seed": seed,
        "resolved_in_crossref": resolved,
        "not_found_or_error": not_found,
        "resolution_rate_pct": round((resolved / len(picked)) * 100.0, 2) if picked else 0.0,
        "year_exact_match": year_exact,
        "year_exact_match_pct": round((year_exact / resolved) * 100.0, 2) if resolved else 0.0,
        "year_within_1_match": year_within_1,
        "year_within_1_pct": round((year_within_1 / resolved) * 100.0, 2) if resolved else 0.0,
        "type_family_match": type_match,
        "type_family_match_pct": round((type_match / resolved) * 100.0, 2) if resolved else 0.0,
        "title_jaccard_ge_075": title_high_sim,
        "title_match_pct": round((title_high_sim / resolved) * 100.0, 2) if resolved else 0.0,
        "crossref_any_orcid_count": orcid_cr_true,
        "crossref_any_orcid_pct": round((orcid_cr_true / resolved) * 100.0, 2) if resolved else 0.0,
        "sum_oa_cites_sample": sum(oa_cites_list),
        "sum_cr_cites_sample": sum(cr_cites_list),
        "median_cite_diff_oa_minus_cr": statistics.median(cite_diffs) if cite_diffs else 0,
        "oa_higher_cites_count": oa_higher_cites,
        "cr_higher_cites_count": cr_higher_cites,
        "equal_cites_count": equal_cites,
        "details": details,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Crossref cross-validation and regional ORCID Mirage audit.")
    parser.add_argument("--jsonl", type=Path, default=Path("corpus/processed/unah_works.jsonl"))
    parser.add_argument("--orcid-sample", type=int, default=200)
    parser.add_argument("--crossref-sample", type=int, default=40)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--mailto", default=None)
    parser.add_argument("--output", type=Path, default=Path("observatory/data/crossref_orcid_audit.json"))
    args = parser.parse_args(argv)

    print("=== A. Regional ORCID Mirage Audit (OpenAlex seeded sample) ===", flush=True)
    orcid_rows: list[dict[str, Any]] = []
    for cc, ror, label in REGIONAL_ORCID_TARGETS:
        try:
            row = audit_orcid_mirage_for_ror(
                ror, label, cc, sample_size=args.orcid_sample, seed=args.seed, mailto=args.mailto
            )
            orcid_rows.append(row)
            print(
                f"  {cc} | {label}: work_any_ORCID={row['works_any_orcid_pct']}% | "
                f"local_author_ORCID={row['local_author_orcid_pct']}% | "
                f"MIRAGE={row['orcid_mirage_gap_pp']:+.2f} pp "
                f"(local_authors={row['unique_local_authors']}, diss={row['works_dissertation_pct']}%)",
                flush=True,
            )
        except Exception as exc:  # noqa: BLE001
            print(f"  !! FAILED {label}: {exc}", file=sys.stderr, flush=True)

    print(f"\n=== B. Crossref Cross-Validation (UNAH sample n={args.crossref_sample}) ===", flush=True)
    cr = validate_crossref_sample(
        args.jsonl, sample_size=args.crossref_sample, seed=args.seed, mailto=args.mailto
    )
    print(
        f"  Resolved: {cr['resolved_in_crossref']}/{cr['sample_size']} ({cr['resolution_rate_pct']}%) | "
        f"Year exact: {cr['year_exact_match_pct']}% | Type match: {cr['type_family_match_pct']}% | "
        f"Title match: {cr['title_match_pct']}% | Crossref ORCID: {cr['crossref_any_orcid_pct']}% | "
        f"OA cites={cr['sum_oa_cites_sample']} vs CR cites={cr['sum_cr_cites_sample']}",
        flush=True,
    )

    out = {
        "schema_version": "0.1.0",
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "seed": args.seed,
        "regional_orcid_mirage": orcid_rows,
        "crossref_validation_unah": cr,
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"\nSaved to {args.output}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
