"""
Research Engine for Deep Research Core.

This module handles deep research using the multi-agent system by wrapping
the existing multi-agent flow in a clean interface.
"""

import asyncio
import time
import uuid
import os

from langchain_core.messages import HumanMessage
from langchain_core.runnables import RunnableConfig

from ..models import TopicGenerator, ResearchReport, CoreConfig
from ..utils.logging import LoggerMixin

# Import the existing multi-agent system
from deep_research.multi_agent.flow import graph
from deep_research.multi_agent.configuration import MultiAgentConfiguration, AgenticRagConfig


# Routing table from syllabus head CODE (as emitted by topic_generator and
# article_relevancy) to the pgvector table populated by upsc_platform.ingestion.
#
# The map keys are the 33 codes defined in data/syllabus_seed/upsc_kb_v2.json.
# Multiple codes can resolve to the same physical table — this is intentional:
# UPSC's Prelims and Mains describe the same body of knowledge sliced two
# different ways, so e.g. PRE_POLITY (Prelims) and GSM2_POLITY (Mains GS2)
# both belong in the polity vector store.
#
# A value of None means the table has not been ingested yet; the caller falls
# back to web-only research in that case.
#
# This is the conservative "unlock the system" routing. The deeper question
# (single unified table + per-call subject filter, two-corpus split, reranker,
# etc.) is deferred until we have observed researcher queries to evaluate
# against. See refactor-notes/01-multi-syllabus-audit.md.
_POLITY = "upsc_knowledge_base_polity"
_BIOLOGY = "upsc_knowledge_base_biology"  # not yet ingested via unified path

SYLLABUS_HEAD_TO_TABLE = {
    # ----- Prelims -----
    "PRE_CURR_EVT": None,         # current affairs — no static corpus
    "PRE_HIST_MOD": None,         # History — corpus exists, not yet ingested
    "PRE_ART_CULT": None,         # Art & Culture — corpus exists, not yet ingested
    "PRE_GEO_PHY": None,          # Geography — corpus exists, not yet ingested
    "PRE_POLITY": _POLITY,
    "PRE_ECON_DEV": None,         # Economics — corpus exists, not yet ingested
    "PRE_ENV_ECO": None,          # Environment — corpus not present
    "PRE_SCI_GEN": _BIOLOGY,      # closest match to current Biology table
    "PRE_CSAT": None,             # CSAT — no static corpus
    # ----- Mains GS1 -----
    "GSM1_CULT": None,            # Art & Culture (Mains)
    "GSM1_MODHIS": None,          # Modern History (Mains)
    "GSM1_WRLDHIS": None,         # World History
    "GSM1_GEOG": None,            # Geography (Mains)
    "GSM1_SOC": None,             # Indian Society
    # ----- Mains GS2 -----
    "GSM2_POLITY": _POLITY,       # Constitution / Polity (Mains)
    "GSM2_GOV": _POLITY,          # Governance — Polity corpus is the closest fit
    "GSM2_SOCJUST": _POLITY,      # Welfare schemes / vulnerable sections
    "GSM2_IR": None,              # International Relations — no corpus
    # ----- Mains GS3 -----
    "GSM3_ECON": None,            # Indian Economy
    "GSM3_AGRI": None,
    "GSM3_FOOD_PROC": None,
    "GSM3_LAND": None,
    "GSM3_INFRA": None,
    "GSM3_IP_INVEST": None,
    "GSM3_SCI": _BIOLOGY,         # S&T — closest fit
    "GSM3_ENV": None,
    "GSM3_SEC": None,
    "GSM3_DM": None,
    # ----- Mains GS4 -----
    "GSM4_ETHICS": None,
    "GSM4_ATT": None,
    "GSM4_PROBITY": None,
    "GSM4_CASES": None,
    "GSM4_THINKERS": None,
}


