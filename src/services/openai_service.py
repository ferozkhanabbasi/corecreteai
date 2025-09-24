"""
OpenAI service for handling embeddings and chat completions using LangChain.
"""

from typing import List, Dict, Iterator
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.callbacks import BaseCallbackHandler

from ..config.settings import settings
from ..utils.exceptions import OpenAIServiceError
from ..utils.logging_utils import get_logger, log_error

logger = get_logger(__name__)


class StreamingCallbackHandler(BaseCallbackHandler):
    """Callback handler for streaming responses."""
    
    def __init__(self):
        self.tokens = []
    
    def on_llm_new_token(self, token: str, **kwargs) -> None:
        """Handle new token from LLM."""
        self.tokens.append(token)


class OpenAIService:
    """Service for handling OpenAI API interactions using LangChain."""
    
    def __init__(self, api_key: str | None = None):
        """
        Initialize OpenAI service.
        
        Args:
            api_key: OpenAI API key, defaults to settings value
        """
        self.api_key = api_key or settings.openai_api_key
        if not self.api_key:
            raise OpenAIServiceError("OpenAI API key not found")
        
        try:
            # Initialize LangChain ChatOpenAI client
            self.chat_client = ChatOpenAI(
                model=settings.chat_model,
                temperature=settings.temperature,
                max_tokens=settings.max_tokens,
                api_key=self.api_key,
                streaming=True
            )
            
            # Initialize embeddings
            self.embeddings = OpenAIEmbeddings(
                model=settings.embedding_model,
                api_key=self.api_key
            )
            logger.info("OpenAI service initialized successfully with LangChain")
        except Exception as e:
            log_error(logger, "Failed to initialize OpenAI service", e)
            raise OpenAIServiceError(f"Failed to initialize OpenAI service: {str(e)}")
    
    def get_embeddings(self) -> OpenAIEmbeddings:
        """Get the embeddings instance for use with LangChain."""
        return self.embeddings
    
    def _convert_to_langchain_messages(self, messages: List[Dict[str, str]]):
        """Convert message dict format to LangChain message objects."""
        langchain_messages = []
        
        for msg in messages:
            role = msg.get('role', 'user')
            content = msg.get('content', '')
            
            if role == 'system':
                langchain_messages.append(SystemMessage(content=content))
            elif role == 'user':
                langchain_messages.append(HumanMessage(content=content))
            else:
                # Default to HumanMessage for other roles
                langchain_messages.append(HumanMessage(content=content))
        
        return langchain_messages
    
    def generate_chat_completion(
        self,
        messages: List[Dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None
    ) -> str:
        """
        Generate chat completion using LangChain.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model to use, defaults to settings value
            temperature: Temperature for generation, defaults to settings value
            max_tokens: Max tokens for response, defaults to settings value
        
        Returns:
            Generated response text
        
        Raises:
            OpenAIServiceError: If API call fails
        """
        try:
            # Convert messages to LangChain format
            langchain_messages = self._convert_to_langchain_messages(messages)
            
            # Create chat client with custom parameters if provided
            chat_client = self.chat_client
            if model or temperature is not None or max_tokens:
                chat_client = ChatOpenAI(
                    model=model or settings.chat_model,
                    temperature=temperature if temperature is not None else settings.temperature,
                    max_tokens=max_tokens or settings.max_tokens,
                    api_key=self.api_key
                )
            
            # Generate response
            response = chat_client.invoke(langchain_messages)
            answer = response.content or ""
            
            logger.info(f"Generated chat completion with {len(answer)} characters")
            return answer
            
        except Exception as e:
            log_error(logger, "Failed to generate chat completion", e)
            raise OpenAIServiceError(f"Failed to generate chat completion: {str(e)}")
    
    def create_rag_prompt(self, context: str, query: str) -> List[Dict[str, str]]:
        """
        Create an enhanced RAG prompt for question answering.
        
        Args:
            context: Retrieved context from documents
            query: User query
        
        Returns:
            List of messages for chat completion
        """
        system_message = (
            "You are an expert assistant that provides accurate, helpful answers based on the provided context. "
            "INSTRUCTIONS:\n"
            "1. Answer based ONLY on the provided context\n"
            "2. If the context doesn't contain enough information, clearly state this\n"
            "3. Use specific details and quotes from the context when possible\n"
            "4. Structure your response clearly with relevant sections\n"
            "5. If referencing specific documents, mention the source\n"
            "6. Be concise but comprehensive in your explanations"
        )
        
        # Optimize context length to fit within model limits
        max_context_length = settings.max_tokens * 2  # Rough estimate leaving room for response
        if len(context) > max_context_length:
            context = context[:max_context_length] + "\n... [Content truncated for length]"
            logger.info(f"Context truncated to {max_context_length} characters")
        
        user_prompt = f"""Context Information:
{context}

Question: {query}

Please provide a detailed answer based on the context above:"""
        
        return [
            {"role": "system", "content": system_message},
            {"role": "user", "content": user_prompt}
        ]
    
    def answer_query_with_context(self, context: str, query: str) -> str:
        """
        Answer a query using provided context.
        
        Args:
            context: Retrieved context from documents
            query: User query
        
        Returns:
            Generated answer
        
        Raises:
            OpenAIServiceError: If generation fails
        """
        try:
            messages = self.create_rag_prompt(context, query)
            return self.generate_chat_completion(messages)
        except Exception as e:
            log_error(logger, f"Failed to answer query: {query}", e)
            raise OpenAIServiceError(f"Failed to answer query: {str(e)}")
    
    def generate_chat_completion_stream(
        self,
        messages: List[Dict[str, str]],
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None
    ) -> Iterator[str]:
        """
        Generate streaming chat completion using LangChain.
        
        Args:
            messages: List of message dicts with 'role' and 'content'
            model: Model to use, defaults to settings value
            temperature: Temperature for generation, defaults to settings value
            max_tokens: Max tokens for response, defaults to settings value
        
        Yields:
            Generated response tokens as they arrive
        
        Raises:
            OpenAIServiceError: If API call fails
        """
        try:
            # Convert messages to LangChain format
            langchain_messages = self._convert_to_langchain_messages(messages)
            
            # Create streaming chat client with custom parameters if provided
            chat_client = ChatOpenAI(
                model=model or settings.chat_model,
                temperature=temperature if temperature is not None else settings.temperature,
                max_tokens=max_tokens or settings.max_tokens,
                api_key=self.api_key,
                streaming=True
            )
            
            # Stream the response
            for chunk in chat_client.stream(langchain_messages):
                if chunk.content:
                    yield chunk.content
                    
        except Exception as e:
            log_error(logger, "Failed to generate streaming chat completion", e)
            raise OpenAIServiceError(f"Failed to generate streaming chat completion: {str(e)}")
    
    def answer_query_with_context_stream(self, context: str, query: str) -> Iterator[str]:
        """
        Answer a query using provided context with streaming response.
        
        Args:
            context: Retrieved context from documents
            query: User query
        
        Yields:
            Generated answer tokens as they arrive
        
        Raises:
            OpenAIServiceError: If generation fails
        """
        try:
            messages = self.create_rag_prompt(context, query)
            yield from self.generate_chat_completion_stream(messages)
        except Exception as e:
            log_error(logger, f"Failed to answer query with streaming: {query}", e)
            raise OpenAIServiceError(f"Failed to answer query with streaming: {str(e)}")

    def test_connection(self) -> bool:
        """
        Test OpenAI API connection using LangChain.
        
        Returns:
            True if connection successful, False otherwise
        """
        try:
            # Test with a simple completion using LangChain
            test_messages = [HumanMessage(content="Hello")]
            test_client = ChatOpenAI(
                model=settings.chat_model,
                api_key=self.api_key,
                max_tokens=5,
                temperature=0
            )
            test_client.invoke(test_messages)
            logger.info("OpenAI connection test successful")
            return True
        except Exception as e:
            log_error(logger, "OpenAI connection test failed", e)
            return False
