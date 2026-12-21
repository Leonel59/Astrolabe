# Astrolabe Roadmap

A 3-phase plan turning open scholarly metadata into citable software, a citable dataset, and a flagship interactive observatory.

---

## Phase 1 — Discovery & Rosetta Resolve (Foundation)
- [ ] Confirm official `ROR_ID` and OpenAlex institution ID for **UNAH**.
- [ ] Pull complete baseline metadata (`works`, `authors`, `ORCID`, `DOI`, `citations`, `collaborations`).
- [ ] Quantify metadata gaps (% missing ORCID, % missing DOI, noisy affiliation strings).
- [ ] Build **Rosetta Resolve** v0.1 (deterministic rules + local embeddings/LLM entity resolution) and benchmark Precision, Recall, and F1 on a manually audited sample.

## Phase 2 — Open Science Corpus (DOI & Citable Dataset)
- [ ] Export clean, deduplicated datasets (`Parquet` + `JSONL`) with a documented data dictionary.
- [ ] Archive release `v1.0` on **Zenodo** (GitHub → Zenodo integration) to mint a permanent DOI.
- [ ] Draft data paper for *Data in Brief* or *Scientific Data*.

## Phase 3 — Astrolabe Observatory (Global Map & Regional Scale)
- [ ] Build the obsidian-and-gold interactive web platform with global collaboration arcs (`MapLibre GL` / `deck.gl`).
- [ ] Deploy free on GitHub Pages / Cloudflare Pages; validate multi-institution switching by changing `ROR_ID`.
- [ ] Draft software paper for *JOSS* / *SoftwareX* and engineering paper for *IEEE Access* / *Quantitative Science Studies*.
