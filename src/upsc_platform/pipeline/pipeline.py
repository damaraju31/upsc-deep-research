"""
Main Pipeline for Deep Research Core.

This module orchestrates the complete research pipeline by coordinating
all the processing components.
"""

import asyncio
import time
from typing import List, Optional
from pathlib import Path

from .models import PipelineResult
from .config import ConfigManager
from .utils.logging import LoggerMixin, setup_logging
from .processors.article_processor import ArticleProcessor
from .processors.topic_extractor import TopicExtractor
from .processors.research_engine import ResearchEngine
from .processors.report_generator import ReportGenerator


class ResearchPipeline(LoggerMixin):
    """Main research pipeline that orchestrates all processing components."""
    
    def __init__(self, config_manager: ConfigManager):
        """Initialize the research pipeline.
        
        Args:
            config_manager: Configuration manager instance
        """
        self.config_manager = config_manager
        self.config = config_manager.config
        
        # Initialize logging
        setup_logging(
            log_level=self.config.log_level,
            verbose=self.config.verbose
        )
        
        # Initialize processors
        self.article_processor = ArticleProcessor(self.config)
        self.topic_extractor = TopicExtractor(self.config)
        self.research_engine = ResearchEngine(self.config)
        self.report_generator = ReportGenerator(self.config)
        
        self.logger.info("Initialized ResearchPipeline with all processors")
    
    async def process_single_article(self, url: str) -> PipelineResult:
        """Process a single article through the complete pipeline.
        
        Args:
            url: URL of the article to process
            
        Returns:
            PipelineResult with all processing outputs
        """
        start_time = time.time()
        pipeline_success = False
        
        try:
            self.logger.info(f"Starting pipeline processing for: {url}")
            
            # Step 1: Article Processing (extraction + relevancy analysis)
            self.logger.info("Step 1: Processing article...")
            article_analysis, article_metadata = await self.article_processor.process_article(url)
            
            # Check if article meets relevancy threshold
            if not self.article_processor.is_relevant(article_analysis):
                self.logger.warning(
                    f"Article does not meet relevancy threshold "
                    f"({article_analysis.relevance_score:.3f} < {self.config.relevancy_threshold}). "
                    f"Continuing with processing but marking as low relevance."
                )
            
            # Step 2: Topic Generation
            self.logger.info("Step 2: Generating research topics...")
            topics = await self.topic_extractor.extract_and_filter_topics(
                url, article_metadata, article_analysis
            )
            
            if not topics:
                self.logger.warning("No topics generated from article")
                research_reports = []
            else:
                # Step 3: Research Execution
                self.logger.info(f"Step 3: Conducting research on {len(topics)} topics...")
                research_reports = await self.research_engine.conduct_parallel_research(topics)
            
            # Calculate overall success
            successful_research = sum(1 for r in research_reports if r.success)
            total_research = len(research_reports)
            
            # Consider pipeline successful if article was processed and at least some research succeeded
            pipeline_success = (
                article_analysis.relevance_score >= 0 and  # Basic validation
                len(topics) > 0 and 
                (total_research == 0 or successful_research > 0)  # Either no research needed or some succeeded
            )
            
            total_time = time.time() - start_time
            
            # Step 4: Create result object
            result = PipelineResult(
                article_url=url,
                article_metadata=article_metadata.model_dump() if article_metadata else None,
                article_analysis=article_analysis.model_dump() if article_analysis else None,
                generated_topics=[topic.model_dump() for topic in topics],
                research_reports=[report.model_dump() for report in research_reports],
                pipeline_success=pipeline_success,
                total_processing_time=total_time,
                config_used=self.config.__dict__.copy()
            )
            
            # Step 5: Generate and save reports
            self.logger.info("Step 4: Generating reports...")
            output_dir = self.config_manager.get_output_directory()
            saved_files = self.report_generator.save_report(result, output_dir)
            
            if saved_files:
                self.logger.info(f"Saved reports: {', '.join(saved_files.keys())}")
            
            self.logger.info(
                f"Pipeline completed {'successfully' if pipeline_success else 'with issues'} "
                f"in {total_time:.2f}s. Research success: {successful_research}/{total_research}"
            )
            
            return result
            
        except Exception as e:
            total_time = time.time() - start_time
            self.logger.error(f"Pipeline failed for {url}: {str(e)}")
            
            # Create a failed result with whatever we have
            result = PipelineResult(
                article_url=url,
                article_metadata=article_metadata.model_dump() if 'article_metadata' in locals() and article_metadata else None,
                article_analysis=article_analysis.model_dump() if 'article_analysis' in locals() and article_analysis else None,
                generated_topics=[topic.model_dump() for topic in topics] if 'topics' in locals() else [],
                research_reports=[report.model_dump() for report in research_reports] if 'research_reports' in locals() else [],
                pipeline_success=False,
                total_processing_time=total_time,
                config_used=self.config.__dict__.copy()
            )
            
            return result
    
    async def process_multiple_articles(self, urls: List[str]) -> List[PipelineResult]:
        """Process multiple articles through the pipeline.
        
        Args:
            urls: List of article URLs to process
            
        Returns:
            List of PipelineResult objects
        """
        self.logger.info(f"Starting batch processing of {len(urls)} articles")
        
        # Process articles sequentially to avoid overwhelming external APIs
        results = []
        for i, url in enumerate(urls, 1):
            self.logger.info(f"Processing article {i}/{len(urls)}: {url}")
            
            try:
                result = await self.process_single_article(url)
                results.append(result)
                
                # Brief pause between articles to be respectful to external services
                if i < len(urls):
                    await asyncio.sleep(1)
                    
            except Exception as e:
                self.logger.error(f"Failed to process article {i}: {str(e)}")
                # Continue with other articles
                continue
        
        # Generate batch summary
        if results and self.config.save_results:
            self.logger.info("Generating batch summary report...")
            summary_report = self.report_generator.generate_batch_summary_report(results)
            
            output_dir = self.config_manager.get_output_directory()
            summary_file = output_dir / f"batch_summary_{int(time.time())}.md"
            with open(summary_file, 'w', encoding='utf-8') as f:
                f.write(summary_report)
            
            self.logger.info(f"Saved batch summary: {summary_file}")
        
        self.logger.info(f"Batch processing completed. Processed {len(results)}/{len(urls)} articles")
        return results
    
    def validate_configuration(self) -> bool:
        """Validate the current configuration.
        
        Returns:
            True if configuration is valid
        """
        try:
            # Check knowledge base path
            kb_path = Path(self.config.kb_path)
            if not kb_path.exists():
                self.logger.error(f"Knowledge base file not found: {kb_path}")
                return False
            
            # Check output directory can be created
            output_dir = self.config_manager.get_output_directory()
            if not output_dir.exists():
                try:
                    output_dir.mkdir(parents=True, exist_ok=True)
                except Exception as e:
                    self.logger.error(f"Cannot create output directory: {e}")
                    return False
            
            # Validate numeric parameters
            if self.config.relevancy_threshold < 0 or self.config.relevancy_threshold > 1:
                self.logger.error("Relevancy threshold must be between 0 and 1")
                return False
            
            if self.config.max_topics_to_research < 1:
                self.logger.error("Max topics to research must be at least 1")
                return False
            
            self.logger.info("Configuration validation passed")
            return True
            
        except Exception as e:
            self.logger.error(f"Configuration validation failed: {str(e)}")
            return False
    
    async def run_interactive_mode(self):
        """Run the pipeline in interactive mode for single articles."""
        self.logger.info("Starting interactive mode...")
        
        while True:
            try:
                url = input("\nEnter article URL (or 'quit' to exit): ").strip()
                
                if url.lower() in ['quit', 'exit', 'q']:
                    break
                
                if not url:
                    print("Please enter a valid URL")
                    continue
                
                # Validate URL format (basic check)
                if not url.startswith(('http://', 'https://')):
                    print("Please enter a valid URL starting with http:// or https://")
                    continue
                
                print(f"\n🔍 Processing article: {url}")
                result = await self.process_single_article(url)
                
                # Display summary
                print(f"\n📊 Processing Summary:")
                print(f"   • Pipeline Success: {'✅ Yes' if result.pipeline_success else '❌ No'}")
                print(f"   • Processing Time: {result.total_processing_time:.2f}s")
                
                if result.article_analysis:
                    print(f"   • Relevancy Score: {result.article_analysis.relevance_score:.3f}")
                
                print(f"   • Topics Generated: {len(result.generated_topics)}")
                
                if result.research_reports:
                    successful_research = sum(1 for r in result.research_reports if r.success)
                    print(f"   • Research Reports: {successful_research}/{len(result.research_reports)} successful")
                
                if self.config.save_results:
                    print(f"   • Reports saved to: {self.config.output_dir}")
                
            except KeyboardInterrupt:
                print("\n\nExiting...")
                break
            except Exception as e:
                print(f"\n❌ Error: {str(e)}")
                self.logger.error(f"Interactive mode error: {str(e)}")
        
        print("👋 Goodbye!")


def create_pipeline(config_file: Optional[str] = None) -> ResearchPipeline:
    """Create a research pipeline instance.
    
    Args:
        config_file: Optional path to configuration file
        
    Returns:
        ResearchPipeline instance
    """
    from .config import create_config_manager
    
    config_manager = create_config_manager(config_file)
    return ResearchPipeline(config_manager) 