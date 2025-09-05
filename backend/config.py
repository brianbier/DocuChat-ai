from pydantic_settings import BaseSettings
from pydantic import ConfigDict
from typing import Optional, List

class Settings(BaseSettings):
    model_config = ConfigDict(
        env_file=".env",
        case_sensitive=False,
        extra='ignore'  # This allows extra fields and ignores them
    )
    
    # API Keys (make them optional with defaults)
    openai_api_key: Optional[str] = None
    pinecone_api_key: Optional[str] = None
    
    # watsonx Configuration (make them optional with defaults)
    watsonx_api_key: Optional[str] = None
    watsonx_project_id: Optional[str] = None
    watsonx_url: str = "https://us-south.ml.cloud.ibm.com"
    
    # Pinecone Configuration
    pinecone_index_name: str = "docuchat-index"
    pinecone_environment: str = "us-east-1-aws"
    
    # AI Model Configuration
    embedding_model: str = "text-embedding-ada-002"  # Still use OpenAI for embeddings
    chat_model: str = "ibm/granite-13b-chat-v2"  # watsonx model
    
    # watsonx Generation Parameters
    max_tokens: int = 1000
    temperature: float = 0.7
    top_p: float = 0.9
    top_k: int = 50
    
    # Document Processing
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    # Server Configuration
    debug: bool = False
    cors_origins: List[str] = ["*"]
    backend_url: str = "http://127.0.0.1:8000"
    backend_port: int = 8000
    
    # MongoDB Configuration
    mongodb_url: str = "mongodb+srv://<user>:<password>@<database_name>.n4qgmqm.mongodb.net/"
    mongodb_database: str = "docuChat"

settings = Settings()