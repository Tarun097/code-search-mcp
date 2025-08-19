#!/bin/bash

# Simple startup script for Code Search MCP Server

echo "🚀 Starting Code Search MCP Server..."
echo "======================================"

# Check if virtual environment exists
if [ ! -d "venv" ]; then
    echo "❌ Virtual environment not found. Please run ./quick_start.sh first."
    exit 1
fi

# Activate virtual environment
source venv/bin/activate

echo "📊 Repository Status:"
if [ -f "chroma_db/repo_metadata.json" ]; then
    echo "   ✅ Database found with indexed repositories"
    echo "   📁 Database location: $(pwd)/chroma_db"
else
    echo "   ⚠️  No database found. Index a repository first:"
    echo "   python indexer.py --repo-path /path/to/repo --repo-name repo-name"
fi

echo ""
echo "🔧 Starting MCP server..."
echo "   Use Ctrl+C to stop the server"
echo "   Configure Amazon Q CLI with: q-cli-config.json"
echo ""

# Start the server
python mcp_server.py
