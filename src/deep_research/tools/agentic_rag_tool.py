import os
import sys
import logging
import asyncio
import hashlib
from typing import Dict, Optional
from pathlib import Path

# Add src to path for imports
current_file = Path(__file__).resolve()
src_path = current_file.parent.parent.parent
sys.path.insert(0, str(src_path))

from langchain_core.tools import tool
from langsmith import traceable

from deep_research.multi_agent.configuration import AgenticRagConfig

# agno is a heavy optional dep used only when an agentic RAG tool is
# constructed. We import it lazily inside the constructor so the rest
# of the deep_research package (chat, web search, utils) can be used
# without agno installed.
# Type-only references in annotations use the Optional[...] hint, so
# we keep them as 'Any' at module load and the real types resolve at
# instantiation time.

# Configure logging
logger = logging.getLogger(__name__)

# Custom exceptions for better error handling
class AgenticRAGError(Exception):
    """Base exception for Agentic RAG errors."""
    pass

class ConfigurationError(AgenticRAGError):
    """Raised when configuration is invalid."""
    pass

class InitializationError(AgenticRAGError):
    """Raised when service initialization fails."""
    pass

class QueryError(AgenticRAGError):
    """Raised when query processing fails."""
    pass


class AgenticRAGService:
    """
    Service class that manages the lifecycle of RAG components.
    Implements lazy initialization and caching for performance.
    """
    
    # Class-level registry for service instances
    _instances: Dict[str, 'AgenticRAGService'] = {}
    _locks: Dict[str, asyncio.Lock] = {}
    
    def __init__(self, config: AgenticRagConfig):
        self.config = config
        self._vector_db = None  # set in _initialize_agent (agno PgVector)
        self._knowledge_base = None  # set in _initialize_agent (agno JSONKnowledgeBase)
        self._agent: Optional[Agent] = None
        self._agent_model = None
        self._initialized = False
        
        # Validate configuration on creation
        self._validate_config()
    
    def _validate_config(self) -> None:
        """Validate the configuration parameters."""
        if not self.config.kb_path:
            raise ConfigurationError("Knowledge base path (kb_path) is required")
        
        if not Path(self.config.kb_path).exists():
            raise ConfigurationError(f"Knowledge base file not found: {self.config.kb_path}")
        
        if not self.config.db_url:
            raise ConfigurationError("Database URL (db_url) is required")
        
        if not self.config.table_name:
            raise ConfigurationError("Table name (table_name) is required")
        
        # Check for Google API key (updated from OpenAI)
        if not os.getenv("GOOGLE_API_KEY"):
            raise ConfigurationError("GOOGLE_API_KEY environment variable not set")
    
    @classmethod
    def _generate_cache_key(cls, config: AgenticRagConfig) -> str:
        """Generate a unique cache key for the configuration."""
        key_data = f"{config.kb_path}:{config.table_name}:{config.db_url}:{config.agent_model_id}"
        return hashlib.md5(key_data.encode()).hexdigest()
    
    @classmethod
    async def get_service(cls, config: AgenticRagConfig) -> 'AgenticRAGService':
        """
        Get or create a service instance for the given configuration.
        Thread-safe singleton pattern with lazy initialization.
        """
        cache_key = cls._generate_cache_key(config)
        
        # Get or create lock for this cache key
        if cache_key not in cls._locks:
            cls._locks[cache_key] = asyncio.Lock()
        
        async with cls._locks[cache_key]:
            if cache_key not in cls._instances:
                logger.info(f"Creating new AgenticRAGService instance for {config.kb_path}")
                service = cls(config)
                await service._initialize()
                cls._instances[cache_key] = service
            else:
                logger.debug(f"Reusing existing AgenticRAGService instance for {config.kb_path}")
        
        return cls._instances[cache_key]
    
    async def _initialize(self) -> None:
        """Initialize the RAG components with Google embeddings and flexible agent model."""
        if self._initialized:
            return
        
        try:
            logger.info("Initializing AgenticRAG components...")
            
            # Always use Google embeddings for consistency with UPSC data
            google_api_key = os.getenv("GOOGLE_API_KEY")
            if not google_api_key:
                raise ConfigurationError("GOOGLE_API_KEY environment variable is required for embeddings")

            # Lazy-import agno so that this module is importable without agno
            # installed. agno is required only at agent-construction time.
            from agno.knowledge.knowledge import Knowledge
            from agno.knowledge.embedder.google import GeminiEmbedder
            from agno.vectordb.pgvector import PgVector, SearchType
            from agno.agent import Agent
            from agno.models.openai import OpenAIChat
            from agno.models.google.gemini import Gemini
            from agno.tools.knowledge import KnowledgeTools

            logger.info("Using Gemini embeddings for vector database")

            # Use the same embedder configuration as the ingestion path so
            # query-side embeddings live in the same vector space as the
            # stored documents (3072 dim, RETRIEVAL_DOCUMENT task_type).
            self._vector_db = PgVector(
                table_name=self.config.table_name,
                db_url=self.config.db_url,
                search_type=SearchType.hybrid,
                embedder=GeminiEmbedder(
                    id="gemini-embedding-001",
                    dimensions=3072,
                    task_type="RETRIEVAL_DOCUMENT",
                    api_key=google_api_key,
                ),
            )
            
            # Choose agent model based on configuration and available API keys
            agent_model_id = self.config.agent_model_id
            
            if agent_model_id.startswith("gpt") or agent_model_id.startswith("openai"):
                # Use OpenAI model for agent
                openai_api_key = os.getenv("OPENAI_API_KEY")
                if not openai_api_key:
                    raise ConfigurationError("OPENAI_API_KEY environment variable is required for OpenAI models")
                
                logger.debug(f"Initializing agent with OpenAI model: {agent_model_id}")
                self._agent_model = OpenAIChat(id=agent_model_id, api_key=openai_api_key)
                
            else:
                # Use Google model for agent
                logger.debug(f"Initializing agent with Google model: {agent_model_id}")
                self._agent_model = Gemini(id=agent_model_id, api_key=google_api_key)
            
            # Initialize knowledge base
            logger.debug("Initializing knowledge base...")
            self._knowledge_base = Knowledge(
                vector_db=self._vector_db,
            )

            # Initialize agent with knowledge tools
            logger.debug("Initializing agent with knowledge tools...")
            knowledge_tools = KnowledgeTools(
                knowledge=self._knowledge_base,
                enable_think=True,
                enable_search=True,
                enable_analyze=True,
            )
            
            self._agent = Agent(
                model=self._agent_model,
                # agno 2.x renamed `goal` -> `instructions` and dropped
                # `show_tool_calls` / `add_history_to_messages`.
                instructions=(
                    "You are a UPSC research assistant. Answer questions ONLY "
                    "from the provided knowledge base (NCERT / Laxmikant / standard "
                    "UPSC reference materials). Do NOT answer using outside "
                    "knowledge. If the knowledge base does not contain the answer, "
                    "say so explicitly rather than fabricating. Cite the book "
                    "title and page number from each retrieved document's metadata "
                    "when possible."
                ),
                tools=[knowledge_tools],
                debug_mode=False,
            )
            
            self._initialized = True
            logger.info(f"AgenticRAG components initialized successfully with model: {agent_model_id}")
            
        except Exception as e:
            logger.error(f"Failed to initialize AgenticRAG components: {e}")
            raise InitializationError(f"Failed to initialize RAG service: {e}") from e
    
    @traceable
    async def query(self, question: str) -> str:
        """
        Process a query using the initialized RAG components.
        
        Args:
            question: The question to answer
            
        Returns:
            The answer based on the knowledge base
            
        Raises:
            QueryError: If query processing fails
        """
        # Validate input
        if not question or not question.strip():
            raise QueryError("Question cannot be empty")
        
        if not self._initialized:
            raise QueryError("Service not initialized")
        
        try:
            logger.debug(f"Processing query: {question[:100]}...")
            start_time = asyncio.get_event_loop().time()
            
            # Process the query
            response = await self._agent.arun(question.strip())
            
            # Log performance metrics
            processing_time = asyncio.get_event_loop().time() - start_time
            logger.info(f"Query processed successfully in {processing_time:.2f}s")
            
            # Extract content from RunResponse object
            if hasattr(response, 'content'):
                return response.content
            else:
                return str(response)
            
        except Exception as e:
            logger.error(f"Query processing failed: {e}")
            raise QueryError(f"Failed to process query: {e}") from e
    
    async def load_knowledge_base(self, recreate: bool = True) -> None:
        """
        Load the knowledge base into the vector database.
        
        Args:
            recreate: Whether to recreate the vector database table
        """
        if not self._initialized:
            await self._initialize()
        
        try:
            logger.info("Loading knowledge base into vector database...")
            # agno 2.x removed aload(); use add_content_async(path=...) to
            # ingest the JSON file at kb_path into the vector store.
            await self._knowledge_base.add_content_async(
                path=self.config.kb_path,
                upsert=not recreate,
            )
            logger.info("Knowledge base loaded successfully")
        except Exception as e:
            logger.error(f"Failed to load knowledge base: {e}")
            raise InitializationError(f"Failed to load knowledge base: {e}") from e