class ResearchEngine(LoggerMixin):
    """Conducts deep research using the multi-agent system."""
    
    def __init__(self, config: CoreConfig):
        """Initialize the research engine.
        
        Args:
            config: Configuration for the research engine
        """
        self.config = config
        self.logger.info("Initialized ResearchEngine with multi-agent system")
    
    async def create_research_query(self, topic: TopicGenerator) -> str:
        """Create a research query from a topic.
        
        Args:
            topic: Topic to research
            
        Returns:
            Research query string
        """
        # Create a comprehensive research query
        query = f"""
        Research Topic: {topic.topic}
        
        UPSC Syllabus Area: {topic.mapped_syllabus_head}
        Dimension: {topic.dimension}
        
        Research Focus: {topic.why_relevant}
        
        Key Areas to Investigate:
        {', '.join(topic.keywords)}
        
        Please provide a comprehensive analysis that covers:
        1. Current status and recent developments
        2. Key stakeholders and their positions
        3. Challenges and opportunities
        4. Policy implications and recommendations
        5. Relevance to UPSC examination and governance
        
        Focus on factual accuracy, current data, and multiple perspectives.
        """
        
        return query.strip()
    
    def _resolve_syllabus_code(self, head: str | None) -> str | None:
        """Coerce a topic's mapped_syllabus_head to a canonical syllabus code.

        Defensive — topic_generator is prompted to emit codes (e.g. 'PRE_POLITY'),
        but if it regresses to emitting the human-readable label
        (e.g. 'Indian Constitution – Structure, Amendments, Comparison') we
        try a label→code reverse lookup against the syllabus seed before
        giving up. Returns None if the head cannot be resolved.
        """
        if not head:
            return None
        if head in SYLLABUS_HEAD_TO_TABLE:
            return head

        # Reverse-lookup against the syllabus seed file.
        try:
            import json as _json
            from pathlib import Path as _Path
            kb_path = _Path(self.config.kb_path)
            if not kb_path.exists():
                return None
            with kb_path.open("r", encoding="utf-8") as f:
                seed = _json.load(f)
            normalized = head.strip().lower()

            # The seed has prelims as a flat dict of {code: {label, syn}},
            # but mains is nested as {GS1: {code: {label, syn}}, GS2: ...}.
            # Walk both shapes uniformly.
            def _iter_codes(node):
                if not isinstance(node, dict):
                    return
                for k, v in node.items():
                    if isinstance(v, dict) and "label" in v:
                        yield k, v["label"]
                    elif isinstance(v, dict):
                        yield from _iter_codes(v)

            for tier in ("prelims", "mains"):
                for code, label in _iter_codes(seed.get(tier)):
                    if label.strip().lower() == normalized:
                        self.logger.warning(
                            f"topic_generator returned the syllabus LABEL "
                            f"({head!r}); coerced to code {code!r}. Fix "
                            f"the topic_generator prompt to emit codes."
                        )
                        return code
        except Exception as e:
            self.logger.debug(f"label->code reverse lookup failed: {e}")
        return None

    def _create_multi_agent_config(self, topic: "TopicGenerator | None" = None) -> MultiAgentConfiguration:
        """Create configuration for the multi-agent system.

        If a topic is supplied, agentic RAG is routed to the pgvector table
        that matches the topic's mapped_syllabus_head. If no table is yet
        ingested for that head, agentic RAG is disabled for this query and
        the system falls back to web-only research.
        """
        # Resolve the per-topic RAG table from the syllabus head mapping.
        rag_table = None
        if topic is not None:
            head_raw = getattr(topic, "mapped_syllabus_head", None)
            head = self._resolve_syllabus_code(head_raw)
            rag_table = SYLLABUS_HEAD_TO_TABLE.get(head)
            if head_raw and rag_table is None:
                self.logger.info(
                    f"No ingested RAG table for syllabus head "
                    f"{head_raw!r} (resolved={head!r}); "
                    f"falling back to web-only research."
                )

        rag_enabled = self.config.agentic_rag_enabled and rag_table is not None

        if rag_enabled:
            if not os.getenv("OPENAI_API_KEY"):
                raise ValueError("OPENAI_API_KEY is required for agentic RAG agent model")
            if not os.getenv("GOOGLE_API_KEY"):
                raise ValueError("GOOGLE_API_KEY is required for embeddings in agentic RAG")
            self.logger.info(
                f"Agentic RAG enabled; routing to table '{rag_table}'."
            )
            agentic_rag_config = AgenticRagConfig(
                kb_path=self.config.kb_path,
                table_name=rag_table,
                agent_model_id="gpt-4o-mini",
            )
        else:
            agentic_rag_config = AgenticRagConfig()
        
        return MultiAgentConfiguration(
            agentic_rag_tool_enabled=rag_enabled,
            web_search_enabled=self.config.web_search_enabled,
            search_api=self.config.search_api,  # Use as string, not enum
            number_of_queries=self.config.number_of_queries,
            ask_for_clarification=False,  # Disable for automated pipeline
            agentic_rag_config=agentic_rag_config,
        )
    
    async def conduct_research(self, topic: TopicGenerator) -> ResearchReport:
        """Conduct deep research on a topic using the multi-agent system.
        
        Args:
            topic: Topic to research
            
        Returns:
            ResearchReport with results
        """
        start_time = time.time()
        
        try:
            self.logger.info(f"Starting research for topic: {topic.topic}")
            
            # Create research query
            research_query = await self.create_research_query(topic)
            self.logger.debug(f"Research query: {research_query[:200]}...")
            
            # Create configuration (routes RAG table by topic syllabus head)
            multi_agent_config = self._create_multi_agent_config(topic)
            
            # Create runnable config
            thread_id = str(uuid.uuid4())
            runnable_config = RunnableConfig(
                configurable={
                    "thread_id": thread_id,
                    **multi_agent_config.__dict__
                }
            )
            
            # Prepare state for the multi-agent system
            state = {
                "messages": [HumanMessage(content=research_query)]
            }
            
            # Run the multi-agent research
            self.logger.info("Executing multi-agent research workflow")
            result = await graph.ainvoke(state, runnable_config)
            
            # Extract the final report
            final_report = result.get("final_report", "")
            
            if not final_report:
                raise ValueError("Multi-agent system did not produce a final report")
            
            processing_time = time.time() - start_time
            
            self.logger.info(
                f"Research completed successfully in {processing_time:.2f}s. "
                f"Report length: {len(final_report)} characters"
            )
            
            return ResearchReport(
                topic=topic.model_dump(),  # Convert TopicGenerator to dict
                research_query=research_query,
                final_report=final_report,
                success=True,
                processing_time=processing_time
            )
            
        except Exception as e:
            processing_time = time.time() - start_time
            error_msg = str(e)
            
            self.logger.error(f"Research failed for topic '{topic.topic}': {error_msg}")
            
            return ResearchReport(
                topic=topic.model_dump(),  # Convert TopicGenerator to dict
                research_query=research_query if 'research_query' in locals() else "",
                final_report="",
                success=False,
                error_message=error_msg,
                processing_time=processing_time
            )
    
    async def conduct_parallel_research(self, topics: list[TopicGenerator]) -> list[ResearchReport]:
        """Conduct research on multiple topics in parallel.
        
        Args:
            topics: List of topics to research
            
        Returns:
            List of research reports
        """
        if not self.config.parallel_research or len(topics) <= 1:
            # Sequential processing
            reports = []
            for topic in topics:
                report = await self.conduct_research(topic)
                reports.append(report)
            return reports
        
        # Parallel processing
        self.logger.info(f"Starting parallel research for {len(topics)} topics")
        
        tasks = [self.conduct_research(topic) for topic in topics]
        reports = await asyncio.gather(*tasks, return_exceptions=True)
        
        # Handle any exceptions
        final_reports = []
        for i, report in enumerate(reports):
            if isinstance(report, Exception):
                self.logger.error(f"Parallel research failed for topic {i}: {str(report)}")
                # Create a failed report
                failed_report = ResearchReport(
                    topic=topics[i],
                    research_query="",
                    final_report="",
                    success=False,
                    error_message=str(report)
                )
                final_reports.append(failed_report)
            else:
                final_reports.append(report)
        
        return final_reports 