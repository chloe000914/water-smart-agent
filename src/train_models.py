# src/train_models.py
import pandas as pd
import numpy as np
from sklearn.model_selection import train_test_split
from sklearn.metrics import classification_report, roc_auc_score
import xgboost as xgb
from lifelines import CoxPHFitter
import joblib
import warnings
warnings.filterwarnings('ignore')

def load_and_prepare_data():
    # 读取数据
    iot = pd.read_csv('data/iot_devices.csv', parse_dates=['date'])
    users = pd.read_csv('data/cdp_users.csv')

    # 对每个设备，取最后一天的数据作为当前状态
    last_day = iot.groupby('device_id').last().reset_index()

    # 创建历史特征：过去7天/14天的平均值、趋势等
    iot_sorted = iot.sort_values(['device_id','date'])

    # 定义一个函数提取时间序列特征
    def extract_features(df, device_id):
        d = df[df.device_id == device_id].tail(14)
        if len(d) < 14:
            return None
        features = {
            'avg_water_7d': d.tail(7).water_usage_L.mean(),
            'avg_water_14d': d.water_usage_L.mean(),
            'trend_water': d.tail(7).water_usage_L.mean() - d.head(7).water_usage_L.mean(),
            'avg_rejection_7d': d.tail(7).rejection_rate.mean(),
            'min_rejection_7d': d.tail(7).rejection_rate.min(),
            'std_rejection_7d': d.tail(7).rejection_rate.std(),
            'avg_pump_cycles_7d': d.tail(7).pump_cycles_per_day.mean(),
            'max_pump_cycles_7d': d.tail(7).pump_cycles_per_day.max(),
            'leak_alarm_7d': d.tail(7).leak_alarm.sum(),
            'pressure_low_7d': d.tail(7).pressure_low_alarm.sum(),
            'remaining_life_current': d.tail(1).remaining_life_pct.values[0],
            'inlet_tds': d.tail(1).inlet_tds.values[0]
        }
        return features

    # 构建特征表
    device_features = []
    for did in iot_sorted.device_id.unique():
        feat = extract_features(iot_sorted, did)
        if feat:
            feat['device_id'] = did
            device_features.append(feat)

    df_feat = pd.DataFrame(device_features)

    # ----- 构造标签 -----
    # 1. 生存分析标签：多久后滤芯耗尽（事件时间）
    # 我们需要知道最后一次记录后，设备多少天后会耗尽。这里用模拟的剩余寿命来估算。
    # 假设剩余寿命百分比线性下降到0，每天下降量 ≈ 近期日均下降量
    df_feat['daily_decay'] = (14 - df_feat['remaining_life_current']) / 14  # 粗略估算
    df_feat['daily_decay'] = df_feat['daily_decay'].clip(0.1, 5)
    # 预期耗尽天数 = 当前剩余 / 日衰减量
    df_feat['time_to_event'] = df_feat['remaining_life_current'] / df_feat['daily_decay']
    df_feat['time_to_event'] = df_feat['time_to_event'].clip(1, 60)  # 最长60天
    # 事件发生标志 (对于生存分析，我们定义所有设备最终都会耗尽，所以event=1)
    df_feat['event'] = 1

    # 2. 故障预测标签：未来7天是否发生堵塞故障（简化模拟）
    # 用剩余寿命低且脱盐率低作为故障定义
    df_feat['fault_7d'] = ((df_feat['remaining_life_current'] < 20) &
                           (df_feat['avg_rejection_7d'] < 0.75)).astype(int)

    return df_feat, users

def train_survival_model(df):
    # 使用Cox比例风险模型预测滤芯耗尽
    features = ['avg_water_7d', 'trend_water', 'avg_rejection_7d',
                'avg_pump_cycles_7d', 'inlet_tds', 'remaining_life_current']
    df_train = df[features + ['time_to_event', 'event']].dropna()

    cph = CoxPHFitter()
    cph.fit(df_train, duration_col='time_to_event', event_col='event')
    joblib.dump(cph, 'models/survival_model.pkl')
    print("生存分析模型训练完成，已保存")
    return cph

def train_fault_model(df):
    features = ['avg_water_7d', 'trend_water', 'avg_rejection_7d',
                'min_rejection_7d', 'avg_pump_cycles_7d', 'remaining_life_current',
                'leak_alarm_7d', 'pressure_low_7d']
    X = df[features]
    y = df['fault_7d']

    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.3, random_state=42)
    model = xgb.XGBClassifier(n_estimators=100, max_depth=4)
    model.fit(X_train, y_train)

    y_pred = model.predict(X_test)
    print("故障预测模型报告：")
    print(classification_report(y_test, y_pred))
    print("AUC:", roc_auc_score(y_test, model.predict_proba(X_test)[:,1]))

    joblib.dump(model, 'models/fault_model.pkl')
    return model

if __name__ == '__main__':
    df_feat, users = load_and_prepare_data()
    train_survival_model(df_feat)
    train_fault_model(df_feat)
