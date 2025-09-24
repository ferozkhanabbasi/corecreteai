"""
Document management service for CRUD operations on documents.
"""

import json
import os
from typing import List, Dict, Any

from ..config.settings import settings
from ..models.entities import Document
from ..utils.exceptions import DocumentProcessingError
from ..utils.logging_utils import get_logger, log_error
from ..utils.file_utils import ensure_directory_exists, remove_file_safely

logger = get_logger(__name__)


class DocumentManager:
    """Service for managing document metadata."""
    
    def __init__(self):
        """Initialize document manager."""
        self.documents: Dict[str, Document] = {}
        
        # Ensure data directory exists
        ensure_directory_exists(settings.data_dir)
        
        # Load existing documents
        self._load_documents()
        logger.info(f"Document manager initialized with {len(self.documents)} documents")
    
    def _load_documents(self) -> None:
        """Load documents from JSON file."""
        try:
            if not os.path.exists(settings.documents_file):
                logger.info("No documents file found, starting with empty documents")
                return
            
            with open(settings.documents_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            
            self.documents = {}
            for doc_id, doc_data in data.items():
                try:
                    document = Document.from_dict(doc_data)
                    self.documents[doc_id] = document
                except Exception as e:
                    log_error(logger, f"Error loading document {doc_id}", e)
                    continue
            
            logger.info(f"Loaded {len(self.documents)} documents")
            for doc in self.documents.values():
                logger.debug(f"  - {doc.filename} in category '{doc.category}'")
            
        except Exception as e:
            log_error(logger, "Error loading documents", e)
            self.documents = {}
    
    def _save_documents(self) -> None:
        """Save documents to JSON file."""
        try:
            # Convert documents to dictionary format for JSON
            documents_dict = {}
            for doc_id, document in self.documents.items():
                documents_dict[doc_id] = document.to_dict()
            
            with open(settings.documents_file, 'w', encoding='utf-8') as f:
                json.dump(documents_dict, f, indent=2, ensure_ascii=False, default=str)
            
            logger.info(f"Saved {len(self.documents)} documents")
            
        except Exception as e:
            log_error(logger, "Error saving documents", e)
            raise DocumentProcessingError(f"Failed to save documents: {str(e)}")
    
    def add_document(self, document: Document) -> None:
        """
        Add a document to the manager.
        
        Args:
            document: Document to add
        
        Raises:
            DocumentProcessingError: If document already exists
        """
        try:
            if document.id in self.documents:
                raise DocumentProcessingError(f"Document with ID {document.id} already exists")
            
            self.documents[document.id] = document
            self._save_documents()
            
            logger.info(f"Added document: {document.filename} (ID: {document.id})")
            
        except Exception as e:
            if isinstance(e, DocumentProcessingError):
                raise
            log_error(logger, f"Error adding document {document.filename}", e)
            raise DocumentProcessingError(f"Failed to add document: {str(e)}")
    
    def get_document_by_id(self, doc_id: str) -> Document:
        """
        Get document by ID.
        
        Args:
            doc_id: Document ID
        
        Returns:
            Document object
        
        Raises:
            DocumentProcessingError: If document not found
        """
        if doc_id not in self.documents:
            raise DocumentProcessingError(f"Document with ID '{doc_id}' not found")
        
        return self.documents[doc_id]
    
    def get_documents_by_category(self, category: str) -> List[Document]:
        """
        Get all documents in a category.
        
        Args:
            category: Category name
        
        Returns:
            List of documents in the category
        """
        return [doc for doc in self.documents.values() if doc.category == category]
    
    def get_all_documents(self) -> List[Document]:
        """
        Get all documents.
        
        Returns:
            List of all documents
        """
        return list(self.documents.values())
    
    def update_document(self, doc_id: str, **kwargs) -> Document:
        """
        Update document properties.
        
        Args:
            doc_id: Document ID
            **kwargs: Properties to update
        
        Returns:
            Updated document
        
        Raises:
            DocumentProcessingError: If document not found or update fails
        """
        try:
            document = self.get_document_by_id(doc_id)
            
            # Update allowed properties
            allowed_updates = ['filename', 'category', 'chunk_count', 'file_path', 
                             'video_file_path', 'transcript_length', 'transcript_text']
            
            for key, value in kwargs.items():
                if key in allowed_updates:
                    setattr(document, key, value)
            
            self._save_documents()
            
            logger.info(f"Updated document {doc_id}: {kwargs}")
            return document
            
        except Exception as e:
            if isinstance(e, DocumentProcessingError):
                raise
            log_error(logger, f"Error updating document {doc_id}", e)
            raise DocumentProcessingError(f"Failed to update document: {str(e)}")
    
    def delete_document(self, doc_id: str, remove_file: bool = True) -> Document:
        """
        Delete a document.
        
        Args:
            doc_id: Document ID
            remove_file: Whether to remove the physical file
        
        Returns:
            Deleted document
        
        Raises:
            DocumentProcessingError: If document not found or deletion fails
        """
        try:
            document = self.get_document_by_id(doc_id)
            
            # Remove physical file if requested and it exists
            if remove_file and document.file_path and os.path.exists(document.file_path):
                remove_file_safely(document.file_path)
                logger.info(f"Removed file: {document.file_path}")
            
            # Remove from documents dictionary
            del self.documents[doc_id]
            self._save_documents()
            
            logger.info(f"Deleted document: {document.filename} (ID: {doc_id})")
            return document
            
        except Exception as e:
            if isinstance(e, DocumentProcessingError):
                raise
            log_error(logger, f"Error deleting document {doc_id}", e)
            raise DocumentProcessingError(f"Failed to delete document: {str(e)}")
    
    def delete_documents_by_category(self, category: str, remove_files: bool = True) -> List[Document]:
        """
        Delete all documents in a category.
        
        Args:
            category: Category name
            remove_files: Whether to remove physical files
        
        Returns:
            List of deleted documents
        """
        try:
            documents_to_delete = self.get_documents_by_category(category)
            deleted_documents = []
            
            for document in documents_to_delete:
                try:
                    deleted_doc = self.delete_document(document.id, remove_files)
                    deleted_documents.append(deleted_doc)
                except Exception as e:
                    log_error(logger, f"Error deleting document {document.id} in category {category}", e)
                    continue
            
            logger.info(f"Deleted {len(deleted_documents)} documents from category '{category}'")
            return deleted_documents
            
        except Exception as e:
            log_error(logger, f"Error deleting documents in category {category}", e)
            raise DocumentProcessingError(f"Failed to delete documents in category: {str(e)}")
    
    def update_category_for_documents(self, old_category: str, new_category: str) -> int:
        """
        Update category for all documents in a category.
        
        Args:
            old_category: Current category name
            new_category: New category name
        
        Returns:
            Number of documents updated
        """
        try:
            documents_to_update = self.get_documents_by_category(old_category)
            updated_count = 0
            
            for document in documents_to_update:
                document.category = new_category
                updated_count += 1
            
            if updated_count > 0:
                self._save_documents()
                logger.info(f"Updated category for {updated_count} documents: '{old_category}' -> '{new_category}'")
            
            return updated_count
            
        except Exception as e:
            log_error(logger, "Error updating category for documents", e)
            raise DocumentProcessingError(f"Failed to update category for documents: {str(e)}")
    
    def get_documents_summary(self) -> Dict[str, Any]:
        """
        Get summary information about all documents.
        
        Returns:
            Dictionary with document summary information
        """
        try:
            documents_by_category = {}
            documents_by_type = {}
            total_chunks = 0
            
            for document in self.documents.values():
                # Count by category
                category = document.category
                if category not in documents_by_category:
                    documents_by_category[category] = 0
                documents_by_category[category] += 1
                
                # Count by file type
                file_type = document.file_type
                if file_type not in documents_by_type:
                    documents_by_type[file_type] = 0
                documents_by_type[file_type] += 1
                
                # Sum chunks
                total_chunks += document.chunk_count
            
            return {
                "total_documents": len(self.documents),
                "total_chunks": total_chunks,
                "documents_by_category": documents_by_category,
                "documents_by_type": documents_by_type,
                "categories": list(documents_by_category.keys())
            }
            
        except Exception as e:
            log_error(logger, "Error generating documents summary", e)
            return {
                "total_documents": 0,
                "total_chunks": 0,
                "documents_by_category": {},
                "documents_by_type": {},
                "categories": []
            }
    
    def clean_orphaned_documents(self) -> int:
        """
        Remove document metadata for files that no longer exist.
        
        Returns:
            Number of orphaned documents removed
        """
        try:
            orphaned_docs = []
            
            for doc_id, document in self.documents.items():
                # Skip video transcripts (they don't have physical files)
                if document.file_type == 'video_transcript':
                    continue
                
                file_path = document.file_path
                if file_path and not os.path.exists(file_path):
                    orphaned_docs.append(doc_id)
                    logger.info(f"Found orphaned document: {document.filename}")
            
            # Remove orphaned documents
            for doc_id in orphaned_docs:
                del self.documents[doc_id]
                logger.info(f"Removed orphaned document: {doc_id}")
            
            if orphaned_docs:
                self._save_documents()
                logger.info(f"Cleaned {len(orphaned_docs)} orphaned documents")
            
            return len(orphaned_docs)
            
        except Exception as e:
            log_error(logger, "Error cleaning orphaned documents", e)
            return 0
    
    def validate_document_integrity(self) -> Dict[str, Any]:
        """
        Validate the integrity of document data.
        
        Returns:
            Dictionary with validation results
        """
        issues = []
        missing_files = []
        invalid_docs = []
        
        try:
            for doc_id, document in self.documents.items():
                # Check for missing required fields
                if not document.filename or not document.category:
                    invalid_docs.append(doc_id)
                
                # Check for missing files (except video transcripts)
                if document.file_type != 'video_transcript':
                    if document.file_path and not os.path.exists(document.file_path):
                        missing_files.append(document.filename)
            
            if invalid_docs:
                issues.append(f"Documents with missing required fields: {len(invalid_docs)}")
            
            if missing_files:
                issues.append(f"Documents with missing files: {len(missing_files)}")
            
            return {
                "is_valid": len(issues) == 0,
                "issues": issues,
                "invalid_documents": invalid_docs,
                "missing_files": missing_files,
                "total_documents": len(self.documents)
            }
            
        except Exception as e:
            log_error(logger, "Error validating document integrity", e)
            return {
                "is_valid": False,
                "issues": [f"Error during validation: {str(e)}"],
                "invalid_documents": [],
                "missing_files": [],
                "total_documents": len(self.documents)
            }