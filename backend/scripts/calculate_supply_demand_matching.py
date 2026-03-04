
import os
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
import traceback

# ================= Parameters =================
DEMAND_Q = 0.80          # Demand Peak Quantile Threshold
DEMAND_BRIDGE = 0.90     # Demand Bridge Threshold Coefficient
SUPPLY_Q = 0.80          # Supply Peak Quantile Threshold
SUPPLY_BRIDGE = 0.90     # Supply Bridge Threshold Coefficient
SUPPLY_VALUE_COL = "N"   # Supply Peak Metric: N(Trips)

# ========== Date Config (Matching Data Source) ==========
# The logic works for specific dates in the data files.
# We default to the dates in the original script if not provided, 
# or we can auto-detect from data. For now, use the hardcoded range from original script 
# as the demand file is still "2025-08-08 to 14".
DEFAULT_START_DATE = datetime(2025, 8, 8)
DEFAULT_END_DATE   = datetime(2025, 8, 14)

WORKDAYS_LIST = [
    datetime(2025, 8, 8).date(), datetime(2025, 8, 11).date(), 
    datetime(2025, 8, 12).date(), datetime(2025, 8, 13).date(), 
    datetime(2025, 8, 14).date()
]
WEEKENDS_LIST = [
    datetime(2025, 8, 9).date(), datetime(2025, 8, 10).date()
]

SPECIAL_LINES = ['9环', '31路', '89路', '大洼21路']

