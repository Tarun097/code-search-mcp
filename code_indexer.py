"""
Code Indexer

Handles indexing of code repositories using embeddings and vector storage.
"""

import os
import asyncio
import hashlib
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import re

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer
import git
from pathspec import PathSpec

logger = logging.getLogger(__name__)

class CodeChunk:
    """Represents a chunk of code with metadata"""
    
    def __init__(self, content: str, file_path: str, start_line: int, end_line: int, 
                 repo_name: str, language: str = "", function_name: str = "", 
                 class_name: str = ""):
        self.content = content
        self.file_path = file_path
        self.start_line = start_line
        self.end_line = end_line
        self.repo_name = repo_name
        self.language = language
        self.function_name = function_name
        self.class_name = class_name
        self.chunk_id = self._generate_id()
    
    def _generate_id(self) -> str:
        """Generate unique ID for this chunk"""
        content_hash = hashlib.md5(
            f"{self.repo_name}:{self.file_path}:{self.start_line}:{self.content}".encode()
        ).hexdigest()
        return f"{self.repo_name}_{content_hash}"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for storage"""
        return {
            "chunk_id": self.chunk_id,
            "content": self.content,
            "file_path": self.file_path,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "repo_name": self.repo_name,
            "language": self.language,
            "function_name": self.function_name,
            "class_name": self.class_name
        }

class CodeIndexer:
    """Main indexer class for code repositories"""
    
    def __init__(self, db_path: str = "./chroma_db", model_name: str = "all-MiniLM-L6-v2"):
        self.db_path = db_path
        self.model_name = model_name
        self.model = None
        self.client = None
        self.collection = None
        self._initialize()
    
    def _initialize(self):
        """Initialize the indexer components"""
        # Initialize ChromaDB
        self.client = chromadb.PersistentClient(
            path=self.db_path,
            settings=Settings(anonymized_telemetry=False)
        )
        
        # Get or create collection
        self.collection = self.client.get_or_create_collection(
            name="code_chunks",
            metadata={"description": "Code chunks with embeddings"}
        )
        
        # Initialize embedding model
        logger.info(f"Loading embedding model: {self.model_name}")
        self.model = SentenceTransformer(self.model_name)
    
    def _get_gitignore_spec(self, repo_path: str) -> Optional[PathSpec]:
        """Get gitignore patterns for the repository"""
        gitignore_path = Path(repo_path) / ".gitignore"
        if gitignore_path.exists():
            with open(gitignore_path, 'r') as f:
                patterns = f.read().splitlines()
            return PathSpec.from_lines('gitwildmatch', patterns)
        return None
    
    def _should_index_file(self, file_path: Path, gitignore_spec: Optional[PathSpec]) -> bool:
        """Determine if a file should be indexed"""
        # Skip hidden files and directories
        if any(part.startswith('.') for part in file_path.parts):
            if file_path.name not in ['.env.example', '.gitignore', '.dockerignore']:
                return False
        
        # Check gitignore
        if gitignore_spec and gitignore_spec.match_file(str(file_path)):
            return False
        
        # Only index text files
        text_extensions = {
            '.py', '.js', '.ts', '.jsx', '.tsx', '.java', '.cpp', '.c', '.h', '.hpp',
            '.cs', '.php', '.rb', '.go', '.rs', '.swift', '.kt', '.scala', '.clj',
            '.sh', '.bash', '.zsh', '.fish', '.ps1', '.bat', '.cmd',
            '.html', '.htm', '.css', '.scss', '.sass', '.less',
            '.xml', '.json', '.yaml', '.yml', '.toml', '.ini', '.cfg', '.conf',
            '.md', '.rst', '.txt', '.sql', '.r', '.R', '.m', '.pl', '.lua',
            '.vim', '.el', '.lisp', '.hs', '.ml', '.fs', '.ex', '.exs',
            '.dart', '.jl', '.nim', '.cr', '.zig', '.v', '.sol'
        }
        
        return file_path.suffix.lower() in text_extensions
    
    def _detect_language(self, file_path: Path) -> str:
        """Detect programming language from file extension"""
        ext_to_lang = {
            '.py': 'python', '.js': 'javascript', '.ts': 'typescript',
            '.jsx': 'javascript', '.tsx': 'typescript', '.java': 'java',
            '.cpp': 'cpp', '.c': 'c', '.h': 'c', '.hpp': 'cpp',
            '.cs': 'csharp', '.php': 'php', '.rb': 'ruby',
            '.go': 'go', '.rs': 'rust', '.swift': 'swift',
            '.kt': 'kotlin', '.scala': 'scala', '.clj': 'clojure',
            '.sh': 'bash', '.bash': 'bash', '.zsh': 'zsh',
            '.html': 'html', '.css': 'css', '.scss': 'scss',
            '.xml': 'xml', '.json': 'json', '.yaml': 'yaml', '.yml': 'yaml',
            '.sql': 'sql', '.md': 'markdown', '.r': 'r', '.R': 'r'
        }
        return ext_to_lang.get(file_path.suffix.lower(), 'text')
    
    def _chunk_code(self, content: str, file_path: str, repo_name: str, language: str) -> List[CodeChunk]:
        """Split code into meaningful chunks"""
        chunks = []
        lines = content.splitlines()
        
        # Simple chunking strategy - can be enhanced with AST parsing
        chunk_size = 50  # lines per chunk
        overlap = 10     # overlapping lines
        
        current_function = ""
        current_class = ""
        
        # Simple regex patterns for function/class detection
        function_patterns = {
            'python': r'^\s*def\s+(\w+)',
            'javascript': r'^\s*(?:function\s+(\w+)|(\w+)\s*[:=]\s*(?:function|\([^)]*\)\s*=>))',
            'typescript': r'^\s*(?:function\s+(\w+)|(\w+)\s*[:=]\s*(?:function|\([^)]*\)\s*=>))',
            'java': r'^\s*(?:public|private|protected)?\s*(?:static)?\s*\w+\s+(\w+)\s*\(',
            'cpp': r'^\s*(?:\w+\s+)*(\w+)\s*\([^)]*\)\s*{?',
            'c': r'^\s*(?:\w+\s+)*(\w+)\s*\([^)]*\)\s*{?'
        }
        
        class_patterns = {
            'python': r'^\s*class\s+(\w+)',
            'javascript': r'^\s*class\s+(\w+)',
            'typescript': r'^\s*class\s+(\w+)',
            'java': r'^\s*(?:public|private)?\s*class\s+(\w+)',
            'cpp': r'^\s*class\s+(\w+)',
            'c': r'^\s*(?:struct|typedef\s+struct)\s+(\w+)'
        }
        
        function_pattern = function_patterns.get(language)
        class_pattern = class_patterns.get(language)
        
        i = 0
        while i < len(lines):
            start_line = i + 1
            end_line = min(i + chunk_size, len(lines))
            
            # Extract current function/class context
            for j in range(max(0, i - 20), i + 1):
                if j < len(lines):
                    line = lines[j]
                    
                    if class_pattern:
                        class_match = re.match(class_pattern, line)
                        if class_match:
                            current_class = class_match.group(1)
                    
                    if function_pattern:
                        func_match = re.match(function_pattern, line)
                        if func_match:
                            current_function = func_match.group(1)
            
            chunk_content = '\n'.join(lines[i:end_line])
            
            if chunk_content.strip():  # Only add non-empty chunks
                chunk = CodeChunk(
                    content=chunk_content,
                    file_path=file_path,
                    start_line=start_line,
                    end_line=end_line,
                    repo_name=repo_name,
                    language=language,
                    function_name=current_function,
                    class_name=current_class
                )
                chunks.append(chunk)
            
            # Move to next chunk with overlap
            i += chunk_size - overlap
        
        return chunks
    
    async def index_repository(self, repo_path: str, repo_name: str) -> Dict[str, Any]:
        """Index a complete repository"""
        logger.info(f"Starting to index repository: {repo_name} at {repo_path}")
        
        repo_path = Path(repo_path).resolve()
        if not repo_path.exists():
            raise ValueError(f"Repository path does not exist: {repo_path}")
        
        # Remove existing chunks for this repository
        try:
            existing_ids = self.collection.get(where={"repo_name": repo_name})["ids"]
            if existing_ids:
                self.collection.delete(ids=existing_ids)
                logger.info(f"Removed {len(existing_ids)} existing chunks for {repo_name}")
        except Exception as e:
            logger.warning(f"Could not remove existing chunks: {e}")
        
        gitignore_spec = self._get_gitignore_spec(str(repo_path))
        all_chunks = []
        file_count = 0
        
        # Walk through repository files
        for file_path in repo_path.rglob("*"):
            if file_path.is_file() and self._should_index_file(file_path, gitignore_spec):
                try:
                    relative_path = file_path.relative_to(repo_path)
                    
                    with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    if content.strip():  # Skip empty files
                        language = self._detect_language(file_path)
                        chunks = self._chunk_code(content, str(relative_path), repo_name, language)
                        all_chunks.extend(chunks)
                        file_count += 1
                        
                        if file_count % 10 == 0:
                            logger.info(f"Processed {file_count} files, {len(all_chunks)} chunks")
                
                except Exception as e:
                    logger.warning(f"Could not process file {file_path}: {e}")
        
        if not all_chunks:
            logger.warning(f"No code chunks found in repository {repo_name}")
            return {"repo_name": repo_name, "files": 0, "chunks": 0}
        
        # Generate embeddings and store chunks
        logger.info(f"Generating embeddings for {len(all_chunks)} chunks...")
        
        # Process in batches to avoid memory issues
        batch_size = 100
        for i in range(0, len(all_chunks), batch_size):
            batch = all_chunks[i:i + batch_size]
            
            # Generate embeddings
            texts = [chunk.content for chunk in batch]
            embeddings = self.model.encode(texts, show_progress_bar=False)
            
            # Prepare data for ChromaDB
            ids = [chunk.chunk_id for chunk in batch]
            metadatas = [chunk.to_dict() for chunk in batch]
            documents = texts
            
            # Store in ChromaDB
            self.collection.add(
                ids=ids,
                embeddings=embeddings.tolist(),
                metadatas=metadatas,
                documents=documents
            )
            
            logger.info(f"Stored batch {i//batch_size + 1}/{(len(all_chunks) + batch_size - 1)//batch_size}")
        
        # Store repository metadata
        repo_metadata = {
            "name": repo_name,
            "path": str(repo_path),
            "file_count": file_count,
            "chunk_count": len(all_chunks),
            "last_updated": datetime.now().isoformat()
        }
        
        # Save metadata to a separate collection or file
        metadata_path = Path(self.db_path) / "repo_metadata.json"
        metadata_path.parent.mkdir(exist_ok=True)
        
        existing_metadata = {}
        if metadata_path.exists():
            with open(metadata_path, 'r') as f:
                existing_metadata = json.load(f)
        
        existing_metadata[repo_name] = repo_metadata
        
        with open(metadata_path, 'w') as f:
            json.dump(existing_metadata, f, indent=2)
        
        logger.info(f"Successfully indexed {repo_name}: {file_count} files, {len(all_chunks)} chunks")
        return repo_metadata
    
    async def search_semantic(self, query: str, repo_name: Optional[str] = None, 
                            limit: int = 10, min_similarity: float = 0.3) -> List[Dict[str, Any]]:
        """Perform semantic search on indexed code"""
        # Generate query embedding
        query_embedding = self.model.encode([query])[0]
        
        # Prepare where clause
        where_clause = {}
        if repo_name:
            where_clause["repo_name"] = repo_name
        
        # Search in ChromaDB
        results = self.collection.query(
            query_embeddings=[query_embedding.tolist()],
            n_results=limit * 2,  # Get more results to filter by similarity
            where=where_clause if where_clause else None
        )
        
        # Process results
        search_results = []
        if results["ids"] and results["ids"][0]:
            for i, chunk_id in enumerate(results["ids"][0]):
                similarity = 1 - results["distances"][0][i]  # Convert distance to similarity
                
                if similarity >= min_similarity:
                    metadata = results["metadatas"][0][i]
                    result = {
                        "chunk_id": chunk_id,
                        "similarity": similarity,
                        "content": results["documents"][0][i],
                        **metadata
                    }
                    search_results.append(result)
        
        return search_results[:limit]
    
    async def search_keyword(self, query: str, repo_name: Optional[str] = None,
                           file_types: Optional[List[str]] = None, limit: int = 20) -> List[Dict[str, Any]]:
        """Perform keyword search on indexed code"""
        where_clause = {}
        if repo_name:
            where_clause["repo_name"] = repo_name
        
        # Get all chunks matching repository filter
        all_results = self.collection.get(
            where=where_clause if where_clause else None,
            include=["metadatas", "documents"]
        )
        
        # Filter by keyword and file types
        keyword_results = []
        query_lower = query.lower()
        
        for i, doc in enumerate(all_results["documents"]):
            metadata = all_results["metadatas"][i]
            
            # Check file type filter
            if file_types:
                file_path = metadata["file_path"]
                file_ext = Path(file_path).suffix
                if file_ext not in file_types:
                    continue
            
            # Check if query matches content
            if query_lower in doc.lower():
                result = {
                    "chunk_id": all_results["ids"][i],
                    "content": doc,
                    **metadata
                }
                keyword_results.append(result)
        
        return keyword_results[:limit]
    
    async def list_repositories(self) -> List[Dict[str, Any]]:
        """List all indexed repositories"""
        metadata_path = Path(self.db_path) / "repo_metadata.json"
        
        if not metadata_path.exists():
            return []
        
        with open(metadata_path, 'r') as f:
            metadata = json.load(f)
        
        return list(metadata.values())
    
    async def get_repository_stats(self, repo_name: Optional[str] = None) -> Dict[str, Any]:
        """Get statistics about indexed repositories"""
        where_clause = {}
        if repo_name:
            where_clause["repo_name"] = repo_name
        
        results = self.collection.get(
            where=where_clause if where_clause else None,
            include=["metadatas"]
        )
        
        if not results["metadatas"]:
            return {
                "total_repos": 0,
                "total_files": 0,
                "total_chunks": 0,
                "languages": []
            }
        
        # Analyze metadata
        repos = set()
        files = set()
        languages = set()
        file_types = {}
        
        for metadata in results["metadatas"]:
            repos.add(metadata["repo_name"])
            files.add(f"{metadata['repo_name']}:{metadata['file_path']}")
            if metadata["language"]:
                languages.add(metadata["language"])
            
            # Count file types
            file_ext = Path(metadata["file_path"]).suffix
            file_types[file_ext] = file_types.get(file_ext, 0) + 1
        
        return {
            "total_repos": len(repos),
            "total_files": len(files),
            "total_chunks": len(results["metadatas"]),
            "languages": sorted(list(languages)),
            "file_types": dict(sorted(file_types.items()))
        }
