import { NextRequest, NextResponse } from "next/server";
import axios from "axios";

const BACKEND_URL = process.env.BACKEND_URL || "http://127.0.0.1:8000";

export async function POST(req: NextRequest) {
  try {
    const body = await req.json();
    console.log("Chat API received body:", body);
    console.log("Request method:", req.method);
    console.log("Request headers:", req.headers.get('content-type'));
    
    // Extract session_id and messages from useChat format
    const { messages, session_id, document_id } = body;
    
    if (!messages || !Array.isArray(messages)) {
      return NextResponse.json(
        { error: "Messages are required" },
        { status: 400 }
      );
    }
    
    // Get the last user message
    const lastMessage = messages[messages.length - 1];
    
    if (!lastMessage || lastMessage.role !== "user") {
      return NextResponse.json(
        { error: "No user message found" },
        { status: 400 }
      );
    }

    if (!session_id) {
      return NextResponse.json(
        { error: "Session ID is required" },
        { status: 400 }
      );
    }

    console.log("Sending to backend:", {
      session_id,
      message: lastMessage.content,
      document_id
    });

    // Send message to FastAPI backend
    const response = await axios.post(`${BACKEND_URL}/chat/send`, {
      session_id: session_id,
      message: lastMessage.content,
      document_id: document_id
    });

    console.log("Backend response:", response.data);

    return NextResponse.json({
      role: "assistant",
      content: response.data.response
    });

  } catch (error: any) {
    console.error("Chat API error:", error);
    
    if (error.response?.data?.detail) {
      return NextResponse.json(
        { error: error.response.data.detail },
        { status: error.response.status || 500 }
      );
    }
    
    return NextResponse.json(
      { error: "Failed to process chat message" },
      { status: 500 }
    );
  }
}
