"""
UPSC Research Agent Tools
========================

Tools interface for research agent integration.
Provides clean functions for deep research system to call.
"""

import logging
import time
from typing import Dict, List, Any, Optional

logger = logging.getLogger(__name__)


class UPSCResearchTools:
    """
    Research tools for agent integration

    Provides clean interface for Deep Research System's agent to call
    for comprehensive topic research across UPSC subjects.
    """

    def __init__(self, upsc_system):
        self.upsc_system = upsc_system
        self.config = upsc_system.config

        self._tool_stats = {
            'research_topic_calls': 0,
            'search_subject_calls': 0,
            'cross_subject_calls': 0,
            'pyq_calls': 0,
            'coverage_analysis_calls': 0,
            'avg_response_time': 0.0,
            'successful_calls': 0,
            'failed_calls': 0
        }

        logger.info("UPSC Research Tools initialized for agent integration")

    def research_topic(
        self,
        topic: str,
        subjects: Optional[List[str]] = None,
        depth: str = "comprehensive",
        include_cross_refs: bool = True,
        include_pyqs: bool = True,
        max_results_per_subject: int = 10
    ) -> Dict[str, Any]:
        """Comprehensive topic research across UPSC subjects."""
        start_time = time.time()

        try:
            depth_config = {
                "basic": {"limit": 5, "cross_refs": False},
                "comprehensive": {"limit": 10, "cross_refs": True},
                "detailed": {"limit": 15, "cross_refs": True}
            }

            config = depth_config.get(depth, depth_config["comprehensive"])
            limit = min(max_results_per_subject, config["limit"])
            use_cross_refs = include_cross_refs and config["cross_refs"]

            search_results = self.upsc_system.search_topic(
                topic=topic,
                subjects=subjects,
                limit=limit,
                include_cross_refs=use_cross_refs
            )

            research_output = {
                "topic": topic,
                "research_depth": depth,
                "research_summary": {
                    "total_sources": search_results['summary']['total_results'],
                    "subjects_covered": list(search_results['subject_results'].keys()),
                    "confidence_score": search_results['confidence_score'],
                    "research_completeness": self._assess_research_completeness(search_results)
                },
                "static_knowledge": {
                    "subject_content": self._format_subject_content(search_results['subject_results']),
                    "cross_subject_links": search_results.get('cross_subject_connections', []),
                    "knowledge_gaps": self._identify_knowledge_gaps(search_results, topic)
                },
                "recommendations": {
                    "dynamic_search_needed": self._suggest_dynamic_search(topic, search_results),
                    "additional_subjects": self._suggest_additional_subjects(topic, subjects),
                    "research_priorities": self._prioritize_research_areas(search_results)
                }
            }

            if include_pyqs:
                research_output["pyq_analysis"] = {
                    "relevant_questions": [],
                    "trend_analysis": "PYQ integration coming soon",
                    "exam_importance": "High"
                }

            response_time = time.time() - start_time
            self._update_tool_stats("research_topic", response_time, success=True)

            logger.info(
                f"Topic research completed: '{topic}' -> "
                f"{research_output['research_summary']['total_sources']} sources "
                f"in {response_time:.3f}s"
            )

            return research_output

        except Exception as e:
            self._update_tool_stats("research_topic", time.time() - start_time, success=False)
            logger.error(f"Topic research failed for '{topic}': {e}")

            return {
                "topic": topic,
                "error": str(e),
                "research_summary": {
                    "total_sources": 0,
                    "subjects_covered": [],
                    "confidence_score": 0.0,
                    "research_completeness": "failed"
                },
                "recommendations": {
                    "dynamic_search_needed": [f"Search for recent information about {topic}"],
                    "fallback_approach": "Use alternative research methods"
                }
            }

    def search_subject_content(
        self,
        subject: str,
        query: str,
        limit: int = 10,
        filters: Optional[Dict] = None
    ) -> List[Dict]:
        """Search within specific subject."""
        start_time = time.time()

        try:
            results = self.upsc_system.search_subject(
                subject=subject,
                query=query,
                limit=limit,
                filters=filters
            )

            response_time = time.time() - start_time
            self._update_tool_stats("search_subject", response_time, success=True)

            logger.info(f"Subject search completed: {subject} -> {len(results)} results")
            return results

        except Exception as e:
            self._update_tool_stats("search_subject", time.time() - start_time, success=False)
            logger.error(f"Subject search failed for {subject}: {e}")
            raise

    def find_cross_subject_connections(
        self,
        topic: str,
        max_subjects: int = 5
    ) -> List[Dict]:
        """Find how topic connects across subjects."""
        start_time = time.time()

        try:
            connections = self.upsc_system.find_cross_subject_connections(
                topic=topic,
                max_subjects=max_subjects
            )

            response_time = time.time() - start_time
            self._update_tool_stats("cross_subject", response_time, success=True)

            logger.info(f"Cross-subject analysis completed: {topic} -> {len(connections)} connections")
            return connections

        except Exception as e:
            self._update_tool_stats("cross_subject", time.time() - start_time, success=False)
            logger.error(f"Cross-subject analysis failed for {topic}: {e}")
            raise

    def get_relevant_pyqs(
        self,
        topic: str,
        years: Optional[List[int]] = None,
        papers: Optional[List[str]] = None
    ) -> List[Dict]:
        """Get Previous Year Questions for topic (placeholder — future implementation)."""
        start_time = time.time()

        try:
            pyq_results = [
                {
                    "question": f"Sample PYQ related to {topic}",
                    "year": 2023,
                    "paper": "GS2",
                    "difficulty": "medium",
                    "relevance_score": 0.8,
                    "note": "PYQ integration coming soon - this is a placeholder"
                }
            ]

            response_time = time.time() - start_time
            self._update_tool_stats("pyq", response_time, success=True)

            logger.info(f"PYQ search completed: {topic} -> {len(pyq_results)} questions (placeholder)")
            return pyq_results

        except Exception as e:
            self._update_tool_stats("pyq", time.time() - start_time, success=False)
            logger.error(f"PYQ search failed for {topic}: {e}")
            raise

    def analyze_topic_coverage(self, topic: str) -> Dict[str, Any]:
        """Analyze how well topic is covered in static knowledge."""
        start_time = time.time()

        try:
            coverage_analysis = {
                "topic": topic,
                "subject_coverage": {},
                "overall_coverage": 0.0,
                "strengths": [],
                "weaknesses": [],
                "recommendations": []
            }

            total_coverage = 0.0
            subject_count = 0

            for subject_name, subject_rag in self.upsc_system.subjects.items():
                try:
                    coverage = subject_rag.analyze_content_coverage(topic)
                    coverage_analysis["subject_coverage"][subject_name] = coverage

                    total_coverage += coverage['coverage_score']
                    subject_count += 1

                    if coverage['coverage_score'] > 0.7:
                        coverage_analysis["strengths"].append(f"Strong coverage in {subject_name}")
                    elif coverage['coverage_score'] < 0.3:
                        coverage_analysis["weaknesses"].append(f"Limited coverage in {subject_name}")

                except Exception as e:
                    logger.error(f"Coverage analysis failed for {subject_name}: {e}")

            if subject_count > 0:
                coverage_analysis["overall_coverage"] = total_coverage / subject_count

            if coverage_analysis["overall_coverage"] < 0.5:
                coverage_analysis["recommendations"].append("Consider additional static sources")
                coverage_analysis["recommendations"].append("Focus on dynamic content research")

            response_time = time.time() - start_time
            self._update_tool_stats("coverage_analysis", response_time, success=True)

            logger.info(f"Coverage analysis completed: {topic} -> {coverage_analysis['overall_coverage']:.2f}")
            return coverage_analysis

        except Exception as e:
            self._update_tool_stats("coverage_analysis", time.time() - start_time, success=False)
            logger.error(f"Coverage analysis failed for {topic}: {e}")
            raise

    def _format_subject_content(self, subject_results: Dict[str, Any]) -> List[Dict]:
        formatted_content = []
        for subject, data in subject_results.items():
            if isinstance(data, dict) and 'results' in data:
                formatted_content.append({
                    "subject": subject,
                    "content_chunks": data['results'],
                    "relevance_score": data.get('relevance_score', 0.0),
                    "source_count": data.get('count', 0)
                })
        return formatted_content

    def _assess_research_completeness(self, search_results: Dict[str, Any]) -> str:
        total_results = search_results['summary']['total_results']
        subjects_with_results = search_results['summary']['subjects_with_results']

        if total_results >= 20 and subjects_with_results >= 3:
            return "comprehensive"
        elif total_results >= 10 and subjects_with_results >= 2:
            return "adequate"
        elif total_results >= 5:
            return "basic"
        else:
            return "insufficient"

    def _identify_knowledge_gaps(self, search_results: Dict[str, Any], topic: str) -> List[str]:
        gaps = []
        expected_subjects = self.config.get_subjects_for_topic(topic)
        found_subjects = list(search_results['subject_results'].keys())

        for expected in expected_subjects:
            if expected not in found_subjects:
                gaps.append(f"No coverage found in {expected}")

        for subject, data in search_results['subject_results'].items():
            if isinstance(data, dict) and data.get('count', 0) < 3:
                gaps.append(f"Limited content in {subject}")

        return gaps

    def _suggest_dynamic_search(self, topic: str, search_results: Dict[str, Any]) -> List[str]:
        suggestions = [
            f"Latest policies and developments on {topic}",
            f"Recent government initiatives related to {topic}"
        ]

        if "Environment" in search_results['subject_results']:
            suggestions.append(f"Current environmental policies on {topic}")

        if "Economics" in search_results['subject_results']:
            suggestions.append(f"Recent economic measures related to {topic}")

        return suggestions

    def _suggest_additional_subjects(self, topic: str, current_subjects: Optional[List[str]]) -> List[str]:
        all_subjects = set(self.upsc_system.subjects.keys())
        current = set(current_subjects or [])
        taxonomy_subjects = set(self.config.get_subjects_for_topic(topic))
        suggestions = list((all_subjects | taxonomy_subjects) - current)
        return suggestions[:3]

    def _prioritize_research_areas(self, search_results: Dict[str, Any]) -> List[str]:
        priorities = []
        subject_scores = [
            (subject, data.get('relevance_score', 0.0))
            for subject, data in search_results['subject_results'].items()
            if isinstance(data, dict)
        ]
        subject_scores.sort(key=lambda x: x[1], reverse=True)

        for subject, score in subject_scores[:3]:
            if score > 0.5:
                priorities.append(f"Deep dive into {subject} content")

        return priorities

    def _update_tool_stats(self, tool_name: str, response_time: float, success: bool):
        stat_key = f"{tool_name}_calls"
        if stat_key in self._tool_stats:
            self._tool_stats[stat_key] += 1

        if success:
            self._tool_stats['successful_calls'] += 1
        else:
            self._tool_stats['failed_calls'] += 1

        total_calls = self._tool_stats['successful_calls'] + self._tool_stats['failed_calls']
        current_avg = self._tool_stats['avg_response_time']
        new_avg = (current_avg * (total_calls - 1) + response_time) / total_calls
        self._tool_stats['avg_response_time'] = new_avg

    def get_tool_stats(self) -> Dict[str, Any]:
        return {
            'tool_statistics': self._tool_stats.copy(),
            'system_performance': self.upsc_system.get_system_stats()
        }
