import os
from enum import Enum
from dataclasses import dataclass, fields, field
from typing import Any, Optional, Dict, Literal

from langchain_core.runnables import RunnableConfig


def get_config_value(value):
    """
    Helper function to handle string, dict, and enum cases of configuration values
    """
    if isinstance(value, str):
        return value
    elif isinstance(value, dict):
        return value
    else:
        return value.value


class SearchAPI(Enum):
    PERPLEXITY = "perplexity"
    TAVILY = "tavily"
    EXA = "exa"
    ARXIV = "arxiv"
    PUBMED = "pubmed"
    LINKUP = "linkup"
    DUCKDUCKGO = "duckduckgo"
    GOOGLESEARCH = "googlesearch"
    NONE = "none"


@dataclass(kw_only=True)
class AgenticRagConfig:
    """Configuration for the Agentic RAG pipeline."""
    db_url: str = field(default_factory=lambda: os.getenv("AGENTIC_RAG_DB_URL", "postgresql+psycopg2://agno_user:agno_pass@localhost:5432/agno_db"))
    table_name: str = field(default_factory=lambda: os.getenv("AGENTIC_RAG_TABLE_NAME", "biology_knowledge"))
    # kb_path is the JSON knowledge file the agno PgVector lazy-load reads.
    # Default points at the repo-local syllabus seed; override via the
    # AGENTIC_RAG_KB_PATH env var or by passing kb_path explicitly when
    # constructing AgenticRagConfig.
    kb_path: str = field(default_factory=lambda: os.getenv("AGENTIC_RAG_KB_PATH", "data/syllabus_seed/upsc_kb_v2.json"))
    agent_model_id: str = field(default_factory=lambda: os.getenv("AGENTIC_RAG_MODEL", "gpt-4o-mini"))

    
@dataclass(kw_only=True)
class MultiAgentConfiguration:
    """Configuration for the multi-agent implementation (multi_agent.py)."""
    # Common configuration
    search_api: SearchAPI = SearchAPI.TAVILY
    search_api_config: Optional[Dict[str, Any]] = None
    process_search_results: Literal["summarize", "split_and_rerank"] | None = None
    summarization_model_provider: str = "openai"
    summarization_model: str = "gpt-4.1-mini"
    include_source_str: bool = False
    
    # Multi-agent specific configuration
    number_of_queries: int = 2 # Number of search queries to generate per section
    supervisor_model: str = "openai:gpt-4.1-mini"
    researcher_model: str = "openai:gpt-4.1-mini"
    topic_extractor_model: str = "openai:gpt-4o-mini"
    ask_for_clarification: bool = False # Whether to ask for clarification from the user
    # MCP server configuration
    mcp_server_config: Optional[Dict[str, Any]] = None
    mcp_prompt: Optional[str] = None
    mcp_tools_to_include: Optional[list[str]] = None
    # Tool enablement flags - Enable agentic RAG by default
    agentic_rag_tool_enabled: bool = True
    web_search_enabled: bool = True  # New flag for web search enablement
    agentic_rag_config: AgenticRagConfig = field(
        default_factory=lambda: AgenticRagConfig(),
        metadata={"description": "Configuration for the Agentic RAG tool. Required when agentic_rag_tool_enabled is True."}
    )

    @classmethod
    def from_runnable_config(
        cls, config: Optional[RunnableConfig] = None
    ) -> "MultiAgentConfiguration":
        """Create a MultiAgentConfiguration instance from a RunnableConfig."""
        configurable = (
            config["configurable"] if config and "configurable" in config else {}
        )
        values: dict[str, Any] = {
            f.name: os.environ.get(f.name.upper(), configurable.get(f.name))
            for f in fields(cls)
            if f.init
        }
        return cls(**{k: v for k, v in values.items() if v is not None})
