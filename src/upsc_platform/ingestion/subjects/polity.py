"""
Polity Subject RAG
==================

Polity subject module for UPSC Knowledge System.
"""

import logging
from typing import Dict, List, Any

from upsc_platform.ingestion.base import BaseSubjectRAG
from upsc_platform.ingestion.config import UPSCConfig

logger = logging.getLogger(__name__)


class PolityRAG(BaseSubjectRAG):
    """Polity subject RAG for UPSC Knowledge System."""

    def __init__(self, config: UPSCConfig):
        super().__init__("Polity", config)
        logger.info("Polity RAG system initialized.")

    def get_data_path(self) -> str:
        return f"{self.config.data_path}/Polity"

    def enhance_metadata(self, metadata: Dict[str, Any], content: str) -> Dict[str, Any]:
        if 'subject' not in metadata:
            metadata['subject'] = 'Polity'
        if 'gs_papers' not in metadata:
            metadata['gs_papers'] = ['GS2', 'PRELIMS']
        return metadata

    def get_related_topics(self, topic: str) -> List[str]:
        polity_topic_map = {
            'governance': ['Constitution', 'Democracy', 'Social_Justice'],
            'constitution': ['Governance', 'Fundamental_Rights', 'Federalism'],
            'judiciary': ['Constitution', 'Law', 'Fundamental_Rights'],
            'federalism': ['Constitution', 'Center_State_Relations', 'Governance'],
        }

        topic_lower = topic.lower()
        for key, related in polity_topic_map.items():
            if key in topic_lower:
                return related

        return super().get_related_topics(topic)

    def _extract_polity_topics(self, content: str) -> List[str]:
        upsc_polity_topics = {
            'Constitution': ['constitution', 'article', 'amendment', 'preamble'],
            'Governance': ['governance', 'policy', 'e-governance', 'accountability'],
            'Judiciary': ['judiciary', 'supreme court', 'high court', 'judges'],
            'Federalism': ['federalism', 'centre-state', 'state list', 'union list'],
            'Parliament': ['parliament', 'lok sabha', 'rajya sabha', 'mp'],
            'Executive': ['president', 'prime minister', 'governor', 'chief minister'],
            'Fundamental_Rights': ['fundamental rights', 'right to equality', 'freedom of speech'],
        }

        content_lower = content.lower()
        topics = []

        for topic, keywords in upsc_polity_topics.items():
            if any(keyword in content_lower for keyword in keywords):
                topics.append(topic)

        return topics if topics else ['General_Polity']

    def __str__(self) -> str:
        return f"PolityRAG(documents={self._stats['documents_loaded']})"
