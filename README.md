# UPSC Deep Research Agent

Multi-agent agentic RAG over a curated standard-books corpus and live web search, built with LangGraph,
agno, and pgvector. Built for India's UPSC Civil Services exam preparation. Released as a portfolio project.

Python 3.11+ | MIT License | Portfolio — not actively maintained

## Why this exists

UPSC has unusually clean structural properties for agentic RAG: a formal corpus (12 prescribed standard
textbooks), multi-hop cross-domain reasoning requirements, ground truth in past papers, and a
current-affairs recency requirement that mandates live web search alongside the textbook corpus.
This repo is the v0.1 of one engineer's attempt to build that system end-to-end — ingestion pipeline,
multi-agent orchestration, and a batch article research pipeline — and to document honestly what
is built versus what remains aspirational.

## Architecture

```mermaid
flowchart TB
  user["User CLI\nupsc-platform {chat | pipeline | ingest}"]
  ma["LangGraph multi-agent\nsupervisor + researcher"]
  pl["Article pipeline\narticle -> topics -> research -> report"]
  ing["Knowledge-base ingestion\nagno + pgvector"]
  rag["Agentic RAG tool\nupsc_knowledge_base_search"]
  pg[("Postgres 17\n+ pgvector\nai.upsc_knowledge_base_*")]
  user --> ma
  user --> pl
  user --> ing
  ma --> rag
  pl --> ma
  rag -->|hybrid\nsearch| pg
  ing -->|writes| pg
```

## What is built today (v0.1)

**LangGraph supervisor-researcher orchestration** — supervisor agent plans sections; per-section
researcher uses a ReAct loop with tool selection between web search and the UPSC textbook RAG.
(`src/deep_research/multi_agent/flow.py`)

**Human-in-the-loop clarification** — one clarification turn is wired via `langgraph.types.interrupt`.
The chat runner catches the interrupt, prompts the user, and resumes with `Command(resume=user_input)`.
No SQLite-backed deterministic replay yet (that is Phase 2).

**Three CLI entry points** — `upsc-platform chat`, `upsc-platform pipeline`, `upsc-platform ingest`.
All three are wired and tested end-to-end. (`src/upsc_platform/cli.py`)

**Batch article research pipeline** — given a URL, scores UPSC relevance, extracts syllabus-mapped
topics via structured output, runs the multi-agent graph per topic, writes Markdown/JSON reports.
(`src/upsc_platform/pipeline/`)

**Gemini-OCR ingestion pipeline** — PyPDFium2 renders each PDF page to PNG at 200 DPI;
`gemini-2.5-flash` extracts Markdown. Resumable (skips already-extracted pages), retry-wrapped,
with per-run telemetry. (`src/upsc_platform/core/content_processing/batch_pdf_extract_v2.py`)

**pgvector knowledge-base ingestion** — agno `GeminiEmbedder` (gemini-embedding-001, 3072 dim),
hybrid vector + Postgres `tsvector`/`ts_rank` keyword search, async batched upsert (~11x faster
than the sync path). Polity is ingested; 5 other syllabus areas have code stubs and JSON on disk
but no `Subject*RAG` class yet. (`src/upsc_platform/ingestion/base.py`)

**Agentic RAG tool** — the researcher's `upsc_knowledge_base_search` tool delegates to a
singleton agno Agent backed by the pgvector tables. Routing from the 33-code UPSC syllabus taxonomy
to the correct table is handled in
`src/upsc_platform/pipeline/processors/research_engine.py:SYLLABUS_HEAD_TO_TABLE`.

## Quick start

```bash
git clone https://github.com/damaraju31/upsc-deep-research.git
cd upsc-deep-research
pip install -e .
cp .env.example .env  # fill in OPENAI_API_KEY, GOOGLE_API_KEY, TAVILY_API_KEY
upsc-platform chat "your topic here"
```

`chat` works without Postgres. The researcher falls back to web-only mode when no RAG table
is configured.

### Running the article pipeline or ingestion

The pipeline and ingest commands require Postgres 17 + pgvector. One-time setup (macOS):

```bash
brew install postgresql@17 pgvector
brew services start postgresql@17
psql -U $(whoami) -d postgres -c "CREATE ROLE agno_user WITH LOGIN PASSWORD 'agno_pass';"
psql -U $(whoami) -d postgres -c "CREATE DATABASE agno_db OWNER agno_user;"
psql -U $(whoami) -d agno_db -c "CREATE EXTENSION vector;"
```

Then set `AGENTIC_RAG_DB_URL=postgresql+psycopg://agno_user:agno_pass@localhost:5432/agno_db` in
your `.env`. See `refactor-notes/05-architecture-handoff.md` section 7 for the full env-var reference.

```bash
upsc-platform ingest --subject polity --recreate
upsc-platform pipeline --url "https://..." --max-topics 2 --output-dir ./reports
```

## Bring your own corpus

No NCERT or Laxmikant content ships in this repo for copyright reasons. To use `upsc-platform ingest`,
point it at JSON files matching the per-page schema documented in DISCLAIMER.md. The OCR pipeline
(`batch_pdf_extract_v2.py`) is provided so you can process your own legally acquired PDFs. Note that
the PDF-to-JSON assembly script (Layer 2 in the architecture) is not yet in the repo — that is a
known gap tracked in AUDIT-PHASE1.md.

## Roadmap (Phase 2)

All items below are planned; none are built in v0.1. See [ROADMAP.md](./ROADMAP.md) for detail.

- Bootstrap a 50-question UPSC golden set and instrument retrieval recall@5 (planned)
- Add per-run faithfulness scoring via RAGAS LLM-as-judge (planned)
- Wire Langfuse or LangSmith tracing on the three main entry paths (planned)
- Replace `tsvector`/`ts_rank` with real BM25 via ParadeDB `pg_search` extension (planned)
- Add contextual chunk enrichment at ingest time (LLM-generated context blurb per page) (planned)
- Add cross-encoder reranker after retrieval: top-40 candidates in, top-5 out (planned)
- Write the missing PDF-to-JSON assembly script (planned)
- GraphRAG over the UPSC syllabus hierarchy (deferred until eval baseline exists) (planned)

## Known limitations

- No measured retrieval or answer-quality metrics exist yet. The RAGAS eval suite is Phase 2 work;
  all quality claims in prior descriptions of this project are aspirational targets without evidence.
- The PDF-to-JSON assembly script (Layer 2) is missing from the repo. Ingesting a new book currently
  requires constructing per-page JSON records manually.
- Citations emitted by the agno RAG agent are dropped during the supervisor's section synthesis step.
  Direct tool calls return citations; pipeline-driven calls do not preserve them in the final report.
- `upsc-platform ingest` only has working `Subject*RAG` implementations for `polity` and `biology`
  (Biology has a class but the canonical table name was not reconciled). The other four syllabus areas
  (`history`, `geography`, `economics`, `art_culture`) are stubbed and will error explicitly.
- Single-machine deployment only. No containerization or deployment configuration is provided.
- No reranker. Top-N results from agno `KnowledgeTools` go directly to synthesis.

## License

MIT. See [LICENSE](./LICENSE).

## Author

Abhilash Damaraju — built as a portfolio project for UPSC exam preparation.
