import uuid
import datetime
from sqlalchemy import Column, String, Integer, Boolean, DateTime, Text
from backend.app.db import Base


class DataSet(Base):
    """数据集元数据模型，用于管理上传的数据文件版本"""
    __tablename__ = "datasets"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False, index=True)
    description = Column(Text, nullable=True)
    
    # 文件信息
    file_type = Column(String, nullable=False)  # "schedule_input", "vehicle_info", "route_info"
    file_path = Column(String, nullable=False)  # 存储的相对路径
    original_filename = Column(String, nullable=False)  # 原始文件名
    file_size = Column(Integer, nullable=True)  # 文件大小(bytes)
    
    # 数据日期 (由用户手动输入)
    data_date = Column(String, nullable=True)  # 格式: YYYY-MM-DD
    
    # 版本控制
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)  # 软删除标记
    
    # 审计字段
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    uploaded_by = Column(String, nullable=True)

