"""
Deep Research - AI-powered research and report generation framework.

Provides a multi-agent (supervisor + researcher) approach to intelligent
research and report generation built on LangGraph.
"""

__version__ = "0.0.15"

from . import utils
from . import multi_agent

__all__ = [
    "utils",
    "multi_agent",
]
