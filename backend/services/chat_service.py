import json
import asyncio
from typing import List, Optional, AsyncGenerator
from openai import OpenAI
from pydantic import BaseModel
from datetime import datetime
from config import settings
from services.vector_store import VectorStore

class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: Optional[datetime] = None

class ChatService:
    def __init__(self):
        self.openai_client = OpenAI(api_key=settings.openai_api_key)
        self.vector_store = VectorStore()

    async def stream_chat(
        self,
        messages: List[ChatMessage],
        document_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None
    ) -> AsyncGenerator[str, None]:
        """Stream chat responses using RAG"""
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
            
            # Create system message with context
            system_message = self._create_system_message(context, relevant_chunks)
            
            # Convert messages to OpenAI format
            openai_messages = [
                {"role": "system", "content": system_message}
            ] + [
                {"role": msg.role, "content": msg.content} 
                for msg in messages
            ]
            
            # Stream the response
            stream = self.openai_client.chat.completions.create(
                model=settings.chat_model,
                messages=openai_messages,
                max_tokens=settings.max_tokens,
                temperature=0.7,
                stream=True
            )
            
            for chunk in stream:
                if chunk.choices[0].delta.content is not None:
                    content = chunk.choices[0].delta.content
                    yield f"data: {json.dumps({'content': content})}\n\n"
                    
            yield f"data: {json.dumps({'done': True})}\n\n"
                    
        except Exception as e:
            error_msg = f"Error in chat streaming: {str(e)}"
            yield f"data: {json.dumps({'error': error_msg})}\n\n"

    async def chat(
        self,
        messages: List[ChatMessage],
        document_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None
    ) -> str:
        """Non-streaming chat response using RAG"""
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
            
            # Create system message with context
            system_message = self._create_system_message(context, relevant_chunks)
            
            # Convert messages to OpenAI format
            openai_messages = [
                {"role": "system", "content": system_message}
            ] + [
                {"role": msg.role, "content": msg.content} 
                for msg in messages
            ]
            
            # Get response
            response = self.openai_client.chat.completions.create(
                model=settings.chat_model,
                messages=openai_messages,
                max_tokens=settings.max_tokens,
                temperature=0.7
            )
            
            return response.choices[0].message.content
                    
        except Exception as e:
            raise ValueError(f"Chat failed: {str(e)}")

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

    def _create_system_message(self, context: str, relevant_chunks: List) -> str:
        """Create system message with context and instructions"""
        base_instructions = """You are a helpful AI assistant that answers questions based on the provided document context.

CONTEXT FROM DOCUMENTS:
{context}

INSTRUCTIONS:
- Answer the user's question based on the provided context from their uploaded documents
- If the context doesn't contain relevant information, politely say so and ask for clarification
- Always cite which document you're referencing when possible
- Be concise but thorough in your responses
- If asked about multiple documents, compare and contrast them appropriately"""

        if not relevant_chunks:
            base_instructions += "\n- No relevant context was found, so inform the user they may need to upload relevant documents or rephrase their question"

        return base_instructions.format(context=context)