"""
UPSC Knowledge System
====================

Main orchestrator for the UPSC Knowledge System.
Manages multiple subjects and provides unified interface for research agent.
"""

import asyncio
import logging
import time
from pathlib import Path
from typing import Dict, List, Any, Optional, Union

from agno.agent import Agent
from upsc_platform.ingestion.config import UPSCConfig, GSPaper

logger = logging.getLogger(__name__)


class UPSCKnowledgeSystem:
    """
    Main UPSC Knowledge System orchestrator

    Manages multiple subject RAG systems and provides unified interface
    for research agent integration and cross-subject search.
    """

    def __init__(self, config: Optional[UPSCConfig] = None):
        """Initialize UPSC Knowledge System"""
        self.config = config or UPSCConfig()
        self.subjects = {}
        self.agents = {}

        self._stats = {
            'total_queries': 0,
            'successful_queries': 0,
            'failed_queries': 0,
            'avg_response_time': 0.0,
            'subjects_loaded': 0,
            'total_documents': 0
        }

        self._initialize_subjects()

        logger.info(f"UPSC Knowledge System initialized with {len(self.subjects)} subjects")

    def _initialize_subjects(self):
        """Initialize configured subjects"""
        try:
            from upsc_platform.ingestion.subjects.biology import BiologyRAG
            from upsc_platform.ingestion.subjects.polity import PolityRAG

            priority_subjects = self.config.get_high_priority_subjects()

            for subject_name in priority_subjects:
                if subject_name == "Biology":
                    self.subjects[subject_name] = BiologyRAG(self.config)
                    logger.info(f"Initialized {subject_name} subject")
                elif subject_name == "Polity":
                    self.subjects[subject_name] = PolityRAG(self.config)
                    logger.info(f"Initialized {subject_name} subject")
                else:
                    logger.warning(f"Subject {subject_name} configured but not yet implemented")

            for subject_name in self.subjects.keys():
                self._load_subject_data(subject_name)

        except Exception as e:
            logger.error(f"Failed to initialize subjects: {e}")

    def _load_subject_data(self, subject_name: str):
        """Load data for a specific subject"""
        try:
            if subject_name in self.subjects:
                subject_rag = self.subjects[subject_name]
                subject_rag.load_data(recreate=False, upsert=True)
                self._stats['subjects_loaded'] += 1
                logger.info(f"Loaded data for {subject_name}")
        except Exception as e:
            logger.error(f"Failed to load data for {subject_name}: {e}")

    def search_topic(
        self,
        topic: str,
        subjects: Optional[List[str]] = None,
        limit: int = 10,
        include_cross_refs: bool = True
    ) -> Dict[str, Any]:
        """Comprehensive topic search across subjects"""
        start_time = time.time()

        try:
            search_subjects = subjects or list(self.subjects.keys())

            if include_cross_refs:
                taxonomy_subjects = self.config.get_subjects_for_topic(topic)
                search_subjects.extend([s for s in taxonomy_subjects if s in self.subjects])
                search_subjects = list(set(search_subjects))

            results = {
                'topic': topic,
                'search_subjects': search_subjects,
                'subject_results': {},
                'cross_subject_connections': [],
                'summary': {},
                'confidence_score': 0.0
            }

            total_results = 0
            for subject_name in search_subjects:
                if subject_name in self.subjects:
                    try:
                        subject_rag = self.subjects[subject_name]
                        subject_results = subject_rag.search(topic, limit=limit)

                        if subject_results:
                            results['subject_results'][subject_name] = {
                                'results': subject_results,
                                'count': len(subject_results),
                                'relevance_score': self._calculate_subject_relevance(subject_results)
                            }
                            total_results += len(subject_results)

                            if include_cross_refs:
                                related_topics = subject_rag.get_related_topics(topic)
                                for related_topic in related_topics:
                                    if related_topic not in results['cross_subject_connections']:
                                        results['cross_subject_connections'].append(related_topic)

                    except Exception as e:
                        logger.error(f"Search failed for subject {subject_name}: {e}")
                        results['subject_results'][subject_name] = {
                            'error': str(e),
                            'count': 0,
                            'relevance_score': 0.0
                        }

            results['summary'] = {
                'total_results': total_results,
                'subjects_searched': len(search_subjects),
                'subjects_with_results': len([s for s in results['subject_results'] if results['subject_results'][s].get('count', 0) > 0]),
                'avg_relevance': self._calculate_avg_relevance(results['subject_results'])
            }

            results['confidence_score'] = min(1.0, total_results / (len(search_subjects) * 5)) if search_subjects else 0.0

            response_time = time.time() - start_time
            self._update_query_stats(response_time, success=True)

            logger.info(f"Topic search completed: {topic} -> {total_results} results in {response_time:.3f}s")

            return results

        except Exception as e:
            self._update_query_stats(time.time() - start_time, success=False)
            logger.error(f"Topic search failed for '{topic}': {e}")
            raise

    def search_subject(
        self,
        subject: str,
        query: str,
        limit: int = 10,
        filters: Optional[Dict[str, Any]] = None
    ) -> List[Dict]:
        """Search within a specific subject"""
        try:
            if subject not in self.subjects:
                raise ValueError(f"Subject '{subject}' not available. Available: {list(self.subjects.keys())}")

            subject_rag = self.subjects[subject]
            results = subject_rag.search(query, limit=limit, filters=filters)

            logger.info(f"Subject search completed: {subject} -> {len(results)} results")
            return results

        except Exception as e:
            logger.error(f"Subject search failed for '{subject}': {e}")
            raise

    def find_cross_subject_connections(self, topic: str, max_subjects: int = 5) -> List[Dict]:
        """Find connections across subjects for a topic"""
        try:
            connections = []
            analyzed_subjects = list(self.subjects.keys())[:max_subjects]

            for subject_name in analyzed_subjects:
                if subject_name in self.subjects:
                    subject_rag = self.subjects[subject_name]

                    coverage = subject_rag.analyze_content_coverage(topic)
                    related_topics = subject_rag.get_related_topics(topic)

                    if coverage['coverage_score'] > 0.1:
                        connections.append({
                            'subject': subject_name,
                            'coverage_score': coverage['coverage_score'],
                            'confidence': coverage['confidence'],
                            'related_topics': related_topics,
                            'relevant_documents': coverage['relevant_documents']
                        })

            connections.sort(key=lambda x: x['coverage_score'], reverse=True)

            logger.info(f"Found {len(connections)} cross-subject connections for '{topic}'")
            return connections

        except Exception as e:
            logger.error(f"Cross-subject analysis failed for '{topic}': {e}")
            raise

    def create_agent(self, subject: str, **agent_kwargs) -> Agent:
        """Create an AI agent for a specific subject"""
        try:
            if subject not in self.subjects:
                raise ValueError(f"Subject '{subject}' not available")

            subject_rag = self.subjects[subject]

            if hasattr(subject_rag, 'create_biology_agent') and subject == "Biology":
                agent = subject_rag.create_biology_agent(**agent_kwargs)
            else:
                if not subject_rag.knowledge_base:
                    raise ValueError(f"Knowledge base not initialized for {subject}")

                default_config = {
                    'knowledge': subject_rag.knowledge_base,
                    'search_knowledge': True,
                    'show_tool_calls': True,
                    'add_references_to_prompt': True,
                    'num_history_responses': 5
                }

                agent_config = {**default_config, **agent_kwargs}
                agent = Agent(**agent_config)

            self.agents[subject] = agent

            logger.info(f"Created agent for {subject}")
            return agent

        except Exception as e:
            logger.error(f"Failed to create agent for {subject}: {e}")
            raise

    def get_system_stats(self) -> Dict[str, Any]:
        """Get comprehensive system statistics"""
        try:
            stats = {
                'config': {
                    'subjects_configured': len(self.config.subjects),
                    'subjects_loaded': len(self.subjects),
                    'enable_cross_subject_search': self.config.enable_cross_subject_search,
                    'enable_agent_tools': self.config.enable_agent_tools
                },
                'performance': self._stats.copy(),
                'subjects': {}
            }

            for subject_name, subject_rag in self.subjects.items():
                try:
                    stats['subjects'][subject_name] = subject_rag.get_stats()
                except Exception as e:
                    stats['subjects'][subject_name] = {'error': str(e)}

            return stats

        except Exception as e:
            logger.error(f"Failed to get system stats: {e}")
            return {'error': str(e)}

    def _calculate_subject_relevance(self, results: List[Dict]) -> float:
        if not results:
            return 0.0
        return min(1.0, len(results) / 10.0)

    def _calculate_avg_relevance(self, subject_results: Dict[str, Any]) -> float:
        relevance_scores = [
            data.get('relevance_score', 0.0)
            for data in subject_results.values()
            if isinstance(data, dict) and 'relevance_score' in data
        ]
        return sum(relevance_scores) / len(relevance_scores) if relevance_scores else 0.0

    def _update_query_stats(self, response_time: float, success: bool):
        self._stats['total_queries'] += 1

        if success:
            self._stats['successful_queries'] += 1
        else:
            self._stats['failed_queries'] += 1

        current_avg = self._stats['avg_response_time']
        total_queries = self._stats['total_queries']
        new_avg = (current_avg * (total_queries - 1) + response_time) / total_queries
        self._stats['avg_response_time'] = new_avg

    def __str__(self) -> str:
        return f"UPSCKnowledgeSystem(subjects={len(self.subjects)}, queries={self._stats['total_queries']})"

    def __repr__(self) -> str:
        return f"UPSCKnowledgeSystem(config={self.config.table_name}, subjects={list(self.subjects.keys())})"
