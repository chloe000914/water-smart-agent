"""一键启动：Flask + ngrok + 自动打开浏览器"""
import subprocess
import time
import urllib.request
import json
import webbrowser
import os
import sys

os.chdir(os.path.dirname(os.path.abspath(__file__)))

# 1. 启动 Flask
print("[1/3] 启动 Flask API...")
flask = subprocess.Popen(
    [sys.executable, "src/app.py"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
time.sleep(3)
print("       Flask 已启动 (localhost:5000)")

# 2. 启动 ngrok
print("[2/3] 启动 ngrok 隧道...")
ngrok_exe = os.path.expandvars(r"%USERPROFILE%\ngrok_bin.exe")
ngrok = subprocess.Popen(
    [ngrok_exe, "http", "5000", "--log=stdout"],
    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
)
time.sleep(3)

# 3. 获取公网地址
print("[3/3] 获取公网地址...")
for _ in range(5):
    try:
        resp = urllib.request.urlopen("http://127.0.0.1:4040/api/tunnels", timeout=5)
        data = json.loads(resp.read())
        public_url = data["tunnels"][0]["public_url"]
        break
    except:
        time.sleep(2)
else:
    print("       获取公网地址失败，检查 ngrok 是否正常启动")
    public_url = None

# 4. 打开浏览器
print()
local_url = "http://localhost:5000"
webbrowser.open(local_url)
print(f"  本地页面: {local_url}")

if public_url:
    webbrowser.open(public_url)
    print(f"  公网页面: {public_url}")
    print(f"  分享链接: {public_url}")
else:
    print("  公网地址获取失败，请检查 ngrok")

print()
print("浏览器已打开，关闭此窗口可停止所有服务。")
input("按 Enter 停止...")

flask.terminate()
ngrok.terminate()
print("已停止。")