# ========== Line Name Mapping ==========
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
    'DZ6': 'DZ6兴1', 'DZ4': 'DZ4双3', 'DZ5': 'DZ5双4', 'DZ9': 'DZ9兴4', 'DZ12': 'DZ12兴7',
    'DZ13': 'DZ13兴8', 'DZ18': 'DZ18海事1', 'DZ20': 'DZ20大洼1', 'DZ22': 'DZ22鑫诚集团1',
    'DZ31': 'DZ31食堂3', 'DZ33': 'DZ33政通2', 'DZ36': 'DZ36东北电力', 'DZ42': 'DZ42管委会3',
    'DZ44': 'DZ44管委会5', 'DZ48': 'DZ48税务1', 'DZ53': 'DZ53威格斯3', 'DZ55': 'DZ55中储粮1',
    'DZ58': 'DZ58中储粮6', 'DZ63': 'DZ63新邦建材', 'DZ64': 'DZ64新邦建材3', '848': '848路',
    '846': '846路', 'DZ2': 'DZ2双1', 'DZ3': 'DZ3双2', 'DZ66': 'DZ66高山监狱1', 'DZ74': 'DZ74金碧科创3',
    'DZ77': 'DZ77高采2', 'DZ79': 'DZ79高采4', 'DZ85': 'DZ85华锦2', 'DZ21': 'DZ21备用',
    'DZ23': 'DZ23鑫诚集团2', 'DZ25': 'DZ25人民医院1', 'DZ26': 'DZ26人民医院2', 'DZ28': 'DZ28人民医院4',
    'DZ32': 'DZ32政通1', 'DZ35': 'DZ35中天容器', 'DZ38': 'DZ38分局2', 'DZ41': 'DZ41管委会2',
    'DZ50': 'DZ50辽东湾小学', 'DZ52': 'DZ52威格斯2', '843': '843路', '923': '923路', '926': '926路',
    '928': '928路', '921': '921路', '927': '927路', '922': '922路', '924': '924路', '925': '925路',
    '851': '851路', 'DZ1': 'DZ1宏观1', 'DZ8': 'DZ8兴3', 'DZ182': 'DZ182路', 'DZ183': 'DZ183路',
    'DZ112': 'DZ112欢采3', 'DZ113': 'DZ113欢采4', 'DZ184': 'DZ184路', 'DZ185': 'DZ185路',
    'DZ114': 'DZ114欢采5', 'DZ189': 'DZ189路', 'DZ119': 'DZ119欢采10', 'DZ120': 'DZ120锦采1',
    'DZ117': 'DZ117欢采8', 'DZ190': 'DZ190路', 'DZ118': 'DZ118欢采9', 'DZ186': 'DZ186路',
    'DZ115': 'DZ115欢采6', 'DZ187': 'DZ187路', 'DZ188': 'DZ188路', 'DZ116': 'DZ116欢采7',
    'DZ121': 'DZ121锦采2', 'DZ122': 'DZ122锦采3', 'DZ124': 'DZ124锦采5', 'DZ127': 'DZ127辽环生态',
    'DZ133': 'DZ133长城井下2', 'DZ125': 'DZ125锦采6', 'DZ128': 'DZ128钻二西', 'DZ131': 'DZ131钻二3',
    'DZ181': 'DZ181路', 'DZ111': 'DZ111欢采2', 'DZ110': 'DZ110欢采1', 'DZ180': 'DZ180路',
    'DZ191': 'DZ191路', 'DZ134': 'DZ134长城井下3', 'DZ137': 'DZ137路', 'DZ198': 'DZ198路',
    'DZ140': 'DZ140路', 'DZ199': 'DZ199路', 'DZ193': 'DZ193路', 'DZ196': 'DZ196路', 'DZ138': 'DZ138路',
    'DZ197': 'DZ197路', 'DZ141': 'DZ141路', 'DZ144': 'DZ144路', 'DZ135': 'DZ135华锦通勤',
    'DZ194': 'DZ194路', 'DZ136': 'DZ136大物业', 'DZ195': 'DZ195路', 'DZ139': 'DZ139路',
    'DZ142': 'DZ142路', 'DZ143': 'DZ143路', 'DZ168': 'DZ168路', 'DZ161': 'DZ161路', 'DZ164': 'DZ164路',
    'DZ90': 'DZ90华锦7', 'DZ88': 'DZ88华锦5', 'DZ89': 'DZ89华锦6', 'DZ86': 'DZ86华锦3', 'DZ87': 'DZ87华锦4',
    'DZ91': 'DZ91华锦8', 'DZ97': 'DZ97华锦14', 'DZ100': 'DZ100路', 'DZ92': 'DZ92华锦9', 'DZ93': 'DZ93华锦10',
    'DZ95': 'DZ95华锦12', 'DZ98': 'DZ98华锦15', 'DZ96': 'DZ96华锦13', 'DZ99': 'DZ99路', 'DZ94': 'DZ94华锦11',
    'DZ101': 'DZ101路', 'DZ102': 'DZ102路', 'DZ103': 'DZ103路', 'DZ157': 'DZ157路', 'DZ158': 'DZ158路',
    'DZ156': 'DZ156路', 'DZ159': 'DZ159路', 'DZ160': 'DZ160路', 'DZ192': 'DZ192路', 'DZ57': 'DZ57中储粮5',
    'DZ60': 'DZ60鼎翔2', 'DZ67': 'DZ67不动产中心', 'DZ69': 'DZ69中蓝电子2', 'DZ71': 'DZ71市交警队',
    'DZ73': 'DZ73金碧科创2', 'DZ78': 'DZ78高采3', 'DZ80': 'DZ80高采5', 'DZ82': 'DZ82高采7', 'DZ84': 'DZ84华锦1',
    'DZ46': 'DZ46管委会7', 'DZ75': 'DZ75金碧科创4', 'DZ11': 'DZ11兴6', 'DZ14': 'DZ14兴9', 'DZ17': 'DZ17油3',
    'DZ24': 'DZ24鑫诚集团3', 'DZ27': 'DZ27人民医院3', 'DZ29': 'DZ29食堂1', 'DZ30': 'DZ30食堂2',
    'DZ34': 'DZ34政通3', 'DZ7': 'DZ7兴2', 'DZ37': 'DZ37分局1', 'DZ40': 'DZ40管委会1', 'DZ39': 'DZ39交警',
    'DZ43': 'DZ43管委会4', 'DZ45': 'DZ45管委会6', 'DZ47': 'DZ47法1', 'DZ49': 'DZ49税务2', 'DZ51': 'DZ51威格斯1',
    'DZ54': 'DZ54威格斯4', 'DZ56': 'DZ56中储粮2', 'DZ59': 'DZ59鼎翔1', 'DZ61': 'DZ61鼎翔3', 'DZ62': 'DZ62中节能',
    'DZ65': 'DZ65园林通勤', 'DZ68': 'DZ68中蓝电子1', 'DZ70': 'DZ70中蓝电子3', 'DZ72': 'DZ72金碧科创1',
    'DZ76': 'DZ76高采1', 'DZ81': 'DZ81高采6', 'DZ83': 'DZ83高采8', 'DZ10': 'DZ10兴5', 'DZ15': 'DZ15油1',
    'DZ16': 'DZ16油2', 'DZ19': 'DZ19海事2', 'DZ132': 'DZ132长城井下1', 'DZ123': 'DZ123锦采4',
    'DZ126': 'DZ126甜水考场', 'DZ129': 'DZ129钻二1', 'DZ130': 'DZ130钻二2', 'DZ151': 'DZ151路',
    'DZ152': 'DZ152路', 'DZ145': 'DZ145路', 'DZ148': 'DZ148路', 'DZ149': 'DZ149路', 'DZ150': 'DZ150路',
    'DZ155': 'DZ155路', 'DZ146': 'DZ146路', 'DZ147': 'DZ147路', 'DZ153': 'DZ153路', 'DZ154': 'DZ154路',
    'DZ165': 'DZ165路', 'DZ169': 'DZ169路', 'DZ162': 'DZ162路', 'DZ163': 'DZ163路', 'DZ166': 'DZ166路',
    'DZ167': 'DZ167路', 'DZ170': 'DZ170路', 'DZ171': 'DZ171路', 'DZ172': 'DZ172路', 'DZ175': 'DZ175路',
    'DZ176': 'DZ176路', 'DZ179': 'DZ179路', 'DZ173': 'DZ173路', 'DZ174': 'DZ174路', 'DZ177': 'DZ177路',
    'DZ178': 'DZ178路', 'X6': '6路', '19': '19路', 'X11': '11路', 'X10': '10路', 'L1': '1路2线', '81': '81路',
    '57': '57路', 'X8': '8路', 'X7': '7路', 'H3': '3环', '700': '实验中学定制公交（辽）', 'K81': 'K81路',
    '703': '区一中定制公交（滨）', '704': '区一中定制公交（新）', '705': '区一中定制公交（中）', '701': '实验中学定制公交（谷）',
    'STZWL': '双台子物流', 'STZBB': '备班车线路（双台子）', '702': '实验中学定制公交（水）', '706': '建设小区定制公交',
    '26': '26路', 'Y81': 'Y81路', '314': '314', '72': '72路', 'X24': '24路', 'X5': '5路', 'X4': '4路',
    '34': '东4路', 'X15': '15路', '53': '53路', '27': '27路', '74': '74路', 'A27': '27路A', '521': '521路',
    'X35': '35路', '22': '22路', '71': '71路', 'X12': '12路', 'X1': '1路', 'X16': '16路', '18': '18路',
    '14': '14路', 'H9': '9环', 'X29': '29路', '85': '85路', '86': '86路', '89': '89路', '111': '111路',
    'XLTWL': '兴隆台物流', 'XLTBB': '备班车线路（兴隆台）', '71A': '71路A', '316A': '316南', '316': '316北'
}

