"""
Configuration settings for the RAG system.
"""

import os
from dataclasses import dataclass
from typing import Set
from dotenv import load_dotenv

# Load environment variables
load_dotenv()


@dataclass
class Settings:
    """Application settings and configuration."""
    
    # OpenAI Configuration
    openai_api_key: str = os.getenv('OPENAI_API_KEY', '')
    embedding_model: str = "text-embedding-3-large"
    chat_model: str = "gpt-4"
    
    # File Configuration
    data_dir: str = "data"
    upload_folder: str = "uploads"
    logs_folder: str = "logs"
    sessions_folder: str = "sessions"
    faiss_dir: str = "data/faiss_indexes"
    
    # File Processing
    max_file_size: int = 50 * 1024 * 1024  # 50MB
    allowed_extensions: Set[str] = None
    
    # Text Processing
    chunk_size: int = 1000
    chunk_overlap: int = 200
    similarity_search_k: int = 5
    mmr_diversity_score: float = 0.3
    max_marginal_relevance_k: int = 8
    
    # Enhanced Processing Settings
    enable_mmr: bool = True
    enable_reranking: bool = False
    min_chunk_size: int = 20
    
    # OpenAI Settings
    temperature: float = 0.5
    max_tokens: int = 1000
    
    # Streaming Configuration
    enable_streaming: bool = True
    streaming_timeout: int = 30  # seconds
    streaming_chunk_size: int = 1  # number of tokens per chunk
    streaming_fallback_enabled: bool = True
    
    # System Settings
    debug_mode: bool = False
    log_level: str = "INFO"
    
    def __post_init__(self):
        """Initialize default values and validate settings."""
        if self.allowed_extensions is None:
            self.allowed_extensions = {'pdf', 'docx', 'xlsx', 'csv', 'mp4', 'avi', 'mov', 'wmv', 'mkv'}
        
        # Ensure directories exist
        for directory in [self.data_dir, self.upload_folder, self.logs_folder, 
                         self.sessions_folder, self.faiss_dir]:
            os.makedirs(directory, exist_ok=True)
        
        # Validate OpenAI API key
        if not self.openai_api_key:
            raise ValueError("OpenAI API key not found. Please set OPENAI_API_KEY environment variable.")
    
    @property
    def categories_file(self) -> str:
        """Path to categories JSON file."""
        return os.path.join(self.data_dir, "categories.json")
    
    @property
    def documents_file(self) -> str:
        """Path to documents JSON file."""
        return os.path.join(self.data_dir, "documents.json")
    
    def get_faiss_path(self, category: str) -> str:
        """Get FAISS index path for a category."""
        return os.path.join(self.faiss_dir, category)


# Global settings instance
settings = Settings()