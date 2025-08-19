#!/usr/bin/env python3
"""
Repository Indexer CLI

Command-line interface for indexing code repositories.
"""

import asyncio
import argparse
import logging
import sys
from pathlib import Path

from code_indexer import CodeIndexer

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def index_repository(repo_path: str, repo_name: str, db_path: str = "./chroma_db"):
    """Index a single repository"""
    try:
        indexer = CodeIndexer(db_path=db_path)
        result = await indexer.index_repository(repo_path, repo_name)
        
        print(f"\n✅ Successfully indexed repository '{repo_name}'")
        print(f"   📁 Files processed: {result['file_count']}")
        print(f"   📝 Code chunks created: {result['chunk_count']}")
        print(f"   💾 Database location: {db_path}")
        
        return True
        
    except Exception as e:
        logger.error(f"Failed to index repository: {e}")
        print(f"\n❌ Failed to index repository '{repo_name}': {e}")
        return False

async def list_repositories(db_path: str = "./chroma_db"):
    """List all indexed repositories"""
    try:
        indexer = CodeIndexer(db_path=db_path)
        repos = await indexer.list_repositories()
        
        if not repos:
            print("No repositories have been indexed yet.")
            return
        
        print(f"\n📚 Indexed Repositories ({len(repos)} total):")
        print("=" * 60)
        
        for repo in repos:
            print(f"🔹 {repo['name']}")
            print(f"   Path: {repo['path']}")
            print(f"   Files: {repo['file_count']}")
            print(f"   Chunks: {repo['chunk_count']}")
            print(f"   Last Updated: {repo['last_updated']}")
            print()
            
    except Exception as e:
        logger.error(f"Failed to list repositories: {e}")
        print(f"❌ Failed to list repositories: {e}")

async def show_stats(db_path: str = "./chroma_db", repo_name: str = None):
    """Show repository statistics"""
    try:
        indexer = CodeIndexer(db_path=db_path)
        stats = await indexer.get_repository_stats(repo_name)
        
        if repo_name:
            print(f"\n📊 Statistics for '{repo_name}':")
        else:
            print(f"\n📊 Overall Statistics:")
        
        print("=" * 40)
        print(f"Repositories: {stats['total_repos']}")
        print(f"Files: {stats['total_files']}")
        print(f"Code Chunks: {stats['total_chunks']}")
        
        if stats['languages']:
            print(f"Languages: {', '.join(stats['languages'])}")
        
        if 'file_types' in stats and stats['file_types']:
            print("\nFile Types:")
            for ext, count in sorted(stats['file_types'].items(), key=lambda x: x[1], reverse=True)[:10]:
                print(f"  {ext or '(no extension)'}: {count}")
                
    except Exception as e:
        logger.error(f"Failed to get statistics: {e}")
        print(f"❌ Failed to get statistics: {e}")

async def test_search(query: str, db_path: str = "./chroma_db", repo_name: str = None):
    """Test semantic search"""
    try:
        indexer = CodeIndexer(db_path=db_path)
        results = await indexer.search_semantic(query, repo_name=repo_name, limit=5)
        
        if not results:
            print(f"No results found for query: '{query}'")
            return
        
        print(f"\n🔍 Search Results for: '{query}'")
        print("=" * 60)
        
        for i, result in enumerate(results, 1):
            print(f"\n{i}. {result['file_path']} (lines {result['start_line']}-{result['end_line']})")
            print(f"   Similarity: {result['similarity']:.3f}")
            if result.get('function_name'):
                print(f"   Function: {result['function_name']}")
            print(f"   Repository: {result['repo_name']}")
            print(f"   Preview: {result['content'][:200]}...")
            
    except Exception as e:
        logger.error(f"Failed to search: {e}")
        print(f"❌ Failed to search: {e}")

def main():
    """Main CLI entry point"""
    parser = argparse.ArgumentParser(
        description="Code Repository Indexer for MCP Server",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Index a repository
  python indexer.py --repo-path /path/to/repo --repo-name my-project
  
  # List indexed repositories
  python indexer.py --list
  
  # Show statistics
  python indexer.py --stats
  
  # Test search
  python indexer.py --search "authentication logic"
        """
    )
    
    parser.add_argument(
        "--repo-path",
        type=str,
        help="Path to the repository to index"
    )
    
    parser.add_argument(
        "--repo-name",
        type=str,
        help="Name for the repository (used for identification)"
    )
    
    parser.add_argument(
        "--db-path",
        type=str,
        default="./chroma_db",
        help="Path to the ChromaDB database (default: ./chroma_db)"
    )
    
    parser.add_argument(
        "--list",
        action="store_true",
        help="List all indexed repositories"
    )
    
    parser.add_argument(
        "--stats",
        action="store_true",
        help="Show repository statistics"
    )
    
    parser.add_argument(
        "--search",
        type=str,
        help="Test semantic search with a query"
    )
    
    parser.add_argument(
        "--filter-repo",
        type=str,
        help="Filter operations to a specific repository"
    )
    
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable verbose logging"
    )
    
    args = parser.parse_args()
    
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)
    
    # Validate arguments
    if args.repo_path and not args.repo_name:
        print("❌ Error: --repo-name is required when using --repo-path")
        sys.exit(1)
    
    if args.repo_name and not args.repo_path:
        print("❌ Error: --repo-path is required when using --repo-name")
        sys.exit(1)
    
    # Execute commands
    try:
        if args.repo_path and args.repo_name:
            # Index repository
            repo_path = Path(args.repo_path).resolve()
            if not repo_path.exists():
                print(f"❌ Error: Repository path does not exist: {repo_path}")
                sys.exit(1)
            
            print(f"🚀 Starting to index repository...")
            print(f"   Repository: {args.repo_name}")
            print(f"   Path: {repo_path}")
            print(f"   Database: {args.db_path}")
            
            success = asyncio.run(index_repository(str(repo_path), args.repo_name, args.db_path))
            sys.exit(0 if success else 1)
            
        elif args.list:
            # List repositories
            asyncio.run(list_repositories(args.db_path))
            
        elif args.stats:
            # Show statistics
            asyncio.run(show_stats(args.db_path, args.filter_repo))
            
        elif args.search:
            # Test search
            asyncio.run(test_search(args.search, args.db_path, args.filter_repo))
            
        else:
            # No command specified
            parser.print_help()
            print("\n❌ Error: Please specify an action (--repo-path, --list, --stats, or --search)")
            sys.exit(1)
            
    except KeyboardInterrupt:
        print("\n\n⏹️  Operation cancelled by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error: {e}")
        print(f"\n❌ Unexpected error: {e}")
        sys.exit(1)

if __name__ == "__main__":
    main()
