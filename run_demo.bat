@echo off
chcp 65001 >nul
cd /d "%~dp0"

echo.
echo ====================================
echo   Water-Smart-Agent 测试面板
echo ====================================
echo.

call venv\Scripts\activate.bat

python -c "
from src.agent import run_agent
import sys, json
sys.stdout.reconfigure(encoding='utf-8')

print('测试 3 台设备（低风险 / 高风险 / 随机）：')
print('-' * 50)
for did in [1, 9, 42]:
    res = run_agent(did)
    pred = res['predictions']
    act = res['action']
    print(f'设备 {did}  |  滤芯失效: {pred[\"filter_fail_prob_7d\"]}  |  故障: {pred[\"fault_prob_7d\"]}  |  动作: {act[\"channel\"] or \"无\"}')
    if act['message']:
        print(f'  话术: {act[\"message\"]}')
print('-' * 50)
print('完成!')
"

echo.
echo 按任意键退出...
pause >nul
