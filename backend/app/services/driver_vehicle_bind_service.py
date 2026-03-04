
import pandas as pd
import re
import io
import xlsxwriter
from typing import List, Tuple, Dict, Any, Optional

class DriverVehicleBindService:
    @staticmethod
    def time_to_minutes(t_str: str) -> int:
        t_str = str(t_str).strip()
        parts = t_str.split(':')
        if len(parts) < 2:
            raise ValueError(f"Invalid time format: '{t_str}'")
        h = int(parts[0])
        m = int(parts[1])
        return h * 60 + m

    def optimize(self, file_content: bytes, num_drivers: int) -> Dict[str, Any]:
        # 1. Parse CSV
        df = pd.read_csv(io.BytesIO(file_content))
        required_cols = ['q', 's0_time', 'e0_time']
        for col in required_cols:
            if col not in df.columns:
                raise ValueError(f"Missing column: {col}")

        K = len(df)
        N = num_drivers

        # Generate shift data
        shift_data = []
        for idx, row in df.iterrows():
            start_min = self.time_to_minutes(row['s0_time'])
            end_min = self.time_to_minutes(row['e0_time'])
            duration = end_min - start_min
            shift_id = idx + 1
            shift_data.append({
                'shift_id': shift_id,
                'duration': duration,
                'start_time': row['s0_time'],
                'end_time': row['e0_time']
            })

        # Grouping logic (same as original script)
        size = K // 3
        I1 = list(range(1, size + 1))
        I2 = list(range(size + 1, 2 * size + 1))
        I3 = list(range(2 * size + 1, K + 1))
        I_max = I3[:]
        
        Wi = {item['shift_id']: item['duration'] for item in shift_data}
        Wmax = 10000

        data = {
            'V': list(range(1, N + 1)),
            'D': list(range(1, 31)),
            'I': list(range(1, K + 1)),
            'I_groups': {
                'I1': I1, 
                'I2': I2, 
                'I3': I3, 
                'I_max': I_max
            },
            'Wi': Wi,
            'Wmax': Wmax
        }

        # 2. Run Heuristic
        entries, V, I = self._heuristic_rostering(data)

        return {
            "entries": entries,
            "drivers": V,
            "shifts": I,
            "shift_data": shift_data,
            "stats": {
                "total_shifts": K,
                "assigned_shifts": len(entries),
                "num_drivers": N
            }
        }

    def _heuristic_rostering(self, data: Dict[str, Any]) -> Tuple[List[Tuple], List[int], List[int]]:
        V = data['V']
        D = data['D']
        I = data['I']
        Wi = data['Wi']
        Wmax = data['Wmax']
        I_groups = data['I_groups']

        I1_shifts = set(I_groups.get('I1', []))
        Imax_shifts = set(I_groups.get('I_max', []))

        day_list = sorted(D)
        
        driver_state = {
            v: {
                'assigned': [],
                'total_work': 0,
                'last_7_days': [0] * 7,
                'last_was_Imax': False,
                'last_was_I1': False
            }
            for v in V
        }

        entries = []

        for d in day_list:
            for i in I:
                candidates = []
                for v in V:
                    state = driver_state[v]
                    
                    # Con1: only one shift per day
                    if any(day == d for day, _ in state['assigned']):
                        continue
                    
                    # Con4: total work limit
                    if state['total_work'] + Wi[i] > Wmax:
                        continue
                    
                    # Con5/6: rolling 7-day work <= 6
                    new_window = state['last_7_days'][1:] + [1]
                    if sum(new_window) > 6:
                        continue
                    
                    # Con7/8: Imax -> not I1 next day
                    if i in I1_shifts:
                        yesterday_Imax = False
                        if d == day_list[0]:
                             # Boundary condition check if circular or just first day constraint
                             # Original code checked last day for circularity, we keep it consistent
                            yesterday_Imax = any(
                                (day == day_list[-1] and shift in Imax_shifts)
                                for day, shift in state['assigned']
                            )
                        else:
                            yesterday_Imax = state['last_was_Imax']
                        if yesterday_Imax:
                            continue

                    # Con9/10: no consecutive I1
                    if i in I1_shifts and state['last_was_I1']:
                        continue

                    candidates.append(v)

                if not candidates:
                    raise RuntimeError(f"No feasible driver for Day {d}, Shift {i}")

                best_v = min(candidates, key=lambda v: driver_state[v]['total_work'])
                
                # Assign
                entries.append((best_v, d, i))
                driver_state[best_v]['assigned'].append((d, i))
                driver_state[best_v]['total_work'] += Wi[i]

                is_I1 = i in I1_shifts
                is_Imax = i in Imax_shifts
                
                driver_state[best_v]['last_was_I1'] = is_I1
                driver_state[best_v]['last_was_Imax'] = is_Imax
                
                window = driver_state[best_v]['last_7_days']
                window.pop(0)
                window.append(1)

            # Update unassigned drivers
            for v in V:
                if not any(day == d for day, _ in driver_state[v]['assigned']):
                    window = driver_state[v]['last_7_days']
                    window.pop(0)
                    window.append(0)
                    driver_state[v]['last_was_I1'] = False
                    driver_state[v]['last_was_Imax'] = False

        return entries, V, I

    def generate_excel(self, entries: List[Tuple], v_list: List[int], i_list: List[int]) -> io.BytesIO:
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet("Schedule")

        # Headers: Days 1-30
        worksheet.write(0, 0, "Driver ID")
        for d in range(1, 31):
            worksheet.write(0, d, f"Day {d}")

        # Data map
        schedule_map = {} # (driver, day) -> shift
        for v, d, i in entries:
            schedule_map[(v, d)] = i

        # Write rows
        row = 1
        for v in v_list:
            worksheet.write(row, 0, f"Driver {v}")
            for d in range(1, 31):
                shift_id = schedule_map.get((v, d), "")
                worksheet.write(row, d, shift_id)
            row += 1

        workbook.close()
        output.seek(0)
        return output

    def generate_csv(self, entries: List[Tuple], v_list: List[int], i_list: List[int]) -> str:
        # Data map
        schedule_map = {} # (driver, day) -> shift
        for v, d, i in entries:
            schedule_map[(v, d)] = i

        lines = []
        # Headers: Days 1-30
        headers = ["Driver ID"] + [f"Day {d}" for d in range(1, 31)]
        lines.append(",".join(headers))

        # Write rows
        for v in v_list:
            row = [f"Driver {v}"]
            for d in range(1, 31):
                shift_id = schedule_map.get((v, d), "")
                row.append(str(shift_id))
            lines.append(",".join(row))

        return "\n".join(lines)
