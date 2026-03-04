
from datetime import datetime, timedelta
import pandas as pd
import io
from typing import List, Dict, Tuple, Any

class NewRouteOptimizer:
    def __init__(self):
        pass

    def run_optimization(self, single_trip_duration: int, vehicle_count: int,
                         start_time: str, end_time: str) -> Dict[str, Any]:
        
        # 验证输入参数
        if single_trip_duration <= 0:
            raise ValueError("单程运行时长必须大于0")
        if vehicle_count <= 0:
            raise ValueError("车辆数量必须大于0")

        start_dt = datetime.strptime(start_time, "%H:%M")
        end_dt = datetime.strptime(end_time, "%H:%M")

        min_turnaround_time = int(single_trip_duration * 1.25)
        
        # 计算理论最小发车间隔
        # 由于车辆需要同时服务上下行，实际可用车辆数为总车辆数
        min_interval = min_turnaround_time / vehicle_count

        # 生成时刻表 - 关键改进：先合并生成，再拆分
        combined_timetable = self._generate_combined_schedule(start_dt, end_dt, min_interval)

        # 从合并时刻表中拆分出上下行
        up_timetable = [trip for trip in combined_timetable if trip['方向'] == '上行']
        down_timetable = [trip for trip in combined_timetable if trip['方向'] == '下行']

        # 验证并调整
        combined_timetable, up_timetable, down_timetable, min_interval = self._validate_and_adjust(
            combined_timetable, start_dt, end_dt, vehicle_count, min_turnaround_time, min_interval
        )

        # Generate Excel
        excel_buffer = self._generate_excel(up_timetable, down_timetable, combined_timetable,
                                            single_trip_duration, vehicle_count, min_turnaround_time,
                                            start_time, end_time, min_interval)

        return {
            "stats": {
                "up_trips": len(up_timetable),
                "down_trips": len(down_timetable),
                "total_trips": len(combined_timetable),
                "min_turnaround": min_turnaround_time,
                "interval": round(min_interval, 2)
            },
            "timetables": {
                "up": up_timetable,
                "down": down_timetable,
                "combined": combined_timetable
            },
            "excel_file": excel_buffer
        }

    def _generate_combined_schedule(self, start_dt: datetime, end_dt: datetime, min_interval: float) -> List[Dict]:
        schedule = []
        current_time = start_dt
        trip_number = 1
        direction_alternator = True  # True: 上行, False: 下行

        while current_time <= end_dt:
            direction = "上行" if direction_alternator else "下行"
            schedule.append({
                '班次号': f'{direction[:2].upper()}{trip_number:03d}',
                '发车时间': current_time.strftime("%H:%M"),
                '方向': direction
            })
            current_time += timedelta(minutes=min_interval)
            trip_number += 1
            direction_alternator = not direction_alternator

        return schedule

    def _validate_and_adjust(self, combined_timetable, start_dt, end_dt, vehicle_count, min_turnaround_time, min_interval):
        violations = self._validate_combined_constraint(combined_timetable, vehicle_count, min_turnaround_time)
        
        if violations:
            # Re-generate with proper interval
            proper_interval = min_turnaround_time / vehicle_count
            # If previous interval was already this (due to float precision), bump it slightly
            if proper_interval <= min_interval:
                proper_interval = min_interval * 1.05 # Bump by 5%

            combined_timetable = self._generate_combined_schedule(start_dt, end_dt, proper_interval)
            
            # Re-validate
            violations = self._validate_combined_constraint(combined_timetable, vehicle_count, min_turnaround_time)
            if violations:
                 # Further adjust
                 proper_interval = proper_interval * 1.1
                 combined_timetable = self._generate_combined_schedule(start_dt, end_dt, proper_interval)
            
            min_interval = proper_interval

        up_timetable = [trip for trip in combined_timetable if trip['方向'] == '上行']
        down_timetable = [trip for trip in combined_timetable if trip['方向'] == '下行']
        
        return combined_timetable, up_timetable, down_timetable, min_interval

    def _validate_combined_constraint(self, combined_timetable, vehicle_count, min_turnaround_time) -> List[Dict]:
        violations = []
        for trip in combined_timetable:
            current_departure = datetime.strptime(trip['发车时间'], "%H:%M")
            window_end = current_departure + timedelta(minutes=min_turnaround_time)
            
            concurrent_trips = 0
            for other_trip in combined_timetable:
                other_departure = datetime.strptime(other_trip['发车时间'], "%H:%M")
                if current_departure <= other_departure < window_end:
                    concurrent_trips += 1
            
            if concurrent_trips > vehicle_count:
                violations.append({
                    '班次号': trip['班次号'],
                    '发车时间': trip['发车时间'],
                    '窗口内班次数量': concurrent_trips,
                    '车辆数量': vehicle_count
                })
        return violations

    def _generate_excel(self, up, down, combined, duration, vehicles, turnaround, start, end, interval):
        up_df = pd.DataFrame(up)
        down_df = pd.DataFrame(down)
        combined_df = pd.DataFrame(combined)
        
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            up_df.to_excel(writer, sheet_name='上行时刻表', index=False)
            down_df.to_excel(writer, sheet_name='下行时刻表', index=False)
            combined_df.to_excel(writer, sheet_name='全时刻表', index=False)
            
            summary_data = {
                '参数': ['单程运行时长(分钟)', '配车数量', '最小周转时长(分钟)',
                         '开始运营时间', '结束运营时间', '生成时间', '实际发车间隔'],
                '数值': [duration, vehicles, turnaround,
                         start, end, datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                         f"{interval:.2f}分钟"]
            }
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='参数信息', index=False)
            
            # Format columns
            for sheet_name in writer.sheets:
                worksheet = writer.sheets[sheet_name]
                worksheet.column_dimensions['A'].width = 15
                worksheet.column_dimensions['B'].width = 15
                worksheet.column_dimensions['C'].width = 10
        
        output.seek(0)
        return output

new_route_optimizer = NewRouteOptimizer()
