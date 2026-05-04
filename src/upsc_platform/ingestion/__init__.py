"""UPSC ingestion package — knowledge-base loading for all subjects.

Submodules that depend on agno (base, system, subjects) are NOT eagerly
imported here — import them directly when agno is installed:

    from upsc_platform.ingestion.config import UPSCConfig
    from upsc_platform.ingestion.base import BaseSubjectRAG
    from upsc_platform.ingestion.system import UPSCKnowledgeSystem
    from upsc_platform.ingestion.subjects.polity import PolityRAG
    from upsc_platform.ingestion.subjects.biology import BiologyRAG
"""

from upsc_platform.ingestion.config import UPSCConfig, DEFAULT_UPSC_CONFIG

__all__ = [
    "UPSCConfig",
    "DEFAULT_UPSC_CONFIG",
]
