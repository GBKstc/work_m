"""
驾驶员扶轮时间导入脚本 (Driver Wheel Time Analysis)
计算驾驶员每日总扶轮时间（运营+空驶），并生成箱线图统计数据的分布指标
"""
import sys
import os
import pandas as pd
import numpy as np

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import DriverTimeSummary

def calculate_driver_time(file_path: str, header_row: int = 1):
    print(f"读取文件: {file_path}")
    try:
        # 尝试读取，有些文件可能header不一样
        df = pd.read_excel(file_path, header=header_row, sheet_name='sheet1')
    except Exception as e:
        print(f"读取失败 (header={header_row}): {e}")
        return []

    # 检查列
    required = ["开始时间", "结束时间", "计划时间", "司机", "线路"]
    missing = [c for c in required if c not in df.columns]
    
    if missing:
        print(f"缺少列: {missing}")
        return []

    time_cols = ["开始时间", "结束时间", "计划时间"]
    df[time_cols] = df[time_cols].apply(pd.to_datetime)
    
    results = []
    grouped = df.groupby('线路')
    
    for line, group in grouped:
        print(f"\n处理线路 (驾驶员): {line}")
        min_date = group["计划时间"].dt.date.min()
        max_date = group["计划时间"].dt.date.max()
        
        for single_date in pd.date_range(min_date, max_date):
            # 筛选当日数据 (不分趟次，全部算作扶轮时间)
            # 注意: 如果需要排除非工作的趟次，需根据业务定义。通常运营(1)和空驶(0)都算。
            daily_filter = (group["计划时间"].dt.date == single_date.date())
            filtered = group[daily_filter].copy()
            
            if filtered.empty:
                continue
                
            # 计算单次时长 (秒)
            filtered['duration_sec'] = (filtered['结束时间'] - filtered['开始时间']).dt.total_seconds()
            
            # 按司机汇总当日总时长
            driver_stats = filtered.groupby('司机')['duration_sec'].sum()
            
            if driver_stats.empty:
                continue
            
            # 转换为分钟
            driver_mins = driver_stats / 60
            
            # 计算分布统计 (Boxplot所需: min, Q1, median, Q3, max)
            stats = driver_mins.describe(percentiles=[0.25, 0.5, 0.75])
            
            # 保存统计结果
            daily_stat = {
                'route_no': str(line),
                'data_date': str(single_date.date()),
                'driver_count': int(stats['count']),
                'avg_work_time': round(stats['mean'], 2),
                'min_work_time': round(stats['min'], 2),
                'q1_work_time': round(stats['25%'], 2),
                'median_work_time': round(stats['50%'], 2),
                'q3_work_time': round(stats['75%'], 2),
                'max_work_time': round(stats['max'], 2),
                'status': 'completed',
                'data_source': os.path.basename(file_path)
            }
            results.append(daily_stat)
            
            print(f"  {single_date.date()}: 司机{int(stats['count'])}人, 中位时长{stats['50%']:.1f}分")
            
    return results

def import_to_database(results: list):
    db = SessionLocal()
    try:
        imported = 0
        for r in results:
            existing = db.query(DriverTimeSummary).filter(
                DriverTimeSummary.route_no == r['route_no'],
                DriverTimeSummary.data_date == r['data_date']
            ).first()
            
            if existing:
                for k, v in r.items():
                    setattr(existing, k, v)
            else:
                record = DriverTimeSummary(**r)
                db.add(record)
            imported += 1
        db.commit()
        print(f"\n✅ 成功导入 {imported} 条驾驶员统计数据")
    except Exception as e:
        db.rollback()
        print(f"❌ 导入失败: {e}")
    finally:
        db.close()

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python import_driver_time.py <file> [header]")
        sys.exit(1)
    
    file_path = sys.argv[1]
    # 默认header=1 (原始脚本逻辑)，但我们的新脚本通常兼容header=0/2
    # 原始脚本里 header=1. 我们的import_deadhead header=2.
    # 我会尝试 header argument.
    header = int(sys.argv[2]) if len(sys.argv) > 2 else 0 # Default try 0 first if generic, but here default 0
    
    # 尝试多种header策略
    results = calculate_driver_time(file_path, header)
    if not results:
        # Try finding row "开始时间"
        print("尝试自动探测Header...")
        try:
           df_tmp = pd.read_excel(file_path, header=None)
           # Find row with "开始时间"
           for idx, row in df_tmp.iterrows():
               if "开始时间" in row.values:
                   print(f"Detect header at row {idx}")
                   results = calculate_driver_time(file_path, idx)
                   break
        except:
            pass
            
    if results:
        import_to_database(results)
    else:
        print("无有效数据")
