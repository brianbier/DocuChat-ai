import json
from typing import List, Optional, AsyncGenerator, Dict, Any
from pydantic import BaseModel
from datetime import datetime
import asyncio

from ibm_watsonx_ai.foundation_models import Model
from ibm_watsonx_ai.metanames import GenTextParamsMetaNames as GenParams
from ibm_watsonx_ai import Credentials

from config import settings
from services.vector_store import VectorStore

class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: Optional[datetime] = None

class WatsonxChatService:
    def __init__(self):
        # Initialize watsonx credentials
        self.credentials = Credentials(
            url=settings.watsonx_url,
            api_key=settings.watsonx_api_key
        )
        
        # Initialize the model
        self.model = Model(
            model_id=settings.chat_model,
            credentials=self.credentials,
            project_id=settings.watsonx_project_id,
            params={
                GenParams.MAX_NEW_TOKENS: settings.max_tokens,
                GenParams.TEMPERATURE: settings.temperature,
                GenParams.TOP_P: settings.top_p,
                GenParams.TOP_K: settings.top_k,
                GenParams.DECODING_METHOD: "greedy",
                GenParams.REPETITION_PENALTY: 1.05,
                GenParams.STOP_SEQUENCES: ["Human:", "Assistant:", "\n\nHuman:", "\n\nAssistant:"]
            }
        )
        
        self.vector_store = VectorStore()

    async def stream_chat(
        self,
        messages: List[ChatMessage],
        document_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None
    ) -> AsyncGenerator[str, None]:
        """Stream chat responses using RAG with watsonx"""
        try:
            # Get the last user message for context retrieval
            last_message = messages[-1]
            
            # Retrieve relevant context
            relevant_chunks = await self.vector_store.similarity_search(
                query=last_message.content,
                document_ids=document_ids,
                tags=tags,
                top_k=5
            )
            
            # Build context from relevant chunks
            context = self._build_context(relevant_chunks)
            
            # Create the prompt for watsonx
            prompt = self._create_watsonx_prompt(messages, context, relevant_chunks)
            
            # Generate streaming response with watsonx
            try:
                # For streaming, we'll generate the full response and then stream it
                # watsonx doesn't support streaming in the same way as OpenAI
                response = self.model.generate_text(prompt)
                
                # Stream the response character by character for better UX
                if response:
                    words = response.split()
                    for i, word in enumerate(words):
                        await asyncio.sleep(0.05)  # Small delay for streaming effect
                        content = word + (" " if i < len(words) - 1 else "")
                        yield f"data: {json.dumps({'content': content})}\n\n"
                
                yield f"data: {json.dumps({'done': True})}\n\n"
                
            except Exception as model_error:
                error_msg = f"watsonx model error: {str(model_error)}"
                yield f"data: {json.dumps({'error': error_msg})}\n\n"
                    
        except Exception as e:
            error_msg = f"Error in watsonx chat streaming: {str(e)}"
            yield f"data: {json.dumps({'error': error_msg})}\n\n"

    async def chat(
        self,
        messages: List[ChatMessage],
        document_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None
    ) -> str:
        """Non-streaming chat response using RAG with watsonx"""
        try:
            # Get the last user message for context retrieval
            last_message = messages[-1]
            
            # Retrieve relevant context
            relevant_chunks = await self.vector_store.similarity_search(
                query=last_message.content,
                document_ids=document_ids,
                tags=tags,
                top_k=5
            )
            
            # Build context from relevant chunks
            context = self._build_context(relevant_chunks)
            
            # Create the prompt for watsonx
            prompt = self._create_watsonx_prompt(messages, context, relevant_chunks)
            
            # Get response from watsonx
            response = self.model.generate_text(prompt)
            
            return response or "I apologize, but I couldn't generate a response. Please try again."
                    
        except Exception as e:
            raise ValueError(f"watsonx chat failed: {str(e)}")

    def _build_context(self, relevant_chunks: List) -> str:
        """Build context string from relevant chunks"""
        if not relevant_chunks:
            return "No relevant context found in the uploaded documents."
        
        context_parts = []
        for chunk in relevant_chunks:
            document_name = chunk['metadata']['document_name']
            content = chunk['content']
            context_parts.append(f"[From: {document_name}]\n{content}")
        
        return "\n\n---\n\n".join(context_parts)

    def _create_watsonx_prompt(self, messages: List[ChatMessage], context: str, relevant_chunks: List) -> str:
        """Create a well-formatted prompt for watsonx models"""
        
        # Build conversation history
        conversation = []
        for msg in messages[:-1]:  # Exclude the last message
            if msg.role == "user":
                conversation.append(f"Human: {msg.content}")
            else:
                conversation.append(f"Assistant: {msg.content}")
        
        # Get the current user message
        current_message = messages[-1].content
        
        # Create system instructions
        system_instructions = """You are a helpful AI assistant that answers questions based on provided document context.

INSTRUCTIONS:
- Answer the user's question based on the provided context from their uploaded documents
- If the context doesn't contain relevant information, politely say so and ask for clarification
- Always cite which document you're referencing when possible
- Be concise but thorough in your responses
- If asked about multiple documents, compare and contrast them appropriately"""

        if not relevant_chunks:
            system_instructions += "\n- No relevant context was found, so inform the user they may need to upload relevant documents or rephrase their question"

        # Build the complete prompt
        prompt_parts = [
            system_instructions,
            "",
            "CONTEXT FROM DOCUMENTS:",
            context,
            "",
        ]
        
        # Add conversation history if it exists
        if conversation:
            prompt_parts.extend([
                "CONVERSATION HISTORY:",
                *conversation,
                "",
            ])
        
        # Add current user message and assistant prompt
        prompt_parts.extend([
            f"Human: {current_message}",
            "Assistant:"
        ])
        
        return "\n".join(prompt_parts)

    def get_available_models(self) -> List[str]:
        """Get list of available watsonx models"""
        # Common watsonx foundation models
        return [
            "meta-llama/llama-2-70b-chat",
            "meta-llama/llama-2-13b-chat",
            "meta-llama/llama-2-7b-chat",
            "ibm/granite-13b-chat-v2",
            "ibm/granite-13b-instruct-v2",
            "google/flan-t5-xxl",
            "google/flan-ul2",
            "bigscience/mt0-xxl"
        ]

    async def health_check(self) -> Dict[str, Any]:
        """Check if watsonx service is accessible"""
        try:
            # Try a simple generation to test connectivity
            test_response = self.model.generate_text("Hello")
            return {
                "status": "healthy",
                "model": settings.chat_model,
                "watsonx_url": settings.watsonx_url,
                "test_response_length": len(test_response) if test_response else 0
            }
        except Exception as e:
            return {
                "status": "unhealthy",
                "error": str(e),
                "model": settings.chat_model,
                "watsonx_url": settings.watsonx_url
            }