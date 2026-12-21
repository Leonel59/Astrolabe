<div align="center">

<img src="assets/astrolabe-logo.jpg" alt="Astrolabe — Open Scientometrics" width="760" />

<p><strong>Open Scientometrics by ROR</strong><br/>
<em>Illuminating invisible research across Latin America and beyond with open identifiers and sovereign local AI.</em></p>

<p>
  <a href="https://doi.org/10.5281/zenodo.25474533"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.25474533.svg" alt="DOI: 10.5281/zenodo.25474533" /></a>
  <a href="https://leonel59.github.io/Astrolabe/"><img src="https://img.shields.io/badge/Live_Demo-GitHub_Pages-E8983E?style=flat-square&labelColor=090A0D" alt="Live Demo" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-C8A25A?style=flat-square&labelColor=090A0D" alt="MIT License" /></a>
  <img src="https://img.shields.io/badge/Region-Central_America_(7_countries)-EDE8DC?style=flat-square&labelColor=090A0D" alt="Central America" />
  <img src="https://img.shields.io/badge/Standards-OpenAlex_%7C_ROR_%7C_ORCID_%7C_DOI-EDE8DC?style=flat-square&labelColor=090A0D" alt="Open Standards" />
</p>

</div>

---

> *"To measure what a university knows, you should not have to purchase permission from a closed platform."*

**Astrolabe** is an open, reproducible **scientometrics-as-code** instrument designed to replace opaque commercial research dashboards with auditable public infrastructure. Any university on Earth can replace a single `ROR_ID` in configuration and deploy its own verifiable research observatory—starting with the **Universidad Nacional Autónoma de Honduras (UNAH)** as the flagship case study.

---

## I. The Trilogy

| Component | Module | Role |
| :--- | :--- | :--- |
| **Astrolabe Observatory** | `observatory/` | Interactive obsidian-and-brass web platform featuring a global research collaboration arc map and live scientometric telemetry. |
| **Rosetta Resolve** | `pipeline/` | OpenAlex / ROR / ORCID ingestion pipeline and **local-AI entity resolution engine** for affiliation variants and author disambiguation. |
| **Open Science Corpus** | `corpus/` | Clean, deduplicated, reproducible `Parquet` / `JSONL` datasets archived on **Zenodo** with permanent citable DOIs. |

---

## II. Architecture

```mermaid
flowchart LR
    A["Open Scholarly Graph\n(OpenAlex · ROR · ORCID · DOI)"] --> B["Rosetta Resolve\n(Rules + Local Embeddings & LLM)"]
    B --> C["Open Science Corpus\n(Clean Parquet/JSONL · Zenodo DOI)"]
    C --> D["Astrolabe Observatory\n(Global Arc Map · Zero-Cost Web)"]
```

Every node, collaboration edge, citation count, and metadata coverage ratio is computed deterministically from versioned open code—**zero vendor lock-in, zero proprietary black boxes, zero cloud AI fees**.

---

## III. First Light Telemetry — Flagship Case Study (UNAH)

Live probe captured on **December 20, 2026** via `pipeline/fetch_openalex.py`:

| Metric | Value | Source / Verification |
| :--- | :--- | :--- |
| **Institution** | Universidad Nacional Autónoma de Honduras | `config/institutions.yaml` |
| **OpenAlex ID** | [`I169009895`](https://openalex.org/I169009895) | OpenAlex Institutions API |
| **ROR Identifier** | [`03xyve152`](https://ror.org/03xyve152) | Research Organization Registry |
| **Coordinates** | Tegucigalpa, HN (`14.0818, -87.20681`) | OpenAlex `geo` metadata |
| **Works (Institution Profile)** | **5,459** | `I169009895` aggregate count |
| **Works (Strict ROR Filter)** | **5,316** | `authorships.institutions.ror` |
| **Immediate Discrepancy Detected** | **143 works** | Baseline target for *Rosetta Resolve* |
| **Total Citations** | **48,041** | OpenAlex `cited_by_count` |
| **DOI Coverage *(latest 100 works)*** | **100 / 100** | Sample snapshot |
| **≥ 1 Author ORCID *(latest 100 works)*** | **85 / 100** | Sample snapshot |
| **Open Access *(latest 100 works)*** | **95 / 100** | Sample snapshot |

> Even on day one, comparing OpenAlex's institutional profile against strict ROR linkage reveals a **143-work gap**—demonstrating why automated auditing and local-AI disambiguation matter.

---

## IV. Independent Open Infrastructure

**Astrolabe** operates as standalone, open scholarly infrastructure—auditing how an institution's scientific output appears across global open scholarly graphs (`OpenAlex`, `ROR`, `ORCID`, `DOI`) with fully reproducible, versioned code.

---

## V. Quick Start

The discovery probe uses **Python 3.10+ standard library only** (zero external packages required).

```bash
# 1. Discover any university's official OpenAlex & ROR identifiers
python3 pipeline/fetch_openalex.py --query "Universidad Nacional Autonoma de Honduras"

# 2. Audit works, DOI, ORCID, and Open Access coverage by ROR_ID
python3 pipeline/fetch_openalex.py \
  --ror https://ror.org/03xyve152 \
  --sample 100 \
  --output corpus/raw/unah_sample_100.json
```

---

## VI. Repository Structure

```text
Astrolabe/
├── assets/
│   └── astrolabe-logo.jpg       # Official emblem — Obsidian Brass (12 Ticks)
├── config/
│   └── institutions.yaml        # Target institution config (configurable by ROR_ID)
├── pipeline/
│   └── fetch_openalex.py        # Rosetta Resolve — OpenAlex/ROR discovery CLI
├── corpus/
│   ├── raw/                     # Local API snapshots (gitignored)
│   └── processed/               # Clean datasets for Zenodo archival
├── observatory/                 # Web platform & global collaboration arc map
├── docs/
│   └── ROADMAP.md               # 3-phase engineering & publication roadmap
├── CITATION.cff                 # Machine-readable citation metadata
└── LICENSE                      # MIT License
```

---

## VII. Roadmap

- [x] **First Light:** Repository, official *Obsidian Brass* identity, OpenAlex/ROR discovery CLI, and UNAH baseline audit.
- [ ] **Phase 1 — Rosetta Resolve:** Full corpus extraction + local-AI affiliation/author disambiguation benchmarked with Precision, Recall, and F1.
- [ ] **Phase 2 — Open Science Corpus:** Clean, versioned `Parquet`/`JSONL` release archived on **Zenodo** with permanent DOI (*Data in Brief* / *Scientific Data*).
- [ ] **Phase 3 — Astrolabe Observatory:** Interactive obsidian-and-brass web observatory with global collaboration arcs (*JOSS* / *SoftwareX* / *IEEE Access*).

See [docs/ROADMAP.md](docs/ROADMAP.md) for full details.

---

## VIII. Citation & License

If you use **Astrolabe**, **Rosetta Resolve**, or the **Open Science Corpus** in academic work, please cite this repository via [`CITATION.cff`](CITATION.cff) (GitHub *"Cite this repository"* button).

Released under the [MIT License](LICENSE) · Crafted by **Luis Leonel ([`Leonel59`](https://github.com/Leonel59))**.
