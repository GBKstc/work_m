import os
from fastapi import APIRouter, HTTPException
from typing import List, Dict, Any
from backend.config.settings import settings

router = APIRouter()

@router.get("/files", response_model=List[Dict[str, Any]])
async def list_files(directory: str = "data"):
    """
    List files in the specified directory (data or output).
    """
    if directory not in ["data", "output"]:
        raise HTTPException(status_code=400, detail="Invalid directory. Must be 'data' or 'output'.")
    
    target_dir = settings.DATA_DIR if directory == "data" else settings.OUTPUT_DIR
    
    if not os.path.exists(target_dir):
        return []
        
    results = []
    for root, dirs, files in os.walk(target_dir):
        for name in files:
            # Create relative path from the target_dir
            full_path = os.path.join(root, name)
            rel_path = os.path.relpath(full_path, target_dir)
            results.append({
                "name": name,
                "path": rel_path, # Client should use this path to request file content if needed
                "type": "file",
                "size": os.path.getsize(full_path)
            })
    return results

