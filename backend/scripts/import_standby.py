"""
待班时长计算与导入脚本
从单车运营明细Excel计算待班时长，并导入到数据库
"""
import sys
import os
import pandas as pd
from datetime import datetime
import argparse

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import StandbySummary

def calculate_standby(file_path: str, header_row: int = 2):
    """
    从Excel文件计算待班时长
    """
    print(f"读取文件: {file_path}")
    try:
        df = pd.read_excel(file_path, header=header_row, sheet_name='sheet1')
    except Exception as e:
        print(f"读取失败 (header={header_row}): {e}")
        return []
    
    # 检查列是否存在
    required_cols = ["开始时间", "结束时间", "计划时间", "车号", "线路", "趟次"]
    missing = [c for c in required_cols if c not in df.columns]
    if missing:
        print(f"缺少列: {missing}")
        return []

    # 时间字段转换
    time_cols = ["开始时间", "结束时间", "计划时间"]
    df[time_cols] = df[time_cols].apply(pd.to_datetime)
    
    # 车号转换
    df['车号'] = pd.to_numeric(df['车号'], errors='coerce').astype('Int64')
    
    results = []
    
    # 按线路分组
    grouped = df.groupby('线路')
    
    for line, group in grouped:
        print(f"\n处理线路: {line}")
        
        # 筛选有效时间记录
        valid_data = group.dropna(subset=['开始时间', '结束时间']).copy()
        if valid_data.empty:
            continue
            
        min_date = valid_data["开始时间"].dt.date.min()
        max_date = valid_data["开始时间"].dt.date.max()
        
        for single_date in pd.date_range(min_date, max_date):
            day_data = valid_data[
                (valid_data["开始时间"].dt.date == single_date.date())
            ].copy()
            
            if day_data.empty:
                continue
            
            # 按车号分组
            car_stats = day_data.groupby('车号').agg(
                总行程秒=('开始时间', lambda starts: sum(
                    (day_data.loc[starts.index, '结束时间'] - starts).dt.total_seconds()
                )),
                首班=('开始时间', 'min'),
                末班=('结束时间', 'max')
            ).reset_index()
            
            # 计算指标 (分钟)
            car_stats['总工作分钟'] = (car_stats['末班'] - car_stats['首班']).dt.total_seconds() / 60
            car_stats['总行程分钟'] = car_stats['总行程秒'] / 60
            car_stats['总待班分钟'] = car_stats['总工作分钟'] - car_stats['总行程分钟']
            
            # 过滤异常 (工作时间 <= 0.1分钟)
            car_stats = car_stats[car_stats['总工作分钟'] > 0.1]
            
            if car_stats.empty:
                continue
                
            car_stats['待班占比'] = car_stats['总待班分钟'] / car_stats['总工作分钟']
            
            # 当日线路统计
            daily_stat = {
                'route_no': str(line),
                'data_date': str(single_date.date()),
                'vehicle_count': len(car_stats),
                'avg_wait_time': round(car_stats['总待班分钟'].mean(), 2),
                'avg_work_time': round(car_stats['总工作分钟'].mean(), 2),
                'avg_wait_ratio': round(car_stats['待班占比'].mean(), 4),
                'max_wait_time': round(car_stats['总待班分钟'].max(), 2),
                'min_wait_time': round(car_stats['总待班分钟'].min(), 2),
                'status': 'completed',
                'data_source': os.path.basename(file_path)
            }
            results.append(daily_stat)
            
            print(f"  {single_date.date()}: 车数{daily_stat['vehicle_count']}, 待班占比{daily_stat['avg_wait_ratio']*100:.2f}%")
            
    return results

def import_to_database(results: list):
    db = SessionLocal()
    try:
        imported = 0
        for r in results:
            # 检查重复
            existing = db.query(StandbySummary).filter(
                StandbySummary.route_no == r['route_no'],
                StandbySummary.data_date == r['data_date']
            ).first()
            
            if existing:
                existing.vehicle_count = r['vehicle_count']
                existing.avg_wait_time = r['avg_wait_time']
                existing.avg_work_time = r['avg_work_time']
                existing.avg_wait_ratio = r['avg_wait_ratio']
                existing.max_wait_time = r['max_wait_time']
                existing.min_wait_time = r['min_wait_time']
                existing.status = r['status']
                existing.data_source = r['data_source']
            else:
                record = StandbySummary(
                    route_no=r['route_no'],
                    data_date=r['data_date'],
                    vehicle_count=r['vehicle_count'],
                    avg_wait_time=r['avg_wait_time'],
                    avg_work_time=r['avg_work_time'],
                    avg_wait_ratio=r['avg_wait_ratio'],
                    max_wait_time=r['max_wait_time'],
                    min_wait_time=r['min_wait_time'],
                    status=r['status'],
                    data_source=r['data_source']
                )
                db.add(record)
            imported += 1
        db.commit()
        print(f"\n✅ 成功导入 {imported} 条待班数据")
    except Exception as e:
        db.rollback()
        print(f"❌ 导入失败: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python backend/scripts/import_standby.py <excel_file_path> [header_row]")
        sys.exit(1)
        
    file_path = sys.argv[1]
    header_row = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    
    results = calculate_standby(file_path, header_row)
    if not results and header_row == 2:
         # Retry with header 0
         print("尝试 header=0...")
         results = calculate_standby(file_path, 0)
         
    if results:
        import_to_database(results)
    else:
        print("无有效数据")
