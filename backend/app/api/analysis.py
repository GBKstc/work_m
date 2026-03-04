from typing import Optional
import datetime
from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, or_, select, union_all
from backend.app.db import get_db
from backend.app.models.base_models import PunctualitySummary, Route, StandbySummary, DeadheadSummary, TravelSummary, DriverTimeSummary, OptimizationResult, PassengerFlowSummary, SupplyDemandAnalysis



router = APIRouter()

def _valid_routes_subquery():
    """构造所有台账数据中出现过的线路号子查询"""
    return union_all(
        select(StandbySummary.route_no),
        select(DeadheadSummary.route_no),
        select(TravelSummary.route_no),
        select(DriverTimeSummary.route_no),
        select(PunctualitySummary.route_no)
    ).subquery()

@router.get("/analysis/companies")
async def get_analysis_companies(db: Session = Depends(get_db)):
    """获取所有分公司列表，基于实际有台账数据的线路进行匹配"""
    # 1. 获取所有台账数据中出现过的线路标识
    summary_routes = db.execute(select(_valid_routes_subquery().c.route_no).distinct()).all()
    summary_route_set = set([r[0] for r in summary_routes if r[0]])
    
    if not summary_route_set:
        return {"code": 200, "data": []}

    # 2. 获取所有线路及其关联的公司
    all_routes = db.query(Route.route_no, Route.route_name, Route.company).filter(Route.company != None).all()
    
    # 3. 基于直接匹配和部分匹配（如 '10·' 匹配 '大洼10·'）进行公司归类
    valid_companies = set()
    for r_no, r_name, company in all_routes:
        if r_no in summary_route_set or r_name in summary_route_set:
            valid_companies.add(company)
        else:
            # 容错匹配：如果汇总表中的短名称在基础表的长名称中
            for s in summary_route_set:
                if (r_name and s in r_name) or (r_no and s in r_no):
                    valid_companies.add(company)
                    break
                    
    return {"code": 200, "data": sorted(list(valid_companies))}

