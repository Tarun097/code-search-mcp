#!/bin/bash

# Quick Start Script for Code Search MCP Server

set -e

echo "🚀 Code Search MCP Server - Quick Start"
echo "======================================"

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "❌ Python 3 is required but not installed."
    exit 1
fi

# Create virtual environment if it doesn't exist
if [ ! -d "venv" ]; then
    echo "📦 Creating virtual environment..."
    python3 -m venv venv
fi

# Activate virtual environment
echo "🔧 Activating virtual environment..."
source venv/bin/activate

# Install dependencies
echo "📥 Installing dependencies..."
pip install -r requirements.txt

echo ""
echo "✅ Setup complete!"
echo ""
echo "Next steps:"
echo "1. Index a repository:"
echo "   python indexer.py --repo-path /path/to/your/repo --repo-name my-project"
echo ""
echo "2. Test the indexer:"
echo "   python indexer.py --list"
echo "   python indexer.py --search 'authentication logic'"
echo ""
echo "3. Start the MCP server:"
echo "   python mcp_server.py"
echo ""
echo "4. Configure Amazon Q CLI with the provided q-cli-config.json"
echo ""
echo "📚 See README.md for detailed instructions."
