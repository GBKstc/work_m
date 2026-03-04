"""
空驶分析导入脚本
计算空驶时间与空驶距离，并导入数据库
"""
import sys
import os
import pandas as pd
import argparse

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import DeadheadSummary

def calculate_deadhead(file_path: str, header_row: int = 2):
    print(f"读取文件: {file_path}")
    try:
        df = pd.read_excel(file_path, header=header_row, sheet_name='sheet1')
    except Exception as e:
        print(f"读取失败 (header={header_row}): {e}")
        return []

    # 检查列
    # 需要: 开始时间, 结束时间, 计划时间, 趟次, GPS里程, 车号, 线路
    required = ["开始时间", "结束时间", "计划时间", "趟次", "GPS里程", "车号", "线路"]
    missing = [c for c in required if c not in df.columns]
    if missing:
        # 尝试兼容: 有些表可能叫 "里程" 或 "实际里程"
        if "GPS里程" not in df.columns and "里程" in df.columns:
            df.rename(columns={"里程": "GPS里程"}, inplace=True)
            missing = [c for c in required if c not in df.columns]
        
        if missing:
            print(f"缺少列: {missing}")
            return []

    time_cols = ["开始时间", "结束时间", "计划时间"]
    df[time_cols] = df[time_cols].apply(pd.to_datetime)
    df['车号'] = pd.to_numeric(df['车号'], errors='coerce').astype('Int64')
    
    # 确保 GPS里程 是数值
    df['GPS里程'] = pd.to_numeric(df['GPS里程'], errors='coerce').fillna(0)

    results = []
    grouped = df.groupby('线路')
    
    for line, group in grouped:
        print(f"\n处理线路: {line}")
        min_date = group["计划时间"].dt.date.min()
        max_date = group["计划时间"].dt.date.max()
        
        for single_date in pd.date_range(min_date, max_date):
            # 筛选当日且趟次==0 (空驶)
            daily_filter = (group["计划时间"].dt.date == single_date.date()) & (group["趟次"] == 0)
            filtered = group[daily_filter].copy()
            
            if filtered.empty:
                continue
                
            # 计算空驶时间 (秒)
            filtered['空驶时间秒'] = (filtered['结束时间'] - filtered['开始时间']).dt.total_seconds()
            
            # 按车号汇总
            car_stats = filtered.groupby('车号').agg(
                总趟次=('开始时间', 'size'),
                总空驶时间秒=('空驶时间秒', 'sum'),
                总空驶距离=('GPS里程', 'sum')
            ).reset_index()
            
            if car_stats.empty:
                continue
                
            # 计算单车平均值 (用于排序/最值 - 这里逻辑是按照 "平均每车当日空驶累积量")
            # 转换为分钟
            car_stats['总空驶时间分'] = car_stats['总空驶时间秒'] / 60
            
            # 线路级汇总 (当日)
            total_deadhead_trips = car_stats['总趟次'].sum()
            total_deadhead_time = car_stats['总空驶时间分'].sum()
            total_deadhead_dist = car_stats['总空驶距离'].sum()
            vehicle_count = len(car_stats)
            
            avg_time_per_car = total_deadhead_time / vehicle_count if vehicle_count > 0 else 0
            avg_dist_per_car = total_deadhead_dist / vehicle_count if vehicle_count > 0 else 0
            
            max_time = car_stats['总空驶时间分'].max()
            min_time = car_stats['总空驶时间分'].min()
            
            daily_stat = {
                'route_no': str(line),
                'data_date': str(single_date.date()),
                'vehicle_count': int(vehicle_count),
                'total_deadhead_trips': int(total_deadhead_trips),
                'total_deadhead_time': round(total_deadhead_time, 2),
                'total_deadhead_distance': round(total_deadhead_dist, 2),
                'avg_deadhead_time': round(avg_time_per_car, 2),
                'avg_deadhead_distance': round(avg_dist_per_car, 2),
                'max_deadhead_time': round(max_time, 2),
                'min_deadhead_time': round(min_time, 2),
                'status': 'completed',
                'data_source': os.path.basename(file_path)
            }
            results.append(daily_stat)
            
            print(f"  {single_date.date()}: 车数{vehicle_count}, 总空驶{total_deadhead_dist:.1f}km, 平均{avg_dist_per_car:.1f}km/车")
            
    return results

def import_to_database(results: list):
    db = SessionLocal()
    try:
        imported = 0
        for r in results:
            existing = db.query(DeadheadSummary).filter(
                DeadheadSummary.route_no == r['route_no'],
                DeadheadSummary.data_date == r['data_date']
            ).first()
            
            if existing:
                for k, v in r.items():
                    setattr(existing, k, v)
            else:
                record = DeadheadSummary(**r)
                db.add(record)
            imported += 1
        db.commit()
        print(f"\n✅ 成功导入 {imported} 条空驶数据")
    except Exception as e:
        db.rollback()
        print(f"❌ 导入失败: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python import_deadhead.py <file> [header]")
        sys.exit(1)
    
    file_path = sys.argv[1]
    header = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    
    results = calculate_deadhead(file_path, header)
    if not results and header == 2:
        print("Retrying header=0...")
        results = calculate_deadhead(file_path, 0)
    
    if results:
        import_to_database(results)
    else:
        print("无有效数据")
