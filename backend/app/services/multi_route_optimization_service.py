import pandas as pd
import io
import os
import uuid
import xlsxwriter
from typing import Dict, Any, List, Tuple
import random
import math

class MultiRouteTask:
    def __init__(self, id, start, end, loc, dest, run):
        self.id = id
        self.start = start
        self.end = end
        self.loc = loc
        self.dest = dest
        self.run = run

class MultiRoute:
    def __init__(self, vehicle_id, sp_exp, ep_exp):
        self.vehicle_id = vehicle_id
        self.sp_exp = sp_exp
        self.ep_exp = ep_exp
        self.tasks: List[MultiRouteTask] = []
        self._s0 = 0
        self._e0 = 0
        self._cost_empty = 0
        
    def update_stats(self, deadhead_matrix):
        if not self.tasks:
            self._s0 = 0
            self._e0 = 0
            self._cost_empty = 0
            return
        self._s0 = self.tasks[0].start
        self._e0 = self.tasks[-1].end
        cost = 0
        for i in range(len(self.tasks) - 1):
            t1 = self.tasks[i]
            t2 = self.tasks[i+1]
            u = t1.dest
            v = t2.loc
            if u != v:
                cost += deadhead_matrix.get((u, v), 0)
        self._cost_empty = cost
        
    def duration(self):
        if not self.tasks:
            return 0
        return self._e0 - self._s0

    def is_feasible(self, deadhead_matrix):
        if not self.tasks: return True
        if self.duration() > 720: return False
        
        for i in range(len(self.tasks) - 1):
            t1 = self.tasks[i]
            t2 = self.tasks[i+1]
            dh = deadhead_matrix.get((t1.dest, t2.loc), 0) if t1.dest != t2.loc else 0
            if t1.end + 5 + dh > t2.start: return False
            
        spans_lunch = (self._s0 <= 660) and (self._e0 >= 720)
        if spans_lunch:
            has_valid_break = False
            for i in range(len(self.tasks) - 1):
                t1 = self.tasks[i]
                t2 = self.tasks[i+1]
                if t1.end >= 660 and t2.start <= 720:
                    dh = deadhead_matrix.get((t1.dest, t2.loc), 0) if t1.dest != t2.loc else 0
                    gap = t2.start - t1.end - dh
                    if gap >= 31:
                        has_valid_break = True
                        break
            if not has_valid_break: return False
        return True

class MultiRouteSolution:
    def __init__(self, vehicles, deadhead_matrix):
        self.routes = {v['id']: MultiRoute(v['id'], v['sp'], v['ep']) for v in vehicles}
        self.unassigned_tasks = []
        self.deadhead_matrix = deadhead_matrix
        
    def cost(self):
        active_routes = [r for r in self.routes.values() if r.tasks]
        if not active_routes:
            return float('inf') if self.unassigned_tasks else 0
        num_vehicles = len(active_routes)
        empty_total = sum(r._cost_empty for r in active_routes)
        durations = [r.duration() for r in active_routes]
        dmax = max(durations)
        dmin = min(durations)
        
        obj = (5.0 * num_vehicles) + (0.05 * empty_total) + (0.01 * (dmax - dmin))
        if self.unassigned_tasks:
            obj += 10000 * len(self.unassigned_tasks)
        return obj

    def copy(self):
        new_sol = MultiRouteSolution([], self.deadhead_matrix)
        new_sol.routes = {}
        for vid, r in self.routes.items():
            new_r = MultiRoute(r.vehicle_id, r.sp_exp, r.ep_exp)
            new_r.tasks = r.tasks[:]
            new_r.update_stats(self.deadhead_matrix)
            new_sol.routes[vid] = new_r
        new_sol.unassigned_tasks = self.unassigned_tasks[:]
        return new_sol

