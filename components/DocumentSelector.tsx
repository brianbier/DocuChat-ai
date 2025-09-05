"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import axios from "axios";

interface Document {
  document_id: string;
  document_name: string;
  upload_date: string;
  chunk_count: number;
}

interface DocumentSelectorProps {
  onUploadNew: () => void;
}

const BACKEND_URL = process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000";

export default function DocumentSelector({ onUploadNew }: DocumentSelectorProps) {
  const router = useRouter();
  const [documents, setDocuments] = useState<Document[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string>("");

  useEffect(() => {
    fetchDocuments();
  }, []);

  const fetchDocuments = async () => {
    try {
      setLoading(true);
      const response = await axios.get(`${BACKEND_URL}/documents`);
      setDocuments(response.data.documents);
      setError("");
    } catch (error) {
      console.error("Failed to fetch documents:", error);
      setError("Failed to load documents");
    } finally {
      setLoading(false);
    }
  };

  const formatDate = (dateString: string) => {
    if (!dateString) return "Unknown date";
    try {
      return new Date(dateString).toLocaleDateString();
    } catch {
      return dateString;
    }
  };

  const handleDocumentSelect = (documentId: string) => {
    router.push(`/chat/${encodeURIComponent(documentId)}`);
  };

  if (loading) {
    return (
      <div className="p-6 text-center">
        <div className="text-lg">Loading your documents...</div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="p-6">
        <div className="text-red-600 mb-4">{error}</div>
        <button 
          onClick={fetchDocuments}
          className="bg-blue-500 text-white px-4 py-2 rounded mr-2"
        >
          Retry
        </button>
        <button 
          onClick={onUploadNew}
          className="bg-green-500 text-white px-4 py-2 rounded"
        >
          Upload New Document
        </button>
      </div>
    );
  }

  if (documents.length === 0) {
    return (
      <div className="p-6 text-center">
        <div className="text-lg mb-4">No documents uploaded yet</div>
        <p className="text-gray-600 mb-6">Upload your first document to start chatting!</p>
        <button 
          onClick={onUploadNew}
          className="bg-blue-500 text-white px-6 py-3 rounded-lg text-lg"
        >
          Upload Document
        </button>
      </div>
    );
  }

  return (
    <div className="p-6">
      <div className="flex justify-between items-center mb-6">
        <h2 className="text-xl font-bold">Select a Document to Chat With</h2>
        <button 
          onClick={onUploadNew}
          className="bg-green-500 text-white px-4 py-2 rounded"
        >
          Upload New Document
        </button>
      </div>

      <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
        {documents.map((doc) => (
          <div 
            key={doc.document_id}
            className="border border-gray-200 rounded-lg p-4 hover:shadow-lg transition-shadow cursor-pointer"
            onClick={() => handleDocumentSelect(doc.document_id)}
          >
            <div className="font-semibold text-lg mb-2 text-blue-600">
              {doc.document_name}
            </div>
            <div className="text-sm text-gray-600 mb-1">
              <strong>Chunks:</strong> {doc.chunk_count}
            </div>
            <div className="text-sm text-gray-600">
              <strong>Uploaded:</strong> {formatDate(doc.upload_date)}
            </div>
            <div className="mt-3">
              <button 
                className="bg-blue-500 text-white px-4 py-2 rounded text-sm w-full hover:bg-blue-600"
                onClick={(e) => {
                  e.stopPropagation();
                  handleDocumentSelect(doc.document_id);
                }}
              >
                Start Chatting
              </button>
            </div>
          </div>
        ))}
      </div>

      <div className="mt-6 text-center text-gray-500">
        Click on any document to start or resume your conversation
      </div>
    </div>
  );
}