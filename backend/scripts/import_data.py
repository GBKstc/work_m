"""
数据导入脚本 - 从 Excel 文件导入基础数据到数据库
"""
import os
import sys
import pandas as pd
from datetime import datetime

# Add project root to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '../..')))

from backend.app.db import SessionLocal, engine, Base
from backend.app.models.base_models import Route, Station, Vehicle, Departure
from backend.config.settings import settings


def import_routes(xlsx_path: str):
    """
    导入线路站点信息
    Expected columns in Excel: 线路号, 线路名称, 所属公司, 站点名称, 站序, 方向 等
    """
    db = SessionLocal()
    try:
        print(f"Reading routes from: {xlsx_path}")
        # Try header=1 first (common for exports with merged title row)
        df = pd.read_excel(xlsx_path, header=1)
        print(f"Columns found: {df.columns.tolist()}")
        
        # 根据实际列名调整
        route_col = None
        for col in ['线路号', '线路', 'route_no', 'RouteNo']:
            if col in df.columns:
                route_col = col
                break
        
        if not route_col:
            print(f"Warning: No route column found. Using first column: {df.columns[0]}")
            route_col = df.columns[0]
        
        # 获取唯一线路
        routes = df[route_col].dropna().unique()
        print(f"Found {len(routes)} unique routes")
        
        imported = 0
        for route_no in routes:
            route_no_str = str(route_no).strip()
            if not route_no_str:
                continue
                
            # 检查是否已存在
            existing = db.query(Route).filter(Route.route_no == route_no_str).first()
            if existing:
                continue
            
            # 创建新线路
            new_route = Route(
                route_no=route_no_str,
                route_name=route_no_str,
                is_active=True
            )
            db.add(new_route)
            imported += 1
        
        db.commit()
        print(f"Imported {imported} routes")
        
        # 导入站点
        station_col = None
        for col in ['站点名称', '站点', 'station_name', 'StationName']:
            if col in df.columns:
                station_col = col
                break
        
        if station_col:
            order_col = None
            for col in ['站序', '序号', 'order', 'station_order']:
                if col in df.columns:
                    order_col = col
                    break
            
            direction_col = None
            for col in ['方向', 'direction']:
                if col in df.columns:
                    direction_col = col
                    break
            
            station_count = 0
            for _, row in df.iterrows():
                route_no_str = str(row[route_col]).strip()
                station_name = str(row[station_col]).strip() if pd.notna(row[station_col]) else None
                
                if not station_name:
                    continue
                
                route = db.query(Route).filter(Route.route_no == route_no_str).first()
                if not route:
                    continue
                
                station_order = int(row[order_col]) if order_col and pd.notna(row[order_col]) else 0
                direction = str(row[direction_col]) if direction_col and pd.notna(row[direction_col]) else None
                
                # 检查是否已存在
                existing = db.query(Station).filter(
                    Station.route_id == route.id,
                    Station.station_name == station_name,
                    Station.station_order == station_order
                ).first()
                if existing:
                    continue
                
                new_station = Station(
                    route_id=route.id,
                    station_name=station_name,
                    station_order=station_order,
                    direction=direction
                )
                db.add(new_station)
                station_count += 1
            
            db.commit()
            print(f"Imported {station_count} stations")
        
    except Exception as e:
        print(f"Error importing routes: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def import_vehicles(xlsx_path: str):
    """
    导入车辆台账
    Expected columns: 车牌号/车辆编号, 所属公司, 车队, 场站, 车型, 能源类型 等
    """
    db = SessionLocal()
    try:
        print(f"Reading vehicles from: {xlsx_path}")
        df = pd.read_excel(xlsx_path)
        print(f"Columns found: {df.columns.tolist()}")
        
        # 查找车辆编号列
        vehicle_col = None
        for col in ['车牌号', '车辆编号', '自编号', 'vehicle_no', 'VehicleNo']:
            if col in df.columns:
                vehicle_col = col
                break
        
        if not vehicle_col:
            print(f"Warning: No vehicle column found. Using first column: {df.columns[0]}")
            vehicle_col = df.columns[0]
        
        # 查找其他列
        company_col = next((c for c in df.columns if '公司' in str(c)), None)
        fleet_col = next((c for c in df.columns if '车队' in str(c)), None)
        depot_col = next((c for c in df.columns if '场站' in str(c) or '停保场' in str(c)), None)
        type_col = next((c for c in df.columns if '车型' in str(c)), None)
        fuel_col = next((c for c in df.columns if '能源' in str(c) or '燃料' in str(c)), None)
        route_col = next((c for c in df.columns if '线路' in str(c)), None)
        
        imported = 0
        for _, row in df.iterrows():
            vehicle_no = str(row[vehicle_col]).strip() if pd.notna(row[vehicle_col]) else None
            if not vehicle_no:
                continue
            
            # 检查是否已存在
            existing = db.query(Vehicle).filter(Vehicle.vehicle_no == vehicle_no).first()
            if existing:
                continue
            
            # 如果有线路信息，尝试关联
            route_id = None
            if route_col and pd.notna(row[route_col]):
                route_no = str(row[route_col]).strip()
                route = db.query(Route).filter(Route.route_no == route_no).first()
                if route:
                    route_id = route.id
            
            new_vehicle = Vehicle(
                vehicle_no=vehicle_no,
                route_id=route_id,
                company=str(row[company_col]).strip() if company_col and pd.notna(row[company_col]) else None,
                fleet=str(row[fleet_col]).strip() if fleet_col and pd.notna(row[fleet_col]) else None,
                depot=str(row[depot_col]).strip() if depot_col and pd.notna(row[depot_col]) else None,
                vehicle_type=str(row[type_col]).strip() if type_col and pd.notna(row[type_col]) else None,
                fuel_type=str(row[fuel_col]).strip() if fuel_col and pd.notna(row[fuel_col]) else None,
                status="available",
                is_active=True
            )
            db.add(new_vehicle)
            imported += 1
        
        db.commit()
        print(f"Imported {imported} vehicles")
        
    except Exception as e:
        print(f"Error importing vehicles: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def import_departures(folder_path: str, limit: int = None):
    """
    导入发车表
    从排班明细文件夹中读取所有发车表
    """
    db = SessionLocal()
    try:
        print(f"Reading departures from folder: {folder_path}")
        
        files = [f for f in os.listdir(folder_path) if f.endswith(('.xlsx', '.xls'))]
        if limit:
            files = files[:limit]
        
        print(f"Found {len(files)} departure files")
        
        total_imported = 0
        for filename in files:
            filepath = os.path.join(folder_path, filename)
            
            # 从文件名提取线路号
            # 文件名格式如: "65路.xlsx", "大洼10路.xlsx", "2025-03-29+34+路发车表.xls"
            route_no = None
            name_part = filename.replace('.xlsx', '').replace('.xls', '')
            
            # 尝试提取线路号
            if '路' in name_part:
                # Split by common delimiters
                parts = name_part.replace('+', ' ').split()
                for part in parts:
                    if '路' in part:
                        route_no = part
                        break
            
            if not route_no:
                print(f"  Skipping {filename}: cannot extract route number")
                continue
            
            # 查找线路
            route = db.query(Route).filter(Route.route_no == route_no).first()
            if not route:
                # 自动创建线路
                route = Route(route_no=route_no, route_name=route_no, is_active=True)
                db.add(route)
                db.commit()
            
            try:
                df = pd.read_excel(filepath)
                
                # 查找时间列
                time_col = None
                for col in df.columns:
                    col_str = str(col)
                    if '时间' in col_str or '发车' in col_str or ':' in col_str:
                        time_col = col
                        break
                
                if not time_col and len(df.columns) > 0:
                    # 尝试第一列
                    time_col = df.columns[0]
                
                if not time_col:
                    print(f"  Skipping {filename}: no time column found")
                    continue
                
                file_imported = 0
                for _, row in df.iterrows():
                    time_val = row[time_col]
                    if pd.isna(time_val):
                        continue
                    
                    # 转换时间格式
                    time_str = str(time_val).strip()
                    if not time_str or time_str == 'nan':
                        continue
                    
                    # 处理 datetime 对象
                    if isinstance(time_val, datetime):
                        time_str = time_val.strftime("%H:%M")
                    elif ':' not in time_str:
                        continue
                    
                    new_departure = Departure(
                        route_id=route.id,
                        departure_time=time_str,
                        is_active=True
                    )
                    db.add(new_departure)
                    file_imported += 1
                
                db.commit()
                total_imported += file_imported
                print(f"  {filename}: imported {file_imported} departures")
                
            except Exception as e:
                print(f"  Error reading {filename}: {e}")
                continue
        
        print(f"Total imported: {total_imported} departures")
        
    except Exception as e:
        print(f"Error importing departures: {e}")
        db.rollback()
        raise
    finally:
        db.close()


def main():
    """主入口"""
    print("=" * 60)
    print("Data Import Script")
    print("=" * 60)
    
    # 确保表存在
    from backend.app.models.base_models import Route, Station, Vehicle, Departure
    Base.metadata.create_all(bind=engine)
    print("Database tables ready.")
    
    # 导入线路站点
    routes_file = os.path.join(settings.DATA_DIR, "线路站点信息2026年1月12日.xlsx")
    if os.path.exists(routes_file):
        print("\n--- Importing Routes ---")
        import_routes(routes_file)
    else:
        print(f"Routes file not found: {routes_file}")
    
    # 导入车辆
    vehicles_file = os.path.join(settings.DATA_DIR, "集团车辆台账20251203.xlsx")
    if os.path.exists(vehicles_file):
        print("\n--- Importing Vehicles ---")
        import_vehicles(vehicles_file)
    else:
        print(f"Vehicles file not found: {vehicles_file}")
    
    # 导入发车表 (限制前10个文件以避免太慢)
    departures_folder = os.path.join(settings.DATA_DIR, "排班明细2026年1月12日")
    if os.path.exists(departures_folder):
        print("\n--- Importing Departures (first 10 files) ---")
        import_departures(departures_folder, limit=10)
    else:
        print(f"Departures folder not found: {departures_folder}")
    
    print("\n" + "=" * 60)
    print("Import completed!")
    print("=" * 60)


if __name__ == "__main__":
    main()
