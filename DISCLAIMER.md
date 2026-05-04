# Disclaimer

## Corpus copyright

This repository deliberately ships no copyrighted textbook content. Specifically:

- No NCERT PDF files or extracted page content
- No Laxmikant (Indian Polity) PDF files or extracted page content
- No extracted per-page JSON derived from any of the above

The `data/books/` directory is listed in `.gitignore` and is excluded from this public release.
If you clone this repo, that directory will be empty (or absent). To use the ingestion features
you must supply your own legally acquired copies of the source PDFs.

## What ships in this repo

- `data/syllabus_seed/upsc_kb_v2.json` — the UPSC Civil Services Examination syllabus taxonomy,
  derived from the official UPSC notification published by the Government of India. This is
  public-domain government content.
- All code files under `src/`.
- Configuration files and templates (`.env.example`, `pyproject.toml`, etc.).

## OCR pipeline

`src/upsc_platform/core/content_processing/batch_pdf_extract_v2.py` is provided so that users
can process their own legally acquired PDFs using the same OCR pipeline used during development.
The script sends page images to Google Gemini for Markdown extraction. You are responsible for
ensuring you have the right to process any PDF you run through this pipeline.

## Book JSON schema

If you want to use `upsc-platform ingest` with your own content, your JSON files must follow
this per-record schema (one object per page):

```json
{
  "page_content": "<markdown text of one page>",
  "metadata": {
    "original_pdf_path": "path/to/source.pdf",
    "page_no": 1,
    "md_path": "path/to/page_001.md",
    "png_path": "path/to/page_001.png",
    "total_pages": 114,
    "book_title": "My-Book-Title",
    "language": "English",
    "subject_type": "Polity",
    "educational_board": "NCERT"
  }
}
```

Note: the PDF-to-JSON assembly script that converts OCR output into this schema is not yet in the
repo (tracked as a known gap in AUDIT-PHASE1.md item 4). Until it is added, this schema must be
constructed manually or via a one-off script.

## Portfolio framing

This project is a portfolio artifact, not a hosted service. There are no SLAs, no uptime guarantees,
and no production deployment. It demonstrates one engineer's approach to building an agentic RAG
system over a structured curriculum corpus.
