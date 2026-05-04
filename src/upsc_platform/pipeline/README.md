# Deep Research Core

A simplified, script-based implementation of the Deep Research UPSC Platform that provides clean, modular access to sophisticated AI research capabilities while maintaining simplicity and ease of use.

## 🚀 Quick Start

### Single Article Processing
```bash
python -m upsc_platform.pipeline.main --url "https://example.com/article"
```

### Interactive Mode
```bash
python -m upsc_platform.pipeline.main --interactive
```

### Batch Processing
```bash
python -m upsc_platform.pipeline.main --batch articles.txt
```

## 📁 Architecture

```
src/upsc_platform.pipeline/
├── main.py              # Main entry point
├── pipeline.py          # Core pipeline orchestration
├── config.py            # Configuration management
├── models.py            # Pydantic data models
├── processors/
│   ├── article_processor.py   # Article extraction + relevancy
│   ├── topic_extractor.py     # Topic generation
│   ├── research_engine.py     # Multi-agent research
│   └── report_generator.py    # Report formatting
└── utils/
    └── logging.py       # Logging utilities
```

## 🔧 Configuration

### Environment Variables
```bash
export DEEP_RESEARCH_RELEVANCY_THRESHOLD=0.35
export DEEP_RESEARCH_MAX_TOPICS=3
export DEEP_RESEARCH_OUTPUT_FORMAT=markdown
export DEEP_RESEARCH_VERBOSE=true
```

### Configuration File
```json
{
  "relevancy_threshold": 0.35,
  "max_topics_to_research": 3,
  "output_format": "markdown",
  "parallel_research": false,
  "verbose": false
}
```

## 🎯 Key Features

- **Simple Script-Based**: No servers, APIs, or complex infrastructure
- **Modular Architecture**: Clean separation of concerns
- **Async-First**: Performance-optimized async operations
- **Rich Logging**: Comprehensive logging with Rich console output
- **Flexible Configuration**: Environment variables + JSON config files
- **Batch Processing**: Process multiple articles efficiently
- **Interactive Mode**: Easy testing and exploration
- **Multiple Output Formats**: JSON, Markdown, or both

## 📊 Pipeline Flow

1. **Article Processing** - Extract content and analyze relevancy
2. **Topic Generation** - Generate UPSC-relevant research topics
3. **Deep Research** - Multi-agent research using LangGraph
4. **Report Generation** - Comprehensive research reports
5. **Output** - Save results in specified format

## 🛠️ Usage Examples

### Programmatic Usage
```python
from upsc_platform.pipeline import create_pipeline

# Create pipeline
pipeline = create_pipeline()

# Process single article
result = await pipeline.process_single_article("https://example.com/article")

# Batch processing
results = await pipeline.process_multiple_articles(urls)
```

### Command Line Options
```bash
# Custom configuration
python -m upsc_platform.pipeline.main --url "https://example.com/article" --config config.json

# Override settings
python -m upsc_platform.pipeline.main --url "https://example.com/article" --relevancy-threshold 0.5 --max-topics 5

# Different output format
python -m upsc_platform.pipeline.main --url "https://example.com/article" --output-format both --verbose
```

## 📋 Requirements

- Python 3.8+
- All dependencies from the original Deep Research system
- UPSC knowledge base file (upsc_kb_v2.json)
- Environment variables for API keys (Gemini, Tavily, etc.)

## 🎮 Interactive Mode

The interactive mode provides an easy way to test the system:

```bash
python -m upsc_platform.pipeline.main --interactive
```

This allows you to:
- Enter article URLs one by one
- See real-time processing results
- Test different articles quickly
- Get immediate feedback

## 📈 Performance

- **Async Operations**: All I/O operations are async for optimal performance
- **Batch Processing**: Efficient sequential processing with rate limiting
- **Memory Management**: Proper cleanup and memory management
- **Error Recovery**: Robust error handling with graceful degradation

## 🔍 Monitoring

The system provides comprehensive logging:
- Processing progress and timing
- Component-level status updates
- Error details and stack traces
- Configuration validation results

## 🚀 Getting Started

1. Ensure all dependencies are installed
2. Set up environment variables for API keys
3. Verify knowledge base file exists
4. Run the integration test: `python test_integration.py`
5. Try interactive mode: `python -m upsc_platform.pipeline.main --interactive`

For more examples, check `examples/simple_usage.py`.

---

*Part of the Deep Research UPSC Platform - Sophisticated AI, Simple Execution* 