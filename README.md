<div align="center">

<img src="assets/astrolabe-logo.jpg" alt="Astrolabe — Open Scientometrics" width="760" />

<p><strong>Open Scientometrics by ROR</strong><br/>
<em>Illuminating invisible research across Latin America and beyond with open identifiers and sovereign local AI.</em></p>

<p>
  <a href="https://doi.org/10.5281/zenodo.25474533"><img src="https://zenodo.org/badge/DOI/10.5281/zenodo.25474533.svg" alt="DOI: 10.5281/zenodo.25474533" /></a>
  <a href="paper/main.tex"><img src="https://img.shields.io/badge/Manuscript-Submitted_to_Scientometrics-0ea5e9?style=flat-square&labelColor=090A0D" alt="Submitted to Scientometrics" /></a>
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
| **Total Citations** | **47,961** | Summed from `corpus/processed/unah_works.jsonl` (`2026-12-21` snapshot) |
| **DOI Coverage *(full corpus)*** | **5,010 / 5,316 (94.24%)** | Strict ROR snapshot (`0` duplicate DOIs) |
| **≥ 1 Author ORCID *(full corpus)*** | **4,240 / 5,316 (79.76%)** | Driven partly by international co-authors |
| **Unique Target Authors with ORCID** | **1,666 / 3,817 (43.65%)** | **56.35%** of UNAH-linked researchers lack an ORCID |
| **Open Access *(full corpus)*** | **4,648 / 5,316 (87.43%)** | Strict ROR snapshot |

> **Forensic Clarification (`143`-work gap):** `observatory/data/unah_ror_gap_audit.json` confirms **zero set difference** between OpenAlex's `institutions.id` and strict `authorships.institutions.ror` filters (`5,316` vs `5,316`, `only_in_openalex_id = 0`, `only_in_strict_ror = 0`). The `143`-work discrepancy reflects drift between OpenAlex's **cached profile counter (`works_count = 5,459`)** and its **queryable `/works` index (`5,316`)**, not missing ROR links. Two `2027`-dated records (`W7242451781`, `W7252397178`) are legitimate early-access / future-dated DOIs, and `4` records carry `publication_year = null`.

---

## IV. Regional OpenAlex Discrepancy Audit (7 Countries, 12 Institutions)

Reproducible live audit captured on **December 21, 2026** via `pipeline/audit_region_gaps.py` ([`observatory/data/central_america_gap_audit.json`](observatory/data/central_america_gap_audit.json)):

Across 12 flagship Central American institutions, OpenAlex's cached profile counters sum to **156,159** works versus **125,962** actually queryable via strict ROR `/works` — a **30,197-work phantom gap (19.34% aggregate inflation)** driven largely by institutional-repository dissertation harvests and stale profile counters:

| Country | Institution | Profile `works_count` | Live `/works` (strict ROR) | Gap (%) | Articles | Dissertations | DOI % |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: |
| SV | University of El Salvador (`03sbpft28`) | 21,259 | 10,382 | **+51.16%** | 3,169 | 6,798 | 19.09% |
| NI | UNAN-Managua (`04084tn63`) | 14,979 | 7,508 | **+49.88%** | 2,926 | 4,306 | 38.99% |
| CR | Universidad Nacional (`01t466c14`) | 12,793 | 9,603 | **+24.94%** | 7,977 | 313 | 76.51% |
| NI | National Agrarian University (`02gne5439`) | 3,605 | 3,003 | **+16.70%** | 601 | 2,376 | 17.58% |
| CR | Instituto Tecnológico de Costa Rica (`04zhrfn38`) | 10,313 | 8,624 | **+16.38%** | 3,923 | 3,391 | 51.39% |
| CR | Universidad de Costa Rica (`02yzgww51`) | 47,540 | 42,750 | **+10.08%** | 33,210 | 4,107 | 67.82% |
| CR | UNED Costa Rica (`0529rbt18`) | 7,171 | 6,589 | **+8.12%** | 5,451 | 92 | 87.39% |
| BZ | University of Belize (`00fgcap50`) | 428 | 404 | **+5.61%** | 303 | 1 | 87.87% |
| PA | Universidad de Panamá (`0070j0q91`) | 9,696 | 9,366 | **+3.40%** | 8,569 | 2 | 74.36% |
| HN | UNAH (`03xyve152`) | 5,458 | 5,315 | **+2.62%** | 4,312 | 2 | 94.24% |
| GT | USAC Guatemala (`01b4w2923`) | 16,071 | 15,693 | **+2.35%** | 5,704 | 8,911 | 36.85% |
| SV | UCA El Salvador (`02bhgkk43`) | 6,846 | 6,725 | **+1.77%** | 5,911 | 47 | 95.91% |

> **Ranking inversion:** Using raw OpenAlex `works_count`, UES appears nearly `4×` larger than UNAH (`21,259` vs `5,458`). When restricted to queryable `type:article` records, **UNAH (`4,312`) surpasses TEC Costa Rica (`3,923`), UES (`3,169`), and UNAN-Managua (`2,926`)**.

---

## V. Independent Open Infrastructure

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
│   ├── fetch_openalex.py        # Rosetta Resolve — OpenAlex/ROR discovery CLI
│   └── audit_region_gaps.py     # Regional profile-vs-/works gap & type auditor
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
