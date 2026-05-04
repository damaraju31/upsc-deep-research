"""
Data models for Deep Research Core.

This module contains all the Pydantic models used throughout the system,
providing type safety and validation for data structures.
"""

from typing import List, Optional, Dict, Any
from pydantic import BaseModel
from enum import Enum
from dataclasses import dataclass


class OutputFormat(Enum):
    """Output format options for reports."""
    JSON = "json"
    MARKDOWN = "markdown"
    BOTH = "both"


# Article Processing Models
class Evidence(BaseModel):
    """Evidence linking article content to knowledge base."""
    kb_code: str
    kb_phrase: str


class ArticleAnalysis(BaseModel):
    """Result of article relevancy analysis."""
    relevance_score: float
    primary_tags: List[str]
    secondary_tags: List[str]
    justification: str
    evidence: List[Evidence]


class ArticleMetadata(BaseModel):
    """Metadata for processed articles."""
    title: str
    url: str
    source: Optional[str] = None
    publish_date: Optional[str] = None
    author: Optional[str] = None


# Topic Generation Models
class TopicGenerator(BaseModel):
    """Generated research topic from article analysis."""
    topic: str
    mapped_syllabus_head: str
    dimension: str
    why_relevant: str
    keywords: List[str]


# Research Models
class ResearchReport(BaseModel):
    """Research report for a single topic."""
    topic: TopicGenerator
    research_query: str
    final_report: str
    success: bool
    error_message: Optional[str] = None
    processing_time: Optional[float] = None


# Pipeline Models
class PipelineResult(BaseModel):
    """Complete result from the research pipeline."""
    article_url: str
    article_metadata: Optional[Dict[str, Any]]
    article_analysis: Optional[Dict[str, Any]]
    generated_topics: List[Dict[str, Any]]
    research_reports: List[Dict[str, Any]]
    pipeline_success: bool
    total_processing_time: float
    config_used: Dict[str, Any]


# Configuration Models
@dataclass
class CoreConfig:
    """Core configuration for the Deep Research system."""
    # Article processing
    relevancy_threshold: float = 0.35
    # Repo-relative path to the canonical UPSC syllabus seed. Override via
    # AGENTIC_RAG_KB_PATH or by passing kb_path explicitly to CoreConfig.
    kb_path: str = "data/syllabus_seed/upsc_kb_v2.json"
    
    # Topic generation
    max_topics_to_research: int = 3
    parallel_research: bool = False
    
    # Research configuration
    agentic_rag_enabled: bool = True
    web_search_enabled: bool = True
    search_api: str = "tavily"
    number_of_queries: int = 3
    
    # Output options
    output_format: OutputFormat = OutputFormat.MARKDOWN
    save_results: bool = True
    output_dir: str = "pipeline_results"
    
    # LLM Configuration
    writer_provider: str = "google_genai"
    writer_model: str = "gemini-2.5-flash"
    
    # Logging and debugging
    verbose: bool = False
    log_level: str = "INFO"
    

# Error Models
class ProcessingError(BaseModel):
    """Error information for failed processing steps."""
    step: str
    error_message: str
    error_type: str
    timestamp: str 