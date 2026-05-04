"""
UPSC Preparation Platform

An AI-powered comprehensive ecosystem for UPSC Civil Services exam preparation,
featuring intelligent content generation, advanced topic extraction, and data-driven insights.
"""

__version__ = "1.0.0"
__author__ = "UPSC Platform Team"
__description__ = "AI-powered UPSC preparation platform with multi-agent research capabilities"

# Core modules
from .core import *
from .agents import *
from .utils import *

# Package metadata
__all__ = [
    "core",
    "agents",
    "utils",
] 