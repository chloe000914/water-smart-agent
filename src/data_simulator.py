# src/data_simulator.py
import pandas as pd
import numpy as np
from faker import Faker
from datetime import datetime, timedelta

fake = Faker()
np.random.seed(42)

def generate_iot_data(num_devices=1000, days=60):
    devices = []
    for device_id in range(1, num_devices+1):
        # 设备基础属性
        install_date = fake.date_between(start_date='-3y', end_date='-6M')
        model = np.random.choice(['A1', 'B2', 'C3'], p=[0.5, 0.3, 0.2])

        # 用户基础用水量模式（决定每天用水均值）
        user_type = np.random.choice(['high', 'mid', 'low'], p=[0.2, 0.6, 0.2])
        daily_water_base = {'high': 15, 'mid': 8, 'low': 3}[user_type]

        # 滤芯初始剩余寿命（百分比），模拟已经使用过一段时间
        initial_remaining = np.random.randint(40, 100)
        # 每日寿命衰减系数（受用水量和进水TDS影响）

        # 环境参数
        base_tds = np.random.choice([150, 300, 500], p=[0.5, 0.3, 0.2])  # 进水TDS
        base_pressure = np.random.normal(0.3, 0.05)  # 膜前压力MPa

        # 模拟每天的数据
        for day in range(days):
            date = datetime.now() - timedelta(days=days-day)
            # 当天用水量波动
            water_usage = max(0, np.random.normal(daily_water_base, 2))
            # 滤芯剩余寿命（线性衰减+随机波动）
            if day == 0:
                remaining_life = initial_remaining
            else:
                decay = (water_usage / 10) * (base_tds / 250) * 0.5
                remaining_life = max(0, remaining_life - decay + np.random.normal(0, 0.2))

            # 当前出水TDS (受膜性能影响，剩余寿命越低，TDS越高)
            membrane_health = remaining_life / 100
            outlet_tds = base_tds * (0.1 + 0.6 * (1 - membrane_health)) + np.random.normal(0, 2)
            # 脱盐率
            rejection_rate = 1 - (outlet_tds / base_tds)

            # 泵启停次数异常（长期缺水倾向）
            pump_cycles = np.random.poisson(lam=1 if remaining_life > 30 else 3)

            # 是否有漏水报警（小概率）
            leak_alarm = 1 if np.random.rand() < 0.005 else 0

            # 水压异常 (压力过低）
            pressure_low = 1 if np.random.rand() < 0.02 else 0

            devices.append({
                'device_id': device_id,
                'date': date.strftime('%Y-%m-%d'),
                'model': model,
                'water_usage_L': round(water_usage, 2),
                'remaining_life_pct': round(remaining_life, 2),
                'inlet_tds': base_tds,
                'outlet_tds': round(outlet_tds, 2),
                'rejection_rate': round(rejection_rate, 4),
                'pump_cycles_per_day': pump_cycles,
                'leak_alarm': leak_alarm,
                'pressure_low_alarm': pressure_low
            })

    df_iot = pd.DataFrame(devices)
    df_iot.to_csv('data/iot_devices.csv', index=False)
    return df_iot

def generate_cdp_users(num_users=1000):
    users = []
    for user_id in range(1, num_users+1):
        device_id = user_id  # 假设一一对应
        age = np.random.randint(25, 65)
        gender = np.random.choice(['男','女'])
        # 购买渠道
        channel = np.random.choice(['线上商城','线下门店'], p=[0.6,0.4])
        # 行为标签
        if channel == '线上商城':
            user_segment = '线上自研型'
            channel_pref = ['APP推送','短信','客服外呼']  # 偏好顺序
        else:
            user_segment = '线下体验型'
            channel_pref = ['客服外呼','工程师上门','短信','APP推送']

        # 家庭画像 (根据设备用水模式推断，这里模拟)
        family_type = np.random.choice(['大家庭','小家庭','规律上班族','全天候在家'], p=[0.2,0.3,0.4,0.1])
        # 设备使用习惯
        habit = np.random.choice(['主动维护型','被动响应型','闲置型','节能型'], p=[0.2,0.5,0.15,0.15])
        # 环境属性
        env = np.random.choice(['水质偏硬','水压不稳','正常','潮湿环境'], p=[0.25,0.15,0.5,0.1])

        users.append({
            'user_id': user_id,
            'device_id': device_id,
            'age': age,
            'gender': gender,
            'purchase_channel': channel,
            'user_segment': user_segment,
            'channel_preference': ','.join(channel_pref),
            'family_portrait': family_type,
            'device_habit': habit,
            'environment': env
        })
    df_user = pd.DataFrame(users)
    df_user.to_csv('data/cdp_users.csv', index=False)
    return df_user

if __name__ == '__main__':
    generate_iot_data()
    generate_cdp_users()
