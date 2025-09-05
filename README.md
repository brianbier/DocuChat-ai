# DocuChat AI

A full-stack RAG (Retrieval-Augmented Generation) system that allows users to upload documents and chat with their content using AI. Built with Next.js and FastAPI.

## Overview

DocuChat AI is an intelligent document interaction system that combines document processing, vector search, and AI-powered conversations. Users can upload various document formats (PDF, Word, text, markdown) and engage in natural language conversations about their content.

## Why This Project?

This repository was created as a learning exercise to understand how RAG (Retrieval-Augmented Generation) systems work from the ground up, rather than immediately jumping into frameworks like LangChain. By building the RAG pipeline manually, this project demonstrates the core concepts including:

- Document chunking and text processing
- Vector embedding generation and storage
- Semantic search and retrieval
- Context injection for AI responses
- Session and conversation management

The goal is to provide a clear, educational implementation that shows how these components work together before abstracting them away with higher-level frameworks.

### Key Features

- **Document Upload**: Support for multiple file formats with automatic text extraction
- **AI-Powered Chat**: Natural language conversations about document content using RAG
- **Document Versioning**: Track and manage multiple versions of documents
- **Vector Search**: Intelligent retrieval using Pinecone vector database
- **Session Management**: Persistent chat sessions with bookmarkable URLs
- **Flexible AI Integration**: Support for both OpenAI and IBM watsonx models

### Screenshots

**Dashboard - Document Selection**
![Dashboard](./screenshots/dashboard.png)

**File Upload Interface**
![File Upload](./screenshots/fileupload.png)

**Chat Interface - AI Thinking**
![Chat Thinking](./screenshots/chat-window-thinking.png)

**AI Response with RAG Context**
![AI Response](./screenshots/ai-response.png)

## Architecture

- **Frontend**: Next.js 15 with React 19, TypeScript, and Tailwind CSS
- **Backend**: FastAPI (Python) with document processing and vector operations
- **AI Integration**: OpenAI/IBM watsonx for chat and embeddings
- **Vector Storage**: Pinecone for document embeddings and similarity search

**Manual RAG**
![Manual](./screenshots/Manual-Rag-Architecture.png)

#### VS 

**RAG with Langchain**
![Manual](./screenshots/RAG-with-langchain.png)


## Getting Started

### Prerequisites

- Node.js 18+ and npm
- Python 3.8+
- OpenAI API key
- Pinecone API key

### Frontend Setup

1. Install dependencies:
```bash
npm install
```

2. Start the development server:
```bash
npm run dev
```

3. Open [http://localhost:3000](http://localhost:3000) to access the application

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Install Python dependencies:
```bash
pip install -r requirements.txt
```

3. Configure environment variables:
```bash
cp .env.example .env
# Edit .env with your API keys:
# OPENAI_API_KEY=your_openai_key
# PINECONE_API_KEY=your_pinecone_key
# PINECONE_INDEX_NAME=docuchat-index
```

4. Start the FastAPI server:
```bash
uvicorn main:app --reload --port 8000
```

The backend will be available at [http://localhost:8000](http://localhost:8000)

## What's in the Backend

The FastAPI backend handles the core RAG functionality:

### Document Processing
- **Text Extraction**: Supports PDF, Word documents, text files, and markdown
- **Chunking**: Intelligent text segmentation for optimal retrieval
- **Metadata Management**: Document versioning and tagging system

### Vector Operations
- **Embedding Generation**: Converts text chunks to vector embeddings
- **Vector Storage**: Manages document vectors in Pinecone database
- **Similarity Search**: Retrieves relevant content based on user queries

### AI Integration
- **Chat Service**: Handles conversations with context from retrieved documents
- **Multiple Providers**: Support for OpenAI and IBM watsonx models
- **Streaming Responses**: Real-time chat experience

### API Endpoints
- `/documents/upload` - Upload and process documents
- `/documents` - List all uploaded documents
- `/chat/sessions` - Manage chat sessions
- `/chat/send` - Send messages with RAG integration

## Usage

1. **Start both servers**: Backend on port 8000, frontend on port 3000
2. **Upload Documents**: Use the web interface to upload PDF, Word, or text files
3. **Start Chatting**: Select a document to begin conversations about its content
4. **Manage Sessions**: Create new chat sessions or continue existing ones
5. **Direct Access**: Bookmark specific document chats via persistent URLs

## Testing

Test the backend functionality:
```bash
cd backend
python test_upload.py
python test_versioning.py
```

Health check:
```bash
curl http://localhost:8000/health
```

## Production Deployment

### Frontend Deployment (Vercel)

1. **Connect Repository**: Link your GitHub repository to Vercel
2. **Configure Build Settings**:
   - Build Command: `npm run build`
   - Output Directory: `.next`
   - Install Command: `npm install`
3. **Environment Variables**: Add any required environment variables in Vercel dashboard
4. **Deploy**: Vercel will automatically deploy on every push to main branch

### Backend Deployment (Render)

1. **Connect Repository**: Link your GitHub repository to Render
2. **Create Web Service**: Choose "Web Service" and select your repository
3. **Configure Settings**:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
   - Environment: Python 3
4. **Environment Variables**: Set in Render dashboard:
   - `OPENAI_API_KEY`: Your OpenAI API key
   - `PINECONE_API_KEY`: Your Pinecone API key  
   - `PINECONE_INDEX_NAME`: Your Pinecone index name
5. **Deploy**: Render will build and deploy automatically

### Post-Deployment Configuration

After both services are deployed:

1. **Update Frontend API URL**: Update the backend URL in your Next.js app to point to your Render deployment
2. **Configure CORS**: Ensure your FastAPI backend allows requests from your Vercel domain
3. **Test Integration**: Verify document upload and chat functionality work with the deployed services
