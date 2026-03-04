"""
行程分析导入脚本 (Travel Analysis)
计算行程时间与行程距离 (Revenue Service)，并导入数据库
"""
import sys
import os
import pandas as pd
import argparse

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import TravelSummary

def calculate_travel(file_path: str, header_row: int = 2):
    print(f"读取文件: {file_path}")
    try:
        df = pd.read_excel(file_path, header=header_row, sheet_name='sheet1')
    except Exception as e:
        print(f"读取失败 (header={header_row}): {e}")
        return []

    # 检查列
    required = ["开始时间", "结束时间", "计划时间", "趟次", "GPS里程", "车号", "线路"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        if "GPS里程" not in df.columns and "里程" in df.columns:
            df.rename(columns={"里程": "GPS里程"}, inplace=True)
            missing = [c for c in required if c not in df.columns]
        
        if missing:
            print(f"缺少列: {missing}")
            return []

    time_cols = ["开始时间", "结束时间", "计划时间"]
    df[time_cols] = df[time_cols].apply(pd.to_datetime)
    df['车号'] = pd.to_numeric(df['车号'], errors='coerce').astype('Int64')
    df['GPS里程'] = pd.to_numeric(df['GPS里程'], errors='coerce').fillna(0)

    results = []
    grouped = df.groupby('线路')
    
    for line, group in grouped:
        print(f"\n处理线路 (行程): {line}")
        min_date = group["计划时间"].dt.date.min()
        max_date = group["计划时间"].dt.date.max()
        
        for single_date in pd.date_range(min_date, max_date):
            # 筛选当日且趟次==1 (运营行程)
            daily_filter = (group["计划时间"].dt.date == single_date.date()) & (group["趟次"] == 1)
            filtered = group[daily_filter].copy()
            
            if filtered.empty:
                continue
                
            # 计算行程时间 (秒)
            filtered['行程时间秒'] = (filtered['结束时间'] - filtered['开始时间']).dt.total_seconds()
            
            # 按车号汇总
            car_stats = filtered.groupby('车号').agg(
                总趟次=('开始时间', 'size'),
                总行程时间秒=('行程时间秒', 'sum'),
                总行程距离=('GPS里程', 'sum')
            ).reset_index()
            
            if car_stats.empty:
                continue
                
            car_stats['总行程时间分'] = car_stats['总行程时间秒'] / 60
            
            # 线路级汇总 (当日)
            total_travel_trips = car_stats['总趟次'].sum()
            total_travel_time = car_stats['总行程时间分'].sum()
            total_travel_dist = car_stats['总行程距离'].sum()
            vehicle_count = len(car_stats)
            
            avg_time_per_car = total_travel_time / vehicle_count if vehicle_count > 0 else 0
            avg_dist_per_car = total_travel_dist / vehicle_count if vehicle_count > 0 else 0
            
            max_time = car_stats['总行程时间分'].max()
            min_time = car_stats['总行程时间分'].min()
            
            daily_stat = {
                'route_no': str(line),
                'data_date': str(single_date.date()),
                'vehicle_count': int(vehicle_count),
                'total_travel_trips': int(total_travel_trips),
                'total_travel_time': round(total_travel_time, 2),
                'total_travel_distance': round(total_travel_dist, 2),
                'avg_travel_time': round(avg_time_per_car, 2),
                'avg_travel_distance': round(avg_dist_per_car, 2),
                'max_travel_time': round(max_time, 2),
                'min_travel_time': round(min_time, 2),
                'status': 'completed',
                'data_source': os.path.basename(file_path)
            }
            results.append(daily_stat)
            
            print(f"  {single_date.date()}: 车数{vehicle_count}, 总行程{total_travel_dist:.1f}km, 平均{avg_dist_per_car:.1f}km/车")
            
    return results

def import_to_database(results: list):
    db = SessionLocal()
    try:
        imported = 0
        for r in results:
            existing = db.query(TravelSummary).filter(
                TravelSummary.route_no == r['route_no'],
                TravelSummary.data_date == r['data_date']
            ).first()
            
            if existing:
                for k, v in r.items():
                    setattr(existing, k, v)
            else:
                record = TravelSummary(**r)
                db.add(record)
            imported += 1
        db.commit()
        print(f"\n✅ 成功导入 {imported} 条行程数据")
    except Exception as e:
        db.rollback()
        print(f"❌ 导入失败: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python import_travel.py <file> [header]")
        sys.exit(1)
    
    file_path = sys.argv[1]
    header = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    
    results = calculate_travel(file_path, header)
    if not results and header == 2:
        print("Retrying header=0...")
        results = calculate_travel(file_path, 0)
    
    if results:
        import_to_database(results)
    else:
        print("无有效数据")
