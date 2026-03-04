from sqlalchemy.orm import Session
from sqlalchemy import desc, func
from backend.app.models.base_models import OptimizationResult, Route
from typing import List, Dict, Any
import pandas as pd
import io

class MarginalRevenueService:
    def calculate(self, db: Session) -> Dict[str, Any]:
        """
        Calculate marginal revenue based on OptimizationResult data in DB.
        Returns data structure suitable for vehicle-allocation frontend.
        """
        # Fetch all results that have necessary data, join with Route to get route_name
        # Use outerjoin in case route info is missing
        results = db.query(OptimizationResult, Route).outerjoin(
            Route, OptimizationResult.route_no == Route.route_no
        ).filter(
            OptimizationResult.elasticity_coef > 0,
            OptimizationResult.current_vehicle_count > 1, # Avoid division by zero
            OptimizationResult.avg_daily_pax > 0
        ).all()
        
        # Get Data Date (assuming uniform date for the analysis batch, or take max)
        data_date = db.query(func.max(OptimizationResult.data_date)).scalar() or "-"
        
        processed_data = []

        for row, route in results:
            if row.current_headway <= 0 or row.current_vehicle_count <= 1:
                continue

            H = row.current_headway * (row.current_vehicle_count / (row.current_vehicle_count - 1))
            W = row.current_headway - H
            
            marginal_revenue = (row.avg_daily_pax * row.elasticity_coef * W) / row.current_headway
            
            # Use route_name if available, else route_no
            display_name = route.route_name if route and route.route_name else row.route_no

            processed_data.append({
                "route": display_name,
                "route_no": row.route_no, # Keep original just in case
                "gain": 0,
                "loss": 0,
                "marginal_revenue": abs(marginal_revenue),
                "current": row.current_vehicle_count,
                "suggest": 0,
                "raw_marginal_revenue": marginal_revenue,
                "elasticity_coef": row.elasticity_coef,
                "avg_daily_pax": row.avg_daily_pax
            })

        # Sort by marginal revenue
        processed_data.sort(key=lambda x: x["marginal_revenue"])

        # Low Loss (Lowest MR)
        low_loss = []
        for item in processed_data:
             low_loss.append({
                 "route": item["route"],
                 "loss": -round(item["marginal_revenue"], 2),
                 "current": item["current"],
                 "suggest": -1
             })

        # High Gain (Highest MR)
        high_gain_data = sorted(processed_data, key=lambda x: x["marginal_revenue"], reverse=True)
        high_gain = []
        for item in high_gain_data:
             high_gain.append({
                 "route": item["route"],
                 "gain": round(item["marginal_revenue"], 2),
                 "current": item["current"],
                 "suggest": 1
             })

        return {
            "highGain": high_gain[:10], # Top 10
            "lowLoss": low_loss[:10],    # Top 10 lowest
            "dates": {
                "passenger_flow_date": data_date,
                "vehicle_ledger_date": "2025-10-15" 
            }
        }

    def export_excel(self, db: Session) -> io.BytesIO:
        """
        Export full analysis results to Excel
        """
        results = db.query(OptimizationResult, Route).outerjoin(
            Route, OptimizationResult.route_no == Route.route_no
        ).all()
        
        data = []
        for row, route in results:
            mr = row.marginal_benefit
            if mr is None and row.current_headway > 0 and row.current_vehicle_count > 1:
                 H = row.current_headway * (row.current_vehicle_count / (row.current_vehicle_count - 1))
                 W = row.current_headway - H
                 mr = (row.avg_daily_pax * row.elasticity_coef * W) / row.current_headway
            
            display_name = route.route_name if route and route.route_name else row.route_no
            
            data.append({
                "线路编号": row.route_no,
                "线路名称": display_name,
                "日期": row.data_date,
                "当前配车": row.current_vehicle_count,
                "当前间隔(分)": row.current_headway,
                "日均客流": row.avg_daily_pax,
                "弹性系数": row.elasticity_coef,
                "边际收益": mr
            })
            
        df = pd.DataFrame(data)
        
        # Sort by MR descending
        if not df.empty and '边际收益' in df.columns:
            df.sort_values('边际收益', ascending=False, inplace=True)
            
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            df.to_excel(writer, index=False, sheet_name='配车优化分析')
            
        output.seek(0)
        return output

marginal_revenue_service = MarginalRevenueService()
