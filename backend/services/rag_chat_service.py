import json
import asyncio
from typing import List, Optional, AsyncGenerator, Dict, Any
import requests
from openai import OpenAI
from pydantic import BaseModel
from datetime import datetime
from config import settings
from services.vector_store import VectorStore
from services.chat_storage import ChatStorage

class RagChatService:
    """RAG Chat Service with MongoDB integration"""
    
    def __init__(self, chat_storage: ChatStorage, vector_store: VectorStore):
        self.chat_storage = chat_storage
        self.vector_store = vector_store
        self.watsonx_url = settings.watsonx_url
        self.watsonx_api_key = settings.watsonx_api_key
        self.watsonx_project_id = settings.watsonx_project_id
        # OpenAI fallback client
        self.openai_client = OpenAI(api_key=settings.openai_api_key) if settings.openai_api_key else None
    
    def _get_watsonx_token(self) -> str:
        """Get access token for Watson X"""
        url = f"{self.watsonx_url.replace('/ml/', '/identity/')}/identity/token" if '/ml/' in self.watsonx_url else "https://iam.cloud.ibm.com/identity/token"
        headers = {
            "Content-Type": "application/x-www-form-urlencoded"
        }
        data = {
            "grant_type": "urn:ibm:params:oauth:grant-type:apikey",
            "apikey": self.watsonx_api_key
        }
        
        response = requests.post(url, headers=headers, data=data)
        if response.status_code == 200:
            return response.json()["access_token"]
        else:
            raise Exception(f"Failed to get Watson X token: {response.text}")
    
    def _call_watsonx(self, messages: List[Dict[str, str]]) -> str:
        """Call Watson X API for chat completion"""
        token = self._get_watsonx_token()
        
        # Convert messages to prompt format expected by Watson X
        prompt = self._messages_to_prompt(messages)
        
        url = f"{self.watsonx_url}/ml/v1/text/generation?version=2023-05-29"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json"
        }
        
        payload = {
            "input": prompt,
            "parameters": {
                "decoding_method": "greedy",
                "max_new_tokens": settings.max_tokens,
                "temperature": settings.temperature,
                "top_p": settings.top_p,
                "top_k": settings.top_k,
                "stop_sequences": ["Human:", "\n\nHuman:"]
            },
            "model_id": settings.chat_model,
            "project_id": self.watsonx_project_id
        }
        
        response = requests.post(url, headers=headers, json=payload)
        if response.status_code == 200:
            result = response.json()
            return result["results"][0]["generated_text"].strip()
        else:
            raise Exception(f"Watson X API error: {response.status_code} - {response.text}")
    
    def _messages_to_prompt(self, messages: List[Dict[str, str]]) -> str:
        """Convert OpenAI-style messages to Watson X prompt format"""
        prompt_parts = []
        
        for message in messages:
            role = message["role"]
            content = message["content"]
            
            if role == "system":
                prompt_parts.append(f"System: {content}")
            elif role == "user":
                prompt_parts.append(f"Human: {content}")
            elif role == "assistant":
                prompt_parts.append(f"Assistant: {content}")
        
        prompt_parts.append("Assistant:")
        return "\n\n".join(prompt_parts)
    
    async def process_message(
        self, 
        session_id: str, 
        user_message: str, 
        document_id: Optional[str] = None
    ) -> str:
        """Process a user message and return AI response using RAG"""
        try:
            # Get chat history for context
            chat_history = await self.chat_storage.get_chat_history(session_id, limit=10)
            
            # If document_id not provided, get it from session
            if not document_id:
                session = await self.chat_storage.get_chat_session(session_id)
                if session:
                    document_id = session.get("document_id")
            
            # Retrieve relevant context from vector store
            print(f"🔍 [process_message] Searching for chunks with query: '{user_message}' for document_id: {document_id}")
            relevant_chunks = await self.vector_store.similarity_search(
                query=user_message,
                document_ids=[document_id] if document_id else None,
                top_k=5
            )
            print(f"🔍 [process_message] Vector search returned {len(relevant_chunks)} chunks")
            for i, chunk in enumerate(relevant_chunks):
                content = chunk.get('content', chunk.get('text', ''))
                print(f"   Chunk {i}: {content[:100]}...")
                print(f"   Metadata: {chunk.get('metadata', {})}")
                print(f"   Full content length: {len(content)}")
            
            # Build context from relevant chunks
            context = self._build_context(relevant_chunks)
            
            # Create system message with context
            system_message = self._create_system_message(context, relevant_chunks)
            
            # Prepare messages for OpenAI (include recent chat history)
            openai_messages = [{"role": "system", "content": system_message}]
            
            # Add recent chat history for context
            for msg in chat_history[-5:]:  # Last 5 messages for context
                openai_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current user message
            openai_messages.append({
                "role": "user",
                "content": user_message
            })
            
            # Try Watson X first, fallback to OpenAI if it fails
            try:
                print(f"🤖 [AI SERVICE] Attempting to use Watson X with model: {settings.chat_model}")
                ai_response = self._call_watsonx(openai_messages)
                model_used = settings.chat_model
                print(f"✅ [AI SERVICE] Watson X response successful using model: {model_used}")
            except Exception as e:
                print(f"❌ [AI SERVICE] Watson X failed: {str(e)}")
                print(f"🔄 [AI SERVICE] Falling back to OpenAI with model: gpt-4")
                if self.openai_client:
                    response = self.openai_client.chat.completions.create(
                        model="gpt-4",
                        messages=openai_messages,
                        max_tokens=settings.max_tokens,
                        temperature=settings.temperature,
                        timeout=30  # Add 30 second timeout
                    )
                    ai_response = response.choices[0].message.content
                    model_used = "gpt-4"
                    print(f"✅ [AI SERVICE] OpenAI response successful using model: {model_used}")
                else:
                    print(f"❌ [AI SERVICE] Both Watson X and OpenAI failed or not configured")
                    raise Exception("Both Watson X and OpenAI failed or not configured")
            
            # Store both user message and AI response
            print(f"💾 [CHAT STORAGE] Saving user message to session: {session_id}")
            user_saved = await self.chat_storage.add_message(
                session_id=session_id,
                role="user",
                content=user_message,
                metadata={"document_id": document_id}
            )
            print(f"💾 [CHAT STORAGE] User message saved: {user_saved}")
            
            print(f"💾 [CHAT STORAGE] Saving assistant response to session: {session_id}")
            assistant_saved = await self.chat_storage.add_message(
                session_id=session_id,
                role="assistant",
                content=ai_response,
                metadata={
                    "document_id": document_id,
                    "chunks_used": len(relevant_chunks),
                    "model": model_used
                }
            )
            print(f"💾 [CHAT STORAGE] Assistant message saved: {assistant_saved}")
            
            return ai_response
            
        except Exception as e:
            print(f"Error in process_message: {str(e)}")
            raise e
    
    async def stream_message(
        self, 
        session_id: str, 
        user_message: str, 
        document_id: Optional[str] = None
    ) -> AsyncGenerator[str, None]:
        """Stream AI response using RAG"""
        try:
            # Get chat history for context
            chat_history = await self.chat_storage.get_chat_history(session_id, limit=10)
            
            # If document_id not provided, get it from session
            if not document_id:
                session = await self.chat_storage.get_chat_session(session_id)
                if session:
                    document_id = session.get("document_id")
            
            # Retrieve relevant context from vector store
            print(f"🔍 [stream_message] Searching for chunks with query: '{user_message}' for document_id: {document_id}")
            relevant_chunks = await self.vector_store.similarity_search(
                query=user_message,
                document_ids=[document_id] if document_id else None,
                top_k=5
            )
            print(f"🔍 [stream_message] Vector search returned {len(relevant_chunks)} chunks")
            for i, chunk in enumerate(relevant_chunks):
                print(f"   Chunk {i}: {chunk.get('text', '')[:100]}...")
                print(f"   Metadata: {chunk.get('metadata', {})}")
            
            # Build context from relevant chunks
            context = self._build_context(relevant_chunks)
            
            # Create system message with context
            system_message = self._create_system_message(context, relevant_chunks)
            
            # Prepare messages for OpenAI (include recent chat history)
            openai_messages = [{"role": "system", "content": system_message}]
            
            # Add recent chat history for context
            for msg in chat_history[-5:]:  # Last 5 messages for context
                openai_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current user message
            openai_messages.append({
                "role": "user",
                "content": user_message
            })
            
            # Store user message first
            await self.chat_storage.add_message(
                session_id=session_id,
                role="user",
                content=user_message,
                metadata={"document_id": document_id}
            )
            
            # Try Watson X first, fallback to OpenAI if it fails
            try:
                print(f"🤖 [AI SERVICE] Attempting to use Watson X with model: {settings.chat_model}")
                full_response = self._call_watsonx(openai_messages)
                model_used = settings.chat_model
                print(f"✅ [AI SERVICE] Watson X response successful using model: {model_used}")
                
                # Simulate streaming by yielding chunks
                words = full_response.split(' ')
                streaming_response = ""
                for word in words:
                    chunk = word + ' '
                    streaming_response += chunk
                    yield chunk
                    await asyncio.sleep(0.1)  # Small delay to simulate streaming
                    
            except Exception as e:
                print(f"❌ [AI SERVICE] Watson X failed: {str(e)}")
                print(f"🔄 [AI SERVICE] Falling back to OpenAI with model: gpt-4")
                if self.openai_client:
                    response_stream = self.openai_client.chat.completions.create(
                        model="gpt-4",
                        messages=openai_messages,
                        max_tokens=settings.max_tokens,
                        temperature=settings.temperature,
                        stream=True
                    )
                    model_used = "gpt-4"
                    streaming_response = ""
                    for chunk in response_stream:
                        if chunk.choices[0].delta.content is not None:
                            content = chunk.choices[0].delta.content
                            streaming_response += content
                            yield content
                    print(f"✅ [AI SERVICE] OpenAI streaming response successful using model: {model_used}")
                else:
                    print(f"❌ [AI SERVICE] Both Watson X and OpenAI failed or not configured")
                    yield "Error: Both Watson X and OpenAI failed or not configured"
                    return
            
            # Store complete AI response
            await self.chat_storage.add_message(
                session_id=session_id,
                role="assistant",
                content=streaming_response.strip(),
                metadata={
                    "document_id": document_id,
                    "chunks_used": len(relevant_chunks),
                    "model": model_used
                }
            )
            
        except Exception as e:
            print(f"Error in stream_message: {str(e)}")
            yield f"Error: {str(e)}"
    
    def _build_context(self, chunks: List[Dict[str, Any]]) -> str:
        """Build context string from retrieved chunks"""
        if not chunks:
            return "No relevant context found in the document."
        
        context_parts = []
        for i, chunk in enumerate(chunks, 1):
            # Try both 'content' and 'text' keys since vector stores might use different keys
            chunk_text = chunk.get('content', chunk.get('text', ''))
            # Get document name from metadata if available
            metadata = chunk.get('metadata', {})
            document_name = metadata.get('document_name', chunk.get('document_name', 'Unknown Document'))
            
            print(f"🔍 [_build_context] Chunk {i} text length: {len(chunk_text)}")
            context_parts.append(f"Context {i} (from {document_name}):\n{chunk_text}")
        
        final_context = "\n\n".join(context_parts)
        print(f"🔍 [_build_context] Final context length: {len(final_context)}")
        return final_context
    
    def _create_system_message(self, context: str, chunks: List[Dict[str, Any]]) -> str:
        """Create system message with context"""
        return f"""You are a helpful AI assistant that answers questions based on the provided document context.

IMPORTANT INSTRUCTIONS:
1. Base your answers primarily on the provided context below
2. If the context doesn't contain enough information to answer the question, say so clearly
3. Be concise but comprehensive in your responses
4. Cite specific parts of the document when relevant
5. If asked about something not in the context, politely redirect to document-related topics

DOCUMENT CONTEXT:
{context}

Please answer the user's question based on this context."""
    
    
    async def get_session_summary(self, session_id: str) -> Dict[str, Any]:
        """Get a summary of the chat session"""
        try:
            session = await self.chat_storage.get_chat_session(session_id)
            if not session:
                return {"error": "Session not found"}
            
            messages = session.get("messages", [])
            
            return {
                "session_id": session_id,
                "document_id": session.get("document_id"),
                "document_name": session.get("document_name"),
                "message_count": len(messages),
                "created_at": session.get("created_at"),
                "updated_at": session.get("updated_at"),
                "last_message": messages[-1] if messages else None
            }
            
        except Exception as e:
            return {"error": str(e)}