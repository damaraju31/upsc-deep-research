"""
Main entry point for Deep Research Core.

This module provides a command-line interface for the Deep Research system,
supporting both single article processing and batch operations.
"""

import argparse
import asyncio
import sys
from pathlib import Path
from typing import List

# Add project root to Python path for imports
project_root = Path(__file__).parent.parent.parent
sys.path.insert(0, str(project_root))

from .pipeline import create_pipeline
from .config import create_config_manager
from .utils.logging import setup_logging


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Deep Research Core - Sophisticated AI-Powered Research System",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Single article processing
  python -m upsc_platform.pipeline.main --url "https://example.com/article"
  
  # Batch processing from file
  python -m upsc_platform.pipeline.main --batch articles.txt
  
  # Interactive mode
  python -m upsc_platform.pipeline.main --interactive
  
  # Custom configuration
  python -m upsc_platform.pipeline.main --url "https://example.com/article" --config config.json
  
  # Override configuration options
  python -m upsc_platform.pipeline.main --url "https://example.com/article" --relevancy-threshold 0.5 --max-topics 5
"""
    )
    
    # Input options (mutually exclusive)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument(
        "--url", 
        type=str,
        help="Single article URL to process"
    )
    input_group.add_argument(
        "--batch", 
        type=str,
        help="File containing article URLs (one per line)"
    )
    input_group.add_argument(
        "--interactive", 
        action="store_true",
        help="Run in interactive mode"
    )
    
    # Configuration options
    parser.add_argument(
        "--config", 
        type=str,
        help="Path to configuration file (JSON)"
    )
    
    # Override options
    parser.add_argument(
        "--relevancy-threshold", 
        type=float,
        help="Article relevancy threshold (0.0-1.0)"
    )
    parser.add_argument(
        "--max-topics", 
        type=int,
        help="Maximum topics to research per article"
    )
    parser.add_argument(
        "--output-dir", 
        type=str,
        help="Output directory for reports"
    )
    parser.add_argument(
        "--output-format", 
        choices=["json", "markdown", "both"],
        help="Output format for reports"
    )
    parser.add_argument(
        "--parallel-research", 
        action="store_true",
        help="Enable parallel research processing"
    )
    parser.add_argument(
        "--no-save", 
        action="store_true",
        help="Don't save reports to files"
    )
    parser.add_argument(
        "--verbose", 
        action="store_true",
        help="Enable verbose logging"
    )
    parser.add_argument(
        "--log-level", 
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        default="INFO",
        help="Set logging level"
    )
    
    return parser.parse_args()


def load_urls_from_file(file_path: str) -> List[str]:
    """Load URLs from a text file.
    
    Args:
        file_path: Path to file containing URLs
        
    Returns:
        List of URLs
        
    Raises:
        FileNotFoundError: If file doesn't exist
        ValueError: If file is empty or contains invalid URLs
    """
    path = Path(file_path)
    if not path.exists():
        raise FileNotFoundError(f"File not found: {file_path}")
    
    urls = []
    with open(path, 'r', encoding='utf-8') as f:
        for line_num, line in enumerate(f, 1):
            line = line.strip()
            
            # Skip empty lines and comments
            if not line or line.startswith('#'):
                continue
            
            # Basic URL validation
            if not line.startswith(('http://', 'https://')):
                print(f"Warning: Skipping invalid URL on line {line_num}: {line}")
                continue
            
            urls.append(line)
    
    if not urls:
        raise ValueError(f"No valid URLs found in file: {file_path}")
    
    return urls


async def main():
    """Main entry point."""
    try:
        args = parse_arguments()
        
        # Create configuration manager
        config_manager = create_config_manager(args.config)
        
        # Apply command line overrides
        config_overrides = {}
        
        if args.relevancy_threshold is not None:
            config_overrides['relevancy_threshold'] = args.relevancy_threshold
        if args.max_topics is not None:
            config_overrides['max_topics_to_research'] = args.max_topics
        if args.output_dir is not None:
            config_overrides['output_dir'] = args.output_dir
        if args.output_format is not None:
            from .models import OutputFormat
            config_overrides['output_format'] = OutputFormat(args.output_format)
        if args.parallel_research:
            config_overrides['parallel_research'] = True
        if args.no_save:
            config_overrides['save_results'] = False
        if args.verbose:
            config_overrides['verbose'] = True
        if args.log_level:
            config_overrides['log_level'] = args.log_level
        
        # Apply overrides
        if config_overrides:
            config_manager.update_config(**config_overrides)
        
        # Create pipeline
        pipeline = create_pipeline()
        pipeline.config_manager = config_manager
        pipeline.config = config_manager.config
        
        # Reinitialize logging with updated config
        setup_logging(
            log_level=pipeline.config.log_level,
            verbose=pipeline.config.verbose
        )
        
        # Validate configuration
        if not pipeline.validate_configuration():
            print("❌ Configuration validation failed. Please check the logs.")
            sys.exit(1)
        
        print("🚀 Deep Research Core v1.0.0")
        print(f"📝 Configuration: {pipeline.config.kb_path}")
        print(f"📊 Output format: {pipeline.config.output_format.value}")
        print(f"📁 Output directory: {pipeline.config.output_dir}")
        print()
        
        # Execute based on mode
        if args.interactive:
            await pipeline.run_interactive_mode()
            
        elif args.url:
            print(f"🔍 Processing single article: {args.url}")
            result = await pipeline.process_single_article(args.url)
            
            # Display summary
            print(f"\n📊 Processing Complete!")
            print(f"   • Pipeline Success: {'✅ Yes' if result.pipeline_success else '❌ No'}")
            print(f"   • Processing Time: {result.total_processing_time:.2f}s")
            
            if result.article_analysis:
                print(f"   • Relevancy Score: {result.article_analysis['relevance_score']:.3f}")
            
            print(f"   • Topics Generated: {len(result.generated_topics)}")
            
            if result.research_reports:
                successful_research = sum(1 for r in result.research_reports if r.get('success', False))
                print(f"   • Research Reports: {successful_research}/{len(result.research_reports)} successful")
            
            if pipeline.config.save_results:
                print(f"   • Reports saved to: {pipeline.config.output_dir}")
        
        elif args.batch:
            print(f"📚 Loading URLs from: {args.batch}")
            urls = load_urls_from_file(args.batch)
            print(f"📑 Found {len(urls)} URLs to process")
            
            results = await pipeline.process_multiple_articles(urls)
            
            # Display batch summary
            successful = sum(1 for r in results if r.pipeline_success)
            print(f"\n📊 Batch Processing Complete!")
            print(f"   • Overall Success: {successful}/{len(results)} articles")
            print(f"   • Success Rate: {successful/len(results):.1%}")
            
            if pipeline.config.save_results:
                print(f"   • Reports saved to: {pipeline.config.output_dir}")
        
        print("\n✨ Thank you for using Deep Research Core!")
        
    except KeyboardInterrupt:
        print("\n\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        print(f"\n❌ Error: {str(e)}")
        if args.verbose if 'args' in locals() else False:
            import traceback
            print("\nFull traceback:")
            traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    # Set up proper event loop for Windows compatibility
    if sys.platform.startswith('win'):
        asyncio.set_event_loop_policy(asyncio.WindowsProactorEventLoopPolicy())
    
    asyncio.run(main()) 