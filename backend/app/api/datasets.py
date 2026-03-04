import os
from typing import List, Optional
from fastapi import APIRouter, HTTPException, UploadFile, File, Form, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.app.db import SessionLocal
from backend.app.services.dataset_service import dataset_service
from backend.app.models.dataset_models import DataSet


router = APIRouter()


# Pydantic schemas
class DataSetResponse(BaseModel):
    id: str
    name: str
    description: Optional[str]
    file_type: str
    file_path: str
    original_filename: str
    file_size: Optional[int]
    data_date: Optional[str]  # 数据日期 YYYY-MM-DD
    version: int
    is_active: bool
    created_at: str
    uploaded_by: Optional[str]
    
    class Config:
        from_attributes = True


class DataSetListResponse(BaseModel):
    datasets: List[DataSetResponse]
    total: int


# Dependency
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/datasets", response_model=DataSetListResponse)
async def list_datasets(
    file_type: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """
    列出所有数据集
    可选按 file_type 过滤
    """
    datasets = dataset_service.list_datasets(db, file_type)
    return DataSetListResponse(
        datasets=[
            DataSetResponse(
                id=d.id,
                name=d.name,
                description=d.description,
                file_type=d.file_type,
                file_path=d.file_path,
                original_filename=d.original_filename,
                file_size=d.file_size,
                data_date=d.data_date,
                version=d.version,
                is_active=d.is_active,
                created_at=d.created_at.isoformat() if d.created_at else "",
                uploaded_by=d.uploaded_by
            )
            for d in datasets
        ],
        total=len(datasets)
    )


@router.get("/datasets/{dataset_id}", response_model=DataSetResponse)
async def get_dataset(dataset_id: str, db: Session = Depends(get_db)):
    """
    获取单个数据集详情
    """
    dataset = dataset_service.get_dataset(db, dataset_id)
    if not dataset:
        raise HTTPException(status_code=404, detail="DataSet not found")
    
    return DataSetResponse(
        id=dataset.id,
        name=dataset.name,
        description=dataset.description,
        file_type=dataset.file_type,
        file_path=dataset.file_path,
        original_filename=dataset.original_filename,
        file_size=dataset.file_size,
        data_date=dataset.data_date,
        version=dataset.version,
        is_active=dataset.is_active,
        created_at=dataset.created_at.isoformat() if dataset.created_at else "",
        uploaded_by=dataset.uploaded_by
    )


@router.post("/datasets/upload", response_model=DataSetResponse)
async def upload_dataset(
    file: UploadFile = File(...),
    name: str = Form(...),
    file_type: str = Form(...),
    description: Optional[str] = Form(None),
    data_date: Optional[str] = Form(None),  # 数据日期
    db: Session = Depends(get_db)
):
    """
    上传数据文件并创建数据集
    
    - file: 上传的文件 (支持 .csv, .xlsx, .xls)
    - name: 数据集名称
    - file_type: 文件类型 (ticket_data, pax_15min, operation_detail, schedule_plan, schedule_input, route_info, vehicle_info, station_info, driver_info, depot_info)
    - description: 可选描述
    """
    try:
        # 读取文件内容
        file_content = await file.read()
        file_size = len(file_content)
        
        # 保存文件
        stored_path = dataset_service.save_uploaded_file(
            file_content=file_content,
            original_filename=file.filename,
            file_type=file_type
        )
        
        # 创建数据库记录
        dataset = dataset_service.create_dataset(
            db=db,
            name=name,
            file_type=file_type,
            file_path=stored_path,
            original_filename=file.filename,
            file_size=file_size,
            description=description,
            data_date=data_date
        )

        if file_type in dataset_service.SYNCABLE_FILE_TYPES:
            dataset_service.sync_dataset_to_master(db, dataset)
        
        return DataSetResponse(
            id=dataset.id,
            name=dataset.name,
            description=dataset.description,
            file_type=dataset.file_type,
            file_path=dataset.file_path,
            original_filename=dataset.original_filename,
            file_size=dataset.file_size,
            data_date=dataset.data_date,
            version=dataset.version,
            is_active=dataset.is_active,
            created_at=dataset.created_at.isoformat() if dataset.created_at else "",
            uploaded_by=dataset.uploaded_by
        )
        
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to upload file: {str(e)}")


@router.delete("/datasets/{dataset_id}")
async def delete_dataset(dataset_id: str, db: Session = Depends(get_db)):
    """
    软删除数据集 (标记为 is_active=False)
    """
    success = dataset_service.delete_dataset(db, dataset_id)
    if not success:
        raise HTTPException(status_code=404, detail="DataSet not found")
    return {"message": "DataSet deleted successfully", "id": dataset_id}
