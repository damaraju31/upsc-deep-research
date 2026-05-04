"""Subject-specific RAG modules for UPSC ingestion."""

from upsc_platform.ingestion.subjects.polity import PolityRAG
from upsc_platform.ingestion.subjects.biology import BiologyRAG

__all__ = ["PolityRAG", "BiologyRAG"]
