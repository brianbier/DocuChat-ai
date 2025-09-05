"use client";

import { useState } from "react";
import axios from "axios";

export default function FileUploader({ 
  onUpload 
}: { 
  onUpload: (documentId: string, documentName: string) => void 
}) {
  const [file, setFile] = useState<File | null>(null);
  const [docName, setDocName] = useState("MyDoc");
  const [version, setVersion] = useState("v1");
  const [loading, setLoading] = useState(false);
  const [loadingMessage, setLoadingMessage] = useState("Uploading...");

  const handleUpload = async () => {
    if (!file) return;
    setLoading(true);
    setLoadingMessage("Uploading and processing...");

    try {
      const formData = new FormData();
      formData.append("file", file);
      formData.append("document_name", docName);
      formData.append("tags", "[]");

      const response = await axios.post(`${process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000"}/documents/upload`, formData, {
        headers: { "Content-Type": "multipart/form-data" }
      });

      setLoadingMessage("Verifying document availability...");
      
      // Wait for document to be available in the system before navigating
      const documentId = response.data.document_id;
      let attempts = 0;
      const maxAttempts = 10;
      const delay = 1000; // 1 second between attempts

      while (attempts < maxAttempts) {
        try {
          // Check if document is available in the system
          const documentsResponse = await axios.get(`${process.env.NEXT_PUBLIC_BACKEND_URL || "http://127.0.0.1:8000"}/documents`);
          const foundDocument = documentsResponse.data.documents.find(
            (doc: any) => doc.document_id === documentId
          );

          if (foundDocument) {
            setLoading(false);
            setLoadingMessage("Uploading...");
            
            // Pass document details to parent
            onUpload(response.data.document_id, docName);
            
            // Reset form
            setFile(null);
            setDocName("MyDoc");
            setVersion("v1");
            return;
          }

          // Wait before next attempt
          await new Promise(resolve => setTimeout(resolve, delay));
          attempts++;
          setLoadingMessage(`Verifying document availability... (${attempts}/${maxAttempts})`);
        } catch (checkError) {
          console.warn(`Attempt ${attempts + 1} failed to verify document:`, checkError);
          attempts++;
          await new Promise(resolve => setTimeout(resolve, delay));
        }
      }

      // If we reach here, document verification failed but upload succeeded
      console.warn("Document upload completed but verification timed out. Proceeding anyway.");
      setLoading(false);
      setLoadingMessage("Uploading...");
      onUpload(response.data.document_id, docName);
      
      // Reset form
      setFile(null);
      setDocName("MyDoc");
      setVersion("v1");
      
    } catch (error) {
      console.error("Upload error:", error);
      setLoading(false);
      setLoadingMessage("Uploading Failed...");
    }
  };

  return (
    <div className="p-4 border rounded mb-4">
      <input type="file" onChange={(e) => setFile(e.target.files?.[0] || null)} />
      <input
        type="text"
        placeholder="Document Name"
        value={docName}
        onChange={(e) => setDocName(e.target.value)}
        className="border p-1 ml-2"
      />
      <input
        type="text"
        placeholder="Version (e.g. v1)"
        value={version}
        onChange={(e) => setVersion(e.target.value)}
        className="border p-1 ml-2"
      />
      <button
        onClick={handleUpload}
        disabled={!file || loading}
        className="bg-blue-500 text-white px-4 py-1 ml-2"
      >
        {loading ? loadingMessage : "Upload"}
      </button>
    </div>
  );
}
