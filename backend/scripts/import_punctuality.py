"""
准点率计算与导入脚本
从单车运营明细Excel计算准点率，并导入到数据库

用法:
  python backend/scripts/import_punctuality.py <excel_file_path>

Excel文件要求:
  - 包含列: 线路, 车号, 计划时间, 开始时间, 趟次
  - header在第2行 (header=2) 或第0行 (header=0)
"""
import sys
import os
import uuid
import pandas as pd
from datetime import datetime

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import PunctualitySummary


def calculate_punctuality(file_path: str, header_row: int = 2):
    """
    从Excel文件计算准点率
    
    Args:
        file_path: Excel文件路径
        header_row: 表头行号 (0-indexed)
    
    Returns:
        list: 每条线路每天的准点率统计结果
    """
    print(f"读取文件: {file_path}")
    df = pd.read_excel(file_path, header=header_row, sheet_name='sheet1')
    
    # 时间字段转换
    time_cols = ["开始时间", "计划时间"]
    df[time_cols] = df[time_cols].apply(pd.to_datetime)
    
    results = []
    
    # 按线路分组
    grouped = df.groupby('线路')
    
    for line, group in grouped:
        print(f"\n处理线路: {line}")
        
        # 获取日期范围
        min_date = group["计划时间"].dt.date.min()
        max_date = group["计划时间"].dt.date.max()
        
        for single_date in pd.date_range(min_date, max_date):
            # 筛选当天的首趟班次
            filtered = group[
                (group["计划时间"].dt.date == single_date.date()) &
                (group["趟次"] == 1)
            ].copy()
            
            if filtered.empty:
                continue
            
            # 计算时间差（秒）
            filtered['时间差秒数'] = (filtered['开始时间'] - filtered['计划时间']).dt.total_seconds()
            
            # 判断准点 (±120秒内)
            filtered['准点'] = (filtered['时间差秒数'] >= -120) & (filtered['时间差秒数'] <= 120)
            
            # 统计
            total_trips = len(filtered)
            on_time_trips = int(filtered['准点'].sum())
            punctuality_rate = round((on_time_trips / total_trips * 100), 2) if total_trips > 0 else 0
            
            results.append({
                'route_no': str(line),
                'data_date': str(single_date.date()),
                'total_trips': total_trips,
                'on_time_trips': on_time_trips,
                'punctuality_rate': punctuality_rate,
                'status': 'completed',
                'data_source': os.path.basename(file_path)
            })
            
            print(f"  {single_date.date()}: {on_time_trips}/{total_trips} = {punctuality_rate}%")
    
    return results


def import_to_database(results: list):
    """将计算结果导入数据库"""
    db = SessionLocal()
    try:
        imported = 0
        for r in results:
            # 检查是否已存在
            existing = db.query(PunctualitySummary).filter(
                PunctualitySummary.route_no == r['route_no'],
                PunctualitySummary.data_date == r['data_date']
            ).first()
            
            if existing:
                # 更新现有记录
                existing.total_trips = r['total_trips']
                existing.on_time_trips = r['on_time_trips']
                existing.punctuality_rate = r['punctuality_rate']
                existing.status = r['status']
                existing.data_source = r['data_source']
            else:
                # 创建新记录
                record = PunctualitySummary(
                    route_no=r['route_no'],
                    data_date=r['data_date'],
                    total_trips=r['total_trips'],
                    on_time_trips=r['on_time_trips'],
                    punctuality_rate=r['punctuality_rate'],
                    status=r['status'],
                    data_source=r['data_source']
                )
                db.add(record)
            imported += 1
        
        db.commit()
        print(f"\n✅ 成功导入 {imported} 条准点率记录")
        
    except Exception as e:
        db.rollback()
        print(f"❌ 导入失败: {e}")
        raise
    finally:
        db.close()


def main():
    if len(sys.argv) < 2:
        print("用法: python backend/scripts/import_punctuality.py <excel_file_path> [header_row]")
        print("  header_row: 表头行号，默认为2")
        sys.exit(1)
    
    file_path = sys.argv[1]
    header_row = int(sys.argv[2]) if len(sys.argv) > 2 else 2
    
    if not os.path.exists(file_path):
        print(f"❌ 文件不存在: {file_path}")
        sys.exit(1)
    
    results = calculate_punctuality(file_path, header_row)
    
    if results:
        import_to_database(results)
        
        # 显示汇总
        total_trips = sum(r['total_trips'] for r in results)
        on_time_trips = sum(r['on_time_trips'] for r in results)
        avg_rate = round((on_time_trips / total_trips * 100), 2) if total_trips > 0 else 0
        print(f"\n📊 汇总: 总趟次 {total_trips}, 准点趟次 {on_time_trips}, 平均准点率 {avg_rate}%")
    else:
        print("⚠️ 未生成任何统计结果，请检查数据")


if __name__ == "__main__":
    main()
