"""
Refactored RAG System - Main coordinator class.
"""

import os
from typing import List, Dict, Any, Iterator

from .models.entities import QueryResult, SystemStatus
from .services.openai_service import OpenAIService
from .services.document_service import DocumentProcessor
from .services.vector_service import VectorStoreManager
from .services.category_service import CategoryManager
from .services.document_manager import DocumentManager
from .utils.exceptions import RAGSystemError, CategoryError
from .utils.logging_utils import setup_logging, get_logger, log_error
from .utils.validation import validate_query

# Set up logging
setup_logging()
logger = get_logger(__name__)


class RAGSystem:
    """
    Main RAG System coordinator that orchestrates all services.
    
    This refactored version delegates specific responsibilities to specialized services:
    - OpenAIService: Handle OpenAI API interactions
    - DocumentProcessor: Process and chunk documents  
    - VectorStoreManager: Manage FAISS vector stores
    - CategoryManager: Handle category CRUD operations
    - DocumentManager: Handle document metadata management
    """
    
    def __init__(self, openai_api_key: str = None):
        """
        Initialize the RAG system with all required services.
        
        Args:
            openai_api_key: OpenAI API key (optional, uses settings if not provided)
        """
        try:
            logger.info("Initializing RAG System...")
            
            # Initialize core services
            self.openai_service = OpenAIService(openai_api_key)
            self.document_processor = DocumentProcessor()
            self.vector_store_manager = VectorStoreManager(self.openai_service)
            self.category_manager = CategoryManager()
            self.document_manager = DocumentManager()
            
            # Load existing vector stores
            self._initialize_system()
            
            logger.info("RAG System initialized successfully")
            
        except Exception as e:
            log_error(logger, "Failed to initialize RAG System", e)
            raise RAGSystemError(f"System initialization failed: {str(e)}")
    
    def _initialize_system(self) -> None:
        """Initialize system by loading existing data and performing integrity checks."""
        try:
            # Load existing vector stores
            load_results = self.vector_store_manager.load_existing_vector_stores()
            logger.info(f"Loaded vector stores: {list(load_results.keys())}")
            
            # Update category document counts
            self._update_category_document_counts()
            
            # Clean up any orphaned documents
            orphaned_count = self.document_manager.clean_orphaned_documents()
            if orphaned_count > 0:
                logger.info(f"Cleaned up {orphaned_count} orphaned documents")
            
            logger.info("System initialization completed")
            
        except Exception as e:
            log_error(logger, "Error during system initialization", e)
            # Don't raise here - system can still function with reduced capabilities
    
    def _update_category_document_counts(self) -> None:
        """Update document counts for all categories."""
        try:
            category_counts = {}
            for category in self.category_manager.get_all_categories():
                doc_count = len(self.document_manager.get_documents_by_category(category.name))
                category_counts[category.name] = doc_count
            
            # Use batch update to save only once
            self.category_manager.batch_update_document_counts(category_counts)
        except Exception as e:
            log_error(logger, "Error updating category document counts", e)
    
    # === Document Processing Methods ===
    
    def process_document(self, file_path: str, original_filename: str, category: str) -> bool:
        """
        Process and store a document in the specified category.
        
        Args:
            file_path: Path to the document file
            original_filename: Original filename
            category: Target category
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Processing document: {original_filename} in category: {category}")
            
            # Validate category exists
            if not self.category_manager.category_exists(category):
                raise CategoryError(f"Category '{category}' does not exist")
            
            # Process document and get chunks
            document, chunks = self.document_processor.process_document_file(
                file_path, original_filename, category
            )
            
            # Add document to manager
            self.document_manager.add_document(document)
            
            # Add chunks to vector store
            success = self.vector_store_manager.add_documents_to_vector_store(category, chunks)
            
            if success:
                # Update category document count
                self._update_category_document_counts()
                logger.info(f"Successfully processed document: {original_filename}")
                return True
            else:
                # Rollback document addition
                self.document_manager.delete_document(document.id, remove_file=False)
                logger.error(f"Failed to add document to vector store: {original_filename}")
                return False
                
        except Exception as e:
            log_error(logger, f"Error processing document {original_filename}", e)
            return False
    
    def process_transcript(self, transcript_text: str, original_filename: str, category: str, 
                          video_file_path: str = None, doc_id: str = None) -> bool:
        """
        Process video transcript and store in vector database.
        
        Args:
            transcript_text: The transcript content
            original_filename: Original filename
            category: Target category
            video_file_path: Path to video file
            doc_id: Optional document ID
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Processing transcript: {original_filename} in category: {category}")
            
            # Validate category exists
            if not self.category_manager.category_exists(category):
                raise CategoryError(f"Category '{category}' does not exist")
            
            # Process transcript and get chunks
            document, chunks = self.document_processor.process_transcript_file(
                transcript_text, original_filename, category, video_file_path, doc_id
            )
            
            # Add document to manager
            self.document_manager.add_document(document)
            
            # Add chunks to vector store
            success = self.vector_store_manager.add_documents_to_vector_store(category, chunks)
            
            if success:
                # Update category document count
                self._update_category_document_counts()
                logger.info(f"Successfully processed transcript: {original_filename}")
                return True
            else:
                # Rollback document addition
                self.document_manager.delete_document(document.id, remove_file=False)
                logger.error(f"Failed to add transcript to vector store: {original_filename}")
                return False
                
        except Exception as e:
            log_error(logger, f"Error processing transcript {original_filename}", e)
            return False
    
    def delete_document(self, doc_id: str) -> bool:
        """
        Delete a document and its chunks from the vector store.
        
        Args:
            doc_id: Document ID
        
        Returns:
            True if successful, False otherwise
        """
        try:
            # Get document info before deletion
            document = self.document_manager.get_document_by_id(doc_id)
            
            # Delete document from manager (this also removes physical file)
            self.document_manager.delete_document(doc_id, remove_file=True)
            
            # Note: Individual chunk removal from vector store is complex and not implemented
            # In practice, vector stores are rebuilt when needed
            
            # Update category document count
            self._update_category_document_counts()
            
            logger.info(f"Successfully deleted document: {document.filename}")
            return True
            
        except Exception as e:
            log_error(logger, f"Error deleting document {doc_id}", e)
            return False
    
    # === Query Methods ===
    
    def query(self, query: str, category: str) -> QueryResult:
        """
        Query the RAG system for a specific category.
        
        Args:
            query: Search query
            category: Category to search in
        
        Returns:
            QueryResult with answer and sources
        """
        try:
            logger.info(f"Processing query: '{query}' in category: '{category}'")
            
            # Validate query
            validation = validate_query(query)
            if not validation["valid"]:
                return QueryResult(
                    answer=f"Invalid query: {validation['message']}",
                    sources=[],
                    query=query,
                    category=category
                )
            
            # Check if category exists
            if not self.category_manager.category_exists(category):
                available_categories = self.category_manager.get_category_names()
                return QueryResult(
                    answer=f"Category '{category}' does not exist. Available categories: {available_categories}",
                    sources=[],
                    query=query,
                    category=category
                )
            
            # Search for relevant documents
            try:
                relevant_docs = self.vector_store_manager.search_similar_documents(category, query)
            except Exception as e:
                log_error(logger, f"Error searching vector store for category {category}", e)
                
                # Try to rebuild vector store if it's missing
                logger.info(f"Attempting to rebuild vector store for category: {category}")
                if self.rebuild_vector_store_manual(category):
                    logger.info(f"Successfully rebuilt vector store for {category}, retrying search")
                    relevant_docs = self.vector_store_manager.search_similar_documents(category, query)
                else:
                    docs_in_category = self.document_manager.get_documents_by_category(category)
                    if not docs_in_category:
                        return QueryResult(
                            answer=f"No documents found in category '{category}'. Please upload some documents first.",
                            sources=[],
                            query=query,
                            category=category
                        )
                    else:
                        return QueryResult(
                            answer=f"Documents exist for category '{category}' but vector index could not be rebuilt. Please try re-uploading the documents.",
                            sources=[],
                            query=query,
                            category=category
                        )
            
            if not relevant_docs:
                return QueryResult(
                    answer="No relevant documents found for your query.",
                    sources=[],
                    query=query,
                    category=category
                )
            
            # Prepare context and get answer from OpenAI
            context = "\n\n".join([doc.page_content for doc in relevant_docs])
            answer = self.openai_service.answer_query_with_context(context, query)
            
            # Prepare sources
            sources = []
            for doc in relevant_docs:
                source_info = {
                    "filename": doc.metadata.get("filename", "Unknown"),
                    "chunk_id": doc.metadata.get("chunk_id", 0),
                    "content_preview": doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                }
                
                # Add page/row information if available
                if "page" in doc.metadata:
                    source_info["page"] = doc.metadata["page"]
                elif "row" in doc.metadata:
                    source_info["row"] = doc.metadata["row"]
                elif "paragraph" in doc.metadata:
                    source_info["paragraph"] = doc.metadata["paragraph"]
                
                sources.append(source_info)
            
            result = QueryResult(
                answer=answer,
                sources=sources,
                query=query,
                category=category
            )
            
            logger.info(f"Successfully processed query with {len(sources)} sources")
            return result
            
        except Exception as e:
            log_error(logger, f"Error processing query: {query}", e)
            return QueryResult(
                answer=f"An error occurred while processing your query: {str(e)}",
                sources=[],
                query=query,
                category=category
            )
    
    def query_stream(self, query: str, category: str) -> Iterator[str]:
        """
        Query the RAG system with streaming response.
        
        Args:
            query: Search query
            category: Category to search in
        
        Yields:
            Response tokens as they arrive from OpenAI
        """
        try:
            logger.info(f"Processing streaming query: '{query}' in category: '{category}'")
            
            # Validate query
            validation = validate_query(query)
            if not validation["valid"]:
                yield f"Invalid query: {validation['message']}"
                return
            
            # Check if category exists
            if not self.category_manager.category_exists(category):
                available_categories = self.category_manager.get_category_names()
                yield f"Category '{category}' does not exist. Available categories: {available_categories}"
                return
            
            # Search for relevant documents
            try:
                relevant_docs = self.vector_store_manager.search_similar_documents(category, query)
            except Exception as e:
                log_error(logger, f"Error searching vector store for category {category}", e)
                
                # Try to rebuild vector store if it's missing
                logger.info(f"Attempting to rebuild vector store for category: {category}")
                if self.rebuild_vector_store_manual(category):
                    logger.info(f"Successfully rebuilt vector store for {category}, retrying search")
                    relevant_docs = self.vector_store_manager.search_similar_documents(category, query)
                else:
                    docs_in_category = self.document_manager.get_documents_by_category(category)
                    if not docs_in_category:
                        yield f"No documents found in category '{category}'. Please upload some documents first."
                        return
                    else:
                        yield f"Documents exist for category '{category}' but vector index could not be rebuilt. Please try re-uploading the documents."
                        return
            
            if not relevant_docs:
                yield "No relevant documents found for your query."
                return
            
            # Prepare context and sources
            context = "\n\n".join([doc.page_content for doc in relevant_docs])
            
            # Prepare sources before streaming
            sources = []
            for doc in relevant_docs:
                source_info = {
                    "filename": doc.metadata.get("filename", "Unknown"),
                    "chunk_id": doc.metadata.get("chunk_id", 0),
                    "content_preview": doc.page_content[:200] + "..." if len(doc.page_content) > 200 else doc.page_content
                }
                
                # Add page/row information if available
                if "page" in doc.metadata:
                    source_info["page"] = doc.metadata["page"]
                elif "row" in doc.metadata:
                    source_info["row"] = doc.metadata["row"]
                elif "paragraph" in doc.metadata:
                    source_info["paragraph"] = doc.metadata["paragraph"]
                
                sources.append(source_info)
            
            # Yield sources first
            yield {"sources": sources}
            
            # Stream answer from OpenAI
            for token in self.openai_service.answer_query_with_context_stream(context, query):
                yield token
            
            logger.info(f"Successfully processed streaming query with {len(sources)} sources")
            
        except Exception as e:
            log_error(logger, f"Error processing streaming query: {query}", e)
            yield f"An error occurred while processing your query: {str(e)}"
    
    # === Category Management Methods ===
    
    def get_categories(self) -> List[str]:
        """Get all category names."""
        return self.category_manager.get_category_names()
    
    def get_categories_with_details(self) -> Dict[str, Dict]:
        """Get all categories with full details."""
        categories_dict = {}
        for category in self.category_manager.get_all_categories():
            categories_dict[category.id] = category.to_dict()
        return categories_dict
    
    def create_category(self, category_name: str, description: str = "") -> Dict[str, Any]:
        """Create a new category."""
        try:
            category = self.category_manager.create_category(category_name, description)
            return {
                "success": True,
                "message": "Category created successfully",
                "category": category.to_dict()
            }
        except CategoryError as e:
            return {"success": False, "message": str(e)}
        except Exception as e:
            log_error(logger, f"Unexpected error creating category {category_name}", e)
            return {"success": False, "message": f"Failed to create category: {str(e)}"}
    
    def delete_category(self, category_name: str) -> Dict[str, Any]:
        """Delete a category and all its documents."""
        try:
            # Get category info
            category = self.category_manager.get_category_by_name(category_name)
            
            # Delete all documents in the category
            deleted_docs = self.document_manager.delete_documents_by_category(category_name, remove_files=True)
            
            # Delete vector store
            self.vector_store_manager.delete_vector_store(category_name)
            
            # Delete category
            self.category_manager.delete_category(category.id)
            
            return {
                "success": True,
                "message": "Category deleted successfully",
                "deleted_documents": len(deleted_docs),
                "removed_files": len(deleted_docs)
            }
        except CategoryError as e:
            return {"success": False, "message": str(e)}
        except Exception as e:
            log_error(logger, f"Error deleting category {category_name}", e)
            return {"success": False, "message": f"Failed to delete category: {str(e)}"}
    
    def rename_category(self, old_name: str, new_name: str) -> Dict[str, Any]:
        """Rename a category and update all associated documents."""
        try:
            # Get category by old name
            category = self.category_manager.get_category_by_name(old_name)
            
            # Update category name
            updated_category = self.category_manager.update_category(category.id, name=new_name)
            
            # Update documents
            updated_docs = self.document_manager.update_category_for_documents(old_name, new_name)
            
            # Move vector store (delete old, will be recreated with new name when needed)
            self.vector_store_manager.delete_vector_store(old_name)
            
            return {
                "success": True,
                "message": "Category renamed successfully",
                "category": updated_category.to_dict(),
                "updated_documents": updated_docs,
                "moved_files": 1 if updated_docs > 0 else 0
            }
        except CategoryError as e:
            return {"success": False, "message": str(e)}
        except Exception as e:
            log_error(logger, f"Error renaming category from '{old_name}' to '{new_name}'", e)
            return {"success": False, "message": f"Failed to rename category: {str(e)}"}
    
    # === Document Information Methods ===
    
    def get_all_documents(self) -> List[Dict]:
        """Get all documents metadata."""
        documents = self.document_manager.get_all_documents()
        return [doc.to_dict() for doc in documents]
    
    def get_documents_by_category(self, category: str) -> List[Dict]:
        """Get documents for a specific category."""
        documents = self.document_manager.get_documents_by_category(category)
        return [doc.to_dict() for doc in documents]
    
    # === System Management Methods ===
    
    def rebuild_vector_store_manual(self, category: str) -> bool:
        """Manually rebuild vector store for a category."""
        try:
            # Get all documents for this category
            documents = self.document_manager.get_documents_by_category(category)
            
            if not documents:
                logger.warning(f"No documents found for category: {category}")
                return False
            
            all_chunks = []
            successful_docs = 0
            
            for document in documents:
                try:
                    if document.file_type == 'video_transcript':
                        # Process transcript
                        _, chunks = self.document_processor.process_transcript_file(
                            document.transcript_text, document.filename, category,
                            document.video_file_path, document.id
                        )
                    else:
                        # Process regular document
                        if not document.file_path or not os.path.exists(document.file_path):
                            logger.warning(f"File not found for document: {document.filename}")
                            continue
                        
                        _, chunks = self.document_processor.process_document_file(
                            document.file_path, document.filename, category, document.id
                        )
                    
                    all_chunks.extend(chunks)
                    successful_docs += 1
                    
                except Exception as e:
                    log_error(logger, f"Error processing document {document.filename} during rebuild", e)
                    continue
            
            if all_chunks:
                # Rebuild vector store
                success = self.vector_store_manager.rebuild_vector_store(category, all_chunks)
                if success:
                    logger.info(f"Successfully rebuilt vector store for {category} with {len(all_chunks)} chunks from {successful_docs} documents")
                    return True
            
            logger.warning(f"No valid chunks found for category: {category}")
            return False
            
        except Exception as e:
            log_error(logger, f"Error rebuilding vector store for category {category}", e)
            return False
    
    def rebuild_all_vector_stores(self) -> Dict[str, bool]:
        """Rebuild all vector stores."""
        results = {}
        for category in self.get_categories():
            logger.info(f"Rebuilding vector store for category: {category}")
            results[category] = self.rebuild_vector_store_manual(category)
        return results
    
    def get_system_status(self) -> SystemStatus:
        """Get comprehensive system status."""
        try:
            # Get basic info
            categories = self.get_categories()
            documents = self.document_manager.get_all_documents()
            
            # Get vector store info
            vector_info = self.vector_store_manager.get_all_vector_stores_info()
            vector_stores_loaded = [cat for cat, info in vector_info.items() if info["exists"]]
            
            # Count documents by category
            documents_by_category = {}
            for category in categories:
                doc_count = len([doc for doc in documents if doc.category == category])
                documents_by_category[category] = doc_count
            
            # Count vectors by category
            vector_counts_by_category = {}
            faiss_files_status = {}
            for category in categories:
                info = vector_info.get(category, {})
                vector_counts_by_category[category] = info.get("vector_count", 0)
                faiss_files_status[category] = {
                    "faiss_exists": info.get("files_exist", False),
                    "pkl_exists": info.get("files_exist", False)
                }
            
            return SystemStatus(
                categories=categories,
                total_documents=len(documents),
                vector_stores_loaded=vector_stores_loaded,
                documents_by_category=documents_by_category,
                vector_counts_by_category=vector_counts_by_category,
                faiss_files_status=faiss_files_status
            )
            
        except Exception as e:
            log_error(logger, "Error getting system status", e)
            return SystemStatus(
                categories=[],
                total_documents=0,
                vector_stores_loaded=[],
                documents_by_category={},
                vector_counts_by_category={},
                faiss_files_status={},
                is_healthy=False,
                issues=[f"Error getting system status: {str(e)}"]
            )
    
    def validate_system_integrity(self) -> Dict[str, Any]:
        """Validate system integrity and provide repair recommendations."""
        try:
            issues = []
            recommendations = []
            
            # Validate categories
            category_validation = self.category_manager.validate_category_integrity()
            if not category_validation["is_valid"]:
                issues.extend(category_validation["issues"])
                recommendations.append("Fix category data integrity issues")
            
            # Validate documents
            document_validation = self.document_manager.validate_document_integrity()
            if not document_validation["is_valid"]:
                issues.extend(document_validation["issues"])
                if document_validation["missing_files"]:
                    recommendations.append("Clean orphaned documents with missing files")
            
            # Check vector stores
            vector_info = self.vector_store_manager.get_all_vector_stores_info()
            missing_vector_stores = []
            for category in self.get_categories():
                info = vector_info.get(category, {})
                if not info.get("exists", False) or not info.get("files_exist", False):
                    missing_vector_stores.append(category)
            
            if missing_vector_stores:
                issues.append(f"Missing vector stores for categories: {missing_vector_stores}")
                recommendations.append("Rebuild missing vector stores")
            
            return {
                "is_healthy": len(issues) == 0,
                "issues": issues,
                "recommendations": recommendations,
                "missing_vector_stores": missing_vector_stores,
                "category_issues": category_validation.get("issues", []),
                "document_issues": document_validation.get("issues", [])
            }
            
        except Exception as e:
            log_error(logger, "Error validating system integrity", e)
            return {
                "is_healthy": False,
                "issues": [f"Error during validation: {str(e)}"],
                "recommendations": ["Check system logs for details"],
                "missing_vector_stores": [],
                "category_issues": [],
                "document_issues": []
            }
    
    def clean_orphaned_documents(self) -> int:
        """Remove document metadata for files that no longer exist."""
        return self.document_manager.clean_orphaned_documents()
    
    # === Backwards Compatibility Properties ===
    
    @property
    def documents(self) -> Dict[str, Dict]:
        """Backwards compatibility property for accessing documents as dictionaries."""
        return {doc.id: doc.to_dict() for doc in self.document_manager.get_all_documents()}


