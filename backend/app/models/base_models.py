import uuid
import datetime
from sqlalchemy import Column, String, Integer, Float, Boolean, DateTime, ForeignKey, Text, Time
from sqlalchemy.orm import relationship
from backend.app.db import Base


class Route(Base):
    """线路信息模型"""
    __tablename__ = "routes"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    route_no = Column(String, nullable=False, unique=True, index=True)  # 线路号: 101路, X1路
    route_name = Column(String, nullable=True)  # 线路名称
    company = Column(String, nullable=True)  # 所属公司
    fleet = Column(String, nullable=True)  # 所属车队
    
    # 线路属性
    route_type = Column(String, nullable=True)  # 类型: 常规线路, 快线, 专线等
    total_length = Column(Float, nullable=True)  # 线路长度(km)
    total_stations = Column(Integer, nullable=True)  # 站点数量
    
    # 运营参数
    first_departure = Column(String, nullable=True)  # 首班时间
    last_departure = Column(String, nullable=True)  # 末班时间
    peak_interval = Column(Integer, nullable=True)  # 高峰间隔(分钟)
    offpeak_interval = Column(Integer, nullable=True)  # 平峰间隔(分钟)
    
    # 新增字段 (2025-03-19 Excel)
    line_status = Column(String, nullable=True)  # 线路状态
    start_station = Column(String, nullable=True)  # 上行起点
    end_station = Column(String, nullable=True)  # 上行终点
    down_length = Column(Float, nullable=True)  # 下行里程
    upstream_length = Column(Float, nullable=True) # 上行里程 (Using this or total_length? Let's use specific)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    # Relationships
    stations = relationship("Station", back_populates="route", cascade="all, delete-orphan")
    departures = relationship("Departure", back_populates="route", cascade="all, delete-orphan")
    vehicles = relationship("Vehicle", back_populates="route")


class Station(Base):
    """站点信息模型"""
    __tablename__ = "stations"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    route_id = Column(String, ForeignKey("routes.id"), nullable=False)
    
    station_name = Column(String, nullable=False)  # 站点名称
    station_order = Column(Integer, nullable=False)  # 站序
    direction = Column(String, nullable=True)  # 方向: 上行/下行
    
    # 地理位置
    longitude = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    
    is_terminal = Column(Boolean, default=False)  # 是否首末站
    
    route = relationship("Route", back_populates="stations")


class Vehicle(Base):
    """车辆信息模型"""
    __tablename__ = "vehicles"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    vehicle_no = Column(String, nullable=False, unique=True, index=True)  # 自编号 (Self ID)
    plate_no = Column(String, nullable=True)  # 车牌号 (Plate No)
    
    route_id = Column(String, ForeignKey("routes.id"), nullable=True)  # 当前运营线路
    company = Column(String, nullable=True)  # 所属公司
    fleet = Column(String, nullable=True)  # 所属车队
    depot = Column(String, nullable=True)  # 所属场站 (Name)
    
    # 车辆属性
    vehicle_type = Column(String, nullable=True)  # 车型
    brand = Column(String, nullable=True)  # 品牌
    model = Column(String, nullable=True)  # 型号
    fuel_type = Column(String, nullable=True)  # 能源类型: 纯电动, 混合动力, 柴油
    seat_count = Column(Integer, nullable=True)  # 座位数
    capacity = Column(Integer, nullable=True)  # 载客量
    
    # 状态
    status = Column(String, default="available")  # available, operating, maintenance, fault
    purchase_date = Column(DateTime, nullable=True)  # 购置日期
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    route = relationship("Route", back_populates="vehicles")


class Departure(Base):
    """发车班次模型"""
    __tablename__ = "departures"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    route_id = Column(String, ForeignKey("routes.id"), nullable=False)
    
    # 班次信息
    departure_time = Column(String, nullable=False)  # 发车时间 HH:MM
    direction = Column(String, nullable=True)  # 方向: 上行/下行
    day_type = Column(String, nullable=True)  # 工作日/周末/节假日
    
    # 班次类型
    shift_type = Column(String, nullable=True)  # 高峰/平峰
    run_no = Column(Integer, nullable=True)  # 趟次号
    
    # 关联信息
    vehicle_id = Column(String, ForeignKey("vehicles.id"), nullable=True)
    driver_id = Column(String, nullable=True)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    
    route = relationship("Route", back_populates="departures")


class Driver(Base):
    """驾驶员信息模型"""
    __tablename__ = "drivers"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False)  # 姓名
    employee_id = Column(String, nullable=False, unique=True, index=True)  # 工号
    phone = Column(String, nullable=True)  # 联系电话
    license_number = Column(String, nullable=True)  # 驾驶证号
    
    company = Column(String, nullable=True)  # 所属公司
    fleet = Column(String, nullable=True)  # 所属车队
    
    status = Column(String, default="available")  # available, on_duty, leave
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class Depot(Base):
    """场站信息模型"""
    __tablename__ = "depots"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String, nullable=False, unique=True)  # 场站名称
    address = Column(String, nullable=True)  # 地址
    
    longitude = Column(Float, nullable=True)
    latitude = Column(Float, nullable=True)
    
    capacity = Column(Integer, nullable=True)  # 停车能力
    
    company = Column(String, nullable=True)  # 所属公司
    service_routes = Column(Text, nullable=True)  # 服务线路 (多个线路名称)
    
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)



