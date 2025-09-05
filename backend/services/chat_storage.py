from motor.motor_asyncio import AsyncIOMotorClient
from pymongo import ASCENDING, DESCENDING
from typing import List, Optional, Dict, Any
from datetime import datetime
import uuid
from config import settings

class ChatStorage:
    """MongoDB service for chat session storage"""
    
    def __init__(self):
        self.client = None
        self.db = None
        self.chat_sessions = None
        # In-memory storage as fallback
        self.memory_sessions = {}
    
    async def connect(self):
        """Initialize MongoDB connection"""
        self.client = AsyncIOMotorClient(settings.mongodb_url)
        self.db = self.client[settings.mongodb_database]
        self.chat_sessions = self.db.chat_sessions
        
        # Create indexes for better performance
        await self.chat_sessions.create_index("session_id", unique=True)
        await self.chat_sessions.create_index("document_id")
        await self.chat_sessions.create_index("created_at")
        await self.chat_sessions.create_index([("document_id", ASCENDING), ("created_at", DESCENDING)])
    
    async def disconnect(self):
        """Close MongoDB connection"""
        if self.client:
            self.client.close()
    
    async def create_chat_session(self, document_id: str, document_name: str) -> str:
        """Create a new chat session"""
        session_id = str(uuid.uuid4())
        
        session_doc = {
            "session_id": session_id,
            "document_id": document_id,
            "document_name": document_name,
            "created_at": datetime.utcnow(),
            "updated_at": datetime.utcnow(),
            "messages": [],
            "is_active": True,
            "metadata": {}
        }
        
        if self.chat_sessions is not None:
            await self.chat_sessions.insert_one(session_doc)
        else:
            # Fallback to in-memory storage
            self.memory_sessions[session_id] = session_doc
            
        return session_id
    
    async def get_chat_session(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get a specific chat session"""
        if self.chat_sessions is not None:
            session = await self.chat_sessions.find_one({"session_id": session_id})
            if session:
                session['_id'] = str(session['_id'])  # Convert ObjectId to string
            return session
        else:
            # Fallback to in-memory storage
            return self.memory_sessions.get(session_id)
    
    async def get_sessions_by_document(self, document_id: str) -> List[Dict[str, Any]]:
        """Get all chat sessions for a document"""
        if self.chat_sessions is not None:
            cursor = self.chat_sessions.find(
                {"document_id": document_id}
            ).sort("created_at", DESCENDING)
            
            sessions = []
            async for session in cursor:
                session['_id'] = str(session['_id'])
                sessions.append(session)
            return sessions
        else:
            # Fallback to in-memory storage
            sessions = [s for s in self.memory_sessions.values() if s.get("document_id") == document_id]
            return sorted(sessions, key=lambda x: x["created_at"], reverse=True)
    
    async def add_message(self, session_id: str, role: str, content: str, metadata: Optional[Dict] = None) -> bool:
        """Add a message to a chat session"""
        message = {
            "id": str(uuid.uuid4()),
            "role": role,
            "content": content,
            "timestamp": datetime.utcnow(),
            "metadata": metadata or {}
        }
        
        if self.chat_sessions is not None:
            result = await self.chat_sessions.update_one(
                {"session_id": session_id},
                {
                    "$push": {"messages": message},
                    "$set": {"updated_at": datetime.utcnow()}
                }
            )
            return result.modified_count > 0
        else:
            # Fallback to in-memory storage
            if session_id in self.memory_sessions:
                self.memory_sessions[session_id]["messages"].append(message)
                self.memory_sessions[session_id]["updated_at"] = datetime.utcnow()
                return True
            return False
    
    async def get_chat_history(self, session_id: str, limit: Optional[int] = None) -> List[Dict[str, Any]]:
        """Get chat history for a session"""
        session = await self.get_chat_session(session_id)
        if not session:
            return []
        
        messages = session.get("messages", [])
        if limit:
            messages = messages[-limit:]  # Get last N messages
        
        return messages
    
    async def update_session_metadata(self, session_id: str, metadata: Dict[str, Any]) -> bool:
        """Update session metadata"""
        if self.chat_sessions is not None:
            result = await self.chat_sessions.update_one(
                {"session_id": session_id},
                {
                    "$set": {
                        "metadata": metadata,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        else:
            # Fallback to in-memory storage
            if session_id in self.memory_sessions:
                self.memory_sessions[session_id]["metadata"] = metadata
                self.memory_sessions[session_id]["updated_at"] = datetime.utcnow()
                return True
            return False
    
    async def deactivate_session(self, session_id: str) -> bool:
        """Mark a session as inactive"""
        if self.chat_sessions is not None:
            result = await self.chat_sessions.update_one(
                {"session_id": session_id},
                {
                    "$set": {
                        "is_active": False,
                        "updated_at": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        else:
            # Fallback to in-memory storage
            if session_id in self.memory_sessions:
                self.memory_sessions[session_id]["is_active"] = False
                self.memory_sessions[session_id]["updated_at"] = datetime.utcnow()
                return True
            return False
    
    async def delete_session(self, session_id: str) -> bool:
        """Delete a chat session"""
        if self.chat_sessions is not None:
            result = await self.chat_sessions.delete_one({"session_id": session_id})
            return result.deleted_count > 0
        else:
            # Fallback to in-memory storage
            if session_id in self.memory_sessions:
                del self.memory_sessions[session_id]
                return True
            return False
    
    async def get_recent_sessions(self, limit: int = 10) -> List[Dict[str, Any]]:
        """Get most recent chat sessions across all documents"""
        if self.chat_sessions is not None:
            cursor = self.chat_sessions.find(
                {"is_active": True}
            ).sort("updated_at", DESCENDING).limit(limit)
            
            sessions = []
            async for session in cursor:
                session['_id'] = str(session['_id'])
                # Only include session metadata, not full message history
                session_summary = {
                    "session_id": session["session_id"],
                    "document_id": session["document_id"],
                    "document_name": session["document_name"],
                    "created_at": session["created_at"],
                    "updated_at": session["updated_at"],
                    "message_count": len(session.get("messages", [])),
                    "is_active": session["is_active"]
                }
                sessions.append(session_summary)
            
            return sessions
        else:
            # Fallback to in-memory storage
            active_sessions = [s for s in self.memory_sessions.values() if s.get("is_active", True)]
            active_sessions.sort(key=lambda x: x.get("updated_at", x["created_at"]), reverse=True)
            
            sessions = []
            for session in active_sessions[:limit]:
                session_summary = {
                    "session_id": session["session_id"],
                    "document_id": session["document_id"],
                    "document_name": session["document_name"],
                    "created_at": session["created_at"],
                    "updated_at": session["updated_at"],
                    "message_count": len(session.get("messages", [])),
                    "is_active": session["is_active"]
                }
                sessions.append(session_summary)
            
            return sessions