# Convenience function for system recovery
def recover_rag_system() -> RAGSystem:
    """Helper function to recover a corrupted RAG system."""
    try:
        logger.info("=== RAG SYSTEM RECOVERY ===")
        
        rag = RAGSystem()
        
        # Get system status
        status = rag.get_system_status()
        logger.info(f"System Status: {len(status.categories)} categories, {status.total_documents} documents")
        
        # Validate integrity
        integrity = rag.validate_system_integrity()
        logger.info(f"Integrity Check: {'HEALTHY' if integrity['is_healthy'] else 'ISSUES FOUND'}")
        
        if not integrity["is_healthy"]:
            logger.info("Issues found. Starting recovery...")
            
            # Clean orphaned documents
            orphaned = rag.clean_orphaned_documents()
            logger.info(f"Cleaned {orphaned} orphaned documents")
            
            # Rebuild missing vector stores
            missing_stores = integrity.get("missing_vector_stores", [])
            for category in missing_stores:
                logger.info(f"Rebuilding vector store for: {category}")
                success = rag.rebuild_vector_store_manual(category)
                logger.info(f"Rebuild {'successful' if success else 'failed'} for {category}")
        
        logger.info("=== RECOVERY COMPLETE ===")
        return rag
        
    except Exception as e:
        log_error(logger, "Recovery failed", e)
        raise RAGSystemError(f"System recovery failed: {str(e)}")


if __name__ == "__main__":
    # Test recovery
    rag_system = recover_rag_system()