def greedy_insertion(solution: MultiRouteSolution, tasks_to_insert: List[MultiRouteTask]):
    tasks_to_insert.sort(key=lambda t: t.start)
    for task in tasks_to_insert:
        best_cost = float('inf')
        best_route_id = -1
        best_idx = -1
        active_routes = [vid for vid, r in solution.routes.items() if r.tasks]
        empty_routes = [vid for vid, r in solution.routes.items() if not r.tasks]
        candidate_routes = active_routes + (empty_routes[:1] if empty_routes else [])
        for r_id in candidate_routes:
            route = solution.routes[r_id]
            for i in range(len(route.tasks) + 1):
                prev_task = route.tasks[i-1] if i > 0 else None
                next_task = route.tasks[i] if i < len(route.tasks) else None
                if prev_task:
                    dh = solution.deadhead_matrix.get((prev_task.dest, task.loc), 0) if prev_task.dest != task.loc else 0
                    if prev_task.end + 5 + dh > task.start: continue
                if next_task:
                    dh = solution.deadhead_matrix.get((task.dest, next_task.loc), 0) if task.dest != next_task.loc else 0
                    if task.end + 5 + dh > next_task.start: continue
                route.tasks.insert(i, task)
                route.update_stats(solution.deadhead_matrix)
                if route.is_feasible(solution.deadhead_matrix):
                    cost_increase = solution.cost()
                    if cost_increase < best_cost:
                        best_cost = cost_increase
                        best_route_id = r_id
                        best_idx = i
                route.tasks.pop(i)
                route.update_stats(solution.deadhead_matrix)
        if best_route_id != -1:
            r = solution.routes[best_route_id]
            r.tasks.insert(best_idx, task)
            r.update_stats(solution.deadhead_matrix)
        else:
            solution.unassigned_tasks.append(task)

def random_removal(solution: MultiRouteSolution, num_to_remove: int):
    all_tasks = []
    for r in solution.routes.values():
        all_tasks.extend([(r, t) for t in r.tasks])
    if not all_tasks: return []
    num_to_remove = min(num_to_remove, len(all_tasks))
    to_remove = random.sample(all_tasks, num_to_remove)
    removed_tasks = []
    for r, t in to_remove:
        r.tasks.remove(t)
        r.update_stats(solution.deadhead_matrix)
        removed_tasks.append(t)
    return removed_tasks

def worst_removal(solution: MultiRouteSolution, num_to_remove: int):
    all_tasks = []
    for r in solution.routes.values():
        for t in r.tasks:
            all_tasks.append((r.vehicle_id, t))
    if not all_tasks: return []
    num_to_remove = min(num_to_remove, len(all_tasks))
    savings = []
    current_cost = solution.cost()
    for vid, t in all_tasks:
        route = solution.routes[vid]
        idx = route.tasks.index(t)
        route.tasks.pop(idx)
        route.update_stats(solution.deadhead_matrix)
        new_cost = solution.cost()
        savings.append((current_cost - new_cost, t))
        route.tasks.insert(idx, t)
        route.update_stats(solution.deadhead_matrix)
    savings.sort(key=lambda x: x[0], reverse=True)
    target_tasks = [x[1] for x in savings[:num_to_remove]]
    removed_tasks = []
    for t in target_tasks:
        for r in solution.routes.values():
            if t in r.tasks:
                r.tasks.remove(t)
                r.update_stats(solution.deadhead_matrix)
                removed_tasks.append(t)
                break
    return removed_tasks

def related_removal(solution: MultiRouteSolution, num_to_remove: int):
    all_tasks = []
    for r in solution.routes.values():
        all_tasks.extend(r.tasks)
    if not all_tasks: return []
    pivot = random.choice(all_tasks)
    def get_relatedness(t1, t2):
        return (0 if t1.loc == t2.loc else 50) + abs(t1.start - t2.start)
    all_tasks.sort(key=lambda t: get_relatedness(pivot, t))
    to_remove = all_tasks[:min(num_to_remove, len(all_tasks))]
    removed_tasks = []
    for t in to_remove:
        for r in solution.routes.values():
            if t in r.tasks:
                r.tasks.remove(t)
                r.update_stats(solution.deadhead_matrix)
                removed_tasks.append(t)
                break
    return removed_tasks

def regret_insertion(solution: MultiRouteSolution, tasks_to_insert: List[MultiRouteTask]):
    remaining = tasks_to_insert[:]
    while remaining:
        best_task = None
        max_regret = -1
        best_insertion_info = None
        active_routes = [vid for vid, r in solution.routes.items() if r.tasks]
        empty_routes = [vid for vid, r in solution.routes.items() if not r.tasks]
        candidate_routes = active_routes + (empty_routes[:1] if empty_routes else [])
        for task in remaining:
            insertions = []
            for r_id in candidate_routes:
                route = solution.routes[r_id]
                for i in range(len(route.tasks) + 1):
                    prev_task = route.tasks[i-1] if i > 0 else None
                    next_task = route.tasks[i] if i < len(route.tasks) else None
                    if prev_task:
                        dh = solution.deadhead_matrix.get((prev_task.dest, task.loc), 0) if prev_task.dest != task.loc else 0
                        if prev_task.end + 5 + dh > task.start: continue
                    if next_task:
                        dh = solution.deadhead_matrix.get((task.dest, next_task.loc), 0) if task.dest != next_task.loc else 0
                        if task.end + 5 + dh > next_task.start: continue
                    route.tasks.insert(i, task)
                    route.update_stats(solution.deadhead_matrix)
                    if route.is_feasible(solution.deadhead_matrix):
                        cost = solution.cost()
                        insertions.append((cost, r_id, i))
                    route.tasks.pop(i)
                    route.update_stats(solution.deadhead_matrix)
            insertions.sort(key=lambda x: x[0])
            if not insertions: continue
            if len(insertions) == 1:
                regret = float('inf')
                best_cost = insertions[0][0]
                r_id, idx = insertions[0][1], insertions[0][2]
            else:
                best_cost = insertions[0][0]
                second_best = insertions[1][0]
                regret = second_best - best_cost
                r_id, idx = insertions[0][1], insertions[0][2]
            if regret > max_regret:
                max_regret = regret
                best_task = task
                best_insertion_info = (r_id, idx)
        if best_task and best_insertion_info:
            r_id, idx = best_insertion_info
            r = solution.routes[r_id]
            r.tasks.insert(idx, best_task)
            r.update_stats(solution.deadhead_matrix)
            remaining.remove(best_task)
        else:
            solution.unassigned_tasks.extend(remaining)
            break
            
