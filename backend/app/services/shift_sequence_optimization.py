
import pandas as pd
import numpy as np
import random
import copy
import math
import time
from typing import List, Dict, Optional, Any
from dataclasses import dataclass

# --- Configuration ---
MAX_ITERATIONS = 1000  # Reduced from 10000 for performance
INITIAL_TEMP = 100
COOLING_RATE = 0.995

# Problem Parameters
V_MAX_WORK_MIN = 480  # Max daily work duration (v)
W_MIN_STOP_MIN = 5    # Min stop time (w)
K_EMPTY_COST = 30     # Empty travel cost factor (k)
LUNCH_START = 660     # 11:00
LUNCH_END = 720       # 12:00
LUNCH_MIN_DURATION = 31 # Constraint 57

# Weights for objective
W_OBJ_VEHICLES = 5.0
W_OBJ_EMPTY = 0.05
W_OBJ_BALANCE = 0.01

@dataclass
class Task:
    id: int
    start: int  # in minutes
    end: int    # in minutes
    loc: int    # 0 or 1
    run: float

    def __repr__(self):
        return f"T{self.id}({self.start}-{self.end}, L{self.loc})"

class Route:
    def __init__(self, vehicle_id, sp_exp, ep_exp):
        self.vehicle_id = vehicle_id
        self.sp_exp = sp_exp # 0 or 1
        self.ep_exp = ep_exp # 0 or 1
        self.tasks: List[Task] = []
        self._s0 = 0
        self._e0 = 0
        self._cost_empty = 0
        self._spans_lunch = False
        
    def update_stats(self):
        if not self.tasks:
            self._s0 = 0
            self._e0 = 0
            self._cost_empty = 0
            return

        self._s0 = self.tasks[0].start
        self._e0 = self.tasks[-1].end
        
        # Empty Travel Cost Calculation
        first_loc = self.tasks[0].loc
        m_start = 1 if first_loc != self.sp_exp else 0
        
        last_loc = self.tasks[-1].loc
        m_end = 1 if last_loc != self.ep_exp else 0
        
        self._cost_empty = K_EMPTY_COST * (m_start + m_end)
        self._spans_lunch = (self._s0 <= LUNCH_START) and (self._e0 >= LUNCH_END)

    def duration(self):
        if not self.tasks:
            return 0
        return self._e0 - self._s0

    def is_feasible(self):
        if not self.tasks:
            return True
            
        # 1. Max work duration
        if self.duration() > V_MAX_WORK_MIN:
            return False
            
        # 2. Sequential compatibility
        for i in range(len(self.tasks) - 1):
            t1 = self.tasks[i]
            t2 = self.tasks[i+1]
            
            # Location alternation
            if t1.loc == t2.loc:
                return False
                
            # Time window
            if t1.end + W_MIN_STOP_MIN > t2.start:
                return False
                
        # 3. Lunch Break Constraint
        # If route spans [660, 720], must have a valid break inside
        spans_lunch = (self._s0 <= LUNCH_START) and (self._e0 >= LUNCH_END)
        
        if spans_lunch:
            has_valid_break = False
            # Check gaps between tasks
            for i in range(len(self.tasks) - 1):
                t1 = self.tasks[i]
                t2 = self.tasks[i+1]
                
                if t1.end >= LUNCH_START and t2.start <= LUNCH_END:
                    gap = t2.start - t1.end
                    if gap >= LUNCH_MIN_DURATION:
                        has_valid_break = True
                        break
            
            if not has_valid_break:
                return False
                
        return True

class Solution:
    def __init__(self, vehicles):
        # vehicle_id -> Route
        self.routes = {v['id']: Route(v['id'], v['sp'], v['ep']) for v in vehicles}
        self.unassigned_tasks = []
        
    def cost(self):
        active_routes = [r for r in self.routes.values() if r.tasks]
        
        if not active_routes:
            return float('inf') if self.unassigned_tasks else 0
            
        num_vehicles = len(active_routes)
        empty_total = sum(r._cost_empty for r in active_routes)
        
        durations = [r.duration() for r in active_routes]
        dmax = max(durations)
        dmin = min(durations)
        
        obj = (W_OBJ_VEHICLES * num_vehicles) + \
              (W_OBJ_EMPTY * empty_total) + \
              (W_OBJ_BALANCE * (dmax - dmin))
              
        # Penalty for unassigned tasks
        if self.unassigned_tasks:
            obj += 10000 * len(self.unassigned_tasks)
            
        return obj

    def copy(self):
        new_sol = Solution([])
        new_sol.routes = {}
        for vid, r in self.routes.items():
            new_r = Route(r.vehicle_id, r.sp_exp, r.ep_exp)
            new_r.tasks = r.tasks[:] # shallow copy of list
            new_r.update_stats()
            new_sol.routes[vid] = new_r
        new_sol.unassigned_tasks = self.unassigned_tasks[:]
        return new_sol

