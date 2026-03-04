"""
客流数据导入脚本 - 从计算结果 CSV 导入客流汇总数据
"""
import sys
import os
import uuid
import pandas as pd
from datetime import datetime

sys.path.append(os.getcwd())

from backend.app.db import SessionLocal, engine, Base
from backend.app.models.base_models import PassengerFlowSummary, Route


def import_passenger_flow(csv_path: str, data_source: str = None):
    """
    导入客流计算结果 CSV
    
    CSV 格式示例:
    route_no, data_date, time_slot, passenger_count, direction
    101路, 2026-01-12, 08:00, 450, 上行
    101路, 2026-01-12, 08:00, 380, 下行
    """
    db = SessionLocal()
    try:
        print(f"Reading passenger flow data from: {csv_path}")
        df = pd.read_csv(csv_path)
        print(f"Columns found: {df.columns.tolist()}")
        print(f"Rows: {len(df)}")
        
        # 列名映射
        route_col = next((c for c in df.columns if '线路' in c or 'route' in c.lower()), None)
        date_col = next((c for c in df.columns if '日期' in c or 'date' in c.lower()), None)
        time_col = next((c for c in df.columns if '时段' in c or 'time' in c.lower() or '时间' in c), None)
        count_col = next((c for c in df.columns if '客流' in c or 'count' in c.lower() or '人次' in c), None)
        direction_col = next((c for c in df.columns if '方向' in c or 'direction' in c.lower()), None)
        
        if not route_col or not date_col or not count_col:
            print(f"Error: Missing required columns. Need route, date, count columns.")
            print(f"Found: route={route_col}, date={date_col}, count={count_col}")
            return
        
        # 确保表存在
        Base.metadata.create_all(bind=engine)
        
        imported = 0
        for _, row in df.iterrows():
            route_no = str(row[route_col]).strip() if pd.notna(row[route_col]) else None
            data_date = str(row[date_col]).strip() if pd.notna(row[date_col]) else None
            
            if not route_no or not data_date:
                continue
            
            # 查找线路 ID
            route = db.query(Route).filter(Route.route_no == route_no).first()
            route_id = route.id if route else None
            
            time_slot = str(row[time_col]).strip() if time_col and pd.notna(row[time_col]) else None
            passenger_count = int(row[count_col]) if pd.notna(row[count_col]) else 0
            direction = str(row[direction_col]).strip() if direction_col and pd.notna(row[direction_col]) else None
            
            flow = PassengerFlowSummary(
                id=str(uuid.uuid4()),
                route_id=route_id,
                data_date=data_date,
                time_slot=time_slot,
                passenger_count=passenger_count,
                direction=direction,
                data_source=data_source or os.path.basename(csv_path),
                created_at=datetime.utcnow()
            )
            db.add(flow)
            imported += 1
        
        db.commit()
        print(f"Imported {imported} passenger flow records")
        
    except Exception as e:
        print(f"Error importing passenger flow: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def main():
    """主入口"""
    import argparse
    parser = argparse.ArgumentParser(description='Import passenger flow CSV')
    parser.add_argument('csv_path', help='Path to the CSV file')
    parser.add_argument('--source', help='Data source name', default=None)
    
    args = parser.parse_args()
    
    if not os.path.exists(args.csv_path):
        print(f"Error: File not found: {args.csv_path}")
        return
    
    import_passenger_flow(args.csv_path, args.source)


if __name__ == "__main__":
    main()