class MultiRouteOptimizationService:
    def __init__(self, results_dir: str = "data/optimization_results"):
        self.results_dir = results_dir
        os.makedirs(self.results_dir, exist_ok=True)

    @staticmethod
    def _parse_time_to_min(s: Any) -> int:
        if pd.isna(s):
            return 0
        if isinstance(s, (int, float)):
            try:
                return int(s)
            except:
                return 0
        s = str(s).strip()
        if not s:
            return 0
        parts = s.split(':')
        if len(parts) == 2:
            return int(parts[0]) * 60 + int(parts[1])
        try:
            return int(float(s))
        except:
            return 0

    def validate_inputs(self, schedule_content: bytes, deadhead_content: bytes) -> Dict[str, Any]:
        errors = []
        valid_schedule = []
        valid_deadhead = []

        try:
            df_sc = pd.read_csv(io.BytesIO(schedule_content))
            req_cols_sc = ['o', 'd', 'start', 'end', 'run']
            missing_sc = [c for c in req_cols_sc if c not in df_sc.columns]
            if missing_sc:
                errors.append(f"班序时刻表缺少必填列: {', '.join(missing_sc)}")
            else:
                df_sc = df_sc.dropna(subset=['start', 'end'])
                for idx, row in df_sc.iterrows():
                    row_num = idx + 2
                    try:
                        o, d = int(row['o']), int(row['d'])
                        run_time = float(row['run'])
                        if run_time <= 0:
                            errors.append(f"时刻表第 {row_num} 行: run必须大于0")
                        s_min = self._parse_time_to_min(row['start'])
                        e_min = self._parse_time_to_min(row['end'])
                        if s_min >= e_min:
                            errors.append(f"时刻表第 {row_num} 行: start必须早于end")
                        valid_schedule.append({
                            "id": idx + 1, "o": o, "d": d, 
                            "start": row['start'], "end": row['end'], "run": run_time
                        })
                    except Exception as e:
                        errors.append(f"时刻表第 {row_num} 行数据格式错误: {str(e)}")
        except Exception as e:
            errors.append(f"时刻表解析失败: {str(e)}")

        try:
            df_empty = pd.read_csv(io.BytesIO(deadhead_content))
            req_cols_empty = ['o', 'd', 'run']
            missing_empty = [c for c in req_cols_empty if c not in df_empty.columns]
            if missing_empty:
                errors.append(f"空驶时间表缺少必填列: {', '.join(missing_empty)}")
            else:
                for idx, row in df_empty.iterrows():
                    row_num = idx + 2
                    try:
                        o, d = int(row['o']), int(row['d'])
                        run_time = float(row['run'])
                        if run_time < 0:
                            errors.append(f"空驶表第 {row_num} 行: run不能为负数")
                        valid_deadhead.append({"o": o, "d": d, "run": run_time})
                    except Exception as e:
                        errors.append(f"空驶表第 {row_num} 行数据格式错误: {str(e)}")
        except Exception as e:
            errors.append(f"空驶时间表解析失败: {str(e)}")

        return {
            "is_valid": len(errors) == 0,
            "errors": errors,
            "preview_schedule": valid_schedule[:10],
            "preview_deadhead": valid_deadhead[:10],
            "total_schedule": len(valid_schedule),
            "total_deadhead": len(valid_deadhead)
        }

    def run_optimization(self, schedule_content: bytes, deadhead_content: bytes) -> Dict[str, Any]:
        df_sc = pd.read_csv(io.BytesIO(schedule_content)).dropna(subset=['start', 'end'])
        df_empty = pd.read_csv(io.BytesIO(deadhead_content))

        tasks_list = []
        for idx, row in df_sc.iterrows():
            tid = idx + 1
            s_min = self._parse_time_to_min(row['start'])
            e_min = self._parse_time_to_min(row['end'])
            loc = int(row['o'])
            dest = int(row['d'])
            run_time = float(row['run'])
            tasks_list.append(MultiRouteTask(tid, s_min, e_min, loc, dest, run_time))

        vehicles = [{'id': q, 'sp': 0, 'ep': 0} for q in range(1, len(tasks_list) + 1)]

        deadhead = {}
        for _, row in df_empty.iterrows():
            try:
                u, v, t = int(row['o']), int(row['d']), float(row['run'])
                deadhead[(u, v)] = t
                deadhead[(v, u)] = t
            except:
                pass

        current_sol = MultiRouteSolution(vehicles, deadhead)
        greedy_insertion(current_sol, tasks_list[:])

        best_sol = current_sol.copy()
        best_cost = current_sol.cost()

        temp = 100
        cooling_rate = 0.99
        max_iterations = 800 # Reduced for responsiveness in web API

        for i in range(max_iterations):
            neighbor = current_sol.copy()
            destroy_op = random.choice([random_removal, worst_removal, related_removal])
            repair_op = random.choice([greedy_insertion, regret_insertion])
            
            num_remove = random.randint(1, max(2, len(tasks_list)//4 + 1))
            removed = destroy_op(neighbor, num_remove)
            
            to_insert = removed + neighbor.unassigned_tasks
            neighbor.unassigned_tasks = []
            random.shuffle(to_insert)
            
            repair_op(neighbor, to_insert)
            
            neighbor_cost = neighbor.cost()
            current_cost = current_sol.cost()
            
            accept = False
            if neighbor_cost < current_cost:
                accept = True
            else:
                diff = neighbor_cost - current_cost
                try:
                    prob = math.exp(-diff / (temp + 1e-9))
                except OverflowError:
                    prob = 0
                if random.random() < prob:
                    accept = True
                    
            if accept:
                current_sol = neighbor
                if neighbor_cost < best_cost:
                    best_sol = neighbor.copy()
                    best_cost = neighbor_cost
            
            temp *= cooling_rate

        q_schedules = []
        for vid, r in best_sol.routes.items():
            if r.tasks:
                q_schedules.append({
                    "vehicle": vid,
                    "shifts": [(t.id, t.start, t.end, t.loc, t.dest, t.run) for t in r.tasks]
                })

        result_id = str(uuid.uuid4())
        excel_io = self._generate_excel(q_schedules, df_sc)
        
        file_path = os.path.join(self.results_dir, f"{result_id}.xlsx")
        with open(file_path, "wb") as f:
            f.write(excel_io.getvalue())

        gantt_tasks = []
        for vs in q_schedules:
            vid = vs["vehicle"]
            for s in vs["shifts"]:
                gantt_tasks.append({
                    "id": f"Task_{s[0]}",
                    "resourceId": f"V{vid}",
                    "name": f"班次 {s[0]} (L{s[3]}->L{s[4]})",
                    "start": s[1],
                    "end": s[2],
                    "run": s[5]
                })

        return {
            "result_id": result_id,
            "stats": {
                "vehicles_used": len(q_schedules),
                "total_shifts": len(tasks_list),
                "assigned_shifts": len(tasks_list) - len(best_sol.unassigned_tasks)
            },
            "gantt_data": {
                "resources": [{"id": f"V{v['vehicle']}", "name": f"车辆 {v['vehicle']}"} for v in q_schedules],
                "tasks": gantt_tasks
            }
        }

    def _generate_excel(self, q_schedules: List[Dict], df_sc: pd.DataFrame) -> io.BytesIO:
        output = io.BytesIO()
        workbook = xlsxwriter.Workbook(output)
        worksheet = workbook.add_worksheet("Schedule Matrix")

        worksheet.write(0, 0, "车辆编号")
        worksheet.write(0, 1, "班序路径")
        worksheet.write(0, 2, "班次数")

        row = 1
        for vs in q_schedules:
            vid = vs["vehicle"]
            shifts = vs["shifts"]
            path = " -> ".join([str(s[0]) for s in shifts])
            worksheet.write(row, 0, f"V{vid}")
            worksheet.write(row, 1, path)
            worksheet.write(row, 2, len(shifts))
            row += 1

        workbook.close()
        output.seek(0)
        return output

