from typing import List, Optional, Dict, Any
import json
import os
from pinecone import Pinecone, ServerlessSpec
from openai import OpenAI
from config import settings
from services.document_processor import DocumentChunk

class VectorStore:
    def __init__(self):
        self.use_mock = False
        self.mock_chunks = {}
        
        try:
            # Try to initialize real Pinecone
            if settings.pinecone_api_key:
                self.pc = Pinecone(api_key=settings.pinecone_api_key)
                self.openai_client = OpenAI(api_key=settings.openai_api_key)
                self.index_name = settings.pinecone_index_name
                self.index = None
                print("✅ Using real Pinecone vector store")
            else:
                self.use_mock = True
                print("⚠️  No Pinecone API key - using mock vector store")
        except Exception as e:
            print(f"⚠️  Pinecone initialization failed: {e}")
            print("🔄 Falling back to mock vector store")
            self.use_mock = True
            
        if self.use_mock:
            self._load_mock_data()
            
    def _load_mock_data(self):
        """Load mock data from file"""
        mock_file = "mock_vector_data.json"
        if os.path.exists(mock_file):
            try:
                with open(mock_file, 'r') as f:
                    self.mock_chunks = json.load(f)
            except:
                self.mock_chunks = {}
                
    def _save_mock_data(self):
        """Save mock data to file"""
        try:
            with open("mock_vector_data.json", 'w') as f:
                json.dump(self.mock_chunks, f, indent=2, default=str)
        except:
            pass
        
    async def _ensure_index(self):
        """Ensure the Pinecone index exists"""
        if self.use_mock:
            return True
            
        if self.index is None:
            # Check if index exists (modern API)
            existing_indexes = self.pc.list_indexes()
            
            if self.index_name not in [idx.name for idx in existing_indexes]:
                # Create serverless index (no pods needed!)
                self.pc.create_index(
                    name=self.index_name,
                    dimension=1536,  # OpenAI embedding dimension
                    metric='cosine',
                    spec=ServerlessSpec(
                        cloud='aws',
                        region='us-east-1'
                    )
                )
                
            self.index = self.pc.Index(self.index_name)

    async def create_embedding(self, text: str) -> List[float]:
        """Create embedding using OpenAI or mock"""
        if self.use_mock:
            # Create simple hash-based mock embedding
            hash_val = hash(text) % (2**31)
            return [(hash_val >> (i % 31)) / float(2**31) for i in range(1536)]
            
        try:
            response = self.openai_client.embeddings.create(
                input=text,
                model=settings.embedding_model
            )
            return response.data[0].embedding
        except Exception as e:
            raise ValueError(f"Failed to create embedding: {str(e)}")

    async def upsert_chunks(self, chunks: List[DocumentChunk]):
        """Upsert document chunks to vector store"""
        await self._ensure_index()
        
        if self.use_mock:
            # Mock storage
            for chunk in chunks:
                doc_id = chunk.metadata['document_id']
                if doc_id not in self.mock_chunks:
                    self.mock_chunks[doc_id] = []
                    
                self.mock_chunks[doc_id].append({
                    'content': chunk.content,
                    'metadata': chunk.metadata,
                    'embedding': await self.create_embedding(chunk.content)
                })
            self._save_mock_data()
            return
        
        # Real Pinecone storage
        vectors = []
        for chunk in chunks:
            embedding = await self.create_embedding(chunk.content)
            
            vector_id = f"{chunk.metadata['document_id']}_chunk_{chunk.metadata['chunk_index']}"
            
            vector = {
                'id': vector_id,
                'values': embedding,
                'metadata': {
                    'content': chunk.content,
                    'document_id': chunk.metadata['document_id'],
                    'document_name': chunk.metadata['document_name'],
                    'chunk_index': chunk.metadata['chunk_index'],
                    'tags': ','.join(chunk.metadata['tags']),
                    'chunk_length': chunk.metadata['chunk_length'],
                    'version': chunk.metadata.get('version', 1),
                    'base_document_id': chunk.metadata.get('base_document_id', chunk.metadata['document_id']),
                    'is_latest_version': chunk.metadata.get('is_latest_version', True),
                    'created_at': chunk.metadata.get('created_at', '')
                }
            }
            vectors.append(vector)
        
        # Upsert in batches of 100
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch)

    async def similarity_search(
        self,
        query: str,
        top_k: int = 5,
        document_ids: Optional[List[str]] = None,
        tags: Optional[List[str]] = None
    ) -> List[Dict[str, Any]]:
        """Search for similar chunks"""
        print(f"🔍 [VectorStore] similarity_search called with query: '{query}', document_ids: {document_ids}, top_k: {top_k}")
        print(f"🔍 [VectorStore] Using mock mode: {self.use_mock}")
        await self._ensure_index()
        
        if self.use_mock:
            # Mock similarity search
            print(f"🔍 [VectorStore] Mock mode: checking {len(self.mock_chunks)} documents")
            print(f"🔍 [VectorStore] Available document IDs: {list(self.mock_chunks.keys())}")
            
            all_chunks = []
            for doc_id, chunks in self.mock_chunks.items():
                print(f"🔍 [VectorStore] Checking doc_id: {doc_id} with {len(chunks)} chunks")
                if document_ids and doc_id not in document_ids:
                    print(f"🔍 [VectorStore] Skipping doc_id {doc_id} - not in requested document_ids")
                    continue
                    
                for chunk in chunks:
                    if tags:
                        chunk_tags = chunk['metadata'].get('tags', [])
                        if not any(tag in chunk_tags for tag in tags):
                            continue
                    
                    # Simple word overlap scoring
                    content_words = set(chunk['content'].lower().split())
                    query_words = set(query.lower().split())
                    overlap = len(content_words.intersection(query_words))
                    total = len(content_words.union(query_words))
                    score = overlap / max(total, 1) + 0.1
                    
                    all_chunks.append({
                        'content': chunk['content'],
                        'score': score,
                        'metadata': chunk['metadata']
                    })
            
            print(f"🔍 [VectorStore] Found {len(all_chunks)} matching chunks before ranking")
            all_chunks.sort(key=lambda x: x['score'], reverse=True)
            final_results = all_chunks[:top_k]
            print(f"🔍 [VectorStore] Returning {len(final_results)} chunks")
            return final_results
        
        # Real Pinecone search
        query_embedding = await self.create_embedding(query)
        
        filter_dict = {}
        if document_ids:
            filter_dict['document_id'] = {'$in': document_ids}
        if tags:
            filter_dict['tags'] = {'$in': tags}
        
        query_response = self.index.query(
            vector=query_embedding,
            top_k=top_k,
            include_metadata=True,
            filter=filter_dict if filter_dict else None
        )
        
        results = []
        for match in query_response.matches:
            content = match.metadata.get('content', '')
            print(f"🔍 [VectorStore] Pinecone chunk content length: {len(content)}")
            print(f"🔍 [VectorStore] Pinecone chunk content preview: {content[:200]}...")
            result = {
                'content': content,
                'score': match.score,
                'metadata': {
                    'document_id': match.metadata.get('document_id', ''),
                    'document_name': match.metadata.get('document_name', ''),
                    'chunk_index': match.metadata.get('chunk_index', 0),
                    'tags': match.metadata.get('tags', '').split(',') if match.metadata.get('tags') else []
                }
            }
            results.append(result)
        
        return results

    async def delete_document(self, document_id: str):
        """Delete all chunks for a document"""
        await self._ensure_index()
        
        if self.use_mock:
            if document_id in self.mock_chunks:
                del self.mock_chunks[document_id]
                self._save_mock_data()
            return
        
        # Real Pinecone delete
        self.index.delete(
            filter={'document_id': {'$eq': document_id}}
        )

    async def get_document_versions(self, base_document_id: str) -> List[Dict[str, Any]]:
        """Get all versions of a document"""
        await self._ensure_index()
        
        if self.use_mock:
            versions = []
            for doc_id, chunks in self.mock_chunks.items():
                if chunks and chunks[0]['metadata'].get('base_document_id') == base_document_id:
                    version_info = {
                        'document_id': doc_id,
                        'version': chunks[0]['metadata'].get('version', 1),
                        'document_name': chunks[0]['metadata']['document_name'],
                        'is_latest_version': chunks[0]['metadata'].get('is_latest_version', True),
                        'created_at': chunks[0]['metadata'].get('created_at', ''),
                        'chunk_count': len(chunks),
                        'tags': chunks[0]['metadata']['tags']
                    }
                    versions.append(version_info)
            return sorted(versions, key=lambda x: x['version'], reverse=True)
        
        # Real Pinecone query for versions
        try:
            query_response = self.index.query(
                vector=[0.0] * 1536,  # Dummy vector for metadata-only query
                top_k=1000,  # Get many results to find all versions
                include_metadata=True,
                filter={'base_document_id': {'$eq': base_document_id}}
            )
            
            # Group by document_id and extract version info
            version_map = {}
            for match in query_response.matches:
                doc_id = match.metadata.get('document_id')
                if doc_id not in version_map:
                    version_map[doc_id] = {
                        'document_id': doc_id,
                        'version': match.metadata.get('version', 1),
                        'document_name': match.metadata.get('document_name', ''),
                        'is_latest_version': match.metadata.get('is_latest_version', True),
                        'created_at': match.metadata.get('created_at', ''),
                        'chunk_count': 0,
                        'tags': match.metadata.get('tags', '').split(',') if match.metadata.get('tags') else []
                    }
                version_map[doc_id]['chunk_count'] += 1
            
            versions = list(version_map.values())
            return sorted(versions, key=lambda x: x['version'], reverse=True)
        except Exception:
            return []

    async def mark_version_as_latest(self, document_id: str, base_document_id: str):
        """Mark a specific version as the latest version"""
        await self._ensure_index()
        
        if self.use_mock:
            # Update mock data
            for chunks in self.mock_chunks.values():
                for chunk in chunks:
                    if chunk['metadata'].get('base_document_id') == base_document_id:
                        chunk['metadata']['is_latest_version'] = (chunk['metadata']['document_id'] == document_id)
            self._save_mock_data()
            return
        
        # Real Pinecone update - this requires fetching and updating vectors
        # For now, we'll implement this as a simpler approach
        # In production, you might want to use Pinecone's update operation
        pass

    async def get_latest_version(self, base_document_id: str) -> Optional[Dict[str, Any]]:
        """Get the latest version of a document"""
        versions = await self.get_document_versions(base_document_id)
        if versions:
            return max(versions, key=lambda x: x['version'])
        return None

    async def get_all_base_documents(self) -> List[Dict[str, Any]]:
        """Get all unique base documents (latest versions only)"""
        await self._ensure_index()
        
        if self.use_mock:
            base_docs = {}
            for doc_id, chunks in self.mock_chunks.items():
                if chunks:
                    base_id = chunks[0]['metadata'].get('base_document_id', doc_id)
                    version = chunks[0]['metadata'].get('version', 1)
                    if base_id not in base_docs or version > base_docs[base_id]['version']:
                        base_docs[base_id] = {
                            'base_document_id': base_id,
                            'document_id': doc_id,
                            'document_name': chunks[0]['metadata']['document_name'],
                            'version': version,
                            'is_latest_version': chunks[0]['metadata'].get('is_latest_version', True),
                            'created_at': chunks[0]['metadata'].get('created_at', ''),
                            'chunk_count': len(chunks),
                            'tags': chunks[0]['metadata']['tags']
                        }
            return list(base_docs.values())
        
        # Real Pinecone implementation
        try:
            query_response = self.index.query(
                vector=[0.0] * 1536,
                top_k=1000,
                include_metadata=True,
                filter={'is_latest_version': {'$eq': True}}
            )
            
            base_docs = {}
            for match in query_response.matches:
                base_id = match.metadata.get('base_document_id')
                if base_id not in base_docs:
                    base_docs[base_id] = {
                        'base_document_id': base_id,
                        'document_id': match.metadata.get('document_id'),
                        'document_name': match.metadata.get('document_name', ''),
                        'version': match.metadata.get('version', 1),
                        'is_latest_version': True,
                        'created_at': match.metadata.get('created_at', ''),
                        'chunk_count': 0,
                        'tags': match.metadata.get('tags', '').split(',') if match.metadata.get('tags') else []
                    }
                base_docs[base_id]['chunk_count'] += 1
            
            return list(base_docs.values())
        except Exception:
            return []