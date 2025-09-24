"""
Document processing service for loading and chunking documents.
"""

import os
from typing import List
import pandas as pd
from docx import Document as DocxDocument
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document as LangChainDocument

from ..config.settings import settings
from ..models.entities import Document, DocumentChunk
from ..utils.exceptions import DocumentProcessingError
from ..utils.logging_utils import get_logger, log_error
from ..utils.file_utils import get_file_extension
from ..utils.validation import validate_filename

logger = get_logger(__name__)


class DocumentProcessor:
    """Enhanced service for processing and chunking documents with optimal strategies."""
    
    def __init__(self):
        """Initialize document processor with multiple text splitters."""
        # Primary splitter - optimized recursive character splitter
        self.recursive_splitter = RecursiveCharacterTextSplitter(
            chunk_size=settings.chunk_size,
            chunk_overlap=settings.chunk_overlap,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
            keep_separator=True,
        )
        
        # Smaller chunk splitter for better granularity
        self.fine_splitter = RecursiveCharacterTextSplitter(
            chunk_size=600,  # Smaller chunks for better semantic coherence
            chunk_overlap=150,  # Higher overlap for context preservation
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
            keep_separator=True,
        )
        
        # Large chunk splitter for comprehensive context
        self.large_splitter = RecursiveCharacterTextSplitter(
            chunk_size=1500,  # Larger chunks for comprehensive information
            chunk_overlap=300,
            length_function=len,
            separators=["\n\n", "\n", ". ", " ", ""],
            keep_separator=True,
        )
        
        logger.info("Enhanced document processor initialized with multiple splitters")
    
    def load_document_content(self, file_path: str, file_type: str) -> List[LangChainDocument]:
        """
        Load document content based on file type.
        
        Args:
            file_path: Path to the document file
            file_type: Type of the document (pdf, docx, csv, xlsx)
        
        Returns:
            List of LangChain documents with content and metadata
        
        Raises:
            DocumentProcessingError: If document loading fails
        """
        if not os.path.exists(file_path):
            raise DocumentProcessingError(f"File not found: {file_path}")
        
        if not validate_filename(os.path.basename(file_path)):
            raise DocumentProcessingError(f"Invalid filename: {file_path}")
        
        try:
            logger.info(f"Loading document: {file_path} (type: {file_type})")
            
            if file_type == 'pdf':
                return self._load_pdf(file_path)
            elif file_type == 'docx':
                return self._load_docx(file_path)
            elif file_type == 'csv':
                return self._load_csv(file_path)
            elif file_type == 'xlsx':
                return self._load_xlsx(file_path)
            else:
                raise DocumentProcessingError(f"Unsupported file type: {file_type}")
                
        except Exception as e:
            log_error(logger, f"Error loading document {file_path}", e)
            raise DocumentProcessingError(f"Failed to load document: {str(e)}")
    
    def _load_pdf(self, file_path: str) -> List[LangChainDocument]:
        """Load PDF document."""
        try:
            loader = PyPDFLoader(file_path)
            documents = loader.load()
            logger.info(f"Loaded {len(documents)} pages from PDF")
            return documents
        except Exception as e:
            raise DocumentProcessingError(f"Failed to load PDF: {str(e)}")
    
    def _load_docx(self, file_path: str) -> List[LangChainDocument]:
        """Load DOCX document."""
        try:
            doc = DocxDocument(file_path)
            content = []
            for i, paragraph in enumerate(doc.paragraphs):
                if paragraph.text.strip():
                    content.append(LangChainDocument(
                        page_content=paragraph.text,
                        metadata={"source": file_path, "paragraph": i}
                    ))
            logger.info(f"Loaded {len(content)} paragraphs from DOCX")
            return content
        except Exception as e:
            raise DocumentProcessingError(f"Failed to load DOCX: {str(e)}")
    
    def _load_csv(self, file_path: str) -> List[LangChainDocument]:
        """Load CSV document."""
        try:
            df = pd.read_csv(file_path)
            content = []
            for index, row in df.iterrows():
                row_text = " | ".join([f"{col}: {val}" for col, val in row.items() if pd.notna(val)])
                if row_text.strip():
                    content.append(LangChainDocument(
                        page_content=row_text,
                        metadata={"source": file_path, "row": index}
                    ))
            logger.info(f"Loaded {len(content)} rows from CSV")
            return content
        except Exception as e:
            raise DocumentProcessingError(f"Failed to load CSV: {str(e)}")
    
    def _load_xlsx(self, file_path: str) -> List[LangChainDocument]:
        """Load XLSX document."""
        try:
            df = pd.read_excel(file_path)
            content = []
            for index, row in df.iterrows():
                row_text = " | ".join([f"{col}: {val}" for col, val in row.items() if pd.notna(val)])
                if row_text.strip():
                    content.append(LangChainDocument(
                        page_content=row_text,
                        metadata={"source": file_path, "row": index}
                    ))
            logger.info(f"Loaded {len(content)} rows from XLSX")
            return content
        except Exception as e:
            raise DocumentProcessingError(f"Failed to load XLSX: {str(e)}")
    
    def process_transcript(self, transcript_text: str, filename: str, video_file_path: str = None) -> List[LangChainDocument]:
        """
        Process video transcript text.
        
        Args:
            transcript_text: The transcript content
            filename: Original filename
            video_file_path: Path to the video file
        
        Returns:
            List of LangChain documents
        
        Raises:
            DocumentProcessingError: If processing fails
        """
        try:
            if not transcript_text or len(transcript_text.strip()) < 10:
                raise DocumentProcessingError("Transcript too short or empty")
            
            # Create document from transcript
            doc = LangChainDocument(
                page_content=transcript_text,
                metadata={
                    "source": filename,
                    "file_type": "video_transcript",
                    "video_file_path": video_file_path
                }
            )
            
            logger.info(f"Processed transcript: {filename} ({len(transcript_text)} characters)")
            return [doc]
            
        except Exception as e:
            log_error(logger, f"Error processing transcript {filename}", e)
            raise DocumentProcessingError(f"Failed to process transcript: {str(e)}")
    
    def _select_optimal_splitter(self, documents: List[LangChainDocument], file_type: str) -> RecursiveCharacterTextSplitter:
        """
        Select the optimal text splitter based on document characteristics.
        
        Args:
            documents: List of documents to analyze
            file_type: Type of the document
            
        Returns:
            Optimal text splitter for the document
        """
        # Calculate average document length
        total_length = sum(len(doc.page_content) for doc in documents)
        avg_length = total_length / len(documents) if documents else 0
        
        # PDF documents often need larger chunks for context
        if file_type == 'pdf':
            if avg_length > 2000:
                return self.large_splitter
            elif avg_length < 800:
                return self.fine_splitter
            else:
                return self.recursive_splitter
        
        # For structured documents like CSV/XLSX, use fine-grained splitting
        elif file_type in ['csv', 'xlsx']:
            return self.fine_splitter
        
        # For Word documents, use context-preserving approach
        elif file_type == 'docx':
            return self.recursive_splitter if avg_length > 1000 else self.fine_splitter
        
        # Default to recursive splitter
        return self.recursive_splitter

    def _preprocess_content(self, content: str, file_type: str) -> str:
        """
        Preprocess document content for better chunking.
        
        Args:
            content: Raw document content
            file_type: Type of the document
            
        Returns:
            Preprocessed content
        """
        # Remove excessive whitespace
        content = ' '.join(content.split())
        
        # Normalize line breaks for better splitting
        content = content.replace('\r\n', '\n').replace('\r', '\n')
        
        # For structured documents, preserve table-like formatting
        if file_type in ['csv', 'xlsx']:
            return content
        
        # For text documents, ensure proper sentence boundaries
        content = content.replace('.', '. ').replace('. .', '.')  # Ensure space after periods
        content = content.replace('  ', ' ')  # Remove double spaces
        
        return content.strip()

    def chunk_documents(self, documents: List[LangChainDocument], doc_id: str, 
                       filename: str, category: str, file_type: str = None) -> List[DocumentChunk]:
        """
        Enhanced document chunking with intelligent splitter selection.
        
        Args:
            documents: List of LangChain documents to chunk
            doc_id: Document ID
            filename: Original filename
            category: Document category
            file_type: Type of the document for optimal processing
        
        Returns:
            List of document chunks
        
        Raises:
            DocumentProcessingError: If chunking fails
        """
        try:
            # Filter out empty documents and preprocess
            valid_docs = []
            for doc in documents:
                if doc.page_content.strip():
                    preprocessed_content = self._preprocess_content(doc.page_content, file_type or 'text')
                    if len(preprocessed_content) > 10:  # Minimum content length
                        doc.page_content = preprocessed_content
                        valid_docs.append(doc)
            
            if not valid_docs:
                raise DocumentProcessingError("No valid content to chunk")
            
            # Select optimal splitter
            optimal_splitter = self._select_optimal_splitter(valid_docs, file_type or 'text')
            logger.info(f"Selected splitter with chunk_size={optimal_splitter._chunk_size} for file type: {file_type}")
            
            # Split documents into chunks
            all_chunks = []
            for doc in valid_docs:
                chunks = optimal_splitter.split_documents([doc])
                # Filter chunks that are too small or contain only whitespace
                valid_chunks = [chunk for chunk in chunks if len(chunk.page_content.strip()) > 20]
                all_chunks.extend(valid_chunks)
            
            logger.info(f"Created {len(all_chunks)} quality chunks from {len(valid_docs)} documents")
            
            # Convert to DocumentChunk objects with enhanced metadata
            document_chunks = []
            for i, chunk in enumerate(all_chunks):
                # Enhance chunk metadata
                enhanced_metadata = chunk.metadata.copy()
                enhanced_metadata.update({
                    'chunk_size': len(chunk.page_content),
                    'splitter_type': optimal_splitter.__class__.__name__,
                    'processing_method': 'enhanced'
                })
                
                doc_chunk = DocumentChunk(
                    doc_id=doc_id,
                    filename=filename,
                    category=category,
                    chunk_id=i,
                    content=chunk.page_content,
                    metadata=enhanced_metadata
                )
                document_chunks.append(doc_chunk)
            
            return document_chunks
            
        except Exception as e:
            log_error(logger, f"Error chunking documents for {filename}", e)
            raise DocumentProcessingError(f"Failed to chunk documents: {str(e)}")
    
    def process_document_file(self, file_path: str, filename: str, category: str, 
                             doc_id: str = None):
        """
        Complete document processing pipeline.
        
        Args:
            file_path: Path to document file
            filename: Original filename
            category: Document category
            doc_id: Optional document ID (generated if not provided)
        
        Returns:
            Tuple of (Document metadata, list of chunks)
        
        Raises:
            DocumentProcessingError: If processing fails
        """
        try:
            # Get file type
            file_type = get_file_extension(filename)
            
            # Load document content
            documents = self.load_document_content(file_path, file_type)
            
            # Create document metadata
            document = Document.create_new(
                filename=filename,
                category=category,
                file_type=file_type,
                file_path=file_path
            )
            
            if doc_id:
                document.id = doc_id
            
            # Chunk documents with enhanced processing
            chunks = self.chunk_documents(documents, document.id, filename, category, file_type)
            document.chunk_count = len(chunks)
            
            logger.info(f"Successfully processed document {filename} with {len(chunks)} chunks using enhanced chunking")
            return document, chunks
            
        except Exception as e:
            log_error(logger, f"Error in document processing pipeline for {filename}", e)
            raise DocumentProcessingError(f"Document processing failed: {str(e)}")
    
    def process_transcript_file(self, transcript_text: str, filename: str, category: str,
                               video_file_path: str = None, doc_id: str = None):
        """
        Complete transcript processing pipeline.
        
        Args:
            transcript_text: The transcript content
            filename: Original filename
            category: Document category
            video_file_path: Path to video file
            doc_id: Optional document ID (generated if not provided)
        
        Returns:
            Tuple of (Document metadata, list of chunks)
        
        Raises:
            DocumentProcessingError: If processing fails
        """
        try:
            # Process transcript
            documents = self.process_transcript(transcript_text, filename, video_file_path)
            
            # Create document metadata
            document = Document.create_new(
                filename=filename,
                category=category,
                file_type="video_transcript",
                video_file_path=video_file_path,
                transcript_text=transcript_text,
                transcript_length=len(transcript_text)
            )
            
            if doc_id:
                document.id = doc_id
            
            # Chunk documents with enhanced processing
            chunks = self.chunk_documents(documents, document.id, filename, category, "video_transcript")
            document.chunk_count = len(chunks)
            
            logger.info(f"Successfully processed transcript {filename} with {len(chunks)} chunks using enhanced chunking")
            return document, chunks
            
        except Exception as e:
            log_error(logger, f"Error in transcript processing pipeline for {filename}", e)
            raise DocumentProcessingError(f"Transcript processing failed: {str(e)}")
