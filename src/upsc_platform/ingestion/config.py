"""
UPSC Configuration
=================

Configuration and settings for the UPSC Knowledge System.
Defines subjects, topic mappings, and system parameters.
"""

from dataclasses import dataclass, field
from typing import Dict, List, Any, Optional
from enum import Enum


class GSPaper(Enum):
    """UPSC General Studies Papers"""
    GS1 = "GS1"
    GS2 = "GS2"
    GS3 = "GS3"
    GS4 = "GS4"
    PRELIMS = "PRELIMS"
    ALL = "ALL"


class UPSCSubject(Enum):
    """UPSC Subjects"""
    HISTORY = "History"
    GEOGRAPHY = "Geography"
    POLITY = "Polity"
    ECONOMICS = "Economics"
    ENVIRONMENT = "Environment"
    SCIENCE_TECH = "Science_Technology"
    INTERNATIONAL_RELATIONS = "International_Relations"
    ETHICS = "Ethics"
    BIOLOGY = "Biology"
    CURRENT_AFFAIRS = "Current_Affairs"


@dataclass
class SubjectConfig:
    """Configuration for individual subjects"""
    name: str
    gs_papers: List[GSPaper]
    priority: int  # 1 = highest priority
    data_sources: List[str] = field(default_factory=list)
    cross_subject_topics: List[str] = field(default_factory=list)


@dataclass
class UPSCConfig:
    """Main configuration for UPSC Knowledge System"""

    # Database settings
    db_url: str = "postgresql+psycopg://agno_user:agno_pass@localhost:5432/agno_db"
    table_name: str = "upsc_knowledge_base"

    # Data paths
    data_path: str = "data/books"
    biology_data_path: str = "data/books/Biology"

    # Search and retrieval settings
    search_type: str = "hybrid"
    num_documents: int = 15
    chunk_size: int = 1000
    chunk_overlap: int = 100

    # Performance settings
    enable_async: bool = True
    enable_caching: bool = True
    cache_ttl: int = 3600  # 1 hour
    max_concurrent_queries: int = 100

    # Agent integration settings
    enable_agent_tools: bool = True
    enable_cross_subject_search: bool = True
    enable_pyq_integration: bool = True

    # Content processing settings
    enable_metadata_enhancement: bool = True
    enable_visual_content: bool = False  # Future feature
    enable_multilingual: bool = False    # Future feature

    # Subject configurations
    subjects: Dict[str, SubjectConfig] = field(default_factory=lambda: {
        "History": SubjectConfig(
            name="History",
            gs_papers=[GSPaper.GS1, GSPaper.PRELIMS],
            priority=1,
            data_sources=["NCERT", "Bipin_Chandra", "Spectrum"],
            cross_subject_topics=["Freedom_Movement", "Constitution", "Culture"]
        ),
        "Geography": SubjectConfig(
            name="Geography",
            gs_papers=[GSPaper.GS1, GSPaper.PRELIMS],
            priority=1,
            data_sources=["NCERT", "GC_Leong", "Majid_Hussain"],
            cross_subject_topics=["Climate_Change", "Natural_Resources", "Agriculture"]
        ),
        "Polity": SubjectConfig(
            name="Polity",
            gs_papers=[GSPaper.GS2, GSPaper.PRELIMS],
            priority=1,
            data_sources=["Laxmikanth", "NCERT_Polity"],
            cross_subject_topics=["Governance", "Constitution", "Democracy"]
        ),
        "Economics": SubjectConfig(
            name="Economics",
            gs_papers=[GSPaper.GS3, GSPaper.PRELIMS],
            priority=1,
            data_sources=["Ramesh_Singh", "Economic_Survey", "NCERT_Economics"],
            cross_subject_topics=["Budget", "Monetary_Policy", "Development"]
        ),
        "Environment": SubjectConfig(
            name="Environment",
            gs_papers=[GSPaper.GS3, GSPaper.PRELIMS],
            priority=1,
            data_sources=["Shankar_Environment", "NCERT_Environment"],
            cross_subject_topics=["Climate_Change", "Sustainable_Development", "Pollution"]
        ),
        "Biology": SubjectConfig(
            name="Biology",
            gs_papers=[GSPaper.GS3, GSPaper.PRELIMS],
            priority=2,
            data_sources=["NCERT_Biology"],
            cross_subject_topics=["Biotechnology", "Health", "Biodiversity"]
        )
    })

    # UPSC Topic Taxonomy
    topic_taxonomy: Dict[str, List[str]] = field(default_factory=lambda: {
        "Climate_Change": ["Environment", "Geography", "International_Relations"],
        "Governance": ["Polity", "Economics", "Ethics"],
        "Constitution": ["Polity", "History", "Ethics"],
        "Economic_Development": ["Economics", "Geography", "Polity"],
        "Biotechnology": ["Biology", "Science_Tech", "Ethics"],
        "International_Relations": ["International_Relations", "Geography", "Economics"],
        "Sustainable_Development": ["Environment", "Economics", "Geography"],
        "Digital_India": ["Science_Tech", "Governance", "Economics"],
        "Social_Justice": ["Polity", "History", "Ethics"],
        "Security": ["International_Relations", "Science_Tech", "Geography"]
    })

    # Performance thresholds
    performance_targets: Dict[str, float] = field(default_factory=lambda: {
        "search_response_time": 0.5,  # seconds
        "agent_tool_response_time": 0.2,  # seconds
        "cross_subject_search_time": 1.0,  # seconds
        "content_loading_time": 30.0,  # seconds per book
        "cache_hit_rate": 0.8  # 80%
    })

    def get_subject_config(self, subject: str) -> Optional[SubjectConfig]:
        """Get configuration for a specific subject"""
        return self.subjects.get(subject)

    def get_subjects_for_topic(self, topic: str) -> List[str]:
        """Get subjects that cover a specific topic"""
        return self.topic_taxonomy.get(topic, [])

    def get_subjects_by_gs_paper(self, gs_paper: GSPaper) -> List[str]:
        """Get subjects that belong to a specific GS paper"""
        subjects = []
        for subject_name, config in self.subjects.items():
            if gs_paper in config.gs_papers or GSPaper.ALL in config.gs_papers:
                subjects.append(subject_name)
        return subjects

    def get_high_priority_subjects(self) -> List[str]:
        """Get subjects with priority 1 (highest priority)"""
        return [name for name, config in self.subjects.items() if config.priority == 1]


# Default configuration instance
DEFAULT_UPSC_CONFIG = UPSCConfig()
