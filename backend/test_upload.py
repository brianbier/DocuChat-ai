#!/usr/bin/env python3

import requests
import io
import os

def test_document_upload():
    """Test document upload endpoint"""
    
    # Create a simple text file to upload
    test_content = "This is a test document for uploading to the RAG system."
    file_obj = io.StringIO(test_content)
    
    # Prepare the upload data
    files = {
        'file': ('test.txt', test_content, 'text/plain')
    }
    
    data = {
        'document_name': 'Test Document',
        'tags': '["test", "demo"]'
    }
    
    try:
        # Make the request
        backend_url = os.getenv('BACKEND_URL', 'http://127.0.0.1:8000')
        response = requests.post(
            f'{backend_url}/documents/upload',
            files=files,
            data=data,
            timeout=30
        )
        
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ Upload successful!")
        else:
            print("❌ Upload failed!")
            
    except Exception as e:
        print(f"❌ Error making request: {e}")

if __name__ == "__main__":
    test_document_upload()