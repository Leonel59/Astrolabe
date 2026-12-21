# Rosetta Resolve — Ingestion & Local-AI Entity Resolution Pipeline

This directory holds the reproducible Python pipeline that:

1. **Discovers** institutional identifiers in **OpenAlex** and **ROR** (`fetch_openalex.py`).
2. **Collects** works, authors, affiliations, DOIs, ORCIDs, citations, and international collaboration coordinates.
3. **Resolves & cleans** noisy affiliation strings and duplicate author records using local AI (embeddings + deterministic rules + LLM verification).
4. **Exports** clean, schema-validated datasets to `corpus/processed/` and compact JSON aggregates to `observatory/`.

## First Step (Zero External Dependencies)

```bash
python3 pipeline/fetch_openalex.py --query "Universidad Nacional Autonoma de Honduras"
```
