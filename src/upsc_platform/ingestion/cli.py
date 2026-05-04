"""
CLI entrypoint for UPSC ingestion.

Usage:
    python -m upsc_platform.ingestion --subject polity
    python -m upsc_platform.ingestion --subject biology --recreate
    python -m upsc_platform.ingestion --subject all
"""

import argparse
import json
import logging
import sys
from pathlib import Path

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s — %(message)s")
logger = logging.getLogger(__name__)

IMPLEMENTED = {"polity", "biology"}
STUBBED = {"history", "geography", "economics", "art_culture"}
ALL_SUBJECTS = IMPLEMENTED | STUBBED


def _build_config(args):
    from upsc_platform.ingestion.config import UPSCConfig
    overrides = {}
    if args.config:
        with open(args.config) as f:
            overrides = json.load(f)
    overrides["data_path"] = args.data_root
    overrides["biology_data_path"] = str(Path(args.data_root) / "Biology")
    return UPSCConfig(**overrides)


def _run_subject(subject: str, config, recreate: bool, upsert: bool):
    if subject in STUBBED:
        print(f"ERROR: no Subject*RAG class yet for '{subject}'. Skipping.", file=sys.stderr)
        return False

    if subject == "polity":
        from upsc_platform.ingestion.subjects.polity import PolityRAG
        rag = PolityRAG(config)
    elif subject == "biology":
        from upsc_platform.ingestion.subjects.biology import BiologyRAG
        rag = BiologyRAG(config)
    else:
        print(f"ERROR: unknown subject '{subject}'.", file=sys.stderr)
        return False

    rag.setup_knowledge_base()
    rag.load_data(recreate=recreate, upsert=upsert)
    logger.info(f"Done: {rag.get_stats()}")
    return True


def main():
    parser = argparse.ArgumentParser(
        description="Ingest UPSC subject data into the knowledge base.",
        prog="python -m upsc_platform.ingestion"
    )
    parser.add_argument(
        "--subject",
        required=True,
        choices=sorted(ALL_SUBJECTS | {"all"}),
        help="Subject to ingest, or 'all' for every implemented subject."
    )
    parser.add_argument(
        "--recreate",
        action="store_true",
        default=False,
        help="Drop and recreate the vector DB table before ingestion."
    )
    parser.add_argument(
        "--upsert",
        action="store_true",
        default=True,
        help="Upsert documents (default: True)."
    )
    parser.add_argument(
        "--data-root",
        default="data/books",
        help="Root directory for subject data folders (default: data/books)."
    )
    parser.add_argument(
        "--config",
        default=None,
        help="Optional JSON file with UPSCConfig field overrides."
    )

    args = parser.parse_args()

    config = _build_config(args)

    subjects_to_run = sorted(IMPLEMENTED) if args.subject == "all" else [args.subject]

    failed = []
    for subject in subjects_to_run:
        logger.info(f"--- Ingesting subject: {subject} ---")
        ok = _run_subject(subject, config, recreate=args.recreate, upsert=args.upsert)
        if not ok:
            failed.append(subject)

    if failed:
        print(f"\nFailed subjects: {failed}", file=sys.stderr)
        sys.exit(1)

    logger.info("Ingestion complete.")


if __name__ == "__main__":
    main()
