from contextlib import asynccontextmanager
from fastapi import FastAPI, File, UploadFile, HTTPException, Form
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List, Optional, Dict
import json
from datetime import datetime

from services.document_processor import DocumentProcessor
from services.vector_store import VectorStore
from services.chat_storage import ChatStorage
from services.rag_chat_service import RagChatService

# Initialize services
document_processor = DocumentProcessor()
vector_store = VectorStore()
chat_storage = ChatStorage()
rag_chat_service = None  # Will be initialized after startup

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize and cleanup resources"""
    global rag_chat_service
    # Startup
    try:
        await chat_storage.connect()
        print("✅ Connected to MongoDB successfully")
    except Exception as e:
        print(f"⚠️  MongoDB connection failed, using in-memory storage: {e}")
        # MongoDB will be None, fallback methods will be used
    
    rag_chat_service = RagChatService(chat_storage, vector_store)
    yield
    # Shutdown
    if chat_storage.client:
        await chat_storage.disconnect()

app = FastAPI(
    title="DocChat RAG API with MongoDB",
    description="RAG-powered document chat API with MongoDB chat storage",
    version="1.0.0",
    lifespan=lifespan
)

# CORS middleware for frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # Configure for production
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Pydantic models
class ChatMessage(BaseModel):
    role: str
    content: str
    timestamp: Optional[datetime] = None

class ChatRequest(BaseModel):
    messages: List[ChatMessage]
    document_ids: Optional[List[str]] = None
    tags: Optional[List[str]] = None
    stream: bool = True

class UploadResponse(BaseModel):
    success: bool
    document_id: str
    message: str
    chunks_created: int

class ChatSessionRequest(BaseModel):
    document_id: str
    document_name: str

class ChatSessionResponse(BaseModel):
    session_id: str
    document_id: str
    document_name: str
    created_at: datetime

class ChatHistoryResponse(BaseModel):
    session_id: str
    messages: List[Dict]

class SendMessageRequest(BaseModel):
    session_id: str
    message: str
    document_id: Optional[str] = None

class SendMessageResponse(BaseModel):
    success: bool
    response: str
    session_id: str

class DocumentInfo(BaseModel):
    document_id: str
    document_name: str
    upload_date: str
    chunk_count: int

class DocumentListResponse(BaseModel):
    documents: List[DocumentInfo]

@app.get("/")
async def root():
    return {"message": "DocChat RAG API is running"}

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now()}


@app.post("/documents/upload", response_model=UploadResponse)
async def upload_document(
    file: UploadFile = File(...),
    document_name: str = Form(...),
    tags: str = Form(default="[]"),
    document_id: Optional[str] = Form(None),
    base_document_id: Optional[str] = Form(None),  # For new versions of existing documents
    is_new_version: bool = Form(default=False)
):
    """Upload and process a document for RAG"""
    try:
        # Parse tags safely
        try:
            tags_list = json.loads(tags) if tags and tags.strip() else []
        except json.JSONDecodeError:
            # If tags is not valid JSON, treat it as a single tag
            tags_list = [tags.strip()] if tags and tags.strip() else []
        
        # Handle versioning logic
        version = 1
        if is_new_version and base_document_id:
            # This is a new version of an existing document
            existing_versions = await vector_store.get_document_versions(base_document_id)
            if existing_versions:
                version = max([v['version'] for v in existing_versions]) + 1
                # Mark all existing versions as not latest
                for existing_version in existing_versions:
                    await vector_store.mark_version_as_latest(existing_version['document_id'], base_document_id)
        else:
            # This is a new base document
            base_document_id = None
        
        # Generate document ID if not provided
        if not document_id:
            timestamp = int(datetime.now().timestamp())
            safe_filename = file.filename.replace(' ', '_').replace('.', '_')
            document_id = f"doc_{timestamp}_{safe_filename}_v{version}"
        
        # Validate file type
        if not file.content_type in [
            'application/pdf',
            'application/msword', 
            'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
            'text/plain',
            'text/markdown'
        ]:
            raise HTTPException(status_code=400, detail="Unsupported file type")
        
        # Read file content
        content = await file.read()
        
        # Process document
        extracted_text = document_processor.extract_text(content, file.content_type)
        chunks = document_processor.create_chunks(
            text=extracted_text, 
            document_id=document_id, 
            document_name=document_name, 
            tags=tags_list,
            version=version,
            base_document_id=base_document_id or document_id,
            is_latest_version=True
        )
        
        # Store in vector database
        await vector_store.upsert_chunks(chunks)
        
        return UploadResponse(
            success=True,
            document_id=document_id,
            message=f"Document '{document_name}' processed successfully",
            chunks_created=len(chunks)
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to process document: {str(e)}")


# Chat Session Endpoints
@app.post("/chat/sessions", response_model=ChatSessionResponse)
async def create_chat_session(request: ChatSessionRequest):
    """Create a new chat session for a document"""
    try:
        print(f"Creating chat session for document: {request.document_id}")
        session_id = await chat_storage.create_chat_session(
            document_id=request.document_id,
            document_name=request.document_name
        )
        print(f"Session created with ID: {session_id}")
        
        session = await chat_storage.get_chat_session(session_id)
        if not session:
            print("Failed to retrieve created session")
            raise HTTPException(status_code=500, detail="Failed to create chat session")
        
        print(f"Session retrieved: {session}")
        return ChatSessionResponse(
            session_id=session["session_id"],
            document_id=session["document_id"],
            document_name=session["document_name"],
            created_at=session["created_at"]
        )
    except Exception as e:
        print(f"Error creating chat session: {str(e)}")
        print(f"Error type: {type(e)}")
        import traceback
        traceback.print_exc()
        raise HTTPException(status_code=500, detail=f"Failed to create chat session: {str(e)}")


@app.get("/chat/sessions/{session_id}/history", response_model=ChatHistoryResponse)
async def get_chat_history(session_id: str):
    """Get chat history for a session"""
    try:
        messages = await chat_storage.get_chat_history(session_id)
        return ChatHistoryResponse(
            session_id=session_id,
            messages=messages
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get chat history: {str(e)}")


@app.get("/chat/sessions/document/{document_id}")
async def get_document_sessions(document_id: str):
    """Get all chat sessions for a document"""
    try:
        sessions = await chat_storage.get_sessions_by_document(document_id)
        return {"sessions": sessions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get document sessions: {str(e)}")


@app.post("/chat/send", response_model=SendMessageResponse)
async def send_message(request: SendMessageRequest):
    """Send a message in a chat session and get AI response"""
    try:
        if not rag_chat_service:
            raise HTTPException(status_code=500, detail="RAG chat service not initialized")
        
        # Process message using RAG pipeline
        ai_response = await rag_chat_service.process_message(
            session_id=request.session_id,
            user_message=request.message,
            document_id=request.document_id
        )
        
        return SendMessageResponse(
            success=True,
            response=ai_response,
            session_id=request.session_id
        )
        
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to send message: {str(e)}")


@app.delete("/chat/sessions/{session_id}")
async def delete_chat_session(session_id: str):
    """Delete a chat session"""
    try:
        success = await chat_storage.delete_session(session_id)
        if not success:
            raise HTTPException(status_code=404, detail="Chat session not found")
        
        return {"success": True, "message": "Chat session deleted successfully"}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to delete chat session: {str(e)}")


@app.get("/chat/sessions")
async def get_recent_sessions(limit: int = 10):
    """Get recent chat sessions"""
    try:
        sessions = await chat_storage.get_recent_sessions(limit=limit)
        return {"sessions": sessions}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get recent sessions: {str(e)}")


@app.get("/documents", response_model=DocumentListResponse)
async def get_all_documents():
    """Get all uploaded documents"""
    try:
        documents = await vector_store.get_all_base_documents()
        
        document_infos = []
        for doc in documents:
            document_info = DocumentInfo(
                document_id=doc["document_id"],
                document_name=doc["document_name"],
                upload_date=doc.get("created_at", ""),
                chunk_count=doc.get("chunk_count", 0)
            )
            document_infos.append(document_info)
        
        return DocumentListResponse(documents=document_infos)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to get documents: {str(e)}")
