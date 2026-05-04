"""
Article Processor for Deep Research Core.

This module handles article extraction and relevancy analysis by wrapping
the existing article_relevancy functionality in a clean interface.
"""

from pathlib import Path

from ..models import ArticleAnalysis, ArticleMetadata
from ..utils.logging import LoggerMixin
from ..config import CoreConfig

# Import the existing functionality
from deep_research.utils import extract_article_content
from upsc_platform.news_processing.article_relevancy import run_relevancy_check


class ArticleProcessor(LoggerMixin):
    """Processes articles for relevancy analysis."""
    
    def __init__(self, config: CoreConfig):
        """Initialize the article processor.
        
        Args:
            config: Configuration for the processor
        """
        self.config = config
        self.logger.info(f"Initialized ArticleProcessor with relevancy threshold: {config.relevancy_threshold}")
    
    async def extract_article_content(self, url: str) -> tuple[str, ArticleMetadata]:
        """Extract content and metadata from an article URL.
        
        Args:
            url: URL of the article to extract
            
        Returns:
            Tuple of (content, metadata)
            
        Raises:
            Exception: If article extraction fails
        """
        try:
            self.logger.info(f"Extracting content from URL: {url}")
            
            # Use existing utility function
            result = extract_article_content(url)
            
            if result is None:
                raise ValueError("Failed to extract article content")
                
            content, metadata_dict = result
            
            # Extract metadata from trafilatura Document object
            metadata = ArticleMetadata(
                title=getattr(metadata_dict, 'title', 'Unknown Title'),
                url=url,
                source=getattr(metadata_dict, 'sitename', None),
                publish_date=getattr(metadata_dict, 'date', None),
                author=getattr(metadata_dict, 'author', None)
            )
            
            if not content or len(content) < 100:
                raise ValueError("Article content is too short or empty")
            
            self.logger.info(f"Successfully extracted {len(content)} characters from article")
            return content, metadata
            
        except Exception as e:
            self.logger.error(f"Failed to extract article content: {str(e)}")
            raise
    
    async def analyze_relevancy(self, url: str) -> ArticleAnalysis:
        """Analyze article relevancy using existing POC functionality.
        
        Args:
            url: URL of the article to analyze
            
        Returns:
            ArticleAnalysis with relevancy score and details
            
        Raises:
            Exception: If relevancy analysis fails
        """
        try:
            self.logger.info(f"Analyzing relevancy for URL: {url}")
            
            # Ensure knowledge base path exists
            kb_path = self.config.kb_path
            if not Path(kb_path).exists():
                raise FileNotFoundError(f"Knowledge base not found: {kb_path}")
            
            # Use existing POC function
            analysis = await run_relevancy_check(url, kb_path)
            
            self.logger.info(
                f"Relevancy analysis complete. Score: {analysis.relevance_score:.3f}, "
                f"Primary tags: {len(analysis.primary_tags)}, "
                f"Secondary tags: {len(analysis.secondary_tags)}"
            )
            
            return analysis
            
        except Exception as e:
            self.logger.error(f"Failed to analyze article relevancy: {str(e)}")
            raise
    
    async def process_article(self, url: str) -> tuple[ArticleAnalysis, ArticleMetadata]:
        """Complete article processing: extraction and relevancy analysis.
        
        Args:
            url: URL of the article to process
            
        Returns:
            Tuple of (analysis, metadata)
            
        Raises:
            Exception: If processing fails
        """
        try:
            self.logger.info(f"Starting complete article processing for: {url}")
            
            # Extract content and metadata
            content, metadata = await self.extract_article_content(url)
            
            # Analyze relevancy
            analysis = await self.analyze_relevancy(url)
            
            # Check if article meets relevancy threshold
            if analysis.relevance_score < self.config.relevancy_threshold:
                self.logger.warning(
                    f"Article relevancy score {analysis.relevance_score:.3f} "
                    f"below threshold {self.config.relevancy_threshold}"
                )
            else:
                self.logger.info(
                    f"Article passes relevancy threshold: {analysis.relevance_score:.3f} "
                    f">= {self.config.relevancy_threshold}"
                )
            
            return analysis, metadata
            
        except Exception as e:
            self.logger.error(f"Failed to process article: {str(e)}")
            raise
    
    def is_relevant(self, analysis: ArticleAnalysis) -> bool:
        """Check if an article is relevant based on configuration.
        
        Args:
            analysis: Article analysis result
            
        Returns:
            True if article meets relevancy threshold
        """
        return analysis.relevance_score >= self.config.relevancy_threshold 