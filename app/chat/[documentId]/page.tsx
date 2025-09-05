"use client";

import { useState, useEffect, useRef } from "react";
import { useParams } from "next/navigation";
import { useChat } from '@ai-sdk/react'
import axios from 'axios';
import Link from 'next/link';

interface ChatSession {
  session_id: string;
  document_id: string;
  document_name: string;
  created_at: string;
}

interface ChatMessage {
  id: string;
  role: string;
  content: string;
  timestamp: string;
}

interface Document {
  document_id: string;
  document_name: string;
  upload_date: string;
  chunk_count: number;
}

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export default function DocumentChat() {
  const params = useParams();
  const documentId = params.documentId as string;

  const [currentSession, setCurrentSession] = useState<ChatSession | null>(null);
  const [document, setDocument] = useState<Document | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>("");
  const [manualInput, setManualInput] = useState<string>(""); // Manual input state as fallback
  const [isSubmitting, setIsSubmitting] = useState(false); // Track submission state
  const messagesEndRef = useRef<HTMLDivElement>(null); // Reference for auto-scrolling

  const chatHook = useChat({
    api: "/api/chat",
    id: documentId, // Use documentId as stable ID instead of changing session_id
    initialMessages: [],
    body: {
      session_id: currentSession?.session_id,
      document_id: documentId
    },
    onFinish: (message) => {
      console.log("Chat message completed:", message);
    },
    onError: (error) => {
      console.error("Chat error:", error);
    }
  });

  // Destructure with fallbacks
  const { 
    messages = [], 
    input = "", 
    handleInputChange, 
    handleSubmit, 
    setMessages, 
    isLoading = false 
  } = chatHook || {};

  // Debug what we got from useChat
  console.log("useChat hook result:", chatHook);
  console.log("handleInputChange type:", typeof handleInputChange);

  // Load document info and create/resume chat session
  useEffect(() => {
    if (documentId) {
      loadDocumentAndCreateSession();
    }
  }, [documentId]);

  const loadDocumentAndCreateSession = async () => {
    try {
      setLoading(true);
      
      // First, get all documents to find the one we want
      const documentsResponse = await axios.get(`${BACKEND_URL}/documents`);
      const foundDocument = documentsResponse.data.documents.find(
        (doc: Document) => doc.document_id === documentId
      );

      if (!foundDocument) {
        setError("Document not found");
        setLoading(false);
        return;
      }

      setDocument(foundDocument);

      // Check if there are existing sessions for this document
      console.log(`Looking for existing sessions for document: ${foundDocument.document_id}`);
      const existingSessionsResponse = await axios.get(`${BACKEND_URL}/chat/sessions/document/${foundDocument.document_id}`);
      const existingSessions = existingSessionsResponse.data.sessions || [];
      
      console.log(`Found ${existingSessions.length} existing sessions:`, existingSessions);

      let sessionToUse;
      
      if (existingSessions.length > 0) {
        // Prioritize sessions that have messages, then by most recent
        const activeSessions = existingSessions.filter((s: any) => s.is_active !== false);
        const sessionsWithMessages = activeSessions.filter((s: any) => s.messages && s.messages.length > 0);
        
        if (sessionsWithMessages.length > 0) {
          // Use the most recent session that has conversation history
          sessionToUse = sessionsWithMessages[0];
          console.log(`Using existing session with ${sessionToUse.messages.length} messages: ${sessionToUse.session_id}`);
        } else {
          // Use the most recent active session even if empty
          sessionToUse = activeSessions[0] || existingSessions[0];
          console.log(`Using most recent empty session: ${sessionToUse.session_id}`);
        }
      } else {
        // Create a new chat session for this document only if no existing sessions found
        console.log("No existing sessions found, creating new session");
        const sessionResponse = await axios.post(`${BACKEND_URL}/chat/sessions`, {
          document_id: foundDocument.document_id,
          document_name: foundDocument.document_name
        });
        sessionToUse = sessionResponse.data;
        console.log(`Created new session: ${sessionToUse.session_id}`);
      }

      setCurrentSession(sessionToUse);
      
      // Don't set welcome message here - it will be handled by the chat history loading useEffect

      setError("");
    } catch (error) {
      console.error("Failed to load document or create session:", error);
      setError("Failed to load document or create chat session");
    } finally {
      setLoading(false);
    }
  };

  // Start a new chat session for the same document
  const handleNewSession = async () => {
    if (!document) return;
    
    try {
      const response = await axios.post(`${BACKEND_URL}/chat/sessions`, {
        document_id: document.document_id,
        document_name: document.document_name
      });
      
      setCurrentSession(response.data);
      setMessages([]); // Clear messages for new session
      
    } catch (error) {
      console.error("Failed to create new session:", error);
    }
  };

  // Load chat history when session changes
  useEffect(() => {
    const loadChatHistory = async () => {
      if (!currentSession) return;
      
      try {
        console.log(`Loading chat history for session: ${currentSession.session_id}`);
        const response = await axios.get(`${BACKEND_URL}/chat/sessions/${currentSession.session_id}/history`);
        const history = response.data.messages;
        
        console.log(`Loaded ${history.length} messages from history:`, history);
        
        // Convert to format expected by useChat
        const formattedMessages = history.map((msg: ChatMessage) => ({
          id: msg.id,
          role: msg.role,
          content: msg.content,
          createdAt: new Date(msg.timestamp),
          parts: [{ type: 'text' as const, text: msg.content }] // Add parts for useChat compatibility
        }));
        
        console.log("Formatted messages:", formattedMessages);
        
        // Only add the welcome message if there are no existing messages
        if (history.length === 0 && document) {
          const welcomeMessage = {
            id: 'welcome',
            role: 'assistant' as const,
            content: `Hi! I'm ready to help you understand "${document.document_name}". This document has ${document.chunk_count} sections that I can search through. What would you like to know about it?`,
            createdAt: new Date(),
            parts: [{ type: 'text' as const, text: `Hi! I'm ready to help you understand "${document.document_name}". This document has ${document.chunk_count} sections that I can search through. What would you like to know about it?` }]
          };
          setMessages([welcomeMessage]);
        } else {
          setMessages(formattedMessages);
        }
        
      } catch (error) {
        console.error("Failed to load chat history:", error);
        // If loading history fails, show welcome message
        if (document) {
          const welcomeMessage = {
            id: 'welcome',
            role: 'assistant' as const,
            content: `Hi! I'm ready to help you understand "${document.document_name}". This document has ${document.chunk_count} sections that I can search through. What would you like to know about it?`,
            createdAt: new Date(),
            parts: [{ type: 'text' as const, text: `Hi! I'm ready to help you understand "${document.document_name}". This document has ${document.chunk_count} sections that I can search through. What would you like to know about it?` }]
          };
          setMessages([welcomeMessage]);
        }
      }
    };
    
    loadChatHistory();
  }, [currentSession, setMessages, document]);

  // Auto-scroll to bottom when messages change
  useEffect(() => {
    const scrollToBottom = () => {
      messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
    };
    scrollToBottom();
  }, [messages]);

  if (loading) {
    return (
      <main className="max-w-4xl mx-auto p-6">
        <div className="text-center">
          <div className="text-lg">Loading document...</div>
        </div>
      </main>
    );
  }

  if (error) {
    return (
      <main className="max-w-4xl mx-auto p-6">
        <div className="text-center">
          <div className="text-red-600 text-lg mb-4">{error}</div>
          <Link 
            href="/"
            className="bg-blue-500 text-white px-4 py-2 rounded"
          >
            Back to Documents
          </Link>
        </div>
      </main>
    );
  }

  return (
    <main className="max-w-4xl mx-auto p-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">📂 Chat with {document?.document_name}</h1>
        <Link 
          href="/"
          className="bg-gray-500 text-white px-4 py-2 rounded"
        >
          ← Back to Documents
        </Link>
      </div>

      <div className="space-y-2 mb-4 max-h-[500px] overflow-y-auto border p-4 rounded bg-gray-50">
        {messages.length === 0 && (
          <div className="text-gray-500 text-center p-4">
            No messages yet. Start a conversation about this document!
          </div>
        )}
        {messages.map((m) => (
          <div
            key={m.id}
            className={`p-3 rounded-lg ${
              m.role === "user" 
                ? "bg-blue-100 text-blue-800 ml-8" 
                : "bg-green-100 text-green-800 mr-8"
            }`}
          >
            <div className="font-semibold text-sm mb-1">
              {m.role === "user" ? "You" : "Assistant"}
            </div>
            <div className="text-sm leading-relaxed">
              {m.content || (m.parts?.[0]?.type === 'text' ? m.parts[0].text : 'No content')}
            </div>
          </div>
        ))}
        {/* Invisible div to scroll to */}
        <div ref={messagesEndRef} />
      </div>

      <form onSubmit={async (e) => {
        e.preventDefault(); // Prevent default form submission
        
        // Prevent duplicate submissions
        if (isSubmitting) {
          console.log("Already submitting, ignoring duplicate request");
          return;
        }
        
        const messageText = input || manualInput;
        console.log("Form submitted with input:", messageText);
        console.log("Current session:", currentSession);
        console.log("Document ID:", documentId);
        
        if (!messageText?.trim()) {
          console.log("No message to send");
          return;
        }

        setIsSubmitting(true);

        try {
          if (handleSubmit && typeof handleSubmit === 'function') {
            console.log("Using useChat handleSubmit");
            handleSubmit(e);
          } else {
            console.log("useChat handleSubmit not available, using manual submission");
            
            // Add user message immediately to show in chat
            const userMessage = { 
              id: Date.now().toString(), 
              role: 'user', 
              content: messageText, 
              createdAt: new Date(),
              parts: [{ type: 'text' as const, text: messageText }]
            };
            const loadingMessage = { 
              id: (Date.now() + 1).toString(), 
              role: 'assistant', 
              content: '🤔 Thinking...', 
              createdAt: new Date(),
              parts: [{ type: 'text' as const, text: '🤔 Thinking...' }]
            };
            
            if (setMessages && typeof setMessages === 'function') {
              setMessages(prev => [...prev, userMessage, loadingMessage]);
            }
            
            // Clear input immediately
            setManualInput("");
            
            // Manual submission fallback
            const response = await fetch('/api/chat', {
              method: 'POST',
              headers: {
                'Content-Type': 'application/json',
              },
              body: JSON.stringify({
                messages: [
                  { role: 'user', content: messageText }
                ],
                session_id: currentSession?.session_id,
                document_id: documentId
              })
            });
            
            const data = await response.json();
            console.log("Manual submission response:", data);
            
            // Replace loading message with actual response
            if (setMessages && typeof setMessages === 'function') {
              setMessages(prev => prev.map(msg => 
                msg.id === loadingMessage.id 
                  ? { ...msg, content: data.content || data.response || 'Sorry, I encountered an error.' }
                  : msg
              ));
            }
          }
        } catch (error) {
          console.error("Message submission failed:", error);
          // Replace loading message with error
          if (setMessages && typeof setMessages === 'function') {
            setMessages(prev => prev.map(msg => 
              msg.content === '🤔 Thinking...' 
                ? { ...msg, content: '❌ Sorry, I encountered an error. Please try again.' }
                : msg
            ));
          }
        } finally {
          setIsSubmitting(false);
        }
      }} className="flex">
        <input
          className="border flex-1 p-2"
          value={input || manualInput} // Use useChat input or fallback to manual input
          onChange={(e) => {
            console.log("Input changing to:", e.target.value);
            setManualInput(e.target.value); // Always update manual input
            
            if (handleInputChange && typeof handleInputChange === 'function') {
              console.log("Using useChat handleInputChange");
              handleInputChange(e);
            } else {
              console.log("Using manual input state");
            }
          }}
          placeholder="Ask about your document..."
          disabled={isLoading || isSubmitting || !currentSession?.session_id}
        />
        <button 
          className={`px-4 ml-2 text-white font-medium rounded transition-colors ${
            isSubmitting 
              ? "bg-gray-500 cursor-not-allowed" 
              : isLoading || !currentSession?.session_id || !(input?.trim() || manualInput?.trim())
                ? "bg-gray-400 cursor-not-allowed"
                : "bg-blue-500 hover:bg-blue-600"
          }`}
          type="submit"
          disabled={isLoading || isSubmitting || !currentSession?.session_id || !(input?.trim() || manualInput?.trim())}
        >
          {isSubmitting ? (
            <span className="flex items-center">
              <svg className="animate-spin -ml-1 mr-2 h-4 w-4 text-white" xmlns="http://www.w3.org/2000/svg" fill="none" viewBox="0 0 24 24">
                <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4"></circle>
                <path className="opacity-75" fill="currentColor" d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"></path>
              </svg>
              Sending...
            </span>
          ) : isLoading ? (
            "Loading..."
          ) : (
            "Send"
          )}
        </button>
      </form>

      {/* Session info */}
      <div className="mt-4 p-3 bg-gray-100 rounded">
        <div className="text-sm text-gray-600">
          <strong>Document:</strong> {document?.document_name}
        </div>
        <div className="text-sm text-gray-600">
          <strong>Chunks:</strong> {document?.chunk_count}
        </div>
        <div className="text-sm text-gray-600">
          <strong>Session:</strong> {currentSession?.session_id}
        </div>
        <div className="text-sm text-gray-600 mb-2">
          <strong>URL:</strong> /chat/{documentId}
        </div>
        <div className="flex gap-2">
          <button 
            onClick={handleNewSession}
            className="bg-gray-500 text-white px-3 py-1 text-sm rounded"
          >
            Start New Session
          </button>
          <Link
            href="/"
            className="bg-blue-500 text-white px-3 py-1 text-sm rounded inline-block"
          >
            Switch Document
          </Link>
        </div>
      </div>
    </main>
  );
}