class ShiftSequenceOptimizer:
    
    @staticmethod
    def parse_time_to_min(s):
        if pd.isna(s): return 0
        s = str(s).strip()
        if not s: return 0
        try:
            if ':' in s:
                parts = s.split(':')
                return int(parts[0]) * 60 + int(parts[1])
            return int(float(s))
        except:
            return 0

    def load_data(self, schedule_data: List[Dict], sepoint_data: List[Dict]):
        tasks = []
        # Process schedule data
        # Mimic logic: indices 1 to 51 (or all provided rows up to reasonable limit)
        # Assuming schedule_data contains dicts with keys: 'start', 'end', 'o', 'run'
        
        for idx, row in enumerate(schedule_data):
            tid = idx + 1
            start = self.parse_time_to_min(row.get('start', 0))
            end = self.parse_time_to_min(row.get('end', 0))
            # Safe int conversion for potential NaNs or strings
            try:
                loc_val = row.get('o', 0)
                if pd.isna(loc_val):
                    loc = 0
                elif isinstance(loc_val, str):
                    if '上行' in loc_val: loc = 1
                    elif '下行' in loc_val: loc = 0
                    else:
                        try: loc = int(loc_val)
                        except: loc = 0
                else:
                    loc = int(loc_val)
            except:
                loc = 0
            
            run = float(row.get('run', 0))
            # Validate essential fields
            if start == 0 and end == 0: 
                continue
            tasks.append(Task(tid, start, end, loc, run))
            
        # Process Vehicles (SE Points)
        vehicles = []
        # If sepoint_data is empty or short, default to 50 vehicles with 0 start/end points
        num_vehicles = 50
        for q in range(num_vehicles):
            sp = 0
            ep = 0
            if q < len(sepoint_data):
                try:
                    sp_val = sepoint_data[q].get('sp', 0)
                    ep_val = sepoint_data[q].get('ep', 0)
                    sp = 0 if pd.isna(sp_val) else int(sp_val)
                    ep = 0 if pd.isna(ep_val) else int(ep_val)
                except:
                    sp = 0
                    ep = 0
            vehicles.append({'id': q, 'sp': sp, 'ep': ep})
            
        return tasks, vehicles

    # --- Operators ---

    def greedy_insertion(self, solution, tasks_to_insert):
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
                    # Check constraints quickly
                    prev_task = route.tasks[i-1] if i > 0 else None
                    next_task = route.tasks[i] if i < len(route.tasks) else None
                    
                    if prev_task:
                        if prev_task.loc == task.loc: continue
                        if prev_task.end + W_MIN_STOP_MIN > task.start: continue
                    if next_task:
                        if task.loc == next_task.loc: continue
                        if task.end + W_MIN_STOP_MIN > next_task.start: continue
                        
                    route.tasks.insert(i, task)
                    route.update_stats()
                    
                    if route.is_feasible():
                        cost_increase = solution.cost()
                        if cost_increase < best_cost:
                            best_cost = cost_increase
                            best_route_id = r_id
                            best_idx = i
                    
                    route.tasks.pop(i)
                    route.update_stats()
            
            if best_route_id != -1:
                r = solution.routes[best_route_id]
                r.tasks.insert(best_idx, task)
                r.update_stats()
            else:
                solution.unassigned_tasks.append(task)

    def random_removal(self, solution, num_to_remove):
        all_tasks = []
        for r in solution.routes.values():
            all_tasks.extend([(r, t) for t in r.tasks])
        
        if not all_tasks:
            return []
            
        num_to_remove = min(num_to_remove, len(all_tasks))
        to_remove = random.sample(all_tasks, num_to_remove)
        
        removed_tasks = []
        for r, t in to_remove:
            r.tasks.remove(t)
            r.update_stats()
            removed_tasks.append(t)
            
        return removed_tasks

    def worst_removal(self, solution, num_to_remove):
        all_tasks = []
        for r in solution.routes.values():
            for t in r.tasks:
                all_tasks.append((r.vehicle_id, t))
                
        if not all_tasks:
            return []
            
        num_to_remove = min(num_to_remove, len(all_tasks))
        
        savings = []
        current_cost = solution.cost()
        
        for vid, t in all_tasks:
            route = solution.routes[vid]
            idx = route.tasks.index(t)
            
            route.tasks.pop(idx)
            route.update_stats()
            
            new_cost = solution.cost()
            savings.append((current_cost - new_cost, t))
            
            route.tasks.insert(idx, t)
            route.update_stats()
            
        savings.sort(key=lambda x: x[0], reverse=True)
        
        target_tasks = [x[1] for x in savings[:num_to_remove]]
        removed_tasks = []
        
        for t in target_tasks:
            for r in solution.routes.values():
                if t in r.tasks:
                    r.tasks.remove(t)
                    r.update_stats()
                    removed_tasks.append(t)
                    break
                    
        return removed_tasks

    def related_removal(self, solution, num_to_remove):
        all_tasks = []
        for r in solution.routes.values():
            all_tasks.extend(r.tasks)
            
        if not all_tasks:
            return []
            
        pivot = random.choice(all_tasks)
        
        def get_relatedness(t1, t2):
            dist_score = 0 if t1.loc == t2.loc else 50
            time_score = abs(t1.start - t2.start)
            return dist_score + time_score
            
        all_tasks.sort(key=lambda t: get_relatedness(pivot, t))
        
        to_remove = all_tasks[:min(num_to_remove, len(all_tasks))]
        
        removed_tasks = []
        for t in to_remove:
            for r in solution.routes.values():
                if t in r.tasks:
                    r.tasks.remove(t)
                    r.update_stats()
                    removed_tasks.append(t)
                    break
        return removed_tasks

    def regret_insertion(self, solution, tasks_to_insert):
        remaining = tasks_to_insert[:]
        
        while remaining:
            best_task = None
            max_regret = -1
            best_insertion_info = None 
            
            active_routes = [vid for vid, r in solution.routes.items() if r.tasks]
            empty_routes = [vid for vid, r in solution.routes.items() if not r.tasks]
            candidate_routes = active_routes + (empty_routes[:1] if empty_routes else [])
            
            candidates_found = False
            
            for task in remaining:
                insertions = []
                
                for r_id in candidate_routes:
                    route = solution.routes[r_id]
                    for i in range(len(route.tasks) + 1):
                        prev_task = route.tasks[i-1] if i > 0 else None
                        next_task = route.tasks[i] if i < len(route.tasks) else None
                        
                        if prev_task:
                            if prev_task.loc == task.loc: continue
                            if prev_task.end + W_MIN_STOP_MIN > task.start: continue
                        if next_task:
                            if task.loc == next_task.loc: continue
                            if task.end + W_MIN_STOP_MIN > next_task.start: continue
                            
                        route.tasks.insert(i, task)
                        route.update_stats()
                        
                        if route.is_feasible():
                            cost = solution.cost()
                            insertions.append((cost, r_id, i))
                        
                        route.tasks.pop(i)
                        route.update_stats()
                
                insertions.sort(key=lambda x: x[0])
                
                if not insertions:
                    continue
                
                candidates_found = True
                
                if len(insertions) == 1:
                    regret = float('inf')
                    r_id = insertions[0][1]
                    idx = insertions[0][2]
                else:
                    best_cost = insertions[0][0]
                    second_best = insertions[1][0]
                    regret = second_best - best_cost
                    r_id = insertions[0][1]
                    idx = insertions[0][2]
                    
                if regret > max_regret:
                    max_regret = regret
                    best_task = task
                    best_insertion_info = (r_id, idx)
            
            if best_task and best_insertion_info:
                r_id, idx = best_insertion_info
                r = solution.routes[r_id]
                r.tasks.insert(idx, best_task)
                r.update_stats()
                remaining.remove(best_task)
            else:
                solution.unassigned_tasks.extend(remaining)
                break

    def optimize(self, schedule_data: List[Dict], sepoint_data: List[Dict], max_iterations: int = MAX_ITERATIONS):
        tasks, vehicles = self.load_data(schedule_data, sepoint_data)
        
        current_sol = Solution(vehicles)
        self.greedy_insertion(current_sol, tasks[:])
        
        best_sol = current_sol.copy()
        best_cost = current_sol.cost()
        
        temp = INITIAL_TEMP
        
        print(f"Starting optimization with {max_iterations} iterations...")
        start_time = time.time()
        
        for i in range(max_iterations):
            neighbor = current_sol.copy()
            
            destroy_op = random.choice([self.random_removal, self.worst_removal, self.related_removal])
            repair_op = random.choice([self.greedy_insertion, self.regret_insertion])
            
            num_remove = random.randint(1, max(2, len(tasks)//3))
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
                prob = math.exp(-diff / temp)
                if random.random() < prob:
                    accept = True
                    
            if accept:
                current_sol = neighbor
                if neighbor_cost < best_cost:
                    best_sol = neighbor.copy()
                    best_cost = neighbor_cost
            
            temp *= COOLING_RATE
            
        return self.format_results(best_sol)

    def format_results(self, sol: Solution):
        results = []
        for q, route in sol.routes.items():
            if not route.tasks:
                continue
                
            depart = route.tasks[0].loc
            ret = route.tasks[-1].loc
            spans_lunch = (route._s0 <= LUNCH_START) and (route._e0 >= LUNCH_END)
            
            # Route Summary
            route_info = {
                'route_id': q,
                'vehicle_id': route.vehicle_id,
                'start_time': route._s0,
                'end_time': route._e0,
                'duration': route.duration(),
                'start_loc': depart,
                'end_loc': ret,
                'spans_lunch': spans_lunch,
                'empty_cost': route._cost_empty
            }
            
            # Tasks in this route
            tasks_info = []
            for t in route.tasks:
                tasks_info.append({
                    'task_id': t.id,
                    'start': t.start,
                    'end': t.end,
                    'loc': t.loc,
                    'run': t.run
                })
            
            route_info['tasks'] = tasks_info
            results.append(route_info)
            
        return {
            'routes': results,
            'unassigned_tasks': [t.id for t in sol.unassigned_tasks],
            'total_cost': sol.cost()
        }
