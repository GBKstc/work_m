import os
import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
import pandas as pd
from sqlalchemy.orm import Session
from backend.app.models.dataset_models import DataSet
from backend.app.models.base_models import Route, Station, Vehicle, Driver, Depot
from backend.config.settings import settings


class DataSetService:
    """数据集管理服务"""
    
    # 支持的文件类型
    VALID_FILE_TYPES = [
        "ticket_data",
        "pax_15min",
        "operation_detail",
        "schedule_plan",
        "schedule_input",
        "route_info",
        "vehicle_info",
        "station_info",
        "driver_info",
        "depot_info"
    ]
    SYNCABLE_FILE_TYPES = {"route_info", "vehicle_info", "station_info", "driver_info", "depot_info"}
    
    # 支持的文件扩展名
    VALID_EXTENSIONS = [".csv", ".xlsx", ".xls"]
    
    def __init__(self):
        # 确保上传目录存在
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
    
    def save_uploaded_file(
        self, 
        file_content: bytes, 
        original_filename: str, 
        file_type: str
    ) -> str:
        """
        保存上传文件并返回存储路径
        
        Args:
            file_content: 文件内容
            original_filename: 原始文件名
            file_type: 文件类型
            
        Returns:
            存储的相对路径
        """
        # 验证文件类型
        if file_type not in self.VALID_FILE_TYPES:
            raise ValueError(f"Invalid file_type. Must be one of: {self.VALID_FILE_TYPES}")
        
        # 验证文件扩展名
        _, ext = os.path.splitext(original_filename)
        if ext.lower() not in self.VALID_EXTENSIONS:
            raise ValueError(f"Invalid file extension. Must be one of: {self.VALID_EXTENSIONS}")
        
        # 生成版本化文件名: {file_type}_{uuid}_{timestamp}{ext}
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        unique_id = str(uuid.uuid4())[:8]
        new_filename = f"{file_type}_{unique_id}_{timestamp}{ext.lower()}"
        
        # 完整路径
        file_path = os.path.join(settings.UPLOAD_DIR, new_filename)
        
        # 写入文件
        with open(file_path, "wb") as f:
            f.write(file_content)
        
        # 返回相对路径（相对于 data 目录）
        return os.path.join("uploads", new_filename)
    
    def create_dataset(
        self,
        db: Session,
        name: str,
        file_type: str,
        file_path: str,
        original_filename: str,
        file_size: int,
        description: Optional[str] = None,
        uploaded_by: Optional[str] = None,
        data_date: Optional[str] = None
    ) -> DataSet:
        """
        创建数据集记录
        """
        dataset = DataSet(
            id=str(uuid.uuid4()),
            name=name,
            description=description,
            file_type=file_type,
            file_path=file_path,
            original_filename=original_filename,
            file_size=file_size,
            data_date=data_date,
            uploaded_by=uploaded_by
        )
        db.add(dataset)
        db.commit()
        db.refresh(dataset)
        return dataset

    def sync_dataset_to_master(self, db: Session, dataset: DataSet) -> Dict[str, Any]:
        full_path = self.get_full_path(dataset)
        if not os.path.exists(full_path):
            raise FileNotFoundError(f"Data file not found: {full_path}")
        if dataset.file_type not in self.SYNCABLE_FILE_TYPES:
            return {"synced": False, "reason": "file_type_not_syncable"}

        df = self._read_dataframe(full_path)
        if dataset.file_type == "route_info":
            result = self._sync_route_info(db, df)
        elif dataset.file_type == "vehicle_info":
            result = self._sync_vehicle_info(db, df)
        elif dataset.file_type == "station_info":
            result = self._sync_station_info(db, df)
        elif dataset.file_type == "driver_info":
            result = self._sync_driver_info(db, df)
        else:
            result = self._sync_depot_info(db, df)
        db.commit()
        result["synced"] = True
        result["file_type"] = dataset.file_type
        return result
    
    def get_dataset(self, db: Session, dataset_id: str) -> Optional[DataSet]:
        """获取单个数据集"""
        return db.query(DataSet).filter(
            DataSet.id == dataset_id,
            DataSet.is_active == True
        ).first()
    
    def list_datasets(
        self, 
        db: Session, 
        file_type: Optional[str] = None
    ) -> List[DataSet]:
        """列出所有数据集"""
        query = db.query(DataSet).filter(DataSet.is_active == True)
        if file_type:
            query = query.filter(DataSet.file_type == file_type)
        return query.order_by(DataSet.created_at.desc()).all()
    
    def delete_dataset(self, db: Session, dataset_id: str) -> bool:
        """软删除数据集"""
        dataset = db.query(DataSet).filter(DataSet.id == dataset_id).first()
        if dataset:
            dataset.is_active = False
            db.commit()
            return True
        return False
    
    def get_full_path(self, dataset: DataSet) -> str:
        """获取数据集文件的完整路径"""
        return os.path.join(settings.DATA_DIR, dataset.file_path)
    
    def validate_file_exists(self, dataset: DataSet) -> bool:
        """验证数据集文件是否存在"""
        full_path = self.get_full_path(dataset)
        return os.path.exists(full_path)

    def _read_dataframe(self, file_path: str) -> pd.DataFrame:
        _, ext = os.path.splitext(file_path)
        if ext.lower() in [".xlsx", ".xls"]:
            return pd.read_excel(file_path)
        return pd.read_csv(file_path, encoding="utf-8-sig")

    def _pick_column(self, df: pd.DataFrame, candidates: List[str], fuzzy_keywords: Optional[List[str]] = None) -> Optional[str]:
        lower_map = {str(c).strip().lower(): c for c in df.columns}
        for c in candidates:
            hit = lower_map.get(str(c).strip().lower())
            if hit:
                return hit
        if fuzzy_keywords:
            for col in df.columns:
                col_name = str(col).strip().lower()
                if all(k.lower() in col_name for k in fuzzy_keywords):
                    return col
        return None

    def _norm_str(self, value: Any) -> Optional[str]:
        if value is None or pd.isna(value):
            return None
        text = str(value).strip()
        return text or None

    def _to_int(self, value: Any) -> Optional[int]:
        if value is None or pd.isna(value):
            return None
        try:
            return int(float(value))
        except Exception:
            return None

    def _to_float(self, value: Any) -> Optional[float]:
        if value is None or pd.isna(value):
            return None
        try:
            return float(value)
        except Exception:
            return None

    def _to_bool(self, value: Any) -> Optional[bool]:
        if value is None or pd.isna(value):
            return None
        text = str(value).strip().lower()
        if text in {"1", "true", "yes", "y", "是", "首末站"}:
            return True
        if text in {"0", "false", "no", "n", "否"}:
            return False
        return None

    def _get_or_create_route(self, db: Session, route_no: str, route_name: Optional[str] = None) -> Route:
        route = db.query(Route).filter(Route.route_no == route_no).first()
        if route:
            return route
        route = Route(route_no=route_no, route_name=route_name or route_no, is_active=True)
        db.add(route)
        db.flush()
        return route

    def _sync_route_info(self, db: Session, df: pd.DataFrame) -> Dict[str, int]:
        route_no_col = self._pick_column(df, ["route_no", "线路号", "线路编号", "线路", "line_no"], ["线路"])
        if not route_no_col:
            raise ValueError("route_info 缺少线路编号列")
        route_name_col = self._pick_column(df, ["route_name", "线路名称", "line_name"], ["线路", "名称"])
        company_col = self._pick_column(df, ["company", "所属公司"], ["公司"])
        fleet_col = self._pick_column(df, ["fleet", "所属车队", "所属部门"], ["车队"])
        route_type_col = self._pick_column(df, ["route_type", "运营类型"], ["类型"])
        line_status_col = self._pick_column(df, ["line_status", "线路状态"], ["状态"])
        start_station_col = self._pick_column(df, ["start_station", "上行起点"], ["起点"])
        end_station_col = self._pick_column(df, ["end_station", "上行终点"], ["终点"])
        up_len_col = self._pick_column(df, ["upstream_length", "上行里程"], ["上行", "里程"])
        down_len_col = self._pick_column(df, ["down_length", "下行里程"], ["下行", "里程"])

        created = 0
        updated = 0
        for _, row in df.iterrows():
            route_no = self._norm_str(row.get(route_no_col))
            if not route_no:
                continue
            route = db.query(Route).filter(Route.route_no == route_no).first()
            if not route:
                route = Route(route_no=route_no, is_active=True)
                db.add(route)
                created += 1
            else:
                updated += 1
            route.route_name = self._norm_str(row.get(route_name_col)) or route.route_name or route_no
            route.company = self._norm_str(row.get(company_col)) or route.company
            route.fleet = self._norm_str(row.get(fleet_col)) or route.fleet
            route.route_type = self._norm_str(row.get(route_type_col)) or route.route_type
            route.line_status = self._norm_str(row.get(line_status_col)) or route.line_status
            route.start_station = self._norm_str(row.get(start_station_col)) or route.start_station
            route.end_station = self._norm_str(row.get(end_station_col)) or route.end_station
            route.upstream_length = self._to_float(row.get(up_len_col)) if up_len_col else route.upstream_length
            route.down_length = self._to_float(row.get(down_len_col)) if down_len_col else route.down_length
        return {"created": created, "updated": updated}

    def _sync_vehicle_info(self, db: Session, df: pd.DataFrame) -> Dict[str, int]:
        vehicle_no_col = self._pick_column(df, ["vehicle_no", "自编号", "车辆编号", "车牌号"], ["编号"])
        if not vehicle_no_col:
            raise ValueError("vehicle_info 缺少车辆编号列")
        plate_col = self._pick_column(df, ["plate_no", "车牌号"], ["车牌"])
        company_col = self._pick_column(df, ["company", "所属公司"], ["公司"])
        fleet_col = self._pick_column(df, ["fleet", "所属车队", "所属部门"], ["车队"])
        depot_col = self._pick_column(df, ["depot", "场站", "停保场"], ["场"])
        type_col = self._pick_column(df, ["vehicle_type", "车型"], ["车型"])
        fuel_col = self._pick_column(df, ["fuel_type", "能源类型", "燃料类型"], ["能源"])
        seat_col = self._pick_column(df, ["seat_count", "座位数"], ["座位"])
        cap_col = self._pick_column(df, ["capacity", "核定载客", "载客量"], ["载客"])
        route_col = self._pick_column(df, ["route_no", "所属线路", "线路"], ["线路"])

        created = 0
        updated = 0
        for _, row in df.iterrows():
            vehicle_no = self._norm_str(row.get(vehicle_no_col))
            if not vehicle_no:
                continue
            route_id = None
            route_no = self._norm_str(row.get(route_col)) if route_col else None
            if route_no:
                route = self._get_or_create_route(db, route_no)
                route_id = route.id

            vehicle = db.query(Vehicle).filter(Vehicle.vehicle_no == vehicle_no).first()
            if not vehicle:
                vehicle = Vehicle(vehicle_no=vehicle_no, status="available", is_active=True)
                db.add(vehicle)
                created += 1
            else:
                updated += 1
            vehicle.route_id = route_id or vehicle.route_id
            vehicle.plate_no = self._norm_str(row.get(plate_col)) or vehicle.plate_no
            vehicle.company = self._norm_str(row.get(company_col)) or vehicle.company
            vehicle.fleet = self._norm_str(row.get(fleet_col)) or vehicle.fleet
            vehicle.depot = self._norm_str(row.get(depot_col)) or vehicle.depot
            vehicle.vehicle_type = self._norm_str(row.get(type_col)) or vehicle.vehicle_type
            vehicle.fuel_type = self._norm_str(row.get(fuel_col)) or vehicle.fuel_type
            vehicle.seat_count = self._to_int(row.get(seat_col)) if seat_col else vehicle.seat_count
            vehicle.capacity = self._to_int(row.get(cap_col)) if cap_col else vehicle.capacity
        return {"created": created, "updated": updated}

    def _sync_station_info(self, db: Session, df: pd.DataFrame) -> Dict[str, int]:
        route_no_col = self._pick_column(df, ["route_no", "线路号", "线路"], ["线路"])
        station_name_col = self._pick_column(df, ["station_name", "站点名称", "站点"], ["站"])
        if not route_no_col or not station_name_col:
            raise ValueError("station_info 缺少线路或站点列")
        order_col = self._pick_column(df, ["station_order", "站序", "序号"], ["序"])
        direction_col = self._pick_column(df, ["direction", "方向"], ["方向"])
        lon_col = self._pick_column(df, ["longitude", "经度"], ["经度"])
        lat_col = self._pick_column(df, ["latitude", "纬度"], ["纬度"])
        terminal_col = self._pick_column(df, ["is_terminal", "是否首末站"], ["首末"])

        created = 0
        updated = 0
        for _, row in df.iterrows():
            route_no = self._norm_str(row.get(route_no_col))
            station_name = self._norm_str(row.get(station_name_col))
            if not route_no or not station_name:
                continue
            route = self._get_or_create_route(db, route_no)
            station_order = self._to_int(row.get(order_col)) or 0
            direction = self._norm_str(row.get(direction_col)) if direction_col else None

            station = db.query(Station).filter(
                Station.route_id == route.id,
                Station.station_name == station_name,
                Station.station_order == station_order
            ).first()
            if not station:
                station = Station(route_id=route.id, station_name=station_name, station_order=station_order)
                db.add(station)
                created += 1
            else:
                updated += 1
            station.direction = direction or station.direction
            station.longitude = self._to_float(row.get(lon_col)) if lon_col else station.longitude
            station.latitude = self._to_float(row.get(lat_col)) if lat_col else station.latitude
            terminal_val = self._to_bool(row.get(terminal_col)) if terminal_col else None
            if terminal_val is not None:
                station.is_terminal = terminal_val
        return {"created": created, "updated": updated}

    def _sync_driver_info(self, db: Session, df: pd.DataFrame) -> Dict[str, int]:
        employee_col = self._pick_column(df, ["employee_id", "工号"], ["工号"])
        name_col = self._pick_column(df, ["name", "姓名"], ["姓名"])
        if not employee_col or not name_col:
            raise ValueError("driver_info 缺少工号或姓名列")
        phone_col = self._pick_column(df, ["phone", "联系电话", "手机号"], ["电话"])
        license_col = self._pick_column(df, ["license_number", "驾驶证号"], ["驾驶证"])
        company_col = self._pick_column(df, ["company", "所属公司"], ["公司"])
        fleet_col = self._pick_column(df, ["fleet", "所属车队", "所属部门"], ["车队"])

        created = 0
        updated = 0
        for _, row in df.iterrows():
            employee_id = self._norm_str(row.get(employee_col))
            name = self._norm_str(row.get(name_col))
            if not employee_id or not name:
                continue
            driver = db.query(Driver).filter(Driver.employee_id == employee_id).first()
            if not driver:
                driver = Driver(employee_id=employee_id, name=name, status="available", is_active=True)
                db.add(driver)
                created += 1
            else:
                updated += 1
            driver.name = name
            driver.phone = self._norm_str(row.get(phone_col)) or driver.phone
            driver.license_number = self._norm_str(row.get(license_col)) or driver.license_number
            driver.company = self._norm_str(row.get(company_col)) or driver.company
            driver.fleet = self._norm_str(row.get(fleet_col)) or driver.fleet
        return {"created": created, "updated": updated}

    def _sync_depot_info(self, db: Session, df: pd.DataFrame) -> Dict[str, int]:
        name_col = self._pick_column(df, ["name", "场站名称", "场站"], ["场站"])
        if not name_col:
            raise ValueError("depot_info 缺少场站名称列")
        address_col = self._pick_column(df, ["address", "地址"], ["地址"])
        cap_col = self._pick_column(df, ["capacity", "停车能力", "容量"], ["容量"])
        company_col = self._pick_column(df, ["company", "所属公司"], ["公司"])
        service_routes_col = self._pick_column(df, ["service_routes", "服务线路"], ["线路"])
        lon_col = self._pick_column(df, ["longitude", "经度"], ["经度"])
        lat_col = self._pick_column(df, ["latitude", "纬度"], ["纬度"])

        created = 0
        updated = 0
        for _, row in df.iterrows():
            name = self._norm_str(row.get(name_col))
            if not name:
                continue
            depot = db.query(Depot).filter(Depot.name == name).first()
            if not depot:
                depot = Depot(name=name, is_active=True)
                db.add(depot)
                created += 1
            else:
                updated += 1
            depot.address = self._norm_str(row.get(address_col)) or depot.address
            depot.capacity = self._to_int(row.get(cap_col)) if cap_col else depot.capacity
            depot.company = self._norm_str(row.get(company_col)) or depot.company
            depot.service_routes = self._norm_str(row.get(service_routes_col)) or depot.service_routes
            depot.longitude = self._to_float(row.get(lon_col)) if lon_col else depot.longitude
            depot.latitude = self._to_float(row.get(lat_col)) if lat_col else depot.latitude
        return {"created": created, "updated": updated}


dataset_service = DataSetService()
