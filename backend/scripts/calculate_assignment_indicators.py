
import os
import pandas as pd
import numpy as np
from datetime import datetime
from sqlalchemy.orm import Session
import sys

# Add project root to path for imports if needed, though we might use local logic
sys.path.append(os.getcwd())

# We might need to import DB models if we want to save directly, 
# or return data to API to save. Returning data is cleaner for the API wrapper.

# ================= Parameters =================
# Elasticity Logic from process_supply_demand.py
def calculate_elasticity(headway, load_factor):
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

# ================= Data Loading Reused/Adapted =================
# We can copy the data loading functions from calculate_supply_demand_matching.py
# as they are proven to work for the Aug data formats.

def detect_direction_from_field(x: str):
    x = str(x)
    if '上行' in x: return '上行'
    if '下行' in x: return '下行'
    return '未知'

def ensure_date_range(s, start_dt, end_dt):
    return (s.dt.date >= start_dt.date()) & (s.dt.date <= end_dt.date())

def load_ops_data(ops_path, start_dt, end_dt):
    # ops_path is a specific file
    try:
        df = pd.read_excel(ops_path, header=2)
        if not all(col in df.columns for col in ['线路','计划时间','趟次','开始时间','开始场区','车号']):
             df = pd.read_excel(ops_path, header=0)
    except Exception as e:
        print(f"Error reading ops: {e}")
        return pd.DataFrame()

    if df.empty: return df

    df['计划时间'] = pd.to_datetime(df['计划时间'])
    df = df[ensure_date_range(df['计划时间'], start_dt, end_dt)].copy()
    
    # Needs '车辆编号' for ledger merge, usually '车号'
    df['车号'] = df['车号'].astype(str)
    
    # Direction
    df['方向'] = df['开始场区'].apply(detect_direction_from_field)
    df['日期'] = df['计划时间'].dt.date
    
    return df

def load_ledger(ledger_path):
    df = pd.read_excel(ledger_path, dtype={'车辆编号': str})
    return df[['车辆编号', '核定载人数']] # Keep simple

LINE_NAME_MAP = {
    '30T1': 'T1', '30T2': 'T2', '30T3': 'T3', '12A': '大洼12路', '8A': '大洼8路', '13A': '大洼13路',
    '14A': '大洼14路', '17A': '大洼17路', '20A': '大洼20路1', '22A': '大洼22路', '25A': '大洼25路',
    '27A': '大洼27路', '20A1': '大洼20路2', '32A1': '大洼32路2', '1A': '大洼1路', '15A': '大洼15路',
    '21A': '大洼21路', '28A': '大洼28路', '30A': '大洼30路', '2A': '大洼2环路', '6A': '大洼6路',
    '3A': '大洼3路', '4A': '大洼4路', '5A': '大洼5路', '32A': '大洼32路1', '1': '辽1', '2': '辽2',
    '29A': '大洼29路', '22A2': '大洼22路2', '9A': '大洼9路', '10A': '大洼10路', '33A': '大洼33路',
    'DWWL': '大洼物流', 'LDWWL': '辽东湾物流', 'DWBB': '备班车线路（大洼）', 'DZXC1': '辽东湾小学',
    '16A': '大洼16路', '850': '850路', 'DZKC': '大站快车', '324A': '324南', '324B': '324北',
    '318': '318', '321': '321', '322A': '322北', '322B': '322南', '326': '326', '323': '323',
    'WL': '物流线路（德晟）', 'X31': '31路', '73': '73路', '70': '70路', '83': '83路', '82': '82路',
    '383': '383路', '385': '385路', '388': '388路', '78': '78路', '77': '77路', '65': '65路',
    '62': '62路', '63': '63路', '64': '64路', '380': '380路', '381': '381路', '69': '69路',
    '67': '67路', '389': '389路', '84': '84路', '384': '384路', '67A': '67A路', 'PSXBB': '备班车线路（盘山县）',
    'PSXWL': '盘山县物流', '83A': '83A路', '77A': '77A路', '301': '301', '310': '310', '311A': '311路',
    '309A': '309', '83K': '83路快线', '302': '302南', '303': '303', '305': '305', '306': '306',
    '304': '304', '308': '308', '307A': '307南', '307B': '307北', '307C': '307', '302A': '302北',
    '312B': '312北', '312A': '312南', '888': '888路', 'SGJBY': '市公交备用', '842': '842路',
    'YBXL': '迎宾', 'HJ': '华锦', '841': '841路', '845': '845路', '847': '847路', '849': '849路',
    '848': '848路', '846': '846路', '843': '843路', '923': '923路', '926': '926路', '928': '928路',
    '921': '921路', '927': '927路', '922': '922路', '924': '924路', '925': '925路', '851': '851路',
    'X6': '6路', '19': '19路', 'X11': '11路', 'X10': '10路', 'L1': '1路2线', '81': '81路',
    '57': '57路', 'X8': '8路', 'X7': '7路', 'H3': '3环', '700': '实验中学定制公交（辽）', 'K81': 'K81路',
    '703': '区一中定制公交（滨）', '704': '区一中定制公交（新）', '705': '区一中定制公交（中）', '701': '实验中学定制公交（谷）',
    'STZWL': '双台子物流', 'STZBB': '备班车线路（双台子）', '702': '实验中学定制公交（水）', '706': '建设小区定制公交',
    '26': '26路', 'Y81': 'Y81路', '314': '314', '72': '72路', 'X24': '24路', 'X5': '5路', 'X4': '4路',
    '34': '东4路', 'X15': '15路', '53': '53路', '27': '27路', '74': '74路', 'A27': '27路A', '521': '521路',
    'X35': '35路', '22': '22路', '71': '71路', 'X12': '12路', 'X1': '1路', 'X16': '16路', '18': '18路',
    '14': '14路', 'H9': '9环', 'X29': '29路', '85': '85路', '86': '86路', '89': '89路', '111': '111路',
    'XLTWL': '兴隆台物流', 'XLTBB': '备班车线路（兴隆台）', '71A': '71路A', '316A': '316南', '316': '316北'
}

