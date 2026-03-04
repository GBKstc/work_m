import pandas as pd
import numpy as np
from datetime import datetime
import io
import warnings

warnings.filterwarnings('ignore')

class ExistingTimetableOptimizer:
    def __init__(self):
        pass

    def _get_line_capacity(self, line_name, taizhang_df):
        """获取线路的车载容量（核定载人数众数）"""
        if taizhang_df is None or taizhang_df.empty:
            return 80
            
        line_df = taizhang_df[taizhang_df['所属线路'] == line_name]
        if line_df.empty:
            # 尝试模糊匹配，去除 '路' 或 '环'
            line_clean = str(line_name).replace('路', '').replace('环', '')
            
            # 创建临时列进行匹配
            temp_match = taizhang_df['所属线路'].astype(str).str.replace('路', '').str.replace('环', '')
            line_df = taizhang_df[temp_match == line_clean]
            
        if line_df.empty:
            return 80
            
        capacity_col = line_df['核定载人数']
        if capacity_col.empty:
             return 80
             
        mode_values = capacity_col.mode()
        if mode_values.empty or mode_values.iloc[0] == 0:
            return 80
        return int(mode_values.iloc[0])

    def _parse_time_to_minutes(self, time_val):
        """将时间转换为从00:00开始的分钟数"""
        if pd.isna(time_val):
            return None
        if isinstance(time_val, (datetime, pd.Timestamp)):
            return time_val.hour * 60 + time_val.minute
        if isinstance(time_val, str):
            parts = time_val.strip().split(':')
            if len(parts) >= 2:
                try:
                    return int(parts[0]) * 60 + int(parts[1])
                except:
                    return None
        if isinstance(time_val, (int, float)):
            total_seconds = float(time_val) * 24 * 3600
            return int(total_seconds // 60)
        return None

    def _minutes_to_time_str(self, minutes):
        """将分钟数转换为HH:MM格式"""
        h = int(minutes // 60)
        m = int(minutes % 60)
        return f"{h:02d}:{m:02d}"

    def _get_schedule_count(self, schedule_df, line, direction, start_min, end_min, use_date):
        """获取指定日期、指定时段内的班次数（整数）"""
        mask = (schedule_df['日期'] == use_date) & \
               (schedule_df['线路'] == line) & \
               (schedule_df['方向'] == direction)
        line_schedule = schedule_df[mask].copy()

        if line_schedule.empty:
            return 0, 45

        line_schedule['start_min'] = line_schedule['开始时刻'].apply(self._parse_time_to_minutes)
        line_schedule = line_schedule.dropna(subset=['start_min'])

        # 筛选时段内的班次 [start_min, end_min)
        mask_time = (line_schedule['start_min'] >= start_min) & (line_schedule['start_min'] < end_min)
        filtered = line_schedule[mask_time]

        count = len(filtered)  # 整数班次数

        if count > 0 and '运行时间' in filtered.columns:
            avg_runtime = filtered['运行时间'].mean()
        else:
            avg_runtime = line_schedule['运行时间'].mean() if '运行时间' in line_schedule.columns and len(line_schedule) > 0 else 45

        if pd.isna(avg_runtime):
            avg_runtime = 45

        return count, avg_runtime

    def _find_actual_time_bounds(self, schedule_df, line, direction, start_min, end_min, use_date):
        """在指定日期、指定时段内找到实际班次的开始和结束时间"""
        mask = (schedule_df['日期'] == use_date) & \
               (schedule_df['线路'] == line) & \
               (schedule_df['方向'] == direction)
        line_schedule = schedule_df[mask].copy()

        if line_schedule.empty:
            return start_min, end_min

        line_schedule['start_min'] = line_schedule['开始时刻'].apply(self._parse_time_to_minutes)
        line_schedule = line_schedule.dropna(subset=['start_min'])

        mask_time = (line_schedule['start_min'] >= start_min) & (line_schedule['start_min'] < end_min)
        filtered = line_schedule[mask_time]

        if filtered.empty:
            return start_min, end_min

        actual_start = int(filtered['start_min'].min())
        actual_end = int(filtered['start_min'].max())

        return actual_start, actual_end

    def _optimize_trips_by_moving(self, periods_data, capacity):
        """通过挪动班次优化供需比"""
        n = len(periods_data)
        if n == 0:
            return []
        if n == 1:
            return [periods_data[0]['original_trips']]

        D = np.array([p['D_sum'] for p in periods_data], dtype=float)
        original_trips = np.array([p['original_trips'] for p in periods_data], dtype=int)
        
        # 处理D为0的情况
        D_safe = np.maximum(D, 0.01)

        total_trips = original_trips.sum()
        total_D = D.sum()

        if total_trips == 0:
            return list(original_trips)

        # 目标供需比
        total_S = total_trips * capacity
        target_ratio = total_S / total_D if total_D > 0 else 1.0

        optimized_trips = original_trips.copy()

        def calc_deviation(trips):
            S = trips * capacity
            ratios = S / D_safe
            return np.abs(ratios - target_ratio).sum()

        # 贪心算法
        max_iterations = 1000
        for _ in range(max_iterations):
            current_deviation = calc_deviation(optimized_trips)
            best_improvement = 0
            best_from = -1
            best_to = -1

            for i in range(n):
                if optimized_trips[i] <= 0:
                    continue
                for j in range(n):
                    if i == j:
                        continue
                    
                    # 尝试从i挪到j
                    test_trips = optimized_trips.copy()
                    test_trips[i] -= 1
                    test_trips[j] += 1

                    new_deviation = calc_deviation(test_trips)
                    improvement = current_deviation - new_deviation

                    if improvement > best_improvement:
                        best_improvement = improvement
                        best_from = i
                        best_to = j

            if best_improvement > 0.0001:
                optimized_trips[best_from] -= 1
                optimized_trips[best_to] += 1
            else:
                break

        return list(optimized_trips)

    def _generate_schedule_times(self, start_min, end_min, num_trips, avg_runtime):
        """在时段内均匀生成班次时间"""
        if num_trips <= 0:
            return []

        schedules = []
        if num_trips == 1:
            mid = (start_min + end_min) // 2
            end_time = mid + avg_runtime
            schedules.append({
                '班次开始时间': self._minutes_to_time_str(mid),
                '运行时间(分钟)': round(avg_runtime, 1),
                '班次结束时间': self._minutes_to_time_str(int(end_time))
            })
        else:
            interval = (end_min - start_min) / num_trips
            for i in range(num_trips):
                trip_start = start_min + interval * (i + 0.5)
                trip_end = trip_start + avg_runtime
                schedules.append({
                    '班次开始时间': self._minutes_to_time_str(int(trip_start)),
                    '运行时间(分钟)': round(avg_runtime, 1),
                    '班次结束时间': self._minutes_to_time_str(int(trip_end))
                })

        return schedules

    def run_optimization(self, schedule_df, supply_demand_df, taizhang_df):
        """执行优化并返回结果"""
        
        # 预处理
        schedule_df['日期'] = pd.to_datetime(schedule_df['日期'])
        
        # 确定基准日期 (假设数据中包含这些日期, 或根据数据自动判断?)
        # 原始代码写死: 8月1日是周五（工作日），8月2日是周六（周末）
        # 这里为了通用性, 我们尝试从schedule_df中检测工作日和周末
        # 或者直接沿用逻辑: 寻找对应类型的任意一天
        
        # 简化策略: 直接使用数据中出现的第一天作为基准, 分别找工作日和周末
        unique_dates = schedule_df['日期'].unique()
        # 简单的区分: 
        # 周末: 5,6 (Saturday, Sunday)
        # 工作日: 0-4
    
        base_date_weekday = None
        base_date_weekend = None
        
        for d in sorted(unique_dates):
            ts = pd.Timestamp(d)
            if ts.dayofweek >= 5: # Sat or Sun
                if base_date_weekend is None:
                    base_date_weekend = ts
            else:
                if base_date_weekday is None:
                    base_date_weekday = ts
                    
        # Fallback if not found
        if base_date_weekday is None and len(unique_dates) > 0:
            base_date_weekday = pd.Timestamp(unique_dates[0])
        if base_date_weekend is None and len(unique_dates) > 0:
            base_date_weekend = pd.Timestamp(unique_dates[0])

        # Filter supply_demand_df to only include lines present in schedule_df
        available_lines = set(schedule_df['线路'].astype(str).unique())
        
        groups = supply_demand_df.groupby(['线路', '方向', '日期类型'])
        
        all_results = []
        all_schedules = []
        
        for (line, direction, date_type), group_df in groups:
            # Skip if line is not in schedule data
            if str(line) not in available_lines:
                continue

            # Determine use_date
            if date_type == '周末':
                use_date = base_date_weekend
            else:
                use_date = base_date_weekday
                
            if use_date is None: 
                continue

            capacity = self._get_line_capacity(line, taizhang_df)
            
            periods_data = []
            group_df = group_df.sort_values('开始')
            
            for idx, row in group_df.iterrows():
                start_min = self._parse_time_to_minutes(row['开始'])
                end_min = self._parse_time_to_minutes(row['结束'])

                if start_min is None or end_min is None:
                    continue

                trips, avg_runtime = self._get_schedule_count(
                    schedule_df, line, direction, start_min, end_min, use_date
                )
                actual_start, actual_end = self._find_actual_time_bounds(
                    schedule_df, line, direction, start_min, end_min, use_date
                )
                
                # Check for required columns safely
                d_sum = row.get('D_sum', 0)
                s_sum = row.get('S_sum', 0)
                
                periods_data.append({
                    'idx': idx,
                    '开始_原': row['开始'],
                    '结束_原': row['结束'],
                    '开始_调整': self._minutes_to_time_str(actual_start),
                    '结束_调整': self._minutes_to_time_str(actual_end),
                    'start_min': actual_start,
                    'end_min': actual_end,
                    'D_sum': d_sum,
                    'S_sum': s_sum,
                    '类型': row.get('类型', ''),
                    'original_trips': trips,
                    'avg_runtime': avg_runtime,
                    '时间区间': row.get('时间区间', ''),
                    '槽数': row.get('槽数', 0),
                    '时长min': row.get('时长min', 0),
                    '阈值': row.get('阈值', 0),
                    '桥接系数': row.get('桥接系数', 0),
                    'bin_min': row.get('bin_min', 0)
                })

            if not periods_data:
                continue

            # Optimization
            optimized_trips = self._optimize_trips_by_moving(periods_data, capacity)
            
            total_D = sum(p['D_sum'] for p in periods_data)
            total_original_trips = sum(p['original_trips'] for p in periods_data)
            total_original_S = total_original_trips * capacity
            target_ratio = total_original_S / total_D if total_D > 0 else 1

            for i, period in enumerate(periods_data):
                original_trips = period['original_trips']
                new_trips = optimized_trips[i]
                original_S = original_trips * capacity
                new_S = new_trips * capacity
                
                original_ratio = original_S / period['D_sum'] if period['D_sum'] > 0 else 0
                new_ratio = new_S / period['D_sum'] if period['D_sum'] > 0 else 0
                
                result = {
                    '线路': line,
                    '方向': direction,
                    '日期类型': date_type,
                    'bin_min': period['bin_min'],
                    '类型': period['类型'],
                    '开始_原': period['开始_原'],
                    '结束_原': period['结束_原'],
                    '开始_调整': period['开始_调整'],
                    '结束_调整': period['结束_调整'],
                    '时间区间': period['时间区间'],
                    '槽数': period['槽数'],
                    '时长min': period['时长min'],
                    'D_sum': period['D_sum'],
                    '阈值': period['阈值'],
                    '桥接系数': period['桥接系数'],
                    'S_sum_原': period['S_sum'],
                    '车载容量': capacity,
                    '原有班次数': original_trips,
                    '原供给(人次)': original_S,
                    '原供需比': round(original_ratio, 4),
                    '目标供需比': round(target_ratio, 4),
                    '优化后班次数': new_trips,
                    '调整班次数': new_trips - original_trips,
                    '优化后供给(人次)': new_S,
                    '优化后供需比': round(new_ratio, 4),
                    '供需比偏差': round(abs(new_ratio - target_ratio), 4)
                }
                all_results.append(result)

                schedules = self._generate_schedule_times(
                    period['start_min'], period['end_min'],
                    new_trips, period['avg_runtime']
                )
                for sched in schedules:
                    sched.update({
                        '线路': line,
                        '方向': direction,
                        '日期类型': date_type,
                        '时段类型': period['类型'],
                        '时段开始': period['开始_调整'],
                        '时段结束': period['结束_调整']
                    })
                    all_schedules.append(sched)

        # ... (end of loop)
        
        warning_msg = None
        if not all_results:
             sd_lines = set(supply_demand_df['线路'].astype(str).unique())
             common = available_lines.intersection(sd_lines)
             if not common:
                 warning_msg = f"未找到匹配的线路！班次数据包含线路: {list(available_lines)}, 供需数据包含线路: {list(sd_lines)}"
             else:
                 warning_msg = "优化结果为空，可能是数据格式或日期匹配问题。"

        results_df = pd.DataFrame(all_results)
        schedules_df = pd.DataFrame(all_schedules)
        
        # Columns ordering
        if not results_df.empty:
             output_cols = [
                '线路', '方向', '日期类型', 'bin_min', '类型',
                '开始_原', '结束_原', '开始_调整', '结束_调整', '时间区间',
                '槽数', '时长min', 'D_sum', '阈值', '桥接系数', 'S_sum_原',
                '车载容量', '原有班次数', '原供给(人次)', '原供需比',
                '目标供需比', '优化后班次数', '调整班次数', '优化后供给(人次)',
                '优化后供需比', '供需比偏差'
            ]
             # Keep only columns that exist
             output_cols = [c for c in output_cols if c in results_df.columns]
             results_df = results_df[output_cols]

        if not schedules_df.empty:
            sched_cols = [
                '线路', '方向', '日期类型', '时段类型', '时段开始', '时段结束',
                '班次开始时间', '运行时间(分钟)', '班次结束时间'
            ]
            sched_cols = [c for c in sched_cols if c in schedules_df.columns]
            schedules_df = schedules_df[sched_cols]

        # Generate Stats
        stats = []
        if not results_df.empty:
            for (line, direction, date_type), group in results_df.groupby(['线路', '方向', '日期类型']):
                total_D = group['D_sum'].sum()
                original_S = group['原供给(人次)'].sum()
                new_S = group['优化后供给(人次)'].sum()
                original_ratio = original_S / total_D if total_D > 0 else 0

                original_deviations = 0
                for _, row in group.iterrows():
                    original_deviations += abs(row['原供需比'] - original_ratio)

                new_deviations = group['供需比偏差'].sum()

                stats.append({
                    'line': line,
                    'direction': direction,
                    'date_type': date_type,
                    'total_demand': round(total_D, 2),
                    'original_trips': int(group['原有班次数'].sum()),
                    'optimized_trips': int(group['优化后班次数'].sum()),
                    'improvement': round(original_deviations - new_deviations, 4),
                    'improvement_rate': round((original_deviations - new_deviations) / original_deviations * 100, 2) if original_deviations > 0 else 0
                })

        # Save to memory excel
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine='openpyxl') as writer:
            results_df.to_excel(writer, sheet_name='班次调整汇总', index=False)
            schedules_df.to_excel(writer, sheet_name='详细班次时间', index=False)
            if stats:
                pd.DataFrame(stats).to_excel(writer, sheet_name='优化统计', index=False)
        output.seek(0)
        
        return {
            "stats": stats,
            "details": results_df.to_dict(orient='records'),
            "excel_file": output,
            "message": warning_msg
        }

existing_timetable_optimizer = ExistingTimetableOptimizer()
