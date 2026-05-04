# Changelog

All notable changes to this project are documented here.

## v0.1.0 — 2026-05-04

Initial public release.

### What is built

- LangGraph multi-agent research engine: outer supervisor graph + inner per-section researcher ReAct loop,
  with `Send` fanout for parallel section research (`src/deep_research/multi_agent/flow.py`)
- Human-in-the-loop clarification turn via `langgraph.types.interrupt`; chat runner resumes with
  `Command(resume=user_input)` after collecting the answer from the user
- Three CLI entry points via `upsc-platform {chat | pipeline | ingest}` (`src/upsc_platform/cli.py`)
- Batch article pipeline: URL -> relevancy score -> syllabus-mapped topic extraction -> per-topic research
  -> Markdown/JSON report output (`src/upsc_platform/pipeline/`)
- Gemini-OCR ingestion pipeline: PyPDFium2 page rendering + `gemini-2.5-flash` Markdown extraction,
  resumable and retry-wrapped (`src/upsc_platform/core/content_processing/batch_pdf_extract_v2.py`)
- pgvector knowledge-base ingestion with agno `GeminiEmbedder` (3072-dim), hybrid vector+keyword search,
  async batched upsert (`src/upsc_platform/ingestion/base.py`)
- Agentic RAG tool (`upsc_knowledge_base_search`) wired into the researcher's tool set, routing to
  per-subject pgvector tables based on a 33-code UPSC syllabus taxonomy
  (`src/deep_research/tools/agentic_rag_tool.py`)
- UPSC syllabus seed taxonomy (`data/syllabus_seed/upsc_kb_v2.json`) — 33 codes across Prelims and Mains

### What is not built in v0.1

See AUDIT-PHASE1.md for the full gap analysis. See ROADMAP.md for Phase 2 work.
