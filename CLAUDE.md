# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a **Document Chat v2** application - a full-stack RAG (Retrieval-Augmented Generation) system that allows users to upload documents and chat with their content using AI. The architecture consists of:

- **Frontend**: Next.js 15 with React 19, TypeScript, and Tailwind CSS
- **Backend**: FastAPI (Python) with vector database integration
- **AI Integration**: Supports both OpenAI and IBM watsonx models
- **Vector Storage**: Pinecone for document embeddings and similarity search

## Commands

### Frontend Development
```bash
# Start development server
npm run dev

# Build for production
npm run build

# Start production server
npm start

# Run linting
npm run lint
```

### Backend Development
```bash
# Navigate to backend directory
cd backend

# Install Python dependencies
pip install -r requirements.txt

# Start FastAPI server
uvicorn main:app --reload

# Run backend tests
python test_upload.py
python test_versioning.py
```

## Architecture Details

### Frontend Architecture (Next.js App Router)
- **App Structure**: Uses Next.js 13+ App Router pattern
- **Main Components**:
  - `app/page.tsx`: Main chat interface with document upload capability
  - `components/FileUploader.tsx`: Handles document uploads to backend
  - `app/api/chat/route.ts`: API route proxy to FastAPI backend
- **State Management**: Uses React hooks (`useState`) and `@ai-sdk/react` for chat functionality
- **Styling**: Tailwind CSS with custom classes for chat interface

### Backend Architecture (FastAPI)
- **Main Application**: `backend/main.py` - FastAPI app with CORS middleware
- **Configuration**: `backend/config.py` - Pydantic settings with environment variable support
- **Services Layer**:
  - `services/document_processor.py`: Text extraction from various file formats
  - `services/vector_store.py`: Pinecone integration for vector operations
  - `services/chat_service.py`: OpenAI integration for chat
  - `services/chat_service_watsonx.py`: IBM watsonx integration (alternative)

### Document Processing Flow
1. **Upload**: Frontend sends multipart form data to `/documents/upload`
2. **Processing**: Backend extracts text, creates chunks with metadata
3. **Vectorization**: Text chunks converted to embeddings and stored in Pinecone
4. **Versioning**: Supports document versioning with `base_document_id` tracking
5. **Chat**: RAG pipeline retrieves relevant chunks and generates responses

### Key Integration Points
- **Frontend ↔ Backend**: 
  - Chat requests via `/api/chat` → FastAPI backend
  - File uploads directly to FastAPI at `http://127.0.0.1:8000/documents/upload`
- **Backend ↔ AI Services**: Configurable between OpenAI and IBM watsonx
- **Vector Database**: Pinecone stores document embeddings with metadata including document versioning

## Environment Configuration

### Frontend
No specific environment variables required for development.

### Backend
Copy `.env.example` to `.env` and configure:
- `OPENAI_API_KEY`: Required for chat and embeddings
- `PINECONE_API_KEY`: Required for vector storage
- `PINECONE_INDEX_NAME`: Pinecone index name (default: docuchat-index)
- `WATSONX_API_KEY`: Optional, for IBM watsonx integration
- `WATSONX_PROJECT_ID`: Optional, for IBM watsonx integration

## Development Notes

### File Upload Implementation
- Frontend uses `multipart/form-data` with document name and version
- Backend supports PDF, Word, text, and markdown files
- Document versioning tracks relationships via `base_document_id`

### Chat Implementation
- Frontend uses `@ai-sdk/react` hook for streaming responses
- Backend proxy in `app/api/chat/route.ts` currently has placeholder URL
- **Important**: Update `YOUR_FASTAPI_URL` in `/api/chat/route.ts` to point to actual backend

### Vector Database Schema
Documents are stored with metadata including:
- `document_id`: Unique identifier per version
- `base_document_id`: Links document versions
- `version`: Version number
- `is_latest_version`: Boolean flag
- `tags`: Array of tags for categorization

### Testing

**Quick Start:**
1. **Backend**: `cd backend && uvicorn main:app --reload --port 8000`
2. **Frontend**: `npm run dev` (runs on http://localhost:3000)
3. **Health Check**: `curl http://localhost:8000/health`

**Testing the Integration:**
1. Open http://localhost:3000 - shows document selection page
2. **Document Selection**: Choose from previously uploaded documents or upload new ones
3. **Upload New Documents**: Click "Upload New Document" to add files (PDF, Word, text, or markdown)
4. **Start Chatting**: Select a document to navigate to `/chat/{documentId}` - each document gets its own URL
5. **Direct Navigation**: You can bookmark and directly access any document chat via URL like:
   - `http://localhost:3000/chat/doc_1756760379_DARS_10036_17985268_0182_3D_pdf_v1`
6. **Session Management**: Create new sessions for the same document, or navigate back to document selector
7. **URL-Based Chat**: Each chat session has a persistent URL you can share or bookmark

Backend includes test files:
- `test_upload.py`: Document upload functionality  
- `test_versioning.py`: Document versioning system

**API Endpoints Available:**
- `GET /documents`: Get all uploaded documents
- `POST /documents/upload`: Upload documents
- `POST /chat/sessions`: Create chat sessions
- `GET /chat/sessions/{session_id}/history`: Get chat history
- `POST /chat/send`: Send messages (with RAG integration)
- `GET /chat/sessions`: List recent sessions
- `GET /chat/sessions/document/{document_id}`: Get sessions for a specific document