"""
Vector store management service for FAISS operations.
"""

import os
from typing import List, Dict
from langchain_community.vectorstores import FAISS
from langchain.schema import Document as LangChainDocument

from ..config.settings import settings
from ..models.entities import DocumentChunk
from ..services.openai_service import OpenAIService
from ..utils.exceptions import VectorStoreError
from ..utils.logging_utils import get_logger, log_error
from ..utils.file_utils import ensure_directory_exists, remove_file_safely
from ..utils.cache_utils import cached_query, clear_cache_for_category

logger = get_logger(__name__)


class VectorStoreManager:
    """Service for managing FAISS vector stores."""
    
    def __init__(self, openai_service: OpenAIService):
        """
        Initialize vector store manager.
        
        Args:
            openai_service: OpenAI service for embeddings
        """
        self.openai_service = openai_service
        self.embeddings = openai_service.get_embeddings()
        self.vector_stores: Dict[str, FAISS] = {}
        
        # Ensure FAISS directory exists
        ensure_directory_exists(settings.faiss_dir)
        logger.info("Vector store manager initialized")
    
    def load_existing_vector_stores(self) -> Dict[str, bool]:
        """
        Load existing FAISS vector stores from disk.
        
        Returns:
            Dict mapping category names to load success status
        """
        results = {}
        
        try:
            if not os.path.exists(settings.faiss_dir):
                logger.info("No FAISS directory found, starting fresh")
                return results
            
            # Get all directories in the FAISS directory
            for item in os.listdir(settings.faiss_dir):
                category_path = os.path.join(settings.faiss_dir, item)
                if os.path.isdir(category_path):
                    try:
                        logger.info(f"Attempting to load FAISS index for category: {item}")
                        
                        # Check if the required FAISS files exist
                        index_file = os.path.join(category_path, "index.faiss")
                        pkl_file = os.path.join(category_path, "index.pkl")
                        
                        if os.path.exists(index_file) and os.path.exists(pkl_file):
                            # Load the FAISS vector store
                            vector_store = FAISS.load_local(
                                category_path, 
                                self.embeddings, 
                                allow_dangerous_deserialization=True
                            )
                            self.vector_stores[item] = vector_store
                            results[item] = True
                            logger.info(f"Successfully loaded FAISS index for category: {item} with {vector_store.index.ntotal} vectors")
                        else:
                            logger.warning(f"Missing FAISS files for category {item}")
                            results[item] = False
                            
                    except Exception as e:
                        log_error(logger, f"Failed to load FAISS index for category {item}", e)
                        results[item] = False
            
            logger.info(f"Loaded vector stores for categories: {list(self.vector_stores.keys())}")
            return results
            
        except Exception as e:
            log_error(logger, "Error loading existing vector stores", e)
            raise VectorStoreError(f"Failed to load existing vector stores: {str(e)}")
    
    def create_vector_store(self, category: str, chunks: List[DocumentChunk]) -> bool:
        """
        Create a new vector store for a category.
        
        Args:
            category: Category name
            chunks: List of document chunks to add
        
        Returns:
            True if successful, False otherwise
        
        Raises:
            VectorStoreError: If creation fails
        """
        try:
            if not chunks:
                raise VectorStoreError("No chunks provided for vector store creation")
            
            logger.info(f"Creating new vector store for category: {category} with {len(chunks)} chunks")
            
            # Convert chunks to LangChain documents
            langchain_docs = [chunk.to_langchain_document() for chunk in chunks]
            
            # Create FAISS vector store
            vector_store = FAISS.from_documents(langchain_docs, self.embeddings)
            self.vector_stores[category] = vector_store
            
            # Save to disk
            self._save_vector_store(category, vector_store)
            
            logger.info(f"Successfully created vector store for {category} with {len(chunks)} chunks")
            return True
            
        except Exception as e:
            log_error(logger, f"Error creating vector store for category {category}", e)
            raise VectorStoreError(f"Failed to create vector store: {str(e)}")
    
    def add_documents_to_vector_store(self, category: str, chunks: List[DocumentChunk]) -> bool:
        """
        Add documents to an existing vector store.
        
        Args:
            category: Category name
            chunks: List of document chunks to add
        
        Returns:
            True if successful, False otherwise
        
        Raises:
            VectorStoreError: If addition fails
        """
        try:
            if not chunks:
                logger.warning(f"No chunks provided to add to category {category}")
                return True
            
            logger.info(f"Adding {len(chunks)} chunks to vector store for category: {category}")
            
            # Convert chunks to LangChain documents
            langchain_docs = [chunk.to_langchain_document() for chunk in chunks]
            
            if category not in self.vector_stores:
                # Create new vector store if it doesn't exist
                return self.create_vector_store(category, chunks)
            else:
                # Add to existing vector store
                self.vector_stores[category].add_documents(langchain_docs)
                
            # Save updated vector store
            self._save_vector_store(category, self.vector_stores[category])
            
            # Clear cache for this category since vector store has changed
            clear_cache_for_category(category)
            
            logger.info(f"Successfully added {len(chunks)} chunks to category {category}")
            return True
            
        except Exception as e:
            log_error(logger, f"Error adding documents to vector store for category {category}", e)
            raise VectorStoreError(f"Failed to add documents to vector store: {str(e)}")
    
    @cached_query(ttl=900)  # Cache for 15 minutes
    def search_similar_documents(self, category: str, query: str, k: int = None, 
                               use_mmr: bool = None) -> List[LangChainDocument]:
        """
        Enhanced search for similar documents with MMR support.
        
        Args:
            category: Category to search in
            query: Search query
            k: Number of results to return
            use_mmr: Whether to use Maximum Marginal Relevance for diversity
        
        Returns:
            List of similar documents
        
        Raises:
            VectorStoreError: If search fails
        """
        try:
            if category not in self.vector_stores:
                raise VectorStoreError(f"No vector store found for category: {category}")
            
            if k is None:
                k = settings.similarity_search_k
            if use_mmr is None:
                use_mmr = settings.enable_mmr
            
            vector_store = self.vector_stores[category]
            
            if use_mmr:
                # Use MMR for diversity-aware retrieval
                mmr_k = min(settings.max_marginal_relevance_k, k * 2)  # Fetch more for MMR selection
                results = vector_store.max_marginal_relevance_search(
                    query, 
                    k=k,
                    fetch_k=mmr_k,
                    lambda_mult=1.0 - settings.mmr_diversity_score  # Convert diversity score to lambda
                )
                logger.info(f"MMR search returned {len(results)} diverse documents for category {category}")
            else:
                # Standard similarity search
                results = vector_store.similarity_search(query, k=k)
                logger.info(f"Similarity search returned {len(results)} documents for category {category}")
            
            # Enhanced filtering and quality assessment
            filtered_results = self._filter_and_rank_results(results, query)
            
            logger.info(f"Final filtered results: {len(filtered_results)} high-quality documents")
            return filtered_results
            
        except Exception as e:
            log_error(logger, f"Error searching vector store for category {category}", e)
            raise VectorStoreError(f"Failed to search vector store: {str(e)}")
    
    def _filter_and_rank_results(self, results: List[LangChainDocument], query: str) -> List[LangChainDocument]:
        """
        Filter and rank search results for quality.
        
        Args:
            results: Raw search results
            query: Original search query
            
        Returns:
            Filtered and ranked results
        """
        filtered_results = []
        query_lower = query.lower()
        
        for doc in results:
            content = doc.page_content.strip()
            
            # Basic quality filters
            if len(content) < settings.min_chunk_size:
                continue
                
            # Check for content relevance (simple keyword matching for now)
            content_lower = content.lower()
            
            # Score based on keyword presence (simple heuristic)
            query_words = set(query_lower.split())
            content_words = set(content_lower.split())
            keyword_overlap = len(query_words.intersection(content_words))
            
            # Add relevance score to metadata
            relevance_score = keyword_overlap / len(query_words) if query_words else 0
            doc.metadata['relevance_score'] = relevance_score
            doc.metadata['content_length'] = len(content)
            
            # Only include documents with some relevance
            if relevance_score > 0 or len(content) > 100:  # Include longer documents even with low keyword match
                filtered_results.append(doc)
        
        # Sort by relevance score (highest first)
        filtered_results.sort(key=lambda x: x.metadata.get('relevance_score', 0), reverse=True)
        
        return filtered_results
    
    def search_with_score(self, category: str, query: str, k: int = None) -> List[tuple]:
        """
        Search with similarity scores.
        
        Args:
            category: Category to search in
            query: Search query
            k: Number of results to return
        
        Returns:
            List of (document, score) tuples
        
        Raises:
            VectorStoreError: If search fails
        """
        try:
            if category not in self.vector_stores:
                raise VectorStoreError(f"No vector store found for category: {category}")
            
            if k is None:
                k = settings.similarity_search_k
            
            vector_store = self.vector_stores[category]
            results_with_scores = vector_store.similarity_search_with_score(query, k=k)
            
            # Filter and add score information
            filtered_results = []
            for doc, score in results_with_scores:
                if len(doc.page_content.strip()) > settings.min_chunk_size:
                    doc.metadata['similarity_score'] = float(score)
                    filtered_results.append((doc, score))
            
            logger.info(f"Found {len(filtered_results)} scored documents for category {category}")
            return filtered_results
            
        except Exception as e:
            log_error(logger, f"Error in scored search for category {category}", e)
            raise VectorStoreError(f"Failed to perform scored search: {str(e)}")
    
    def rebuild_vector_store(self, category: str, chunks: List[DocumentChunk]) -> bool:
        """
        Rebuild a vector store from scratch.
        
        Args:
            category: Category name
            chunks: All chunks for the category
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Rebuilding vector store for category: {category}")
            
            # Remove existing vector store
            if category in self.vector_stores:
                del self.vector_stores[category]
            
            # Remove existing files
            self._remove_vector_store_files(category)
            
            # Create new vector store
            result = self.create_vector_store(category, chunks)
            
            # Clear cache for this category
            clear_cache_for_category(category)
            
            return result
            
        except Exception as e:
            log_error(logger, f"Error rebuilding vector store for category {category}", e)
            raise VectorStoreError(f"Failed to rebuild vector store: {str(e)}")
    
    def delete_vector_store(self, category: str) -> bool:
        """
        Delete a vector store completely.
        
        Args:
            category: Category name
        
        Returns:
            True if successful, False otherwise
        """
        try:
            logger.info(f"Deleting vector store for category: {category}")
            
            # Remove from memory
            if category in self.vector_stores:
                del self.vector_stores[category]
            
            # Remove files
            self._remove_vector_store_files(category)
            
            logger.info(f"Successfully deleted vector store for category: {category}")
            return True
            
        except Exception as e:
            log_error(logger, f"Error deleting vector store for category {category}", e)
            return False
    
    def get_vector_store_info(self, category: str) -> Dict[str, any]:
        """
        Get information about a vector store.
        
        Args:
            category: Category name
        
        Returns:
            Dict with vector store information
        """
        info = {
            "category": category,
            "exists": category in self.vector_stores,
            "vector_count": 0,
            "files_exist": False
        }
        
        if category in self.vector_stores:
            info["vector_count"] = self.vector_stores[category].index.ntotal
        
        # Check if files exist
        category_path = settings.get_faiss_path(category)
        index_file = os.path.join(category_path, "index.faiss")
        pkl_file = os.path.join(category_path, "index.pkl")
        info["files_exist"] = os.path.exists(index_file) and os.path.exists(pkl_file)
        
        return info
    
    def get_all_vector_stores_info(self) -> Dict[str, Dict]:
        """
        Get information about all vector stores.
        
        Returns:
            Dict mapping category names to their information
        """
        info = {}
        
        # Get loaded vector stores
        for category in self.vector_stores.keys():
            info[category] = self.get_vector_store_info(category)
        
        # Check for unloaded vector stores on disk
        if os.path.exists(settings.faiss_dir):
            for item in os.listdir(settings.faiss_dir):
                if item not in info and os.path.isdir(os.path.join(settings.faiss_dir, item)):
                    info[item] = self.get_vector_store_info(item)
        
        return info
    
    def _save_vector_store(self, category: str, vector_store: FAISS) -> None:
        """Save vector store to disk."""
        try:
            category_path = settings.get_faiss_path(category)
            ensure_directory_exists(category_path)
            vector_store.save_local(category_path)
            logger.debug(f"Saved FAISS index to: {category_path}")
        except Exception as e:
            log_error(logger, f"Error saving vector store for category {category}", e)
            raise VectorStoreError(f"Failed to save vector store: {str(e)}")
    
    def _remove_vector_store_files(self, category: str) -> None:
        """Remove vector store files from disk."""
        try:
            category_path = settings.get_faiss_path(category)
            
            # Remove FAISS files
            index_file = os.path.join(category_path, "index.faiss")
            pkl_file = os.path.join(category_path, "index.pkl")
            
            remove_file_safely(index_file)
            remove_file_safely(pkl_file)
            
            # Try to remove directory if empty
            try:
                if os.path.exists(category_path) and not os.listdir(category_path):
                    os.rmdir(category_path)
            except OSError:
                pass  # Directory not empty or permission error
                
        except Exception as e:
            log_error(logger, f"Error removing vector store files for category {category}", e)