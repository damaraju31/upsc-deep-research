#!/bin/bash

# Deep Research Core Installation Script
# This script helps you set up the Deep Research system quickly

set -e  # Exit on any error

echo "🚀 Deep Research Core Installation Script"
echo "=========================================="
echo

# Check Python version
echo "📋 Checking Python version..."
python_version=$(python3 --version 2>&1 | awk '{print $2}' | cut -d. -f1,2)
required_version="3.9"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" = "$required_version" ]; then
    echo "✅ Python $python_version detected (>= $required_version required)"
else
    echo "❌ Python $python_version detected. Python >= $required_version is required."
    echo "   Please upgrade Python and try again."
    exit 1
fi

# Check if pip is available
echo "📋 Checking pip..."
if command -v pip3 >/dev/null 2>&1; then
    echo "✅ pip3 is available"
    PIP_CMD="pip3"
elif command -v pip >/dev/null 2>&1; then
    echo "✅ pip is available" 
    PIP_CMD="pip"
else
    echo "❌ pip is not available. Please install pip and try again."
    exit 1
fi

# Install dependencies
echo
echo "📦 Installing Python dependencies..."
echo "   This may take a few minutes..."

if [ -f "requirements.txt" ]; then
    echo "   Installing from requirements.txt..."
    $PIP_CMD install -r requirements.txt
else
    echo "❌ requirements.txt not found. Please run this script from the project root directory."
    exit 1
fi

echo "✅ Dependencies installed successfully!"

# Check if .env file exists
echo
echo "🔧 Checking environment configuration..."
if [ -f ".env" ]; then
    echo "✅ .env file already exists"
    echo "   You can run: python setup_env.py to update it"
else
    echo "📝 .env file not found. Setting up environment variables..."
    if [ -f ".env.example" ]; then
        echo "   Found .env.example file"
        echo "   You can:"
        echo "   1. Copy .env.example to .env and edit manually"
        echo "   2. Run: python setup_env.py for interactive setup"
        echo
        read -p "   Do you want to run interactive setup now? (y/N): " -n 1 -r
        echo
        if [[ $REPLY =~ ^[Yy]$ ]]; then
            python3 setup_env.py
        else
            echo "   Please set up your .env file before using the system."
        fi
    else
        echo "❌ .env.example file not found"
    fi
fi

# Test basic imports
echo
echo "🧪 Testing basic imports..."
python3 -c "
try:
    import deep_research_core
    print('✅ deep_research_core imports successfully')
except ImportError as e:
    print(f'❌ Import test failed: {e}')
    print('   Some dependencies may not be properly installed')
except Exception as e:
    print(f'⚠️  Import warning: {e}')
    print('   This might be due to missing environment variables')
"

echo
echo "🎉 Installation completed!"
echo
echo "📚 Next steps:"
echo "   1. Ensure your .env file is configured with API keys"
echo "   2. Test the system: python examples/simple_usage.py"
echo "   3. Run the main pipeline: python -m deep_research_core.main --help"
echo "   4. Check the documentation in docs/"
echo
echo "💡 Quick test command:"
echo "   python -c \"from deep_research_core import create_pipeline; print('✅ System ready!')\""
echo
echo "📖 For help:"
echo "   • Check docs/GETTING_STARTED.md"
echo "   • Run: python setup_env.py for environment setup"
echo "   • Run: python -m deep_research_core.main --help for usage"
echo 