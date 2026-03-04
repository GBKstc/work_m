import uuid
import datetime
from sqlalchemy import Column, Integer, String, Boolean, DateTime, ForeignKey, Enum, Text
from sqlalchemy.orm import relationship
from backend.app.db import Base
import enum

class PlanType(str, enum.Enum):
    ALGO_GENERATED = "ALGO_GENERATED"
    MANUAL_DRAFT = "MANUAL_DRAFT"
    PUBLISHED = "PUBLISHED"

class PlanStatus(str, enum.Enum):
    EDITING = "EDITING"
    LOCKED = "LOCKED"
    ARCHIVED = "ARCHIVED"
    PUBLISHED = "PUBLISHED"

class TaskType(str, enum.Enum):
    RUN = "RUN"
    DEADHEAD = "DEADHEAD"
    REST = "REST"
    CHARGE = "CHARGE"

class Plan(Base):
    __tablename__ = "plans"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, index=True)
    type = Column(String, default=PlanType.ALGO_GENERATED) # Enum stored as string for compatibility
    parent_id = Column(String, ForeignKey("plans.id"), nullable=True)
    data_set_id = Column(String, ForeignKey("datasets.id"), nullable=True)  # 关联数据集版本
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
    status = Column(String, default=PlanStatus.EDITING)
    version = Column(Integer, default=1) # Optimistic locking
    metadata_json = Column(Text, nullable=True) # Renamed from metadata to avoid conflict

    # Relationships - self-referential for plan versioning
    children = relationship("Plan", backref="parent", remote_side=[id])
    tasks = relationship("ScheduleTask", back_populates="plan", cascade="all, delete-orphan")
    data_set = relationship("DataSet")  # 数据集关联

class ScheduleTask(Base):
    __tablename__ = "schedule_tasks"

    id = Column(Integer, primary_key=True, index=True)
    plan_id = Column(String, ForeignKey("plans.id"))
    
    line_no = Column(String, index=True)
    vehicle_id = Column(String, index=True)
    driver_id = Column(String, nullable=True)
    task_type = Column(String, default=TaskType.RUN)
    
    start_time = Column(DateTime)
    end_time = Column(DateTime)
    
    start_station = Column(String, nullable=True)
    end_station = Column(String, nullable=True)
    
    is_locked = Column(Boolean, default=False)
    version = Column(Integer, default=1) # Optimistic locking for tasks

    plan = relationship("Plan", back_populates="tasks")
