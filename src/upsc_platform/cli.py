"""
Unified CLI front door for the UPSC Platform.

Subcommands wrap the three real entry points the project exposes:

    upsc-platform chat        run the interactive deep-research chat
    upsc-platform pipeline    run the article -> topics -> research batch pipeline
    upsc-platform ingest      ingest book JSONs into the pgvector knowledge base

Each subcommand defers import of its dependencies until invoked, so e.g.
the chat command does not pull in agno when agno is not installed.
"""

from __future__ import annotations

import argparse
import sys


def _cmd_chat(argv: list[str]) -> int:
    from deep_research.terminal_chat_multi_agent import main as chat_main
    sys.argv = ["upsc-platform chat", *argv]
    chat_main()
    return 0


def _cmd_pipeline(argv: list[str]) -> int:
    from upsc_platform.pipeline.main import main as pipeline_main
    import asyncio
    sys.argv = ["upsc-platform pipeline", *argv]
    return asyncio.run(pipeline_main()) or 0


def _cmd_ingest(argv: list[str]) -> int:
    from upsc_platform.ingestion.cli import main as ingest_main
    sys.argv = ["upsc-platform ingest", *argv]
    ingest_main()
    return 0


COMMANDS = {
    "chat": _cmd_chat,
    "pipeline": _cmd_pipeline,
    "ingest": _cmd_ingest,
}


def main() -> int:
    parser = argparse.ArgumentParser(
        prog="upsc-platform",
        description="UPSC Platform CLI",
    )
    parser.add_argument(
        "command",
        choices=list(COMMANDS),
        help="Subcommand to run.",
    )
    parser.add_argument(
        "args",
        nargs=argparse.REMAINDER,
        help="Arguments forwarded to the subcommand. Use --help after the "
             "subcommand name to see its options.",
    )
    parsed = parser.parse_args()
    return COMMANDS[parsed.command](parsed.args)


if __name__ == "__main__":
    sys.exit(main())
