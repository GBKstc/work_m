import os
import uuid
import shutil
from datetime import datetime
from typing import Optional, List
from sqlalchemy.orm import Session
from backend.app.models.dataset_models import DataSet
from backend.config.settings import settings


class DataSetService:
    """数据集管理服务"""
    
    # 支持的文件类型
    VALID_FILE_TYPES = ["schedule_input", "vehicle_info", "route_info", "driver_info", "station_info"]
    
    # 支持的文件扩展名
    VALID_EXTENSIONS = [".csv", ".xlsx", ".xls"]
    
    def __init__(self):
        # 确保上传目录存在
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    def save_uploaded_file(
        self, 
        file_content: bytes, 
        original_filename: str, 
        file_type: str
    ) -> str:
        """
        保存上传文件并返回存储路径
        
        Args:
            file_content: 文件内容
            original_filename: 原始文件名
            file_type: 文件类型
            
        Returns:
            存储的相对路径
        """
        # 验证文件类型
        if file_type not in self.VALID_FILE_TYPES:
            raise ValueError(f"Invalid file_type. Must be one of: {self.VALID_FILE_TYPES}")
        
        # 验证文件扩展名
        _, ext = os.path.splitext(original_filename)
        if ext.lower() not in self.VALID_EXTENSIONS:
            raise ValueError(f"Invalid file extension. Must be one of: {self.VALID_EXTENSIONS}")
        
        # 生成版本化文件名: {file_type}_{uuid}_{timestamp}{ext}
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        new_filename = f"{file_type}_{unique_id}_{timestamp}{ext.lower()}"
        
        # 完整路径
        file_path = os.path.join(settings.UPLOAD_DIR, new_filename)
        
        # 写入文件
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # 返回相对路径（相对于 data 目录）
        return os.path.join("uploads", new_filename)
    
    def create_dataset(
        self,
        db: Session,
        name: str,
        file_type: str,
        file_path: str,
        original_filename: str,
        file_size: int,
        description: Optional[str] = None,
        uploaded_by: Optional[str] = None,
        data_date: Optional[str] = None
    ) -> DataSet:
        """
        创建数据集记录
        """
        dataset = DataSet(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            file_type=file_type,
            file_path=file_path,
            original_filename=original_filename,
            file_size=file_size,
            data_date=data_date,
            uploaded_by=uploaded_by
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return dataset
    
    def get_dataset(self, db: Session, dataset_id: str) -> Optional[DataSet]:
        """获取单个数据集"""
        return db.query(DataSet).filter(
            DataSet.id == dataset_id,
            DataSet.is_active == True
        ).first()
    
    def list_datasets(
        self, 
        db: Session, 
        file_type: Optional[str] = None
    ) -> List[DataSet]:
        """列出所有数据集"""
        query = db.query(DataSet).filter(DataSet.is_active == True)
        if file_type:
            query = query.filter(DataSet.file_type == file_type)
        return query.order_by(DataSet.created_at.desc()).all()
    
    def delete_dataset(self, db: Session, dataset_id: str) -> bool:
        """软删除数据集"""
        dataset = db.query(DataSet).filter(DataSet.id == dataset_id).first()
        if dataset:
            dataset.is_active = False
            db.commit()
            return True
        return False
    
    def get_full_path(self, dataset: DataSet) -> str:
        """获取数据集文件的完整路径"""
        return os.path.join(settings.DATA_DIR, dataset.file_path)
    
    def validate_file_exists(self, dataset: DataSet) -> bool:
        """验证数据集文件是否存在"""
        full_path = self.get_full_path(dataset)
        return os.path.exists(full_path)


dataset_service = DataSetService()
