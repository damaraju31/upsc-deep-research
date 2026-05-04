"""
Deep Research Core

A simplified, script-based implementation of the Deep Research UPSC Platform.
This module provides clean, modular access to the sophisticated AI research capabilities
while maintaining simplicity and ease of use.
"""

from .pipeline import ResearchPipeline, create_pipeline
from .config import ConfigManager, create_config_manager, get_default_config
from .models import (
    CoreConfig, PipelineResult, ArticleAnalysis, TopicGenerator, 
    ResearchReport, OutputFormat
)

__version__ = "1.0.0"
__author__ = "Deep Research Team"

__all__ = [
    "ResearchPipeline",
    "create_pipeline", 
    "ConfigManager",
    "create_config_manager",
    "get_default_config",
    "CoreConfig",
    "PipelineResult",
    "ArticleAnalysis", 
    "TopicGenerator",
    "ResearchReport",
    "OutputFormat"
] 