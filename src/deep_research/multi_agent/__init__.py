"""
Multi-agent implementation for deep research.

This module provides the multi-agent approach to research report generation,
featuring a supervisor-researcher pattern with LangGraph.
"""

from .flow import supervisor_builder

__all__ = ["supervisor_builder"]