# ================= Utils =================
def floor_time_to_bin(ts: pd.Timestamp, bin_min: int) -> pd.Timestamp:
    delta = pd.to_timedelta(f'{bin_min}min')
    return pd.Timestamp((ts.value // delta.value) * delta.value)

def headway_to_bin(mins: float) -> int:
    if pd.isna(mins): return 90
    if mins <= 12: return 45
    if mins <= 25: return 60
    return 90

def detect_direction_from_field(x: str):
    x = str(x)
    if '上行' in x: return '上行'
    if '下行' in x: return '下行'
    return '未知'

def ensure_date_range(s, start_dt, end_dt):
    return (s.dt.date >= start_dt.date()) & (s.dt.date <= end_dt.date())

def is_special_line(line_name: str) -> bool:
    return line_name in SPECIAL_LINES

def get_day_type(date_val) -> str:
    if isinstance(date_val, datetime):
        date_val = date_val.date()
    if date_val in WEEKENDS_LIST:
        return '周末'
    return '工作日'

def _quantile_threshold(vals: np.ndarray, q: float) -> float:
    if len(vals) == 0: return np.inf
    return float(np.quantile(vals, q))

def _apply_single_gap_bridge(flags: np.ndarray, vals: np.ndarray, thr: float, bridge_ratio: float) -> np.ndarray:
    f = flags.copy()
    for i in range(1, len(f)-1):
        if f[i-1] == 1 and f[i] == 0 and f[i+1] == 1 and vals[i] >= bridge_ratio * thr:
            f[i] = 1
    return f

def _segments_from_flags(df_sorted: pd.DataFrame, flag_col: str, value_col: str) -> list:
    out = []
    if df_sorted.empty: return out

    bin_min = int(df_sorted['bin_min'].iloc[0])
    
    # Create timestamps
    starts = pd.to_datetime('2000-01-01 ' + df_sorted['时间槽'].astype(str), format='%Y-%m-%d %H:%M')
    ends = starts + pd.to_timedelta(bin_min, unit='m')

    flags = df_sorted[flag_col].to_numpy()
    vals = df_sorted[value_col].to_numpy()

    run_flag = flags[0]
    run_start_idx = 0
    for i in range(1, len(flags)):
        if flags[i] != run_flag:
            seg = {
                '类型': '高峰' if run_flag == 1 else '平峰',
                '开始': starts.iloc[run_start_idx].strftime('%H:%M'),
                '结束': ends.iloc[i-1].strftime('%H:%M'),
                '槽数': i - run_start_idx,
                '时长min': int((ends.iloc[i-1] - starts.iloc[run_start_idx]).total_seconds() // 60),
                f'{value_col}_sum': float(np.nansum(vals[run_start_idx:i])),
            }
            out.append(seg)
            run_flag = flags[i]
            run_start_idx = i

    seg = {
        '类型': '高峰' if run_flag == 1 else '平峰',
        '开始': starts.iloc[run_start_idx].strftime('%H:%M'),
        '结束': ends.iloc[len(flags)-1].strftime('%H:%M'),
        '槽数': len(flags) - run_start_idx,
        '时长min': int((ends.iloc[len(flags)-1] - starts.iloc[run_start_idx]).total_seconds() // 60),
        f'{value_col}_sum': float(np.nansum(vals[run_start_idx:len(flags)])),
    }
    out.append(seg)
    return out

def merge_zero_supply_segments(segments: list) -> list:
    if not segments: return segments
    result = []
    pending_d_sum = 0
    for seg in segments:
        if pending_d_sum > 0:
            seg = seg.copy()
            seg['D_sum'] = pending_d_sum + seg.get('D_sum', 0)
            pending_d_sum = 0
        s_sum = seg.get('S_sum', 0)
        d_sum = seg.get('D_sum', 0)
        if s_sum == 0 and d_sum > 0:
            pending_d_sum += d_sum
        else:
            result.append(seg)
    if pending_d_sum > 0:
        if result:
            last = result[-1].copy()
            last['D_sum'] = last.get('D_sum', 0) + pending_d_sum
            result[-1] = last
        else:
            result.append({'D_sum': pending_d_sum, 'S_sum': 0, '备注': '无有效供给时段'})
    return result

# ================= Core Functions =================
def load_line_whitelist(xlsx_path: str):
    if not xlsx_path or not os.path.exists(xlsx_path):
        return None, None
    df = pd.read_excel(xlsx_path)
    if '备注' in df.columns:
        mask_empty = df['备注'].astype(str).str.strip().replace({'nan':'', 'None':''}) == ''
        df = df[mask_empty].copy()
    candidates_name = [c for c in ['线路','线路名称','线路名','LineName','line_name'] if c in df.columns]
    candidates_code = [c for c in ['线路编号','LineNo','LINE_NO','line_no','line'] if c in df.columns]
    names, codes = set(), set()
    if candidates_name:
        for c in candidates_name: names |= set(df[c].dropna().astype(str).str.strip())
    if candidates_code:
        for c in candidates_code: codes |= set(df[c].dropna().astype(str).str.strip())
    return names, codes

def compute_daily_bins_from_ops(ops_df: pd.DataFrame):
    g = ops_df.copy()
    g['方向'] = g['开始场区'].map(detect_direction_from_field)
    g['日期'] = g['计划时间'].dt.date
    bins = []
    for (line, direction, the_date), sub in g[g['趟次'] == 1].groupby(['线路','方向','日期']):
        sub = sub.sort_values('计划时间')
        diffs = sub['计划时间'].diff().dt.total_seconds().div(60)
        hw_median = diffs.median()
        bins.append({'线路': line, '方向': direction, '日期': the_date,
                     'headway_min': hw_median, 'bin_min': headway_to_bin(hw_median)})
    return pd.DataFrame(bins)

def build_supply_dynamic(ops_dir, ledger_xlsx, start_dt, end_dt, whitelist=None):
    all_ops = pd.DataFrame()
    
    # Check if ops_dir_or_file is a file
    if os.path.isfile(ops_dir_or_file):
        ops_files = [ops_dir_or_file]
        ops_dir = os.path.dirname(ops_dir_or_file)
    else:
        ops_dir = ops_dir_or_file
        ops_files = [os.path.join(ops_dir, f) for f in os.listdir(ops_dir) if f.endswith('.xlsx') and not f.startswith('~$')]

    for path in ops_files:
        try:
             # Try header=2 first
             df = pd.read_excel(path, header=2)
             if not all(col in df.columns for col in ['线路','计划时间','趟次','开始时间','开始场区','车号']):
                 # Fallback to header=0
                 df = pd.read_excel(path, header=0)
             
             if all(col in df.columns for col in ['线路','计划时间','趟次','开始时间','开始场区','车号']):
                 all_ops = pd.concat([all_ops, df], ignore_index=True)
             else:
                 print(f"Skipping {f}: Missing columns even with header detection.")
        except Exception as e:
            print(f"Error reading ops {path}: {e}")

    if all_ops.empty:
        print("No Ops Data Found!")
        return pd.DataFrame(), pd.DataFrame()

    all_ops['计划时间'] = pd.to_datetime(all_ops['计划时间'])
    all_ops['开始时间'] = pd.to_datetime(all_ops['开始时间'])
    all_ops = all_ops[ensure_date_range(all_ops['计划时间'], start_dt, end_dt)].copy()
    
    # 2. Whitelist Filter
    if whitelist:
        w_names, w_codes = whitelist
        if w_names or w_codes:
             # simple filter
             mask = all_ops['线路'].astype(str).isin(w_names) # simplified
             all_ops = all_ops[mask].copy()

    # 3. Read Ledger
    ledger = pd.read_excel(ledger_xlsx, dtype={'车辆编号': str})
    all_ops['车号'] = all_ops['车号'].astype(str)
    ledger['车辆编号'] = ledger['车辆编号'].astype(str)
    
    # Merge Vehicle Info
    all_ops = all_ops.merge(ledger[['车辆编号','核定载人数']], left_on='车号', right_on='车辆编号', how='left')

    daily_bins = compute_daily_bins_from_ops(all_ops)

    all_ops['方向'] = all_ops['开始场区'].map(detect_direction_from_field)
    all_ops['日期'] = all_ops['计划时间'].dt.date
    all_ops = all_ops.merge(daily_bins[['线路','方向','日期','bin_min']],
                            on=['线路','方向','日期'], how='left')
    all_ops['bin_min'] = all_ops['bin_min'].fillna(60).astype(int)

    all_ops['slot_dt'] = all_ops.apply(lambda r: floor_time_to_bin(r['计划时间'], int(r['bin_min'])), axis=1)
    all_ops['时间槽'] = all_ops['slot_dt'].dt.strftime('%H:%M')

    g = all_ops[all_ops['趟次'] == 1].groupby(['日期','线路','方向','bin_min','时间槽'], dropna=False)
    supply = g['核定载人数'].agg(N='count', S='sum', C_avg='mean').reset_index()
    supply['S'] = supply['S'].fillna(0).astype(int)
    supply['C_avg'] = supply['C_avg'].fillna(0).round(2)
    return supply, daily_bins

def build_demand_from_csv(csv_path, start_dt, end_dt, daily_bins, whitelist=None):
    try:
        df = pd.read_csv(csv_path, encoding='gbk')
    except:
        df = pd.read_csv(csv_path, encoding='utf-8')

    df['日期'] = pd.to_datetime(df['日期']).dt.date
    # No date shifting needed
    df = df[(df['日期'] >= start_dt.date()) & (df['日期'] <= end_dt.date())].copy()

    df['线路'] = df['线路'].astype(str).map(LINE_NAME_MAP).fillna(df['线路'])
    
    if whitelist:
        w_names, w_codes = whitelist
        if w_names or w_codes:
            mask = df['线路'].isin(w_names) | df['线路'].astype(str).isin(w_codes)
            df = df[mask].copy()

    df['方向'] = df['上下行'].map({'上行': '上行', '下行': '下行'})
    df['时间槽_15min'] = df['DIFF'].str.split('--').str[0]
    
    demand_15min = (df.groupby(['日期', '线路', '方向', '时间槽_15min'])
                    .agg(D_15min=('上车人数', 'sum'))
                    .reset_index())
    
    demand_15min = demand_15min.merge(
        daily_bins[['线路', '方向', '日期', 'bin_min']], 
        on=['线路', '方向', '日期'], 
        how='left'
    )
    demand_15min['bin_min'] = demand_15min['bin_min'].fillna(60).astype(int)
    
    demand_15min['time_dt'] = pd.to_datetime('2000-01-01 ' + demand_15min['时间槽_15min'], format='%Y-%m-%d %H:%M')
    demand_15min['slot_dt'] = demand_15min.apply(
        lambda r: floor_time_to_bin(r['time_dt'], int(r['bin_min'])), axis=1
    )
    demand_15min['时间槽'] = demand_15min['slot_dt'].dt.strftime('%H:%M')
    
    demand = (demand_15min.groupby(['日期', '线路', '方向', 'bin_min', '时间槽'])
              .agg(D=('D_15min', 'sum'))
              .reset_index())
    return demand

def average_data_by_line_type(all_days: pd.DataFrame) -> pd.DataFrame:
    result_list = []
    all_days = all_days.copy()
    all_days['日期类型'] = all_days['日期'].apply(get_day_type)
    
    for line in all_days['线路'].unique():
        line_data = all_days[all_days['线路'] == line].copy()
        if is_special_line(line):
            for day_type in ['工作日', '周末']:
                sub = line_data[line_data['日期类型'] == day_type].copy()
                if sub.empty: continue
                avg = (sub.groupby(['线路', '方向', 'bin_min', '时间槽'], as_index=False)
                       .agg({'D': 'mean', 'S': 'mean', 'N': 'mean', 'C_avg': 'mean', 'LF': 'mean', 'Gap': 'mean'}))
                avg['日期类型'] = day_type
                result_list.append(avg)
        else:
            avg = (line_data.groupby(['线路', '方向', 'bin_min', '时间槽'], as_index=False)
                   .agg({'D': 'mean', 'S': 'mean', 'N': 'mean', 'C_avg': 'mean', 'LF': 'mean', 'Gap': 'mean'}))
            avg['日期类型'] = '全部'
            result_list.append(avg)
            
    if result_list:
        return pd.concat(result_list, ignore_index=True)
    return pd.DataFrame()

def calculate_average_peak_data(supply, demand):
    all_days = (pd.merge(demand, supply, on=['日期','线路','方向','bin_min','时间槽'], how='outer')
                .fillna({'D':0,'S':0,'C_avg':0,'N':0}))
    
    # Calculate Metrics
    all_days['LF'] = np.select(
        [all_days['S']>0, (all_days['S']==0)&(all_days['D']==0)],
        [all_days['D']/all_days['S'], 0.0], default=0.0) # Avoid inf for now
    all_days['Gap'] = all_days['D'] - all_days['S']
    
    # Average
    avg_all_days = average_data_by_line_type(all_days)
    
    # Find Peaks
    demand_peak_table = []
    if '日期类型' in avg_all_days.columns:
        group_cols = ['线路', '方向', '日期类型']
    else:
        group_cols = ['线路', '方向']
        
    for keys, g in avg_all_days.sort_values(['线路', '方向', '时间槽']).groupby(group_cols):
        if len(group_cols) == 3:
            line, dir_, day_type = keys
        else:
            line, dir_ = keys
            day_type = '全部'
            
        vals = g['D'].astype(float).to_numpy()
        thr = _quantile_threshold(vals, DEMAND_Q)
        
        if np.nanmax(vals) <= 0:
            flags = np.zeros(len(vals), dtype=int)
        else:
            flags = (vals >= thr).astype(int)
            flags = _apply_single_gap_bridge(flags, vals, thr, DEMAND_BRIDGE)
            
        g = g.copy()
        g['__flag'] = flags
        segs = _segments_from_flags(g, '__flag', 'D')
        
        for seg in segs:
            if seg['类型'] == '高峰':
                row = {
                    '线路': line, '方向': dir_, '日期类型': day_type,
                    '开始': seg['开始'], '结束': seg['结束'],
                    'D_sum': seg['D_sum']
                }
                # Calculate S_sum for this segment
                mask = (g['时间槽'] >= row['开始']) & (g['时间槽'] < row['结束'])
                s_sum = float(g.loc[mask, 'S'].sum())
                row['S_sum'] = s_sum
                demand_peak_table.append(row)
                
    peak_df = pd.DataFrame(demand_peak_table)
    
    # Merge zero supply
    merged_rows = []
    if not peak_df.empty:
        for keys, group in peak_df.groupby(group_cols):
            group = group.sort_values('开始').to_dict('records')
            merged = merge_zero_supply_segments(group)
            merged_rows.extend(merged)
            
    final_df = pd.DataFrame(merged_rows)
    return final_df

def calculate_matching_data(ops_dir_or_file, ledger_path, demand_csv, whitelist_xlsx=None):
    whitelist = load_line_whitelist(whitelist_xlsx) if whitelist_xlsx else None
    
    supply, daily_bins = build_supply_dynamic(ops_dir_or_file, ledger_path, DEFAULT_START_DATE, DEFAULT_END_DATE, whitelist)
    demand = build_demand_from_csv(demand_csv, DEFAULT_START_DATE, DEFAULT_END_DATE, daily_bins, whitelist)
    
    if supply.empty or demand.empty:
        return []
        
    peak_df = calculate_average_peak_data(supply, demand)
    
    results = []
    for _, row in peak_df.iterrows():
        d_sum = row.get('D_sum', 0)
        s_sum = row.get('S_sum', 0)
        
        # Avoid S=0 division
        peak_lf = round(d_sum / s_sum, 2) if s_sum > 0 else (0.0 if d_sum == 0 else 99.9) # 99.9 indicate infinity
        gap = round(d_sum - s_sum, 2)
        
        results.append({
            "route_no": row['线路'],
            "direction": row['方向'],
            "day_type": row['日期类型'],
            "peak_start_time": row['开始'],
            "peak_end_time": row['结束'],
            "peak_load_factor": peak_lf,
            "supply_demand_gap": gap,
            "pax_volume": round(d_sum, 2),
            "supply_volume": round(s_sum, 2)
        })
        
    return results

if __name__ == "__main__":
    # Test Run
    pass