@router.get("/analysis/fleets")
async def get_analysis_fleets(
    company: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """获取车队列表，可按公司过滤，同样基于实际有台账数据的线路"""
    # 1. 获取所有台账数据中出现过的线路标识
    summary_routes = db.execute(select(_valid_routes_subquery().c.route_no).distinct()).all()
    summary_route_set = set([r[0] for r in summary_routes if r[0]])
    
    if not summary_route_set:
        return {"code": 200, "data": []}

    # 2. 获取相关线路及其车队
    query = db.query(Route.route_no, Route.route_name, Route.fleet, Route.company).filter(Route.fleet != None)
    if company:
        query = query.filter(Route.company == company)
    all_routes = query.all()
    
    # 3. 匹配车队
    valid_fleets = set()
    for r_no, r_name, fleet, _ in all_routes:
        if r_no in summary_route_set or r_name in summary_route_set:
            valid_fleets.add(fleet)
        else:
            for s in summary_route_set:
                if (r_name and s in r_name) or (r_no and s in r_no):
                    valid_fleets.add(fleet)
                    break
                    
    return {"code": 200, "data": sorted(list(valid_fleets))}

@router.get("/analysis/data-sources")
async def get_analysis_data_sources(db: Session = Depends(get_db)):
    """获取数据来源列表 (集合所有汇总表)"""
    sources = set()
    
    # helper to add sources
    def add_sources(model):
        res = db.query(model.data_source).distinct().filter(model.data_source != None).all()
        for r in res:
            if r[0]: sources.add(r[0])
            
    add_sources(PunctualitySummary)
    add_sources(StandbySummary)
    add_sources(DeadheadSummary)
    add_sources(TravelSummary)
    add_sources(DriverTimeSummary)
    
    return {"code": 200, "data": sorted(list(sources))}

@router.get("/analysis/punctuality")
async def get_punctuality_analysis(
    company: Optional[str] = Query(None),
    fleet: Optional[str] = Query(None),
    data_source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取准点率分析数据:
    1. 每日平均准点率趋势
    2. 线路准点率排名
    """
    
    # 1. 每日趋势
    query = db.query(
        PunctualitySummary.data_date,
        func.sum(PunctualitySummary.on_time_trips).label('total_on_time'),
        func.sum(PunctualitySummary.total_trips).label('total_trips')
    ).filter(
        PunctualitySummary.status == 'completed'
    )

    # 关联 Route 表进行公司/车队过滤
    if company or fleet:
        query = query.join(Route, Route.route_no == PunctualitySummary.route_no)
        if company:
            query = query.filter(Route.company == company)
        if fleet:
            query = query.filter(Route.fleet == fleet)
    
    if data_source:
        query = query.filter(PunctualitySummary.data_source == data_source)

    daily_stats = query.group_by(
        PunctualitySummary.data_date
    ).order_by(
        PunctualitySummary.data_date
    ).all()
    
    trend_dates = []
    trend_rates = []
    
    for stat in daily_stats:
        trend_dates.append(stat.data_date)
        rate = round((stat.total_on_time / stat.total_trips * 100), 2) if stat.total_trips > 0 else 0
        trend_rates.append(rate)
        
    # 2. 线路排名
    rank_query = db.query(
        PunctualitySummary.route_no,
        func.sum(PunctualitySummary.on_time_trips).label('total_on_time'),
        func.sum(PunctualitySummary.total_trips).label('total_trips')
    ).filter(
        PunctualitySummary.status == 'completed'
    )

    if company or fleet:
        rank_query = rank_query.join(Route, Route.route_no == PunctualitySummary.route_no)
        if company:
            rank_query = rank_query.filter(Route.company == company)
        if fleet:
            rank_query = rank_query.filter(Route.fleet == fleet)
            
    if data_source:
        rank_query = rank_query.filter(PunctualitySummary.data_source == data_source)

    route_stats = rank_query.group_by(
        PunctualitySummary.route_no
    ).all()
    
    ranking_list = []
    for stat in route_stats:
        rate = round((stat.total_on_time / stat.total_trips * 100), 2) if stat.total_trips > 0 else 0
        ranking_list.append({
            "name": stat.route_no,
            "value": rate
        })
        
    # 排序
    ranking_list.sort(key=lambda x: x['value'], reverse=True)
    
    return {
        "code": 200,
        "data": {
            "trend": {
                "xAxis": trend_dates,
                "series": [
                    {"name": "平均准点率", "data": trend_rates, "color": "#10B981"} # Emerald Green
                ]
            },
            "ranking": {
                "xAxis": [item['name'] for item in ranking_list[:10]],
                "series": [
                    {"name": "准点率", "data": [item['value'] for item in ranking_list[:10]], "color": "#3B82F6"}
                ]
            }
        }
    }

@router.get("/analysis/standby")
async def get_standby_analysis(
    company: Optional[str] = Query(None),
    fleet: Optional[str] = Query(None),
    data_source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取待班分析数据:
    1. 每日平均待班占比趋势
    2. 线路待班占比排名
    """
    
    # 1. 每日趋势
    query = db.query(
        StandbySummary.data_date,
        func.avg(StandbySummary.avg_wait_ratio).label('avg_ratio')
    ).filter(
        StandbySummary.status == 'completed'
    )

    if company or fleet:
        query = query.join(Route, Route.route_no == StandbySummary.route_no)
        if company:
            query = query.filter(Route.company == company)
        if fleet:
            query = query.filter(Route.fleet == fleet)
            
    if data_source:
        query = query.filter(StandbySummary.data_source == data_source)

    daily_stats = query.group_by(
        StandbySummary.data_date
    ).order_by(
        StandbySummary.data_date
    ).all()
    
    trend_dates = []
    trend_data = []
    
    for stat in daily_stats:
        trend_dates.append(stat.data_date)
        trend_data.append(round(stat.avg_ratio * 100, 2)) # Convert to %
        
    # 2. 线路排名 (待班占比 Top 10)
    rank_query = db.query(
        StandbySummary.route_no,
        func.avg(StandbySummary.avg_wait_ratio).label('avg_ratio')
    ).filter(
        StandbySummary.status == 'completed'
    )

    if company or fleet:
        rank_query = rank_query.join(Route, Route.route_no == StandbySummary.route_no)
        if company:
            rank_query = rank_query.filter(Route.company == company)
        if fleet:
            rank_query = rank_query.filter(Route.fleet == fleet)
            
    if data_source:
        rank_query = rank_query.filter(StandbySummary.data_source == data_source)

    route_stats = rank_query.group_by(
        StandbySummary.route_no
    ).all()
    
    ranking_list = []
    for stat in route_stats:
        ranking_list.append({
            "name": stat.route_no,
            "value": round(stat.avg_ratio * 100, 2)
        })
        
    # 排序 (降序: 待班占比越高越靠前)
    ranking_list.sort(key=lambda x: x['value'], reverse=True)
    
    return {
        "code": 200,
        "data": {
            "trend": {
                "xAxis": trend_dates,
                "series": [
                    {"name": "平均待班占比(%)", "data": trend_data, "color": "#F59E0B"} # Warning Orange
                ]
            },
            "ranking": {
                "xAxis": [item['name'] for item in ranking_list[:10]],
                "series": [
                    {"name": "待班占比(%)", "data": [item['value'] for item in ranking_list[:10]], "color": "#3B82F6"}
                ]
            }
        }
    }

@router.post("/analysis/standby/import")
async def import_all_standby(db: Session = Depends(get_db)):
    """
    批量导入待班数据
    """
    import os
    import sys
    
    # 动态导入脚本模块
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
    
    try:
        from backend.scripts.import_standby import calculate_standby, import_to_database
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
            # 尝试 header=2
            results = calculate_standby(file_path, header_row=2)
            if not results:
                results = calculate_standby(file_path, header_row=0)
            
            if results:
                import_to_database(results)
                success_count += 1
            else:
                error_count += 1
                
        except Exception:
            error_count += 1
            continue
            
    return {
        "code": 200, 
        "data": {
            "message": f"处理完成: 成功 {success_count} 个文件, 失败 {error_count} 个文件",
            "success": success_count,
            "failed": error_count
        }
    }

@router.get("/analysis/deadhead")
async def get_deadhead_analysis(
    company: Optional[str] = Query(None),
    fleet: Optional[str] = Query(None),
    data_source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取空驶分析数据:
    1. 每日平均空驶距离趋势 & 每日平均空驶时间趋势
    2. 线路空驶距离排名
    """
    
    # 1. 每日趋势 (平均空驶距离/车, 平均空驶时间/车)
    query = db.query(
        DeadheadSummary.data_date,
        func.avg(DeadheadSummary.avg_deadhead_distance).label('avg_dist'),
        func.avg(DeadheadSummary.avg_deadhead_time).label('avg_time')
    ).filter(
        DeadheadSummary.status == 'completed'
    )

    if company or fleet:
        query = query.join(Route, Route.route_no == DeadheadSummary.route_no)
        if company:
            query = query.filter(Route.company == company)
        if fleet:
            query = query.filter(Route.fleet == fleet)
            
    if data_source:
        query = query.filter(DeadheadSummary.data_source == data_source)

    daily_stats = query.group_by(
        DeadheadSummary.data_date
    ).order_by(
        DeadheadSummary.data_date
    ).all()
    
    trend_dates = []
    trend_dist = []
    trend_time = []
    
    for stat in daily_stats:
        trend_dates.append(stat.data_date)
        trend_dist.append(round(stat.avg_dist, 2))
        trend_time.append(round(stat.avg_time, 2))
        
    # 2. 线路排名 (平均空驶距离 Top 10)
    rank_query = db.query(
        DeadheadSummary.route_no,
        func.avg(DeadheadSummary.avg_deadhead_distance).label('avg_dist')
    ).filter(
        DeadheadSummary.status == 'completed'
    )

    if company or fleet:
        rank_query = rank_query.join(Route, Route.route_no == DeadheadSummary.route_no)
        if company:
            rank_query = rank_query.filter(Route.company == company)
        if fleet:
            rank_query = rank_query.filter(Route.fleet == fleet)
            
    if data_source:
        rank_query = rank_query.filter(DeadheadSummary.data_source == data_source)

    route_stats = rank_query.group_by(
        DeadheadSummary.route_no
    ).all()
    
    ranking_list = []
    for stat in route_stats:
        ranking_list.append({
            "name": stat.route_no,
            "value": round(stat.avg_dist, 2)
        })
        
    # 排序
    ranking_list.sort(key=lambda x: x['value'], reverse=True)
    
    return {
        "code": 200,
        "data": {
            "trend": {
                "xAxis": trend_dates,
                "series": [
                    {"name": "平均空驶距离(km/车)", "data": trend_dist, "color": "#EF4444"},
                    {"name": "平均空驶时间(分/车)", "data": trend_time, "color": "#8B5CF6"}
                ]
            },
            "ranking": {
                "xAxis": [item['name'] for item in ranking_list[:10]],
                "series": [
                    {"name": "平均空驶距离(km/车)", "data": [item['value'] for item in ranking_list[:10]], "color": "#10B981"}
                ]
            }
        }
    }

@router.post("/analysis/deadhead/import")
async def import_all_deadhead(db: Session = Depends(get_db)):
    """批量导入空驶数据"""
    import os
    import sys
    
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
    
    try:
        from backend.scripts.import_deadhead import calculate_deadhead, import_to_database
    except ImportError as e:
        return {"code": 500, "message": f"无法加载导入脚本: {e}"}
    
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    data_dir = os.path.join(base_dir, "data", "单车运营明细")
    
    if not os.path.exists(data_dir):
        return {"code": 404, "message": f"数据目录不存在"}
    
    files = [f for f in os.listdir(data_dir) if f.endswith('.xlsx')]
    success_count = 0
    error_count = 0
    
    for filename in files:
        file_path = os.path.join(data_dir, filename)
        try:
            results = calculate_deadhead(file_path, header_row=2)
            if not results:
                results = calculate_deadhead(file_path, header_row=0)
            
            if results:
                import_to_database(results)
                success_count += 1
            else:
                error_count += 1
        except Exception:
            error_count += 1
            continue
            
    return {
        "code": 200, 
        "data": {
            "message": f"处理完成: 成功 {success_count}, 失败 {error_count}",
            "success": success_count,
            "failed": error_count
        }
    }

@router.get("/analysis/travel")
async def get_travel_analysis(
    company: Optional[str] = Query(None),
    fleet: Optional[str] = Query(None),
    data_source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取行程分析数据:
    1. 每日平均行程距离趋势 & 每日平均行程时间趋势
    2. 线路行程距离排名
    """
    
    # 1. 每日趋势 (平均/车)
    query = db.query(
        TravelSummary.data_date,
        func.avg(TravelSummary.avg_travel_distance).label('avg_dist'),
        func.avg(TravelSummary.avg_travel_time).label('avg_time')
    ).filter(
        TravelSummary.status == 'completed'
    )

    if company or fleet:
        query = query.join(Route, Route.route_no == TravelSummary.route_no)
        if company:
            query = query.filter(Route.company == company)
        if fleet:
            query = query.filter(Route.fleet == fleet)
            
    if data_source:
        query = query.filter(TravelSummary.data_source == data_source)

    daily_stats = query.group_by(
        TravelSummary.data_date
    ).order_by(
        TravelSummary.data_date
    ).all()
    
    trend_dates = []
    trend_dist = []
    trend_time = []
    
    for stat in daily_stats:
        trend_dates.append(stat.data_date)
        trend_dist.append(round(stat.avg_dist, 2))
        trend_time.append(round(stat.avg_time, 2))
        
    # 2. 线路排名 (平均行程距离 Top 10)
    rank_query = db.query(
        TravelSummary.route_no,
        func.avg(TravelSummary.avg_travel_distance).label('avg_dist')
    ).filter(
        TravelSummary.status == 'completed'
    )

    if company or fleet:
        rank_query = rank_query.join(Route, Route.route_no == TravelSummary.route_no)
        if company:
            rank_query = rank_query.filter(Route.company == company)
        if fleet:
            rank_query = rank_query.filter(Route.fleet == fleet)
            
    if data_source:
        rank_query = rank_query.filter(TravelSummary.data_source == data_source)

    route_stats = rank_query.group_by(
        TravelSummary.route_no
    ).all()
    
    ranking_list = []
    for stat in route_stats:
        ranking_list.append({
            "name": stat.route_no,
            "value": round(stat.avg_dist, 2)
        })
        
    # 排序
    ranking_list.sort(key=lambda x: x['value'], reverse=True)
    
    return {
        "code": 200,
        "data": {
            "trend": {
                "xAxis": trend_dates,
                "series": [
                    {"name": "平均行程距离(km/车)", "data": trend_dist, "color": "#3B82F6"}, # Blue
                    {"name": "平均行程时间(分/车)", "data": trend_time, "color": "#EC4899"}  # Pink
                ]
            },
            "ranking": {
                "xAxis": [item['name'] for item in ranking_list[:10]],
                "series": [
                    {"name": "平均行程距离(km/车)", "data": [item['value'] for item in ranking_list[:10]], "color": "#10B981"}
                ]
            }
        }
    }

@router.post("/analysis/travel/import")
async def import_all_travel(db: Session = Depends(get_db)):
    """批量导入行程数据"""
    import os
    import sys
    
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
    
    try:
        from backend.scripts.import_travel import calculate_travel, import_to_database
    except ImportError as e:
        return {"code": 500, "message": f"无法加载导入脚本: {e}"}
    
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    data_dir = os.path.join(base_dir, "data", "单车运营明细")
    
    if not os.path.exists(data_dir):
        return {"code": 404, "message": f"数据目录不存在"}
    
    files = [f for f in os.listdir(data_dir) if f.endswith('.xlsx')]
    success_count = 0
    error_count = 0
    
    for filename in files:
        file_path = os.path.join(data_dir, filename)
        try:
            results = calculate_travel(file_path, header_row=2)
            if not results:
                results = calculate_travel(file_path, header_row=0)
            
            if results:
                import_to_database(results)
                success_count += 1
            else:
                error_count += 1
        except Exception:
            error_count += 1
            continue
            
    return {
        "code": 200, 
        "data": {
            "message": f"处理完成: 成功 {success_count}, 失败 {error_count}",
            "success": success_count,
            "failed": error_count
        }
    }

@router.get("/analysis/driver-time")
async def get_driver_time_analysis(
    company: Optional[str] = Query(None),
    fleet: Optional[str] = Query(None),
    data_source: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """
    获取驾驶员扶轮时间分析 (箱线图数据)
    """
    # 查找符合过滤条件的最近日期
    date_query = db.query(func.max(DriverTimeSummary.data_date)).filter(
        DriverTimeSummary.status == 'completed'
    )
    
    if company or fleet:
        date_query = date_query.join(Route, Route.route_no == DriverTimeSummary.route_no)
        if company:
            date_query = date_query.filter(Route.company == company)
        if fleet:
            date_query = date_query.filter(Route.fleet == fleet)
            
    if data_source:
        date_query = date_query.filter(DriverTimeSummary.data_source == data_source)
        
    latest_date_query = date_query.scalar()
    
    if not latest_date_query:
        # 如果没有找到符合条件的日期，返回空数据
        return {"code": 200, "data": {"xAxis": [], "series": []}}
    
    query = db.query(
        DriverTimeSummary.route_no,
        DriverTimeSummary.min_work_time,
        DriverTimeSummary.q1_work_time,
        DriverTimeSummary.median_work_time,
        DriverTimeSummary.q3_work_time,
        DriverTimeSummary.max_work_time
    ).filter(
        DriverTimeSummary.data_date == latest_date_query,
        DriverTimeSummary.status == 'completed'
    )

    if company or fleet:
        query = query.join(Route, Route.route_no == DriverTimeSummary.route_no)
        if company:
            query = query.filter(Route.company == company)
        if fleet:
            query = query.filter(Route.fleet == fleet)
            
    if data_source:
        query = query.filter(DriverTimeSummary.data_source == data_source)

    stats = query.order_by(
        DriverTimeSummary.route_no
    ).all()
    
    xAxis = []
    box_data = []
    
    for s in stats:
        xAxis.append(s.route_no)
        # ECharts boxplot data: [min, Q1, median, Q3, max]
        box_data.append([
            s.min_work_time,
            s.q1_work_time,
            s.median_work_time,
            s.q3_work_time,
            s.max_work_time
        ])
        
    return {
        "code": 200,
        "data": {
            "date": latest_date_query,
            "xAxis": xAxis,
            "series": box_data
        }
    }

@router.post("/analysis/driver-time/import")
async def import_all_driver_time(db: Session = Depends(get_db)):
    """批量导入驾驶员时间数据"""
    import os
    import sys
    
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
    
    try:
        from backend.scripts.import_driver_time import calculate_driver_time, import_to_database
    except ImportError as e:
        return {"code": 500, "message": f"无法加载导入脚本: {e}"}
    
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    data_dir = os.path.join(base_dir, "data", "单车运营明细")
    
    if not os.path.exists(data_dir):
        return {"code": 404, "message": f"数据目录不存在"}
    
    files = [f for f in os.listdir(data_dir) if f.endswith('.xlsx')]
    success_count = 0
    error_count = 0
    
    for filename in files:
        file_path = os.path.join(data_dir, filename)
        # 尝试自动探测 header
        try:
            results = calculate_driver_time(file_path, header_row=2)
            if not results:
                 results = calculate_driver_time(file_path, header_row=0)
            if not results:
                 results = calculate_driver_time(file_path, header_row=1)
            
            if results:
                import_to_database(results)
                success_count += 1
            else:
                error_count += 1
        except Exception:
            error_count += 1
            continue
            
    return {
        "code": 200, 
        "data": {
            "message": f"处理完成: 成功 {success_count}, 失败 {error_count}",
            "success": success_count,
            "failed": error_count
        }
    }

@router.get("/analysis/optimization")
async def get_optimization_result(
    route: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """获取线路配车优化建议"""
    # 获取最新日期
    latest_date = db.query(func.max(OptimizationResult.data_date)).scalar()
    
    if not latest_date:
        return {"code": 200, "data": []}
        
    query = db.query(
        OptimizationResult,
        Route.route_name
    ).outerjoin(
        Route, Route.route_no == OptimizationResult.route_no
    ).filter(
        OptimizationResult.data_date == latest_date
    )
    
    if route:
        query = query.filter(OptimizationResult.route_no == route)
        
    results = query.all()
    
    output = []
    for res, name in results:
        data = {c.name: getattr(res, c.name) for c in res.__table__.columns}
        data["route_name"] = name
        output.append(data)
    
    return {
        "code": 200,
        "data": output
    }

@router.get("/analysis/supply-demand")
async def get_supply_demand_data(
    route: Optional[str] = Query(None),
    start_date: Optional[str] = Query(None),
    end_date: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """获取线路供需分析数据 (线路指标明细)"""
    # 默认客流统计日期范围
    if not start_date:
        start_date = '2026-01-01'
    if not end_date:
        end_date = '2026-12-31'

    # 获取统计日期范围参考
    latest_date = db.query(func.max(OptimizationResult.data_date)).scalar()
    if not latest_date:
        latest_date = db.query(func.max(PassengerFlowSummary.data_date)).scalar()
    
    if not latest_date:
        return {"code": 200, "data": {"items": [], "chart": {"xAxis": [], "supply": [], "demand": []}}}
    
    # 1. 聚合各线路的汇总数据
    pax_query = db.query(
        Route.route_no,
        Route.route_name,
        func.sum(PassengerFlowSummary.passenger_count).label('total_pax'),
        func.sum(PassengerFlowSummary.supply_count).label('total_supply'),
        func.sum(PassengerFlowSummary.trip_count).label('total_trips')
    ).outerjoin(
        Route, Route.id == PassengerFlowSummary.route_id
    ).filter(
        PassengerFlowSummary.data_date >= start_date,
        PassengerFlowSummary.data_date <= end_date
    )
    
    if route:
        pax_query = pax_query.filter(
            or_(Route.route_no == route, PassengerFlowSummary.route_id == route)
        )
        
    pax_stats = pax_query.group_by(Route.route_no, Route.route_name).all()
    
    items = []
    for stat in pax_stats:
        route_no = stat.route_no
        route_name = stat.route_name
        if not route_no: continue
        
        total_pax = stat.total_pax or 0
        total_supply = stat.total_supply or 0
        total_trips = stat.total_trips or 0
        
        if total_supply > 0:
             est_load = total_pax / total_supply
        else:
             est_load = (total_pax / (total_trips * 60)) if total_trips > 0 else 0
             
        est_load = min(est_load, 1.2)
        
        items.append({
            "route": route_no,
            "route_name": route_name,
            "date": latest_date,
            "type": "周期平均",
            "totalPax": int(total_pax),
            "avgLoad": round(est_load, 2),
            "departures": int(total_trips)
        })
    
    items.sort(key=lambda x: x['route'])
    
    # 2. 时段供需图表 (受过滤器影响)
    time_slots = [f"{h:02d}:00" for h in range(6, 21)]
    supply_data = []
    demand_data = []
    
    for slot in time_slots:
        chart_query = db.query(
            func.sum(PassengerFlowSummary.passenger_count).label('pax'),
            func.sum(PassengerFlowSummary.supply_count).label('supply')
        ).filter(
            PassengerFlowSummary.time_slot == slot,
            PassengerFlowSummary.data_date >= start_date,
            PassengerFlowSummary.data_date <= end_date
        )
        
        if route:
            chart_query = chart_query.outerjoin(Route, Route.id == PassengerFlowSummary.route_id).filter(
                or_(Route.route_no == route, PassengerFlowSummary.route_id == route)
            )
            
        slot_data = chart_query.first()
        
        demand_data.append(int(slot_data.pax or 0))
        supply_data.append(int(slot_data.supply or 0))
    
    return {"code": 200, "data": {"items": items, "chart": {"xAxis": time_slots, "supply": supply_data, "demand": demand_data}}}

@router.get("/analysis/routes")
async def get_analysis_routes(db: Session = Depends(get_db)):
    """获取所有线路列表 (供下拉筛选) - 返回包含编号和名称的对象"""
    # 从 OptimizationResult 获取有数据的线路编号，关联 Route 获取名称
    subquery = db.query(OptimizationResult.route_no).distinct().subquery()
    routes = db.query(
        Route.route_no, 
        Route.route_name
    ).join(
        subquery, Route.route_no == subquery.c.route_no
    ).order_by(Route.route_no).all()
    
    return {
        "code": 200,
        "data": [{"route_no": r.route_no, "route_name": r.route_name} for r in routes]
    }

@router.get("/analysis/optimization-results")
async def get_optimization_results(
    db: Session = Depends(get_db)
):
    """获取线路配车优化建议数据"""
    results = db.query(
        OptimizationResult,
        Route.route_name
    ).outerjoin(
        Route, Route.route_no == OptimizationResult.route_no
    ).all()
    
    output = []
    for res, name in results:
        data = {c.name: getattr(res, c.name) for c in res.__table__.columns}
        data["route_name"] = name
        output.append(data)
        
    return {"code": 200, "data": output}

@router.get("/analysis/supply-demand-matching")
async def get_supply_demand_matching(
    route: Optional[str] = Query(None),
    db: Session = Depends(get_db)
):
    """获取线路供需匹配分析表 (时刻表用)"""
    query = db.query(
        SupplyDemandAnalysis,
        Route.route_name
    ).outerjoin(
        Route, Route.route_no == SupplyDemandAnalysis.route_no
    )
    
    if route:
        query = query.filter(SupplyDemandAnalysis.route_no == route)
        
    results = query.all()
    
    output = []
    for res, name in results:
        data = {c.name: getattr(res, c.name) for c in res.__table__.columns}
        data["route_name"] = name
        output.append(data)
        
    return {"code": 200, "data": output}

@router.post("/analysis/supply-demand-matching/calculate")
async def calculate_supply_demand_matching_analysis(db: Session = Depends(get_db)):
    """计算线路供需匹配分析指标 (Peak, Gap, LF)"""
    import os
    import sys
    
    # 1. Load Script
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
        
    try:
        from backend.scripts.calculate_supply_demand_matching import calculate_matching_data
    except ImportError as e:
        return {"code": 500, "message": f"无法加载计算脚本: {e}"}

    # 2. Locate Data Files
    # Base dir = scheduling root
    base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    data_root = os.path.join(base_dir, "data")
    
    # Paths
    ops_dir = os.path.join(data_root, "单车运营明细202508", "20250801-20250814单车运营明细报表.xlsx")
    ledger_path = os.path.join(data_root, "分公司车辆台账", "集团车辆台账20251015.xlsx")
    demand_csv = os.path.join(data_root, "十五分钟上下客", "2025年8月8日至14日上下车人数（每15分钟统计）(1).csv")
    
    # Whitelist fallback
    whitelist_path = os.path.join(data_root, "排班优化线路列表及指标v2.xlsx")
    if not os.path.exists(whitelist_path):
        # Try alternate
        whitelist_path = os.path.join(data_root, "（自用）全市公交线路台账2026.1.4xlsx.xlsx")
        
    if not os.path.exists(ops_dir):
        return {"code": 404, "message": f"运营数据目录不存在: {ops_dir}"}
    if not os.path.exists(ledger_path):
        return {"code": 404, "message": f"台账文件不存在: {ledger_path}"}
    if not os.path.exists(demand_csv):
        return {"code": 404, "message": f"客流数据不存在: {demand_csv}"}
        
    try:
        # 3. Execute Calculation
        results = calculate_matching_data(ops_dir, ledger_path, demand_csv, whitelist_path if os.path.exists(whitelist_path) else None)
        
        if not results:
             return {"code": 200, "data": {"message": "计算完成，但未生成数据 (可能输入为空)", "count": 0}}
             
        # 4. Save to DB
        # Clear existing
        db.query(SupplyDemandAnalysis).delete()
        
        # Bulk Insert
        db_records = []
        for r in results:
            rec = SupplyDemandAnalysis(
                route_no=r['route_no'],
                direction=r['direction'],
                day_type=r['day_type'],
                peak_start_time=r['peak_start_time'],
                peak_end_time=r['peak_end_time'],
                peak_load_factor=r['peak_load_factor'],
                supply_demand_gap=r['supply_demand_gap'],
                pax_volume=r['pax_volume'],
                supply_volume=r['supply_volume'],
                created_at=datetime.datetime.utcnow()
            )
            db_records.append(rec)
            
        db.add_all(db_records)
        db.commit()
        
        return {
            "code": 200, 
            "data": {
                "message": f"计算并保存成功: {len(db_records)} 条记录",
                "count": len(db_records)
            }
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"code": 500, "message": f"计算过程出错: {str(e)}"}

@router.post("/analysis/optimization/calculate")
async def calculate_optimization_indicators(db: Session = Depends(get_db)):
    """计算线路运营指标（配车用） (Elasticity, Marginal Benefit)"""
    import os
    import sys
    
    # 1. Load Script
    script_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "scripts")
    if script_dir not in sys.path:
        sys.path.append(script_dir)
        
    try:
        from backend.scripts.process_supply_demand import run_optimization_calculation
    except ImportError as e:
        return {"code": 500, "message": f"无法加载计算脚本: {e}"}

    try:
        # 3. Execute Calculation (Default 2026 Jan)
        count = run_optimization_calculation(start_date='2026-01-08', end_date='2026-01-22')
        
        return {
            "code": 200, 
            "data": {
                "message": f"计算并保存成功: 约 {count} 条记录",
                "count": count
            }
        }
        
    except Exception as e:
        import traceback
        traceback.print_exc()
        return {"code": 500, "message": f"计算过程出错: {str(e)}"}
