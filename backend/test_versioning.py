#!/usr/bin/env python3

import requests
import json
import os

BASE_URL = os.getenv('BACKEND_URL', 'http://127.0.0.1:8000')

def test_document_versioning():
    """Test document versioning functionality"""
    
    print("🧪 Testing Document Versioning System\n")
    
    # 1. Upload first version of document
    print("1️⃣ Uploading first version of document...")
    
    files = {
        'file': ('test_doc.txt', "This is version 1 of the test document. It contains basic content.", 'text/plain')
    }
    
    data = {
        'document_name': 'Test Document',
        'tags': '["test", "version1"]'
    }
    
    response = requests.post(f'{BASE_URL}/documents/upload', files=files, data=data)
    
    if response.status_code == 200:
        v1_data = response.json()
        print(f"✅ Version 1 uploaded: {v1_data['document_id']}")
        base_document_id = v1_data['document_id']  # This will be our base document ID
    else:
        print(f"❌ Failed to upload version 1: {response.text}")
        return
    
    # 2. Upload second version of the same document
    print("\n2️⃣ Uploading second version of the same document...")
    
    files = {
        'file': ('test_doc_v2.txt', "This is version 2 of the test document. It has updated content with more details and improvements.", 'text/plain')
    }
    
    data = {
        'document_name': 'Test Document',
        'tags': '["test", "version2", "improved"]',
        'base_document_id': base_document_id,
        'is_new_version': True
    }
    
    response = requests.post(f'{BASE_URL}/documents/upload', files=files, data=data)
    
    if response.status_code == 200:
        v2_data = response.json()
        print(f"✅ Version 2 uploaded: {v2_data['document_id']}")
    else:
        print(f"❌ Failed to upload version 2: {response.text}")
        return
    
    # 3. Upload third version
    print("\n3️⃣ Uploading third version...")
    
    files = {
        'file': ('test_doc_v3.txt', "This is version 3 of the test document. It includes final revisions, additional sections, and complete information.", 'text/plain')
    }
    
    data = {
        'document_name': 'Test Document',
        'tags': '["test", "version3", "final"]',
        'base_document_id': base_document_id,
        'is_new_version': True
    }
    
    response = requests.post(f'{BASE_URL}/documents/upload', files=files, data=data)
    
    if response.status_code == 200:
        v3_data = response.json()
        print(f"✅ Version 3 uploaded: {v3_data['document_id']}")
    else:
        print(f"❌ Failed to upload version 3: {response.text}")
        return
    
    # 4. List all documents (should show only latest versions)
    print("\n4️⃣ Listing all documents...")
    
    response = requests.get(f'{BASE_URL}/documents/list')
    
    if response.status_code == 200:
        documents = response.json()['documents']
        print(f"✅ Found {len(documents)} base documents:")
        for doc in documents:
            print(f"  📄 {doc['document_name']} (v{doc['version']}) - {doc['document_id']}")
    else:
        print(f"❌ Failed to list documents: {response.text}")
    
    # 5. Get all versions of the test document
    print(f"\n5️⃣ Getting all versions of base document {base_document_id}...")
    
    response = requests.get(f'{BASE_URL}/documents/{base_document_id}/versions')
    
    if response.status_code == 200:
        versions = response.json()['versions']
        print(f"✅ Found {len(versions)} versions:")
        for version in versions:
            latest_marker = " (LATEST)" if version['is_latest_version'] else ""
            print(f"  📝 Version {version['version']}: {version['document_id']}{latest_marker}")
            print(f"      Chunks: {version['chunk_count']}, Tags: {version['tags']}")
    else:
        print(f"❌ Failed to get versions: {response.text}")
    
    # 6. Get latest version
    print(f"\n6️⃣ Getting latest version of {base_document_id}...")
    
    response = requests.get(f'{BASE_URL}/documents/{base_document_id}/latest')
    
    if response.status_code == 200:
        latest = response.json()['latest_version']
        print(f"✅ Latest version: v{latest['version']} ({latest['document_id']})")
    else:
        print(f"❌ Failed to get latest version: {response.text}")
    
    # 7. Test search to see if it finds content from latest version
    print("\n7️⃣ Testing search functionality...")
    
    response = requests.get(f'{BASE_URL}/documents/search?query=final revisions&top_k=3')
    
    if response.status_code == 200:
        results = response.json()['results']
        print(f"✅ Search found {len(results)} results:")
        for i, result in enumerate(results):
            print(f"  {i+1}. Score: {result['score']:.3f}")
            print(f"     Document: {result['metadata']['document_name']} v{result['metadata'].get('version', 'N/A')}")
            print(f"     Content: {result['content'][:100]}...")
    else:
        print(f"❌ Search failed: {response.text}")
    
    print(f"\n🎉 Document versioning test completed!")

if __name__ == "__main__":
    test_document_versioning()