#!/usr/bin/env python3
"""
Standalone entry point for the Deep Research multi-agent system.

This script allows running the deep research functionality independently
from the UPSC platform.
"""

import sys
import os

# Add src directory to Python path to allow imports
src_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'src')
sys.path.insert(0, src_path)

if __name__ == "__main__":
    # Import and run the terminal chat interface
    from deep_research.terminal_chat_multi_agent import main
    main() 