# --- Factory Function (Maintains Backward Compatibility) ---

@traceable
def get_agentic_rag_tool(config: AgenticRagConfig):
    """
    Factory function to create the agentic_rag_tool with a specific configuration.
    
    Args:
        config: Configuration for the RAG service
        
    Returns:
        A LangChain tool function for use in agents
    """
    
    @tool
    async def upsc_knowledge_base_search(question: str) -> str:
        """Search the UPSC syllabus knowledge base (NCERT textbooks, Laxmikant, and other standard UPSC reference materials) for authoritative, citation-grade information on Indian polity, constitution, history, geography, economics, and related civil services exam topics.

        STRONGLY PREFER this tool over web search when the question is about:
        - Constitutional articles, amendments, schedules, parliamentary procedures
        - Established UPSC syllabus concepts (definitions, classifications, principles)
        - Foundational facts from standard UPSC reference materials
        - "What does the Constitution say about X" / "How does Y work in Indian governance"
        - Anything covered in NCERT or Laxmikant — these are the canonical UPSC sources

        Use web search instead ONLY for:
        - News from after the textbook cutoff (recent bills, court rulings, current affairs)
        - Live data or breaking events
        - Topics outside the standard UPSC syllabus

        For most UPSC research, you should call THIS tool first, then supplement with web
        search only if you need recent developments. Citations from this knowledge base
        are higher-quality than blog posts because they come from the same materials
        UPSC examiners use.

        Args:
            question: A specific, focused question. Phrase as you would a UPSC exam
                      question, e.g. "What is the procedure for amending Article 368?"
                      not "tell me about the constitution".

        Returns:
            A detailed answer grounded in the UPSC reference corpus, with implicit
            sourcing from NCERT/Laxmikant content.
        """
        try:
            # Get or create service instance
            service = await AgenticRAGService.get_service(config)
            
            # Process the query
            return await service.query(question)
            
        except AgenticRAGError as e:
            # Return user-friendly error message for RAG-specific errors
            logger.error(f"AgenticRAG error: {e}")
            return f"I apologize, but I encountered an issue while processing your question: {e}"
            
        except Exception as e:
            # Handle unexpected errors gracefully
            logger.error(f"Unexpected error in upsc_knowledge_base_search: {e}")
            return "I apologize, but I encountered an unexpected error while processing your question. Please try again later."

    return upsc_knowledge_base_search


# --- Utility Functions for Service Management ---

async def clear_service_cache() -> None:
    """Clear all cached service instances. Useful for testing or configuration changes."""
    AgenticRAGService._instances.clear()
    AgenticRAGService._locks.clear()
    logger.info("Service cache cleared")

def get_service_stats() -> Dict[str, int]:
    """Get statistics about cached service instances."""
    return {
        "active_services": len(AgenticRAGService._instances),
        "active_locks": len(AgenticRAGService._locks)
    } 