#!/usr/bin/env python3
"""
Example usage of the Code Search MCP Server

This script demonstrates how to use the indexer programmatically.
"""

import asyncio
import logging
from pathlib import Path
from code_indexer import CodeIndexer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def example_usage():
    """Example of how to use the code indexer"""
    
    # Initialize the indexer
    indexer = CodeIndexer(db_path="./example_db")
    
    print("🔍 Code Search MCP Server - Example Usage")
    print("=" * 50)
    
    # Example 1: Index a repository (you'll need to change this path)
    repo_path = "/home/tarunkumar/repos/code-search-mcp"  # Index this project itself
    repo_name = "code-search-mcp"
    
    if Path(repo_path).exists():
        print(f"\n📚 Indexing repository: {repo_name}")
        try:
            result = await indexer.index_repository(repo_path, repo_name)
            print(f"✅ Indexed {result['file_count']} files, {result['chunk_count']} chunks")
        except Exception as e:
            print(f"❌ Error indexing: {e}")
            return
    else:
        print(f"❌ Repository path not found: {repo_path}")
        return
    
    # Example 2: List repositories
    print(f"\n📋 Listing indexed repositories:")
    repos = await indexer.list_repositories()
    for repo in repos:
        print(f"  - {repo['name']}: {repo['file_count']} files, {repo['chunk_count']} chunks")
    
    # Example 3: Get statistics
    print(f"\n📊 Repository statistics:")
    stats = await indexer.get_repository_stats()
    print(f"  Total repositories: {stats['total_repos']}")
    print(f"  Total files: {stats['total_files']}")
    print(f"  Total chunks: {stats['total_chunks']}")
    print(f"  Languages: {', '.join(stats['languages'])}")
    
    # Example 4: Semantic search
    print(f"\n🔍 Semantic search examples:")
    
    search_queries = [
        "code indexing and chunking",
        "MCP server implementation",
        "embedding generation",
        "file processing and parsing"
    ]
    
    for query in search_queries:
        print(f"\n  Query: '{query}'")
        results = await indexer.search_semantic(query, limit=3)
        
        if results:
            for i, result in enumerate(results, 1):
                print(f"    {i}. {result['file_path']} (similarity: {result['similarity']:.3f})")
                print(f"       Lines {result['start_line']}-{result['end_line']}")
                if result.get('function_name'):
                    print(f"       Function: {result['function_name']}")
        else:
            print("    No results found")
    
    # Example 5: Keyword search
    print(f"\n🔎 Keyword search example:")
    keyword_results = await indexer.search_keyword("async def", limit=5)
    
    if keyword_results:
        print(f"  Found {len(keyword_results)} matches for 'async def':")
        for result in keyword_results:
            print(f"    - {result['file_path']} (lines {result['start_line']}-{result['end_line']})")
    else:
        print("  No keyword matches found")
    
    print(f"\n✅ Example completed successfully!")
    print(f"💾 Database saved to: ./example_db")

if __name__ == "__main__":
    asyncio.run(example_usage())
