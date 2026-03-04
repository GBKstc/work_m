import pandas as pd
import time
import re
import os
import json
import logging
from openai import OpenAI
from typing import List, Dict, Any, Generator
from datetime import datetime
from backend.config.settings import settings

# Configure logging
logger = logging.getLogger(__name__)

class AISchedulingService:
    def __init__(self, api_key: str, model_name: str = 'Qwen/Qwen2.5-14B-Instruct-1M', base_url: str = 'https://api-inference.modelscope.cn/v1'):
        self.api_key = api_key
        self.model_name = model_name
        self.base_url = base_url
        self.client = OpenAI(
            base_url=self.base_url,
            api_key=self.api_key,
        )
        self.vehicle_status = []
        self.history = []

    def _generate_response(self, query: str, system_prompt: str, chat_history: List) -> str:
        """Generate response from the model API"""
        messages = []
        # System prompt
        messages.append({'role': 'system', 'content': system_prompt})
        
        # History (limit to recent to avoid context overflow)
        for q, a in chat_history[-15:]:
            messages.append({'role': 'user', 'content': q})
            messages.append({'role': 'assistant', 'content': a})
        
        # Current query
        messages.append({'role': 'user', 'content': query})
        
        try:
            logger.info(f"Sending request to model: {self.model_name}")
            response = self.client.chat.completions.create(
                model=self.model_name,
                messages=messages,
                max_tokens=5120,
                temperature=0.2,
                top_p=0.9,
                stream=False
            )
            
            if response.choices and len(response.choices) > 0:
                return response.choices[0].message.content.strip()
            else:
                return "Failed to get valid response"
        except Exception as e:
            logger.error(f"API Call Failed: {str(e)}")
            return f"API Call Error: {str(e)}"

    def _initialize_vehicle_status(self, initial_position_str: str):
        """Initialize vehicle status from string"""
        self.vehicle_status = []
        pattern = r'vehicle with ID (\d+) is at stop (\d+)'
        matches = re.findall(pattern, initial_position_str)
        
        for vehicle_id, stop_id in matches:
            # Initial time 05:20:00 as per requirement/example
            self.vehicle_status.append([vehicle_id, stop_id, "05:20:00"])
        
        return self.vehicle_status

    def _update_vehicle_status(self, dispatch_response: str, current_time: str, travel_time_seconds: int):
        """Update vehicle status based on model response"""
        # Parse response
        bus_id_match = re.search(r'dispatch \*\*bus ID (\d+)\*\*', dispatch_response) or re.search(r'bus ID (\d+)', dispatch_response)
        stop_id_match = re.search(r'arrive at \*\*Stop ID (\d+)\*\*', dispatch_response) or re.search(r'Stop ID (\d+)', dispatch_response)
        available_time_match = re.search(r'available until \*\*([\d:]+)\*\*', dispatch_response)
        
        if bus_id_match and stop_id_match:
            bus_id = bus_id_match.group(1)
            # stop_id = stop_id_match.group(1) # Destination stop
            
            if available_time_match:
                available_time = available_time_match.group(1)
            else:
                # Calculate from travel time
                try:
                    current_h, current_m, current_s = map(int, current_time.split(':'))
                    current_seconds = current_h * 3600 + current_m * 60 + current_s
                    arrival_seconds = current_seconds + travel_time_seconds
                    arrival_h = arrival_seconds // 3600
                    arrival_m = (arrival_seconds % 3600) // 60
                    arrival_s = arrival_seconds % 60
                    available_time = f"{arrival_h:02d}:{arrival_m:02d}:{arrival_s:02d}"
                except ValueError:
                    available_time = "00:00:00" # Fallback

            # Update status
            for i, status in enumerate(self.vehicle_status):
                if status[0] == bus_id:
                    self.vehicle_status[i] = [bus_id, 'en-route', available_time]
                    logger.info(f"Updated vehicle {bus_id} status: en-route, available: {available_time}")
                    break

    def _update_positions_by_time(self, current_time: str):
        """Update positions of en-route vehicles if they have arrived"""
        for i, status in enumerate(self.vehicle_status):
            vehicle_id, location, available_time = status
            
            if location == 'en-route' and current_time >= available_time:
                # Find destination from recent history
                for q, a in reversed(self.history):
                    if f"bus ID {vehicle_id}" in a:
                        stop_match = re.search(r'Stop ID (\d+)', a)
                        if stop_match:
                            destination_stop = stop_match.group(1)
                            self.vehicle_status[i] = [vehicle_id, destination_stop, available_time]
                            logger.info(f"Vehicle {vehicle_id} arrived at {destination_stop}")
                            break

    def _generate_position_string(self) -> str:
        position_strings = []
        for status in self.vehicle_status:
            vehicle_id, location, available_time = status
            if location == 'en-route':
                position_strings.append(f"vehicle with ID {vehicle_id} is en-route and will be available at {available_time}")
            else:
                position_strings.append(f"vehicle with ID {vehicle_id} is at stop {location}")
        return "Current vehicle positions: " + ", ".join(position_strings) + "."

    def run_optimization(self, schedule_path: str, timetable_path: str, line_info_path: str, initial_positions: str) -> Generator[Dict[str, Any], None, None]:
        """
        Run the optimization process. This is a generator that yields status updates.
        Final yield will contain the result file path.
        """
        try:
            yield {"status": "loading_data", "message": "Loading input files..."}
            
            # Load Data
            schedule_info = pd.read_excel(schedule_path)
            timetable_info = pd.read_excel(timetable_path)
            line_info = pd.read_excel(line_info_path)
            
            time_points = sorted(list(set(schedule_info['时刻'])))
            
            # Initialize
            self._initialize_vehicle_status(initial_positions)
            yield {"status": "initialized", "message": f"Initialized {len(self.vehicle_status)} vehicles."}
            
            SYSTEM_PROMPT = """You are an expert in bus scheduling. At every scheduled departure time. First, you must **update and list all vehicles positions (at which stop) according to the chat history**; if one vehicle is not available, it's position would be en-route until it reaches the end stop. Decide which bus should be dispatched. Format the final output as: **Bus line [line ID]** would dispatch **bus ID [vehicle ID]** at **[Departure Time]**. The bus will arrive at **Stop ID [stop ID]**. The bus would be en-route and be available until **[Arrival Time]**. The reasoning process should be step-by-step and ended with **Final Output:**."""
            
            total_steps = len(time_points)
            
            for i, tp in enumerate(time_points):
                current_time_str = str(tp)
                
                # Update positions
                self._update_positions_by_time(current_time_str)
                
                # Build Query
                sentence = 'Today is {}. The current departure time stamp is **{}**, '.format('2024-10-14', current_time_str)
                
                # Get lines to dispatch
                # Assuming timetable_info index matches time points logic from original script
                # Original script: busline_set = timetable_info.iloc[i][timetable_info.iloc[i] != 0].index.tolist()
                # We need to be careful about alignment. 
                # Let's assume timetable_info structure is: rows=time, cols=lines?
                # The original script does: timetable_info.iloc[i]. This implies i-th row corresponds to i-th time point.
                # However, time_points is sorted unique times from 'schedule_info'.
                # We should probably filter timetable_info by time if possible, or trust the row index if aligned.
                # Original script relies on row index i. Let's assume input files are perfectly aligned for now as per "07-" examples.
                # But to be safer, let's try to match by time if column exists, else fallback to index.
                
                # Check if '时刻' or similar exists in timetable
                # The original script:
                # time_point = list(set(schedule_info['时刻']))
                # sorted...
                # for i in range(len(time_point)):
                #    busline_set = timetable_info.iloc[i]...
                # This implies timetable row count >= time_points count.
                
                try:
                    row_data = timetable_info.iloc[i]
                except IndexError:
                    yield {"status": "error", "message": f"Timetable row {i} missing."}
                    break

                busline_set = row_data[row_data != 0].index.tolist()
                # Remove non-line columns if any (Original script removes first element if >0, confusing)
                # "if len(busline_set) > 0: busline_set.pop(0)" -> implies first col is time or index.
                # Use a heuristic: lines are likely numeric or specific strings. 
                # Let's follow original logic: pop first.
                if len(busline_set) > 0:
                     busline_set.pop(0) 

                sch_tp = schedule_info[schedule_info['时刻'] == tp]
                travel_time_dict = {}
                
                for item in busline_set:
                    filter_line = line_info[line_info['线路'] == item]
                    if not filter_line.empty:
                        first_stop = filter_line.iloc[0]['首站']
                        end_stop = filter_line.iloc[0]['末站']
                        
                        # Get travel time
                        # Original: travel_time = sch_tp.iloc[0]['班次行程时间']
                        # This gets it from the OTHER file.
                        if not sch_tp.empty:
                            travel_time = sch_tp.iloc[0]['班次行程时间']
                        else:
                            travel_time = 2400 # Default fallback
                        
                        travel_time_dict[item] = travel_time
                        
                        sentence += 'the bus line **{}** needs to dispatch vehicles, the departure stop ID of dispatching is {}. The destination stop that the dispatched bus arrived is **{}**, the en-route travel time is around {} seconds; '.format(
                            item, first_stop, end_stop, travel_time
                        )
                
                sentence = sentence.rstrip('; ') + '. Which vehicle should be dispatched at this time stamp?'
                sentence += ' ' + self._generate_position_string()
                
                # Call LLM
                response = self._generate_response(sentence, SYSTEM_PROMPT, self.history)
                
                # Extract Output
                start_index = response.find('Final Output:')
                extracted = response[start_index:] if start_index != -1 else response
                
                # Update Status
                if busline_set:
                    line_id = busline_set[0]
                    t_time = travel_time_dict.get(line_id, 2400)
                    self._update_vehicle_status(extracted, current_time_str, t_time)
                
                self.history.append((sentence, extracted))
                
                # Yield Progress
                progress = int((i + 1) / total_steps * 100)
                yield {
                    "status": "processing", 
                    "progress": progress, 
                    "current_time": current_time_str, 
                    "last_decision": extracted[:100] + "..."
                }

            # Save Results
            timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
            output_dir = os.path.join(settings.OUTPUT_DIR, "ai_scheduling")
            os.makedirs(output_dir, exist_ok=True)
            
            history_file = os.path.join(output_dir, f"dispatch_history_{timestamp}.txt")
            status_file = os.path.join(output_dir, f"vehicle_status_{timestamp}.csv") # CSV for easier parsing
            
            with open(history_file, 'w', encoding='utf-8') as f:
                for idx, (q, a) in enumerate(self.history):
                    f.write(f"=== {idx+1} ===\nQ: {q}\nA: {a}\n\n")
            
            status_df = pd.DataFrame(self.vehicle_status, columns=['VehicleID', 'Location', 'AvailableTime'])
            status_df.to_csv(status_file, index=False, encoding='utf-8-sig')
            
            yield {
                "status": "completed", 
                "message": "Optimization completed.", 
                "history_file": history_file,
                "result_file": status_file
            }
            
        except Exception as e:
            logger.error(f"Optimization Loop Error: {e}")
            yield {"status": "failed", "message": f"Error: {str(e)}"}
