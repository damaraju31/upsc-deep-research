# Contributing

## Project status

This is a portfolio project released for transparency. It is not actively maintained for external feature
requests. The primary audience is people who want to read the code, run it locally against their own
corpus, or understand how agentic RAG over a structured curriculum corpus can be wired together with
LangGraph and agno.

Issue reports are welcome and will be addressed on a best-effort basis. Pull requests for bug fixes
will be considered; new-feature PRs are unlikely to be merged in the near term.

## Bring-your-own-corpus model

This repo ships no copyrighted textbook content. The ingestion pipeline code is fully functional;
you supply your own PDFs. See DISCLAIMER.md for the copyright policy and the expected JSON schema
for book data files.

The only pre-seeded data is `data/syllabus_seed/upsc_kb_v2.json`, which is derived from the
publicly available UPSC Civil Services Examination notification (government of India, public domain).

## Local setup

```bash
git clone https://github.com/damaraju31/upsc-deep-research.git
cd upsc-deep-research
pip install -e .
cp .env.example .env   # then fill in credentials
```

Required environment variables (minimum for `chat`):

```
OPENAI_API_KEY=...
GOOGLE_API_KEY=...
TAVILY_API_KEY=...
```

For ingestion and the article pipeline, Postgres 17 + pgvector must be running locally.
See the Quick start section in README.md for the four setup commands.

## Running the CLI

```bash
upsc-platform chat "delimitation in india"
upsc-platform pipeline --url "https://..." --max-topics 2 --output-dir ./reports
upsc-platform ingest --subject polity --recreate
```

## No CLA or DCO

No contributor license agreement or Developer Certificate of Origin is required for this project.
Standard MIT terms apply to all contributions.
