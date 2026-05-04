# Phase 1 Audit — Claim vs. Reality

**Date:** 2026-05-04

This document captures the gap between the aspirational claims made on the resume/portfolio description and
what is actually present in the v0.1 public release. It was written as part of the public release process
so that anyone reading the code can verify what exists and what does not. Phase 2 will close the open items.

| # | Claim | Status | Evidence | Notes |
|---|-------|--------|----------|-------|
| 1 | LangGraph supervisor-researcher pattern with ReAct loops | BUILT | `src/deep_research/multi_agent/flow.py` | Outer + inner StateGraph; supervisor + research_team(Send fanout) + research_agent ReAct loop |
| 2 | Human-in-the-loop checkpoints | PARTIAL | `flow.py:302-317` | One HIL path (clarification turn) wired via `langgraph.types.interrupt`. No SQLite-backed deterministic replay yet. |
| 3 | SQLite-backed persistence for deterministic replay | NOT BUILT | — | Uses LangGraph `InMemorySaver`. No SQLite checkpointer. |
| 4 | 12 volumes, 2,219 pages ingested via Gemini-OCR | BUILT | `src/upsc_platform/ingestion/`, `src/upsc_platform/core/content_processing/batch_pdf_extract_v2.py` | Polity ingested locally; user must BYO corpus. The PDF-to-JSON assembly script that produced the 12 historical book JSONs is missing from the repo (a known gap). |
| 5 | pgvector + Postgres FTS fused via RRF | PARTIAL | `src/upsc_platform/ingestion/base.py` | agno PgVector with `search_type=hybrid` uses Postgres `tsvector`/`ts_rank` + vector cosine. Not "real" BM25-RRF fusion. |
| 6 | Contextual chunking (LLM-generated context blurb per chunk) | NOT BUILT | — | One PDF page = one row. `chunk_size`/`chunk_overlap` exist in config but never applied. |
| 7 | Cross-encoder reranking | NOT BUILT | — | No reranker. Top-N from agno KnowledgeTools goes straight to synthesis. |
| 8 | 50% retrieval-failure reduction on 80-Q golden set | NOT BUILT | — | No golden set. No retrieval eval. The headline number is aspirational. |
| 9 | GraphRAG with 250-entity knowledge graph | NOT BUILT | — | No KG. |
| 10 | Graph + vector fusion for multi-hop reasoning | NOT BUILT | — | Depends on #9. |
| 11 | 15% precision lift on cross-domain queries | NOT BUILT | — | No measurement. Aspirational. |
| 12 | 80-question RAGAS golden set from past UPSC papers | NOT BUILT | — | No eval set. |
| 13 | Faithfulness 0.68 -> 0.84 across upgrades | NOT BUILT | — | No measurement. Aspirational. |
| 14 | CRAG-style self-correction | NOT BUILT | — | No retrieval gating, no fallback chain. |
| 15 | NLI-based citation verification | NOT BUILT | — | No NLI. Per-document citations are emitted by the agno agent but get dropped during the supervisor's section synthesis (a known limitation). |
| 16 | Self-hosted Langfuse tracing | NOT BUILT | — | LangSmith env-var hooks exist (`LANGCHAIN_TRACING_V2`); no Langfuse. |

5 of 16 claims are BUILT or PARTIAL. The three PARTIAL items have the underlying mechanism present but
are missing a meaningful component (SQLite replay for #2, real BM25 for #5, the assembly script for #4).
The 11 NOT BUILT items include every headline metric from the resume — the 50% retrieval-failure reduction,
the 15% precision lift, and the faithfulness scores are all aspirational targets with no measurement
infrastructure in the codebase. Phase 2 starts with eval instrumentation before any further feature work.
