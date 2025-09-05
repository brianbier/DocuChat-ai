import re
from typing import List, Dict, Any
from io import BytesIO
from datetime import datetime
import PyPDF2
from docx import Document
from pydantic import BaseModel

class DocumentChunk(BaseModel):
    content: str
    metadata: Dict[str, Any]

class DocumentProcessor:
    def __init__(self, chunk_size: int = 1000, chunk_overlap: int = 200):
        self.chunk_size = chunk_size
        self.chunk_overlap = chunk_overlap

    def extract_text(self, content: bytes, content_type: str) -> str:
        """Extract text from different file types"""
        try:
            if content_type == 'application/pdf':
                return self._extract_pdf_text(content)
            elif content_type in ['application/msword', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document']:
                return self._extract_docx_text(content)
            elif content_type in ['text/plain', 'text/markdown']:
                return content.decode('utf-8')
            else:
                raise ValueError(f"Unsupported content type: {content_type}")
        except Exception as e:
            raise ValueError(f"Failed to extract text: {str(e)}")

    def _extract_pdf_text(self, content: bytes) -> str:
        """Extract text from PDF"""
        pdf_reader = PyPDF2.PdfReader(BytesIO(content))
        text = ""
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        return text

    def _extract_docx_text(self, content: bytes) -> str:
        """Extract text from Word document"""
        doc = Document(BytesIO(content))
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text

    def create_chunks(
        self, 
        text: str, 
        document_id: str, 
        document_name: str, 
        tags: List[str],
        version: int = 1,
        base_document_id: str = None,
        is_latest_version: bool = True
    ) -> List[DocumentChunk]:
        """Split text into chunks with metadata"""
        # Clean and normalize text
        cleaned_text = self._clean_text(text)
        
        # Split into chunks
        text_chunks = self._split_text(cleaned_text)
        
        # Create DocumentChunk objects with metadata
        chunks = []
        for i, chunk_text in enumerate(text_chunks):
            chunk = DocumentChunk(
                content=chunk_text,
                metadata={
                    'document_id': document_id,
                    'document_name': document_name,
                    'chunk_index': i,
                    'tags': tags,
                    'chunk_length': len(chunk_text),
                    'version': version,
                    'base_document_id': base_document_id or document_id,
                    'is_latest_version': is_latest_version,
                    'created_at': datetime.now().isoformat()
                }
            )
            chunks.append(chunk)
        
        return chunks

    def _clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        # Remove extra whitespace and normalize line breaks
        text = re.sub(r'\s+', ' ', text)
        text = re.sub(r'\n+', '\n', text)
        return text.strip()

    def _split_text(self, text: str) -> List[str]:
        """Split text into chunks with overlap"""
        if len(text) <= self.chunk_size:
            return [text]

        chunks = []
        start = 0
        
        while start < len(text):
            # Find the end position for this chunk
            end = start + self.chunk_size
            
            if end >= len(text):
                # Last chunk
                chunks.append(text[start:])
                break
            
            # Try to break at sentence boundaries
            chunk_text = text[start:end]
            
            # Look for sentence endings near the chunk boundary
            sentence_end_pos = self._find_sentence_boundary(chunk_text)
            
            if sentence_end_pos > 0:
                # Break at sentence boundary
                chunk_end = start + sentence_end_pos + 1
                chunks.append(text[start:chunk_end])
                start = chunk_end - self.chunk_overlap
            else:
                # No good sentence boundary, break at word boundary
                word_boundary_pos = self._find_word_boundary(chunk_text)
                if word_boundary_pos > 0:
                    chunk_end = start + word_boundary_pos
                    chunks.append(text[start:chunk_end])
                    start = chunk_end - self.chunk_overlap
                else:
                    # Force break at chunk_size
                    chunks.append(text[start:end])
                    start = end - self.chunk_overlap
            
            # Ensure we're making progress
            if start <= 0:
                start = end - self.chunk_overlap
            if start < 0:
                start = 0

        return [chunk for chunk in chunks if chunk.strip()]

    def _find_sentence_boundary(self, text: str) -> int:
        """Find the last sentence boundary in text"""
        # Look for sentence endings in reverse
        for i in range(len(text) - 1, -1, -1):
            if text[i] in '.!?':
                # Check if it's not an abbreviation (simple heuristic)
                if i < len(text) - 1 and text[i + 1] == ' ':
                    return i
        return -1

    def _find_word_boundary(self, text: str) -> int:
        """Find the last word boundary in text"""
        # Look for word boundaries in reverse
        for i in range(len(text) - 1, -1, -1):
            if text[i] == ' ':
                return i
        return -1