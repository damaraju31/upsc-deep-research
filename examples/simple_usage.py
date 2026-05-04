#!/usr/bin/env python3
"""
Simple usage example for Deep Research Core.

This script demonstrates how to use the new simplified Deep Research Core
system for processing articles and generating research reports.
"""

import asyncio
import sys
import os
from pathlib import Path

# Add src directory to Python path
src_path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'src')
sys.path.insert(0, src_path)

async def example_single_article():
    """Example of processing a single article."""
    print("🔍 Example: Processing a single article")
    print("=" * 50)
    
    # Import the core components
    from upsc_platform.pipeline import create_pipeline, create_config_manager
    
    # Create configuration (uses defaults)
    config_manager = create_config_manager()
    
    # Create pipeline
    pipeline = create_pipeline()
    pipeline.config_manager = config_manager
    pipeline.config = config_manager.config
    
    # Example article URL (replace with actual article)
    article_url = "https://www.thehindu.com/news/national/article-example"
    
    print(f"Processing article: {article_url}")
    
    # Note: This would actually process the article if the URL were valid
    print("📝 Note: This is a demonstration. Replace with a real article URL to test.")
    print("   The system would:")
    print("   1. Extract article content and metadata")
    print("   2. Analyze relevancy using UPSC knowledge base")
    print("   3. Generate research topics")
    print("   4. Conduct deep research using multi-agent system")
    print("   5. Generate comprehensive research reports")
    print("   6. Save results to files")

async def example_configuration():
    """Example of different configuration options."""
    print("\n🛠️ Example: Configuration options")
    print("=" * 50)
    
    from upsc_platform.pipeline import create_config_manager
    from upsc_platform.pipeline.models import OutputFormat
    
    # Create config manager with custom settings
    config_manager = create_config_manager()
    
    # Override some settings
    config_manager.update_config(
        relevancy_threshold=0.4,  # Higher threshold
        max_topics_to_research=5,  # More topics
        output_format=OutputFormat.BOTH,  # Both JSON and Markdown
        parallel_research=True,  # Enable parallel processing
        verbose=True  # Verbose logging
    )
    
    config = config_manager.config
    print(f"✅ Configuration updated:")
    print(f"   • Relevancy threshold: {config.relevancy_threshold}")
    print(f"   • Max topics: {config.max_topics_to_research}")
    print(f"   • Output format: {config.output_format.value}")
    print(f"   • Parallel research: {config.parallel_research}")
    print(f"   • Verbose: {config.verbose}")

async def example_batch_processing():
    """Example of batch processing multiple articles."""
    print("\n📚 Example: Batch processing")
    print("=" * 50)
    
    from upsc_platform.pipeline import create_pipeline
    
    # Create pipeline
    pipeline = create_pipeline()
    
    # Example URLs (replace with real articles)
    article_urls = [
        "https://example1.com/article1",
        "https://example2.com/article2", 
        "https://example3.com/article3"
    ]
    
    print(f"Would process {len(article_urls)} articles:")
    for i, url in enumerate(article_urls, 1):
        print(f"   {i}. {url}")
    
    print("\n📝 Note: Replace with real article URLs to test batch processing.")
    print("   The system would:")
    print("   • Process each article sequentially")
    print("   • Generate individual reports for each article")
    print("   • Create a batch summary report")
    print("   • Show overall statistics and success rates")

def example_command_line_usage():
    """Show command line usage examples."""
    print("\n💻 Example: Command line usage")
    print("=" * 50)
    
    examples = [
        # Single article
        'python -m upsc_platform.pipeline.main --url "https://example.com/article"',
        
        # Interactive mode
        'python -m upsc_platform.pipeline.main --interactive',
        
        # Batch processing
        'python -m upsc_platform.pipeline.main --batch articles.txt',
        
        # Custom configuration
        'python -m upsc_platform.pipeline.main --url "https://example.com/article" --config config.json',
        
        # Override settings
        'python -m upsc_platform.pipeline.main --url "https://example.com/article" --relevancy-threshold 0.5 --max-topics 5',
        
        # Different output format
        'python -m upsc_platform.pipeline.main --url "https://example.com/article" --output-format both --verbose'
    ]
    
    for i, example in enumerate(examples, 1):
        print(f"{i}. {example}")

async def main():
    """Run all examples."""
    print("🚀 Deep Research Core - Usage Examples")
    print("=" * 50)
    
    await example_single_article()
    # await example_configuration()
    # await example_batch_processing()
    # example_command_line_usage()
    
    print("\n" + "=" * 50)
    print("📖 For more information:")
    print("   • Check the documentation in docs/")
    print("   • Run: python -m upsc_platform.pipeline.main --help")
    print("   • Try interactive mode: python -m upsc_platform.pipeline.main --interactive")
    print("\n✨ Happy researching!")

if __name__ == "__main__":
    # Set up event loop
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    asyncio.run(main()) 