"""
Biology Subject RAG
==================

Biology subject module for UPSC Knowledge System.

Note: Table name is upsc_knowledge_base_biology (canonical pattern).
The legacy agno biology system wrote to biology_documents — that path
is intentionally NOT preserved here. Existing Biology data needs reingestion.
"""

import logging
from pathlib import Path
from typing import Dict, List, Any, Optional

from upsc_platform.ingestion.base import BaseSubjectRAG
from upsc_platform.ingestion.config import UPSCConfig

logger = logging.getLogger(__name__)


class BiologyRAG(BaseSubjectRAG):
    """
    Biology subject RAG for UPSC Knowledge System.

    Uses canonical table name upsc_knowledge_base_biology (set by BaseSubjectRAG).
    Does not delegate to the legacy agno BiologyRAGSystem; all loading goes through
    the base class, and existing biology_documents data requires reingestion.
    """

    def __init__(self, config: UPSCConfig):
        super().__init__("Biology", config)
        logger.info("Biology RAG system initialized.")

    def get_data_path(self) -> str:
        return f"{self.config.data_path}/Biology"

    def enhance_metadata(self, metadata: Dict[str, Any], content: str) -> Dict[str, Any]:
        enhanced = metadata.copy()
        enhanced.update({
            'subject': 'Biology',
            'upsc_subject': 'Biology',
            'gs_papers': ['GS3', 'PRELIMS'],
            'upsc_relevance': self._calculate_upsc_relevance(content),
            'biology_topics': self._extract_biology_topics(content),
            'difficulty_for_upsc': self._assess_upsc_difficulty(content)
        })
        return enhanced

    def _calculate_upsc_relevance(self, content: str) -> float:
        upsc_keywords = [
            'biotechnology', 'genetic engineering', 'biodiversity', 'environment',
            'conservation', 'ecology', 'sustainable', 'climate change', 'pollution',
            'health', 'disease', 'medicine', 'agriculture', 'food security'
        ]
        content_lower = content.lower()
        relevance_score = sum(1 for keyword in upsc_keywords if keyword in content_lower)
        return min(1.0, relevance_score / len(upsc_keywords))

    def _extract_biology_topics(self, content: str) -> List[str]:
        upsc_biology_topics = {
            'Biotechnology': ['biotechnology', 'genetic engineering', 'gene therapy', 'GMO'],
            'Biodiversity': ['biodiversity', 'species', 'ecosystem', 'conservation'],
            'Environment': ['environment', 'ecology', 'pollution', 'climate'],
            'Health': ['health', 'disease', 'medicine', 'immunity'],
            'Agriculture': ['agriculture', 'crop', 'farming', 'food'],
            'Genetics': ['genetics', 'DNA', 'RNA', 'heredity', 'chromosome'],
            'Evolution': ['evolution', 'natural selection', 'adaptation'],
            'Cell_Biology': ['cell', 'organelle', 'metabolism', 'protein']
        }

        content_lower = content.lower()
        topics = []

        for topic, keywords in upsc_biology_topics.items():
            if any(keyword in content_lower for keyword in keywords):
                topics.append(topic)

        return topics if topics else ['General_Biology']

    def _assess_upsc_difficulty(self, content: str) -> str:
        sentences = content.split('.')
        avg_sentence_length = sum(len(s.split()) for s in sentences) / max(len(sentences), 1)

        if avg_sentence_length > 25:
            return 'advanced'
        elif avg_sentence_length > 15:
            return 'intermediate'
        else:
            return 'basic'

    def get_related_topics(self, topic: str) -> List[str]:
        biology_topic_map = {
            'biotechnology': ['Genetics', 'Health', 'Agriculture', 'Environment'],
            'genetics': ['Biotechnology', 'Evolution', 'Health'],
            'environment': ['Biodiversity', 'Ecology', 'Conservation'],
            'health': ['Biotechnology', 'Genetics', 'Medicine'],
            'agriculture': ['Biotechnology', 'Environment', 'Food_Security'],
            'evolution': ['Genetics', 'Biodiversity', 'Adaptation'],
            'cell_biology': ['Genetics', 'Biotechnology', 'Health']
        }

        topic_lower = topic.lower()
        for key, related in biology_topic_map.items():
            if key in topic_lower:
                return related

        return super().get_related_topics(topic)

    def __str__(self) -> str:
        return f"BiologyRAG(documents={self._stats['documents_loaded']})"
