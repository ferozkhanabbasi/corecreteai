"""
Data models for documents, categories, and other entities.
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import Dict, List, Any, Optional
import uuid


@dataclass
class Document:
    """Represents a document in the RAG system."""
    id: str
    filename: str
    category: str
    upload_time: str
    chunk_count: int
    file_type: str
    file_path: str = ""
    video_file_path: Optional[str] = None
    transcript_length: Optional[int] = None
    transcript_text: Optional[str] = None
    
    @classmethod
    def create_new(cls, filename: str, category: str, file_type: str, 
                   file_path: str = "", **kwargs) -> 'Document':
        """Create a new document with generated ID and current timestamp."""
        return cls(
            id=str(uuid.uuid4()),
            filename=filename,
            category=category,
            upload_time=datetime.now().isoformat(),
            chunk_count=0,
            file_type=file_type,
            file_path=file_path,
            **kwargs
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert document to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "filename": self.filename,
            "file_path": self.file_path,
            "video_file_path": self.video_file_path,
            "category": self.category,
            "upload_time": self.upload_time,
            "chunk_count": self.chunk_count,
            "file_type": self.file_type,
            "transcript_length": self.transcript_length,
            "transcript_text": self.transcript_text
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Document':
        """Create document from dictionary."""
        return cls(
            id=data["id"],
            filename=data["filename"],
            file_path=data.get("file_path", ""),
            video_file_path=data.get("video_file_path"),
            category=data["category"],
            upload_time=data["upload_time"],
            chunk_count=data["chunk_count"],
            file_type=data["file_type"],
            transcript_length=data.get("transcript_length"),
            transcript_text=data.get("transcript_text")
        )


@dataclass
class Category:
    """Represents a category in the RAG system."""
    id: str
    name: str
    description: str
    created_at: str
    updated_at: str
    document_count: int = 0
    
    @classmethod
    def create_new(cls, name: str, description: str = "") -> 'Category':
        """Create a new category with generated ID and current timestamps."""
        now = datetime.now().isoformat()
        return cls(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            created_at=now,
            updated_at=now,
            document_count=0
        )
    
    def update_timestamp(self):
        """Update the updated_at timestamp."""
        self.updated_at = datetime.now().isoformat()
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert category to dictionary for JSON serialization."""
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "document_count": self.document_count
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Category':
        """Create category from dictionary."""
        return cls(
            id=data["id"],
            name=data["name"],
            description=data.get("description", ""),
            created_at=data["created_at"],
            updated_at=data["updated_at"],
            document_count=data.get("document_count", 0)
        )


@dataclass
class QueryResult:
    """Represents the result of a RAG query."""
    answer: str
    sources: List[Dict[str, Any]]
    query: str = ""
    category: str = ""
    timestamp: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert query result to dictionary for JSON serialization."""
        return {
            "answer": self.answer,
            "sources": self.sources,
            "query": self.query,
            "category": self.category,
            "timestamp": self.timestamp
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'QueryResult':
        """Create query result from dictionary."""
        return cls(
            answer=data["answer"],
            sources=data["sources"],
            query=data.get("query", ""),
            category=data.get("category", ""),
            timestamp=data.get("timestamp", datetime.now().isoformat())
        )


@dataclass
class DocumentChunk:
    """Represents a chunk of a document."""
    doc_id: str
    filename: str
    category: str
    chunk_id: int
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_langchain_document(self):
        """Convert to LangChain Document format."""
        from langchain.schema import Document as LangChainDocument
        
        full_metadata = {
            "doc_id": self.doc_id,
            "filename": self.filename,
            "category": self.category,
            "chunk_id": self.chunk_id,
            **self.metadata
        }
        
        return LangChainDocument(
            page_content=self.content,
            metadata=full_metadata
        )


@dataclass
class SystemStatus:
    """Represents the overall system status."""
    categories: List[str]
    total_documents: int
    vector_stores_loaded: List[str]
    documents_by_category: Dict[str, int]
    vector_counts_by_category: Dict[str, int]
    faiss_files_status: Dict[str, Dict[str, bool]]
    is_healthy: bool = True
    issues: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert system status to dictionary for JSON serialization."""
        return {
            "categories": self.categories,
            "total_documents": self.total_documents,
            "vector_stores_loaded": self.vector_stores_loaded,
            "documents_by_category": self.documents_by_category,
            "vector_counts_by_category": self.vector_counts_by_category,
            "faiss_files_status": self.faiss_files_status,
            "is_healthy": self.is_healthy,
            "issues": self.issues
        }