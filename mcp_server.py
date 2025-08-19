#!/usr/bin/env python3
"""
Fixed Code Search MCP Server
"""

import asyncio
import logging
from typing import Any, Dict, List, Sequence
from pathlib import Path

from mcp.server import Server
from mcp.server.models import InitializationOptions
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    ServerCapabilities,
    ToolsCapability,
)

from code_indexer import CodeIndexer

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Global indexer instance
indexer = None

async def get_indexer():
    """Get or create indexer instance"""
    global indexer
    if indexer is None:
        db_path = "/home/tarunkumar/repos/code-search-mcp/chroma_db"
        indexer = CodeIndexer(db_path=db_path)
    return indexer

async def main():
    """Main MCP server function"""
    server = Server("code-search-mcp")
    
    @server.list_tools()
    async def handle_list_tools() -> List[Tool]:
        """List available tools"""
        return [
            Tool(
                name="search_code_semantic",
                description="Search code using semantic similarity",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Natural language description of what you're looking for"
                        },
                        "repo_name": {
                            "type": "string",
                            "description": "Repository name to search in (optional)"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of results to return",
                            "default": 10
                        },
                        "min_similarity": {
                            "type": "number",
                            "description": "Minimum similarity score (-1.0 to 1.0)",
                            "default": -0.5
                        }
                    },
                    "required": ["query"]
                }
            ),
            Tool(
                name="search_code_keyword",
                description="Search code using keyword matching",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "query": {
                            "type": "string",
                            "description": "Keywords to search for"
                        },
                        "repo_name": {
                            "type": "string",
                            "description": "Repository name to search in (optional)"
                        },
                        "limit": {
                            "type": "integer",
                            "description": "Maximum number of results",
                            "default": 20
                        }
                    },
                    "required": ["query"]
                }
            ),
            Tool(
                name="list_indexed_repos",
                description="List all indexed repositories",
                inputSchema={
                    "type": "object",
                    "properties": {}
                }
            ),
            Tool(
                name="repo_stats",
                description="Get statistics about indexed repositories",
                inputSchema={
                    "type": "object",
                    "properties": {
                        "repo_name": {
                            "type": "string",
                            "description": "Repository name (optional)"
                        }
                    }
                }
            )
        ]

    @server.call_tool()
    async def handle_call_tool(name: str, arguments: Dict[str, Any]) -> Sequence[TextContent]:
        """Handle tool calls"""
        try:
            idx = await get_indexer()
            
            if name == "search_code_semantic":
                query = arguments["query"]
                repo_name = arguments.get("repo_name")
                limit = arguments.get("limit", 10)
                min_similarity = arguments.get("min_similarity", -0.5)
                
                results = await idx.search_semantic(
                    query=query,
                    repo_name=repo_name,
                    limit=limit,
                    min_similarity=min_similarity
                )
                
                if not results:
                    return [TextContent(type="text", text="No results found for the semantic search.")]
                
                response_text = f"Found {len(results)} semantic matches for: '{query}'\n\n"
                
                for i, result in enumerate(results, 1):
                    response_text += f"## Result {i} (Similarity: {result['similarity']:.3f})\n"
                    response_text += f"**File:** {result['file_path']}\n"
                    response_text += f"**Lines:** {result['start_line']}-{result['end_line']}\n"
                    response_text += f"**Repository:** {result['repo_name']}\n\n"
                    response_text += "```" + result.get('language', '') + "\n"
                    response_text += result['content']
                    response_text += "\n```\n\n"
                
                return [TextContent(type="text", text=response_text)]
                
            elif name == "search_code_keyword":
                query = arguments["query"]
                repo_name = arguments.get("repo_name")
                limit = arguments.get("limit", 20)
                
                results = await idx.search_keyword(
                    query=query,
                    repo_name=repo_name,
                    limit=limit
                )
                
                if not results:
                    return [TextContent(type="text", text="No results found for the keyword search.")]
                
                response_text = f"Found {len(results)} keyword matches for: '{query}'\n\n"
                
                for i, result in enumerate(results, 1):
                    response_text += f"## Result {i}\n"
                    response_text += f"**File:** {result['file_path']}\n"
                    response_text += f"**Lines:** {result['start_line']}-{result['end_line']}\n"
                    response_text += f"**Repository:** {result['repo_name']}\n\n"
                    response_text += "```" + result.get('language', '') + "\n"
                    response_text += result['content']
                    response_text += "\n```\n\n"
                
                return [TextContent(type="text", text=response_text)]
                
            elif name == "list_indexed_repos":
                repos = await idx.list_repositories()
                
                if not repos:
                    return [TextContent(type="text", text="No repositories have been indexed yet.")]
                
                response_text = "## Indexed Repositories\n\n"
                for repo in repos:
                    response_text += f"- **{repo['name']}**\n"
                    response_text += f"  - Path: {repo['path']}\n"
                    response_text += f"  - Files: {repo['file_count']}\n"
                    response_text += f"  - Chunks: {repo['chunk_count']}\n"
                    response_text += f"  - Last Updated: {repo['last_updated']}\n\n"
                
                return [TextContent(type="text", text=response_text)]
                
            elif name == "repo_stats":
                repo_name = arguments.get("repo_name")
                stats = await idx.get_repository_stats(repo_name)
                
                response_text = "## Repository Statistics\n\n"
                
                if repo_name:
                    response_text += f"**Repository:** {repo_name}\n\n"
                
                response_text += f"**Total Repositories:** {stats['total_repos']}\n"
                response_text += f"**Total Files:** {stats['total_files']}\n"
                response_text += f"**Total Chunks:** {stats['total_chunks']}\n"
                response_text += f"**Languages:** {', '.join(stats['languages'])}\n\n"
                
                if 'file_types' in stats:
                    response_text += "**File Type Distribution:**\n"
                    for ext, count in stats['file_types'].items():
                        response_text += f"- {ext}: {count} files\n"
                
                return [TextContent(type="text", text=response_text)]
                
            else:
                return [TextContent(type="text", text=f"Unknown tool: {name}")]
                
        except Exception as e:
            logger.error(f"Error in tool {name}: {e}")
            return [TextContent(type="text", text=f"Error: {str(e)}")]

    async with stdio_server() as (read_stream, write_stream):
        await server.run(
            read_stream,
            write_stream,
            InitializationOptions(
                server_name="code-search-mcp",
                server_version="1.0.0",
                capabilities=ServerCapabilities(
                    tools=ToolsCapability()
                )
            )
        )

if __name__ == "__main__":
    asyncio.run(main())
