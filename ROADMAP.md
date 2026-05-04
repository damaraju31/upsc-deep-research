# Roadmap

This file tracks planned work for the phases after the v0.1 public release.
The items here correspond to the NOT BUILT and PARTIAL rows in AUDIT-PHASE1.md.
The sequencing is deliberate: eval infrastructure comes first, because without
it every retrieval or quality improvement is unverifiable.

## Phase 2.1 — Eval first

Work in this phase produces measurement baselines before any further tuning.

- Bootstrap a 50-question UPSC golden set from Laxmikant Polity (RAGAS `testset.generate`)
- Instrument retrieval recall@5 against the golden set as a CI gate
- Add per-run faithfulness scoring (LLM-as-judge on section text vs. retrieved docs)
- Wire one trace point per entry path in Langfuse or LangSmith (supervisor entry, each researcher loop, synthesis)
- Add a smoke-test script covering all three CLI entry points

## Phase 2.2 — Retrieval upgrades

All items in this phase require a recall@5 baseline from Phase 2.1 to verify impact.

- Replace `tsvector`/`ts_rank` keyword leg with real BM25 via `pg_search` (ParadeDB drop-in extension)
- Add contextual chunk enrichment at ingest time: prepend a 1-2 sentence LLM-generated context blurb per page before embedding
- Add a cross-encoder reranker (`BAAI/bge-reranker-v2-m3`) after retrieval: top-40 candidates in, top-5 out
- Write the missing PDF-to-JSON assembly script (`src/upsc_platform/ingestion/assemble_book_json.py`)
- Implement `Subject*RAG` classes for the 5 remaining syllabus areas (History, Geography, Economics, Art & Culture, Biology canonical table)
- Fix the `AGENTIC_RAG_TABLE_NAME` env-var default (currently stale `biology_knowledge`)

## Phase 2.3 — Beyond v0.2

Items here are deferred until Phase 2.1 and 2.2 land and the eval numbers justify the investment.

- GraphRAG over the UPSC syllabus hierarchy (Paper -> Theme -> Sub-theme -> Topic)
- CRAG-style retrieval gating with web-search fallback when KB confidence is low
- NLI-based contradiction check between parallel section outputs before synthesis
- SQLite-backed LangGraph checkpointer for deterministic replay across sessions
- Citation threading from retrieved metadata through to the final report (fixes known citation drop-out)
- Matryoshka truncation of `gemini-embedding-001` embeddings from 3072 to 1024 dimensions
