"""
Caching utilities for improved RAG performance.
"""

import hashlib
import json
import time
from typing import Any, Optional, Dict, List
from functools import wraps
import pickle
import os

from .logging_utils import get_logger

logger = get_logger(__name__)


class SimpleCache:
    """Simple in-memory cache with TTL support."""
    
    def __init__(self, max_size: int = 1000, default_ttl: int = 3600):
        """
        Initialize cache.
        
        Args:
            max_size: Maximum number of items in cache
            default_ttl: Default time-to-live in seconds
        """
        self.cache: Dict[str, Dict[str, Any]] = {}
        self.max_size = max_size
        self.default_ttl = default_ttl
        self.access_times: Dict[str, float] = {}
    
    def _generate_key(self, *args, **kwargs) -> str:
        """Generate cache key from arguments."""
        key_data = {
            'args': args,
            'kwargs': sorted(kwargs.items())
        }
        key_string = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.md5(key_string.encode()).hexdigest()
    
    def get(self, key: str) -> Optional[Any]:
        """Get item from cache."""
        if key not in self.cache:
            return None
        
        item = self.cache[key]
        current_time = time.time()
        
        # Check if expired
        if current_time > item['expires_at']:
            del self.cache[key]
            if key in self.access_times:
                del self.access_times[key]
            return None
        
        # Update access time
        self.access_times[key] = current_time
        return item['value']
    
    def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Set item in cache."""
        if ttl is None:
            ttl = self.default_ttl
        
        current_time = time.time()
        
        # Remove oldest items if cache is full
        if len(self.cache) >= self.max_size and key not in self.cache:
            self._evict_oldest()
        
        self.cache[key] = {
            'value': value,
            'expires_at': current_time + ttl,
            'created_at': current_time
        }
        self.access_times[key] = current_time
    
    def _evict_oldest(self) -> None:
        """Remove the least recently used item."""
        if not self.access_times:
            return
        
        oldest_key = min(self.access_times.keys(), key=lambda k: self.access_times[k])
        del self.cache[oldest_key]
        del self.access_times[oldest_key]
    
    def clear(self) -> None:
        """Clear all cache."""
        self.cache.clear()
        self.access_times.clear()
    
    def size(self) -> int:
        """Get current cache size."""
        return len(self.cache)


class QueryCache:
    """Specialized cache for query results."""
    
    def __init__(self, max_size: int = 500, ttl: int = 1800):  # 30 minutes default
        """Initialize query cache."""
        self.cache = SimpleCache(max_size, ttl)
    
    def get_query_result(self, query: str, category: str, k: int = 5) -> Optional[List]:
        """Get cached query result."""
        key = self.cache._generate_key(query.lower().strip(), category, k)
        result = self.cache.get(key)
        if result:
            logger.debug(f"Cache hit for query: {query[:50]}...")
        return result
    
    def set_query_result(self, query: str, category: str, result: List, k: int = 5) -> None:
        """Cache query result."""
        key = self.cache._generate_key(query.lower().strip(), category, k)
        self.cache.set(key, result)
        logger.debug(f"Cached query result: {query[:50]}...")
    
    def clear_category(self, category: str) -> None:
        """Clear all cached results for a category."""
        keys_to_remove = []
        for key in self.cache.cache.keys():
            # This is a simple approach - in production, you might want a more sophisticated method
            try:
                # Try to reconstruct the key to check category
                # This is approximate and could be improved
                if category in str(key):
                    keys_to_remove.append(key)
            except Exception:
                pass
        
        for key in keys_to_remove:
            if key in self.cache.cache:
                del self.cache.cache[key]
            if key in self.cache.access_times:
                del self.cache.access_times[key]


class EmbeddingCache:
    """Cache for text embeddings to avoid recomputation."""
    
    def __init__(self, cache_dir: str = "data/embedding_cache", max_size: int = 10000):
        """Initialize embedding cache."""
        self.cache_dir = cache_dir
        self.max_size = max_size
        os.makedirs(cache_dir, exist_ok=True)
        
        # In-memory cache for frequently used embeddings
        self.memory_cache = SimpleCache(max_size=1000, default_ttl=7200)  # 2 hours
    
    def _get_text_hash(self, text: str) -> str:
        """Generate hash for text."""
        return hashlib.sha256(text.encode()).hexdigest()
    
    def get_embedding(self, text: str) -> Optional[List[float]]:
        """Get cached embedding for text."""
        # Try memory cache first
        text_hash = self._get_text_hash(text)
        embedding = self.memory_cache.get(text_hash)
        if embedding:
            return embedding
        
        # Try disk cache
        cache_file = os.path.join(self.cache_dir, f"{text_hash}.pkl")
        if os.path.exists(cache_file):
            try:
                with open(cache_file, 'rb') as f:
                    embedding = pickle.load(f)
                
                # Add to memory cache
                self.memory_cache.set(text_hash, embedding)
                return embedding
            except Exception as e:
                logger.warning(f"Failed to load cached embedding: {e}")
                # Remove corrupted cache file
                try:
                    os.remove(cache_file)
                except Exception:
                    pass
        
        return None
    
    def set_embedding(self, text: str, embedding: List[float]) -> None:
        """Cache embedding for text."""
        text_hash = self._get_text_hash(text)
        
        # Add to memory cache
        self.memory_cache.set(text_hash, embedding)
        
        # Save to disk cache
        cache_file = os.path.join(self.cache_dir, f"{text_hash}.pkl")
        try:
            with open(cache_file, 'wb') as f:
                pickle.dump(embedding, f)
        except Exception as e:
            logger.warning(f"Failed to save embedding to cache: {e}")


# Global cache instances
query_cache = QueryCache()
embedding_cache = EmbeddingCache()


def cached_query(ttl: int = 1800):
    """Decorator for caching query results."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Extract query parameters for cache key
            query = kwargs.get('query') or (args[1] if len(args) > 1 else None)
            category = kwargs.get('category') or (args[2] if len(args) > 2 else None)
            k = kwargs.get('k', 5)
            
            if not query or not category:
                return func(*args, **kwargs)
            
            # Try to get from cache
            cached_result = query_cache.get_query_result(query, category, k)
            if cached_result is not None:
                return cached_result
            
            # Execute function and cache result
            result = func(*args, **kwargs)
            query_cache.set_query_result(query, category, result, k)
            
            return result
        return wrapper
    return decorator


def clear_cache_for_category(category: str) -> None:
    """Clear all cached data for a category."""
    query_cache.clear_category(category)
    logger.info(f"Cleared cache for category: {category}")


def get_cache_stats() -> Dict[str, Any]:
    """Get cache statistics."""
    return {
        'query_cache_size': query_cache.cache.size(),
        'memory_cache_size': embedding_cache.memory_cache.size(),
        'query_cache_max_size': query_cache.cache.max_size,
        'embedding_cache_dir': embedding_cache.cache_dir
    }