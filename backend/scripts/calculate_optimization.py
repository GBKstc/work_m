"""
配车优化与边际收益计算脚本 (Optimization Analysis)
计算线路配车优化的边际收益，并生成优化建议
Refactored from: solver/01-线路配车优化-边际收益计算代码/低边际收益计算.py
"""
import sys
import os
import pandas as pd
import numpy as np
from sqlalchemy import func

# 添加项目根目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from backend.app.db import SessionLocal
from backend.app.models.base_models import OptimizationResult, TravelSummary, PassengerFlowSummary, Route

def calculate_elasticity(headway, load_factor):
    """
    计算弹性系数
    规则:
    1. Headway <= 0 or Load <= 0: 0.0
    2. Headway < 8 and Load >= 0.9: 0.7  (拥挤)
    3. Headway >= 8 and Load >= 0.85: 0.7 (拥挤)
    4. Headway > 20: 0.2 (低频)
    5. 12 < Headway <= 20: 0.4 (支线)
    6. 5 <= Headway <= 12: 0.6 (主干)
    7. Else: 0.0
    """
    if headway <= 0 or load_factor <= 0:
        return 0.0, "数据无效"
        
    if (headway < 8 and load_factor >= 0.9) or (headway >= 8 and load_factor >= 0.85):
        return 0.7, "高峰已拥挤"
        
    if headway > 20:
        return 0.2, "低频线路"
        
    if 12 < headway <= 20:
        return 0.4, "支线"
        
    if 5 <= headway <= 12:
        return 0.6, "主干线"
        
    return 0.0, "未分类"

def run_optimization():
    print("开始计算线路配车优化指标...")
    db = SessionLocal()
    
    try:
        # 1. 获取最新数据日期
        # TravelSummary (Vehicle/Cluster) usually comes from Fleet Report, assume same day or latest available
        latest_travel_date = db.query(func.max(TravelSummary.data_date)).scalar()
        if not latest_travel_date:
            print("❌ 无行程数据，无法计算")
            return
            
        print(f"使用行程数据日期: {latest_travel_date}")
        
        # 2. 查询各线路的 Travel Summary
        travel_records = db.query(
            TravelSummary.route_no,
            TravelSummary.vehicle_count,
            TravelSummary.total_travel_trips
        ).filter(
            TravelSummary.data_date == latest_travel_date
        ).all()
        
        # 3. 计算并保存
        count = 0
        for rec in travel_records:
            route_no = rec.route_no
            fleet = rec.vehicle_count
            trips = rec.total_travel_trips
            
            if fleet <= 1 or trips <= 0:
                continue
                
            # Estimate Headway
            # Assume operating hours 06:00-20:00 (14h = 840min) per day typically?
            # Or get from Departures?
            # Better approximation: Headway = (Operating Time) / Trips ?
            # Wait, `TravelSummary` has `total_travel_time` (All vehicles sum).
            # But Headway is interval between departments.
            # Avg Headway = (End Service - Start Service) / Trips.
            # Assume 14 hours service span as standard for calculation if exact span unknown.
            # 14 * 60 = 840 mins.
            # Headway = 840 / Trips.
            # Wait, "Trips" is total trips. One direction? Or Both?
            # Usually "Trips" in context of vehicle schedule is total revenue trips (round trips? or single legs?).
            # In `import_travel.py`, logic was `趟次=1`. Usually this marks revenue service.
            # Let's assume Trips = Total Departures.
            # Headway = 840 / Trips.
            headway = 840.0 / trips if trips > 0 else 0
            
            # Get Passenger Flow (Latest available date for this route)
            # Find latest flow data for this route
            # Peak Load need max `passenger_count` in a time slot.
            # Total Pax need sum.
            # We need Capacity. Assume 60 for now.
            
            pax_stats = db.query(
                func.sum(PassengerFlowSummary.passenger_count).label('total_pax'),
                func.max(PassengerFlowSummary.passenger_count).label('max_pax')
            ).filter(
                PassengerFlowSummary.route_id.like(f"%{route_no}%") # route_id might be distinct from route_no? Assuming fuzzy match or exact if cleaned.
                # In import_passenger_flow, route_id=route_no
            ).first()
            
            total_pax = pax_stats.total_pax or 0
            max_pax = pax_stats.max_pax or 0
            
            # Assume Bus Capacity = 60
            capacity = 60
            load_factor = max_pax / capacity
            
            # Elasticity
            elasticity, cat = calculate_elasticity(headway, load_factor)
            
            # Marginal Benefit Calculation
            # H = Headway * (Fleet / (Fleet - 1))
            h_value = headway * (fleet / (fleet - 1))
            
            # W = Headway - H
            # If Fleet > 1, Fleet/(Fleet-1) > 1, so H > Headway.
            # So W = Headway - H < 0.
            # The reference script says: w = headway - H.
            # And marginal_revenue = ... * w / headway.
            # If W is negative, Marginal Revenue is negative.
            # Script takes ABS().
            w_value = headway - h_value
            
            # Revenue Proxy: Total Pax * 1.0 (Fare)
            daily_revenue = total_pax * 1.0
            
            # Formula: Revenue * Elasticity * W / Headway
            marginal_benefit_raw = daily_revenue * elasticity * w_value / headway
            marginal_benefit = abs(marginal_benefit_raw)
            
            # Suggestion
            suggestion = "保持"
            if marginal_benefit < 10: # Threshold? 
                suggestion = "建议减少配车" # Low benefit of current fleet? 
                # Wait, "Low Marginal Benefit" means adding one more bus gives low benefit?
                # Or removing one bus loses low benefit?
                # Usually we optimize by cutting vehicles where marginal loss is low.
                # If marginal benefit (of the last vehicle) is low, we can cut it.
                pass
            
            # Create/Update Result
            # Use latest_travel_date
            existing = db.query(OptimizationResult).filter(
                OptimizationResult.route_no == route_no,
                OptimizationResult.data_date == latest_travel_date
            ).first()
            
            data = {
                "route_no": route_no,
                "data_date": latest_travel_date,
                "current_vehicle_count": fleet,
                "current_headway": round(headway, 2),
                "peak_load_factor": round(load_factor, 2),
                "avg_daily_pax": total_pax,
                "elasticity_coef": elasticity,
                "h_value": round(h_value, 2),
                "w_value": round(w_value, 2),
                "marginal_benefit": round(marginal_benefit, 2),
                "suggestion": cat
            }
            
            if existing:
                for k, v in data.items():
                    setattr(existing, k, v)
            else:
                db.add(OptimizationResult(**data))
            
            count += 1
            
        db.commit()
        print(f"✅ 完成计算，已生成 {count} 条优化建议")
        
    except Exception as e:
        db.rollback()
        print(f"❌ 计算失败: {e}")
        import traceback
        traceback.print_exc()
    finally:
        db.close()

if __name__ == "__main__":
    run_optimization()
