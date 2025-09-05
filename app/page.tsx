"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";

import FileUploader from "../components/FileUploader";
import DocumentSelector from "../components/DocumentSelector";

export default function Home() {
  const router = useRouter();
  const [viewMode, setViewMode] = useState<"selector" | "upload">("selector");

  // Handle document upload and redirect to chat
  const handleDocumentUpload = (docId: string, docName: string) => {
    // Redirect to the chat page for this document
    router.push(`/chat/${encodeURIComponent(docId)}`);
  };

  // Show upload form
  const handleShowUpload = () => {
    setViewMode("upload");
  };

  return (
    <main className="max-w-4xl mx-auto p-6">
      <div className="flex justify-between items-center mb-6">
        <h1 className="text-2xl font-bold">📂 AI DocuChat</h1>
      </div>

      {viewMode === "selector" && (
        <DocumentSelector 
          onUploadNew={handleShowUpload}
        />
      )}

      {viewMode === "upload" && (
        <div>
          <div className="flex justify-between items-center mb-4">
            <h2 className="text-xl font-semibold">Upload New Document</h2>
            <button 
              onClick={() => setViewMode("selector")}
              className="bg-gray-500 text-white px-4 py-2 rounded"
            >
              ← Back to Documents
            </button>
          </div>
          <FileUploader onUpload={handleDocumentUpload} />
        </div>
      )}
    </main>
  );
}