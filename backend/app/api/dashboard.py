"""
Dashboard API - 提供仪表盘 KPI 和统计数据
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional
import re

from backend.app.db import SessionLocal
from backend.app.models.base_models import Route, Station, Vehicle, Departure
from backend.app.models.dataset_models import DataSet


router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def extract_date_from_filename(filename: str) -> Optional[str]:
    """从文件名中提取日期，如 '集团车辆台账20251203.xlsx' -> '2025-12-03'"""
    # Pattern: YYYYMMDD
    match = re.search(r'(\d{4})(\d{2})(\d{2})', filename)
    if match:
        return f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
    
    # Pattern: YYYY年M月D日
    match = re.search(r'(\d{4})年(\d{1,2})月(\d{1,2})日', filename)
    if match:
        return f"{match.group(1)}-{match.group(2).zfill(2)}-{match.group(3).zfill(2)}"
    
    return None





async def get_punctuality_rate(db: Session):
    """
    获取准点率数据
    返回:
    - 数值: 如果有已完成的计算结果
    - "缺少数据": 如果没有任何准点率记录
    - "计算中": 如果有正在计算的记录
    """
    from backend.app.models.base_models import PunctualitySummary
    
    # 检查是否有任何准点率数据
    total_count = db.query(func.count(PunctualitySummary.id)).scalar() or 0
    
    if total_count == 0:
        return "缺少数据"
    
    # 检查是否有正在计算的记录
    calculating_count = db.query(func.count(PunctualitySummary.id)).filter(
        PunctualitySummary.status == "calculating"
    ).scalar() or 0
    
    if calculating_count > 0:
        return "计算中"
    
    # 计算所有已完成记录的加权平均准点率
    completed_records = db.query(PunctualitySummary).filter(
        PunctualitySummary.status == "completed"
    ).all()
    
    if not completed_records:
        return "缺少数据"
    
    total_trips = sum(r.total_trips for r in completed_records)
    on_time_trips = sum(r.on_time_trips for r in completed_records)
    
    if total_trips > 0:
        avg_rate = round((on_time_trips / total_trips) * 100, 2)
        return avg_rate
    
    return "缺少数据"


@router.get("/dashboard/kpi")
async def get_dashboard_kpi(db: Session = Depends(get_db)):
    """
    获取仪表盘 KPI 数据
    返回车辆状态、班次数量、准点率等，以及数据日期范围
    """
    # 统计车辆
    total_vehicles = db.query(func.count(Vehicle.id)).filter(Vehicle.is_active == True).scalar() or 0
    operating_vehicles = db.query(func.count(Vehicle.id)).filter(
        Vehicle.is_active == True,
        Vehicle.status == "operating"
    ).scalar() or 0
    available_vehicles = db.query(func.count(Vehicle.id)).filter(
        Vehicle.is_active == True,
        Vehicle.status == "available"
    ).scalar() or 0
    maintenance_vehicles = db.query(func.count(Vehicle.id)).filter(
        Vehicle.is_active == True,
        Vehicle.status == "maintenance"
    ).scalar() or 0
    
    # 统计班次
    total_shifts = db.query(func.count(Departure.id)).filter(Departure.is_active == True).scalar() or 0
    
    # 统计线路
    total_routes = db.query(func.count(Route.id)).filter(Route.is_active == True).scalar() or 0
    
    # 提取三类数据日期
    vehicle_ledger_date = None      # 车辆台账
    operation_detail_date = None    # 单车运营明细
    schedule_date = None            # 排班明细
    
    # 车辆台账日期 (查找包含"台账"的 vehicle_info)
    ledger_dataset = db.query(DataSet).filter(
        DataSet.file_type == "vehicle_info",
        DataSet.original_filename.like("%台账%"),
        DataSet.is_active == True
    ).order_by(DataSet.created_at.desc()).first()
    if ledger_dataset:
        vehicle_ledger_date = ledger_dataset.data_date or extract_date_from_filename(ledger_dataset.original_filename)
    
    # 单车运营明细日期 (查找 operation_detail 类型，或包含"运营明细"的文件)
    operation_dataset = db.query(DataSet).filter(
        DataSet.file_type == "operation_detail",
        DataSet.is_active == True
    ).order_by(DataSet.created_at.desc()).first()
    if operation_dataset:
        operation_detail_date = operation_dataset.data_date or extract_date_from_filename(operation_dataset.original_filename)
    
    # 排班明细日期 (station_info 类型)
    schedule_dataset = db.query(DataSet).filter(
        DataSet.file_type == "station_info",
        DataSet.is_active == True
    ).order_by(DataSet.created_at.desc()).first()
    if schedule_dataset:
        schedule_date = schedule_dataset.data_date or extract_date_from_filename(schedule_dataset.original_filename)
    
    return {
        "code": 200,
        "data": {
            "kpi": {
                "available": available_vehicles or total_vehicles,
                "operating": operating_vehicles,
                "maintenance": maintenance_vehicles,
                "shifts": total_shifts,
                "punctuality": await get_punctuality_rate(db),
                "routes": total_routes
            },
            "data_dates": {
                "vehicle_ledger": vehicle_ledger_date or "未导入",
                "operation_detail": operation_detail_date or "未导入",
                "schedule": schedule_date or "未导入"
            }
        }
    }


@router.get("/dashboard/trends")
async def get_dashboard_trends(db: Session = Depends(get_db)):
    """
    获取客流趋势数据
    从 passenger_flow_summary 表读取，若无数据则返回提示
    """
    from backend.app.models.base_models import PassengerFlowSummary
    
    # 检查是否有客流数据
    flow_count = db.query(func.count(PassengerFlowSummary.id)).scalar() or 0
    
    if flow_count == 0:
        # 无客流数据时返回提示
        return {
            "code": 200,
            "data": {
                "trends": {
                    "xAxis": [],
                    "series": []
                },
                "data_status": "缺少数据",
                "passenger_flow_date_range": "暂无客流数据",
                "message": "请先运行客流计算脚本并导入结果"
            }
        }
    
    # 获取日期范围
    min_date = db.query(func.min(PassengerFlowSummary.data_date)).scalar()
    max_date = db.query(func.max(PassengerFlowSummary.data_date)).scalar()
    date_range = f"{min_date} ~ {max_date}" if min_date and max_date else "未知"
    
    # Calculate number of unique days
    unique_days_count = db.query(func.count(func.distinct(PassengerFlowSummary.data_date))).scalar() or 1
    
    # 按时段聚合客流数据
    time_slots = ['06:00', '08:00', '10:00', '12:00', '14:00', '16:00', '18:00', '20:00', '22:00']
    
    flow_data = []
    for slot in time_slots:
        total_count = db.query(func.sum(PassengerFlowSummary.passenger_count)).filter(
            PassengerFlowSummary.time_slot == slot
        ).scalar() or 0
        # Calculate average daily flow
        avg_count = round(total_count / unique_days_count) if unique_days_count > 0 else 0
        flow_data.append(avg_count)
    
    return {
        "code": 200,
        "data": {
            "trends": {
                "xAxis": time_slots,
                "series": [
                    {"name": f"日均客流量 ({date_range})", "data": flow_data, "color": "#2563EB"}
                ]
            },
            "data_status": "has_data",
            "passenger_flow_date_range": date_range
        }
    }


@router.get("/dashboard/status")
async def get_dashboard_status(db: Session = Depends(get_db)):
    """
    获取车辆状态分布
    """
    # 按状态统计
    statuses = db.query(
        Vehicle.status,
        func.count(Vehicle.id).label('count')
    ).filter(Vehicle.is_active == True).group_by(Vehicle.status).all()
    
    status_map = {
        'operating': {'name': '运营中', 'color': '#3B82F6'},
        'available': {'name': '可用', 'color': '#10B981'},
        'maintenance': {'name': '维保', 'color': '#F59E0B'},
        'fault': {'name': '故障', 'color': '#EF4444'}
    }
    
    pie_data = []
    for status, count in statuses:
        info = status_map.get(status, {'name': status, 'color': '#9CA3AF'})
        pie_data.append({
            'name': info['name'],
            'value': count,
            'itemStyle': {'color': info['color']}
        })
    
    # 如果没有数据，返回默认值
    if not pie_data:
        pie_data = [
            {'name': '运营中', 'value': 38, 'itemStyle': {'color': '#3B82F6'}},
            {'name': '可用', 'value': 4, 'itemStyle': {'color': '#10B981'}},
            {'name': '维保', 'value': 4, 'itemStyle': {'color': '#F59E0B'}},
            {'name': '故障', 'value': 1, 'itemStyle': {'color': '#EF4444'}}
        ]
    
    return {
        "code": 200,
        "data": {
            "status": pie_data
        }
    }


@router.get("/dashboard/rank")
async def get_dashboard_rank(db: Session = Depends(get_db)):
    """
    获取线路客流排名数据
    从 passenger_flow_summary 表按线路聚合，若无数据返回缺少数据状态
    """
    from backend.app.models.base_models import PassengerFlowSummary
    
    # 检查是否有客流数据
    flow_count = db.query(func.count(PassengerFlowSummary.id)).scalar() or 0
    
    if flow_count == 0:
        # 无客流数据
        return {
            "code": 200,
            "data": {
                "rank": {
                    "xAxis": [],
                    "series": []
                },
                "data_status": "缺少数据"
            }
        }
    
    # 按线路聚合客流量，取前10名，排除未知线路
    route_flows = db.query(
        PassengerFlowSummary.route_id,
        func.sum(PassengerFlowSummary.passenger_count).label('total_flow')
    ).filter(
        PassengerFlowSummary.route_id.isnot(None)
    ).group_by(PassengerFlowSummary.route_id).order_by(
        func.sum(PassengerFlowSummary.passenger_count).desc()
    ).all()  # Get all first, then limit after calculation if needed, or better:
    
    # Correction: We need to calculate averages first to rank correctly? 
    # Actually, if we divide by the SAME constant (unique_days_count), the order doesn't change.
    # So we can still use total flow for sorting.
    
    # Calculate number of unique days (GLOBAL unique days for simplicity, or per route?)
    # Usually "Average Daily" means Total / Total Days in Range.
    # Let's use the global date range from trends logic.
    unique_days_count = db.query(func.count(func.distinct(PassengerFlowSummary.data_date))).scalar() or 1
    
    # Apply limit after fetching or just fetch top 10 totals (order is same)
    route_flows = route_flows[:10]
    
    if not route_flows:
        return {
            "code": 200,
            "data": {
                "rank": {
                    "xAxis": [],
                    "series": []
                },
                "data_status": "缺少数据"
            }
        }
    
    # 获取线路名称
    route_names = []
    route_data = []
    for route_id, total_flow in route_flows:
        if route_id:
            route = db.query(Route).filter(Route.id == route_id).first()
            if route:
                # Combine route_no and route_name for clarity
                no = route.route_no
                name = route.route_name
                if name and name != no:
                    display_name = f"{no} ({name})"
                else:
                    display_name = no
                route_names.append(display_name)
            else:
                route_names.append("未知线路")
        else:
            route_names.append("未知线路")
            
        # Divide by unique days to get average daily flow
        avg_flow = round(total_flow / unique_days_count) if unique_days_count > 0 else 0
        route_data.append(int(avg_flow))
    
    return {
        "code": 200,
        "data": {
            "rank": {
                "xAxis": route_names,
                "series": [
                    {"name": "客流人次", "data": route_data, "color": "#3B82F6"}
                ]
            },
            "data_status": "has_data"
        }
    }


@router.get("/dashboard/punctuality-detail")
async def get_punctuality_detail(db: Session = Depends(get_db)):
    """
    获取各线路准点率详情
    返回每条线路的汇总准点率数据
    """
    from backend.app.models.base_models import PunctualitySummary
    
    # 检查是否有数据
    total_count = db.query(func.count(PunctualitySummary.id)).scalar() or 0
    
    if total_count == 0:
        return {
            "code": 200,
            "data": {
                "list": [],
                "summary": {
                    "total_routes": 0,
                    "avg_punctuality": "缺少数据",
                    "date_range": "暂无数据"
                },
                "data_status": "缺少数据"
            }
        }
    
    # 按线路聚合准点率
    route_stats = db.query(
        PunctualitySummary.route_no,
        func.sum(PunctualitySummary.total_trips).label('total_trips'),
        func.sum(PunctualitySummary.on_time_trips).label('on_time_trips'),
        func.min(PunctualitySummary.data_date).label('min_date'),
        func.max(PunctualitySummary.data_date).label('max_date'),
        func.count(PunctualitySummary.id).label('days')
    ).filter(
        PunctualitySummary.status == "completed"
    ).group_by(PunctualitySummary.route_no).all()
    
    if not route_stats:
        return {
            "code": 200,
            "data": {
                "list": [],
                "summary": {
                    "total_routes": 0,
                    "avg_punctuality": "缺少数据",
                    "date_range": "暂无数据"
                },
                "data_status": "缺少数据"
            }
        }
    
    # 构建详情列表
    detail_list = []
    total_all_trips = 0
    total_all_on_time = 0
    
    for stat in route_stats:
        total_trips = int(stat.total_trips or 0)
        on_time_trips = int(stat.on_time_trips or 0)
        rate = round((on_time_trips / total_trips * 100), 2) if total_trips > 0 else 0
        
        detail_list.append({
            "route_no": stat.route_no,
            "total_trips": total_trips,
            "on_time_trips": on_time_trips,
            "punctuality_rate": rate,
            "date_range": f"{stat.min_date} ~ {stat.max_date}",
            "days": stat.days
        })
        
        total_all_trips += total_trips
        total_all_on_time += on_time_trips
    
    # 按准点率降序排序
    detail_list.sort(key=lambda x: x['punctuality_rate'], reverse=True)
    
    # 计算总体准点率
    avg_rate = round((total_all_on_time / total_all_trips * 100), 2) if total_all_trips > 0 else 0
    
    # 获取总体日期范围
    min_date = db.query(func.min(PunctualitySummary.data_date)).filter(
        PunctualitySummary.status == "completed"
    ).scalar()
    max_date = db.query(func.max(PunctualitySummary.data_date)).filter(
        PunctualitySummary.status == "completed"
    ).scalar()
    
    return {
        "code": 200,
        "data": {
            "list": detail_list,
            "summary": {
                "total_routes": len(detail_list),
                "avg_punctuality": avg_rate,
                "total_trips": total_all_trips,
                "on_time_trips": total_all_on_time,
                "date_range": f"{min_date} ~ {max_date}" if min_date else "暂无数据"
            },
            "data_status": "has_data"
        }
    }


@router.post("/dashboard/punctuality/import")
async def import_all_punctuality(db: Session = Depends(get_db)):
    """
    批量导入准点率数据
    扫描 data/单车运营明细 目录下的所有Excel文件并导入
    """
    import os
    import sys
    
    # 动态导入脚本模块
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
    
    try:
        from backend.scripts.import_punctuality import calculate_punctuality, import_to_database
    except ImportError as e:
        return {"code": 500, "message": f"无法加载导入脚本: {e}"}
    
    # 数据目录
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    data_dir = os.path.join(base_dir, "data", "单车运营明细")
    
    if not os.path.exists(data_dir):
        return {"code": 404, "message": f"数据目录不存在: {data_dir}"}
    
    files = [f for f in os.listdir(data_dir) if f.endswith('.xlsx')]
    if not files:
        return {"code": 404, "message": "未找到任何Excel文件"}
    
    success_count = 0
    error_count = 0
    
    for filename in files:
        file_path = os.path.join(data_dir, filename)
        try:
            # 尝试 header=2 (默认)
            results = calculate_punctuality(file_path, header_row=2)
            
            # 如果没结果，尝试 header=0
            if not results:
                results = calculate_punctuality(file_path, header_row=0)
            
            if results:
                # 重新获取 session 以免脚本内部 session 冲突
                # 注意：import_to_database 内部会创建新的 session，这里直接调用即可
                # 但为了更好控制，我们应该稍微修改脚本或在此处重写导入逻辑
                # 为简单起见，这里复用脚本逻辑
                import_to_database(results)
                success_count += 1
            else:
                error_count += 1
                print(f"File {filename} produced no results")
                
        except Exception as e:
            error_count += 1
            print(f"Error processing {filename}: {e}")
            continue
            
    return {
        "code": 200, 
        "data": {
            "message": f"处理完成: 成功 {success_count} 个文件, 失败 {error_count} 个文件",
            "success": success_count,
            "failed": error_count
        }
    }
