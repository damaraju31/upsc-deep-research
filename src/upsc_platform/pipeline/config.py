"""
Configuration management for Deep Research Core.

This module provides centralized configuration management with support for
environment variables, configuration files, and runtime overrides.
"""

import os
import json
from typing import Dict, Any, Optional
from pathlib import Path
from dotenv import load_dotenv

from .models import CoreConfig, OutputFormat


class ConfigManager:
    """Manages configuration for the Deep Research system."""
    
    def __init__(self, config_file: Optional[str] = None):
        """Initialize configuration manager.
        
        Args:
            config_file: Optional path to JSON configuration file
        """
        load_dotenv()  # Load environment variables
        self._config_file = config_file
        self._config = self._load_config()
    
    def _load_config(self) -> CoreConfig:
        """Load configuration from various sources."""
        # Start with defaults
        config_dict = {}
        
        # Load from file if provided
        if self._config_file and Path(self._config_file).exists():
            with open(self._config_file, 'r') as f:
                config_dict.update(json.load(f))
        
        # Override with environment variables
        env_overrides = self._get_env_overrides()
        config_dict.update(env_overrides)
        
        return CoreConfig(**config_dict)
    
    def _get_env_overrides(self) -> Dict[str, Any]:
        """Get configuration overrides from environment variables."""
        env_mapping = {
            'DEEP_RESEARCH_RELEVANCY_THRESHOLD': ('relevancy_threshold', float),
            'DEEP_RESEARCH_KB_PATH': ('kb_path', str),
            'DEEP_RESEARCH_MAX_TOPICS': ('max_topics_to_research', int),
            'DEEP_RESEARCH_PARALLEL_RESEARCH': ('parallel_research', lambda x: x.lower() == 'true'),
            'DEEP_RESEARCH_AGENTIC_RAG': ('agentic_rag_enabled', lambda x: x.lower() == 'true'),
            'DEEP_RESEARCH_WEB_SEARCH': ('web_search_enabled', lambda x: x.lower() == 'true'),
            'DEEP_RESEARCH_SEARCH_API': ('search_api', str),
            'DEEP_RESEARCH_NUM_QUERIES': ('number_of_queries', int),
            'DEEP_RESEARCH_OUTPUT_FORMAT': ('output_format', lambda x: OutputFormat(x)),
            'DEEP_RESEARCH_SAVE_RESULTS': ('save_results', lambda x: x.lower() == 'true'),
            'DEEP_RESEARCH_OUTPUT_DIR': ('output_dir', str),
            'DEEP_RESEARCH_WRITER_PROVIDER': ('writer_provider', str),
            'DEEP_RESEARCH_WRITER_MODEL': ('writer_model', str),
            'DEEP_RESEARCH_VERBOSE': ('verbose', lambda x: x.lower() == 'true'),
            'DEEP_RESEARCH_LOG_LEVEL': ('log_level', str),
        }
        
        overrides = {}
        for env_var, (config_key, converter) in env_mapping.items():
            value = os.getenv(env_var)
            if value is not None:
                try:
                    overrides[config_key] = converter(value)
                except (ValueError, TypeError) as e:
                    print(f"Warning: Invalid value for {env_var}: {value}. Error: {e}")
        
        return overrides
    
    @property
    def config(self) -> CoreConfig:
        """Get the current configuration."""
        return self._config
    
    def update_config(self, **kwargs) -> None:
        """Update configuration with new values."""
        config_dict = self._config.__dict__.copy()
        config_dict.update(kwargs)
        self._config = CoreConfig(**config_dict)
    
    def save_config(self, file_path: str) -> None:
        """Save current configuration to a file."""
        config_dict = self._config.__dict__.copy()
        # Convert enum to string for JSON serialization
        if isinstance(config_dict.get('output_format'), OutputFormat):
            config_dict['output_format'] = config_dict['output_format'].value
        
        with open(file_path, 'w') as f:
            json.dump(config_dict, f, indent=2)
    
    def get_knowledge_base_path(self) -> str:
        """Get the knowledge base path, ensuring it exists."""
        kb_path = self._config.kb_path
        if not Path(kb_path).exists():
            raise FileNotFoundError(f"Knowledge base file not found: {kb_path}")
        return kb_path
    
    def get_output_directory(self) -> Path:
        """Get output directory, creating it if necessary."""
        output_dir = Path(self._config.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        return output_dir


def get_default_config() -> CoreConfig:
    """Get default configuration."""
    return CoreConfig()


def create_config_manager(config_file: Optional[str] = None) -> ConfigManager:
    """Create a configuration manager instance."""
    return ConfigManager(config_file) 