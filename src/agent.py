# src/agent.py
import os
import pandas as pd
import numpy as np
import joblib
import warnings
from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()  # 自动加载 .env 中的 DEEPSEEK_API_KEY
warnings.filterwarnings('ignore')

# 加载模型
survival_model = joblib.load('models/survival_model.pkl')
fault_model = joblib.load('models/fault_model.pkl')

# 加载用户画像
users_df = pd.read_csv('data/cdp_users.csv')

def get_user_profile(device_id):
    user = users_df[users_df.device_id == device_id]
    if user.empty:
        return None
    return user.iloc[0].to_dict()

def compute_current_features(device_id, recent_data_df):
    """从最近14天数据中计算特征，与训练时保持一致"""
    d = recent_data_df.tail(14)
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

def predict(device_id, iot_df):
    features = compute_current_features(device_id, iot_df)
    if features is None:
        return {"error": "Not enough data"}

    # 1. 生存分析：预测未来7天/14天耗尽概率
    # 用Cox模型预测生存函数，然后计算在t=7时的失效概率
    surv_df = pd.DataFrame([features])
    # CoxPHFitter.predict_survival_function 需要传入DataFrame
    survival_func = survival_model.predict_survival_function(surv_df)
    # survival_func 是一个包含每个时间点的生存概率的DataFrame
    # 取7天后的生存概率
    try:
        surv_7d = survival_func.iloc[6,0]  # 第7天
        fail_prob_7d = 1 - surv_7d
    except:
        fail_prob_7d = 0

    # 2. 故障预测（只使用模型训练时的8个特征）
    fault_feature_names = ['avg_water_7d', 'trend_water', 'avg_rejection_7d',
                           'min_rejection_7d', 'avg_pump_cycles_7d', 'remaining_life_current',
                           'leak_alarm_7d', 'pressure_low_7d']
    fault_features = {k: features[k] for k in fault_feature_names}
    fault_features_df = pd.DataFrame([fault_features])
    fault_prob = fault_model.predict_proba(fault_features_df)[0,1]
    fault_alert = fault_prob > 0.7

    # 3. 组合预测结果（转为原生 Python 类型，确保 JSON 可序列化）
    prediction = {
        'filter_fail_prob_7d': float(round(fail_prob_7d, 3)),
        'fault_prob_7d': float(round(float(fault_prob), 3)),
        'fault_alert': bool(fault_alert)
    }
    return prediction

def generate_message_llm(user_profile, prediction):
    """调用 DeepSeek API 生成个性化话术（失败时返回 None，由调用方回退到模板）"""
    api_key = os.getenv("DEEPSEEK_API_KEY")
    if not api_key:
        return None

    client = OpenAI(
        api_key=api_key,
        base_url="https://api.deepseek.com/v1"
    )

    scenario = "堵塞故障" if prediction['fault_alert'] else "滤芯即将耗尽"

    prompt = f"""你是一个净水器售后顾问。请根据以下用户画像和设备预测，生成一句不超过50字的主动关怀话术。
要求：亲切、专业、有温度，引导用户接受服务。

用户画像：
- 年龄段：{user_profile.get('age', '未知')}岁
- 性别：{user_profile.get('gender', '未知')}
- 购买渠道：{user_profile.get('purchase_channel', '未知')}
- 用户分群：{user_profile.get('user_segment', '未知')}
- 家庭画像：{user_profile.get('family_portrait', '未知')}
- 设备使用习惯：{user_profile.get('device_habit', '未知')}
- 环境属性：{user_profile.get('environment', '未知')}

设备预测：
- 场景：{scenario}
- 滤芯7天内失效概率：{prediction['filter_fail_prob_7d']}
- 7天内故障概率：{prediction['fault_prob_7d']}

请直接返回话术文本，不要加引号或任何前缀。"""

    try:
        response = client.chat.completions.create(
            model="deepseek-chat",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            max_tokens=100
        )
        msg = response.choices[0].message.content.strip()
        return msg if msg else None
    except Exception:
        return None

def decide_action(device_id, prediction, user_profile):
    """根据预测和用户画像，决定最优触达渠道和话术"""
    # 默认无动作
    action = {'channel': None, 'message': None, 'reason': '正常'}

    # 判断是否需要干预
    if prediction['fault_alert'] or prediction['filter_fail_prob_7d'] > 0.6:
        # 需要主动服务
        user_seg = user_profile.get('user_segment', '线上自研型')
        # 渠道偏好顺序 (字符串列表)
        pref_str = user_profile.get('channel_preference', 'APP推送,短信')
        preferences = [c.strip() for c in pref_str.split(',')]

        # 选择第一个可用的渠道（全部假设可用）
        chosen_channel = preferences[0] if preferences else 'APP推送'

        # 构建个性化话术：优先尝试 DeepSeek LLM，失败则回退到模板
        llm_msg = generate_message_llm(user_profile, prediction)

        if llm_msg:
            base_msg = llm_msg
        else:
            family = user_profile.get('family_portrait', '')
            env = user_profile.get('environment', '')

            if prediction['fault_alert']:
                base_msg = f"系统检测到您的净水器可能出现堵塞风险，建议及时维护。"
            else:
                base_msg = f"您的滤芯预计不久将需要更换，为避免影响水质，建议提前准备。"

            if '全天候在家' in family:
                base_msg += " 家里有老人小孩，水质安全更重要哦。"
            if '水质偏硬' in env:
                base_msg += " 您所在区域水质偏硬，滤芯消耗较快，我们可以为您提供专属保养方案。"

        action['channel'] = chosen_channel
        action['message'] = base_msg
        action['reason'] = f"预测滤芯失效概率 {prediction['filter_fail_prob_7d']}, 故障概率 {prediction['fault_prob_7d']}"

    return action

def run_agent(device_id):
    iot_all = pd.read_csv('data/iot_devices.csv', parse_dates=['date'])
    device_data = iot_all[iot_all.device_id == device_id]
    if device_data.empty:
        return {"error": "Device not found"}

    user = get_user_profile(device_id)
    if user is None:
        return {"error": "User not found"}

    pred = predict(device_id, device_data)
    if 'error' in pred:
        return pred

    action = decide_action(device_id, pred, user)

    result = {
        'device_id': device_id,
        'user_segment': user['user_segment'],
        'family_portrait': user['family_portrait'],
        'predictions': pred,
        'action': action
    }
    return result

if __name__ == '__main__':
    # 命令行测试：输入设备ID 1~1000
    test_id = 1
    res = run_agent(test_id)
    print(res)