def load_demand_data(csv_path, start_dt, end_dt):
    try:
        df = pd.read_csv(csv_path, encoding='gbk')
    except:
        df = pd.read_csv(csv_path, encoding='utf-8')
        
    df['日期'] = pd.to_datetime(df['日期']).dt.date
    # No date shifting for this request
    df = df[(df['日期'] >= start_dt.date()) & (df['日期'] <= end_dt.date())].copy()
    
    df['线路'] = df['线路'].astype(str).map(LINE_NAME_MAP).fillna(df['线路'])
    return df

# ================= Calculation Logic =================

def calculate_assignment_data(ops_path, ledger_path, demand_csv):
    start_dt = datetime(2025, 8, 8)
    end_dt = datetime(2025, 8, 14)
    
    print("Loading data...")
    ops_df = load_ops_data(ops_path, start_dt, end_dt)
    ledger_df = load_ledger(ledger_path)
    demand_df = load_demand_data(demand_csv, start_dt, end_dt)
    
    if ops_df.empty: 
        print("Ops data empty")
        return []
    
    # Merge Vehicle Info
    ops_df = ops_df.merge(ledger_df, left_on='车号', right_on='车辆编号', how='left')
    
    # === Supply Aggregation (Per Route, Per Date) ===
    # Count trips, Unique vehicles, Total Supply Cap
    ops_agg = ops_df.groupby(['线路', '日期']).agg(
        trips=('趟次', 'count'),
        unique_vehicles=('车号', 'nunique'),
        # We need supply capacity for Load Factor
        # But for assignment indicators, we mostly need Headway, Fleet, Daily Pax, Max LF
        # Max LF needs hourly calculation.
    ).reset_index()
    
    # Calculate Headway: Service Duration / Trips? 
    # Or just use median from previous script?
    # Original process_supply_demand uses: headway = 840.0 / avg_trips (Assuming 14h service)
    # Let's stick to that simple heuristic for now or improve if daily_bins available.
    
    # === Demand Aggregation (Per Route, Per Date) ===
    demand_agg = demand_df.groupby(['线路', '日期'])['上车人数'].sum().reset_index(name='daily_pax')
    
    # === Hourly Load Factor Calculation ===
    # Need to merge hourly supply and demand to find Max LF
    # Ops Hourly:
    ops_df['hour'] = ops_df['计划时间'].dt.hour
    ops_hourly = ops_df.groupby(['线路', '日期', 'hour']).agg(
        capacity=('核定载人数', 'sum')
    ).reset_index()
    
    # Demand Hourly:
    demand_df['hour'] = pd.to_datetime('2000-01-01 ' + demand_df['DIFF'].str.split('--').str[0]).dt.hour
    demand_hourly = demand_df.groupby(['线路', '日期', 'hour'])['上车人数'].sum().reset_index(name='pax')
    
    # Merge Hourly
    hourly_merged = pd.merge(demand_hourly, ops_hourly, on=['线路', '日期', 'hour'], how='outer').fillna(0)
    hourly_merged['lf'] = hourly_merged.apply(lambda x: x['pax']/x['capacity'] if x['capacity']>0 else 0, axis=1)
    
    # Max LF per Route-Date
    max_lf_daily = hourly_merged.groupby(['线路', '日期'])['lf'].max().reset_index(name='max_lf')
    
    # === Period Aggregation (Per Route) ===
    # We want one record per route representing the period average
    
    # Merge Daily Stats
    # base keys: 线路, 日期
    daily_stats = pd.merge(ops_agg, demand_agg, on=['线路', '日期'], how='outer')
    daily_stats = pd.merge(daily_stats, max_lf_daily, on=['线路', '日期'], how='outer')
    daily_stats = daily_stats.fillna(0)
    
    route_stats = daily_stats.groupby('线路').agg(
        avg_trips=('trips', 'mean'),
        max_fleet=('unique_vehicles', 'max'), # Max fleet used in any single day
        avg_pax=('daily_pax', 'mean'),
        period_max_lf=('max_lf', 'max') # Max LF observed in the period
    ).reset_index()
    
    results = []
    
    for _, row in route_stats.iterrows():
        r_name = row['线路']
        avg_trips = row['avg_trips']
        fleet = row['max_fleet']
        avg_pax = row['avg_pax']
        max_lf = row['period_max_lf']
        
        # Headway
        headway = 840.0 / avg_trips if avg_trips > 0 else 0
        
        # Elasticity
        elasticity, suggestion = calculate_elasticity(headway, max_lf)
        
        # Marginal Benefit
        h_value = 0.0
        if fleet > 1:
            h_value = headway * (fleet / (fleet - 1))
            
        w_value = headway - h_value
        marginal_benefit = abs(avg_pax * elasticity * w_value / headway) if headway > 0 else 0
        
        results.append({
            "route_no": r_name,
            "data_date": "2025-08-08~14", # Fixed for this request
            "current_vehicle_count": int(fleet),
            "current_headway": round(headway, 2),
            "peak_load_factor": round(max_lf, 2),
            "avg_daily_pax": int(avg_pax),
            "elasticity_coef": elasticity,
            "h_value": round(h_value, 2),
            "w_value": round(w_value, 2),
            "marginal_benefit": round(marginal_benefit, 2),
            "suggestion": suggestion
        })
        
    return results

if __name__ == "__main__":
    pass
