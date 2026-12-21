#!/usr/bin/env python3
"""Astrolabe — Verified Official Logo Fetcher (Wikidata P154/P94 + OpenAlex).

Zero external dependencies (Python 3.10+ stdlib only).
Never scrapes random sites or accepts campus building photos.
Only saves logos explicitly declared as:
  - Wikidata P154 (logo image) or P94 (coat of arms image), OR
  - OpenAlex Wikimedia Commons image_url whose filename clearly denotes a logo/seal/escudo.
Preserves manually verified local overrides (e.g. assets/unah-logo.png).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

OPENALEX_BASE = "https://api.openalex.org"
WIKIDATA_API = "https://www.wikidata.org/w/api.php"
USER_AGENT = "Astrolabe/0.1 (https://github.com/Leonel59/Astrolabe; open-science-bot)"

LOGO_HINT_RE = re.compile(r"(logo|escudo|seal|emblem|emblema|firma|insignia|crest|coat[_\s-]*of[_\s-]*arms|wordmark|sello)", re.I)
BAD_HINT_RE = re.compile(r"(edificio|building|campus|fachada|rectoria|entrada|plaza|biblioteca|estadio|facade|aerial|panoram|photo|foto|gate|hall|statue|monument)", re.I)
ALLOWED_EXTS = {".png", ".svg", ".jpg", ".jpeg", ".webp"}


def extract_commons_filename(url: str | None) -> str | None:
    if not url:
        return None
    if "Special:Redirect/file/" in url:
        part = url.split("Special:Redirect/file/", 1)[1].split("&", 1)[0]
        return urllib.parse.unquote(part).strip()
    if "upload.wikimedia.org" in url:
        return urllib.parse.unquote(url.rstrip("/").split("/")[-1]).strip()
    return None


def is_likely_logo_filename(filename: str | None, from_wikidata_logo_prop: bool = False) -> bool:
    """Strict filter preventing campus photos from ever being treated as university logos."""
    if not filename:
        return False
    lower = filename.lower()
    ext = Path(lower).suffix
    if ext not in ALLOWED_EXTS:
        return False
    if BAD_HINT_RE.search(lower):
        return False
    if from_wikidata_logo_prop:
        return True
    return bool(LOGO_HINT_RE.search(lower))


def extract_qid(wikidata_url: str | None) -> str | None:
    if not wikidata_url:
        return None
    m = re.search(r"(Q\d+)", wikidata_url)
    return m.group(1) if m else None


def fetch_json(url: str, timeout: int = 25) -> dict[str, Any]:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def fetch_openalex_image_meta(ror_urls: list[str], chunk_size: int = 50) -> dict[str, dict[str, str | None]]:
    out: dict[str, dict[str, str | None]] = {}
    for i in range(0, len(ror_urls), chunk_size):
        chunk = ror_urls[i : i + chunk_size]
        flt = "ror:" + "|".join(chunk)
        url = f"{OPENALEX_BASE}/institutions?filter={urllib.parse.quote(flt, safe=':|/')}&select=ror,image_url,ids&per-page={chunk_size}"
        data = fetch_json(url)
        for row in data.get("results") or []:
            ror = (row.get("ror") or "").strip()
            if not ror:
                continue
            out[ror] = {
                "image_url": row.get("image_url"),
                "qid": extract_qid((row.get("ids") or {}).get("wikidata")),
            }
        time.sleep(0.1)
    return out


def fetch_wikidata_logos(qids: list[str], chunk_size: int = 50) -> dict[str, str]:
    """Return mapping QID -> Wikimedia Commons filename from P154 (logo) or P94 (coat of arms)."""
    result: dict[str, str] = {}
    unique_qids = sorted(set(qids))
    for i in range(0, len(unique_qids), chunk_size):
        chunk = unique_qids[i : i + chunk_size]
        params = urllib.parse.urlencode({
            "action": "wbgetentities",
            "ids": "|".join(chunk),
            "props": "claims",
            "format": "json",
        })
        try:
            data = fetch_json(f"{WIKIDATA_API}?{params}")
        except Exception:
            continue
        for qid, ent in (data.get("entities") or {}).items():
            claims = ent.get("claims") or {}
            # Prefer P154 (logo image), fallback to P94 (coat of arms)
            for prop in ("P154", "P94"):
                arr = claims.get(prop) or []
                if arr:
                    val = ((arr[0].get("mainsnak") or {}).get("datavalue") or {}).get("value")
                    if isinstance(val, str) and is_likely_logo_filename(val, from_wikidata_logo_prop=True):
                        result[qid] = val
                        break
        time.sleep(0.12)
    return result


def download_commons_file(filename: str, dest_base: Path, max_width: int = 360) -> Path | None:
    """Download logo from Wikimedia Commons; request PNG thumb for raster/SVG when possible."""
    ext = Path(filename.lower()).suffix
    encoded = urllib.parse.quote(filename.replace(" ", "_"))
    # Request clean PNG thumbnail for SVGs/large PNGs/JPGs so files are crisp and tiny
    url = f"https://commons.wikimedia.org/w/index.php?title=Special:Redirect/file/{encoded}"
    if ext == ".svg":
        # Keep vector SVG directly — razor crisp, tiny, zero rasterization loss!
        dest = dest_base.with_suffix(".svg")
    else:
        url += f"&width={max_width}"
        dest = dest_base.with_suffix(".png" if ext == ".png" else ".jpg")

    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=25) as resp:
            ctype = (resp.headers.get("Content-Type") or "").lower()
            blob = resp.read()
            if len(blob) < 400 or len(blob) > 2_500_000:
                return None
            if "html" in ctype:
                return None
            # Pick accurate extension if Commons converted format
            if "svg" in ctype:
                dest = dest_base.with_suffix(".svg")
            elif "png" in ctype:
                dest = dest_base.with_suffix(".png")
            elif "jpeg" in ctype or "jpg" in ctype:
                dest = dest_base.with_suffix(".jpg")
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(blob)
            return dest
    except Exception:
        return None


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch verified official university logos for Astrolabe.")
    parser.add_argument("--catalog", required=True, help="Path to central_america_institutions.json")
    parser.add_argument("--logos-dir", required=True, help="Directory to store logos (e.g. assets/logos)")
    parser.add_argument("--limit", type=int, default=160, help="Max top institutions to check")
    args = parser.parse_args()

    catalog_path = Path(args.catalog)
    logos_dir = Path(args.logos_dir)
    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    insts = catalog["institutions"][: args.limit]

    to_lookup = [u for u in insts if not u.get("logo_asset")]
    print(f"Checking {len(to_lookup)} institutions (skipping {len(insts) - len(to_lookup)} already verified local logos)...", flush=True)

    oa_meta = fetch_openalex_image_meta([u["ror"] for u in to_lookup])
    qids = [v["qid"] for v in oa_meta.values() if v.get("qid")]
    print(f"  -> Found {len(qids)} Wikidata IDs; querying P154 (logo) / P94 (coat of arms)...", flush=True)
    wd_logos = fetch_wikidata_logos(qids)
    print(f"  -> Found {len(wd_logos)} verified Wikidata logo/crest claims.", flush=True)

    downloaded = 0
    for u in to_lookup:
        meta = oa_meta.get(u["ror"]) or {}
        qid = meta.get("qid")
        filename = None
        source = None

        if qid and qid in wd_logos:
            filename = wd_logos[qid]
            source = "wikidata"
        else:
            cand = extract_commons_filename(meta.get("image_url"))
            if is_likely_logo_filename(cand, from_wikidata_logo_prop=False):
                filename = cand
                source = "openalex"

        if not filename:
            continue

        dest = download_commons_file(filename, logos_dir / u["ror_code"])
        if dest is not None:
            rel_path = f"../assets/logos/{dest.name}"
            u["logo_asset"] = rel_path
            downloaded += 1
            print(f"  [OK:{source:8s}] {u['country_code']} {u['ror_code']} -> {dest.name} ({u['name'][:42]})", flush=True)
        time.sleep(0.12)

    catalog["summary"]["with_official_logo"] = sum(1 for x in catalog["institutions"] if x.get("logo_asset"))
    catalog_path.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"\nDONE! Downloaded {downloaded} new verified logos. Total institutions with official logo: {catalog['summary']['with_official_logo']}/{len(catalog['institutions'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
