"""
Topic Extractor for Deep Research Core.

This module handles topic generation from articles by wrapping
the existing topic generation functionality in a clean interface.
"""

import json
from typing import List, Dict, Any
from pathlib import Path

from ..models import TopicGenerator, ArticleMetadata, ArticleAnalysis
from ..utils.logging import LoggerMixin
from ..config import CoreConfig

# Import the existing functionality
from deep_research.utils import extract_article_content
from upsc_platform.topic_extraction.topic_generator import run_topic_generation


class TopicExtractor(LoggerMixin):
    """Extracts research topics from articles."""
    
    def __init__(self, config: CoreConfig):
        """Initialize the topic extractor.
        
        Args:
            config: Configuration for the extractor
        """
        self.config = config
        self.logger.info(f"Initialized TopicExtractor with max topics: {config.max_topics_to_research}")
    
    async def extract_topics(
        self, 
        url: str, 
        article_metadata: ArticleMetadata,
        article_analysis: ArticleAnalysis
    ) -> List[TopicGenerator]:
        """Extract research topics from an article.
        
        Args:
            url: URL of the article
            article_metadata: Article metadata
            article_analysis: Article relevancy analysis
            
        Returns:
            List of generated topics
            
        Raises:
            Exception: If topic extraction fails
        """
        try:
            self.logger.info(f"Extracting topics from article: {article_metadata.title}")
            
            # Get article content
            article_result = extract_article_content(url)
            
            if article_result is None:
                raise ValueError("Failed to extract article content")
                
            article_content, _ = article_result
            
            if not article_content:
                raise ValueError("No article content available for topic extraction")
            
            # Prepare article metadata dict
            article_meta = {
                'title': article_metadata.title,
                'url': article_metadata.url,
                'source': article_metadata.source,
                'publish_date': article_metadata.publish_date,
                'author': article_metadata.author
            }
            
            # Load knowledge base
            knowledge_base_json = self._load_knowledge_base()
            
            # Use existing POC function
            topics = await run_topic_generation(
                article_content=article_content,
                article_meta=article_meta,
                knowledge_base_json=knowledge_base_json
            )
            
            # Apply max topics limit
            if len(topics) > self.config.max_topics_to_research:
                self.logger.info(
                    f"Limiting topics from {len(topics)} to {self.config.max_topics_to_research}"
                )
                topics = topics[:self.config.max_topics_to_research]
            
            self.logger.info(f"Generated {len(topics)} research topics")
            
            # Log topics for debugging
            for i, topic in enumerate(topics, 1):
                self.logger.debug(f"Topic {i}: {topic.topic} ({topic.dimension})")
            
            return topics
            
        except Exception as e:
            self.logger.error(f"Failed to extract topics: {str(e)}")
            raise
    
    def _load_knowledge_base(self) -> Dict[str, Any]:
        """Load the knowledge base JSON file.
        
        Returns:
            Knowledge base data
            
        Raises:
            FileNotFoundError: If knowledge base file not found
            ValueError: If knowledge base file is invalid
        """
        try:
            kb_path = Path(self.config.kb_path)
            
            if not kb_path.exists():
                raise FileNotFoundError(f"Knowledge base not found: {kb_path}")
            
            with open(kb_path, 'r', encoding='utf-8') as f:
                knowledge_base = json.load(f)
            
            self.logger.debug(f"Loaded knowledge base with {len(knowledge_base)} entries")
            return knowledge_base
            
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON in knowledge base file: {e}")
        except Exception as e:
            self.logger.error(f"Failed to load knowledge base: {str(e)}")
            raise
    
    def filter_relevant_topics(
        self, 
        topics: List[TopicGenerator], 
        article_analysis: ArticleAnalysis
    ) -> List[TopicGenerator]:
        """Filter topics based on article analysis relevancy.
        
        Args:
            topics: List of generated topics
            article_analysis: Article relevancy analysis
            
        Returns:
            Filtered list of topics
        """
        if not topics:
            return topics
        
        # For now, use primary and secondary tags to filter
        relevant_tags = set(article_analysis.primary_tags + article_analysis.secondary_tags)
        
        # Simple filtering: keep topics whose keywords overlap with article tags
        filtered_topics = []
        for topic in topics:
            topic_keywords = set(keyword.lower() for keyword in topic.keywords)
            if any(tag.lower() in topic_keywords for tag in relevant_tags):
                filtered_topics.append(topic)
        
        # If no topics match, return the original list (better to have topics than none)
        if not filtered_topics:
            self.logger.warning("No topics matched relevancy filter, returning all topics")
            return topics
        
        self.logger.info(f"Filtered {len(topics)} topics to {len(filtered_topics)} relevant ones")
        return filtered_topics
    
    async def extract_and_filter_topics(
        self, 
        url: str, 
        article_metadata: ArticleMetadata,
        article_analysis: ArticleAnalysis
    ) -> List[TopicGenerator]:
        """Extract topics and filter them based on relevancy.
        
        Args:
            url: URL of the article
            article_metadata: Article metadata
            article_analysis: Article relevancy analysis
            
        Returns:
            List of filtered, relevant topics
        """
        try:
            # Extract topics
            topics = await self.extract_topics(url, article_metadata, article_analysis)
            
            # Filter based on relevancy
            filtered_topics = self.filter_relevant_topics(topics, article_analysis)
            
            return filtered_topics
            
        except Exception as e:
            self.logger.error(f"Failed to extract and filter topics: {str(e)}")
            raise 