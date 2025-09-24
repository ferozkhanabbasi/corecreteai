"""
Custom exceptions for the RAG system.
"""


class RAGSystemError(Exception):
    """Base exception for RAG system errors."""
    pass


class DocumentProcessingError(RAGSystemError):
    """Raised when document processing fails."""
    pass


class VectorStoreError(RAGSystemError):
    """Raised when vector store operations fail."""
    pass


class CategoryError(RAGSystemError):
    """Raised when category operations fail."""
    pass


class QueryError(RAGSystemError):
    """Raised when query processing fails."""
    pass


class ValidationError(RAGSystemError):
    """Raised when input validation fails."""
    pass


class ConfigurationError(RAGSystemError):
    """Raised when configuration is invalid."""
    pass


class OpenAIServiceError(RAGSystemError):
    """Raised when OpenAI API calls fail."""
    pass


class FileOperationError(RAGSystemError):
    """Raised when file operations fail."""
    pass