class PassengerFlowSummary(Base):
    """客流汇总数据模型 - 由外部脚本计算后导入"""
    __tablename__ = "passenger_flow_summary"
    
    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    route_id = Column(String, ForeignKey("routes.id"), nullable=True)
    
    # 时间维度
    data_date = Column(String, nullable=False)  # 日期 YYYY-MM-DD
    time_slot = Column(String, nullable=True)   # 时段 HH:MM
    
    # 客流数据
    passenger_count = Column(Integer, default=0)  # 客流量
    supply_count = Column(Integer, default=0)     # 供给量 (总核定载客人数)
    trip_count = Column(Integer, default=0)       # 发车趟次
    direction = Column(String, nullable=True)     # 上行/下行
    
    # 元数据
    data_source = Column(String, nullable=True)   # 数据来源文件
    created_at = Column(DateTime, default=datetime.datetime.utcnow)


class PunctualitySummary(Base):
    __tablename__ = "punctuality_summary"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    total_trips = Column(Integer)
    on_time_trips = Column(Integer)
    punctuality_rate = Column(Float)  # Percentage, e.g., 95.5
    status = Column(String, default="completed")
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class StandbySummary(Base):
    __tablename__ = "standby_summary"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    
    vehicle_count = Column(Integer)         # 当日出车数
    avg_wait_time = Column(Float)           # 平均待班时间 (分钟)
    avg_work_time = Column(Float)           # 平均工作时间 (分钟)
    avg_wait_ratio = Column(Float)          # 平均待班占比 (0.0 - 1.0)
    max_wait_time = Column(Float)           # 最长待班 (分钟)
    min_wait_time = Column(Float)           # 最短待班 (分钟)
    
    status = Column(String, default="completed")
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class DeadheadSummary(Base):
    __tablename__ = "deadhead_summary"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    
    vehicle_count = Column(Integer)         # 当日有空驶的车辆数
    total_deadhead_trips = Column(Integer)  # 总空驶趟次
    
    avg_deadhead_time = Column(Float)       # 平均空驶时间/车 (分钟)
    avg_deadhead_distance = Column(Float)   # 平均空驶距离/车 (km)
    
    total_deadhead_time = Column(Float)     # 总空驶时间 (分钟)
    total_deadhead_distance = Column(Float) # 总空驶距离 (km)
    
    max_deadhead_time = Column(Float)       # 最长单车平均空驶时间 (分钟)
    min_deadhead_time = Column(Float)       # 最短单车平均空驶时间 (分钟)
    
    status = Column(String, default="completed")
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class TravelSummary(Base):
    __tablename__ = "travel_summary"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    
    vehicle_count = Column(Integer)         # 当日运营车辆数
    total_travel_trips = Column(Integer)    # 总行程趟次
    
    avg_travel_time = Column(Float)         # 平均行程时间/车 (分钟)
    avg_travel_distance = Column(Float)     # 平均行程距离/车 (km)
    
    total_travel_time = Column(Float)       # 总行程时间 (分钟)
    total_travel_distance = Column(Float)   # 总行程距离 (km)
    
    max_travel_time = Column(Float)         # 最长单车平均行程时间
    min_travel_time = Column(Float)         # 最短单车平均行程时间
    
    status = Column(String, default="completed")
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class DriverTimeSummary(Base):
    __tablename__ = "driver_time_summary"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    
    driver_count = Column(Integer)          # 驾驶员数量
    avg_work_time = Column(Float)           # 平均扶轮时间 (分钟)
    
    # Boxplot Statistics (Minutes)
    min_work_time = Column(Float)
    q1_work_time = Column(Float)
    median_work_time = Column(Float)
    q3_work_time = Column(Float)
    max_work_time = Column(Float)
    
    status = Column(String, default="completed")
    data_source = Column(String, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class OptimizationResult(Base):
    __tablename__ = "optimization_result"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    data_date = Column(String, index=True)  # YYYY-MM-DD
    
    # Input Metrics
    current_vehicle_count = Column(Integer)  # 当前配车数
    current_headway = Column(Float)          # 当前平均间隔 (分)
    peak_load_factor = Column(Float)         # 高峰满载率 (0-1)
    avg_daily_pax = Column(Float)            # 日均客流 (Proxy for Revenue)
    
    # Calculated Metrics
    elasticity_coef = Column(Float)          # 弹性系数
    h_value = Column(Float)                  # H值
    w_value = Column(Float)                  # W值
    marginal_benefit = Column(Float)         # 边际收益
    
    suggestion = Column(String)              # 建议
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)

class SupplyDemandAnalysis(Base):
    """线路供需匹配分析结果 (时刻表用)"""
    __tablename__ = "supply_demand_analysis"

    id = Column(Integer, primary_key=True, index=True)
    route_no = Column(String, index=True)
    direction = Column(String)               # 上行/下行
    day_type = Column(String)                # 工作日/周末/全周
    
    peak_start_time = Column(String)         # 高峰时段开始时间
    peak_end_time = Column(String)           # 高峰时段结束时间
    peak_load_factor = Column(Float)         # 高峰时段满载率
    supply_demand_gap = Column(Float)        # 供需缺口
    
    pax_volume = Column(Float)               # 高峰时段客流量
    supply_volume = Column(Float)            # 高峰时段供给量
    
    created_at = Column(DateTime, default=datetime.datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.datetime.utcnow, onupdate=datetime.datetime.utcnow)
