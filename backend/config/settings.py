import os
from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    PROJECT_NAME: str = "Bus Scheduling System"
    # Allow overriding via env var, default to local sqlite file
    # Use absolute path to avoid ambiguity between script and server execution contexts
    DATABASE_URL: str = f"sqlite:///{os.path.abspath('backend/data/scheduling.db')}"
    
    # Path settings (relative to project root)
    DATA_DIR: str = os.path.abspath("data")
    UPLOAD_DIR: str = os.path.abspath("data/uploads")  # 数据文件上传目录
    OUTPUT_DIR: str = os.path.abspath("output")
    SOLVER_DIR: str = os.path.abspath("solver")
    
    class Config:
        env_file = ".env"

settings = Settings()
