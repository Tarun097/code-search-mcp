#!/bin/bash

# Start the Code Search MCP Server

echo "🚀 Starting Code Search MCP Server..."
echo "======================================"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please run ./quick_start.sh first."
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

# Check if database exists
if [ ! -d "chroma_db" ]; then
    echo "⚠️  No database found. Please index a repository first:"
    echo "   python indexer.py --repo-path /path/to/repo --repo-name repo-name"
    echo ""
fi

echo "📊 Current indexed repositories:"
python indexer.py --list 2>&1 | tail -n +10 || echo "   No repositories indexed yet"

echo ""
echo "🔧 Starting MCP server..."
echo "   Use Ctrl+C to stop the server"
echo "   Configure Amazon Q CLI with the provided q-cli-config.json"
echo ""

# Start the server
python mcp_server.py
