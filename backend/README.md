# DocChat RAG API

FastAPI backend for RAG-powered document chat application.

## Features

- Document upload and processing (PDF, Word, Text, Markdown)
- Vector embeddings with Pinecone
- Streaming chat responses using OpenAI GPT-4 or IBM watsonx
- Document versioning and session management
- RESTful API with automatic documentation

## Quick Start

### Local Development

1. **Install dependencies**:
```bash
pip install -r requirements.txt
```

2. **Set environment variables** (copy `.env.example` to `.env`):
```bash
cp .env.example .env
# Edit .env with your API keys
```

3. **Run the server**:
```bash
uvicorn main:app --reload
```

4. **Access API documentation**:
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc

### Deploy to Render

1. **Connect your repository** to Render
2. **Set environment variables** in Render dashboard:
   - `OPENAI_API_KEY`: Your OpenAI API key
   - `PINECONE_API_KEY`: Your Pinecone API key
   - `PINECONE_INDEX_NAME`: docuchat-index (or your preferred name)
   - `PINECONE_ENVIRONMENT`: us-east-1-aws

3. **Use render.yaml** for automatic deployment configuration

## API Endpoints

### Document Management
- `POST /documents/upload` - Upload and process documents
- `GET /documents` - List all uploaded documents

### Chat Sessions
- `POST /chat/sessions` - Create new chat session
- `GET /chat/sessions/{session_id}/history` - Get chat history for a session
- `GET /chat/sessions/document/{document_id}` - Get sessions for a specific document
- `GET /chat/sessions` - List recent chat sessions
- `DELETE /chat/sessions/{session_id}` - Delete a chat session

### Chat
- `POST /chat/send` - Send message with RAG integration (supports streaming)

### Health
- `GET /health` - Health check endpoint
- `GET /` - API status

## Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `OPENAI_API_KEY` | OpenAI API key | Required |
| `PINECONE_API_KEY` | Pinecone API key | Required |
| `PINECONE_INDEX_NAME` | Pinecone index name | docuchat-index |
| `PINECONE_ENVIRONMENT` | Pinecone environment | us-east-1-aws |
| `PORT` | Server port | 8000 |

## Architecture

- **FastAPI**: High-performance async web framework
- **Pinecone**: Vector database for similarity search
- **OpenAI**: Embeddings and chat completions
- **PyPDF2/python-docx**: Document text extraction

## Project Structure

```
backend/
├── main.py              # FastAPI application
├── config.py            # Configuration settings
├── services/
│   ├── document_processor.py  # Document text extraction
│   ├── vector_store.py        # Pinecone operations
│   └── chat_service.py        # RAG chat logic
├── requirements.txt     # Python dependencies
├── Dockerfile          # Docker configuration
├── render.yaml         # Render deployment config
└── README.md           # This file
```