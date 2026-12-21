# Astrolabe

> **Open Scientometrics by ROR.** Illuminating invisible research across Latin America and beyond with open identifiers (`ROR`, `ORCID`, `DOI`, `OpenAlex`) and sovereign local AI.

Astrolabe is an open, reproducible scientometrics-as-code platform designed to replace opaque commercial research dashboards. Any university can switch a single `ROR_ID` in configuration and deploy its own verifiable research observatory—starting with the **Universidad Nacional Autónoma de Honduras (UNAH)** as the flagship case study.

---

## The Trilogy

| Component | Folder | Purpose |
| :--- | :--- | :--- |
| **Astrolabe Observatory** | `observatory/` | Interactive dark-and-gold web platform featuring a global research collaboration map and live scientometric telemetry. |
| **Rosetta Resolve** | `pipeline/` | OpenAlex/ROR/ORCID ingestion pipeline and local-AI entity resolution engine for affiliation variants and author disambiguation. |
| **Open Science Corpus** | `corpus/` | Clean, deduplicated, reproducible Parquet/JSONL datasets prepared for Zenodo archival and DOI minting. |

---

## Why Astrolabe?

- **Zero vendor lock-in:** Built exclusively on open scholarly infrastructure (**OpenAlex**, **ROR**, **ORCID**, **Crossref/DOI**).
- **Sovereign AI:** Disambiguation and enrichment run locally—no proprietary APIs required.
- **Scientometrics-as-Code:** Every figure, map node, and edge is generated from versioned, auditable scripts.
- **Configurable by `ROR_ID`:** Built for one flagship university, reusable by any institution on Earth.

---

## Quick Start

1. Configure your target institution in `config/institutions.yaml`.
2. Run the OpenAlex/ROR discovery script (Python 3.10+, no external dependencies required for initial probe):

```bash
python3 pipeline/fetch_openalex.py --query "Universidad Nacional Autonoma de Honduras"
```

Once you confirm the official `ROR_ID`, update `config/institutions.yaml` and run:

```bash
python3 pipeline/fetch_openalex.py --ror <ROR_ID> --output corpus/raw/works_sample.json
```

---

## Roadmap

See [docs/ROADMAP.md](docs/ROADMAP.md) for the 3-phase execution and publication plan (Software, Open Dataset, and Research Paper).

---

## Citation

If you use **Astrolabe**, **Rosetta Resolve**, or the **Open Science Corpus** in your research, please cite this repository using `CITATION.cff`.

## License

Released under the [MIT License](LICENSE).
